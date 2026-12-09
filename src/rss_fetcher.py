"""RSS/Atom feed fetcher for fast, low-cost government job discovery."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re
from bs4 import BeautifulSoup
import feedparser
import httpx

_NON_JOB_TITLE_KEYWORDS = (
    "admit card",
    "hall ticket",
    "answer key",
    "result out",
    "results out",
    "check result",
    "merit list",
    "cut off",
    "cutoff",
    "score card",
    "scorecard",
    "syllabus",
    "exam date",
)


@dataclass(frozen=True)
class RawFeedItem:
    """Normalized RSS/Atom entry before Gemini structured extraction."""

    source_name: str
    title: str
    link: str
    published: str
    summary: str
    page_text: str = ""


_IGNORED_LINK_DOMAINS = (
    "facebook.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "youtube.com",
    "whatsapp.com",
    "t.me",
    "telegram",
    "pinterest.com",
    "linkedin.com",
    "blogger.com",
    "follow.it",
    "google.com/share",
    "addtoany.com",
)


def fetch_page_text(url: str, max_chars: int = 8000) -> str:
    """Fetch a web page, extract clean text, and append outbound official links."""
    try:
        resp = httpx.get(
            url,
            follow_redirects=True,
            timeout=15.0,
            headers={"User-Agent": "Mozilla/5.0 (compatible; GovJobBot/1.0)"},
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        source_domain = httpx.URL(url).host.lower().lstrip("www.")
        outbound_links: list[str] = []
        seen_hrefs: set[str] = set()
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href.startswith("http") or href in seen_hrefs:
                continue
            lower_href = href.lower()
            if source_domain and source_domain in lower_href:
                continue
            if any(dom in lower_href for dom in _IGNORED_LINK_DOMAINS):
                continue
            label = re.sub(r"\s+", " ", a.get_text(" ", strip=True)) or "Official Link"
            seen_hrefs.add(href)
            outbound_links.append(f"- {label}: {href}")

        for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
            tag.decompose()
        text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
        links_block = "\nOUTBOUND OFFICIAL LINKS:\n" + "\n".join(outbound_links[:15]) if outbound_links else ""
        budget = max(1000, max_chars - len(links_block))
        return text[:budget] + links_block
    except Exception:
        return ""


def fetch_rss_items(
    feeds: list[dict[str, str]],
    max_per_feed: int = 10,
    max_age_days: int = 30,
) -> list[RawFeedItem]:
    """Fetch recent job-opening entries across feeds, skipping stale/non-job items."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    per_feed_buckets: list[list[RawFeedItem]] = []

    for feed in feeds:
        name = feed["name"]
        url = feed["url"]
        bucket: list[RawFeedItem] = []
        try:
            resp = httpx.get(
                url,
                follow_redirects=True,
                timeout=12.0,
                headers={"User-Agent": "Mozilla/5.0 (compatible; GovJobBot/1.0)"},
            )
            parsed = feedparser.parse(resp.text)
        except Exception:
            continue

        for entry in parsed.entries:
            if len(bucket) >= max_per_feed:
                break
            link = getattr(entry, "link", "").strip()
            title = getattr(entry, "title", "").strip()
            if not link or not title:
                continue
            lower_title = title.lower()
            if any(kw in lower_title for kw in _NON_JOB_TITLE_KEYWORDS):
                continue

            pub_parsed = getattr(entry, "published_parsed", None)
            if pub_parsed is not None:
                pub_dt = datetime(*pub_parsed[:6], tzinfo=timezone.utc)
                if pub_dt < cutoff:
                    continue

            bucket.append(
                RawFeedItem(
                    source_name=name,
                    title=title,
                    link=link,
                    published=getattr(entry, "published", ""),
                    summary=getattr(entry, "summary", "")[:800],
                )
            )
        if bucket:
            per_feed_buckets.append(bucket)

    # Interleave across feeds so every source gets fair representation
    interleaved: list[RawFeedItem] = []
    idx = 0
    while True:
        added = False
        for b in per_feed_buckets:
            if idx < len(b):
                interleaved.append(b[idx])
                added = True
        if not added:
            break
        idx += 1
    return interleaved
