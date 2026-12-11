from __future__ import annotations

from app import _dedupe_unseen
from src.gemini_engine import _item_body
from src.rss_fetcher import RawFeedItem


def _item(*, link: str, summary: str = "", page_text: str = "") -> RawFeedItem:
    return RawFeedItem(
        source_name="Test",
        title="UP Police Constable Recruitment 2027",
        link=link,
        published="Thu, 10 Dec 2026 16:14:39 +0000",
        summary=summary,
        page_text=page_text,
    )


def test_item_body_uses_summary_when_page_is_a_bot_wall() -> None:
    item = _item(
        link="https://example.com/blocked",
        summary="UP Police Constable Online Form 2026 for 2954 Post",
        page_text="Access denied.",
    )

    body = _item_body(item)

    assert "2954 Post" in body
    assert "Access denied" not in body


def test_item_body_keeps_rich_page_text() -> None:
    page = "UPPRPB has announced 2954 Constable posts. " * 10
    item = _item(link="https://example.com/full", summary="Short blurb", page_text=page)

    body = _item_body(item)

    assert "UPPRPB has announced" in body
    assert len(body) >= len(page)


def test_dedupe_unseen_keeps_first_copy_of_each_url() -> None:
    first = _item(link="https://example.com/notice")
    duplicate = _item(link="https://example.com/notice")
    other = _item(link="https://example.com/other")

    result = _dedupe_unseen([first, duplicate, other])

    assert [item.link for item in result] == [
        "https://example.com/notice",
        "https://example.com/other",
    ]
