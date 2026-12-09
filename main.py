"""CLI entrypoint for the Government & PSU Job Discovery & WhatsApp Pipeline."""

from __future__ import annotations

import argparse
import os
from dotenv import load_dotenv

from config.categories import DEFAULT_RSS_FEEDS, SEARCH_TRACKS
from src.db import JobRepository
from src.formatter import format_whatsapp_post
from src.gemini_engine import GeminiJobEngine
from src.publisher import DryRunPublisher, FileExportPublisher, WhapiChannelPublisher
from src.rss_fetcher import RawFeedItem, fetch_page_text, fetch_rss_items
from src.verifier import verify_batch_concurrently


def _verify_and_upsert(repo: JobRepository, jobs: list, source_track: str, counts: dict) -> None:
    if not jobs:
        return
    verifications = verify_batch_concurrently(
        [(j.official_url, j.apply_url) for j in jobs]
    )
    for job, ver in zip(jobs, verifications):
        status = repo.upsert_job(
            job,
            source_track=source_track,
            trust_level=ver.trust_level,
            verification_note=ver.note,
        )
        counts[status] += 1
        print(f"  -> [{ver.trust_level}] {job.organization}: {ver.note} ({status})")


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
        unseen = [it for it in raw_items if not repo.is_url_seen(it.link)]
        print(f"[RSS] Found {len(raw_items)} items ({len(unseen)} unseen).")
        if unseen:
            batch_items = unseen[:8]
            print(f"[RSS] Scraping page text for {len(batch_items)} unseen items...")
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
            batch = engine.extract_from_scraped_items(enriched)
            print(f"[RSS] Gemini extracted {len(batch.jobs)} active job(s). Verifying links...")
            _verify_and_upsert(repo, batch.jobs, source_track="rss", counts=counts)
            for it in batch_items:
                repo.mark_url_seen(it.link)

    if rss_only:
        print("\nDiscovery Summary:", counts)
        return

    tracks = [
        t for t in SEARCH_TRACKS if track_filter is None or t.track_id == track_filter
    ]
    if not tracks:
        valid = ", ".join(t.track_id for t in SEARCH_TRACKS)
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


def cmd_preview(repo: JobRepository, limit: int, verified_only: bool) -> None:
    pending = repo.get_pending_jobs(limit=limit, include_unverified=not verified_only)
    if not pending:
        print("No pending jobs to preview.")
        return
    for job in pending:
        print(f"\n[Job ID: {job['id']} | {job['trust_level']}: {job['verification_note']}]")
        print(format_whatsapp_post(job))
        print("-" * 60)


def cmd_publish(
    repo: JobRepository, mode: str, limit: int, verified_only: bool
) -> None:
    pending = repo.get_pending_jobs(limit=limit, include_unverified=not verified_only)
    if not pending:
        print("No pending jobs to publish.")
        return

    if mode == "dry-run":
        publisher = DryRunPublisher()
    elif mode == "export":
        publisher = FileExportPublisher()
    elif mode == "whapi":
        publisher = WhapiChannelPublisher()
    else:
        raise SystemExit(f"Unsupported publish mode: {mode}")

    sent = 0
    for job in pending:
        msg = format_whatsapp_post(job)
        if publisher.send(msg):
            if mode != "dry-run":
                repo.mark_posted(job["id"])
            sent += 1

    print(f"\nProcessed {sent} job(s) in mode='{mode}'.")


def cmd_stats(repo: JobRepository) -> None:
    print("Database Stats:", repo.get_stats())


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Automated Indian Gov/PSU Job Discovery & WhatsApp Channel Engine"
    )
    parser.add_argument(
        "--db",
        default=os.getenv("JOBSEARCH_DB_PATH", "data/jobs.db"),
        help="Path to SQLite database (default: data/jobs.db)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_disc = sub.add_parser("discover", help="Discover and deduplicate latest jobs")
    p_disc.add_argument("--track", default=None, help="Run a single search track ID")
    p_disc.add_argument("--skip-rss", action="store_true", help="Skip RSS feed ingestion")
    p_disc.add_argument(
        "--rss-only",
        action="store_true",
        help="Only run RSS/HTML scraping + fast Gemini extraction (skip Google Search tracks)",
    )

    p_prev = sub.add_parser("preview", help="Preview formatted WhatsApp posts for pending jobs")
    p_prev.add_argument("--limit", type=int, default=10)
    p_prev.add_argument("--verified-only", action="store_true")

    p_pub = sub.add_parser("publish", help="Publish pending jobs to WhatsApp or export file")
    p_pub.add_argument(
        "--mode",
        choices=["dry-run", "export", "whapi"],
        default="dry-run",
    )
    p_pub.add_argument("--limit", type=int, default=5)
    p_pub.add_argument("--verified-only", action="store_true")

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
    elif args.command == "preview":
        cmd_preview(repo, limit=args.limit, verified_only=args.verified_only)
    elif args.command == "publish":
        cmd_publish(
            repo,
            mode=args.mode,
            limit=args.limit,
            verified_only=args.verified_only,
        )
    elif args.command == "stats":
        cmd_stats(repo)


if __name__ == "__main__":
    main()
