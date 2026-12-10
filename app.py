"""FastAPI web application for the Personalized AI Gov/PSU Job Search Website."""

from __future__ import annotations

import json
import logging
import os
import secrets
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config.categories import DEFAULT_RSS_FEEDS
from config.upcoming_calendar import get_upcoming_for_profile
from src.alerts import format_digest_text, send_email_alert, send_telegram_alert
from src.assistant import ask_openai_compatible_assistant
from src.db import JobRepository
from src.gemini_engine import GeminiJobEngine
from src.matcher import explain_jobs_for_profile
from src.models import JobOpening, UserProfile
from src.official_portals import fetch_official_portal_items
from src.rss_fetcher import enrich_with_page_text, fetch_rss_items
from src.verifier import (
    discover_direct_logo,
    is_allowed_logo_provider,
    is_valid_domain,
    logo_candidate_urls,
    resolve_logo_domain,
    verify_batch_concurrently,
)

load_dotenv()
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("JOBSEARCH_DB_PATH", "data/jobs.db")
WEB_DIR = Path(__file__).parent / "web"
DIST_DIR = Path(__file__).parent / "frontend" / "dist"
SEED_PATH = Path(__file__).parent / "data" / "seed_jobs.json"

_REPO_CACHE: dict[str, JobRepository] = {}
_REPO_LOCK = threading.Lock()

_DISCOVER_LOCK = threading.Lock()
_LAST_DISCOVER_AT = 0.0
_DISCOVER_COOLDOWN = float(os.getenv("DISCOVER_COOLDOWN_SECONDS", "300"))

_LOGO_MISS_LOCK = threading.Lock()
_LOGO_MISS_AT: dict[str, float] = {}
_LOGO_MISS_TTL = float(os.getenv("LOGO_MISS_TTL_SECONDS", str(6 * 60 * 60)))

# Downloaded logo bytes are cached in-process so repeat views never touch a
# third-party favicon service, and the browser gets a same-origin, immutable URL.
_LOGO_IMAGE_CACHE: dict[str, tuple[float, str, bytes]] = {}
_LOGO_IMAGE_LOCK = threading.Lock()
_LOGO_IMAGE_MISS_AT: dict[str, float] = {}
_LOGO_IMAGE_TTL = float(os.getenv("LOGO_IMAGE_TTL_SECONDS", str(7 * 24 * 60 * 60)))
_LOGO_IMAGE_MISS_TTL = float(os.getenv("LOGO_IMAGE_MISS_TTL_SECONDS", "600"))
_LOGO_IMAGE_MAX_BYTES = 512 * 1024
_LOGO_FETCH_TIMEOUT = float(os.getenv("LOGO_FETCH_TIMEOUT_SECONDS", "4"))
_LOGO_FETCH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126 Safari/537.36"
    )
}


def _logo_image_response(content_type: str, blob: bytes) -> Response:
    return Response(
        content=blob,
        media_type=content_type,
        headers={
            "Cache-Control": "public, max-age=604800, immutable",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


def _logo_provider_urls(domain: str, repo: JobRepository) -> list[str]:
    """Cached provider first, then every allow-listed provider, deduplicated."""
    ordered: list[str] = []
    cached = repo.get_cached_logo(domain)
    if cached and is_allowed_logo_provider(cached):
        ordered.append(cached)
    for url in logo_candidate_urls(domain):
        if url not in ordered and is_allowed_logo_provider(url):
            ordered.append(url)
    return ordered


def _download_logo(url: str) -> tuple[str, bytes] | None:
    """Fetch a logo from an allow-listed provider, rejecting non-image bodies."""
    try:
        with httpx.stream(
            "GET",
            url,
            follow_redirects=True,
            timeout=_LOGO_FETCH_TIMEOUT,
            headers=_LOGO_FETCH_HEADERS,
        ) as response:
            # Google and unavatar redirect to a CDN; validate the final host too.
            if response.status_code != 200:
                return None
            if not is_allowed_logo_provider(str(response.url)):
                return None
            ctype = (response.headers.get("content-type") or "").split(";")[0].strip().lower()
            if not ctype.startswith("image/"):
                return None
            declared = response.headers.get("content-length", "")
            if declared.isdigit() and int(declared) > _LOGO_IMAGE_MAX_BYTES:
                return None
            buf = bytearray()
            for chunk in response.iter_bytes():
                buf.extend(chunk)
                if len(buf) > _LOGO_IMAGE_MAX_BYTES:
                    return None
            if not buf:
                return None
            return ctype, bytes(buf)
    except Exception:
        return None


def _load_seed_if_empty(repo: JobRepository) -> int:
    if len(repo.get_all_active_jobs()) > 0 or not SEED_PATH.exists():
        return 0
    try:
        rows = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    except Exception:
        logger.exception("Could not read %s", SEED_PATH)
        return 0
    inserted = 0
    for row in rows:
        try:
            job = JobOpening(
                organization=row["organization"],
                org_type=row["org_type"],
                post_title=row["post_title"],
                role_level=row["role_level"],
                domains=json.loads(row.get("domains_json") or "[]"),
                advt_number=row.get("advt_number", ""),
                total_vacancies=row.get("total_vacancies", "Not specified"),
                qualification=row["qualification"],
                age_limit=row.get("age_limit", "As per norms"),
                salary_or_pay_level=row.get("salary_or_pay_level", "As per norms"),
                application_fee=row.get("application_fee", "As per official notification"),
                selection_process=row.get("selection_process", "As per official notification"),
                last_date=row["last_date"],
                official_url=row["official_url"],
                apply_url=row.get("apply_url", ""),
                summary=row["summary"],
                min_age=row.get("min_age") or 18,
                max_age_general=row.get("max_age_general"),
                min_experience_years=float(row.get("min_experience_years") or 0.0),
                eligible_degrees=json.loads(row.get("eligible_degrees_json") or '["AnyGraduate"]'),
                eligible_branches=json.loads(row.get("eligible_branches_json") or '["All"]'),
                requires_gate=bool(row.get("requires_gate")),
                is_competitive_exam=bool(row.get("is_competitive_exam")),
            )
            result = repo.upsert_job(
                job,
                source_track=row.get("source_track", "seed"),
                trust_level=row.get("trust_level", "UNVERIFIED"),
                verification_note=row.get("verification_note", ""),
            )
            if result == "inserted":
                inserted += 1
        except Exception:
            logger.exception("Skipping invalid seed job")
    return inserted


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Instant seed from seed_jobs.json on cold start, then background refresh if needed."""
    repo = get_repo()
    _load_seed_if_empty(repo)

    def _bg_discover() -> None:
        try:
            if len(get_repo().get_all_active_jobs()) < 5 and (
                os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEYS")
            ):
                _run_discovery()
        except Exception:
            logger.exception("Background discovery failed")

    threading.Thread(target=_bg_discover, daemon=True).start()
    yield


app = FastAPI(title="GovPulse AI — Targeted Gov & PSU Job Search", lifespan=lifespan)
app.mount("/fonts", StaticFiles(directory=WEB_DIR / "fonts"), name="fonts")
if (DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")


def get_repo() -> JobRepository:
    path = os.getenv("JOBSEARCH_DB_PATH", DB_PATH)
    with _REPO_LOCK:
        repo = _REPO_CACHE.get(path)
        if repo is None:
            repo = JobRepository(path)
            _REPO_CACHE[path] = repo
        return repo


@app.get("/")
@app.head("/")
def serve_home() -> FileResponse:
    dist_index = DIST_DIR / "index.html"
    if dist_index.exists():
        return FileResponse(dist_index)
    return FileResponse(WEB_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon() -> FileResponse:
    return FileResponse(
        WEB_DIR / "favicon.ico",
        media_type="image/x-icon",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/govpulse-logo.png", include_in_schema=False)
def serve_brand_logo() -> FileResponse:
    return FileResponse(
        WEB_DIR / "govpulse-logo.png",
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/apple-touch-icon.png", include_in_schema=False)
def serve_apple_icon() -> FileResponse:
    return FileResponse(
        WEB_DIR / "apple-touch-icon.png",
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/api/stats")
@app.head("/api/stats")
def api_stats() -> dict:
    repo = get_repo()
    return {
        "stats": repo.get_stats(),
        "active_jobs_count": len(repo.get_all_active_jobs()),
    }


@app.post("/api/profile", response_model=UserProfile)
def api_save_profile(profile: UserProfile) -> UserProfile:
    repo = get_repo()
    return repo.save_profile(profile)


@app.get("/api/profile/{profile_id}", response_model=UserProfile)
def api_get_profile(profile_id: str) -> UserProfile:
    repo = get_repo()
    profile = repo.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@app.get("/api/jobs/matched")
def api_matched_jobs(profile_id: str) -> dict:
    repo = get_repo()
    profile = repo.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    active_jobs = repo.get_all_active_jobs()
    eligible, blocked = explain_jobs_for_profile(profile, active_jobs)
    for item in eligible + blocked:
        domain = resolve_logo_domain(
            item.get("organization", ""),
            item.get("official_url", ""),
            item.get("apply_url", ""),
        )
        item["logo_url"] = f"/api/logo?domain={domain}" if domain else ""
        item["logo_domain"] = domain
    return {
        "profile": profile.model_dump(),
        "total_active_in_db": len(active_jobs),
        "matched_count": len(eligible),
        "blocked_count": len(blocked),
        "jobs": eligible,
        "blocked": blocked,
    }


@app.get("/api/logo")
def api_org_logo(domain: str):
    clean = domain.strip().lower()
    if not is_valid_domain(clean):
        raise HTTPException(status_code=400, detail="Invalid domain")
    repo = get_repo()
    cached = repo.get_cached_logo(clean)
    if not cached:
        # An empty cache row used to mean "never retry". Re-probe occasionally
        # so a provider outage or a newly discovered org can recover.
        now = time.monotonic()
        with _LOGO_MISS_LOCK:
            last_miss = _LOGO_MISS_AT.get(clean)
        if last_miss is None or now - last_miss > _LOGO_MISS_TTL:
            cached = discover_direct_logo(clean)
            if cached:
                repo.save_cached_logo(clean, cached)
                with _LOGO_MISS_LOCK:
                    _LOGO_MISS_AT.pop(clean, None)
            else:
                with _LOGO_MISS_LOCK:
                    _LOGO_MISS_AT[clean] = now
    if not cached:
        raise HTTPException(status_code=404, detail="Logo not found")
    return RedirectResponse(url=cached, status_code=302)


@app.get("/api/logo/image")
def api_org_logo_image(domain: str):
    """Serve logo bytes from the same origin so the browser never depends on a
    third-party favicon host directly (no rate limits, hotlink blocks or CORS)."""
    clean = domain.strip().lower()
    if not is_valid_domain(clean):
        raise HTTPException(status_code=400, detail="Invalid domain")
    now = time.monotonic()
    with _LOGO_IMAGE_LOCK:
        hit = _LOGO_IMAGE_CACHE.get(clean)
    if hit and now - hit[0] < _LOGO_IMAGE_TTL:
        return _logo_image_response(hit[1], hit[2])

    with _LOGO_IMAGE_LOCK:
        last_miss = _LOGO_IMAGE_MISS_AT.get(clean)
    if last_miss is not None and now - last_miss <= _LOGO_IMAGE_MISS_TTL:
        raise HTTPException(
            status_code=404,
            detail="Logo not found",
            headers={"Cache-Control": "public, max-age=300"},
        )

    repo = get_repo()
    for url in _logo_provider_urls(clean, repo):
        downloaded = _download_logo(url)
        if not downloaded:
            continue
        ctype, blob = downloaded
        with _LOGO_IMAGE_LOCK:
            if len(_LOGO_IMAGE_CACHE) >= 256:
                oldest = min(_LOGO_IMAGE_CACHE, key=lambda k: _LOGO_IMAGE_CACHE[k][0])
                _LOGO_IMAGE_CACHE.pop(oldest, None)
            _LOGO_IMAGE_CACHE[clean] = (now, ctype, blob)
        try:
            if repo.get_cached_logo(clean) != url:
                repo.save_cached_logo(clean, url)
        except Exception:
            logger.exception("Could not store the logo source for %s", clean)
        with _LOGO_IMAGE_LOCK:
            _LOGO_IMAGE_MISS_AT.pop(clean, None)
        return _logo_image_response(ctype, blob)

    with _LOGO_IMAGE_LOCK:
        _LOGO_IMAGE_MISS_AT[clean] = now
    raise HTTPException(
        status_code=404,
        detail="Logo not found",
        headers={"Cache-Control": "public, max-age=120"},
    )


def _claim_discovery_slot() -> None:
    global _LAST_DISCOVER_AT
    with _DISCOVER_LOCK:
        now = time.monotonic()
        remaining = _DISCOVER_COOLDOWN - (now - _LAST_DISCOVER_AT)
        if remaining > 0:
            raise HTTPException(
                status_code=429,
                detail=f"Discovery ran recently. Try again in {int(remaining) + 1} seconds.",
            )
        _LAST_DISCOVER_AT = now


def _require_discover_token(request: Request) -> None:
    """Require a bearer token for discovery when DISCOVER_TOKEN is configured."""
    expected = os.getenv("DISCOVER_TOKEN", "")
    if not expected:
        return
    auth = request.headers.get("authorization", "")
    supplied = auth[7:] if auth.lower().startswith("bearer ") else request.headers.get("x-discover-token", "")
    if not secrets.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Discovery requires a valid token.")


def _run_discovery() -> dict:
    """Fetch unseen RSS items, extract structured eligibility, verify, and store."""
    _claim_discovery_slot()
    repo = get_repo()
    try:
        raw_items = fetch_rss_items(DEFAULT_RSS_FEEDS, max_per_feed=15)
        try:
            portal_items = fetch_official_portal_items(max_per_portal=3)
            raw_items = portal_items + raw_items
        except Exception:
            pass
        unseen = [item for item in raw_items if not repo.is_url_seen(item.link)]
        if not unseen:
            return {"message": "No new RSS items found.", "inserted": 0}

        batch_items = unseen[:10]
        enriched = enrich_with_page_text(batch_items)

        engine = GeminiJobEngine()
        batch = engine.extract_from_scraped_items(enriched)
        verifications = verify_batch_concurrently(
            [(job.official_url, job.apply_url) for job in batch.jobs]
        )
        counts = {
            "inserted": 0,
            "updated_extension": 0,
            "duplicate_exact": 0,
            "duplicate_fuzzy": 0,
            "expired": 0,
        }
        for job, verification in zip(batch.jobs, verifications):
            result = repo.upsert_job(
                job,
                source_track="rss",
                trust_level=verification.trust_level,
                verification_note=verification.note,
            )
            counts[result] += 1
        for item in batch_items:
            repo.mark_url_seen(item.link)

        return {
            "message": f"Processed {len(batch_items)} items across {len(DEFAULT_RSS_FEEDS)} feeds.",
            "extracted": len(batch.jobs),
            **counts,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Discovery failed")
        with _DISCOVER_LOCK:
            _LAST_DISCOVER_AT = 0.0
        raise HTTPException(
            status_code=503,
            detail="Discovery is temporarily unavailable. Check the server logs and try again.",
        ) from exc


@app.post("/api/discover")
def api_trigger_discover(request: Request) -> dict:
    """Public discovery trigger (token-protected when DISCOVER_TOKEN is set)."""
    _require_discover_token(request)
    return _run_discovery()


class AlertSubscribeRequest(BaseModel):
    profile_id: str
    telegram_chat_id: str = ""
    email: str = ""
    enabled: bool = True


class AssistantMessage(BaseModel):
    role: str
    content: str


class AssistantChatRequest(BaseModel):
    api_key: str = Field(min_length=1)
    base_url: str = ""
    model: str = ""
    profile_id: str | None = None
    job_id: int | None = None
    messages: list[AssistantMessage] = Field(default_factory=list)


@app.get("/api/upcoming")
def api_upcoming(profile_id: str | None = None) -> dict:
    repo = get_repo()
    if profile_id:
        profile = repo.get_profile(profile_id)
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
        cycles = get_upcoming_for_profile(profile)
    else:
        default_prof = UserProfile(
            name="Visitor",
            age=25,
            degree="AnyGraduate",
            stream="All",
            include_competitive_exams=True,
        )
        cycles = get_upcoming_for_profile(default_prof)
    return {"count": len(cycles), "cycles": cycles}


@app.get("/api/analytics")
def api_analytics() -> dict:
    return get_repo().get_analytics()


@app.get("/api/alerts/{profile_id}")
def api_get_alerts(profile_id: str) -> dict:
    return get_repo().get_alert_subscription(profile_id)


@app.post("/api/alerts/subscribe")
def api_subscribe_alerts(req: AlertSubscribeRequest) -> dict:
    repo = get_repo()
    if not repo.get_profile(req.profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    return repo.save_alert_subscription(
        profile_id=req.profile_id,
        telegram_chat_id=req.telegram_chat_id,
        email=req.email,
        enabled=req.enabled,
    )


@app.post("/api/alerts/test")
def api_test_alerts(req: AlertSubscribeRequest) -> dict:
    repo = get_repo()
    profile = repo.get_profile(req.profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    eligible, _ = explain_jobs_for_profile(profile, repo.get_all_active_jobs())
    digest = format_digest_text(profile.name, eligible, max_items=5)
    results: dict[str, str] = {}
    if req.telegram_chat_id.strip():
        ok, msg = send_telegram_alert(req.telegram_chat_id, digest)
        results["telegram"] = msg if ok else f"Skipped/Failed: {msg}"
    if req.email.strip():
        ok, msg = send_email_alert(
            req.email, f"GovPulse AI — Top Job Matches for {profile.name}", digest
        )
        results["email"] = msg if ok else f"Skipped/Failed: {msg}"
    if not results:
        raise HTTPException(status_code=400, detail="Enter a Telegram Chat ID or Email first.")
    return {"results": results}


@app.post("/api/assistant/chat")
def api_assistant_chat(req: AssistantChatRequest) -> dict:
    repo = get_repo()
    job = repo.get_job_by_id(req.job_id) if req.job_id is not None else None
    profile_obj = repo.get_profile(req.profile_id) if req.profile_id else None
    profile_dict = profile_obj.model_dump() if profile_obj else None
    try:
        return ask_openai_compatible_assistant(
            api_key=req.api_key,
            base_url=req.base_url,
            model=req.model,
            messages=[m.model_dump() for m in req.messages],
            job=job,
            profile=profile_dict,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
