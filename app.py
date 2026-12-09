"""FastAPI web application for the Personalized AI Gov/PSU Job Search Website."""

from __future__ import annotations

import json
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from config.categories import DEFAULT_RSS_FEEDS
from src.db import JobRepository
from src.gemini_engine import GeminiJobEngine
from src.matcher import explain_jobs_for_profile, match_jobs_for_profile
from src.models import JobOpening, UserProfile
from src.rss_fetcher import RawFeedItem, fetch_page_text, fetch_rss_items
from src.verifier import discover_direct_logo, resolve_logo_domain, verify_batch_concurrently

load_dotenv()

DB_PATH = os.getenv("JOBSEARCH_DB_PATH", "data/jobs.db")
WEB_DIR = Path(__file__).parent / "web"

SEED_PATH = Path(__file__).parent / "data" / "seed_jobs.json"


def _load_seed_if_empty(repo: JobRepository) -> int:
    if len(repo.get_all_active_jobs()) > 0 or not SEED_PATH.exists():
        return 0
    try:
        rows = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    except Exception:
        return 0
    inserted = 0
    for r in rows:
        try:
            job = JobOpening(
                organization=r["organization"],
                org_type=r["org_type"],
                post_title=r["post_title"],
                role_level=r["role_level"],
                domains=json.loads(r.get("domains_json") or "[]"),
                advt_number=r.get("advt_number", ""),
                total_vacancies=r.get("total_vacancies", "Not specified"),
                qualification=r["qualification"],
                age_limit=r.get("age_limit", "As per norms"),
                salary_or_pay_level=r.get("salary_or_pay_level", "As per norms"),
                application_fee=r.get("application_fee", "As per official notification"),
                selection_process=r.get("selection_process", "As per official notification"),
                last_date=r["last_date"],
                official_url=r["official_url"],
                apply_url=r.get("apply_url", ""),
                summary=r["summary"],
                min_age=r.get("min_age") or 18,
                max_age_general=r.get("max_age_general"),
                min_experience_years=float(r.get("min_experience_years") or 0.0),
                eligible_degrees=json.loads(r.get("eligible_degrees_json") or '["AnyGraduate"]'),
                eligible_branches=json.loads(r.get("eligible_branches_json") or '["All"]'),
                requires_gate=bool(r.get("requires_gate")),
                is_competitive_exam=bool(r.get("is_competitive_exam")),
            )
            res = repo.upsert_job(
                job,
                source_track=r.get("source_track", "seed"),
                trust_level=r.get("trust_level", "UNVERIFIED"),
                verification_note=r.get("verification_note", ""),
            )
            if res == "inserted":
                inserted += 1
        except Exception:
            continue
    return inserted


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Instant seed from seed_jobs.json on cold start, then background RSS scan."""
    repo = get_repo()
    _load_seed_if_empty(repo)

    def _bg_discover() -> None:
        try:
            if len(get_repo().get_all_active_jobs()) == 0 and (
                os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEYS")
            ):
                api_trigger_discover()
        except Exception:
            pass

    threading.Thread(target=_bg_discover, daemon=True).start()
    yield


app = FastAPI(title="GovPulse AI — Targeted Gov & PSU Job Search", lifespan=lifespan)
app.mount("/fonts", StaticFiles(directory=WEB_DIR / "fonts"), name="fonts")


def get_repo() -> JobRepository:
    return JobRepository(os.getenv("JOBSEARCH_DB_PATH", DB_PATH))


class AskQuestionRequest(BaseModel):
    profile_id: str | None = None
    question: str


@app.get("/")
@app.head("/")
def serve_home() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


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
    if not clean or "/" in clean or " " in clean:
        raise HTTPException(status_code=400, detail="Invalid domain")
    repo = get_repo()
    cached = repo.get_cached_logo(clean)
    if cached is None:
        cached = discover_direct_logo(clean)
        repo.save_cached_logo(clean, cached)
    if not cached:
        raise HTTPException(status_code=404, detail="Logo not found")
    return RedirectResponse(url=cached, status_code=302)


@app.post("/api/jobs/{job_id}/ask")
def api_ask_job_advisor(job_id: int, req: AskQuestionRequest) -> dict:
    repo = get_repo()
    job = repo.get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    profile_summary = "General Indian job applicant"
    if req.profile_id:
        prof = repo.get_profile(req.profile_id)
        if prof:
            profile_summary = (
                f"Name: {prof.name}, Age: {prof.age}, Category: {prof.category}, "
                f"Degree: {prof.degree}, Stream: {prof.stream}, "
                f"Experience: {prof.experience_years} years, GATE: {prof.has_gate_score}"
            )

    try:
        engine = GeminiJobEngine()
        answer = engine.answer_job_question(job, profile_summary, req.question)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"AI Advisor unavailable: {exc}")

    return {"job_id": job_id, "answer": answer}


@app.post("/api/discover")
def api_trigger_discover() -> dict:
    """Fetch unseen RSS items, extract structured eligibility, verify, and store."""
    repo = get_repo()
    raw_items = fetch_rss_items(DEFAULT_RSS_FEEDS, max_per_feed=15)
    unseen = [it for it in raw_items if not repo.is_url_seen(it.link)]
    if not unseen:
        return {"message": "No new RSS items found.", "inserted": 0}

    batch_items = unseen[:10]
    enriched = [
        RawFeedItem(
            source_name=it.source_name,
            title=it.title,
            link=it.link,
            published=it.published,
            summary=it.summary,
            page_text=fetch_page_text(it.link),
        )
        for it in batch_items
    ]
    engine = GeminiJobEngine()
    batch = engine.extract_from_scraped_items(enriched)
    verifications = verify_batch_concurrently(
        [(j.official_url, j.apply_url) for j in batch.jobs]
    )
    counts = {
        "inserted": 0,
        "updated_extension": 0,
        "duplicate_exact": 0,
        "duplicate_fuzzy": 0,
        "expired": 0,
    }
    for job, ver in zip(batch.jobs, verifications):
        res = repo.upsert_job(
            job,
            source_track="rss",
            trust_level=ver.trust_level,
            verification_note=ver.note,
        )
        counts[res] += 1
    for it in batch_items:
        repo.mark_url_seen(it.link)

    return {
        "message": f"Processed {len(batch_items)} items across {len(DEFAULT_RSS_FEEDS)} feeds.",
        **counts,
    }
