"""CLI entrypoint for the Government & PSU Job Discovery Pipeline."""

from __future__ import annotations

import argparse
import os

from dotenv import load_dotenv

from config.categories import DEFAULT_RSS_FEEDS, SEARCH_TRACKS
from src.db import JobRepository
from src.gemini_engine import GeminiJobEngine
from src.rss_fetcher import enrich_with_page_text, fetch_rss_items
from src.verifier import verify_batch_concurrently


def _verify_and_upsert(repo: JobRepository, jobs: list, source_track: str, counts: dict) -> None:
    if not jobs:
        return
    verifications = verify_batch_concurrently(
        [(job.official_url, job.apply_url) for job in jobs]
    )
    for job, verification in zip(jobs, verifications):
        status = repo.upsert_job(
            job,
            source_track=source_track,
            trust_level=verification.trust_level,
            verification_note=verification.note,
        )
        counts[status] += 1
        print(f"  -> [{verification.trust_level}] {job.organization}: {verification.note} ({status})")


def cmd_discover(
    repo: JobRepository,
    track_filter: str | None,
    skip_rss: bool,
    rss_only: bool,
) -> None:
    engine = GeminiJobEngine()
    counts = {
        "inserted": 0,
        "updated_extension": 0,
        "duplicate_exact": 0,
        "duplicate_fuzzy": 0,
        "expired": 0,
    }

    if not skip_rss and track_filter is None:
        print("[RSS] Fetching configured RSS feeds...")
        raw_items = fetch_rss_items(DEFAULT_RSS_FEEDS, max_per_feed=15)
        unseen = [item for item in raw_items if not repo.is_url_seen(item.link)]
        print(f"[RSS] Found {len(raw_items)} items ({len(unseen)} unseen).")
        if unseen:
            batch_items = unseen[:8]
            print(f"[RSS] Scraping page text for {len(batch_items)} unseen items...")
            enriched = enrich_with_page_text(batch_items)
            batch = engine.extract_from_scraped_items(enriched)
            print(f"[RSS] Gemini extracted {len(batch.jobs)} active job(s). Verifying links...")
            _verify_and_upsert(repo, batch.jobs, source_track="rss", counts=counts)
            for item in batch_items:
                repo.mark_url_seen(item.link)

    if rss_only:
        print("\nDiscovery Summary:", counts)
        return

    tracks = [
        track
        for track in SEARCH_TRACKS
        if track_filter is None or track.track_id == track_filter
    ]
    if not tracks:
        valid = ", ".join(track.track_id for track in SEARCH_TRACKS)
        raise SystemExit(f"Unknown track '{track_filter}'. Valid tracks: {valid}")

    for track in tracks:
        print(f"[Gemini Search] Discovering: {track.label}...")
        try:
            batch = engine.discover_track(track)
        except Exception as exc:
            print(f"  -> Skipped due to API/quota error: {type(exc).__name__}: {exc}")
            continue
        print(f"  -> Extracted {len(batch.jobs)} candidate jobs. Verifying links...")
        _verify_and_upsert(repo, batch.jobs, source_track=track.track_id, counts=counts)

    print("\nDiscovery Summary:", counts)


def cmd_stats(repo: JobRepository) -> None:
    active = repo.get_all_active_jobs()
    print("Database Stats:", repo.get_stats())
    print("Active (non-expired) jobs:", len(active))


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Automated Indian Gov/PSU Job Discovery Engine"
    )
    parser.add_argument(
        "--db",
        default=os.getenv("JOBSEARCH_DB_PATH", "data/jobs.db"),
        help="Path to SQLite database (default: data/jobs.db)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_discover = sub.add_parser("discover", help="Discover and deduplicate latest jobs")
    p_discover.add_argument("--track", default=None, help="Run a single search track ID")
    p_discover.add_argument("--skip-rss", action="store_true", help="Skip RSS feed ingestion")
    p_discover.add_argument(
        "--rss-only",
        action="store_true",
        help="Only run RSS/HTML scraping + fast Gemini extraction (skip Google Search tracks)",
    )

    sub.add_parser("stats", help="Show SQLite job and URL cache statistics")

    args = parser.parse_args()
    repo = JobRepository(args.db)

    if args.command == "discover":
        cmd_discover(
            repo,
            track_filter=args.track,
            skip_rss=args.skip_rss,
            rss_only=args.rss_only,
        )
    elif args.command == "stats":
        cmd_stats(repo)


if __name__ == "__main__":
    main()
