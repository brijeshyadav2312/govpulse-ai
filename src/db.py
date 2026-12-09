"""SQLite persistence and multi-layer deduplication for job openings."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from rapidfuzz import fuzz

from src.models import JobOpening, UserProfile

UpsertStatus = Literal["inserted", "updated_extension", "duplicate_exact", "duplicate_fuzzy", "expired"]


def _normalize_text(text: str) -> str:
    """Lowercase and strip punctuation/extra spaces for stable key matching."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def compute_canonical_key(job: JobOpening) -> str:
    """Compute a deterministic hash key for a job opening."""
    org_norm = _normalize_text(job.organization)
    advt_norm = _normalize_text(job.advt_number)
    if advt_norm:
        raw = f"{org_norm}|advt:{advt_norm}"
    else:
        title_norm = _normalize_text(job.post_title)
        date_norm = _normalize_text(job.last_date)
        raw = f"{org_norm}|title:{title_norm}|date:{date_norm}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_deadline(date_str: str) -> date | None:
    """Best-effort parser for common Indian job deadline formats."""
    candidate = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", date_str.strip(), flags=re.IGNORECASE)
    if not candidate:
        return None
    for fmt in (
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%d %b %Y",
        "%d %B %Y",
        "%b %d, %Y",
        "%B %d, %Y",
    ):
        try:
            return datetime.strptime(candidate, fmt).date()
        except ValueError:
            continue
    return None


class JobRepository:
    """Manages SQLite storage, URL caching, and exact + fuzzy deduplication."""

    def __init__(self, db_path: str | Path = "data/jobs.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    canonical_key TEXT UNIQUE NOT NULL,
                    organization TEXT NOT NULL,
                    org_type TEXT NOT NULL,
                    post_title TEXT NOT NULL,
                    role_level TEXT NOT NULL,
                    domains_json TEXT NOT NULL,
                    advt_number TEXT NOT NULL,
                    total_vacancies TEXT NOT NULL,
                    qualification TEXT NOT NULL,
                    age_limit TEXT NOT NULL,
                    salary_or_pay_level TEXT NOT NULL,
                    application_fee TEXT NOT NULL DEFAULT 'As per official notification',
                    selection_process TEXT NOT NULL DEFAULT 'As per official notification',
                    last_date TEXT NOT NULL,
                    official_url TEXT NOT NULL,
                    apply_url TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    source_track TEXT NOT NULL,
                    trust_level TEXT NOT NULL DEFAULT 'UNVERIFIED',
                    verification_note TEXT NOT NULL DEFAULT '',
                    min_age INTEGER NOT NULL DEFAULT 18,
                    max_age_general INTEGER,
                    min_experience_years REAL NOT NULL DEFAULT 0.0,
                    eligible_degrees_json TEXT NOT NULL DEFAULT '["AnyGraduate"]',
                    eligible_branches_json TEXT NOT NULL DEFAULT '["All"]',
                    requires_gate INTEGER NOT NULL DEFAULT 0,
                    is_competitive_exam INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'pending',
                    discovered_at TEXT NOT NULL,
                    posted_at TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
                CREATE INDEX IF NOT EXISTS idx_jobs_discovered ON jobs(discovered_at);

                CREATE TABLE IF NOT EXISTS seen_urls (
                    url TEXT PRIMARY KEY,
                    seen_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_profiles (
                    profile_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    age INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    degree TEXT NOT NULL,
                    stream TEXT NOT NULL,
                    experience_years REAL NOT NULL,
                    has_gate_score INTEGER NOT NULL DEFAULT 0,
                    interests_json TEXT NOT NULL,
                    include_competitive_exams INTEGER NOT NULL DEFAULT 1,
                    preferred_state TEXT NOT NULL DEFAULT 'All India',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS org_logos (
                    domain TEXT PRIMARY KEY,
                    logo_url TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(jobs)").fetchall()
            }
            migrations = {
                "application_fee": "TEXT NOT NULL DEFAULT 'As per official notification'",
                "selection_process": "TEXT NOT NULL DEFAULT 'As per official notification'",
                "trust_level": "TEXT NOT NULL DEFAULT 'UNVERIFIED'",
                "verification_note": "TEXT NOT NULL DEFAULT ''",
                "min_age": "INTEGER NOT NULL DEFAULT 18",
                "max_age_general": "INTEGER",
                "min_experience_years": "REAL NOT NULL DEFAULT 0.0",
                "eligible_degrees_json": "TEXT NOT NULL DEFAULT '[\"AnyGraduate\"]'",
                "eligible_branches_json": "TEXT NOT NULL DEFAULT '[\"All\"]'",
                "requires_gate": "INTEGER NOT NULL DEFAULT 0",
                "is_competitive_exam": "INTEGER NOT NULL DEFAULT 0",
            }
            for col_name, col_def in migrations.items():
                if col_name not in cols:
                    conn.execute(f"ALTER TABLE jobs ADD COLUMN {col_name} {col_def}")

    def is_url_seen(self, url: str) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT 1 FROM seen_urls WHERE url = ?", (url,)).fetchone()
            return row is not None

    def mark_url_seen(self, url: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO seen_urls (url, seen_at) VALUES (?, ?)",
                (url, now),
            )

    def upsert_job(
        self,
        job: JobOpening,
        source_track: str,
        today: date | None = None,
        trust_level: str = "UNVERIFIED",
        verification_note: str = "",
    ) -> UpsertStatus:
        """Insert a job if it is active and not a duplicate."""
        ref_date = today or date.today()
        parsed_deadline = parse_deadline(job.last_date)
        if parsed_deadline is not None and parsed_deadline < ref_date:
            return "expired"

        canonical_key = compute_canonical_key(job)
        now = datetime.now(timezone.utc).isoformat()

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id, last_date, status FROM jobs WHERE canonical_key = ?",
                (canonical_key,),
            ).fetchone()

            if existing is not None:
                if job.is_corrigendum_or_extension and existing["last_date"] != job.last_date:
                    conn.execute(
                        """
                        UPDATE jobs
                        SET last_date = ?, summary = ?, official_url = ?, status = 'pending', discovered_at = ?
                        WHERE id = ?
                        """,
                        (job.last_date, job.summary, job.official_url, now, existing["id"]),
                    )
                    return "updated_extension"
                return "duplicate_exact"

            # Fuzzy check against recent entries to catch cross-portal duplicates
            recent_rows = conn.execute(
                "SELECT organization, post_title, last_date FROM jobs ORDER BY id DESC LIMIT 500"
            ).fetchall()
            org_norm = _normalize_text(job.organization)
            title_norm = _normalize_text(job.post_title)

            for row in recent_rows:
                org_score = fuzz.token_set_ratio(org_norm, _normalize_text(row["organization"]))
                title_score = fuzz.token_sort_ratio(title_norm, _normalize_text(row["post_title"]))
                if org_score >= 85 and title_score >= 85 and not job.is_corrigendum_or_extension:
                    return "duplicate_fuzzy"

            conn.execute(
                """
                INSERT INTO jobs (
                    canonical_key, organization, org_type, post_title, role_level,
                    domains_json, advt_number, total_vacancies, qualification,
                    age_limit, salary_or_pay_level, application_fee, selection_process,
                    last_date, official_url, apply_url, summary, source_track,
                    trust_level, verification_note, min_age, max_age_general,
                    min_experience_years, eligible_degrees_json, eligible_branches_json,
                    requires_gate, is_competitive_exam, status, discovered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    canonical_key,
                    job.organization,
                    job.org_type,
                    job.post_title,
                    job.role_level,
                    json.dumps(job.domains),
                    job.advt_number,
                    job.total_vacancies,
                    job.qualification,
                    job.age_limit,
                    job.salary_or_pay_level,
                    job.application_fee,
                    job.selection_process,
                    job.last_date,
                    job.official_url,
                    job.apply_url or job.official_url,
                    job.summary,
                    source_track,
                    trust_level,
                    verification_note,
                    job.min_age,
                    job.max_age_general,
                    job.min_experience_years,
                    json.dumps(job.eligible_degrees),
                    json.dumps(job.eligible_branches),
                    int(job.requires_gate),
                    int(job.is_competitive_exam),
                    now,
                ),
            )
            return "inserted"

    def get_pending_jobs(self, limit: int = 20, include_unverified: bool = True) -> list[dict]:
        """Fetch unposted jobs ready for WhatsApp Channel publishing."""
        with self._connect() as conn:
            if include_unverified:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE status = 'pending' ORDER BY id ASC LIMIT ?",
                    (limit,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE status = 'pending' AND trust_level IN ('VERIFIED', 'PARTIAL') ORDER BY id ASC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def mark_posted(self, job_id: int) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "UPDATE jobs SET status = 'posted', posted_at = ? WHERE id = ?",
                (now, job_id),
            )

    def get_stats(self) -> dict[str, int]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM jobs GROUP BY status"
            ).fetchall()
            stats = {r["status"]: r["cnt"] for r in rows}
            seen_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM seen_urls").fetchone()["cnt"]
            stats["seen_urls"] = seen_cnt
            return stats

    def get_all_active_jobs(self, today: date | None = None) -> list[dict]:
        """Return all non-expired jobs from the database for personalized matching."""
        ref_date = today or date.today()
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
        active: list[dict] = []
        for r in rows:
            d = dict(r)
            parsed = parse_deadline(d.get("last_date", ""))
            if parsed is not None and parsed < ref_date:
                continue
            active.append(d)
        return active

    def get_job_by_id(self, job_id: int) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return dict(row) if row else None

    def save_profile(self, profile: UserProfile) -> UserProfile:
        pid = profile.profile_id or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_profiles (
                    profile_id, name, age, category, degree, stream,
                    experience_years, has_gate_score, interests_json,
                    include_competitive_exams, preferred_state, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile_id) DO UPDATE SET
                    name = excluded.name,
                    age = excluded.age,
                    category = excluded.category,
                    degree = excluded.degree,
                    stream = excluded.stream,
                    experience_years = excluded.experience_years,
                    has_gate_score = excluded.has_gate_score,
                    interests_json = excluded.interests_json,
                    include_competitive_exams = excluded.include_competitive_exams,
                    preferred_state = excluded.preferred_state,
                    updated_at = excluded.updated_at
                """,
                (
                    pid,
                    profile.name,
                    profile.age,
                    profile.category,
                    profile.degree,
                    profile.stream,
                    profile.experience_years,
                    int(profile.has_gate_score),
                    json.dumps(profile.interests),
                    int(profile.include_competitive_exams),
                    profile.preferred_state,
                    now,
                ),
            )
        return profile.model_copy(update={"profile_id": pid})

    def get_profile(self, profile_id: str) -> UserProfile | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM user_profiles WHERE profile_id = ?", (profile_id,)
            ).fetchone()
        if not row:
            return None
        return UserProfile(
            profile_id=row["profile_id"],
            name=row["name"],
            age=row["age"],
            category=row["category"],
            degree=row["degree"],
            stream=row["stream"],
            experience_years=row["experience_years"],
            has_gate_score=bool(row["has_gate_score"]),
            interests=json.loads(row["interests_json"]),
            include_competitive_exams=bool(row["include_competitive_exams"]),
            preferred_state=row["preferred_state"],
        )

    def get_cached_logo(self, domain: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT logo_url FROM org_logos WHERE domain = ?", (domain,)
            ).fetchone()
            return row["logo_url"] if row else None

    def save_cached_logo(self, domain: str, logo_url: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO org_logos (domain, logo_url, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(domain) DO UPDATE SET
                    logo_url = excluded.logo_url,
                    updated_at = excluded.updated_at
                """,
                (domain, logo_url, now),
            )
