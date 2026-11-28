"""
داتای سەرەتایی — یەکەمجار کە بەرنامەکە دەکرێتەوە.

تێبینی: جۆرەکانی فەحس لێرەدا تەنها نموونەن؛ دەتوانیت لە ناو بەرنامەکە
دەستکارییان بکەیت، ناچالاکیان بکەیت یان بیانسڕیتەوە و خانەی خۆت دابنێیت.
"""
import json

from .auth import DEFAULT_ROLES
from .db import connect, now
from .criteria import seed_criteria

DEFAULT_SETTINGS = {
    "lab_name_ku": "تاقیگەی مەوادی بیناسازی",
    "lab_name_en": "Construction Materials Laboratory",
    "lab_name_ar": "مختبر المواد الإنشائية",
    "lab_address": "",
    "lab_phone": "",
    "lab_email": "",
    "engineer_name": "",
    "engineer_title": "",
    "report_footer": "",
    "report_no_format": "{CODE}-{YYYY}-{SEQ}",
    "report_seq_digits": 4,
    "report_seq_reset_yearly": True,
    "default_lang": "ku",
    "theme": "light",
    "accent": "#2563eb",
    "auto_result": True,
    "lock_final_reports": True,
    "auto_case_on_fail": True,
    "max_upload_mb": 200,
    "page_size": 25,
    "backup_auto_enabled": True,
    "backup_interval_hours": 24,
    "backup_on_startup": True,
    "backup_on_exit": True,
    "backup_keep_auto": 30,
    "backup_keep_manual": 0,
    "backup_mirror_dirs": [],
    "lan_enabled": False,
    "lan_port": 8765,
    "public_base_url": "",
}


def F(key, ku, en, ar, type_="number", **kw):
    d = dict(key=key, label_ku=ku, label_en=en, label_ar=ar, type=type_)
    d.update(kw)
    return d


def C(key, ku, en, ar, type_="number", **kw):
    d = dict(key=key, label_ku=ku, label_en=en, label_ar=ar, type=type_)
    d.update(kw)
    return d


# ---------------------------------------------------------------------------
# خانە هاوبەشەکانی سەرپەڕەی ڕاپۆرتی تاقیگەی ناوەندی (تاقیگەی بیناسازی سلێمانی)
# هەموو جۆرە فەحسەکانی تاقیگەی ناوەندی بەکاری دەهێنن.
# (پڕۆژە، بەرواری فەحس و شوێن لە زانیارییە سەرەکییەکانی ڕاپۆرتدان)
# ---------------------------------------------------------------------------
LAB_SECTION_KU = "زانیاری ڕاپۆرتی تاقیگەی ناوەندی"


def central_lab_header(tests_options):
    sec = LAB_SECTION_KU
    return [
        F("lab_report_no", "ژمارەی ڕاپۆرتی تاقیگە", "Lab Report Number", "رقم تقرير المختبر", "text", section=sec,
          width="third", help="بۆ نموونە 15866-26"),
        F("letter_no", "ژمارەی نووسراو", "Letter No.", "رقم الكتاب", "text", section=sec, width="third"),
        F("date_of_issue", "بەرواری نووسراو", "Date of Issue", "تاريخ الإصدار", "date", section=sec, width="third"),
        F("report_date", "بەرواری ڕاپۆرت", "Report Date", "تاريخ التقرير", "date", section=sec, width="third"),
        F("addressed_to", "بۆ (TO)", "To", "إلى", "text", section=sec, width="third"),
        F("associated_party", "لایەنی پەیوەندیدار", "Associated Party", "الجهة المعنية", "text", section=sec, width="third"),
        F("project_supervisor", "سەرپەرشتیاری پڕۆژە", "Project Supervisor", "مشرف المشروع", "text", section=sec, width="third"),
        F("payment_person", "پارەدەر", "Payment Person", "الجهة الدافعة", "text", section=sec, width="third"),
        F("tests_requested", "جۆری فەحسەکان (Type of Test)", "Type of Test", "نوع الفحص", "multiselect", section=sec,
          width="full", options=tests_options),
    ]


SOIL_TYPE = {
    "code": "SOIL", "color": "#a16207", "category": "Soil / خاک", "standard": "SORB/R6 2003",
    "name_ku": "فەحسی خاک (مەوادی دانەدار — CBR و MDD)",
    "name_en": "Granular Material (Soil) — CBR & MDD",
    "name_ar": "المواد الحبيبية (التربة) — CBR و MDD",
    "description": "Based on Slemani Construction Laboratory final report (Granular Material).",
    "fields": central_lab_header(["CBR", "MDD", "Sieve Analysis", "Dividing", "Drying", "Compensation",
                                  "Liquid Limit", "Plastic Limit", "Field Density"]) + [
        F("material", "جۆری مەواد", "Material", "نوع المادة", "select", section="ئەنجامەکان",
          options=["Granular Material", "Sub-base", "Base Course", "Selected Fill", "Natural Soil"],
          default_value="Granular Material", width="third"),
        F("mdd", "زۆرترین چڕی وشک (MDD)", "Maximum Dry Density (MDD)", "أقصى كثافة جافة (MDD)", unit="g/cm³",
          decimals=3, section="ئەنجامەکان", width="third", min_value=1, max_value=3),
        F("omc", "ڕێژەی شێی گونجاو (MC)", "Moisture Content (MC / OMC)", "المحتوى الرطوبي (MC)", unit="%",
          decimals=1, section="ئەنجامەکان", width="third", min_value=0, max_value=50),
        F("cbr_95", "CBR لە ٩٥٪ ی MDD", "CBR at 95% MDD", "CBR عند 95% MDD", unit="%", decimals=2,
          section="ئەنجامەکان", width="third", spec_min=10, spec_min_ref="SORB_CBR_MIN", required=1,
          help="نموونە گونجاوە (ناجحە) بۆ CBR ≥ 10% — دەتوانیت سنوورەکە بگۆڕیت"),
        F("specification", "سپێسیفیکەیشن", "Specification", "المواصفة", "text", section="ئەنجامەکان",
          default_value="SORB/R6 2003", width="third"),
        F("sieves", "خشتەی بێژنگ (Sieve Analysis)", "Sieving Table", "جدول التحليل المنخلي", "table", width="full",
          section="شیکاری بێژنگ", options={"rows": 8, "show_avg": False, "columns": [
              C("sieve", "بێژنگ", "Sieve", "المنخل", unit="mm"),
              C("passing", "تێپەڕیو", "Passing", "المار", unit="%", decimals=1),
              C("spec_low", "کەمترین سنوور", "Spec. Min", "الحد الأدنى", unit="%"),
              C("spec_high", "زۆرترین سنوور", "Spec. Max", "الحد الأعلى", unit="%"),
              C("out", "دەرەوەی سنوور (1=بەڵێ)", "Out of spec (1=yes)", "خارج الحدود (1=نعم)", "formula",
                formula="if(passing < spec_low || passing > spec_high, 1, 0)", spec_max=0),
          ]}),
        F("sieve_failures", "ژمارەی بێژنگی دەرەوەی سنوور", "Sieves out of specification",
          "عدد المناخل خارج المواصفة", "formula", formula="sum(sieves.out)", decimals=0, spec_max=0,
          section="شیکاری بێژنگ", width="third"),
    ],
}


REBAR_TYPE = {
    "code": "REBAR", "color": "#dc2626", "category": "Steel / ئاسن", "standard": "ASTM A615-24",
    "name_ku": "فەحسی شیشی ئاسن (کێشان، درێژبوونەوە، کێش)",
    "name_en": "Steel Rebar — Tensile, Elongation & Mass",
    "name_ar": "حديد التسليح — الشد والاستطالة والكتلة",
    "description": "Based on Slemani Construction Laboratory final report (Steel bar). Limits per ASTM-A615-24 as printed on the report.",
    "fields": central_lab_header(["Tensile Strength", "Steel bar diameter", "Weight", "Elongation New", "Bend Test"]) + [
        F("nominal_diameter", "تیرەی ناوەندی (Nominal)", "Nominal Diameter", "القطر الاسمي", "select", unit="mm",
          options=["8", "10", "12", "14", "16", "18", "20", "22", "25", "28", "32"], required=1,
          section="شیش", width="third"),
        F("steel_grade", "گرەید", "Grade", "الرتبة", "select", options=["Grade 60", "Grade 40", "Grade 75", "B500B", "B500C"],
          default_value="Grade 60", section="شیش", width="third"),
        F("specification", "سپێسیفیکەیشن", "Specification", "المواصفة", "text", default_value="ASTM-A615-24",
          section="شیش", width="third"),
        F("supplier_brand", "کارگە / مارکە", "Manufacturer / Brand", "المصنع / العلامة", "text", section="شیش", width="third",
          help="بۆ نموونە: زاگرۆس ستیل"),
        F("nominal_mass", "کێشی ناوەندی بۆ هەر مەترێک", "Nominal Mass", "الكتلة الاسمية", "formula", unit="kg/m",
          decimals=3, formula="pi() / 4 * nominal_diameter ^ 2 * 7850 / 1000000", section="شیش", width="third"),
        F("bars", "ئەنجامی هەر نموونەیەک (Individual)", "Result of Test (Individual)", "نتائج كل نموذج", "table",
          width="full", section="ئەنجامی نموونەکان", options={"rows": 3, "show_avg": True, "columns": [
              C("actual_diameter", "تیرەی ڕاستەقینە", "Actual Diameter", "القطر الفعلي", unit="mm", decimals=2),
              C("yield", "بەهێزی تەسلیم", "Yield Strength", "مقاومة الخضوع", unit="MPa", decimals=0, spec_min=420, spec_min_ref="A615_YIELD_MIN"),
              C("tensile", "بەهێزی کێشان", "Tensile Strength", "مقاومة الشد", unit="MPa", decimals=0, spec_min=550, spec_min_ref="A615_TENSILE_MIN"),
              C("elongation", "درێژبوونەوە", "Elongation", "الاستطالة", unit="%", decimals=1, spec_min=9, spec_min_ref="A615_ELONG_MIN"),
              C("mass", "کێشی پێوراو", "Measured Mass", "الكتلة المقاسة", unit="kg/m", decimals=3),
              C("ratio", "ڕێژەی کێشان/تەسلیم", "Tensile/Yield Ratio", "نسبة الشد/الخضوع", "formula", decimals=3,
                formula="tensile / yield", spec_min=1.1, spec_min_ref="A615_RATIO_MIN"),
              C("mass_pct", "کێش ٪ ی ناوەندی", "Mass % of Nominal", "الكتلة % من الاسمية", "formula", unit="%",
                decimals=1, formula="mass / nominal_mass * 100", spec_min=94, spec_min_ref="A615_MASS_MIN_PCT"),
          ]}),
        F("min_yield", "کەمترین بەهێزی تەسلیم", "Min. Yield Strength", "أدنى مقاومة خضوع", "formula", unit="MPa",
          decimals=0, formula="min(bars.yield)", spec_min=420, spec_min_ref="A615_YIELD_MIN", section="ئەنجامی کۆتایی (ASTM-A615-24)", width="third"),
        F("min_tensile", "کەمترین بەهێزی کێشان", "Min. Tensile Strength", "أدنى مقاومة شد", "formula", unit="MPa",
          decimals=0, formula="min(bars.tensile)", spec_min=550, spec_min_ref="A615_TENSILE_MIN", section="ئەنجامی کۆتایی (ASTM-A615-24)", width="third"),
        F("min_elongation", "کەمترین درێژبوونەوە", "Min. Elongation", "أدنى استطالة", "formula", unit="%",
          decimals=1, formula="min(bars.elongation)", spec_min=9, spec_min_ref="A615_ELONG_MIN", section="ئەنجامی کۆتایی (ASTM-A615-24)", width="third"),
        F("min_ratio", "کەمترین ڕێژەی کێشان/تەسلیم", "Min. Tensile/Yield Ratio", "أدنى نسبة شد/خضوع", "formula",
          decimals=3, formula="min(bars.ratio)", spec_min=1.1, spec_min_ref="A615_RATIO_MIN", section="ئەنجامی کۆتایی (ASTM-A615-24)", width="third"),
        F("min_mass_pct", "کەمترین کێش ٪ ی ناوەندی", "Min. Mass % of Nominal", "أدنى كتلة % من الاسمية", "formula",
          unit="%", decimals=1, formula="min(bars.mass_pct)", spec_min=94, spec_min_ref="A615_MASS_MIN_PCT",
          help="ASTM A615: کێش نابێت لە ٩٤٪ ی کێشی ناوەندی کەمتر بێت",
          section="ئەنجامی کۆتایی (ASTM-A615-24)", width="third"),
        F("samples_count", "ژمارەی نموونەکان", "Number of Samples", "عدد النماذج", "formula", decimals=0,
          formula="count(bars.yield)", section="ئەنجامی کۆتایی (ASTM-A615-24)", width="third"),
    ],
}


CUBE_SEC = "زانیاری کیوب"
CUBE_RES = "ئەنجامی کۆتایی (IQ code 1/1987)"
CUBE_TYPE = {
    "code": "CUBE", "color": "#2563eb", "category": "Concrete / کۆنکریت", "standard": "IQS 348/2017 & 274/1992",
    "name_ku": "بەهێزی پەستانی کۆنکریت (موکەعەب)",
    "name_en": "Concrete Compressive Strength — Cube Test",
    "name_ar": "مقاومة الانضغاط للخرسانة — فحص المكعبات",
    "description": "Based on Slemani Construction Laboratory final report (Cube test). "
                   "Groups: average ≥ Spec − 3, Total average ≥ Spec + 3 (as printed on the report).",
    "fields": central_lab_header(["Compressive Strength", "Density"]) + [
        F("concrete_type", "جۆری کۆنکریت", "Concrete Type", "نوع الخرسانة", "select", section=CUBE_SEC, width="third",
          options=["Reinforced concrete", "Plain concrete", "Lean concrete", "Precast concrete"],
          default_value="Reinforced concrete"),
        F("spec_strength", "سپێسیفیکەیشن (بەهێزی داواکراو)", "Specification", "المواصفة (المقاومة المطلوبة)",
          unit="MPa", decimals=1, required=1, section=CUBE_SEC, width="third", min_value=5, max_value=120),
        F("design_age", "تەمەنی دیزاین", "Design Age", "عمر التصميم", "select", options=["7", "28", "56", "90"],
          default_value="28", unit="day", section=CUBE_SEC, width="third"),
        F("casting_date", "بەرواری داڕشتن", "Casting Date", "تاريخ الصب", "date", section=CUBE_SEC, width="third"),
        F("cube_age", "تەمەنی کیوب", "Cube Age", "عمر المكعب", unit="day", decimals=0, section=CUBE_SEC, width="third",
          help="ئەگەر لە IQ_CUBE_MAX_AGE زیاتر بێت، ڕێنمایی 10086 جێبەجێ دەبێت"),
        F("cube_id", "ناسنامەی کیوب (Cube ID)", "Cube ID", "رمز المكعب", "text", section=CUBE_SEC, width="third"),
        F("cube_size", "قەبارەی کیوب", "Cube Size", "حجم المكعب", unit="mm", decimals=0, default_value="150",
          section=CUBE_SEC, width="third", help="بۆ حیسابی چڕی و بەهێزی ڕاستەوخۆ"),
        F("test_methods", "ڕێگای فەحس", "Test Methods", "طرق الفحص", "text", default_value="IQS 348/2017 & 274/1992",
          section=CUBE_SEC, width="third"),
        F("cubes", "ئەنجامی کیوبەکان", "Result of Test (Cubes)", "نتائج المكعبات", "table", width="full",
          section="ئەنجامی کیوبەکان", options={"rows": 12, "show_avg": True, "columns": [
              C("cube_no", "ژمارەی کیوب", "Cube Number", "رقم المكعب", decimals=0),
              C("group", "ژمارەی گروپ", "Cube Group Number", "رقم المجموعة", decimals=0),
              C("weight", "کێش", "Cube Weight", "وزن المكعب", unit="kg", decimals=3),
              C("density", "چڕی", "Cube Density", "كثافة المكعب", "formula", unit="kg/m³", decimals=0,
                formula="weight / (cube_size / 1000) ^ 3"),
              C("load", "زۆرترین بارستایی شکان", "Max Breaking Load", "أقصى حمل كسر", unit="kN", decimals=1),
              C("strength", "بەهێزی پەستان (ڕاستکراوە بۆ ٢٨ ڕۆژ)", "Compressive Strength (corrected to 28 days)",
                "مقاومة الانضغاط (مصححة إلى 28 يوم)", unit="MPa", decimals=1),
              C("raw_strength", "بەهێزی ڕاستەوخۆ (بێ ڕاستکردنەوە)", "Direct Strength (uncorrected)",
                "المقاومة المباشرة (غير مصححة)", "formula", unit="MPa", decimals=1,
                formula="load * 1000 / cube_size ^ 2"),
          ]}),
        F("groups", "ئەنجامی گروپەکان", "Result of Test (Groups)", "نتائج المجموعات", "table", width="full",
          section="ئەنجامی گروپەکان",
          help="خۆکار — لە ستوونی «ژمارەی گروپ» ی خشتەی کیوبەکان دروست دەکرێت",
          options={"rows": 0, "show_avg": False, "auto_rows_from": "cubes.group", "columns": [
              C("group_no", "گروپ", "Cube Group", "المجموعة", decimals=0),
              C("n", "ژمارەی کیوب", "Cubes", "عدد المكعبات", "formula", decimals=0,
                formula="countif(cubes.strength, cubes.group, group_no)"),
              C("avg_density", "تێکڕای چڕی", "AVG Density", "متوسط الكثافة", "formula", unit="kg/m³", decimals=0,
                formula="avgif(cubes.weight, cubes.group, group_no) / (cube_size / 1000) ^ 3"),
              C("avg_strength", "تێکڕای بەهێز", "AVG Compressive Strength", "متوسط المقاومة", "formula", unit="MPa",
                decimals=1, formula="avgif(cubes.strength, cubes.group, group_no)"),
              C("margin", "جیاوازی لە (Spec − X)", "Margin over (Spec − X)", "الفرق عن (المواصفة − X)", "formula",
                unit="MPa", decimals=1, formula="avg_strength - (spec_strength - IQ_CUBE_GROUP_TOL)", spec_min=0),
          ]}),
        F("total_avg_density", "کۆی تێکڕای چڕی", "Total AVG Density", "إجمالي متوسط الكثافة", "formula", unit="kg/m³",
          decimals=0, formula="avg(cubes.weight) / (cube_size / 1000) ^ 3", section=CUBE_RES, width="third"),
        F("total_avg_strength", "کۆی تێکڕای بەهێزی پەستان", "Total AVG Compressive Strength", "إجمالي متوسط المقاومة",
          "formula", unit="MPa", decimals=1, formula="avg(cubes.strength)", section=CUBE_RES, width="third"),
        F("is_early", "کیوبی زوو (وەک ٧ ڕۆژ)؟ 1=بەڵێ", "Early cube (e.g. 7 days)? 1=yes", "مكعب مبكر (مثل 7 أيام)؟ 1=نعم",
          "formula", decimals=0, formula="if(cube_age < CUBE_EARLY_MAX_AGE, 1, 0)", section=CUBE_RES, width="third",
          help="کیوبی زوو تەنها بۆ ئاگادارکردنەوەیە؛ پشکنینەکانی ٢٨ ڕۆژ بۆی جێبەجێ ناکرێن"),
        F("early_pct", "کیوبی زوو: ٪ ی سپێسیفیکەیشن", "Early cube: % of Spec", "مكعب مبكر: % من المواصفة", "formula",
          unit="%", decimals=1, formula="when(is_early == 1, strength_pct)", spec_min=65, spec_min_ref="CUBE_EARLY_MIN_PCT",
          section=CUBE_RES, width="third"),
        F("group_margin", "کەمترین گروپ بەراورد بە (Spec − X)", "Weakest group vs (Spec − X)",
          "أضعف مجموعة مقارنة بـ (المواصفة − X)", "formula", unit="MPa", decimals=1, spec_min=0,
          formula="when(is_early == 0, min(groups.margin))", section=CUBE_RES, width="third",
          help="ئەگەر سالب بێت ← Strength is Not Confirmed"),
        F("total_margin", "کۆی تێکڕا بەراورد بە (Spec + X)", "Total average vs (Spec + X)",
          "إجمالي المتوسط مقارنة بـ (المواصفة + X)", "formula", unit="MPa", decimals=1, spec_min=0,
          formula="when(is_early == 0, total_avg_strength - (spec_strength + IQ_CUBE_TOTAL_MARGIN))", section=CUBE_RES, width="third",
          help="ئەگەر سالب بێت ← Strength is Not Confirmed"),
        F("strength_pct", "ڕێژەی بەهێز بە سپێسیفیکەیشن", "Strength % of Specification", "نسبة المقاومة إلى المواصفة",
          "formula", unit="%", decimals=1, formula="total_avg_strength / spec_strength * 100", section=CUBE_RES,
          width="third"),
        F("age_result", "ئەنجامی تەمەن", "Result of Age", "نتيجة العمر", "select", section=CUBE_RES, width="third",
          options=["Age is Confirmed", "Age is Not Confirmed"]),
        F("lab_result", "ئەنجامی تاقیگە (وەک لە ڕاپۆرت)", "Lab Result (as printed)", "نتيجة المختبر (كما في التقرير)",
          "select", section=CUBE_RES, width="half",
          options=["Strength is Confirmed", "Strength is Not Confirmed"]),
    ],
}


CORE_SEC = "زانیاری کۆر"
CORE_RES = "ئەنجامی کۆتایی (Iraqi code 1/1987)"
CORE_TYPE = {
    "code": "CORE", "color": "#7c3aed", "category": "Concrete / کۆنکریت", "standard": "ASTM C39/C39M-09a & ASTM C42-2004",
    "name_ku": "فەحسی کۆری کۆنکریت (Core Test)",
    "name_en": "Concrete Core Test",
    "name_ar": "فحص اللباب الخرساني (Core)",
    "description": "Based on Slemani Construction Laboratory final report (Core Test). Evaluation per Iraqi code 1/1987: "
                   "each core ≥ (2/3)·Spec, average ≥ 0.80·Spec (equivalent cube strength).",
    "fields": central_lab_header(["Compressive Strength", "Cutting per cm length", "Capping", "Density", "Appearance",
                                  "Dimension", "Transportation"]) + [
        F("spec_strength", "سپێسیفیکەیشن (بەهێزی داواکراو)", "Specification", "المواصفة (المقاومة المطلوبة)",
          unit="MPa", decimals=1, required=1, section=CORE_SEC, width="third", min_value=5, max_value=120),
        F("structural_member", "ئێلێمێنتی بیناسازی", "Structural Member", "العنصر الإنشائي", "select", section=CORE_SEC,
          width="third", options=["Foundation", "Column", "Beam", "Slab", "Wall", "Retaining Wall", "Other"]),
        F("test_methods", "ڕێگای فەحس", "Test Methods", "طرق الفحص", "text",
          default_value="ASTM C39/C39M-09a & ASTM C42-2004", section=CORE_SEC, width="third"),
        F("cores", "ئەنجامی کۆرەکان", "Result of Test (Cores)", "نتائج اللباب", "table", width="full",
          section="ئەنجامی کۆرەکان", options={"rows": 4, "show_avg": True, "columns": [
              C("location", "شوێنی کۆر", "Core Location", "موقع اللباب", "text"),
              C("core_no", "ژمارەی کۆر", "Core Number", "رقم اللباب", decimals=0),
              C("height_before", "بەرزی پێش بڕین", "Height before cutting", "الارتفاع قبل القطع", unit="cm", decimals=0),
              C("height", "بەرزی", "Height", "الارتفاع", unit="mm", decimals=2),
              C("dia", "تیرە", "Diameter", "القطر", unit="mm", decimals=2),
              C("load", "زۆرترین بارستایی شکان", "Max Breaking Load", "أقصى حمل كسر", unit="kN", decimals=1),
              C("weight", "کێشی سیلەندەر", "Cylinder Weight", "وزن الأسطوانة", unit="g", decimals=0),
              C("density", "چڕی", "Density", "الكثافة", "formula", unit="kg/m³", decimals=2,
                formula="weight / (3.14 / 4 * dia ^ 2 * height) * 1000000"),
              C("ld_ratio", "ڕێژەی بەرزی/تیرە (L/D)", "L/D Ratio", "نسبة L/D", "formula", decimals=2,
                formula="height / dia"),
              C("raw_strength", "بەهێزی ڕاستەوخۆ (بێ ڕاستکردنەوە)", "Direct Strength (uncorrected)",
                "المقاومة المباشرة (غير مصححة)", "formula", unit="MPa", decimals=2,
                formula="load * 1000 / (3.14 / 4 * dia ^ 2)"),
              C("cyl_strength", "بەهێزی پەستانی سیلەندەر", "Compressive Cylinder Strength", "مقاومة انضغاط الأسطوانة",
                unit="MPa", decimals=2),
              C("eq_cube", "بەهێزی هاوتای کیوب", "Equivalent Cube Strength", "مقاومة المكعب المكافئة", "formula",
                unit="MPa", decimals=2, formula="cyl_strength * CORE_CUBE_FACTOR"),
              C("margin", "جیاوازی لە (2/3 × Spec)", "Margin over (2/3 × Spec)", "الفرق عن (2/3 × المواصفة)", "formula",
                unit="MPa", decimals=2, formula="eq_cube - spec_strength * IQ_CORE_EACH", spec_min=0),
              C("passed", "هەڵسەنگاندن (1=PASSED ، 0=NOT PASSED)", "Evaluation (1=PASSED, 0=NOT PASSED)",
                "التقييم (1=ناجح، 0=راسب)", "formula", decimals=0, formula="if(margin >= 0, 1, 0)", spec_min=1),
              C("cracks", "درز", "Cracks", "الشقوق", "select", options=["none", "exist"]),
              C("gradation", "پلەبەندی", "Gradation", "التدرج", "select", options=["good", "poor"]),
              C("void", "بۆشایی", "Void", "الفراغات", "select", options=["none", "exist"]),
              C("reinforcement", "ئاسن", "Reinforcement", "حديد التسليح", "select", options=["none", "exist"]),
          ]}),
        F("avg_eq_cube", "تێکڕای بەهێزی هاوتای کیوب", "AVG Equivalent Cube Strength", "متوسط مقاومة المكعب المكافئة",
          "formula", unit="MPa", decimals=2, formula="avg(cores.eq_cube)", section=CORE_RES, width="third"),
        F("sum_height_before", "کۆی بەرزی پێش بڕین", "SUM of height before cutting", "مجموع الارتفاع قبل القطع",
          "formula", unit="cm", decimals=2, formula="sum(cores.height_before)", section=CORE_RES, width="third"),
        F("min_each", "سنووری هەر کۆرێک (2/3 × Spec)", "Limit for each core (2/3 × Spec)", "حد كل لباب (2/3 × المواصفة)",
          "formula", unit="MPa", decimals=2, formula="spec_strength * IQ_CORE_EACH", section=CORE_RES, width="third"),
        F("core_margin", "لاوازترین کۆر بەراورد بە (2/3 × Spec)", "Weakest core vs (2/3 × Spec)",
          "أضعف لباب مقارنة بـ (2/3 × المواصفة)", "formula", unit="MPa", decimals=2, spec_min=0,
          formula="min(cores.margin)", section=CORE_RES, width="third", help="ئەگەر سالب بێت ← NOT PASSED"),
        F("avg_margin", "تێکڕا بەراورد بە (0.80 × Spec)", "Average vs (0.80 × Spec)", "المتوسط مقارنة بـ (0.80 × المواصفة)",
          "formula", unit="MPa", decimals=2, spec_min=0, formula="avg_eq_cube - spec_strength * IQ_CORE_AVG",
          section=CORE_RES, width="third", help="ئەگەر سالب بێت ← NOT PASSED"),
        F("cores_passed", "ژمارەی کۆری سەرکەوتوو", "Cores passed", "عدد اللباب الناجحة", "formula", decimals=0,
          formula="sum(cores.passed)", section=CORE_RES, width="third"),
        F("lab_evaluation", "هەڵسەنگاندنی تاقیگە (وەک لە ڕاپۆرت)", "Lab Evaluation (as printed)",
          "تقييم المختبر (كما في التقرير)", "select", options=["PASSED", "NOT PASSED"], section=CORE_RES, width="half"),
    ],
}


SAMPLE_TYPES = [
    SOIL_TYPE,
    REBAR_TYPE,
    CUBE_TYPE,
    CORE_TYPE,
]

SAMPLE_TAGS = [
    ("بەپەلە", "Urgent", "عاجل", "#dc2626"),
    ("دووبارە فەحس", "Retest", "إعادة فحص", "#ea580c"),
    ("نموونەی مەیدانی", "Site Sample", "نموذج موقعي", "#0891b2"),
    ("پەسەندکراو لەلایەن ڕاوێژکار", "Consultant Approved", "معتمد من الاستشاري", "#16a34a"),
]


def insert_test_type(con, t, ts):
    cur = con.execute(
        """INSERT INTO test_types(code,name_ku,name_en,name_ar,category,standard,description,color,active,sort_order,created_at)
           VALUES(?,?,?,?,?,?,?,?,1,?,?)""",
        (t["code"], t.get("name_ku"), t.get("name_en"), t.get("name_ar"), t.get("category"), t.get("standard"),
         t.get("description"), t.get("color", "#2563eb"), t.get("sort_order", 0), ts),
    )
    tid = cur.lastrowid
    for i, f in enumerate(t.get("fields", [])):
        con.execute(
            """INSERT INTO test_fields(test_type_id,key,label_ku,label_en,label_ar,type,unit,required,options,default_value,
                  min_value,max_value,spec_min,spec_max,decimals,formula,help,section,width,sort_order,active,spec_min_ref,spec_max_ref)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (tid, f["key"], f.get("label_ku"), f.get("label_en"), f.get("label_ar"), f.get("type", "text"), f.get("unit"),
             int(bool(f.get("required"))),
             json.dumps(f["options"], ensure_ascii=False) if f.get("options") is not None else None,
             f.get("default_value"), f.get("min_value"), f.get("max_value"), f.get("spec_min"), f.get("spec_max"),
             f.get("decimals"), f.get("formula"), f.get("help"), f.get("section"),
             f.get("width") or ("full" if f.get("type") in ("table", "textarea") else "half"), i,
             int(f.get("active", 1)), f.get("spec_min_ref"), f.get("spec_max_ref")),
        )
    return tid


# دەسەڵاتە نوێیەکان کە لە وەشانەکانی دواتر زیاد کراون — بۆ ڕۆڵە هەبووەکان زیاد دەکرێن
PERM_UPGRADES = {
    2: {"admin": ["cases.view", "cases.manage", "cases.close", "criteria.manage"],
        "engineer": ["cases.view", "cases.manage", "cases.close"],
        "technician": ["cases.view", "cases.manage"],
        "viewer": ["cases.view"]},
}


def _upgrade_permissions(con):
    r = con.execute("SELECT value FROM settings WHERE key='perm_version'").fetchone()
    ver = int(json.loads(r[0])) if r else 1
    for v in sorted(PERM_UPGRADES):
        if v <= ver:
            continue
        for role_key, perms in PERM_UPGRADES[v].items():
            row_ = con.execute("SELECT id, permissions FROM roles WHERE key=?", (role_key,)).fetchone()
            if row_:
                cur = json.loads(row_[1] or "[]")
                con.execute("UPDATE roles SET permissions=? WHERE id=?", (json.dumps(sorted(set(cur) | set(perms))), row_[0]))
        ver = v
    con.execute("INSERT INTO settings(key,value) VALUES('perm_version',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (json.dumps(ver),))


def seed(db_path):
    con = connect(db_path)
    try:
        ts = now()
        if not con.execute("SELECT COUNT(*) FROM roles").fetchone()[0]:
            for key, ku, en, ar, perms in DEFAULT_ROLES:
                con.execute(
                    "INSERT INTO roles(key,name_ku,name_en,name_ar,permissions,is_system,created_at) VALUES(?,?,?,?,?,?,?)",
                    (key, ku, en, ar, json.dumps(perms), 1 if key == "super_admin" else 0, ts),
                )
        for k, v in DEFAULT_SETTINGS.items():
            con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, json.dumps(v, ensure_ascii=False)))
        seed_criteria(con)
        _upgrade_permissions(con)
        if not con.execute("SELECT COUNT(*) FROM test_types").fetchone()[0]:
            for i, t in enumerate(SAMPLE_TYPES):
                insert_test_type(con, dict(t, sort_order=i), ts)
        if not con.execute("SELECT COUNT(*) FROM tags").fetchone()[0]:
            for ku, en, ar, color in SAMPLE_TAGS:
                con.execute("INSERT INTO tags(name_ku,name_en,name_ar,color,active,created_at) VALUES(?,?,?,?,1,?)",
                            (ku, en, ar, color, ts))
        con.commit()
    finally:
        con.close()
