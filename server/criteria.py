"""
ستانداردەکان و ڕێژەکانی قبوڵکردن — Acceptance criteria.

هەر پێوەرێک ناوێکی ئینگلیزی گەورەی هەیە (بۆ نموونە IQ_CORE_AVG) کە لە هاوکێشەکاندا
بەکاردێت، یان لە «سنووری قبوڵکردن» ی خانەیەکدا وەک سەرچاوە (spec_min_ref).
بەکارهێنەر دەتوانێت لە لاپەڕەی «ستانداردەکان» بەهاکان بگۆڕێت.
هەر ڕاپۆرتێک وێنەیەک لەو بەهایانە هەڵدەگرێت کە لە کاتی خۆیدا بەکارهاتوون.

سەرچاوەکان: ئەو بەهایانەی تاقیگەی بیناسازی سلێمانی لە ڕاپۆرتە فەرمییەکانیدا
چاپی کردوون (IQ code 1/1987، ڕێنمایی 10086 ی 10-11-2013، ASTM A615-24، SORB/R6 2003).
"""
import re

from .db import rows, connect, now

KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,40}$")

# (key, group, ku, en, ar, value, unit, source, description)
DEFAULT_CRITERIA = [
    ("POUR_CUBE_DUE_DAYS", "pour", "ڕۆژی دەرچوونی فەحسی موکەعەب", "Cube test due after", "موعد فحص المكعبات بعد",
     28, "day", "—", "ئەنجامی موکەعەب دوای ئەم ژمارە ڕۆژە لە ڕشتن چاوەڕوان دەکرێت"),
    ("POUR_REMIND_DAYS", "pour", "بیرخستنەوە ئەگەر ئەنجام نەهات دوای", "Overdue reminder after", "تذكير التأخير بعد",
     30, "day", "—", "ئەگەر تا ئەم ڕۆژە ئەنجامی موکەعەب تۆمار نەکرابێت، وەک دواکەوتوو نیشان دەدرێت"),
    ("IQ_CUBE_GROUP_TOL", "cube", "کەمکردنەوە بۆ تێکڕای هەر گروپێک (Spec − X)", "Each group average ≥ Spec − X",
     "متوسط كل مجموعة ≥ المواصفة − X", 3, "MPa", "IQ code 1/1987 + guidance 10086 (2013)",
     "تێکڕای هەر گروپێکی ٣ کیوبی دەبێت ≥ (سپێسیفیکەیشن − X) بێت"),
    ("IQ_CUBE_TOTAL_MARGIN", "cube", "زیادە بۆ کۆی تێکڕا (Spec + X)", "Total average ≥ Spec + X",
     "المتوسط الكلي ≥ المواصفة + X", 3, "MPa", "IQ code 1/1987 + guidance 10086 (2013)",
     "تێکڕای هەموو کیوبەکان دەبێت ≥ (سپێسیفیکەیشن + X) بێت"),
    ("IQ_CUBE_MAX_AGE", "cube", "زۆرترین تەمەنی کیوب بێ ڕاستکردنەوە", "Max cube age without correction",
     "أقصى عمر للمكعب دون تصحيح", 35, "day", "guidance 10086 (10-11-2013)",
     "کیوبی کۆنتر لەمە بەپێی ڕێنمایی ١٠٠٨٦ هەڵدەسەنگێنرێت"),
    ("CUBE_EARLY_MAX_AGE", "cube", "کیوبی زوو: تەمەنی کەمتر لە", "Early cube: age below", "مكعب مبكر: عمر أقل من",
     14, "day", "—", "کیوبی کەمتر لەم تەمەنە (بۆ نموونە ٧ ڕۆژ) وەک ئاگادارکردنەوەی زوو هەڵدەسەنگێنرێت، نەک ئەنجامی کۆتایی"),
    ("CUBE_EARLY_MIN_PCT", "cube", "کیوبی زوو: کەمترین ٪ ی سپێسیفیکەیشن", "Early cube: min. % of Spec",
     "مكعب مبكر: أدنى % من المواصفة", 65, "%", "Common practice (≈65–70% at 7 days) — verify",
     "ئەگەر بەهێزی کیوبی ٧ ڕۆژ کەمتر لەم ڕێژەیە بێت، ئاگادارکردنەوەی زوو دەدرێت"),
    ("IQ_CORE_EACH", "core", "ڕێژەی هەر کۆرێک لە سپێسیفیکەیشن", "Each core ≥ ratio × Spec", "كل لباب ≥ النسبة × المواصفة",
     0.6667, "ratio", "IQ code 1/1987", "بەهێزی هاوتای کیوبی هەر کۆرێک ≥ (2/3) × سپێسیفیکەیشن"),
    ("IQ_CORE_AVG", "core", "ڕێژەی تێکڕای کۆرەکان لە سپێسیفیکەیشن", "Core average ≥ ratio × Spec",
     "متوسط اللباب ≥ النسبة × المواصفة", 0.80, "ratio", "IQ code 1/1987",
     "تێکڕای بەهێزی هاوتای کیوب ≥ 0.80 × سپێسیفیکەیشن"),
    ("CORE_CUBE_FACTOR", "core", "هاوکۆلکەی گۆڕینی سیلەندەر بۆ کیوب", "Cylinder → cube factor",
     "معامل تحويل الأسطوانة إلى مكعب", 1.2, "×", "Slemani Lab practice", "بەهێزی هاوتای کیوب = سیلەندەر × ئەم ژمارەیە"),
    ("A615_YIELD_MIN", "rebar", "کەمترین بەهێزی تەسلیم", "Min. yield strength", "أدنى مقاومة خضوع",
     420, "MPa", "ASTM A615-24 Grade 60", ""),
    ("A615_TENSILE_MIN", "rebar", "کەمترین بەهێزی کێشان", "Min. tensile strength", "أدنى مقاومة شد",
     550, "MPa", "As printed by Slemani Lab (ASTM A615-24 table lists 620 for Grade 60 — verify)", ""),
    ("A615_ELONG_MIN", "rebar", "کەمترین درێژبوونەوە", "Min. elongation", "أدنى استطالة",
     9, "%", "ASTM A615-24 Grade 60 (Ø10–Ø19)", ""),
    ("A615_RATIO_MIN", "rebar", "کەمترین ڕێژەی کێشان/تەسلیم", "Min. tensile/yield ratio", "أدنى نسبة شد/خضوع",
     1.1, "ratio", "As printed by Slemani Lab", "بۆ سیستەمی بوومەلەرزەی تایبەت ACI 318-19 §20.2.2.5 سەیر بکە"),
    ("A615_MASS_MIN_PCT", "rebar", "کەمترین کێش وەک ٪ ی کێشی ناوەندی", "Min. mass % of nominal",
     "أدنى كتلة % من الاسمية", 94, "%", "ASTM A615-24 (6% under-weight tolerance)", ""),
    ("SORB_CBR_MIN", "soil", "کەمترین CBR لە ٩٥٪ MDD", "Min. CBR at 95% MDD", "أدنى CBR عند 95% MDD",
     10, "%", "SORB/R6 2003 (as noted by Slemani Lab)", ""),
]


def seed_criteria(con):
    for i, (key, grp, ku, en, ar, val, unit, src, desc) in enumerate(DEFAULT_CRITERIA):
        con.execute(
            """INSERT OR IGNORE INTO criteria(key,grp,label_ku,label_en,label_ar,value,default_value,unit,source,description,sort_order)
               VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (key, grp, ku, en, ar, val, val, unit, src, desc, i))


def current():
    """{KEY: value}"""
    return {r["key"]: r["value"] for r in rows("SELECT key, value FROM criteria")}


def current_raw(db_path):
    con = connect(db_path)
    try:
        return {r["key"]: r["value"] for r in con.execute("SELECT key, value FROM criteria")}
    finally:
        con.close()


def _resolve_one(o, crit):
    for side in ("min", "max"):
        ref = o.get(f"spec_{side}_ref")
        if ref and ref in crit and crit[ref] is not None:
            o[f"spec_{side}"] = crit[ref]


def resolve_fields(fields, crit):
    """سنووری قبوڵکردنی ئەو خانانەی سەرچاوەیان ستانداردە، بە بەهای ستاندارد پڕ دەکاتەوە."""
    for f in fields:
        _resolve_one(f, crit)
        if f.get("type") == "table" and isinstance(f.get("options"), dict):
            for c in f["options"].get("columns", []):
                _resolve_one(c, crit)
    return fields
