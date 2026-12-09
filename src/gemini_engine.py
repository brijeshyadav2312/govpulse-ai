"""Gemini API discovery and structured extraction engine using google-genai."""

from __future__ import annotations

import os
from datetime import date

from google import genai

from config.categories import SearchTrack
from src.models import JobDiscoveryBatch
from src.rss_fetcher import RawFeedItem


class GeminiJobEngine:
    """Uses Gemini Interactions API with multi-key rotation and structured extraction."""

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        raw_keys = api_key or os.getenv("GEMINI_API_KEYS") or os.getenv("GEMINI_API_KEY") or ""
        self.api_keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
        if not self.api_keys:
            raise ValueError(
                "GEMINI_API_KEY (or GEMINI_API_KEYS) is not set. Add it to .env."
            )
        self._key_idx = 0
        self.client = genai.Client(api_key=self.api_keys[0])
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")

    def _next_client(self) -> genai.Client:
        key = self.api_keys[self._key_idx % len(self.api_keys)]
        self._key_idx += 1
        return genai.Client(api_key=key)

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
            "advt_number, and last_date (YYYY-MM-DD when known).\n"
            "4. Return up to 8 highest-value active notifications."
        )

        interaction = self.client.interactions.create(
            model=self.model,
            input=prompt,
            tools=[{"type": "google_search"}],
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": JobDiscoveryBatch.model_json_schema(),
            },
        )
        if not interaction.output_text:
            return JobDiscoveryBatch(jobs=[])
        return JobDiscoveryBatch.model_validate_json(interaction.output_text)

    def answer_job_question(self, job_row: dict, profile_summary: str, question: str) -> str:
        """Use Gemini to answer user-specific eligibility or preparation questions for a job."""
        prompt = (
            f"User Profile: {profile_summary}\n\n"
            f"Job Notification:\n"
            f"- Organization: {job_row['organization']} ({job_row['org_type']})\n"
            f"- Post: {job_row['post_title']}\n"
            f"- Qualification: {job_row['qualification']}\n"
            f"- Age Limit: {job_row['age_limit']}\n"
            f"- Vacancies: {job_row['total_vacancies']}\n"
            f"- Pay: {job_row['salary_or_pay_level']}\n"
            f"- Fee: {job_row.get('application_fee', '')}\n"
            f"- Selection: {job_row.get('selection_process', '')}\n"
            f"- Last Date: {job_row['last_date']}\n"
            f"- Summary: {job_row['summary']}\n"
            f"- Official URL: {job_row['official_url']}\n\n"
            f"User Question: {question}\n\n"
            "Give a concise, honest, practical answer (3-5 bullet points max) based strictly on the details above. "
            "If a detail like post-wise experience is not stated, advise checking the Official Notice PDF."
        )
        client = self._next_client()
        interaction = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )
        return interaction.output_text or "Unable to generate an answer right now."

    def extract_from_scraped_items(
        self,
        items: list[RawFeedItem],
        today: date | None = None,
        fast_model: str = "gemini-3.5-flash-lite",
    ) -> JobDiscoveryBatch:
        """Extract structured JobOpening records directly from scraped RSS/HTML text (no search tools)."""
        if not items:
            return JobDiscoveryBatch(jobs=[])

        ref_date = (today or date.today()).isoformat()
        sections = []
        for idx, it in enumerate(items, 1):
            body = it.page_text or it.summary
            sections.append(
                f"--- ITEM {idx} ---\n"
                f"Title: {it.title}\n"
                f"Source URL: {it.link}\n"
                f"Published: {it.published}\n"
                f"Content: {body}\n"
            )

        prompt = (
            f"Today's date is {ref_date}. Extract complete, structured Indian government/PSU/bank/exam "
            "job notifications from the scraped items below.\n\n"
            + "\n".join(sections)
            + "\nRules:\n"
            "1. Only include active job/exam recruitment notifications (skip admit cards, results, syllabus, or expired jobs).\n"
            "2. CRITICAL LINK RULE: Look at `OUTBOUND OFFICIAL LINKS:` in each item. Always set `official_url` to the original official notification PDF or official organization website URL (never the aggregator/RSS URL if an official outbound link is present). Set `apply_url` to the official Apply Online URL if present.\n"
            "3. Extract ALL details accurately: total_vacancies, qualification, age_limit, min_age, max_age_general, min_experience_years, eligible_degrees, eligible_branches (use 'All' ONLY if open to any stream; do not mix 'All' with specific branches), requires_gate, is_competitive_exam, salary_or_pay_level, application_fee, selection_process, advt_number, last_date, and a detailed 2-3 sentence summary."
        )

        client = self._next_client()
        interaction = client.interactions.create(
            model=fast_model,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": JobDiscoveryBatch.model_json_schema(),
            },
        )
        if not interaction.output_text:
            return JobDiscoveryBatch(jobs=[])
        return JobDiscoveryBatch.model_validate_json(interaction.output_text)

    def answer_job_question(self, job_row: dict, profile_summary: str, question: str) -> str:
        """Use Gemini to answer user-specific eligibility or preparation questions for a job."""
        prompt = (
            f"User Profile: {profile_summary}\n\n"
            f"Job Notification:\n"
            f"- Organization: {job_row['organization']} ({job_row['org_type']})\n"
            f"- Post: {job_row['post_title']}\n"
            f"- Qualification: {job_row['qualification']}\n"
            f"- Age Limit: {job_row['age_limit']}\n"
            f"- Vacancies: {job_row['total_vacancies']}\n"
            f"- Pay: {job_row['salary_or_pay_level']}\n"
            f"- Fee: {job_row.get('application_fee', '')}\n"
            f"- Selection: {job_row.get('selection_process', '')}\n"
            f"- Last Date: {job_row['last_date']}\n"
            f"- Summary: {job_row['summary']}\n"
            f"- Official URL: {job_row['official_url']}\n\n"
            f"User Question: {question}\n\n"
            "Give a concise, honest, practical answer (3-5 bullet points max) based strictly on the details above. "
            "If a detail like post-wise experience is not stated, advise checking the Official Notice PDF."
        )
        client = self._next_client()
        interaction = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )
        return interaction.output_text or "Unable to generate an answer right now."

    def extract_from_rss_items(
        self, items: list[RawFeedItem], today: date | None = None
    ) -> JobDiscoveryBatch:
        """Enrich raw RSS feed items into verified structured JobOpening records."""
        if not items:
            return JobDiscoveryBatch(jobs=[])

        ref_date = (today or date.today()).isoformat()
        bullets = "\n".join(
            f"- Title: {it.title} | Link: {it.link} | Published: {it.published}"
            for it in items
        )
        prompt = (
            f"Today's date is {ref_date}. Below are recent Indian government job feed items:\n"
            f"{bullets}\n\n"
            "Inspect these items (using URL context or Google Search as needed to verify "
            "the official notification details and deadline). "
            "Skip any expired jobs (last_date before today) or non-job news/admit-card/result posts. "
            "Return structured JobOpening records for active recruitment notifications only."
        )

        interaction = self.client.interactions.create(
            model=self.model,
            input=prompt,
            tools=[{"type": "google_search"}, {"type": "url_context"}],
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": JobDiscoveryBatch.model_json_schema(),
            },
        )
        if not interaction.output_text:
            return JobDiscoveryBatch(jobs=[])
        return JobDiscoveryBatch.model_validate_json(interaction.output_text)

    def answer_job_question(self, job_row: dict, profile_summary: str, question: str) -> str:
        """Use Gemini to answer user-specific eligibility or preparation questions for a job."""
        prompt = (
            f"User Profile: {profile_summary}\n\n"
            f"Job Notification:\n"
            f"- Organization: {job_row['organization']} ({job_row['org_type']})\n"
            f"- Post: {job_row['post_title']}\n"
            f"- Qualification: {job_row['qualification']}\n"
            f"- Age Limit: {job_row['age_limit']}\n"
            f"- Vacancies: {job_row['total_vacancies']}\n"
            f"- Pay: {job_row['salary_or_pay_level']}\n"
            f"- Fee: {job_row.get('application_fee', '')}\n"
            f"- Selection: {job_row.get('selection_process', '')}\n"
            f"- Last Date: {job_row['last_date']}\n"
            f"- Summary: {job_row['summary']}\n"
            f"- Official URL: {job_row['official_url']}\n\n"
            f"User Question: {question}\n\n"
            "Give a concise, honest, practical answer (3-5 bullet points max) based strictly on the details above. "
            "If a detail like post-wise experience is not stated, advise checking the Official Notice PDF."
        )
        client = self._next_client()
        interaction = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )
        return interaction.output_text or "Unable to generate an answer right now."

    def extract_from_scraped_items(
        self,
        items: list[RawFeedItem],
        today: date | None = None,
        fast_model: str = "gemini-3.5-flash-lite",
    ) -> JobDiscoveryBatch:
        """Extract structured JobOpening records directly from scraped RSS/HTML text (no search tools)."""
        if not items:
            return JobDiscoveryBatch(jobs=[])

        ref_date = (today or date.today()).isoformat()
        sections = []
        for idx, it in enumerate(items, 1):
            body = it.page_text or it.summary
            sections.append(
                f"--- ITEM {idx} ---\n"
                f"Title: {it.title}\n"
                f"Source URL: {it.link}\n"
                f"Published: {it.published}\n"
                f"Content: {body}\n"
            )

        prompt = (
            f"Today's date is {ref_date}. Extract complete, structured Indian government/PSU/bank/exam "
            "job notifications from the scraped items below.\n\n"
            + "\n".join(sections)
            + "\nRules:\n"
            "1. Only include active job/exam recruitment notifications (skip admit cards, results, syllabus, or expired jobs).\n"
            "2. CRITICAL LINK RULE: Look at `OUTBOUND OFFICIAL LINKS:` in each item. Always set `official_url` to the original official notification PDF or official organization website URL (never the aggregator/RSS URL if an official outbound link is present). Set `apply_url` to the official Apply Online URL if present.\n"
            "3. Extract ALL details accurately: total_vacancies, qualification, age_limit, min_age, max_age_general, min_experience_years, eligible_degrees, eligible_branches (use 'All' ONLY if open to any stream; do not mix 'All' with specific branches), requires_gate, is_competitive_exam, salary_or_pay_level, application_fee, selection_process, advt_number, last_date, and a detailed 2-3 sentence summary."
        )

        client = self._next_client()
        interaction = client.interactions.create(
            model=fast_model,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": JobDiscoveryBatch.model_json_schema(),
            },
        )
        if not interaction.output_text:
            return JobDiscoveryBatch(jobs=[])
        return JobDiscoveryBatch.model_validate_json(interaction.output_text)

    def answer_job_question(self, job_row: dict, profile_summary: str, question: str) -> str:
        """Use Gemini to answer user-specific eligibility or preparation questions for a job."""
        prompt = (
            f"User Profile: {profile_summary}\n\n"
            f"Job Notification:\n"
            f"- Organization: {job_row['organization']} ({job_row['org_type']})\n"
            f"- Post: {job_row['post_title']}\n"
            f"- Qualification: {job_row['qualification']}\n"
            f"- Age Limit: {job_row['age_limit']}\n"
            f"- Vacancies: {job_row['total_vacancies']}\n"
            f"- Pay: {job_row['salary_or_pay_level']}\n"
            f"- Fee: {job_row.get('application_fee', '')}\n"
            f"- Selection: {job_row.get('selection_process', '')}\n"
            f"- Last Date: {job_row['last_date']}\n"
            f"- Summary: {job_row['summary']}\n"
            f"- Official URL: {job_row['official_url']}\n\n"
            f"User Question: {question}\n\n"
            "Give a concise, honest, practical answer (3-5 bullet points max) based strictly on the details above. "
            "If a detail like post-wise experience is not stated, advise checking the Official Notice PDF."
        )
        client = self._next_client()
        interaction = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt,
        )
        return interaction.output_text or "Unable to generate an answer right now."
