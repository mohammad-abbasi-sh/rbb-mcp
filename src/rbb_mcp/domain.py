"""Domain logic: shape rbb24's official RSS feeds and article pages
into compact dicts (stdlib only).

Data source: the official rbb24 RSS feeds (no key, no login) —
main feed https://www.rbb24.de/index.xml/feed=rss.xml (55 items,
newest first), the two regional feeds
https://www.rbb24.de/berlin/index.xml/feed=rss.xml (114 items) and
.../brandenburg/index.xml/feed=rss.xml (74 items), and the five
section feeds .../politik/ (130), .../sport/ (91), .../kultur/,
.../wirtschaft/ and .../panorama/index.xml/feed=rss.xml — plus
article pages, whose full text comes from the JSON-LD NewsArticle
articleBody when present, falling back to the page's component-text
paragraphs (the body divs follow the <article> header block)
(verified live 2026-12-01: a Politik article with no JSON-LD body
yields 4 paragraphs / 1,072 chars from SSR; a Kultur article
yields a 3,927-char JSON-LD body and 3,834 chars from SSR).

Honest limitations (verified live 2026-12-01):
- Feed items carry NO <category>, NO author and NO image — the
  section is derived from the link path (/politik/, /panorama/,
  /sport/, /kultur/, /wirtschaft/, ...), the region only from
  which regional feed the item came from. There is no topics tool
  and no by-author tool.
- Many feed items carry an EMPTY <description> (29 of 55 in the
  main feed — breaking-news flashes) — they are returned with an
  empty teaser, never padded with invented text.
- Article pages carry NO named author (no "Von ..." byline, no
  author in JSON-LD) — rbb_get_article returns author "".
- The feed's copyright comment restricts use to non-commercial
  offers and forbids archiving — this server is read-only,
  non-commercial (PolyForm Noncommercial) and fetches live on
  every call; nothing is stored.
- Video pages (/av/av24/video-*.html) carry a short JSON-LD
  articleBody (268 chars sampled) — kind="video", usually
  teaser_only=true.
- NO paywall: rbb is a public broadcaster, all articles are
  free — zero paywall markers on either sampled article and none
  in the feeds. No paywall branch is implemented; a page with no
  usable body raises ValueError, never a fabricated paywall claim.
"""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

BASE = "https://www.rbb24.de"
MAIN_FEED = f"{BASE}/index.xml/feed=rss.xml"
REGION_FEEDS = {
    "berlin": f"{BASE}/berlin/index.xml/feed=rss.xml",
    "brandenburg": f"{BASE}/brandenburg/index.xml/feed=rss.xml",
}
REGION_LABELS = {
    "berlin": "Berlin",
    "brandenburg": "Brandenburg",
}
SECTION_FEEDS = {
    "politik": f"{BASE}/politik/index.xml/feed=rss.xml",
    "sport": f"{BASE}/sport/index.xml/feed=rss.xml",
    "kultur": f"{BASE}/kultur/index.xml/feed=rss.xml",
    "wirtschaft": f"{BASE}/wirtschaft/index.xml/feed=rss.xml",
    "panorama": f"{BASE}/panorama/index.xml/feed=rss.xml",
}
SECTION_LABELS = {
    "politik": "Politik",
    "sport": "Sport",
    "kultur": "Kultur",
    "wirtschaft": "Wirtschaft",
    "panorama": "Panorama",
}
REGIONS = tuple(REGION_FEEDS)
SECTIONS = tuple(SECTION_FEEDS)
# Feeds searched by rbb_search_news: main + all sections (region
# feeds only repeat section-filed items, so they are skipped).
SEARCH_FEEDS = (MAIN_FEED, *SECTION_FEEDS.values())
BERLIN_TZ = ZoneInfo("Europe/Berlin")


def validate_limit(limit: int) -> int:
    """Clamp/validate the page size (feeds carry 55-130 items)."""
    if not 1 <= limit <= 60:
        raise ValueError(f"limit out of range: {limit} (expected 1..60)")
    return limit


def validate_region(region: str) -> str:
    """Region slug, case-insensitively: berlin or brandenburg."""
    key = (region or "").strip().casefold()
    if key not in REGION_FEEDS:
        raise ValueError(
            "unknown region: "
            f"{region!r} (expected 'berlin' or 'brandenburg')"
        )
    return key


def validate_section(section: str) -> str:
    """Section slug, case-insensitively: politik, sport, kultur,
    wirtschaft or panorama."""
    key = (section or "").strip().casefold()
    if key not in SECTION_FEEDS:
        raise ValueError(
            "unknown section: "
            f"{section!r} (expected one of {', '.join(SECTIONS)})"
        )
    return key


_TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(raw: str) -> str:
    text = _TAG_RE.sub("", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _rfc822(date_text: str) -> str | None:
    if not date_text:
        return None
    try:
        dt = parsedate_to_datetime(date_text.strip())
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except (ValueError, TypeError):
        return None


def _german_datetime(date_text: str) -> str | None:
    """'01.12.2026 11:09:42' (Europe/Berlin) -> UTC ISO string."""
    if not date_text:
        return None
    try:
        dt = datetime.strptime(date_text.strip(), "%d.%m.%Y %H:%M:%S")
    except ValueError:
        return None
    return dt.replace(tzinfo=BERLIN_TZ).astimezone(timezone.utc).isoformat()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def canonical_link(link: str) -> str:
    """Strip tracking query params from a feed link."""
    parsed = urlparse(link)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def _section_from_link(link: str) -> str:
    """First path segment of an rbb24 article URL, e.g. 'politik'
    for /politik/beitrag/... — '' when it is not a known section
    (e.g. the channel's /index.html link)."""
    parts = [p for p in urlparse(link).path.split("/") if p]
    if not parts:
        return ""
    first = parts[0].casefold()
    return first if first in SECTION_LABELS else ""


def compact_item(item: ET.Element, region: str = "") -> dict | None:
    """One RSS <item>: title, canonical link, teaser (the plain-
    text description — often empty for breaking-news flashes),
    publish time, section (from the link path) and region (only
    when the item came from a regional feed).

    Returns None for off-site links (none seen in the feeds as of
    2026-12-01 — all 469 sampled links are rbb24.de — but the
    guard stays) and for the channel's own /index.html link.
    """
    link = ""
    for child in item:
        if _local(child.tag) == "link" and (child.text or "").strip():
            link = canonical_link(child.text.strip())
            break
    if not link.startswith("https://www.rbb24.de/"):
        return None
    if urlparse(link).path.rstrip("/") in ("", "/index.html"):
        return None
    title = ""
    description = ""
    published = None
    for child in item:
        name = _local(child.tag)
        if name == "title":
            title = html.unescape((child.text or "").strip())
        elif name == "description":
            description = _strip_tags(child.text or "")
        elif name == "pubDate":
            published = _rfc822(child.text or "")
    if not title:
        title = description
    return {
        "title": title,
        "link": link,
        "description": description,
        "published": published,
        "section": _section_from_link(link),
        "region": region,
    }


def parse_rss(xml_text: str, region: str = "") -> dict:
    """Parse an rbb24 RSS feed into {feed_title, count, items}.
    Raises ValueError on malformed XML or a non-RSS document."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ValueError(f"invalid RSS XML: {e}") from e
    if _local(root.tag) != "rss":
        raise ValueError("unexpected feed shape: no <rss> element")
    channel = root.find("channel")
    if channel is None:
        raise ValueError("unexpected feed shape: no <channel> element")
    title_elem = channel.find("title")
    feed_title = (
        html.unescape((title_elem.text or "").strip())
        if title_elem is not None
        else ""
    )
    items = []
    for item in channel.findall("item"):
        compacted = compact_item(item, region=region)
        if compacted is not None:
            items.append(compacted)
    return {
        "feed_title": feed_title,
        "count": len(items),
        "items": items,
    }


def sections_directory() -> list:
    """The sections and regions with their official feed URLs —
    static (the feeds carry no category data to derive this from
    live)."""
    out = []
    for slug in SECTIONS:
        out.append({
            "kind": "section",
            "slug": slug,
            "label": SECTION_LABELS[slug],
            "feed": SECTION_FEEDS[slug],
        })
    for slug in REGIONS:
        out.append({
            "kind": "region",
            "slug": slug,
            "label": REGION_LABELS[slug],
            "feed": REGION_FEEDS[slug],
        })
    return out


_LD_RE = re.compile(
    r'<script type="application/ld\+json">(.*?)</script>', re.S | re.I
)
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
_TIME_RE = re.compile(r'<time[^>]*datetime="([^"]+)"', re.I)
_ARTICLE_OPEN_RE = re.compile(
    r'<article[^>]*class="article"[^>]*>', re.S | re.I
)
_COMPONENT_TEXT_RE = re.compile(
    r'<div class="component-text[^"]*"[^>]*>', re.S | re.I
)
# The audio line ("Sendung: rbb 88.8, 01.12.2026, 10:30 Uhr ...")
# lives inside a component-text div — it is not article text.
_DROP_PREFIXES = ("Sendung:",)


def _json_ld(html_text: str) -> dict:
    """Best JSON-LD data: the NewsArticle/Article block's
    articleBody + datePublished + headline, when present. Some
    rbb24 pages carry only an AudioObject block (no body)."""
    body = ""
    published = None
    headline = ""
    for m in _LD_RE.finditer(html_text):
        try:
            data = json.loads(m.group(1))
        except (json.JSONDecodeError, ValueError):
            continue
        blocks = data.get("@graph", [data]) if isinstance(data, dict) else []
        for block in blocks:
            if not isinstance(block, dict):
                continue
            if block.get("@type") in ("NewsArticle", "Article"):
                if block.get("articleBody"):
                    body = str(block["articleBody"]).strip()
                if block.get("datePublished") and not published:
                    published = str(block["datePublished"])
                if block.get("headline") and not headline:
                    headline = str(block["headline"]).strip()
            if not published and block.get("datePublished"):
                published = str(block["datePublished"])
    return {"body": body, "published": published, "headline": headline}


def _article_block(html_text: str) -> str:
    """The <article class="article"> block, found by depth-counting
    <article> tags. Returns "" when there is no such block."""
    m = _ARTICLE_OPEN_RE.search(html_text)
    if not m:
        return ""
    start = m.start()
    depth = 0
    for mm in re.finditer(r"</?article\b", html_text[start:]):
        if mm.group(0) == "<article":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return html_text[start:start + mm.end()]
    return html_text[start:]


def _ssr_body(html_text: str) -> str:
    """Body text from the page's <div class="component-text ...">
    paragraphs, in document order. The body lives in the
    container__article-component divs that FOLLOW the <article
    class="article"> header block (the header closes before the
    body starts), so the search is page-wide, not restricted to
    the <article> block. Image captions (ardplayer-container),
    the related-article "clinker" (a nested <article>, no
    component-text divs) and the audio line ("Sendung: ...") are
    not component-text paragraphs and are excluded.
    De-duplicates identical paragraphs. Raises ValueError when
    no usable body paragraphs are found."""
    paras: list[str] = []
    seen: set[str] = set()
    for dm in _COMPONENT_TEXT_RE.finditer(html_text):
        sub = html_text[dm.start():]
        depth = 0
        end = None
        for mm in re.finditer(r"</?div\b", sub):
            if mm.group(0) == "<div":
                depth += 1
            else:
                depth -= 1
                if depth == 0:
                    end = mm.end()
                    break
        div_html = sub[:end] if end is not None else sub
        for pm in re.finditer(r"<p[^>]*>(.*?)</p>", div_html, re.S | re.I):
            text = _strip_tags(pm.group(1))
            if not text:
                continue
            if text.startswith(_DROP_PREFIXES):
                continue  # audio line, not article text
            if text in seen:
                continue  # repeated paragraph
            seen.add(text)
            paras.append(text)
    body = "\n\n".join(paras).strip()
    if not body:
        raise ValueError(
            "no article text found on this page (the <article> body is "
            "empty after filtering)"
        )
    return body


def parse_article(html_text: str, url: str = "") -> dict:
    """Extract the article from an rbb24.de page.

    The body comes from the JSON-LD NewsArticle articleBody when
    present, else from the page's component-text paragraphs (the
    body divs follow the <article> header block). The
    headline is the <h1>, the date the JSON-LD datePublished or
    the <time datetime> (German format, Europe/Berlin). rbb24
    pages carry NO named author — author is always "". Video
    pages (/av/...) return kind="video" with a short description.
    rbb is a public broadcaster — all articles are free, there is
    no paywall. Returns {title, description, body, author,
    published, section, word_count, teaser_only, kind}. Raises
    ValueError when no usable text is found.
    """
    ld = _json_ld(html_text)
    article_html = _article_block(html_text) or html_text
    h1 = _H1_RE.search(article_html)
    title = _strip_tags(h1.group(1)) if h1 else ""
    if not title:
        title = ld["headline"]
    if not title:
        title_match = re.search(
            r"<title[^>]*>(.*?)</title>", html_text, re.S | re.I
        )
        if title_match:
            title = _strip_tags(title_match.group(1))
            title = re.sub(r"\s*\|\s*rbb24.*$", "", title)
    published = ld["published"]
    if not published:
        time_m = _TIME_RE.search(article_html) or _TIME_RE.search(html_text)
        if time_m:
            published = _german_datetime(time_m.group(1))
    body = ld["body"]
    if not body:
        body = _ssr_body(html_text)
    # The teaser is the first component-text paragraph (the lede);
    # JSON-LD pages carry no separate teaser, so description is
    # the first body paragraph.
    description = body.split("\n\n", 1)[0] if body else ""
    kind = "video" if "/av/" in urlparse(url).path else "article"
    # Video pages carry only a short description, not a full
    # article text; article pages return their full text, however
    # short the item is.
    teaser_only = kind == "video"
    return {
        "title": title,
        "description": description,
        "body": body,
        "author": "",
        "published": published,
        "section": _section_from_link(url),
        "word_count": len(body.split()),
        "teaser_only": teaser_only,
        "kind": kind,
    }


def search_items(items: list, query: str) -> list:
    """Case-insensitive substring match over title + description
    + section."""
    q = (query or "").strip().casefold()
    if not q:
        raise ValueError("query must not be empty")
    return [
        it for it in items
        if q in (it.get("title") or "").casefold()
        or q in (it.get("description") or "").casefold()
        or q in (it.get("section") or "").casefold()
    ]


def dedupe_sort(items: list) -> list:
    """De-duplicate by canonical link, newest first (empty publish
    time sorts last)."""
    seen: dict[str, dict] = {}
    order: list[dict] = []
    for it in items:
        if it["link"] not in seen:
            seen[it["link"]] = it
            order.append(it)
    order.sort(key=lambda it: it.get("published") or "", reverse=True)
    return order
