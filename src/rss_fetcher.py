"""RSS/Atom feed fetcher for fast, low-cost government job discovery."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
import re

from bs4 import BeautifulSoup
import feedparser
import httpx

# Feeds and article pages are parsed into full element trees, so a scan's peak
# memory is driven by how many documents are in flight at once, not by how much
# text is finally kept. Small batches keep that peak flat on a 512 MB instance.
_FEED_WORKERS = max(1, int(os.getenv("RSS_FETCH_WORKERS", "4")))
_FEED_BATCH = max(1, int(os.getenv("RSS_FETCH_BATCH", "8")))
_PAGE_WORKERS = max(1, int(os.getenv("PAGE_FETCH_WORKERS", "4")))
_PAGE_MAX_BYTES = max(64 * 1024, int(os.getenv("PAGE_MAX_BYTES", str(1024 * 1024))))
_HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GovJobBot/1.0)"}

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


_ANTI_BOT_MARKERS = (
    "verify you are human",
    "checking your browser",
    "cf-browser-verification",
    "cf-chl-",
    "g-recaptcha",
    "h-captcha",
    "challenges.cloudflare.com",
    "enable javascript and cookies to continue",
)

_AD_NOISE_PATTERN = re.compile(
    r"(sidebar|advertisement|adsense|ad-box|popup|modal|related-post)", re.IGNORECASE
)


def extract_clean_article(html: str, url: str, max_chars: int = 8000) -> str:
    """Extract main article text & official outbound links, skipping CAPTCHA/ad noise."""
    lower_html = html.lower()
    if any(marker in lower_html for marker in _ANTI_BOT_MARKERS):
        return ""

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "aside", "iframe"]):
        tag.decompose()
    for el in soup.find_all(attrs={"class": _AD_NOISE_PATTERN}):
        el.decompose()
    for el in soup.find_all(attrs={"id": _AD_NOISE_PATTERN}):
        el.decompose()

    container = soup.select_one("article, .post-body, .entry-content, .post-content, main")
    if container is None or len(container.get_text(" ", strip=True)) < 200:
        container = soup

    source_domain = httpx.URL(url).host.lower().removeprefix("www.")
    outbound_links: list[str] = []
    seen_hrefs: set[str] = set()
    for a in container.find_all("a", href=True):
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

    text = re.sub(r"\s+", " ", container.get_text(" ", strip=True))
    links_block = "\nOUTBOUND OFFICIAL LINKS:\n" + "\n".join(outbound_links[:15]) if outbound_links else ""
    budget = max(1000, max_chars - len(links_block))
    return text[:budget] + links_block


def fetch_page_text(url: str, max_chars: int = 8000) -> str:
    """Fetch a web page, extract clean text, and append outbound official links.

    The body is streamed and capped so a runaway page (some portals serve
    multi-megabyte HTML) cannot blow the scan's memory budget before
    BeautifulSoup even starts.
    """
    try:
        with httpx.stream(
            "GET",
            url,
            follow_redirects=True,
            timeout=15.0,
            headers=_HTTP_HEADERS,
        ) as resp:
            resp.raise_for_status()
            declared = resp.headers.get("content-length", "")
            if declared.isdigit() and int(declared) > _PAGE_MAX_BYTES:
                return ""
            body = bytearray()
            for chunk in resp.iter_bytes():
                body.extend(chunk)
                if len(body) >= _PAGE_MAX_BYTES:
                    break
            if not body:
                return ""
            charset = "utf-8"
            try:
                charset = resp.charset_encoding or "utf-8"
            except Exception:
                pass
            html = bytes(body).decode(charset, errors="replace")
        return extract_clean_article(html, url, max_chars=max_chars)
    except Exception:
        return ""


def enrich_with_page_text(
    items: list[RawFeedItem], max_workers: int | None = None
) -> list[RawFeedItem]:
    """Fetch article text concurrently and return enriched feed items."""
    if not items:
        return []
    workers = min(max_workers or _PAGE_WORKERS, len(items))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        page_texts = list(pool.map(lambda item: fetch_page_text(item.link), items))
    return [
        RawFeedItem(
            source_name=item.source_name,
            title=item.title,
            link=item.link,
            published=item.published,
            summary=item.summary,
            page_text=text,
        )
        for item, text in zip(items, page_texts)
    ]


def _fetch_feed(
    feed: dict[str, str], max_per_feed: int, cutoff: datetime
) -> list[RawFeedItem]:
    name = feed["name"]
    url = feed["url"]
    try:
        limit = max(1, min(max_per_feed, int(feed.get("max_items", max_per_feed))))
    except (TypeError, ValueError):
        limit = max_per_feed
    bucket: list[RawFeedItem] = []
    try:
        resp = httpx.get(
            url,
            follow_redirects=True,
            timeout=12.0,
            headers=_HTTP_HEADERS,
        )
        resp.raise_for_status()
        parsed = feedparser.parse(resp.text)
    except Exception:
        return bucket

    for entry in parsed.entries:
        if len(bucket) >= limit:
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
    return bucket


def fetch_rss_items(
    feeds: list[dict[str, str]],
    max_per_feed: int = 10,
    max_age_days: int = 30,
) -> list[RawFeedItem]:
    """Fetch recent job-opening entries across feeds, skipping stale/non-job items.

    Feeds are fetched in small batches so only a handful of parsed XML trees
    exist at once. Keeping all 37 feeds in flight used to hold ~70 MB of
    transient element trees during every scan.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    if not feeds:
        return []

    per_feed_buckets: list[list[RawFeedItem]] = []
    for start in range(0, len(feeds), _FEED_BATCH):
        chunk = feeds[start : start + _FEED_BATCH]
        with ThreadPoolExecutor(max_workers=min(_FEED_WORKERS, len(chunk))) as pool:
            per_feed_buckets.extend(
                pool.map(lambda feed: _fetch_feed(feed, max_per_feed, cutoff), chunk)
            )

    # Interleave across feeds so every source gets fair representation
    interleaved: list[RawFeedItem] = []
    idx = 0
    while True:
        added = False
        for bucket in per_feed_buckets:
            if idx < len(bucket):
                interleaved.append(bucket[idx])
                added = True
        if not added:
            break
        idx += 1
    return interleaved
