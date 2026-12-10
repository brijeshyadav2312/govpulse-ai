"""Direct scrapers for primary Indian Government official portals."""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import httpx

from src.rss_fetcher import RawFeedItem

OFFICIAL_PORTAL_TARGETS: list[dict[str, str]] = [
    {"name": "UPSC Official", "url": "https://upsc.gov.in/whats-new"},
    {"name": "SSC Official", "url": "https://ssc.gov.in/"},
    {"name": "IBPS Official", "url": "https://www.ibps.in/"},
    {"name": "Employment News", "url": "https://employmentnews.gov.in/NewEmp/Home.aspx"},
]

_RECRUITMENT_KEYWORDS = (
    "recruitment",
    "vacancy",
    "vacancies",
    "advertisement",
    "notification",
    "online form",
    "apply",
    "crp",
    "examination",
    "scientist",
    "engineer",
    "officer",
)

_IGNORE_KEYWORDS = (
    "result",
    "admit card",
    "answer key",
    "cut off",
    "tender",
    "corrigendum",
    "login",
    "archive",
)


def fetch_official_portal_items(
    max_per_portal: int = 5, timeout: float = 8.0
) -> list[RawFeedItem]:
    """Scrape latest recruitment links directly from primary official portals."""
    items: list[RawFeedItem] = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; GovPulseBot/1.0)"}

    for target in OFFICIAL_PORTAL_TARGETS:
        name = target["name"]
        url = target["url"]
        try:
            resp = httpx.get(url, follow_redirects=True, timeout=timeout, headers=headers)
            if resp.status_code >= 400:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            seen_links: set[str] = set()
            count = 0
            for a in soup.find_all("a", href=True):
                if count >= max_per_portal:
                    break
                title = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
                if len(title) < 15 or len(title) > 180:
                    continue
                lower_t = title.lower()
                if any(bad in lower_t for bad in _IGNORE_KEYWORDS):
                    continue
                if not any(kw in lower_t for kw in _RECRUITMENT_KEYWORDS):
                    continue
                href = urljoin(str(resp.url), a["href"].strip())
                if not href.startswith("http") or href in seen_links:
                    continue
                seen_links.add(href)
                items.append(
                    RawFeedItem(
                        source_name=name,
                        title=title,
                        link=href,
                        published="",
                        summary=f"Direct official notice from {name}: {title}",
                    )
                )
                count += 1
        except Exception:
            continue
    return items
