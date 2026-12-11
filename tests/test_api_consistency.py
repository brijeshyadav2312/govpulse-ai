"""API consistency and data-hygiene regression tests.

Covers the audit findings: third-party-only notices must never inflate active
counts, legacy profile values must sanitise instead of breaking, and the static
surface must serve correct MIME types.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from app import app
from src.db import JobRepository
from src.models import JobOpening


def _job(**overrides) -> JobOpening:
    data = dict(
        organization="ONGC",
        org_type="PSU",
        post_title="Graduate Trainee (Engineering)",
        role_level="Officer",
        domains=["Mechanical"],
        qualification="B.E./B.Tech",
        last_date="2099-12-31",
        official_url="https://ongcindia.com/careers",
        apply_url="https://ongcindia.com/apply",
        summary="ONGC Graduate Trainee recruitment.",
        min_age=21,
        max_age_general=30,
        min_experience_years=0.0,
        eligible_degrees=["BTech"],
        eligible_branches=["All"],
        requires_gate=False,
        is_competitive_exam=False,
    )
    data.update(overrides)
    return JobOpening(**data)


def _profile_payload(**overrides) -> dict:
    data = dict(
        name="Consistency",
        age=26,
        category="General",
        degree="BTech",
        stream="IT_CS",
        experience_years=1,
        has_gate_score=False,
        interests=["PSU", "Central Gov"],
        include_competitive_exams=True,
    )
    data.update(overrides)
    return data


def _make_aggregator(db_path: Path, post_title: str) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE jobs SET official_url = ?, apply_url = ? WHERE post_title = ?",
            (
                "https://www.freejobalert.com/articles/legacy",
                "https://www.indgovtjobs.in/2026/12/legacy.html",
                post_title,
            ),
        )


def test_third_party_rows_do_not_inflate_counts(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "consistency.db"
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(db_file))
    repo = JobRepository(db_file)
    assert repo.upsert_job(_job(), "test", today=date(2026, 12, 11)) == "inserted"
    assert (
        repo.upsert_job(
            _job(organization="IOCL", post_title="Chemical Engineer Trainee"),
            "test",
            today=date(2026, 12, 11),
        )
        == "inserted"
    )
    _make_aggregator(db_file, "Chemical Engineer Trainee")

    assert len(repo.get_all_active_jobs(today=date(2026, 12, 11))) == 1

    with TestClient(app) as client:
        created = client.post("/api/profile", json=_profile_payload())
        assert created.status_code == 200
        pid = created.json()["profile_id"]
        data = client.get(f"/api/jobs/matched?profile_id={pid}").json()
        assert data["total_active_in_db"] == 1
        assert data["matched_count"] + data["blocked_count"] == data["total_active_in_db"]

    # Re-opening the repository quarantines the row for stats as well.
    reopened = JobRepository(db_file)
    assert reopened.get_stats().get("rejected_third_party", 0) >= 1
    with sqlite3.connect(db_file) as conn:
        status = conn.execute(
            "SELECT status FROM jobs WHERE post_title = 'Chemical Engineer Trainee'"
        ).fetchone()[0]
    assert status == "rejected_third_party"


def test_legacy_profile_values_are_sanitised(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(tmp_path / "profiles.db"))
    with TestClient(app) as client:
        bad_degree = client.post("/api/profile", json=_profile_payload(degree="PhD"))
        assert bad_degree.status_code == 422

        legacy_stream = client.post("/api/profile", json=_profile_payload(stream="None"))
        assert legacy_stream.status_code == 200
        assert legacy_stream.json()["stream"] == "All"

        legacy_state = client.post(
            "/api/profile", json=_profile_payload(preferred_states=["ALL_INDIA"])
        )
        assert legacy_state.status_code == 200
        assert legacy_state.json()["preferred_states"] == ["All India"]

        bogus_state = client.post(
            "/api/profile", json=_profile_payload(preferred_states=["Bogus State"])
        )
        assert bogus_state.status_code == 200
        assert bogus_state.json()["preferred_states"] == ["All India"]

        valid_10th = client.post(
            "/api/profile", json=_profile_payload(degree="10th", stream="All")
        )
        assert valid_10th.status_code == 200

        # A legacy row saved directly in the DB must still load and edit.
        pid = valid_10th.json()["profile_id"]
        with sqlite3.connect(tmp_path / "profiles.db") as conn:
            conn.execute(
                "UPDATE user_profiles SET stream = 'Arts_Commerce', "
                "preferred_states_json = '[\"ALL_INDIA\"]' WHERE profile_id = ?",
                (pid,),
            )
        loaded = client.get(f"/api/profile/{pid}")
        assert loaded.status_code == 200
        assert loaded.json()["stream"] == "All"
        assert loaded.json()["preferred_states"] == ["All India"]


def test_static_surface_mime_and_robots(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(tmp_path / "static.db"))
    with TestClient(app) as client:
        robots = client.get("/robots.txt")
        assert robots.status_code == 200
        assert robots.headers["content-type"].startswith("text/plain")
        assert "Allow: /" in robots.text

        font = client.get("/fonts/inter-variable.woff2")
        assert font.status_code == 200
        assert font.headers["content-type"] == "font/woff2"
