# rbb-mcp 📻

mcp-name: io.github.mohammad-abbasi-sh/rbb-mcp

Inoffizieller **schreibgeschützter** MCP-Server für **[rbb24](https://www.rbb24.de)** (Rundfunk Berlin-Brandenburg) — den ARD-Sender für Berlin und Brandenburg (etwa 6,2 Millionen Menschen im Sendegebiet) — über die offiziellen RSS-Feeds (kein Schlüssel, kein Login) und Artikelseiten, deren Volltext aus dem JSON-LD-`articleBody` (NewsArticle) stammt, wenn vorhanden, sonst aus den `component-text`-Absätzen der Seite. Neueste Meldungen, Nachrichten nach Region, Nachrichten nach Rubrik, Stichwortsuche, das Rubriken- und Regionenverzeichnis und Artikeltexte. Kein Schlüssel, kein Login.

> Erstellt von Mohammad Abbasi im Rahmen der „Germany MCP factory". Nicht mit dem rbb verbunden.

## Für KI-Agenten

In die MCP-Client-Konfiguration eintragen (stdio):

```json
{
  "mcpServers": {
    "rbb": {
      "command": "uvx",
      "args": ["rbb-mcp==0.1.0"]
    }
  }
}
```

Oder lokal starten: `python -m rbb_mcp.server` (benötigt `mcp<2`, `httpx`).

## Tools

| Tool | Beschreibung |
|------|-------------|
| `rbb_latest` | Neueste rbb24-Meldungen (der offizielle Haupt-RSS-Feed, 55 Einträge), neueste zuerst — `limit` 1..60. Jeder Eintrag hat Titel, Artikellink, Teaser (leer bei Eilmeldungen — 29 von 55 Einträgen), Rubrik (aus dem Linkpfad) und Veröffentlichungszeit |
| `rbb_region` | Neueste rbb24-Meldungen aus einer Region (der offizielle regionale RSS-Feed) — `region`: `berlin` (114 Einträge) oder `brandenburg` (74 Einträge); `limit` 1..60 |
| `rbb_section` | Neueste rbb24-Meldungen aus einer Rubrik (der offizielle Rubriken-RSS-Feed) — `section`: `politik` (130 Einträge), `sport` (91), `kultur`, `wirtschaft` oder `panorama`; `limit` 1..60 |
| `rbb_search_news` | rbb24-Meldungen nach Stichwort suchen (Titel + Teaser + Rubrik) im offiziellen Haupt-RSS-Feed und den fünf Rubriken-Feeds — `query` (z. B. „Berlin" oder „SPD"), `limit` 1..60. Neueste zuerst, nach Link dedupliziert |
| `rbb_sections` | Die rbb24-Rubriken und Regionen mit ihren offiziellen RSS-Feed-URLs — politik, sport, kultur, wirtschaft, panorama, berlin, brandenburg |
| `rbb_get_article` | Volltext einer rbb24-Artikelseite (das JSON-LD-NewsArticle-`articleBody`, wenn vorhanden, sonst die `component-text`-Absätze der Seite) — `url`: eine rbb24.de-Artikel-URL (/politik/beitrag/2026/12/<slug>.html). Gibt Titel, Veröffentlichungszeit, Rubrik, Artikeltext und Wortzahl zurück. rbb24-Seiten haben keinen namentlichen Autor (Autor ist immer „"). Videoseiten (/av/...) geben `kind: "video"` mit einer kurzen Beschreibung zurück. Feed-URLs, die Startseite und externe Links werden abgelehnt |
| `rbb_health` | Erreichbarkeitsprüfung (ok / blocked / error) — eine höfliche Anfrage |

Beispielausgabe (`rbb_latest`, `limit` 1):

```json
{"feed_title": "rbb24 - Nachrichten aus Berlin und Brandenburg | rbb24", "total_results": 55, "count": 1,
 "items": [
  {"title": "Großbrand in Tischlerei: Feuerwehr in Alt-Treptow im Einsatz",
   "link": "https://www.rbb24.de/panorama/beitrag/2026/12/brand-berlin-treptow-tischlerei-feuerwehr-einsatz.html",
   "description": "",
   "published": "2026-12-01T10:26:00+00:00",
   "section": "panorama", "region": ""},
  ...]}
```

Hinweise:
- Der Server liest die offiziellen **RSS-Feeds** — Hauptfeed `https://www.rbb24.de/index.xml/feed=rss.xml` (55 Einträge, live verifiziert 2026-12-01), Berlin `https://www.rbb24.de/berlin/index.xml/feed=rss.xml` (114 Einträge), Brandenburg `https://www.rbb24.de/brandenburg/index.xml/feed=rss.xml` (74 Einträge) und die Rubriken-Feeds `https://www.rbb24.de/<section>/index.xml/feed=rss.xml` (politik 130, sport 91, kultur, wirtschaft, panorama — alle live verifiziert 2026-12-01). Für deutschland, welt, wissen, gesundheit und abendschau gibt es keine Feeds (404); verkehr/wetter leiten auf Landingpages weiter (302) — sie werden nicht angeboten.
- **Feed-Einträge haben keine Kategorie, keinen Autor und kein Bild** — die Rubrik wird aus dem Linkpfad abgeleitet (/politik/, /panorama/, /sport/, /kultur/, /wirtschaft/, …), die Region nur aus dem regionalen Feed, aus dem der Eintrag stammt (Regionen-Feed-Einträge sind unter Rubriken abgelegt, nicht unter /berlin/ oder /brandenburg/). Es gibt kein Themen-Tool und kein Autor-Tool. Alle 469 geprüften Feed-Links liegen auf rbb24.de — keine externen Links gesehen, die Prüfung bleibt trotzdem bestehen.
- **Leere Teaser bleiben leer, werden nie aufgefüllt:** 29 von 55 Hauptfeed-Einträgen sind Eilmeldungen mit leerem `<description>` — sie werden mit leerem Teaser zurückgegeben.
- **Artikeltexte, ehrlich:** Manche Seiten haben ein JSON-LD-NewsArticle-`articleBody` (ein Kultur-Artikel: 3.927 Zeichen / 585 Wörter); andere nur einen AudioObject-Block ohne Text (ein Politik-Artikel: 4 Absätze / 136 Wörter aus den `component-text`-Divs der Seite — die Text-Divs folgen auf den `<article>`-Kopfblock, daher ist die Suche seitenweit). Die Überschrift ist das `<h1>`, das Datum das JSON-LD-`datePublished` oder das `<time datetime>` (deutsches Format, Europe/Berlin). Bildunterschrift und die „Sendung: …"-Audiozeile werden herausgefiltert; der verlinkte „Clinker"-Artikel hat keine `component-text`-Divs und wird nie mitgenommen. rbb24-Seiten haben **keinen namentlichen Autor** — `rbb_get_article` gibt `author: ""` zurück.
- **Videoseiten** (/av/av24/video-*.html) haben ein kurzes JSON-LD-`articleBody` (268 Zeichen im Sample) — `kind: "video"`, `teaser_only: true`; das Video selbst wird nicht transkribiert.
- **Keine Paywall:** Der rbb ist ein öffentlich-rechtlicher Sender, alle Artikel sind kostenlos — null Paywall-Markierungen auf beiden geprüften Artikeln und keine in den Feeds. Es gibt keinen Paywall-Zweig; eine Seite ohne verwertbaren Text löst einen Fehler aus, nie eine erfundene Paywall-Behauptung.
- Die Nutzungsbedingungen der Feeds beschränken die Nutzung auf nicht-kommerzielle Angebote und verbieten Archivierung — dieser Server ist schreibgeschützt und nicht-kommerziell, ruft bei jedem Aufruf live ab und speichert nichts.
- Daten: die öffentlichen RSS-Feeds und Artikelseiten von rbb24 — kein Schlüssel, kein Login, schreibgeschützt.

## Entwicklung

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — offline, parst die echten aufgezeichneten Feeds (Hauptfeed 55 Einträge, Berlin 114, Politik 130) plus drei echte Artikelseiten (ein Politik-Artikel über den SSR-Fallback, ein Kultur-Artikel über JSON-LD, eine Videoseite)
- `tests/test_live.py` — vorsichtige Live-Anfragen an rbb24.de

Tests: 31/31 grün (22 offline + 9 live, 2026-12-01).

## Lizenz

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — kostenlos für persönliche und nicht-kommerzielle Nutzung; kommerzielle Nutzung braucht eine separate Lizenz (siehe LICENSE).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
