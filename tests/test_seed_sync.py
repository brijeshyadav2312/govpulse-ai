"""Startup seed sync adds missing jobs but must not re-submit known ones."""

from __future__ import annotations

import json
import os
import sqlite3

import app as app_module
from src.db import JobRepository


def test_seed_sync_skips_jobs_already_stored(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(tmp_path / "seed.db"))
    monkeypatch.delenv("TURSO_DATABASE_URL", raising=False)
    # The app skips seeding during pytest once a database has rows, so disable
    # that shortcut to exercise the production path directly.
    monkeypatch.delitem(os.environ, "PYTEST_CURRENT_TEST", raising=False)

    repo = JobRepository(tmp_path / "seed.db")
    first = app_module._load_seed_if_empty(repo)
    assert first > 0
    stored = len(repo.get_canonical_trust())
    assert stored == first

    calls = {"count": 0}
    original = JobRepository.upsert_job

    def counting(self, *args, **kwargs):
        calls["count"] += 1
        return original(self, *args, **kwargs)

    monkeypatch.setattr(JobRepository, "upsert_job", counting)
    second = app_module._load_seed_if_empty(repo)
    assert second == 0
    # Only rows that can never be stored (expired/third-party) are retried;
    # every stored row is skipped without a network call.
    seed_rows = len(json.loads(app_module.SEED_PATH.read_text(encoding="utf-8")))
    assert calls["count"] == seed_rows - stored
    assert len(repo.get_canonical_trust()) == stored


def test_seed_sync_upgrades_rows_with_lower_trust(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "seed-trust.db"
    monkeypatch.setenv("JOBSEARCH_DB_PATH", str(db_path))
    monkeypatch.delenv("TURSO_DATABASE_URL", raising=False)
    monkeypatch.delitem(os.environ, "PYTEST_CURRENT_TEST", raising=False)

    repo = JobRepository(db_path)
    app_module._load_seed_if_empty(repo)
    trust = repo.get_canonical_trust()
    key = next(k for k, level in trust.items() if level == "VERIFIED")

    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE jobs SET trust_level = 'UNVERIFIED' WHERE canonical_key = ?", (key,))
    assert repo.get_canonical_trust()[key] == "UNVERIFIED"

    assert app_module._load_seed_if_empty(repo) == 0
    assert repo.get_canonical_trust()[key] == "VERIFIED"
