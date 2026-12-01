# rbb-mcp 📻

mcp-name: io.github.mohammad-abbasi-sh/rbb-mcp

سرور MCP **فقط‌خواندنی** و غیررسمی برای **[rbb24](https://www.rbb24.de)** (روندفونک برلین-براندنبورگ) — رسانهٔ عمومی ARD برای برلین و براندنبورگ (حدود ۶٫۲ میلیون نفر در منطقهٔ پوشش) — از طریق فیدهای رسمی RSS (بدون کلید، بدون ورود) و صفحات مقالات که متن کامل آن‌ها از `articleBody` در JSON-LD نوع NewsArticle می‌آید، وقتی موجود باشد، و در غیر این صورت از پاراگراف‌های `component-text` صفحه. تازه‌ترین خبرها، خبرها بر اساس منطقه، خبرها بر اساس بخش، جست‌وجوی کلیدواژه، فهرست بخش‌ها و منطقه‌ها و متن کامل مقالات. بدون کلید، بدون ورود.

> ساختهٔ محمد عباسی در چارچوب «کارخانهٔ MCP آلمان». وابسته به rbb نیست.

## برای ایجنت‌های هوش مصنوعی

به پیکربندی کلاینت MCP خود اضافه کنید (stdio):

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

یا به‌صورت محلی اجرا کنید: `python -m rbb_mcp.server` (نیازمند `mcp<2` و `httpx`).

## ابزارها

| ابزار | توضیح |
|------|-------|
| `rbb_latest` | تازه‌ترین خبرهای rbb24 (فید رسمی اصلی RSS، ۵۵ مورد)، جدیدترین اول — `limit` از ۱ تا ۶۰. هر مورد عنوان، لینک مقاله، تیزر (برای خبرهای فوری خالی است — ۲۹ مورد از ۵۵ مورد)، بخش (از مسیر لینک) و زمان انتشار دارد |
| `rbb_region` | تازه‌ترین خبرهای rbb24 از یک منطقه (فید رسمی منطقه‌ای RSS) — `region`: ‏`berlin`‏ (۱۱۴ مورد) یا `brandenburg` (۷۴ مورد)؛ `limit` از ۱ تا ۶۰ |
| `rbb_section` | تازه‌ترین خبرهای rbb24 از یک بخش (فید رسمی بخشی RSS) — `section`: ‏`politik`‏ (۱۳۰ مورد)، `sport` (۹۱)، `kultur`، `wirtschaft` یا `panorama`؛ `limit` از ۱ تا ۶۰ |
| `rbb_search_news` | جست‌وجوی خبرهای rbb24 با کلیدواژه (عنوان + تیزر + بخش) در فید رسمی اصلی RSS و پنج فید بخشی — `query` (مثلاً «Berlin» یا «SPD»)، `limit` از ۱ تا ۶۰. جدیدترین اول، بدون تکرار بر اساس لینک |
| `rbb_sections` | بخش‌ها و منطقه‌های rbb24 با آدرس فیدهای رسمی RSS آن‌ها — politik ،sport ،kultur ،wirtschaft ،panorama ،berlin ،brandenburg |
| `rbb_get_article` | متن کامل یک مقالهٔ rbb24 (‏`articleBody`‏ در JSON-LD نوع NewsArticle وقتی موجود باشد، و در غیر این صورت پاراگراف‌های `component-text` صفحه) — `url`: آدرس مقاله در rbb24.de (‎/politik/beitrag/2026/12/‎<slug>‎.html‏). عنوان، زمان انتشار، بخش، متن مقاله و تعداد کلمات را برمی‌گرداند. صفحات rbb24 نویسندهٔ نام‌دار ندارند (نویسنده همیشه «» است). صفحات ویدیو (/av/‎...) ‏`kind: "video"`‏ با توضیح کوتاه برمی‌گردانند. آدرس فیدها، صفحهٔ اصلی و لینک‌های خارجی رد می‌شوند |
| `rbb_health` | بررسی در دسترس بودن (ok / blocked / error) — یک درخواست مؤدبانه |

نمونهٔ خروجی (`rbb_latest` با `limit` برابر ۱):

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

نکته‌ها:
- سرور فیدهای رسمی **RSS** را می‌خواند — فید اصلی `https://www.rbb24.de/index.xml/feed=rss.xml` (۵۵ مورد، بررسی زنده ۲۰۲۶-۱۲-۰۱)، برلین `https://www.rbb24.de/berlin/index.xml/feed=rss.xml` (۱۱۴ مورد)، براندنبورگ `https://www.rbb24.de/brandenburg/index.xml/feed=rss.xml` (۷۴ مورد) و فیدهای بخشی `https://www.rbb24.de/<section>/index.xml/feed=rss.xml` (‏politik‏ ۱۳۰، ‏sport‏ ۹۱، ‏kultur‏، ‏wirtschaft‏، ‏panorama‏ — همه بررسی زنده ۲۰۲۶-۱۲-۰۱). برای deutschland ،welt ،wissen ،gesundheit و abendschau فیدی وجود ندارد (۴۰۴) و verkehr/wetter به صفحهٔ فرود هدایت می‌شوند (۳۰۲) — ارائه نمی‌شوند.
- **موارد فید دسته‌بندی، نویسنده و تصویر ندارند** — بخش از مسیر لینک به دست می‌آید (‎/politik/‎، ‎/panorama/‎، ‎/sport/‎، ‎/kultur/‎، ‎/wirtschaft/‎، …) و منطقه فقط از فید منطقه‌ای که مورد از آن آمده است (موارد فیدهای منطقه‌ای زیر بخش‌ها دسته‌بندی شده‌اند، نه زیر ‎/berlin/‎ یا ‎/brandenburg/‎). ابزار موضوع و ابزار نویسنده وجود ندارد. هر ۴۶۹ لینک نمونه‌برداری‌شده در فیدها روی rbb24.de هستند — لینک خارجی دیده نشد، اما نگهبانی باقی می‌ماند.
- **تیزرهای خالی همان‌طور خالی می‌مانند و هرگز پر نمی‌شوند:** ۲۹ مورد از ۵۵ مورد فید اصلی خبرهای فوری با `<description>` خالی هستند — با تیزر خالی برگردانده می‌شوند.
- **متن مقاله، صادقانه:** بعضی صفحات `articleBody` در JSON-LD نوع NewsArticle دارند (یک مقالهٔ Kultur: ۳٬۹۲۷ نویسه / ۵۸۵ کلمه)؛ بعضی فقط بلوک AudioObject بدون متن دارند (یک مقالهٔ Politik: ۴ پاراگراف / ۱۳۶ کلمه از divهای `component-text` صفحه — divهای متن بعد از بلوک سربرگ `<article>` می‌آیند، پس جست‌وجو در کل صفحه انجام می‌شود). عنوان از `<h1>` است، تاریخ از `datePublished` در JSON-LD یا `<time datetime>` (قالب آلمانی، Europe/Berlin). زیرنویس تصویر و خط صوتی «Sendung: …» حذف می‌شوند؛ مقالهٔ مرتبط «clinker» هیچ div از نوع `component-text` ندارد و هرگز گنجانده نمی‌شود. صفحات rbb24 **نویسندهٔ نام‌دار ندارند** — ‏`rbb_get_article`‏ مقدار `author: ""` برمی‌گرداند.
- **صفحات ویدیو** (‎/av/av24/video-*.html‏) یک `articleBody` کوتاه در JSON-LD دارند (۲۶۸ نویسه در نمونه) — ‏`kind: "video"`‏، ‏`teaser_only: true`‏؛ خود ویدیو رونویسی نمی‌شود.
- **بدون دیوار پرداخت:** rbb رسانهٔ عمومی است و همهٔ مقالات رایگان‌اند — هیچ نشان پولی روی هر دو مقالهٔ نمونه‌برداری‌شده و هیچ‌یک در فیدها نیست. شاخهٔ دیوار پرداخت پیاده نشده است؛ صفحه‌ای بدون متن قابل‌استفاده خطا می‌دهد و هرگز ادعای پولی ساختگی نمی‌سازد.
- شرایط استفادهٔ خود فیدها استفاده را به پیشنهادهای غیرتجاری محدود می‌کند و بایگانی را ممنوع می‌کند — این سرور فقط‌خواندنی و غیرتجاری است، در هر فراخوانی به‌صورت زنده دریافت می‌کند و چیزی ذخیره نمی‌کند.
- داده‌ها: فیدهای عمومی RSS و صفحات مقالات rbb24 — بدون کلید، بدون ورود، فقط‌خواندنی.

## توسعه

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — آفلاین، فیدهای واقعی ضبط‌شده را تجزیه می‌کند (اصلی ۵۵ مورد، برلین ۱۱۴، Politik ‏۱۳۰) به‌علاوهٔ سه صفحهٔ مقالهٔ واقعی (مقالهٔ Politik با بازگشت SSR، مقالهٔ Kultur با JSON-LD، صفحهٔ ویدیو)
- `tests/test_live.py` — درخواست‌های زندهٔ محتاطانه به rbb24.de

تست‌ها: ۳۱ از ۳۱ سبز (۲۲ آفلاین + ۹ زنده، ۲۰۲۶-۱۲-۰۱).

## مجوز

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — رایگان برای استفادهٔ شخصی و غیرتجاری؛ استفادهٔ تجاری به مجوز جداگانه نیاز دارد (به LICENSE نگاه کنید).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
