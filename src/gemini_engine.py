"""Gemini API discovery and structured extraction engine using google-genai."""

from __future__ import annotations

import json
import logging
import os
from datetime import date

from google import genai
from pydantic import ValidationError

from config.categories import SearchTrack
from src.models import JobDiscoveryBatch, JobOpening
from src.rss_fetcher import RawFeedItem
from src.verifier import sanitize_official_urls

logger = logging.getLogger(__name__)


def _item_body(item: RawFeedItem) -> str:
    """Pick the richest usable text for an item.

    Some portals (notably SarkariResult) return a bot wall instead of the
    article. Fall back to the feed summary rather than feeding Gemini a
    50-character dead page and losing the notice.
    """
    page = (item.page_text or "").strip()
    summary = (item.summary or "").strip()
    if len(page) >= 200:
        return page if not summary or summary in page else f"{summary}\n{page}"
    if summary:
        return summary
    return page


class GeminiJobEngine:
    """Uses the Gemini Interactions API with key rotation and structured extraction."""

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        raw_keys = api_key or os.getenv("GEMINI_API_KEYS") or os.getenv("GEMINI_API_KEY") or ""
        self.api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
        if not self.api_keys:
            raise ValueError(
                "GEMINI_API_KEY (or GEMINI_API_KEYS) is not set. Add it to .env."
            )
        self._key_idx = 0
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
        self.fast_model = os.getenv("GEMINI_FAST_MODEL", "gemini-3.5-flash-lite")

    def _next_client(self) -> genai.Client:
        key = self.api_keys[self._key_idx % len(self.api_keys)]
        self._key_idx += 1
        return genai.Client(api_key=key)

    def _create(self, **kwargs):
        """Create an interaction, rotating API keys and retrying once per key."""
        last_error: Exception | None = None
        for _ in range(max(1, len(self.api_keys))):
            client = self._next_client()
            try:
                return client.interactions.create(**kwargs)
            except Exception as exc:
                last_error = exc
                logger.warning("Gemini request failed with a rotated key: %s", type(exc).__name__)
        if last_error is not None:
            raise last_error
        raise RuntimeError("Gemini request failed without an error")

    @staticmethod
    def _parse_batch(output_text: str | None) -> JobDiscoveryBatch:
        if not output_text:
            return JobDiscoveryBatch(jobs=[])
        text = output_text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
            if text.rstrip().endswith("```"):
                text = text.rstrip()[:-3]
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            logger.warning("Gemini returned non-JSON output; discarding this batch")
            return JobDiscoveryBatch(jobs=[])

        raw_jobs = payload.get("jobs", []) if isinstance(payload, dict) else payload
        if not isinstance(raw_jobs, list):
            return JobDiscoveryBatch(jobs=[])

        jobs: list[JobOpening] = []
        for index, raw in enumerate(raw_jobs):
            try:
                job = JobOpening.model_validate(raw)
            except ValidationError as exc:
                logger.warning("Skipping malformed job %s from Gemini: %s", index, exc.errors()[:2])
                continue
            off, app = sanitize_official_urls(job.official_url, job.apply_url)
            if not off:
                logger.warning(
                    "Dropping job %s (%s) with only third-party URLs",
                    index,
                    job.organization,
                )
                continue
            jobs.append(job.model_copy(update={"official_url": off, "apply_url": app}))
        return JobDiscoveryBatch(jobs=jobs)

    def discover_track(self, track: SearchTrack, today: date | None = None) -> JobDiscoveryBatch:
        """Run a live Google Search-grounded discovery query for a specific job track."""
        ref_date = (today or date.today()).isoformat()
        prompt = (
            f"Today's date is {ref_date}. Search for the LATEST currently open Indian job "
            f"notifications matching this category:\n\n"
            f"{track.query_prompt}\n\n"
            "Rules:\n"
            "1. Only include openings whose application last_date is ON OR AFTER today's date.\n"
            "2. Prioritize official government/PSU/commission portals (.gov.in, .nic.in, .org.in, "
            "official PSU career URLs) and provide the exact official_url.\n"
            "3. Extract accurate vacancies, qualification, age_limit, salary_or_pay_level, "
            "advt_number, min_age, max_age_general, min_experience_years, eligible_degrees, "
            "eligible_branches, requires_gate, is_competitive_exam, state, and last_date "
            "(YYYY-MM-DD when known). Set state to the Indian state/UT for a state-government "
            "post, otherwise 'All India'.\n"
            "4. Return up to 8 highest-value active notifications.\n"
            "5. Return only JSON matching the provided schema."
        )

        interaction = self._create(
            model=self.model,
            input=prompt,
            tools=[{"type": "google_search"}],
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": JobDiscoveryBatch.model_json_schema(),
            },
        )
        return self._parse_batch(interaction.output_text)

    def extract_from_scraped_items(
        self, items: list[RawFeedItem], today: date | None = None
    ) -> JobDiscoveryBatch:
        """Extract structured JobOpening records directly from scraped RSS/HTML text."""
        if not items:
            return JobDiscoveryBatch(jobs=[])

        ref_date = (today or date.today()).isoformat()
        sections = []
        for idx, item in enumerate(items, 1):
            body = _item_body(item)
            sections.append(
                f"--- ITEM {idx} ---\n"
                f"Title: {item.title}\n"
                f"Source: {item.source_name}\n"
                f"Source URL: {item.link}\n"
                f"Published: {item.published}\n"
                f"Content: {body}\n"
            )

        prompt = (
            f"Today's date is {ref_date}. Extract complete, structured Indian government/PSU/bank/exam "
            "job notifications from the scraped items below.\n\n"
            + "\n".join(sections)
            + "\nRules:\n"
            "1. Only include active job/exam recruitment notifications (skip admit cards, results, syllabus, or expired jobs).\n"
            "2. CRITICAL LINK RULE: Look at `OUTBOUND OFFICIAL LINKS:` in each item. Always set `official_url` to the original official notification PDF or official organization website URL, and `apply_url` to the official Apply Online URL if present. NEVER output third-party aggregator/blog/Drive URLs (such as freejobalert.com, indgovtjobs.in, sarkariresult.com, 20govt.com, drive.google.com). If no official organization/government/PSU URL is available, omit that job.\n"
            "3. Extract ALL details accurately: total_vacancies, qualification, age_limit, min_age, max_age_general, min_experience_years, eligible_degrees, eligible_branches (use 'All' ONLY if open to any stream; do not mix 'All' with specific branches), requires_gate, is_competitive_exam, salary_or_pay_level, application_fee, selection_process, advt_number, state, last_date, and a detailed 2-3 sentence summary.\n"
            "4. STATE RULE: Set `state` to the specific Indian state/UT only for state-government, state PSU or state-authority notices. Use the organization, title, article and the source label as evidence. For central government, PSU, bank, railway, defence and all-India notices, set `state` to 'All India'. Never infer a state from the aggregator's location alone.\n"
            "5. Return only JSON matching the provided schema."
        )

        interaction = self._create(
            model=self.fast_model,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": JobDiscoveryBatch.model_json_schema(),
            },
        )
        return self._parse_batch(interaction.output_text)
