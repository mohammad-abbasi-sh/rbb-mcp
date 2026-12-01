"""MCP server: unofficial read-only access to rbb24 (rbb24.de), the
Rundfunk Berlin-Brandenburg — ARD public broadcaster for Berlin
and Brandenburg (about 6.2 million people in its coverage area)
— via its official RSS feeds (no key, no login) and article pages
(full text from the JSON-LD NewsArticle articleBody when present,
else from the server-rendered <article class="article"> block's
component-text paragraphs)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from . import domain as _dom
from . import http as _http

INSTRUCTIONS = """\
Unofficial read-only MCP server for rbb24 (rbb24.de), the
Rundfunk Berlin-Brandenburg — ARD public broadcaster for Berlin
and Brandenburg (about 6.2 million people in its coverage area)
— via its official RSS feeds (no key, no login) and article
pages. The latest news (the main feed, 55 items, newest first),
news by region (berlin / brandenburg — the two regional feeds,
114 and 74 items), news by section (politik, sport, kultur,
wirtschaft, panorama — the five section feeds), keyword search
across the main + section feeds (title + teaser + section),
the sections and regions directory, and full article text (the
JSON-LD NewsArticle articleBody when present — a Kultur article
sampled 3,927 chars — else the server-rendered <article
class="article"> block's component-text paragraphs — a Politik
article sampled 4 paragraphs). Feed items carry no category,
author or image, so the section comes from the link path and
there is no topics or by-author tool; article pages carry no
named author either. Many main-feed items are breaking-news
flashes with an empty teaser — they are returned as-is, never
padded. Video pages (/av/...) return kind="video" with a short
description. rbb is a public broadcaster — all articles are
free, there is no paywall. The feeds' own terms restrict use to
non-commercial offers and forbid archiving — this server fetches
live on every call and stores nothing. Built by Mohammad Abbasi \
(mohammad-abbasi-sh) — https://almanibama.ir · https://mabbasi.ir \
— Germany MCP factory.\
"""


_SOURCE = "rbb24.de"
_DISCLAIMER = "Unofficial read-only data from rbb24's public RSS feeds and article pages; verify on the site before acting on it."


def _envelope() -> dict:
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": _SOURCE,
        "disclaimer": _DISCLAIMER,
    }


def _ok(payload: dict) -> str:
    return json.dumps({**_envelope(), **payload}, ensure_ascii=False)


def _err(e: Exception) -> str:
    return _ok({"error": str(e)})


mcp = FastMCP("rbb-mcp", instructions=INSTRUCTIONS)


def _feed_items(url: str, region: str = "") -> dict:
    parsed = _dom.parse_rss(_http.fetch_feed(url), region=region)
    merged = _dom.dedupe_sort(parsed["items"])
    return {
        "feed_title": parsed["feed_title"],
        "total_results": len(merged),
        "items": merged,
    }


def _feed_page(url: str, limit: int, region: str = "") -> dict:
    data = _feed_items(url, region=region)
    return {
        "feed_title": data["feed_title"],
        "total_results": data["total_results"],
        "count": min(limit, data["total_results"]),
        "items": data["items"][:limit],
    }


@mcp.tool()
def rbb_latest(limit: int = 10) -> str:
    """Top rbb24 news (the official main RSS feed, 55 items),
    newest first. limit: 1..60 (default 10). Every item carries
    a title, a per-article link for rbb_get_article, a teaser
    (empty for breaking-news flashes — 29 of 55 items), the
    section (from the link path: politik, panorama, sport,
    kultur, wirtschaft, ...) and publish time. The feed carries
    no category, author or image."""
    try:
        lim = _dom.validate_limit(limit)
        out = _feed_page(_dom.MAIN_FEED, lim)
    except (_http.RBBError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def rbb_region(region: str, limit: int = 10) -> str:
    """Latest rbb24 news from one region (the official regional
    RSS feed). region: "berlin" (114 items) or "brandenburg"
    (74 items). limit: 1..60 (default 10). Same item shape as
    rbb_latest; the region is the feed the item came from."""
    try:
        if not (region or "").strip():
            return _ok({"error": "region must not be empty"})
        key = _dom.validate_region(region)
        lim = _dom.validate_limit(limit)
        out = _feed_page(_dom.REGION_FEEDS[key], lim, region=key)
        out["region"] = _dom.REGION_LABELS[key]
    except (_http.RBBError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def rbb_section(section: str, limit: int = 10) -> str:
    """Latest rbb24 news from one section (the official section
    RSS feed). section: "politik" (130 items), "sport" (91),
    "kultur", "wirtschaft" or "panorama". limit: 1..60
    (default 10). Same item shape as rbb_latest."""
    try:
        if not (section or "").strip():
            return _ok({"error": "section must not be empty"})
        key = _dom.validate_section(section)
        lim = _dom.validate_limit(limit)
        out = _feed_page(_dom.SECTION_FEEDS[key], lim)
    except (_http.RBBError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def rbb_search_news(query: str, limit: int = 10) -> str:
    """Search rbb24 news by keyword (title + teaser + section)
    across the official main RSS feed and the five section feeds.
    query: free text, e.g. "Berlin" or "SPD". limit: 1..60
    (default 10). Newest first, de-duplicated by link."""
    try:
        if not (query or "").strip():
            return _ok({"error": "query must not be empty"})
        lim = _dom.validate_limit(limit)
        all_items: list = []
        for url in _dom.SEARCH_FEEDS:
            all_items.extend(_feed_items(url)["items"])
        merged = _dom.dedupe_sort(all_items)
        found = _dom.search_items(merged, query.strip())
        out = {
            "query": query.strip(),
            "total_results": len(found),
            "count": min(lim, len(found)),
            "items": found[:lim],
        }
    except (_http.RBBError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def rbb_sections() -> str:
    """The rbb24 sections and regions with their official RSS
    feed URLs — politik, sport, kultur, wirtschaft, panorama,
    berlin, brandenburg. Use rbb_section / rbb_region to read
    one section's or region's stories. (Static directory: the
    feeds carry no category data to derive this from live.)"""
    out = {
        "total_results": len(_dom.sections_directory()),
        "count": len(_dom.sections_directory()),
        "sections": _dom.sections_directory(),
    }
    return _ok(out)


@mcp.tool()
def rbb_get_article(url: str) -> str:
    """Full text of one rbb24 article page (the JSON-LD
    NewsArticle articleBody when present, else the
    server-rendered <article class="article"> block's
    component-text paragraphs). url: an rbb24.de article URL,
    e.g. from rbb_latest (/politik/beitrag/2026/12/<slug>.html).
    Returns title, publish time, section, body text and its word
    count. rbb24 pages carry no named author (author is always
    ""). Video pages (/av/...) return kind="video" with a short
    description. rbb is a public broadcaster — all articles are
    free, there is no paywall. Feed URLs, the home page and
    off-site links are refused. Nothing is ever fabricated."""
    try:
        if not (url or "").strip():
            return _ok({"error": "url must not be empty"})
        url = url.strip()
        article = _dom.parse_article(_http.fetch_article(url), url)
        note = ""
        if article["teaser_only"]:
            note = (
                "Only a short description is available for this "
                "video page; the video itself is not transcribed."
            )
        out = {
            "url": url,
            "title": article["title"],
            "author": article["author"],
            "published": article["published"],
            "section": article["section"],
            "kind": article["kind"],
            "teaser_only": article["teaser_only"],
            "word_count": article["word_count"],
            "body": article["body"],
            "description": article["description"],
            "note": note,
        }
    except (_http.RBBError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def rbb_health() -> str:
    """Check whether the rbb24 RSS feed is reachable right now.

    Returns status ok (HTTP 200), blocked (HTTP 403/429 — bot wall
    or rate limit) or error, plus the HTTP status and the probed
    URL. One polite request; it does not fetch any listings."""
    return _ok(_http.health_check())


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    sys.exit(main())
