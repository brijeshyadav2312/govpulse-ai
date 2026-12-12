"""SQLite persistence and multi-layer deduplication for job openings."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sqlite3
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from rapidfuzz import fuzz

from config.states import ALL_INDIA, infer_state
from src.models import (
    JobOpening,
    UserProfile,
    reconcile_eligible_degrees,
    reconcile_job_state,
)
from src.verifier import sanitize_official_urls

UpsertStatus = Literal[
    "inserted",
    "updated_extension",
    "duplicate_exact",
    "duplicate_fuzzy",
    "expired",
    "skipped_third_party",
]

_TRUST_RANK = {"UNVERIFIED": 0, "PARTIAL": 1, "VERIFIED": 2}


def trust_rank(level: str) -> int:
    """Public trust ordering, so callers can compare levels without internals."""
    return _TRUST_RANK.get(str(level or ""), 0)

# Tokens that do not identify a specific post. They are ignored when checking
# whether two titles describe the same recruitment or two different exams.
_TITLE_STOPWORDS: frozenset[str] = frozenset(
    """
    a an and the of for to in on at by with from as is are be this that these those
    recruitment recruitments job jobs vacancy vacancies post posts opening openings
    notification notifications advertisement advertisements advt notice notices
    online form apply application applications latest new update updates
    india indian government govt gov psu central state semi autonomous
    various regular contract contractual temporary permanent
    limited ltd corporation corporate company co
    department dept ministry office authority board commission council
    service services officer officers manager managers management
    executive executives trainee trainees engineer engineers engineering
    technical technology specialist specialists assistant assistants
    deputy senior junior chief head lead grade level scale pay cadre general
    upsc ssc ibps sbi rbi rrb ntpc lic nabard sebi isro drdo barc bel bhel
    iocl ongc gail sail pgcil hal nic cdac nielit
    """.split()
)

_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


def _normalize_text(text: str) -> str:
    """Lowercase and strip punctuation/extra spaces for stable key matching."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _title_distinctive_tokens(title: str, organization: str) -> set[str]:
    tokens = set(_normalize_text(title).split())
    tokens -= set(_normalize_text(organization).split())
    return {
        token
        for token in tokens
        if token not in _TITLE_STOPWORDS and not token.isdigit()
    }


def _years_in(text: str) -> set[str]:
    return set(_YEAR_RE.findall(text))


def _is_fuzzy_duplicate(job: JobOpening, row_org: str, row_title: str) -> bool:
    """Return True only when two notices look like the *same* recruitment.

    The old implementation compared organization + title alone, which collapsed
    distinct exams (SSC CGL vs SSC CHSL) and annual cycles (CGL 2026 vs 2027).
    """
    org_score = fuzz.token_set_ratio(_normalize_text(job.organization), _normalize_text(row_org))
    title_score = fuzz.token_sort_ratio(_normalize_text(job.post_title), _normalize_text(row_title))
    if org_score < 85 or title_score < 85:
        return False

    job_years = _years_in(job.post_title)
    row_years = _years_in(row_title)
    if job_years and row_years and job_years.isdisjoint(row_years):
        return False

    job_tokens = _title_distinctive_tokens(job.post_title, job.organization)
    row_tokens = _title_distinctive_tokens(row_title, row_org)
    if job_tokens and row_tokens:
        # Require the distinctive words to substantially overlap. Without this,
        # two posts that only share generic words (e.g. "SSC Junior Engineer
        # Civil" vs "... Mechanical") would still be merged.
        overlap = len(job_tokens & row_tokens) / len(job_tokens | row_tokens)
        if overlap < 0.75:
            return False
    return True


def compute_canonical_key(job: JobOpening) -> str:
    """Compute a deterministic hash key for a job opening.

    The post title is always part of the key: one advertisement commonly covers
    several posts, and using only the advertisement number would silently drop
    every post after the first.
    """
    org_norm = _normalize_text(job.organization)
    title_norm = _normalize_text(job.post_title)
    advt_norm = _normalize_text(job.advt_number)
    if advt_norm:
        raw = f"{org_norm}|title:{title_norm}|advt:{advt_norm}"
    else:
        date_norm = _normalize_text(job.last_date)
        raw = f"{org_norm}|title:{title_norm}|date:{date_norm}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_deadline(date_str: str) -> date | None:
    """Best-effort parser for common Indian job deadline formats."""
    text = str(date_str or "").strip()
    if not text:
        return None
    candidate = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", text, flags=re.IGNORECASE)
    candidate = candidate.replace(",", " ").strip()
    candidate = re.sub(r"\s+", " ", candidate)

    for fmt in (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%d %b %Y",
        "%d %B %Y",
        "%b %d %Y",
        "%B %d %Y",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%d %b, %Y",
        "%d %B, %Y",
        "%b %d, %Y",
        "%B %d, %Y",
        "%d/%m/%y",
        "%d-%m-%y",
        "%d.%m.%y",
        "%d %b %y",
        "%d %B %y",
    ):
        try:
            return datetime.strptime(candidate, fmt).date()
        except ValueError:
            continue

    # Last resort: pull an ISO date out of a longer string such as
    # "Last date: 2026-12-31 (till 23:59)".
    match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if match:
        try:
            return datetime.strptime(match.group(1), "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def _normalise_bool(value: bool) -> int:
    return 1 if value else 0


def _load_json(value: object, default):
    try:
        return json.loads(value) if value else default
    except (TypeError, ValueError):
        return default


class _LibsqlCursor:
    """Wrap a libsql cursor so rows support dict/key access like sqlite3.Row."""

    def __init__(self, cursor) -> None:
        self._cursor = cursor

    def _to_row(self, row):
        if row is None:
            return None
        cols = [d[0] for d in (self._cursor.description or ())]
        return dict(zip(cols, row))

    def fetchone(self):
        return self._to_row(self._cursor.fetchone())

    def fetchall(self) -> list[dict]:
        rows = self._cursor.fetchall()
        cols = [d[0] for d in (self._cursor.description or ())]
        return [dict(zip(cols, r)) for r in rows]


class _LibsqlConn:
    """Context-managed wrapper around a libsql Connection."""

    def __init__(self, conn) -> None:
        self._conn = conn

    def execute(self, sql: str, params=()):
        return _LibsqlCursor(self._conn.execute(sql, params))

    def executescript(self, script: str) -> None:
        self._conn.executescript(script)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, _exc, _tb) -> None:
        try:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._conn.close()


class JobRepository:
    """Manages SQLite/Turso storage, URL caching, and exact + fuzzy deduplication."""

    def __init__(self, db_path: str | Path = "data/jobs.db") -> None:
        self.db_path = Path(db_path)
        self.turso_url = (
            ""
            if os.getenv("PYTEST_CURRENT_TEST")
            else os.getenv("TURSO_DATABASE_URL", "").strip()
        )
        self.turso_token = os.getenv("TURSO_AUTH_TOKEN", "").strip()
        if not self.turso_url:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self):
        if self.turso_url:
            import libsql

            raw = libsql.connect(self.turso_url, auth_token=self.turso_token)
            return _LibsqlConn(raw)
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            if not self.turso_url:
                conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    canonical_key TEXT UNIQUE NOT NULL,
                    organization TEXT NOT NULL,
                    org_type TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'All India',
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
                CREATE INDEX IF NOT EXISTS idx_jobs_org ON jobs(organization);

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
                    has_diploma INTEGER NOT NULL DEFAULT 0,
                    interests_json TEXT NOT NULL,
                    include_competitive_exams INTEGER NOT NULL DEFAULT 1,
                    preferred_states_json TEXT NOT NULL DEFAULT '["All India"]',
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
                "state": "TEXT NOT NULL DEFAULT 'All India'",
            }
            for col_name, col_def in migrations.items():
                if col_name not in cols:
                    conn.execute(f"ALTER TABLE jobs ADD COLUMN {col_name} {col_def}")

            profile_cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(user_profiles)").fetchall()
            }
            if "preferred_states_json" not in profile_cols:
                conn.execute(
                    "ALTER TABLE user_profiles ADD COLUMN preferred_states_json "
                    "TEXT NOT NULL DEFAULT '[\"All India\"]'"
                )
            if "has_diploma" not in profile_cols:
                conn.execute(
                    "ALTER TABLE user_profiles ADD COLUMN has_diploma "
                    "INTEGER NOT NULL DEFAULT 0"
                )

            # Existing state-government rows predate the state column. Fill only
            # rows we can identify confidently; leave everything else as
            # All India so no notice is hidden by a guessed preference.
            for row in conn.execute(
                "SELECT id, organization, post_title, official_url, state "
                "FROM jobs WHERE org_type = 'State Gov'"
            ).fetchall():
                if row["state"] not in (None, "", ALL_INDIA):
                    continue
                inferred = infer_state(
                    row["organization"],
                    row["post_title"],
                    row["official_url"],
                    "State Gov",
                )
                if inferred != ALL_INDIA:
                    conn.execute(
                        "UPDATE jobs SET state = ? WHERE id = ?",
                        (inferred, row["id"]),
                    )

            # Reconcile degree tags and state scope for existing rows so Master's/PG
            # posts never show as 'AnyGraduate' and national bodies stay 'All India'.
            for row in conn.execute(
                "SELECT id, org_type, state, organization, post_title, official_url, "
                "qualification, eligible_degrees_json FROM jobs"
            ).fetchall():
                cur_degs = _load_json(row["eligible_degrees_json"], ["AnyGraduate"])
                new_degs = reconcile_eligible_degrees(row["qualification"], cur_degs)
                new_state = reconcile_job_state(
                    row["org_type"],
                    row["state"] or ALL_INDIA,
                    row["organization"],
                    row["post_title"],
                    row["official_url"],
                )
                if new_degs != cur_degs or new_state != (row["state"] or ALL_INDIA):
                    conn.execute(
                        "UPDATE jobs SET eligible_degrees_json = ?, state = ? WHERE id = ?",
                        (json.dumps(new_degs), new_state, row["id"]),
                    )

            # Quarantine notices whose only links are aggregators/social/drive:
            # they can never be shown or matched, and used to inflate stats.
            for row in conn.execute(
                "SELECT id, official_url, apply_url, status FROM jobs"
            ).fetchall():
                off, _app = sanitize_official_urls(row["official_url"], row["apply_url"])
                if not off and row["status"] != "rejected_third_party":
                    conn.execute(
                        "UPDATE jobs SET status = 'rejected_third_party' WHERE id = ?",
                        (row["id"],),
                    )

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

    def _apply_job_update(
        self,
        conn: sqlite3.Connection,
        job_id: int,
        job: JobOpening,
        trust_level: str,
        verification_note: str,
        requeue: bool = False,
    ) -> None:
        extra_sql = ""
        params: list[object] = [
            job.organization,
            job.org_type,
            job.state,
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
            trust_level,
            verification_note,
            job.min_age,
            job.max_age_general,
            job.min_experience_years,
            json.dumps(job.eligible_degrees),
            json.dumps(job.eligible_branches),
            _normalise_bool(job.requires_gate),
            _normalise_bool(job.is_competitive_exam),
        ]
        if requeue:
            extra_sql = ", status = 'pending', discovered_at = ?"
            params.append(datetime.now(timezone.utc).isoformat())
        params.append(job_id)
        conn.execute(
            f"""
            UPDATE jobs
            SET organization = ?, org_type = ?, state = ?, post_title = ?, role_level = ?,
                domains_json = ?, advt_number = ?, total_vacancies = ?, qualification = ?,
                age_limit = ?, salary_or_pay_level = ?, application_fee = ?, selection_process = ?,
                last_date = ?, official_url = ?, apply_url = ?, summary = ?,
                trust_level = ?, verification_note = ?, min_age = ?, max_age_general = ?,
                min_experience_years = ?, eligible_degrees_json = ?, eligible_branches_json = ?,
                requires_gate = ?, is_competitive_exam = ?
                {extra_sql}
            WHERE id = ?
            """,
            tuple(params),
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

        off, app = sanitize_official_urls(job.official_url, job.apply_url)
        if not off:
            return "skipped_third_party"
        if off != job.official_url or app != job.apply_url:
            job = job.model_copy(update={"official_url": off, "apply_url": app})

        if job.state == ALL_INDIA and job.org_type == "State Gov":
            inferred = infer_state(
                job.organization, job.post_title, job.official_url, job.org_type
            )
            if inferred != ALL_INDIA:
                job = job.model_copy(update={"state": inferred})

        canonical_key = compute_canonical_key(job)
        now = datetime.now(timezone.utc).isoformat()

        with self._connect() as conn:
            existing = conn.execute(
                """
                SELECT id, last_date, status, trust_level, verification_note
                FROM jobs WHERE canonical_key = ?
                """,
                (canonical_key,),
            ).fetchone()

            if existing is not None:
                new_rank = _TRUST_RANK.get(trust_level, 0)
                old_rank = _TRUST_RANK.get(existing["trust_level"], 0)
                final_trust = trust_level if new_rank >= old_rank else existing["trust_level"]
                final_note = (
                    verification_note if new_rank >= old_rank else existing["verification_note"]
                )
                if job.is_corrigendum_or_extension and existing["last_date"] != job.last_date:
                    # A corrigendum/extension is authoritative for the deadline even
                    # when the incoming record carries a lower trust level, so always
                    # apply it while preserving the best trust metadata we have.
                    self._apply_job_update(
                        conn,
                        existing["id"],
                        job,
                        final_trust,
                        final_note,
                        requeue=True,
                    )
                    return "updated_extension"
                if new_rank > old_rank:
                    # Only refresh metadata when the new source is more trustworthy;
                    # re-seeing the same record from a sparser feed must not blank
                    # fields like salary back to their defaults.
                    self._apply_job_update(
                        conn,
                        existing["id"],
                        job,
                        final_trust,
                        final_note,
                        requeue=False,
                    )
                return "duplicate_exact"

            # Fuzzy check against recent entries to catch cross-portal duplicates.
            # This must not collapse distinct exams or different annual cycles.
            recent_rows = conn.execute(
                "SELECT organization, post_title FROM jobs ORDER BY id DESC LIMIT 500"
            ).fetchall()
            for row in recent_rows:
                if _is_fuzzy_duplicate(job, row["organization"], row["post_title"]):
                    return "duplicate_fuzzy"

            conn.execute(
                """
                INSERT INTO jobs (
                    canonical_key, organization, org_type, state, post_title, role_level,
                    domains_json, advt_number, total_vacancies, qualification,
                    age_limit, salary_or_pay_level, application_fee, selection_process,
                    last_date, official_url, apply_url, summary, source_track,
                    trust_level, verification_note, min_age, max_age_general,
                    min_experience_years, eligible_degrees_json, eligible_branches_json,
                    requires_gate, is_competitive_exam, status, discovered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    canonical_key,
                    job.organization,
                    job.org_type,
                    job.state,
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
                    _normalise_bool(job.requires_gate),
                    _normalise_bool(job.is_competitive_exam),
                    now,
                ),
            )
            return "inserted"

    def get_stats(self) -> dict[str, int]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM jobs GROUP BY status"
            ).fetchall()
            stats = {r["status"]: r["cnt"] for r in rows}
            seen_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM seen_urls").fetchone()["cnt"]
            stats["seen_urls"] = seen_cnt
            return stats

    def get_canonical_trust(self) -> dict[str, str]:
        """Map stored canonical keys to their trust level for seed sync decisions."""
        with self._connect() as conn:
            rows = conn.execute("SELECT canonical_key, trust_level FROM jobs").fetchall()
        return {
            str(r["canonical_key"]): str(r["trust_level"] or "UNVERIFIED")
            for r in rows
            if r["canonical_key"]
        }

    def get_all_active_jobs(self, today: date | None = None) -> list[dict]:
        """Return all non-expired, matchable jobs from the database."""
        ref_date = today or date.today()
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
        active: list[dict] = []
        for r in rows:
            d = dict(r)
            parsed = parse_deadline(d.get("last_date", ""))
            if parsed is not None and parsed < ref_date:
                continue
            # Rows whose only links are aggregators/social/drive can never be
            # shown or matched, so they must not inflate active counts either.
            off, _app = sanitize_official_urls(
                d.get("official_url", ""), d.get("apply_url", "")
            )
            if not off:
                continue
            d["date_unknown"] = parsed is None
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
                    experience_years, has_gate_score, has_diploma, interests_json,
                    preferred_states_json, include_competitive_exams, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile_id) DO UPDATE SET
                    name = excluded.name,
                    age = excluded.age,
                    category = excluded.category,
                    degree = excluded.degree,
                    stream = excluded.stream,
                    experience_years = excluded.experience_years,
                    has_gate_score = excluded.has_gate_score,
                    has_diploma = excluded.has_diploma,
                    interests_json = excluded.interests_json,
                    preferred_states_json = excluded.preferred_states_json,
                    include_competitive_exams = excluded.include_competitive_exams,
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
                    int(profile.has_diploma),
                    json.dumps(profile.interests),
                    json.dumps(profile.preferred_states),
                    int(profile.include_competitive_exams),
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
            has_diploma=bool(row["has_diploma"]) if "has_diploma" in row.keys() else False,
            interests=_load_json(row["interests_json"], []),
            preferred_states=_load_json(row["preferred_states_json"], ["All India"]),
            include_competitive_exams=bool(row["include_competitive_exams"]),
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
