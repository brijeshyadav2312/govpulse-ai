"""Public endpoints and scans must stay inside a small, fixed memory budget."""

from __future__ import annotations

import threading
import time

import pytest
from fastapi import HTTPException

import app as app_module
from src import rss_fetcher
from src.rss_fetcher import RawFeedItem, fetch_page_text, fetch_rss_items


@pytest.fixture(autouse=True)
def _clean_logo_state():
    with app_module._LOGO_IMAGE_LOCK:
        app_module._LOGO_IMAGE_CACHE.clear()
        app_module._LOGO_IMAGE_MISS_AT.clear()
    with app_module._LOGO_MISS_LOCK:
        app_module._LOGO_MISS_AT.clear()
    yield
    with app_module._LOGO_IMAGE_LOCK:
        app_module._LOGO_IMAGE_CACHE.clear()
        app_module._LOGO_IMAGE_MISS_AT.clear()
    with app_module._LOGO_MISS_LOCK:
        app_module._LOGO_MISS_AT.clear()


def test_logo_image_cache_evicts_by_bytes(monkeypatch):
    monkeypatch.setattr(app_module, "_LOGO_IMAGE_CACHE_BUDGET", 3 * 64 * 1024)
    monkeypatch.setattr(app_module, "_LOGO_IMAGE_CACHE_ENTRIES", 8)
    blob = b"x" * (64 * 1024)

    for index in range(10):
        app_module._cache_logo_image(f"site{index}.gov.in", "image/png", blob, float(index))

    cached = app_module._LOGO_IMAGE_CACHE
    assert sum(len(entry[2]) for entry in cached.values()) <= 3 * 64 * 1024
    assert len(cached) <= 3
    assert "site9.gov.in" in cached
    assert "site0.gov.in" not in cached


def test_logo_image_cache_skips_blobs_over_the_whole_budget(monkeypatch):
    monkeypatch.setattr(app_module, "_LOGO_IMAGE_CACHE_BUDGET", 1024)

    app_module._cache_logo_image("big.gov.in", "image/png", b"x" * 2048, 1.0)

    assert app_module._LOGO_IMAGE_CACHE == {}


def test_miss_maps_drop_oldest_entries():
    misses = {f"d{index}.example": float(index) for index in range(1500)}

    app_module._prune_misses(misses, limit=1000)

    assert len(misses) == 1000
    assert "d0.example" not in misses
    assert "d1499.example" in misses


def test_feeds_are_fetched_in_bounded_batches(monkeypatch):
    monkeypatch.setattr(rss_fetcher, "_FEED_BATCH", 3)
    monkeypatch.setattr(rss_fetcher, "_FEED_WORKERS", 2)
    calls: list[str] = []
    in_flight = 0
    max_in_flight = 0
    lock = threading.Lock()

    def fake_fetch(feed, max_per_feed, cutoff):
        nonlocal in_flight, max_in_flight
        with lock:
            in_flight += 1
            max_in_flight = max(max_in_flight, in_flight)
        try:
            calls.append(feed["url"])
            return [
                RawFeedItem(
                    source_name=feed["name"],
                    title="Notice",
                    link=feed["url"],
                    published="",
                    summary="",
                )
            ]
        finally:
            with lock:
                in_flight -= 1

    monkeypatch.setattr(rss_fetcher, "_fetch_feed", fake_fetch)
    feeds = [{"name": f"F{index}", "url": f"https://example.com/{index}"} for index in range(7)]

    items = fetch_rss_items(feeds, max_per_feed=5)

    assert calls == [feed["url"] for feed in feeds]
    assert [item.link for item in items] == [feed["url"] for feed in feeds]
    assert max_in_flight <= 2


def test_page_fetch_stops_at_the_byte_cap(monkeypatch):
    captured: dict[str, str] = {}

    def fake_extract(html, url, max_chars=8000):
        captured["html"] = html
        return "text"

    class FakeStream:
        headers: dict[str, str] = {}
        charset_encoding = "utf-8"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def raise_for_status(self):
            return None

        def iter_bytes(self):
            for _ in range(50):
                yield b"a" * 10_000

    monkeypatch.setattr(rss_fetcher, "extract_clean_article", fake_extract)
    monkeypatch.setattr(rss_fetcher, "_PAGE_MAX_BYTES", 100_000)
    monkeypatch.setattr(rss_fetcher.httpx, "stream", lambda *args, **kwargs: FakeStream())

    assert fetch_page_text("https://example.gov.in/notice") == "text"
    assert 0 < len(captured["html"]) <= 110_000


def test_discovery_scans_never_overlap(monkeypatch):
    gate = threading.Lock()
    monkeypatch.setattr(app_module, "_DISCOVER_RUN_LOCK", gate)
    assert gate.acquire(blocking=False)
    try:
        with pytest.raises(HTTPException) as excinfo:
            app_module._run_discovery(already_claimed=True)
        assert excinfo.value.status_code == 409
    finally:
        gate.release()


def test_release_free_memory_never_raises():
    app_module._release_free_memory()
    app_module._release_free_memory()


def test_logo_fetches_are_bounded_per_page_load(monkeypatch):
    """Twenty logos at once must not mean twenty outbound clients at once."""
    limit = app_module._LOGO_FETCH_CONCURRENCY
    state = {"active": 0, "max": 0}
    lock = threading.Lock()

    class FakeRepo:
        def get_cached_logo(self, domain):
            return None

        def save_cached_logo(self, domain, url):
            return None

    def fake_download(url):
        with lock:
            state["active"] += 1
            state["max"] = max(state["max"], state["active"])
        try:
            time.sleep(0.02)
            return None
        finally:
            with lock:
                state["active"] -= 1

    monkeypatch.setattr(app_module, "get_repo", lambda: FakeRepo())
    monkeypatch.setattr(app_module, "_download_logo", fake_download)

    def call(index):
        try:
            app_module.api_org_logo_image(f"site{index}.gov.in")
        except HTTPException:
            return None

    threads = [threading.Thread(target=call, args=(index,)) for index in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert 0 < state["max"] <= limit


def test_stats_reuses_recent_active_count(monkeypatch):
    calls: list[int] = []

    class FakeRepo:
        db_path = "memory-budget-test.db"

        def get_stats(self):
            return {"pending": 1}

        def get_all_active_jobs(self):
            calls.append(1)
            return [{"id": 1}]

    monkeypatch.setattr(app_module, "get_repo", lambda: FakeRepo())
    app_module._invalidate_active_count()

    first = app_module.api_stats()
    second = app_module.api_stats()

    assert first["active_jobs_count"] == second["active_jobs_count"] == 1
    assert len(calls) == 1
    assert "process_rss_mb" in first
