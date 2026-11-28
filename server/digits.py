"""
ژمارەی کوردی/عەرەبی ← ئینگلیزی.

ژمارەکان هەمیشە بە ئینگلیزی (0-9) هەڵدەگیرێن بۆ ئەوەی حیساب، ڕیزبەندی، گەڕان و هاوکێشەکان
دروست کار بکەن. بەکارهێنەر دەتوانێت بە ژمارەی کوردی (٠-٩) یان فارسی (۰-۹) بنووسێت.
"""
import re

_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,")
_EASTERN = re.compile(r"[٠-٩۰-۹٫٬]")
# کلیلی خانەکانی وەک lab_report_no، letter_no، cube_id، sample_number، code ← ژمارەی ئینگلیزی
IDENT_KEY = re.compile(r"(^|_)(no|num|number|id|code)$", re.IGNORECASE)


def latin(v):
    """«١٣٢٤٦-٢٦» ← «13246-26»؛ «٢٫٥» ← «2.5». بەهای نا-دەق وەک خۆی دەگەڕێتەوە."""
    return v.translate(_TRANS) if isinstance(v, str) else v


def has_eastern(v):
    return isinstance(v, str) and bool(_EASTERN.search(v))


def is_ident_key(key):
    return bool(IDENT_KEY.search(key or ""))
