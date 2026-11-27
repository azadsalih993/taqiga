# سیستەمی بەڕێوەبردنی تاقیگەی مەوادی بیناسازی
Construction Materials Lab Management System — v1.0.0

## دەستپێکردن (ئێستا، بەبێ exe)
1. Python 3.10+ دابمەزرێنە (لە python.org — «Add to PATH» هەڵبژێرە).
2. دوو کرتە لەسەر `start_windows.bat` بکە.
3. یەکەمجار: هەژماری **سووپەر ئەدمین** دروست دەکەیت.

ڕێگای تر: `python run.py --browser` (لە وێبگەڕ) یان `python run.py --lan` (کۆمپیوتەرەکانی تری تۆڕی ناوخۆ دەتوانن بچنە ژوورەوە).

## دروستکردنی exe (Windows)
**ڕێگای ١ — لەسەر کۆمپیوتەری خۆت:** دوو کرتە لەسەر `build_exe.bat`
- ئەنجام: `dist\ConstructionLab\ConstructionLab.exe` (فۆڵدەری portable)
- ئەگەر [Inno Setup 6](https://jrsoftware.org/isinfo.php) دامەزرابێت: `dist\ConstructionLab-Setup-1.1.0.exe` (دامەزرێنەر لەگەڵ ئایکۆن لەسەر Desktop)

**ڕێگای ٢ — GitHub (بێ دامەزراندنی هیچ شتێک):** پڕۆژەکە بخەرە سەر GitHub ← Actions ← *Build Windows* ← Run workflow ← هەردوو فایل لە Artifacts دابگرە.

تێبینی:
- ئەگەر فایلێکی `portable.txt` لە تەنیشت exe دابنێیت، داتاکان لە فۆڵدەری `LabData` ی تەنیشتی هەڵدەگیرێن (بۆ فلاش).
- ئەگەرنا لە `%APPDATA%\ConstructionLab` — لە کاتی لابردن یان نوێکردنەوەی بەرنامە ناسڕدرێنەوە.
- بۆ پەنجەرەی ناوخۆیی بەرنامە pywebview پێویستی بە Microsoft Edge WebView2 ە (لە Windows 10/11 هەیە).

## تۆڕ (چەند بەکارهێنەر)
ڕێکخستنەکان ← تۆڕ ← «ڕێگەدان بە کۆمپیوتەرەکانی تر» ← بەرنامە دابخە و بیکەرەوە. یان `start_lan_server.bat`.
کۆمپیوتەرەکانی تر: `http://IP:8765` لە وێبگەڕ.

## شوێنی داتاکان
| فایل/فۆڵدەر | ناوەڕۆک |
|---|---|
| `lab.db` | بنکەی داتا (SQLite) |
| `attachments/` | هەموو فایل و وێنە هاوپێچەکان |
| `backups/` | باکئەپەکان (ZIP) |
| `branding/` | لۆگۆ |
| `logs/` | تۆماری هەڵەکان |

## پێکهاتەی کۆد (بۆ دەستکاری)
```
run.py                  خاڵی دەستپێک (پەنجەرە / وێبگەڕ / LAN)
server/
  config.py             شوێنی داتا و ڕێکخستنی گشتی
  db.py                 بنکەی داتا + MIGRATIONS (گۆڕانکاری لە خشتەکان لێرە زیاد بکە)
  auth.py               دەسەڵاتەکان (PERMISSIONS) و ڕۆڵە بنەڕەتییەکان
  formula.py            بزوێنەری هاوکێشەکان
  backup.py             باکئەپ، پشکنین، گەڕاندنەوە، خۆکار
  extract.py            دەرهێنانی داتا لە Excel/CSV/PDF/Word
  seed.py               ڕێکخستنی بنەڕەتی + جۆرە فەحسە نموونەییەکان
  api/                  هەموو API ـەکان
web/
  index.html            لیستی فایلەکانی ڕووکار
  css/app.css           دیزاین (ڕەنگەکان لە :root)
  js/i18n.js            هەموو دەقەکان بە ٣ زمان — [کوردی، ئینگلیزی، عەرەبی]
  js/core.js            API، router، ئامرازە یارمەتیدەرەکان
  js/components.js      خانەکانی فۆرم، خشتە، تاگ، فایل
  js/app.js             لیستی لاتەنیشت (NAV) و چوونەژوورەوە
  js/pages/*.js         هەر لاپەڕەیەک فایلێک
tests/test_api.py       تاقیکردنەوەی خۆکار:  python -m pytest tests -q
```

### زیادکردنی لاپەڕەیەکی نوێ
1. `web/js/pages/mypage.js` دروست بکە و `App.route("/mypage", ...)` تێدا بنووسە.
2. لە `index.html` زیادی بکە، و لە `NAV` ی `app.js` بیخەرە لیستی لاتەنیشت.
3. دەقەکان لە `i18n.js` زیاد بکە.

### زیادکردنی خانەیەکی نوێ بۆ ڕاپۆرتەکان (لە ئاستی بنکەی داتا)
migration ێکی نوێ لە کۆتایی `MIGRATIONS` ی `server/db.py` زیاد بکە — بە خۆکار جێبەجێ دەبێت.
(بۆ خانەکانی فەحس پێویست بە کۆد ناکات — لە ناو بەرنامە «جۆرەکانی فەحس» بەکاربهێنە.)

## هەڵواسراوەکان (کەیسی ڕشتنی کۆنکریت)
ڕشتن ← موکەعەب (دوای POUR_CUBE_DUE_DAYS ڕۆژ، بیرخستنەوە دوای POUR_REMIND_DAYS) ← ئەگەر دەرنەچوو: کۆر ← ئەگەر دەرنەچوو: ڕای دیزاینەر ← داخستن.
قۆناغەکان خۆکار لە ئەنجامی ڕاپۆرتە بەستراوەکانەوە دیاری دەکرێن (`server/api/cases.py` → `evaluate`).

## ستانداردەکان
هەموو ڕێژەکانی قبوڵکردن لە خشتەی `criteria` دان (بەهای بنەڕەتی: `server/criteria.py`).
لە هاوکێشەکاندا بە ناوەکەیان بەکاردێن (بۆ نموونە `spec_strength * IQ_CORE_AVG`) یان وەک `spec_min_ref` ی خانەیەک.
هەر ڕاپۆرتێک وێنەی ستانداردەکانی کاتی خۆی هەڵدەگرێت (`reports.criteria_snapshot`).

## هاوکێشەکان
`load * 1000 / (length * width)` · `avg(cubes.strength)` · `round(x, 2)` · `if(a > 5, 1, 0)` · `sqrt` `abs` `min` `max` `sum` `count` `stdev` `^` · `avgif(t.col, t.group, g)` `countif` `minif` `maxif`
