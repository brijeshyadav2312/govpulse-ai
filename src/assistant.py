"""Anti-hallucination OpenAI-compatible AI Assistant for job & exam Q&A."""

from __future__ import annotations

import httpx

from src.rss_fetcher import fetch_page_text

DEFAULT_OPENAI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_ASSISTANT_MODEL = "gemini-3.5-flash-lite"


def _build_grounded_context(job: dict | None, profile: dict | None) -> tuple[str, list[str]]:
    """Build strictly grounded context from DB job record, live official page, and profile."""
    sources: list[str] = []
    parts: list[str] = []

    if profile:
        parts.append(
            "USER PROFILE:\n"
            f"- Name: {profile.get('name', 'Applicant')}\n"
            f"- Age: {profile.get('age')} | Category: {profile.get('category', 'General')}\n"
            f"- Qualification: {profile.get('degree')} | Stream: {profile.get('stream', 'All')}\n"
            f"- Experience: {profile.get('experience_years', 0)} years | GATE: {profile.get('has_gate_score', False)}"
        )

    if job:
        official_url = (job.get("official_url") or "").strip()
        apply_url = (job.get("apply_url") or "").strip()
        if official_url:
            sources.append(official_url)
        if apply_url and apply_url != official_url:
            sources.append(apply_url)

        parts.append(
            "VERIFIED JOB NOTIFICATION RECORD:\n"
            f"- Organization: {job.get('organization')} ({job.get('org_type')})\n"
            f"- Post Title: {job.get('post_title')}\n"
            f"- Advt No: {job.get('advt_number') or 'Not specified'}\n"
            f"- Vacancies: {job.get('total_vacancies', 'Not specified')}\n"
            f"- Qualification: {job.get('qualification')}\n"
            f"- Age Limit: {job.get('age_limit')}\n"
            f"- Pay / CTC: {job.get('salary_or_pay_level')}\n"
            f"- Application Fee: {job.get('application_fee', 'Not specified')}\n"
            f"- Selection Process: {job.get('selection_process', 'Not specified')}\n"
            f"- Last Date: {job.get('last_date')}\n"
            f"- Official Notice URL: {official_url or 'Not specified'}\n"
            f"- Apply Portal URL: {apply_url or 'Not specified'}\n"
            f"- Summary: {job.get('summary')}"
        )

        # Fetch live grounded text from official page (if HTML, not binary PDF)
        for url in (official_url, apply_url):
            if url and not url.lower().endswith(".pdf"):
                live_text = fetch_page_text(url, max_chars=3000)
                if live_text:
                    parts.append(f"LIVE PAGE EXCERPT ({url}):\n{live_text[:2500]}")
                    break

    return "\n\n".join(parts), sources


def ask_openai_compatible_assistant(
    *,
    api_key: str,
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    job: dict | None = None,
    profile: dict | None = None,
) -> dict:
    """Call an OpenAI-compatible chat completions endpoint with strict anti-hallucination rules."""
    clean_key = api_key.strip()
    if not clean_key:
        raise ValueError("API key is required.")

    endpoint = (base_url.strip() or DEFAULT_OPENAI_BASE_URL).rstrip("/") + "/chat/completions"
    chosen_model = model.strip() or DEFAULT_ASSISTANT_MODEL
    grounded_context, sources = _build_grounded_context(job, profile)

    system_prompt = (
        "You are GovPulse AI Assistant, an expert advisor for Indian Government, PSU, Banking, "
        "and Competitive Exam notifications.\n\n"
        "STRICT ANTI-HALLUCINATION RULES:\n"
        "1. Answer ONLY using the VERIFIED JOB NOTIFICATION RECORD, LIVE PAGE EXCERPT, and USER PROFILE below.\n"
        "2. NEVER invent, guess, or extrapolate dates, vacancy counts, application fees, syllabus topics, "
        "cutoffs, age limits, or URLs that are not explicitly present in the provided context.\n"
        "3. If the user asks about a detail not stated in the context (for example, detailed syllabus, "
        "exam pattern, or post-wise breakup inside a PDF), state clearly: "
        "'Not specified in the available notice summary — please verify directly in the Official Notice link.'\n"
        "4. Keep answers concise, structured with clear bullet points, and cite the Official Notice URL when relevant.\n\n"
        f"{grounded_context or 'No specific job is attached. Ask the user to attach a job from Matches or clarify which exam they are asking about.'}"
    )

    chat_messages = [{"role": "system", "content": system_prompt}]
    for m in messages[-8:]:
        role = m.get("role", "user")
        if role in ("user", "assistant") and m.get("content"):
            chat_messages.append({"role": role, "content": str(m["content"])[:2000]})

    resp = httpx.post(
        endpoint,
        headers={
            "Authorization": f"Bearer {clean_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": chosen_model,
            "messages": chat_messages,
            "temperature": 0.1,
            "max_tokens": 700,
        },
        timeout=30.0,
    )
    if resp.status_code >= 400:
        detail = resp.text[:300]
        raise RuntimeError(f"AI provider returned HTTP {resp.status_code}: {detail}")

    data = resp.json()
    reply = (
        data.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    )
    if not reply:
        reply = "No response was returned by the model. Please try again."

    return {
        "reply": reply,
        "model": chosen_model,
        "sources": sources,
    }
