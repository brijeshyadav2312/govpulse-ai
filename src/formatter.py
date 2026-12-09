"""WhatsApp Channel message formatter for job notifications."""

from __future__ import annotations

import json
import re


def _to_hashtag(label: str) -> str:
    token = re.sub(r"[^a-zA-Z0-9]", "", label)
    return f"#{token}" if token else ""


def format_whatsapp_post(job_row: dict) -> str:
    """Format a SQLite job row into a clean, scannable WhatsApp Channel message."""
    domains = json.loads(job_row.get("domains_json", "[]"))
    tags = " ".join(filter(None, [_to_hashtag(d) for d in domains]))
    org_tag = _to_hashtag(job_row.get("org_type", ""))
    all_tags = " ".join(filter(None, [org_tag, tags, "#GovJobsIndia"]))

    advt = job_row.get("advt_number", "").strip()
    advt_line = f"\n📄 *Advt No:* {advt}" if advt else ""

    apply_url = job_row.get("apply_url", "").strip()
    official_url = job_row.get("official_url", "").strip()
    apply_line = (
        f"\n📝 *Apply Link:* {apply_url}"
        if apply_url and apply_url != official_url
        else ""
    )

    trust = job_row.get("trust_level", "UNVERIFIED")
    badge = (
        "✅ *Verified Official Source*"
        if trust == "VERIFIED"
        else ("☑️ *Verified Official Apply Portal*" if trust == "PARTIAL" else "⚠️ *Unverified Source*")
    )

    return (
        f"🚨 *{job_row['organization']} Recruitment — {job_row['post_title']}*\n"
        f"🏛️ *Type:* {job_row['org_type']} | *Role:* {job_row['role_level']}"
        f"{advt_line}\n\n"
        f"📌 *Vacancies:* {job_row['total_vacancies']}\n"
        f"🎓 *Eligibility:* {job_row['qualification']}\n"
        f"🎂 *Age Limit:* {job_row['age_limit']}\n"
        f"💰 *Pay / CTC:* {job_row['salary_or_pay_level']}\n"
        f"💳 *Application Fee:* {job_row.get('application_fee', 'As per official notification')}\n"
        f"🧪 *Selection:* {job_row.get('selection_process', 'As per official notification')}\n"
        f"⏳ *Last Date:* *{job_row['last_date']}*\n\n"
        f"ℹ️ {job_row['summary']}\n\n"
        f"🔗 *Official Notice:* {official_url}"
        f"{apply_line}\n"
        f"{badge}\n\n"
        f"{all_tags}"
    )
