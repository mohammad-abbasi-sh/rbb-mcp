"""Offline tests — parse the recorded rbb24 fixtures only,
no network.

Run:  pytest tests/test_domain.py -v
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from rbb_mcp import domain as dom

FIX = pathlib.Path(__file__).resolve().parent / "fixtures"


def _read(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


class TestParseRss(unittest.TestCase):
    def setUp(self):
        self.feed = dom.parse_rss(_read("feed.xml"))
        self.items = self.feed["items"]

    def test_feed_shape(self):
        # 55 items in the XML; the channel <link> is not an item.
        self.assertEqual(self.feed["count"], 55)
        self.assertEqual(len(self.items), 55)
        self.assertEqual(
            self.feed["feed_title"],
            "rbb24 - Nachrichten aus Berlin und Brandenburg | rbb24",
        )

    def test_first_item_fields(self):
        first = self.items[0]
        self.assertEqual(
            first["title"],
            "Berlin: SPD-Mitglieder werben in offenem Brief für Rot-Grün-Rot",
        )
        self.assertEqual(
            first["link"],
            "https://www.rbb24.de/politik/beitrag/2026/12/"
            "spd-mitglieder-offener-brief-rot-gruen-rot-regierung.html",
        )
        # Breaking-news flashes carry an empty description.
        self.assertEqual(first["description"], "")
        self.assertEqual(first["published"], "2026-12-01T10:09:42+00:00")
        self.assertEqual(first["section"], "politik")
        self.assertEqual(first["region"], "")

    def test_empty_descriptions_are_kept(self):
        # 29 of 55 main-feed items are breaking-news flashes with
        # no teaser — returned as-is, never padded.
        bare = [i for i in self.items if not i["description"]]
        self.assertEqual(len(bare), 29)

    def test_section_from_link_path(self):
        counts = {}
        for i in self.items:
            counts[i["section"]] = counts.get(i["section"], 0) + 1
        self.assertEqual(counts.get("panorama"), 25)
        self.assertEqual(counts.get("sport"), 14)
        self.assertEqual(counts.get("politik"), 8)
        self.assertEqual(counts.get("kultur"), 5)
        self.assertEqual(counts.get("wirtschaft"), 3)

    def test_no_offsite_links(self):
        self.assertTrue(all(
            i["link"].startswith("https://www.rbb24.de/")
            for i in self.items
        ))

    def test_no_query_params_in_links(self):
        self.assertTrue(all("?" not in i["link"] for i in self.items))

    def test_no_author_or_image_in_feed(self):
        # The feed carries no dc:creator and no media — the item
        # shape has neither key.
        self.assertTrue(all("author" not in i for i in self.items))
        self.assertTrue(all("image_url" not in i for i in self.items))

    def test_dedupe_sort_newest_first(self):
        merged = dom.dedupe_sort(self.items * 2)
        self.assertEqual(len(merged), 55)
        pubs = [i["published"] for i in merged]
        self.assertEqual(pubs, sorted(pubs, reverse=True))

    def test_invalid_xml(self):
        with self.assertRaises(ValueError):
            dom.parse_rss("<not xml")


class TestRegionAndSectionFeeds(unittest.TestCase):
    def test_berlin_feed(self):
        feed = dom.parse_rss(_read("feed-berlin.xml"), region="berlin")
        self.assertEqual(feed["count"], 114)
        self.assertTrue(all(i["region"] == "berlin" for i in feed["items"]))
        # Region-feed items are filed under sections, not /berlin/.
        self.assertTrue(all(i["section"] for i in feed["items"]))

    def test_politik_feed(self):
        feed = dom.parse_rss(_read("feed-politik.xml"))
        self.assertEqual(feed["count"], 130)
        self.assertTrue(all(i["section"] == "politik" for i in feed["items"]))


class TestValidation(unittest.TestCase):
    def test_validate_limit(self):
        self.assertEqual(dom.validate_limit(10), 10)
        with self.assertRaises(ValueError):
            dom.validate_limit(0)
        with self.assertRaises(ValueError):
            dom.validate_limit(61)

    def test_validate_region(self):
        self.assertEqual(dom.validate_region("Berlin"), "berlin")
        self.assertEqual(dom.validate_region("BRANDENBURG"), "brandenburg")
        with self.assertRaises(ValueError):
            dom.validate_region("hamburg")

    def test_validate_section(self):
        self.assertEqual(dom.validate_section("Politik"), "politik")
        self.assertEqual(dom.validate_section("panorama"), "panorama")
        with self.assertRaises(ValueError):
            dom.validate_section("deutschland")


class TestSearch(unittest.TestCase):
    def setUp(self):
        self.items = dom.parse_rss(_read("feed.xml"))["items"]

    def test_search_title(self):
        found = dom.search_items(self.items, "SPD")
        self.assertGreaterEqual(len(found), 1)
        self.assertTrue(all(
            "spd" in (i["title"] + i["description"]).casefold()
            for i in found
        ))

    def test_search_section(self):
        found = dom.search_items(self.items, "panorama")
        self.assertEqual(len(found), 25)

    def test_search_empty_query(self):
        with self.assertRaises(ValueError):
            dom.search_items(self.items, "  ")


class TestSectionsDirectory(unittest.TestCase):
    def test_directory(self):
        entries = dom.sections_directory()
        self.assertEqual(len(entries), 7)
        slugs = [e["slug"] for e in entries]
        self.assertEqual(
            slugs,
            ["politik", "sport", "kultur", "wirtschaft", "panorama",
             "berlin", "brandenburg"],
        )
        self.assertTrue(all(
            e["feed"].startswith("https://www.rbb24.de/")
            and e["feed"].endswith("/index.xml/feed=rss.xml")
            for e in entries
        ))


class TestParseArticle(unittest.TestCase):
    def test_politik_ssr_fallback(self):
        # No JSON-LD articleBody on this page — body comes from
        # the component-text paragraphs (lede + 3 body paras).
        art = dom.parse_article(
            _read("article-politik.html"),
            "https://www.rbb24.de/politik/beitrag/2026/12/"
            "spd-mitglieder-offener-brief-rot-gruen-rot-regierung.html",
        )
        self.assertEqual(
            art["title"],
            "Berlin: SPD-Mitglieder werben in offenem Brief für Rot-Grün-Rot",
        )
        self.assertEqual(art["word_count"], 136)
        self.assertEqual(art["body"].count("\n\n") + 1, 4)
        self.assertTrue(art["body"].startswith(
            "Mit einem offenen Brief werben teils prominente Mitglieder "
            "der SPD für eine Koalition mit Linken und Grünen."
        ))
        # The image caption and the "Sendung:" audio line are not body.
        self.assertNotIn("Passantin geht an der SPD-Landespartei-Zentrale", art["body"])
        self.assertNotIn("Sendung:", art["body"])
        self.assertEqual(art["author"], "")
        self.assertEqual(art["kind"], "article")
        self.assertFalse(art["teaser_only"])
        self.assertTrue(art["published"].startswith("2026-12-01T11:09:42"))
        self.assertEqual(art["section"], "politik")

    def test_kultur_json_ld_body(self):
        art = dom.parse_article(
            _read("article-kultur.html"),
            "https://www.rbb24.de/kultur/beitrag/2026/12/"
            "konzertkritik-martin-kohlstedt-admiralspalast.html",
        )
        self.assertEqual(art["title"], "Der Ein-Mann-Orkan")
        self.assertEqual(art["word_count"], 585)
        self.assertTrue(art["body"].startswith(
            "In schwarz-weiß karierter Jacke und akkurat frisiert kommt "
            "Martin Kohlstedt um kurz nach 8 auf die Bühne."
        ))
        self.assertEqual(art["author"], "")
        self.assertEqual(art["kind"], "article")
        self.assertFalse(art["teaser_only"])
        self.assertTrue(art["published"].startswith("2026-12-01T11:02:26"))
        self.assertEqual(art["section"], "kultur")

    def test_video_page(self):
        art = dom.parse_article(
            _read("article-video.html"),
            "https://www.rbb24.de/politik/av/av24/"
            "video-berlin-linke-fraktion-ausschluss-vanessa-emde.html",
        )
        self.assertEqual(
            art["title"], "Linksfraktion schließt Vanessa Emde aus"
        )
        self.assertEqual(art["word_count"], 38)
        self.assertEqual(art["kind"], "video")
        self.assertTrue(art["teaser_only"])
        self.assertTrue(art["published"].startswith("2026-11-25T08:20:03"))

    def test_no_body_raises(self):
        with self.assertRaises(ValueError):
            dom.parse_article("<html><body>nothing here</body></html>")


if __name__ == "__main__":
    unittest.main()
