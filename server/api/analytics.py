"""
API: داشبۆرد و شیکاری.
"""
import json
import math
import os
import re
from datetime import date

from flask import Blueprint, jsonify, request, current_app
from ..dates import try_parse_date

from . import to_int, int_list
from .catalog import load_type
from ..auth import require, has_perm
from .. import backup as bk
from ..db import rows, scalar

bp = Blueprint("analytics", __name__, url_prefix="/api")


def _where(a):
    w, p = ["r.deleted_at IS NULL"], []
    for key, col in (("test_type_id", "r.test_type_id"), ("project_id", "r.project_id")):
        ids = int_list(a.get(key))
        if ids:
            w.append(f"{col} IN ({','.join('?' * len(ids))})")
            p += ids
    tags = int_list(a.get("tag_id"))
    if tags:
        w.append(f"EXISTS (SELECT 1 FROM report_tags x WHERE x.report_id=r.id AND x.tag_id IN ({','.join('?' * len(tags))}))")
        p += tags
    if a.get("date_from"):
        w.append("r.test_date >= ?")
        p.append((try_parse_date(a["date_from"]) or a["date_from"]))
    if a.get("date_to"):
        w.append("r.test_date <= ?")
        p.append((try_parse_date(a["date_to"]) or a["date_to"]))
    if a.get("status"):
        w.append("r.status = ?")
        p.append(a["status"])
    return " AND ".join(w), p


def _months(n=12):
    t = date.today()
    out = []
    y, m = t.year, t.month
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return out[::-1]


def _monthly(w, p, months=None):
    data = rows(f"""SELECT substr(COALESCE(r.test_date, r.created_at),1,7) ym, r.result, COUNT(*) n FROM reports r
                    WHERE {w} GROUP BY ym, r.result""", p)
    if months is None:
        found = sorted({d["ym"] for d in data if d["ym"]})
        if not found:
            months = _months(12)
        else:
            months, (y, m) = [], map(int, found[0].split("-"))
            ly, lm = map(int, found[-1].split("-"))
            while (y, m) <= (ly, lm) and len(months) < 120:
                months.append(f"{y:04d}-{m:02d}")
                m += 1
                if m == 13:
                    y, m = y + 1, 1
    series = {k: [0] * len(months) for k in ("total", "pass", "fail", "pending", "na")}
    idx = {mth: i for i, mth in enumerate(months)}
    for d in data:
        if d["ym"] in idx:
            i = idx[d["ym"]]
            series["total"][i] += d["n"]
            if d["result"] in series:
                series[d["result"]][i] += d["n"]
    return {"months": months, **series}


@bp.get("/dashboard")
@require("dashboard.view")
def dashboard():
    w, p = "r.deleted_at IS NULL", []
    total = scalar(f"SELECT COUNT(*) FROM reports r WHERE {w}")
    month = date.today().strftime("%Y-%m")
    this_month = scalar(f"SELECT COUNT(*) FROM reports r WHERE {w} AND substr(COALESCE(r.test_date,r.created_at),1,7)=?", (month,))
    by_result = {r["result"]: r["n"] for r in rows(f"SELECT result, COUNT(*) n FROM reports r WHERE {w} GROUP BY result")}
    by_status = {r["status"]: r["n"] for r in rows(f"SELECT status, COUNT(*) n FROM reports r WHERE {w} GROUP BY status")}
    by_type = rows(f"""SELECT t.id, t.code, t.name_ku, t.name_en, t.name_ar, t.color, COUNT(r.id) n,
                       SUM(r.result='pass') pass, SUM(r.result='fail') fail
                       FROM test_types t LEFT JOIN reports r ON r.test_type_id=t.id AND {w}
                       WHERE t.deleted_at IS NULL GROUP BY t.id ORDER BY n DESC""")
    recent = rows(f"""SELECT r.id, r.report_no, r.test_date, r.status, r.result, r.title, r.sample_no, t.code type_code, t.color type_color,
                      t.name_ku type_name_ku, t.name_en type_name_en, t.name_ar type_name_ar, p.name project_name
                      FROM reports r JOIN test_types t ON t.id=r.test_type_id LEFT JOIN projects p ON p.id=r.project_id
                      WHERE {w} ORDER BY COALESCE(r.updated_at, r.created_at) DESC LIMIT 8""")
    fails = rows(f"""SELECT r.id, r.report_no, r.test_date, t.code type_code, p.name project_name FROM reports r
                     JOIN test_types t ON t.id=r.test_type_id LEFT JOIN projects p ON p.id=r.project_id
                     WHERE {w} AND r.result='fail' ORDER BY r.test_date DESC LIMIT 5""")
    projects = rows(f"""SELECT p.id, p.name, COUNT(r.id) n, SUM(r.result='fail') fail FROM projects p
                        JOIN reports r ON r.project_id=p.id AND {w} WHERE p.deleted_at IS NULL
                        GROUP BY p.id ORDER BY n DESC LIMIT 6""")
    out = dict(total=total, this_month=this_month, by_result=by_result, by_status=by_status, by_type=by_type,
               recent=recent, recent_fails=fails, monthly=_monthly(w, p, _months(12)), projects=projects,
               projects_active=scalar("SELECT COUNT(*) FROM projects WHERE deleted_at IS NULL AND active=1"),
               attachments=scalar("SELECT COUNT(*) FROM attachments WHERE deleted_at IS NULL"))
    if has_perm("backup.create") or has_perm("backup.restore"):
        paths = current_app.config["PATHS"]
        out["last_backup"] = bk.last_backup_time(paths)
        out["backup_error"] = getattr(current_app, "scheduler", None) and current_app.scheduler.last_error
    return jsonify(out)


@bp.get("/analytics/summary")
@require("analytics.view")
def summary():
    a = request.args
    w, p = _where(a)
    j = " FROM reports r JOIN test_types t ON t.id=r.test_type_id LEFT JOIN projects pr ON pr.id=r.project_id "
    total = scalar("SELECT COUNT(*)" + j + "WHERE " + w, p)
    by_result = {r["result"]: r["n"] for r in rows("SELECT r.result, COUNT(*) n" + j + "WHERE " + w + " GROUP BY r.result", p)}
    by_status = {r["status"]: r["n"] for r in rows("SELECT r.status, COUNT(*) n" + j + "WHERE " + w + " GROUP BY r.status", p)}
    by_type = rows("""SELECT t.id, t.code, t.name_ku, t.name_en, t.name_ar, t.color, COUNT(*) n,
                      SUM(r.result='pass') pass, SUM(r.result='fail') fail, SUM(r.result='pending') pending""" + j +
                   "WHERE " + w + " GROUP BY t.id ORDER BY n DESC", p)
    by_project = rows("""SELECT pr.id, COALESCE(pr.name, '—') name, COUNT(*) n, SUM(r.result='pass') pass, SUM(r.result='fail') fail""" + j +
                      "WHERE " + w + " GROUP BY pr.id ORDER BY n DESC LIMIT 15", p)
    by_tag = rows("""SELECT tg.id, tg.name_ku, tg.name_en, tg.name_ar, tg.color, COUNT(*) n""" + j +
                  " JOIN report_tags rt ON rt.report_id=r.id JOIN tags tg ON tg.id=rt.tag_id WHERE " + w +
                  " GROUP BY tg.id ORDER BY n DESC LIMIT 15", p)
    by_user = rows("""SELECT u.id, COALESCE(u.full_name, u.username) name, COUNT(*) n""" + j +
                   " LEFT JOIN users u ON u.id=r.created_by WHERE " + w + " GROUP BY u.id ORDER BY n DESC LIMIT 10", p)
    # کارایی دابینکەران (کارگەی کۆنکریت، کارگەی ئاسن، کانی خاک...)
    by_supplier = rows("""SELECT TRIM(r.supplier) supplier, t.code type_code, COUNT(*) n,
                          SUM(r.result='pass') pass, SUM(r.result='fail') fail,
                          AVG(CAST(json_extract(r.data, '$.strength_pct') AS REAL)) avg_strength_pct""" + j +
                       "WHERE " + w + " AND TRIM(COALESCE(r.supplier, '')) != '' GROUP BY TRIM(r.supplier), t.code ORDER BY n DESC LIMIT 40", p)
    for s_ in by_supplier:
        dec = (s_["pass"] or 0) + (s_["fail"] or 0)
        s_["pass_rate"] = round((s_["pass"] or 0) / dec * 100, 1) if dec else None
        s_["avg_strength_pct"] = round(s_["avg_strength_pct"], 1) if s_["avg_strength_pct"] is not None else None
    decided = (by_result.get("pass", 0) + by_result.get("fail", 0))
    return jsonify(total=total, by_result=by_result, by_status=by_status, by_type=by_type, by_project=by_project,
                   by_tag=by_tag, by_user=by_user, by_supplier=by_supplier, monthly=_monthly(w, p),
                   pass_rate=round(by_result.get("pass", 0) / decided * 100, 1) if decided else None)


@bp.get("/analytics/numeric-fields")
@require("analytics.view")
def numeric_fields():
    """لیستی خانە ژمارەییەکانی جۆرێکی فەحس (لەگەڵ ستوونەکانی خشتە)."""
    t = load_type(to_int(request.args.get("test_type_id")))
    if not t:
        return jsonify(items=[])
    out = []
    for f in t["fields"]:
        if f["type"] in ("number", "formula"):
            out.append({k: f.get(k) for k in ("key", "label_ku", "label_en", "label_ar", "unit", "spec_min", "spec_max")})
        elif f["type"] == "table":
            for c in (f.get("options") or {}).get("columns", []):
                if c.get("type") in ("number", "formula"):
                    out.append({"key": f"{f['key']}.{c['key']}", "table": {k: f.get(k) for k in ("label_ku", "label_en", "label_ar")},
                                **{k: c.get(k) for k in ("label_ku", "label_en", "label_ar", "unit", "spec_min", "spec_max")}})
    return jsonify(items=out)


@bp.get("/analytics/field")
@require("analytics.view")
def field_stats():
    """ئامار بۆ خانەیەکی ژمارەیی: تێکڕا، لادانی پێوانەیی، کەمترین، زۆرترین، CV، هێڵکاری کات، هیستۆگرام."""
    a = request.args
    tid = to_int(a.get("test_type_id"))
    key = a.get("field") or ""
    if not tid or not re.match(r"^[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)?$", key):
        return jsonify(error="invalid_input"), 400
    w, p = _where(a)
    w += " AND r.test_type_id = ?"
    p.append(tid)
    t = load_type(tid)
    spec_min = spec_max = None
    tkey, _, ckey = key.partition(".")
    for f in t["fields"]:
        if f["key"] == tkey:
            src = f if not ckey else next((c for c in f["options"]["columns"] if c["key"] == ckey), {})
            spec_min, spec_max = src.get("spec_min"), src.get("spec_max")
    data = rows(f"""SELECT r.id, r.report_no, COALESCE(r.test_date, substr(r.created_at,1,10)) d, r.data, pr.name project
                    FROM reports r LEFT JOIN projects pr ON pr.id=r.project_id WHERE {w} ORDER BY d, r.id""", p)
    series = []
    for r in data:
        dd = json.loads(r["data"] or "{}")
        if dd.get("is_early") == 1 and a.get("include_early") != "1":
            continue  # کیوبی زوو (٧ ڕۆژ) تێکەڵی ئاماری ٢٨ ڕۆژ ناکرێت
        if ckey:
            vals = [x.get(ckey) for x in (dd.get(tkey) or []) if isinstance(x, dict)]
            vals = [float(v) for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
            v = sum(vals) / len(vals) if vals else None
        else:
            v = dd.get(tkey)
            v = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        if v is not None:
            series.append({"id": r["id"], "report_no": r["report_no"], "date": r["d"], "value": round(v, 4), "project": r["project"]})
    vals = [s["value"] for s in series]
    stats = {"count": len(vals)}
    if vals:
        n = len(vals)
        mean = sum(vals) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in vals) / (n - 1)) if n > 1 else 0.0
        sv = sorted(vals)
        med = sv[n // 2] if n % 2 else (sv[n // 2 - 1] + sv[n // 2]) / 2
        stats.update(mean=round(mean, 3), stdev=round(sd, 3), min=min(vals), max=max(vals), median=round(med, 3),
                     cv=round(sd / mean * 100, 2) if mean else None,
                     below_spec=sum(1 for x in vals if spec_min is not None and x < spec_min),
                     above_spec=sum(1 for x in vals if spec_max is not None and x > spec_max),
                     # بەهای تایبەتمەندی (Characteristic) بە ڕێگای ئاماری fck = mean - 1.645·sd
                     characteristic=round(mean - 1.645 * sd, 3) if n > 1 else None)
        bins = min(12, max(4, int(math.sqrt(n)) + 1))
        lo, hi = min(vals), max(vals)
        width = (hi - lo) / bins if hi > lo else 1
        hist = [0] * bins
        for x in vals:
            hist[min(bins - 1, int((x - lo) / width))] += 1
        stats["histogram"] = {"edges": [round(lo + i * width, 3) for i in range(bins + 1)], "counts": hist}
        # ڕەوتی کوالیتی: تێکڕای جووڵاو (٥ دوایین) و لاری هێڵی ڕاست (١٠ دوایین)
        win = 5
        mov = []
        for i in range(n):
            seg = vals[max(0, i - win + 1): i + 1]
            mov.append(round(sum(seg) / len(seg), 3))
        stats["moving_avg"] = mov
        tail = vals[-10:]
        slope = None
        if len(tail) >= 4:
            xs = list(range(len(tail)))
            mx, my = sum(xs) / len(xs), sum(tail) / len(tail)
            den = sum((x - mx) ** 2 for x in xs)
            slope = sum((x - mx) * (y - my) for x, y in zip(xs, tail)) / den if den else 0
        recent = vals[-win:]
        recent_mean = sum(recent) / len(recent)
        warnings = []
        if slope is not None and mean and slope < 0 and abs(slope) * len(tail) > 0.05 * abs(mean):
            warnings.append("trend_down")
        if spec_min is not None and recent_mean < spec_min:
            warnings.append("recent_below_spec")
        if n > win and sd and recent_mean < mean - sd:
            warnings.append("recent_below_mean")
        if mean and sd / mean > 0.15:
            warnings.append("high_variability")
        stats["trend"] = {"slope": round(slope, 4) if slope is not None else None, "recent_mean": round(recent_mean, 3),
                          "direction": None if slope is None else ("down" if slope < 0 else "up" if slope > 0 else "flat"),
                          "warnings": warnings}
    return jsonify(series=series, stats=stats, spec_min=spec_min, spec_max=spec_max)


@bp.get("/storage")
@require("settings.manage", "backup.create")
def storage():
    paths = current_app.config["PATHS"]

    def size(p):
        if os.path.isfile(p):
            return os.path.getsize(p)
        tot = 0
        for root, _d, files in os.walk(p):
            for f in files:
                try:
                    tot += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
        return tot
    return jsonify(db=size(paths.db) + size(paths.db + "-wal"), attachments=size(paths.attachments), backups=size(paths.backups),
                   root=paths.root)
