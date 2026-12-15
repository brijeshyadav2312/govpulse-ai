"""FastAPI web application for the Personalized AI Gov/PSU Job Search Website."""

from __future__ import annotations

import asyncio
import ctypes
import gc
import json
import logging
import mimetypes
import os
import secrets
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from config.categories import DEFAULT_RSS_FEEDS
from src.db import JobRepository, compute_canonical_key, trust_rank
from src.gemini_engine import GeminiJobEngine
from src.matcher import explain_jobs_for_profile
from src.models import JobOpening, UserProfile, VALID_DEGREES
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

# The Windows mimetypes registry does not know woff2, so StaticFiles would
# serve fonts as application/octet-stream and browsers could drop the preload.
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("font/woff", ".woff")

DB_PATH = os.getenv("JOBSEARCH_DB_PATH", "data/jobs.db")
WEB_DIR = Path(__file__).parent / "web"
DIST_DIR = Path(__file__).parent / "frontend" / "dist"
UI_DIR = DIST_DIR if (DIST_DIR / "index.html").exists() else WEB_DIR
SEED_PATH = Path(__file__).parent / "data" / "seed_jobs.json"

_REPO_CACHE: dict[str, JobRepository] = {}
_REPO_LOCK = threading.Lock()

_DISCOVER_LOCK = threading.Lock()
_DISCOVER_RUN_LOCK = threading.Lock()
_LAST_DISCOVER_AT = 0.0
_DISCOVER_COOLDOWN = float(os.getenv("DISCOVER_COOLDOWN_SECONDS", "300"))
# Feeds overlap (a post appears in both the site-wide and label feeds), and a
# single oversized Gemini call silently drops items. Process a deeper queue in
# small chunks so one bad/blocked source cannot starve the rest.
_DISCOVER_MAX_ITEMS = max(1, int(os.getenv("DISCOVER_MAX_ITEMS", "20")))
_DISCOVER_CHUNK_SIZE = max(1, int(os.getenv("DISCOVER_CHUNK_SIZE", "5")))

_LOGO_MISS_LOCK = threading.Lock()
_LOGO_MISS_AT: dict[str, float] = {}
_LOGO_MISS_TTL = float(os.getenv("LOGO_MISS_TTL_SECONDS", str(6 * 60 * 60)))

# Downloaded logo bytes are cached in-process so repeat views never touch a
# third-party favicon service, and the browser gets a same-origin, immutable URL.
# The cache is byte-budgeted: a public endpoint must not be able to pin hundreds
# of megabytes of favicons in a 512 MB Render instance.
_LOGO_IMAGE_CACHE: dict[str, tuple[float, str, bytes]] = {}
_LOGO_IMAGE_LOCK = threading.Lock()
_LOGO_IMAGE_MISS_AT: dict[str, float] = {}
_LOGO_IMAGE_TTL = float(os.getenv("LOGO_IMAGE_TTL_SECONDS", str(7 * 24 * 60 * 60)))
_LOGO_IMAGE_MISS_TTL = float(os.getenv("LOGO_IMAGE_MISS_TTL_SECONDS", str(6 * 60 * 60)))
_LOGO_IMAGE_MAX_BYTES = 512 * 1024
_LOGO_IMAGE_CACHE_BUDGET = max(
    _LOGO_IMAGE_MAX_BYTES, int(os.getenv("LOGO_IMAGE_CACHE_MAX_BYTES", str(16 * 1024 * 1024)))
)
_LOGO_IMAGE_CACHE_ENTRIES = max(8, int(os.getenv("LOGO_IMAGE_CACHE_MAX_ENTRIES", "96")))
# Domain -> miss-time maps are filled from user input, so they need a ceiling too.
_LOGO_MISS_MAX_ENTRIES = max(64, int(os.getenv("LOGO_MISS_MAX_ENTRIES", "1024")))
_LOGO_FETCH_TIMEOUT = float(os.getenv("LOGO_FETCH_TIMEOUT_SECONDS", "2.5"))
# A job grid asks for every logo at once. Without a gate each request opened its
# own outbound client (and TLS buffers) at the same time, which is the largest
# memory/thread burst an ordinary page load can cause.
_LOGO_FETCH_CONCURRENCY = max(1, int(os.getenv("LOGO_FETCH_CONCURRENCY", "4")))
_LOGO_FETCH_WAIT = float(os.getenv("LOGO_FETCH_WAIT_SECONDS", "1.5"))
_LOGO_FETCH_SEMAPHORE = threading.BoundedSemaphore(_LOGO_FETCH_CONCURRENCY)
_LOGO_FETCH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126 Safari/537.36"
    )
}


def _prune_misses(misses: dict[str, float], limit: int = _LOGO_MISS_MAX_ENTRIES) -> None:
    """Drop the oldest entries once a miss map grows past its ceiling.

    The caller must already hold the matching lock.
    """
    overflow = len(misses) - limit
    if overflow <= 0:
        return
    for key in sorted(misses, key=misses.get)[:overflow]:
        misses.pop(key, None)


def _cache_logo_image(domain: str, content_type: str, blob: bytes, now: float) -> None:
    """Store logo bytes while keeping the cache inside its byte budget."""
    if len(blob) > _LOGO_IMAGE_CACHE_BUDGET:
        return
    with _LOGO_IMAGE_LOCK:
        _LOGO_IMAGE_CACHE[domain] = (now, content_type, blob)
        total = sum(len(entry[2]) for entry in _LOGO_IMAGE_CACHE.values())
        while (
            total > _LOGO_IMAGE_CACHE_BUDGET
            or len(_LOGO_IMAGE_CACHE) > _LOGO_IMAGE_CACHE_ENTRIES
        ):
            oldest = min(_LOGO_IMAGE_CACHE, key=lambda key: _LOGO_IMAGE_CACHE[key][0])
            total -= len(_LOGO_IMAGE_CACHE.pop(oldest)[2])


def _rss_mb() -> float | None:
    """Resident set size in MB (Linux/proc only); used to log scan memory."""
    try:
        with open("/proc/self/statm", encoding="ascii") as fh:
            pages = int(fh.read().split()[1])
        return pages * os.sysconf("SC_PAGE_SIZE") / 1048576
    except Exception:
        return None


def _release_free_memory() -> None:
    """Drop cyclic garbage and hand freed heap pages back to the OS.

    A scan parses dozens of feed documents and page bodies, then releases them.
    glibc keeps those pages in per-thread arenas by default, so RSS stays at the
    scan's high-water mark long after the live heap shrinks. On a 512 MB Render
    instance that is exactly the memory the platform counts and kills for.
    ``malloc_trim`` is Linux-only; elsewhere this is just a ``gc.collect()``.
    """
    gc.collect()
    if not sys.platform.startswith("linux"):
        return
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        logger.debug("malloc_trim unavailable", exc_info=True)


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
    if os.getenv("PYTEST_CURRENT_TEST") and len(repo.get_all_active_jobs()) > 0:
        return 0
    if not SEED_PATH.exists():
        return 0
    try:
        rows = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    except Exception:
        logger.exception("Could not read %s", SEED_PATH)
        return 0
    inserted = 0
    # On Turso every upsert is a network round-trip, so do not re-submit rows
    # that are already stored at the same or better trust level. The seed still
    # adds newly verified jobs and upgrades rows that were only PARTIAL.
    stored_trust = repo.get_canonical_trust()
    for row in rows:
        try:
            job = JobOpening(
                organization=row["organization"],
                org_type=row["org_type"],
                state=row.get("state", "All India"),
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
            canonical_key = compute_canonical_key(job)
            incoming_trust = row.get("trust_level", "UNVERIFIED")
            stored_level = stored_trust.get(canonical_key)
            if stored_level is not None and trust_rank(stored_level) >= trust_rank(incoming_trust):
                continue
            result = repo.upsert_job(
                job,
                source_track=row.get("source_track", "seed"),
                trust_level=incoming_trust,
                verification_note=row.get("verification_note", ""),
            )
            if result == "inserted":
                inserted += 1
                stored_trust[canonical_key] = incoming_trust
        except Exception:
            logger.exception("Skipping invalid seed job")
    return inserted


_SSE_LOCK = threading.Lock()
_SSE_SUBSCRIBERS: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue[str]]] = set()
# Browsers reconnect aggressively; without a ceiling a stuck tab farm can pin one
# queue, task and loop reference per connection for the life of the instance.
_SSE_MAX_SUBSCRIBERS = max(1, int(os.getenv("SSE_MAX_SUBSCRIBERS", "96")))


def _broadcast_event(event_type: str, payload: dict) -> None:
    """Push a Server-Sent Event to all connected browser clients."""
    msg = f"event: {event_type}\ndata: {json.dumps(payload)}\n\n"
    with _SSE_LOCK:
        targets = list(_SSE_SUBSCRIBERS)
    for loop, queue in targets:
        try:
            loop.call_soon_threadsafe(queue.put_nowait, msg)
        except Exception:
            pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Instant seed from seed_jobs.json on cold start, plus periodic background scan."""
    repo = get_repo()
    _load_seed_if_empty(repo)
    stop_event = threading.Event()

    def _bg_loop() -> None:
        # Tests must never hit the live feeds or burn Gemini quota.
        try:
            if (
                not os.getenv("PYTEST_CURRENT_TEST")
                and len(get_repo().get_all_active_jobs()) < 5
                and (os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEYS"))
            ):
                _run_discovery(already_claimed=False)
        except Exception:
            logger.exception("Initial background discovery failed")

        interval = int(os.getenv("AUTO_SCAN_INTERVAL_SECONDS", "3600"))
        if interval <= 0 or os.getenv("PYTEST_CURRENT_TEST"):
            return
        while not stop_event.wait(interval):
            try:
                if os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEYS"):
                    _run_discovery(already_claimed=False)
            except HTTPException:
                pass
            except Exception:
                logger.exception("Periodic auto-scan failed")

    threading.Thread(target=_bg_loop, daemon=True).start()
    yield
    stop_event.set()


app = FastAPI(title="GovPulse AI — Targeted Gov & PSU Job Search", lifespan=lifespan)
if (DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")
app.mount(
    "/fonts",
    StaticFiles(directory=UI_DIR / "fonts" if (UI_DIR / "fonts").exists() else WEB_DIR / "fonts"),
    name="fonts",
)


def get_repo() -> JobRepository:
    path = os.getenv("JOBSEARCH_DB_PATH", DB_PATH)
    with _REPO_LOCK:
        repo = _REPO_CACHE.get(path)
        if repo is None:
            repo = JobRepository(path)
            _REPO_CACHE[path] = repo
        return repo


# Render pings /api/stats as the health check. Loading and re-checking every row
# on each ping was pure waste (and on Turso, a fresh TLS connection each time).
_ACTIVE_COUNT_TTL = float(os.getenv("ACTIVE_COUNT_CACHE_SECONDS", "60"))
_ACTIVE_COUNT_LOCK = threading.Lock()
_ACTIVE_COUNT_CACHE: dict[str, tuple[float, int]] = {}


def _cached_active_count(repo: JobRepository) -> int:
    key = str(repo.db_path)
    now = time.monotonic()
    with _ACTIVE_COUNT_LOCK:
        hit = _ACTIVE_COUNT_CACHE.get(key)
    if hit is not None and now - hit[0] < _ACTIVE_COUNT_TTL:
        return hit[1]
    count = len(repo.get_all_active_jobs())
    with _ACTIVE_COUNT_LOCK:
        _ACTIVE_COUNT_CACHE[key] = (now, count)
    return count


def _invalidate_active_count() -> None:
    with _ACTIVE_COUNT_LOCK:
        _ACTIVE_COUNT_CACHE.clear()


@app.get("/")
@app.head("/")
def serve_home() -> FileResponse:
    return FileResponse(UI_DIR / "index.html")


@app.get("/robots.txt", include_in_schema=False)
def serve_robots() -> Response:
    return Response(
        "User-agent: *\nAllow: /\n",
        media_type="text/plain",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon() -> FileResponse:
    return FileResponse(
        UI_DIR / "favicon.ico",
        media_type="image/x-icon",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/govpulse-logo.png", include_in_schema=False)
def serve_brand_logo() -> FileResponse:
    return FileResponse(
        UI_DIR / "govpulse-logo.png",
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/apple-touch-icon.png", include_in_schema=False)
def serve_apple_icon() -> FileResponse:
    return FileResponse(
        UI_DIR / "apple-touch-icon.png",
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/api/stats")
@app.head("/api/stats")
def api_stats() -> dict:
    repo = get_repo()
    return {
        "stats": repo.get_stats(),
        "active_jobs_count": _cached_active_count(repo),
        "process_rss_mb": _rss_mb(),
    }


@app.post("/api/profile", response_model=UserProfile)
def api_save_profile(profile: UserProfile) -> UserProfile:
    if profile.degree not in VALID_DEGREES:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Unsupported degree '{profile.degree}'. "
                f"Choose one of: {', '.join(sorted(VALID_DEGREES))}."
            ),
        )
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
                    _prune_misses(_LOGO_MISS_AT)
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
    if not _LOGO_FETCH_SEMAPHORE.acquire(timeout=_LOGO_FETCH_WAIT):
        # The page can render without this icon; do not queue request threads
        # behind a slow provider.
        raise HTTPException(
            status_code=404,
            detail="Logo not found",
            headers={"Cache-Control": "public, max-age=30"},
        )
    try:
        for url in _logo_provider_urls(clean, repo):
            downloaded = _download_logo(url)
            if not downloaded:
                continue
            ctype, blob = downloaded
            _cache_logo_image(clean, ctype, blob, now)
            try:
                if repo.get_cached_logo(clean) != url:
                    repo.save_cached_logo(clean, url)
            except Exception:
                logger.exception("Could not store the logo source for %s", clean)
            with _LOGO_IMAGE_LOCK:
                _LOGO_IMAGE_MISS_AT.pop(clean, None)
            return _logo_image_response(ctype, blob)
    finally:
        _LOGO_FETCH_SEMAPHORE.release()

    with _LOGO_IMAGE_LOCK:
        _LOGO_IMAGE_MISS_AT[clean] = now
        _prune_misses(_LOGO_IMAGE_MISS_AT)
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


def _dedupe_unseen(items):
    """Collapse duplicate URLs before spending a Gemini slot on the same post."""
    seen: set[str] = set()
    unique = []
    for item in items:
        if item.link in seen:
            continue
        seen.add(item.link)
        unique.append(item)
    return unique


def _run_discovery(already_claimed: bool = False) -> dict:
    """Fetch unseen RSS items, extract structured eligibility, verify, and store."""
    if not already_claimed:
        _claim_discovery_slot()
    # Two overlapping scans roughly double a scan's transient memory. The cron
    # trigger and the in-process auto-scan used to be able to overlap when a
    # slow scan outlived the cooldown window.
    if not _DISCOVER_RUN_LOCK.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail="A discovery scan is already running. Try again shortly.",
        )
    try:
        return _discover_once()
    finally:
        _DISCOVER_RUN_LOCK.release()
        _release_free_memory()


def _discover_once() -> dict:
    repo = get_repo()
    start_rss = _rss_mb()
    if start_rss is not None:
        logger.info("Discovery started; RSS %.0f MB", start_rss)
    try:
        raw_items = fetch_rss_items(DEFAULT_RSS_FEEDS, max_per_feed=15)
        unseen = _dedupe_unseen(
            item for item in raw_items if not repo.is_url_seen(item.link)
        )
        if not unseen:
            res = {"message": "No new RSS items found.", "inserted": 0}
            _broadcast_event("scan_complete", res)
            return res

        batch_items = unseen[:_DISCOVER_MAX_ITEMS]
        enriched = enrich_with_page_text(batch_items)

        engine = GeminiJobEngine()
        counts = {
            "inserted": 0,
            "updated_extension": 0,
            "duplicate_exact": 0,
            "duplicate_fuzzy": 0,
            "expired": 0,
        }
        processed = 0
        extracted = 0
        failed_chunks = 0
        for offset in range(0, len(enriched), _DISCOVER_CHUNK_SIZE):
            chunk = enriched[offset : offset + _DISCOVER_CHUNK_SIZE]
            try:
                batch = engine.extract_from_scraped_items(chunk)
                verifications = verify_batch_concurrently(
                    [(job.official_url, job.apply_url) for job in batch.jobs]
                )
            except Exception:
                # Leave this chunk unseen so the next run retries it instead of
                # permanently dropping notices when Gemini is rate limited.
                failed_chunks += 1
                logger.exception(
                    "Discovery chunk failed; leaving %d items unseen", len(chunk)
                )
                continue
            extracted += len(batch.jobs)
            for job, verification in zip(batch.jobs, verifications):
                result = repo.upsert_job(
                    job,
                    source_track="rss",
                    trust_level=verification.trust_level,
                    verification_note=verification.note,
                )
                counts[result] += 1
            for item in chunk:
                repo.mark_url_seen(item.link)
            processed += len(chunk)

        _invalidate_active_count()
        end_rss = _rss_mb()
        if start_rss is not None and end_rss is not None:
            logger.info(
                "Discovery finished: %d items, %d inserted; RSS %.0f -> %.0f MB",
                processed,
                counts["inserted"],
                start_rss,
                end_rss,
            )
        result_payload = {
            "message": (
                f"Processed {processed} of {len(batch_items)} items across "
                f"{len(DEFAULT_RSS_FEEDS)} feeds."
            ),
            "extracted": extracted,
            "failed_chunks": failed_chunks,
            **counts,
        }
        _broadcast_event("scan_complete", result_payload)
        if counts["inserted"] > 0 or counts["updated_extension"] > 0:
            _broadcast_event("jobs_updated", result_payload)
        return result_payload
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Discovery failed")
        with _DISCOVER_LOCK:
            _LAST_DISCOVER_AT = 0.0
        _broadcast_event("scan_error", {"detail": "Discovery failed. Try again shortly."})
        raise HTTPException(
            status_code=503,
            detail="Discovery is temporarily unavailable. Check the server logs and try again.",
        ) from exc


@app.get("/api/events")
async def api_events(request: Request) -> StreamingResponse:
    """Server-Sent Events stream notifying connected tabs of new jobs in real time."""
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[str] = asyncio.Queue(maxsize=32)
    entry = (loop, queue)
    with _SSE_LOCK:
        if len(_SSE_SUBSCRIBERS) >= _SSE_MAX_SUBSCRIBERS:
            raise HTTPException(
                status_code=503,
                detail="Too many live event streams. Reload to reconnect.",
            )
        _SSE_SUBSCRIBERS.add(entry)

    async def _gen():
        try:
            yield "event: connected\ndata: {\"ok\": true}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield msg
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            with _SSE_LOCK:
                _SSE_SUBSCRIBERS.discard(entry)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/discover")
def api_trigger_discover(request: Request, background: bool = False) -> dict:
    """Public discovery trigger (token-protected when DISCOVER_TOKEN is set)."""
    _require_discover_token(request)
    if background:
        _claim_discovery_slot()
        threading.Thread(
            target=lambda: _run_discovery(already_claimed=True),
            daemon=True,
        ).start()
        return {"status": "started", "message": "Scanning feeds in background…"}
    return _run_discovery()
