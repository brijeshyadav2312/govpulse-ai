"""The Turso/libsql storage path must behave like the SQLite one."""

from __future__ import annotations

import os
from datetime import date

import pytest

pytest.importorskip("libsql")

from src.db import JobRepository  # noqa: E402
from src.models import JobOpening, UserProfile  # noqa: E402

TODAY = date(2026, 12, 11)


def test_libsql_repository_roundtrip(tmp_path, monkeypatch) -> None:
    # The repository deliberately ignores Turso under pytest so tests never
    # touch a real cloud database. A local libsql file is safe to exercise.
    monkeypatch.delitem(os.environ, "PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setenv("TURSO_DATABASE_URL", str(tmp_path / "turso.db"))
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "")

    repo = JobRepository(tmp_path / "unused.db")
    assert repo.turso_url, "Turso path was not activated"

    job = JobOpening(
        organization="ONGC",
        org_type="PSU",
        state="All India",
        post_title="Graduate Trainee",
        qualification="B.Tech in any discipline",
        last_date="2099-12-31",
        official_url="https://ongcindia.com/careers",
        min_age=21,
        max_age_general=30,
        min_experience_years=0.0,
        eligible_degrees=["BTech"],
        eligible_branches=["All"],
        requires_gate=False,
        is_competitive_exam=False,
    )
    assert repo.upsert_job(job, "test", today=TODAY) == "inserted"
    assert repo.upsert_job(job, "test", today=TODAY) == "duplicate_exact"
    assert len(repo.get_canonical_trust()) == 1

    active = repo.get_all_active_jobs(today=TODAY)
    assert len(active) == 1
    job_id = active[0]["id"]
    assert repo.get_job_by_id(job_id)["organization"] == "ONGC"
    assert repo.get_stats()["pending"] == 1

    assert not repo.is_url_seen("https://ongcindia.com/careers")
    repo.mark_url_seen("https://ongcindia.com/careers")
    assert repo.is_url_seen("https://ongcindia.com/careers")

    assert repo.get_cached_logo("ongcindia.com") is None
    repo.save_cached_logo("ongcindia.com", "https://ongcindia.com/logo.png")
    assert repo.get_cached_logo("ongcindia.com") == "https://ongcindia.com/logo.png"

    saved = repo.save_profile(
        UserProfile(
            name="Turso Tester",
            age=28,
            category="OBC",
            degree="BTech",
            stream="IT_CS",
            experience_years=2,
            interests=["PSU"],
            preferred_states=["All India"],
        )
    )
    loaded = repo.get_profile(saved.profile_id or "")
    assert loaded is not None
    assert loaded.name == "Turso Tester"
    assert loaded.preferred_states == ["All India"]
