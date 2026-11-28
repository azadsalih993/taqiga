"""
دەرهێنانی داتا لە فایل — Data extraction from files.

فایلی پشتگیریکراو: Excel (.xlsx/.xlsm)، CSV، PDF (دەقی)، Word (.docx)، TXT/JSON.

ستراتیژی:
  1. Excel / CSV بە شێوەی خشتە (ڕیزی یەکەم = سەرناوەکان) ← هەر ڕیزێک = فەحسێک.
  2. Excel بە شێوەی "ناو | بەها" (ستوونی یەکەم ناوی خانە، ستوونی دووەم بەها).
  3. PDF / Word / TXT ← گەڕان بۆ دێڕی وەک «ناوی خانە: بەها».
  ناوی خانەکان بە هەر سێ زمان + کلیلی ناوخۆیی بەراورد دەکرێن.

باشترین ڕێگا: لە پەڕەی جۆرەکانی فەحس، «داگرتنی قاڵبی Excel» بەکاربهێنە
و داتاکانی تێدا پڕبکەرەوە ← ١٠٠٪ ڕێک دەکەوێت.
"""
import csv
import io
import json
import os
import re
import unicodedata
from datetime import date, datetime

from .dates import parse_date
from .digits import latin, is_ident_key

# خانە بنەڕەتییەکانی ڕاپۆرت (جگە لە خانەکانی جۆری فەحس)
BASIC_FIELDS = {
    "report_no": ["report no", "report number", "ژمارەی ڕاپۆرت", "رقم التقرير", "report_no"],
    "title": ["title", "ناونیشان", "العنوان"],
    "test_date": ["test date", "date", "بەرواری فەحس", "بەروار", "تاريخ الفحص", "التاريخ", "test_date"],
    "sample_date": ["sampling date", "sample date", "بەرواری نموونە", "تاريخ النموذج", "تاريخ أخذ النموذج", "sample_date"],
    "sample_no": ["sample no", "sample number", "sample id", "ژمارەی نموونە", "رقم النموذج", "sample_no"],
    "location": ["location", "شوێن", "الموقع", "المكان"],
    "element": ["element", "structural element", "concrete element", "بڕگەی کۆنکرێتی", "بڕگە", "بەشی بیناسازی", "ئێلێمێنت", "العنصر", "العنصر الإنشائي"],
    "supplier": ["supplier", "source", "دابینکەر", "سەرچاوە", "المورد", "المصدر"],
    "technician": ["technician", "tested by", "تەکنیکار", "فاحص", "الفني", "الفاحص"],
    "project": ["project", "project name", "پڕۆژە", "المشروع", "اسم المشروع"],
    "notes": ["notes", "remarks", "تێبینی", "ملاحظات"],
    "part": ["tower", "block", "section", "تاوەر", "بلۆک", "بەشی پڕۆژە", "البرج", "القسم", "البلوك"],
    "supervisor_company": ["supervising company", "supervision company", "کۆمپانیای سەرپەرشتیار", "الشركة المشرفة"],
    "design_office": ["engineering office", "consultant", "design office", "نووسینگەی ئەندازیاری", "المكتب الهندسي", "الاستشاري"],
    "supervisor_engineer": ["supervising engineer", "supervisor engineer", "site engineer", "ئەندازیاری سەرپەرشتیار", "المهندس المشرف"],
    "lab_name": ["laboratory", "laboratory name", "lab name", "testing laboratory", "ناوی تاقیگە", "تاقیگە", "المختبر", "اسم المختبر"],
    "office_engineer": ["office engineer", "ئەندازیاری نووسینگە", "مهندس المكتب"],
}


def norm(s):
    s = unicodedata.normalize("NFKC", str(s or "")).lower().strip()
    s = s.replace("ي", "ی").replace("ك", "ک").replace("ة", "ه").replace("ـ", "")
    s = re.sub(r"[\(\)\[\]\{\}:：،,;\-_/\\.*#]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _labels_for(field):
    out = [field["key"], field["key"].replace("_", " ")]
    for k in ("label_ku", "label_en", "label_ar"):
        if field.get(k):
            out.append(field[k])
            if field.get("unit"):
                out.append(f"{field[k]} ({field['unit']})")
    return [norm(x) for x in out if x]


def build_index(fields):
    """نەخشەی ناوی ئاسایی کراو ← (جۆر، کلیل)."""
    idx = {}
    for key, names in BASIC_FIELDS.items():
        for n in names:
            idx.setdefault(norm(n), ("basic", key))
    for f in fields:
        if f["type"] == "table":
            continue
        for n in _labels_for(f):
            idx[n] = ("field", f["key"])
    return idx


def match_header(h, idx):
    n = norm(h)
    if not n:
        return None
    if n in idx:
        return idx[n]
    # یەکەی پێوانە لەناو کەوانە لابدە: "Load (kN)" → "load"
    n2 = norm(re.sub(r"\(.*?\)|\[.*?\]", "", str(h)))
    if n2 in idx:
        return idx[n2]
    # بەراوردی بەشی (تەنها ناوی درێژتر لە ٤ پیت)
    best = None
    for k, v in idx.items():
        if len(k) >= 4 and (k == n2 or (len(n2) >= 4 and (n2.startswith(k) or k.startswith(n2)))):
            if best is None or len(k) > len(best[0]):
                best = (k, v)
    return best[1] if best else None


def _cell(v):
    if isinstance(v, datetime):
        return v.date().isoformat() if v.time() == datetime.min.time() else v.isoformat(sep=" ")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def _read_table_file(path, ext):
    """هەموو شیتەکان وەک لیستێک لە ڕیزەکان."""
    sheets = []
    if ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(path, data_only=True, read_only=True)
        for ws in wb.worksheets:
            data = []
            for r in ws.iter_rows(values_only=True):
                vals = [_cell(c) for c in r]
                if any(c not in (None, "") for c in vals):
                    data.append(vals)
            if data:
                sheets.append((ws.title, data))
        wb.close()
    else:
        raw = open(path, "rb").read()
        for enc in ("utf-8-sig", "cp1256", "latin-1"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        data = [r for r in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in r)]
        sheets.append(("CSV", data))
    return sheets


def _coerce(field, v):
    if v is None or v == "":
        return None
    t = field["type"] if field else "text"
    if t in ("number", "formula"):
        try:
            return float(latin(str(v)).replace(",", "").strip())
        except ValueError:
            return v
    if t == "checkbox":
        return norm(v) in ("1", "true", "yes", "y", "بەڵێ", "نعم", "x", "✓")
    if t == "date":
        return _date(v)
    if field and is_ident_key(field.get("key")) and isinstance(v, str):
        return latin(v.strip())
    return str(v).strip() if not isinstance(v, (int, float)) else v


def _date(v):
    """بەروار لە فایلی هاوردەکراو — ڕۆژ یەکەمە (dd/mm/yyyy). ئەگەر نەناسرایەوە دەقەکە وەک خۆی
    دەگەڕێتەوە و لە کاتی پاشەکەوتکردن وەک «بەرواری هەڵە» نیشان دەدرێت."""
    if v is None or v == "":
        return None
    try:
        return parse_date(v)
    except (ValueError, TypeError):
        return str(v).strip()


def _record_from_pairs(pairs, fields, idx):
    by_key = {f["key"]: f for f in fields}
    basics, values, matched, unmatched = {}, {}, [], []
    for label, val in pairs:
        m = match_header(label, idx)
        if not m:
            if label not in (None, ""):
                unmatched.append({"label": str(label), "value": val})
            continue
        kind, key = m
        if kind == "basic":
            basics[key] = _date(val) if key in ("test_date", "sample_date") else (str(val).strip() if val is not None else None)
        else:
            values[key] = _coerce(by_key.get(key), val)
        matched.append({"label": str(label), "kind": kind, "key": key, "value": val})
    return {"basics": basics, "values": values, "matched": matched, "unmatched": unmatched}


def _tables_for(fields):
    return [f for f in fields if f["type"] == "table"]


def _try_fill_table(rows, fields):
    """ئەگەر سەرناوەکان لەگەڵ ستوونەکانی خشتەیەک ڕێک بکەون، وەک ڕیزی خشتە بیانخوێنەوە."""
    if len(rows) < 2:
        return None
    header = rows[0]
    for tf in _tables_for(fields):
        cols = (tf.get("options") or {}).get("columns", [])
        cidx = {}
        for c in cols:
            for n in _labels_for(c | {"type": c.get("type", "text")}):
                cidx[n] = c["key"]
        mapping = {}
        for i, h in enumerate(header):
            n = norm(re.sub(r"\(.*?\)", "", str(h or "")))
            if norm(h) in cidx:
                mapping[i] = cidx[norm(h)]
            elif n in cidx:
                mapping[i] = cidx[n]
        if len(mapping) >= max(1, len(cols) // 2):
            out = []
            for r in rows[1:]:
                rec = {}
                for i, k in mapping.items():
                    if i < len(r) and r[i] not in (None, ""):
                        col = next(c for c in cols if c["key"] == k)
                        rec[k] = _coerce({"type": col.get("type", "text")}, r[i])
                if rec:
                    out.append(rec)
            return tf["key"], out, {str(header[i]): k for i, k in mapping.items()}
    return None


def parse_tabular(path, ext, fields):
    idx = build_index(fields)
    sheets = _read_table_file(path, ext)
    result = {"mode": None, "records": [], "tables": {}, "sheets": [s[0] for s in sheets]}
    pair_acc = []
    for _name, data in sheets:
        width = max(len(r) for r in data)
        header = data[0]
        header_hits = sum(1 for h in header if match_header(h, idx))
        # شێوازی "ناو | بەها"
        pair_rows = [r for r in data if len(r) >= 2 and r[0] not in (None, "")]
        pair_hits = sum(1 for r in pair_rows if match_header(r[0], idx))
        tbl = _try_fill_table(data, fields)
        if tbl and header_hits <= len(tbl[2]):
            result["tables"][tbl[0]] = tbl[1]
            continue
        if header_hits >= 2 and header_hits >= pair_hits and len(data) >= 2:
            result["mode"] = "rows"
            for r in data[1:]:
                pairs = [(header[i], r[i] if i < len(r) else None) for i in range(len(header))]
                rec = _record_from_pairs(pairs, fields, idx)
                if rec["values"] or rec["basics"]:
                    result["records"].append(rec)
            result["headers"] = [
                {"header": str(h), "match": match_header(h, idx)} for h in header if h not in (None, "")
            ]
        elif pair_hits >= 1 and width >= 2:
            pair_acc += [(r[0], r[1]) for r in pair_rows]
            # خشتەی ناوخۆیی لەژێر شێوازی ناو|بەها
    if pair_acc:
        result["mode"] = result["mode"] or "pairs"
        result["records"].insert(0, _record_from_pairs(pair_acc, fields, idx))
    if not result["mode"] and result["tables"]:
        result["mode"] = "pairs"
        result["records"].append({"basics": {}, "values": {}, "matched": [], "unmatched": []})
    for rec in result["records"]:
        for k, v in result["tables"].items():
            rec["values"].setdefault(k, v)
    return result


def extract_text(path, ext):
    if ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(path)
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    if ext == ".docx":
        import docx
        d = docx.Document(path)
        lines = [p.text for p in d.paragraphs]
        for t in d.tables:
            for r in t.rows:
                cells = []
                for c in r.cells:
                    if not cells or cells[-1] != c.text:
                        cells.append(c.text)
                lines.append(" : ".join(x.strip() for x in cells if x.strip()))
        return "\n".join(lines)
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp1256", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return ""


_PAIR_RE = re.compile(r"^\s*(.{2,80}?)\s*[:：=\t|]\s*(.+?)\s*$")


def parse_text(text, fields):
    idx = build_index(fields)
    pairs = []
    for line in text.splitlines():
        m = _PAIR_RE.match(line)
        if m:
            label, val = m.group(1), m.group(2)
            # بەهای ژمارەیی بە یەکەوە: "45.2 MPa" → 45.2
            pairs.append((label, val))
    rec = _record_from_pairs(pairs, fields, idx)
    by_key = {f["key"]: f for f in fields}
    for k, v in list(rec["values"].items()):
        f = by_key.get(k)
        if f and f["type"] in ("number", "formula") and isinstance(v, str):
            m = re.search(r"-?\d+(?:[.,]\d+)?", v)
            rec["values"][k] = float(m.group().replace(",", ".")) if m else None
    # گەڕانی ئازاد بۆ ناوەکان ئەگەر هاوتا نەبوون (بۆ نموونە "Slump 85 mm")
    flat = norm(text)
    for f in fields:
        if f["key"] in rec["values"] or f["type"] not in ("number",):
            continue
        for lbl in _labels_for(f):
            if len(lbl) < 4:
                continue
            m = re.search(re.escape(lbl) + r"\s*(?:[a-z%/³²]+\s*)?(-?\d+(?:\.\d+)?)", flat)
            if m:
                rec["values"][f["key"]] = float(m.group(1))
                rec["matched"].append({"label": lbl, "kind": "field", "key": f["key"], "value": m.group(1)})
                break
    return {"mode": "text", "records": [rec] if (rec["values"] or rec["basics"]) else [], "text_preview": text[:3000]}


def parse_file(path, original_name, fields):
    ext = os.path.splitext(original_name)[1].lower()
    if ext in (".xlsx", ".xlsm", ".csv", ".tsv"):
        res = parse_tabular(path, ".csv" if ext == ".tsv" else ext, fields)
    elif ext in (".pdf", ".docx", ".txt", ".md"):
        res = parse_text(extract_text(path, ext), fields)
    elif ext == ".json":
        data = json.load(open(path, encoding="utf-8"))
        items = data if isinstance(data, list) else [data]
        idx = build_index(fields)
        res = {"mode": "rows" if len(items) > 1 else "pairs", "records": []}
        for it in items:
            if isinstance(it, dict):
                flat = dict(it.get("data", {}) if isinstance(it.get("data"), dict) else {}, **{k: v for k, v in it.items() if k != "data"})
                res["records"].append(_record_from_pairs(list(flat.items()), fields, idx))
    elif ext in (".xls",):
        raise ValueError("old_excel")
    else:
        res = {"mode": "attach_only", "records": []}
    res["ext"] = ext
    return res
