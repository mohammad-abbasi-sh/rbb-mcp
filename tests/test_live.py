"""Live tests — hit the real rbb24.de RSS feeds and article pages.
Cautious: few requests.

Run:  pytest tests/test_live.py -v
Skip: pytest -m "not live"  (or set RBB_SKIP_LIVE=1)
"""
import json
import os
import pathlib
import sys
import unittest

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from rbb_mcp import server as srv

pytestmark = pytest.mark.live
SKIP = os.environ.get("RBB_SKIP_LIVE") == "1"


@pytest.mark.skipif(SKIP, reason="RBB_SKIP_LIVE=1")
class TestLive(unittest.TestCase):
    def test_latest_live(self):
        out = json.loads(srv.rbb_latest(limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        # Titles + links are always present; descriptions are
        # often empty (breaking-news flashes), so not asserted.
        self.assertTrue(all(i["title"] and i["link"] for i in out["items"]))
        self.assertTrue(all(
            i["link"].startswith("https://www.rbb24.de/") for i in out["items"]
        ))
        print(f"\nLIVE latest: {out['count']} items, first: {out['items'][0]['title']}")

    def test_region_live(self):
        for region in ("berlin", "brandenburg"):
            out = json.loads(srv.rbb_region(region, limit=3))
            self.assertNotIn("error", out)
            self.assertGreaterEqual(out["count"], 1)
            self.assertTrue(all(
                i["region"] == region for i in out["items"]
            ))
            print(f"\nLIVE region {region}: {out['count']} items")

    def test_region_invalid_live(self):
        out = json.loads(srv.rbb_region("hamburg", limit=3))
        self.assertIn("error", out)

    def test_section_live(self):
        out = json.loads(srv.rbb_section("politik", limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        self.assertTrue(all(
            i["section"] == "politik" for i in out["items"]
        ))
        print(f"\nLIVE section politik: {out['count']} items")

    def test_section_invalid_live(self):
        out = json.loads(srv.rbb_section("deutschland", limit=3))
        self.assertIn("error", out)

    def test_search_live(self):
        out = json.loads(srv.rbb_search_news("Berlin", limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        print(f"\nLIVE search 'Berlin': {out['total_results']} hits")

    def test_sections_live(self):
        out = json.loads(srv.rbb_sections())
        self.assertNotIn("error", out)
        self.assertEqual(out["count"], 7)

    def test_get_article_live(self):
        latest = json.loads(srv.rbb_latest(limit=1))
        self.assertNotIn("error", latest)
        url = latest["items"][0]["link"]
        out = json.loads(srv.rbb_get_article(url))
        self.assertNotIn("error", out)
        self.assertTrue(out["title"])
        self.assertGreaterEqual(out["word_count"], 1)
        print(f"\nLIVE article: {out['title'][:80]} ({out['word_count']} words, kind={out['kind']})")

    def test_health_live(self):
        out = json.loads(srv.rbb_health())
        self.assertEqual(out["status"], "ok")
        print(f"\nLIVE health: {out}")
