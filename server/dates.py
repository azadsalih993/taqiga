"""
بەروار — یەک شوێن بۆ خوێندنەوەی هەموو بەروارەکان.

لە ناوخۆدا (بنکەی داتا، API، باکئەپ) بەروار هەمیشە بە شێوەی ISO هەڵدەگیرێت: yyyy-mm-dd
(بۆ ئەوەی ڕیزبەندی، فلتەر و بەراورد دروست بن). بەکارهێنەر بە dd/mm/yyyy دەینووسێت و دەیبینێت.

parse_date قبوڵ دەکات:
  * yyyy-mm-dd (هەروەها yyyy/mm/dd) ، ئارەزوومەندانە لەگەڵ کات
  * dd/mm/yyyy ، d/m/yyyy ، dd-mm-yyyy ، dd.mm.yyyy ، dd/mm/yy  ← ڕۆژ یەکەمە
  * ddmmyyyy
  * ژمارەی کوردی/عەرەبی (٠١٢٣ / ۰۱۲۳)
  * datetime/date ی Python و ژمارەی بەرواری Excel
ئەگەر ڕۆژ-یەکەم مەحاڵ بوو (بۆ نموونە 05/25/2026) و مانگ-یەکەم دروست بوو، ئەوە وەردەگیرێت
(تەنها ئەو کاتەی هیچ گومانێک نییە). بەرواری مەحاڵ ← ValueError.
"""
import re
from datetime import date, datetime, timedelta

_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_ISO = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?$")
_DMY = re.compile(r"^(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4}|\d{2})(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?$")
_COMPACT = re.compile(r"^(\d{2})(\d{2})(\d{4})$")


def _mk(y, m, d):
    if not 1900 <= y <= 2200:
        raise ValueError("invalid_date")
    return date(y, m, d).isoformat()


def parse_date(v):
    """بەروار ← 'yyyy-mm-dd' ، یان None ئەگەر بەتاڵ بێت. ValueError ئەگەر نەناسرایەوە."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if 20000 < v < 80000:  # ژمارەی بەرواری Excel (ڕۆژ لە 1899-12-30)
            return (date(1899, 12, 30) + timedelta(days=int(v))).isoformat()
        raise ValueError("invalid_date")
    s = str(v).strip().translate(_TRANS)
    m = _ISO.match(s)
    if m:
        return _mk(int(m[1]), int(m[2]), int(m[3]))
    m = _DMY.match(s) or _COMPACT.match(s)
    if not m:
        raise ValueError("invalid_date")
    d, mo, y = int(m[1]), int(m[2]), int(m[3])
    if len(m[3]) == 2:
        y += 2000
    try:
        return _mk(y, mo, d)
    except ValueError:
        if mo > 12 and d <= 12:  # تەنها ئەگەر ڕۆژ-یەکەم مەحاڵ بێت: 05/25/2026 ← 25ی مانگی 5
            return _mk(y, d, mo)
        raise ValueError("invalid_date")


def try_parse_date(v):
    """وەک parse_date بەڵام لە کاتی هەڵەدا None دەگەڕێنێتەوە."""
    try:
        return parse_date(v)
    except (ValueError, TypeError):
        return None


def dmy(iso):
    """'yyyy-mm-dd' ← 'dd/mm/yyyy' (بۆ پیشاندان لە سێرڤەر، بۆ نموونە پەیامەکان)."""
    if not iso:
        return ""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(iso))
    return f"{m[3]}/{m[2]}/{m[1]}" if m else str(iso)
