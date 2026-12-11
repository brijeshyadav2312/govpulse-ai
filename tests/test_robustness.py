"""Corrupt or hostile data must never crash the matching or API layer."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from app import app
from src.db import JobRepository
from src.matcher import explain_jobs_for_profile, match_jobs_for_profile
from src.models import JobOpening, UserProfile
from src.verifier import resolve_logo_domain

TODAY = date(2026, 12, 11)


def _profile(**overrides) -> UserProfile:
    data = dict(
        name="Robust",
        age=28,
        category="OBC",
        degree="BTech",
        stream="IT_CS",
        experience_years=3,
        has_gate_score=True,
        interests=["PSU", "Central Gov"],
        include_competitive_exams=True,
    )
    data.update(overrides)
    return UserProfile(**data)


CORRUPT_ROWS = [
    {
        "id": "c1",
        "organization": None,
        "org_type": "PSU",
        "state": None,
        "eligible_degrees_json": "not json",
        "eligible_branches_json": "[]",
        "domains_json": "{bad",
        "min_age": "abc",
        "max_age_general": "abc",
        "min_experience_years": "abc",
        "last_date": "???",
    },
    {
        "id": "c2",
        "organization": 123,
        "org_type": None,
        "state": 42,
        "eligible_degrees_json": None,
        "eligible_branches_json": None,
        "domains_json": None,
        "min_age": None,
        "max_age_general": None,
        "min_experience_years": None,
        "last_date": None,
    },
    {
        "id": "c3",
        "organization": "X",
        "org_type": "PSU",
        "state": "Delhi",
        "eligible_degrees_json": '["BTech"]',
        "eligible_branches_json": '["IT_CS"]',
        "domains_json": '["IT/Software"]',
        "min_age": 18,
        "max_age_general": 30,
        "min_experience_years": 0.0,
        "last_date": "2099-12-31",
        "official_url": "not a url",
        "apply_url": "javascript:alert(1)",
    },
]


def test_matcher_survives_corrupt_rows() -> None:
    profile = _profile()
    matched = match_jobs_for_profile(profile, CORRUPT_ROWS, today=TODAY)
    eligible, blocked = explain_jobs_for_profile(profile, CORRUPT_ROWS, today=TODAY)
    assert isinstance(matched, list)
    # c3 has no usable URL, so it is intentionally dropped; c1/c2 must not crash.
    assert len(eligible) + len(blocked) == 2


def test_logo_domain_survives_missing_fields() -> None:
    assert resolve_logo_domain(None, None, None) == ""
    assert resolve_logo_domain("", "", "") == ""


def test_api_survives_corrupt_profile_json(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "robust.db"
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(db_file))
    with TestClient(app) as client:
        created = client.post(
            "/api/profile",
            json={
                "name": "Corrupt Me",
                "age": 28,
                "category": "General",
                "degree": "BTech",
                "stream": "IT_CS",
                "interests": ["PSU"],
            },
        )
        assert created.status_code == 200
        pid = created.json()["profile_id"]
        with sqlite3.connect(db_file) as conn:
            conn.execute(
                "UPDATE user_profiles SET interests_json = 'not json', "
                "preferred_states_json = '{bad' WHERE profile_id = ?",
                (pid,),
            )
        loaded = client.get(f"/api/profile/{pid}")
        assert loaded.status_code == 200
        assert loaded.json()["interests"] == []
        assert loaded.json()["preferred_states"] == ["All India"]
        matched = client.get(f"/api/jobs/matched?profile_id={pid}")
        assert matched.status_code == 200


def test_api_survives_corrupt_job_row(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "robust-jobs.db"
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(db_file))
    repo = JobRepository(db_file)
    repo.upsert_job(
        JobOpening(
            organization="ONGC",
            org_type="PSU",
            post_title="Graduate Trainee",
            qualification="B.Tech",
            last_date="2099-12-31",
            official_url="https://ongcindia.com/careers",
            min_age=21,
            max_age_general=30,
            min_experience_years=0.0,
            eligible_degrees=["BTech"],
            eligible_branches=["All"],
            requires_gate=False,
            is_competitive_exam=False,
        ),
        "test",
        today=TODAY,
    )
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "UPDATE jobs SET min_age = 'abc', max_age_general = 'abc', "
            "min_experience_years = 'abc', eligible_degrees_json = 'not json', "
            "domains_json = '{bad'"
        )
    with TestClient(app) as client:
        created = client.post(
            "/api/profile",
            json={"name": "Corrupt Jobs", "age": 28, "degree": "BTech", "stream": "IT_CS"},
        )
        pid = created.json()["profile_id"]
        res = client.get(f"/api/jobs/matched?profile_id={pid}")
        assert res.status_code == 200
        data = res.json()
        assert data["matched_count"] + data["blocked_count"] == data["total_active_in_db"]


def test_hostile_profile_ids_do_not_break_the_db(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(tmp_path / "hostile.db"))
    with TestClient(app) as client:
        for pid in ["'; DROP TABLE jobs;--", "%00", "x" * 2000, "../../etc/passwd"]:
            res = client.get("/api/jobs/matched", params={"profile_id": pid})
            assert res.status_code == 404
        assert client.get("/api/stats").status_code == 200


def test_malformed_profile_payloads_never_500(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(tmp_path / "payloads.db"))
    base = {
        "name": "Fuzz",
        "age": 28,
        "category": "OBC",
        "degree": "BTech",
        "stream": "IT_CS",
    }
    payloads = [
        {**base, "name": None},
        {**base, "age": "28"},
        {**base, "age": True},
        {**base, "category": "obc"},
        {**base, "degree": 5},
        {**base, "stream": None},
        {**base, "experience_years": "NaN"},
        {**base, "interests": 123},
        {**base, "preferred_states": [["Delhi"]]},
        {**base, "include_competitive_exams": "yes"},
        {},
        [1, 2, 3],
    ]
    with TestClient(app) as client:
        for payload in payloads:
            res = client.post("/api/profile", json=payload)
            assert res.status_code in (200, 422), (payload, res.status_code, res.text[:200])
        raw = client.post(
            "/api/profile", content=b"not json", headers={"content-type": "application/json"}
        )
        assert raw.status_code == 422
