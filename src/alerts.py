"""Off-tab notification senders (Telegram Bot API & SMTP Email Digest)."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage

import httpx


def format_digest_text(
    profile_name: str, jobs: list[dict], max_items: int = 5
) -> str:
    """Format matched jobs into a concise plain-text digest for Telegram/Email."""
    if not jobs:
        return (
            f"GovPulse AI Digest for {profile_name}:\n"
            "No new matching openings right now. Check back after the next scan."
        )
    lines = [f"GovPulse AI — Top {min(len(jobs), max_items)} Matches for {profile_name}:", ""]
    for idx, j in enumerate(jobs[:max_items], 1):
        link = j.get("apply_url") or j.get("official_url") or ""
        lines.append(
            f"{idx}. {j['organization']} — {j['post_title']}\n"
            f"   Last Date: {j.get('last_date', 'See notice')} | {link}"
        )
    lines.append("\nAlways verify details on the official notification before applying.")
    return "\n".join(lines)


def send_telegram_alert(chat_id: str, text: str, bot_token: str | None = None) -> tuple[bool, str]:
    """Send a message via Telegram Bot API."""
    token = (bot_token or os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
    if not token:
        return False, "TELEGRAM_BOT_TOKEN is not configured on the server."
    if not chat_id.strip():
        return False, "Telegram chat_id is required."

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        resp = httpx.post(
            url,
            json={"chat_id": chat_id.strip(), "text": text, "disable_web_page_preview": True},
            timeout=10.0,
        )
        if resp.status_code >= 400:
            return False, f"Telegram API returned HTTP {resp.status_code}."
        return True, "Telegram alert sent."
    except Exception as exc:
        return False, f"Telegram error: {type(exc).__name__}"


def send_email_alert(to_email: str, subject: str, body: str) -> tuple[bool, str]:
    """Send an email digest using server SMTP settings."""
    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    sender = os.getenv("SMTP_FROM", user).strip()

    if not host or not user or not password:
        return False, "SMTP_HOST / SMTP_USER / SMTP_PASSWORD not configured on server."
    if "@" not in to_email:
        return False, "Valid email address is required."

    msg = EmailMessage()
    msg["From"] = sender or user
    msg["To"] = to_email.strip()
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=12) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True, "Email digest sent."
    except Exception as exc:
        return False, f"Email error: {type(exc).__name__}"
