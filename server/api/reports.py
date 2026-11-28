"""
API: ڕاپۆرتەکان (فەحسەکان)، هاوپێچەکان، هێنانی داتا لە فایل، هەناردەکردن.
"""
import hashlib
import io
import json
import mimetypes
import os
import re
import shutil
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request, send_file, current_app

from . import body, to_int, to_float, int_list
from .catalog import load_type
from ..auth import require, has_perm, current_user, audit
from ..config import BLOCKED_EXTENSIONS, IMAGE_EXTENSIONS
from ..db import rows, row, scalar, execute, now, transaction, get_setting, next_counter, get_db, _write_lock
from ..formula import compute_fields, auto_result
from .. import criteria as criteria_mod
from .. import extract
from ..dates import parse_date, try_parse_date
from ..digits import latin, is_ident_key
from .. import backup as bk

bp = Blueprint("reports", __name__, url_prefix="/api")

STATUSES = ("draft", "final", "archived")
RESULTS = ("pass", "fail", "pending", "na")
BASIC_COLS = ("title", "test_date", "sample_date", "sample_no", "location", "element", "supplier", "technician", "notes",
              "part_id", "supervisor_company", "design_office", "supervisor_engineer", "office_engineer", "lab_name")
HEADER_TEXT_COLS = ("lab_name", "element", "supervisor_company", "design_office", "supervisor_engineer", "office_engineer")
SORTABLE = {"report_no": "r.report_no", "test_date": "r.test_date", "created_at": "r.created_at",
            "updated_at": "r.updated_at", "type": "t.code", "project": "p.name", "result": "r.result", "status": "r.status"}


# ------------------------------------------------------------------ helpers
def _num(v):
    if v in (None, ""):
        return None
    if isinstance(v, bool):
        return float(v)
    try:
        return float(latin(str(v)).replace(",", "").strip())
    except ValueError:
        return "invalid"


def clean_data(fields, data, enforce_required):
    """پاککردنەوە و پشکنینی بەهاکان بەپێی پێناسەی خانەکان."""
    errors = {}
    out = {}
    for f in fields:
        k, t = f["key"], f["type"]
        v = data.get(k)
        if t in ("number",):
            n = _num(v)
            if n == "invalid":
                errors[k] = "not_a_number"
                continue
            if n is not None:
                if f.get("min_value") is not None and n < f["min_value"]:
                    errors[k] = "below_min"
                if f.get("max_value") is not None and n > f["max_value"]:
                    errors[k] = "above_max"
            out[k] = n
        elif t == "checkbox":
            out[k] = bool(v) if v not in ("0", "false", "") else False
        elif t == "multiselect":
            out[k] = [str(x) for x in v] if isinstance(v, list) else ([s.strip() for s in str(v).split(",") if s.strip()] if v else [])
        elif t == "table":
            cols = (f.get("options") or {}).get("columns", [])
            res = []
            for r in v if isinstance(v, list) else []:
                if not isinstance(r, dict):
                    continue
                rr = {}
                for c in cols:
                    cv = r.get(c["key"])
                    if c["type"] == "number":
                        n = _num(cv)
                        rr[c["key"]] = None if n == "invalid" else n
                    elif c["type"] == "checkbox":
                        rr[c["key"]] = bool(cv)
                    elif c["type"] == "date":
                        rr[c["key"]] = try_parse_date(cv) or (None if cv in (None, "") else str(cv))
                    elif c["type"] != "formula":
                        rr[c["key"]] = None if cv in (None, "") else (latin(str(cv)) if is_ident_key(c["key"]) else str(cv))
                if any(val not in (None, "", False) for val in rr.values()):
                    res.append(rr)
            out[k] = res
        elif t == "formula":
            out[k] = None  # دواتر حیساب دەکرێت
        elif t == "date":
            # بەروار هەمیشە yyyy-mm-dd هەڵدەگیرێت (dd/mm/yyyy ش وەردەگیرێت)
            try:
                out[k] = parse_date(v)
            except ValueError:
                errors[k] = "invalid_date"
        else:
            out[k] = None if v in (None, "") else (latin(str(v)) if is_ident_key(k) else str(v))
        if enforce_required and f.get("required") and t != "formula":
            val = out.get(k)
            if val in (None, "", [], False) and t != "checkbox":
                errors[k] = "required"
    return out, errors


def _render_report_no(con, ttype, project_id, test_date):
    fmt = get_setting("report_no_format", "{CODE}-{YYYY}-{SEQ}") or "{CODE}-{YYYY}-{SEQ}"
    digits = to_int(get_setting("report_seq_digits", 4), 4)
    try:
        d = datetime.fromisoformat(test_date) if test_date else datetime.now()
    except ValueError:
        d = datetime.now()
    proj = ""
    if project_id:
        proj = scalar("SELECT COALESCE(code, '') FROM projects WHERE id=?", (project_id,)) or ""
    code = ttype["code"].split("~")[0]
    reset_yearly = get_setting("report_seq_reset_yearly", True)
    year_key = str(d.year) if reset_yearly else ""
    ctr_key = "rno:" + (fmt.replace("{SEQ}", "").replace("{CODE}", code).replace("{PROJECT}", proj)
                        .replace("{YYYY}", year_key).replace("{YY}", year_key).replace("{MM}", ""))
    for _ in range(1000):
        seq = next_counter(con, ctr_key)
        no = (fmt.replace("{CODE}", code).replace("{PROJECT}", proj).replace("{YYYY}", f"{d.year:04d}")
              .replace("{YY}", f"{d.year % 100:02d}").replace("{MM}", f"{d.month:02d}").replace("{SEQ}", str(seq).zfill(digits)))
        no = re.sub(r"-{2,}", "-", no).strip("-")
        if not con.execute("SELECT 1 FROM reports WHERE report_no=?", (no,)).fetchone():
            return no
    raise RuntimeError("could not allocate report number")


def _tags_for(ids):
    if not ids:
        return {}
    q = f"""SELECT rt.report_id, t.id, t.name_ku, t.name_en, t.name_ar, t.color, t.active, t.deleted_at
            FROM report_tags rt JOIN tags t ON t.id=rt.tag_id WHERE rt.report_id IN ({','.join('?' * len(ids))})"""
    out = {}
    for r in rows(q, ids):
        out.setdefault(r.pop("report_id"), []).append(r)
    return out


def _report_out(r, full=False):
    r["data"] = json.loads(r.get("data") or "{}")
    if full:
        r["field_snapshot"] = json.loads(r.get("field_snapshot") or "[]")
        r["type_snapshot"] = json.loads(r.get("type_snapshot") or "null")
    else:
        r.pop("field_snapshot", None)
        r.pop("type_snapshot", None)
        r.pop("criteria_snapshot", None)
    return r


def _base_select():
    return """SELECT r.*, t.code type_code, t.name_ku type_name_ku, t.name_en type_name_en, t.name_ar type_name_ar, t.color type_color,
                     p.name project_name, p.code project_code, pp.name part_name, pp.kind part_kind,
                     cu.full_name created_by_name, cu.username created_by_username,
                     uu.full_name updated_by_name,
                     (SELECT COUNT(*) FROM attachments a WHERE a.report_id=r.id AND a.deleted_at IS NULL) attachments_count
              FROM reports r JOIN test_types t ON t.id=r.test_type_id
              LEFT JOIN projects p ON p.id=r.project_id
              LEFT JOIN project_parts pp ON pp.id=r.part_id
              LEFT JOIN users cu ON cu.id=r.created_by
              LEFT JOIN users uu ON uu.id=r.updated_by"""


def get_report(rid, include_deleted=False):
    r = row(_base_select() + " WHERE r.id=?" + ("" if include_deleted else " AND r.deleted_at IS NULL"), (rid,))
    if not r:
        return None
    r = _report_out(r, full=True)
    r["criteria_snapshot"] = json.loads(r.get("criteria_snapshot") or "null")
    r["case"] = row("SELECT id, case_no, pour_date, element FROM cases WHERE id=?", (r["case_id"],)) if r.get("case_id") else None
    r["tags"] = _tags_for([rid]).get(rid, [])
    # لینکی @ : ئەو ڕاپۆرتانەی ئەم ڕاپۆرتە ئاماژەیان پێداوە + ئەوانەی ئەم ئاماژەی پێداون
    r["mentioned_by"] = [x for x in rows("""SELECT id, report_no, notes FROM reports WHERE deleted_at IS NULL AND id != ?
                                            AND notes LIKE ?""", (rid, f"%@{r['report_no']}%"))
                         if r["report_no"].lower() in [m.lower() for m in mentions_in(x["notes"])]]
    for x in r["mentioned_by"]:
        x.pop("notes", None)
    refs = mentions_in(r.get("notes"))
    r["mentions"] = rows(f"SELECT id, report_no FROM reports WHERE deleted_at IS NULL AND report_no IN ({','.join('?' * len(refs))})",
                         tuple(refs)) if refs else []
    r["attachments"] = rows("""SELECT a.*, u.full_name uploaded_by_name FROM attachments a LEFT JOIN users u ON u.id=a.uploaded_by
                               WHERE a.report_id=? AND a.deleted_at IS NULL ORDER BY a.is_source DESC, a.id""", (rid,))
    return r


def save_report(d, existing=None):
    """دروستکردن یان نوێکردنەوەی ڕاپۆرت. (report, errors, http_status) دەگەڕێنێتەوە."""
    tid = to_int(d.get("test_type_id")) or (existing and existing["test_type_id"])
    # ستانداردەکان: ڕاپۆرتی کۆن بەهای ستانداردەکانی کاتی خۆی دەپارێزێت
    crit = criteria_mod.current()
    if existing and existing.get("criteria_snapshot"):
        crit.update(json.loads(existing["criteria_snapshot"]))
    ttype = load_type(tid, crit=crit) if tid else None
    if not ttype:
        return None, {"test_type_id": "required"}, 400
    if not existing and (not ttype["active"] or ttype["deleted_at"]):
        return None, {"test_type_id": "inactive"}, 400
    active_fields = [f for f in ttype["fields"] if f["active"]]
    status = d.get("status") if d.get("status") in STATUSES else (existing["status"] if existing else "draft")
    data_in = dict(d.get("data") or {})
    if existing:
        # نوێکردنەوەی بەشی: ئەو خانانەی نەنێردراون وەک خۆیان دەمێننەوە
        data_in = {**json.loads(existing["data"] or "{}"), **data_in}
    if not existing:
        # بەهای بنەڕەتی بۆ خانە بەتاڵەکان (بۆ نموونە لە کاتی هێنان لە Excel)
        for f in active_fields:
            dv = f.get("default_value")
            if dv not in (None, "") and data_in.get(f["key"]) in (None, "") and f["type"] not in ("table", "formula"):
                data_in[f["key"]] = [dv] if f["type"] == "multiselect" else dv
    data, errors = clean_data(active_fields, data_in, enforce_required=(status == "final"))
    # بەرواری فەحس و نموونە: dd/mm/yyyy یان yyyy-mm-dd ← هەمیشە yyyy-mm-dd هەڵدەگیرێت
    d = dict(d)
    for ik in ("report_no", "sample_no"):  # ژمارەی کوردی ← ئینگلیزی
        if isinstance(d.get(ik), str):
            d[ik] = latin(d[ik])
    for dk in ("test_date", "sample_date"):
        if dk in d:
            try:
                d[dk] = parse_date(d.get(dk))
            except ValueError:
                errors[dk] = "invalid_date"
    keep = lambda k: existing is not None and k not in d  # noqa: E731 — خانەی نەنێردراو وەک خۆی دەمێنێتەوە
    test_date = existing["test_date"] if keep("test_date") else (d.get("test_date") or None)
    if status == "final" and not test_date:
        errors["test_date"] = "required"
    if errors:
        return None, errors, 422

    # داتای خانە سڕاوەکان لە ڕاپۆرتە کۆنەکاندا دەمێنێتەوە
    old_data = json.loads(existing["data"]) if existing else {}
    old_snap = json.loads(existing["field_snapshot"]) if existing else []
    active_keys = {f["key"] for f in active_fields}
    merged = {k: v for k, v in old_data.items() if k not in active_keys}
    merged.update(data)
    all_fields = active_fields + [f for f in old_snap if f["key"] not in active_keys and f["key"] in merged]
    compute_fields(active_fields, merged, crit)
    auto, failed_keys = auto_result(active_fields, merged)
    # result_mode: "auto" ← بەپێی سنووری قبوڵکردن ، "manual" ← بەکارهێنەر خۆی دیاری دەکات
    result = d.get("result") if d.get("result") in RESULTS else None
    mode = d.get("result_mode") or ("manual" if result else "auto")
    if mode == "auto" or not result:
        if get_setting("auto_result", True) and auto:
            result = auto
        else:
            result = result or (existing["result"] if existing else "pending")
    snapshot = json.dumps(all_fields, ensure_ascii=False)
    type_snap = json.dumps({k: ttype[k] for k in ("id", "code", "name_ku", "name_en", "name_ar", "standard", "category", "color")},
                           ensure_ascii=False)
    project_id = existing["project_id"] if keep("project_id") else to_int(d.get("project_id"))
    if project_id and not scalar("SELECT id FROM projects WHERE id=?", (project_id,)):
        return None, {"project_id": "not_found"}, 400
    tag_ids = None if keep("tag_ids") else int_list(d.get("tag_ids"))
    case_id = to_int(d.get("case_id")) if "case_id" in d else (existing["case_id"] if existing else None)
    if case_id and not scalar("SELECT id FROM cases WHERE id=? AND deleted_at IS NULL", (case_id,)):
        return None, {"case_id": "not_found"}, 400
    crit_snap = json.dumps(crit)
    uid = current_user()["id"]
    ts = now()
    basics = [existing[c] if keep(c) else ((d.get(c).strip() if isinstance(d.get(c), str) else d.get(c)) or None) for c in BASIC_COLS]
    basics[1] = test_date
    # تاوەر / بەش دەبێت هی هەمان پڕۆژە بێت
    pi = BASIC_COLS.index("part_id")
    part_id = to_int(basics[pi])
    if part_id and not (project_id and scalar("SELECT id FROM project_parts WHERE id=? AND project_id=?", (part_id, project_id))):
        part_id = None
    basics[pi] = part_id
    with transaction() as con:
        report_no = (d.get("report_no") or "").strip() or None
        if report_no and con.execute("SELECT 1 FROM reports WHERE report_no=? AND id != ?", (report_no, existing["id"] if existing else 0)).fetchone():
            raise _Conflict("report_no_taken")
        if existing:
            report_no = report_no or existing["report_no"]
            con.execute(f"""UPDATE reports SET report_no=?, test_type_id=?, project_id=?, {', '.join(c + '=?' for c in BASIC_COLS)},
                            status=?, result=?, result_auto=?, data=?, field_snapshot=?, type_snapshot=?, updated_by=?, updated_at=?,
                            case_id=?, criteria_snapshot=? WHERE id=?""",
                        [report_no, tid, project_id] + basics + [status, result, auto, json.dumps(merged, ensure_ascii=False),
                                                                snapshot, type_snap, uid, ts, case_id, crit_snap, existing["id"]])
            rid = existing["id"]
        else:
            report_no = report_no or _render_report_no(con, ttype, project_id, test_date)
            rid = con.execute(f"""INSERT INTO reports(report_no, test_type_id, project_id, {', '.join(BASIC_COLS)}, status, result, result_auto,
                                  data, field_snapshot, type_snapshot, created_by, updated_by, created_at, updated_at, case_id, criteria_snapshot)
                                  VALUES({','.join('?' * (len(BASIC_COLS) + 15))})""",
                              [report_no, tid, project_id] + basics + [status, result, auto, json.dumps(merged, ensure_ascii=False),
                                                                      snapshot, type_snap, uid, uid, ts, ts, case_id, crit_snap]).lastrowid
        if tag_ids is not None:
            con.execute("DELETE FROM report_tags WHERE report_id=?", (rid,))
        if tag_ids:
            valid = {r[0] for r in con.execute(f"SELECT id FROM tags WHERE id IN ({','.join('?' * len(tag_ids))})", tag_ids)}
            for t in tag_ids:
                if t in valid:
                    con.execute("INSERT OR IGNORE INTO report_tags(report_id, tag_id) VALUES(?,?)", (rid, t))
        auto_case = None
        if not case_id and result == "fail":
            from .cases import auto_case_for_failed
            info = dict(zip(BASIC_COLS, basics))
            info["project_id"] = project_id
            auto_case = auto_case_for_failed(con, ttype["code"], merged, info, rid, report_no)
        if case_id and (not existing or existing["case_id"] != case_id):
            con.execute("INSERT INTO case_events(case_id, event, details, username, created_at) VALUES(?,?,?,?,?)",
                        (case_id, "report_linked", json.dumps({"report_id": rid, "report_no": report_no, "type": ttype["code"]}),
                         current_user()["username"], ts))
    rep = get_report(rid)
    rep["failed_keys"] = failed_keys
    rep["auto_case"] = auto_case
    return rep, None, 200


class _Conflict(Exception):
    pass


# ------------------------------------------------------------------ list / search
def _filters(a):
    where, params = [], []
    if a.get("trash") == "1":
        where.append("r.deleted_at IS NOT NULL")
    else:
        where.append("r.deleted_at IS NULL")
    types = int_list(a.get("test_type_id"))
    if types:
        where.append(f"r.test_type_id IN ({','.join('?' * len(types))})")
        params += types
    projects = int_list(a.get("project_id"))
    if projects:
        where.append(f"r.project_id IN ({','.join('?' * len(projects))})")
        params += projects
    parts = int_list(a.get("part_id"))
    if parts:
        where.append(f"r.part_id IN ({','.join('?' * len(parts))})")
        params += parts
    for col in ("status", "result"):
        vals = [v for v in (a.get(col) or "").split(",") if v]
        if vals:
            where.append(f"r.{col} IN ({','.join('?' * len(vals))})")
            params += vals
    tags = int_list(a.get("tag_id"))
    if tags:
        if a.get("tag_mode") == "all":
            for t in tags:
                where.append("EXISTS (SELECT 1 FROM report_tags x WHERE x.report_id=r.id AND x.tag_id=?)")
                params.append(t)
        else:
            where.append(f"EXISTS (SELECT 1 FROM report_tags x WHERE x.report_id=r.id AND x.tag_id IN ({','.join('?' * len(tags))}))")
            params += tags
    if a.get("date_from"):
        where.append("r.test_date >= ?")
        params.append((try_parse_date(a["date_from"]) or a["date_from"]))
    if a.get("date_to"):
        where.append("r.test_date <= ?")
        params.append((try_parse_date(a["date_to"]) or a["date_to"]))
    if a.get("case_id"):
        where.append("r.case_id = ?")
        params.append(to_int(a["case_id"]))
    if a.get("created_by"):
        where.append("r.created_by = ?")
        params.append(to_int(a["created_by"]))
    if a.get("has_attachments") == "1":
        where.append("EXISTS (SELECT 1 FROM attachments x WHERE x.report_id=r.id AND x.deleted_at IS NULL)")
    q = (a.get("q") or "").strip()
    if q:
        one = """(r.report_no LIKE ? OR r.title LIKE ? OR r.sample_no LIKE ? OR r.location LIKE ? OR r.element LIKE ?
                  OR r.supplier LIKE ? OR r.technician LIKE ? OR r.notes LIKE ? OR r.data LIKE ? OR p.name LIKE ?
                  OR r.supervisor_company LIKE ? OR r.design_office LIKE ? OR r.supervisor_engineer LIKE ?
                  OR r.office_engineer LIKE ? OR r.lab_name LIKE ? OR EXISTS (SELECT 1 FROM project_parts y WHERE y.id=r.part_id AND y.name LIKE ?)
                  OR t.name_ku LIKE ? OR t.name_en LIKE ? OR t.name_ar LIKE ? OR t.code LIKE ?
                  OR EXISTS (SELECT 1 FROM attachments x WHERE x.report_id=r.id AND x.deleted_at IS NULL
                             AND (x.original_name LIKE ? OR x.caption LIKE ?)))"""
        for term in q.split():
            # گەڕان بە ژمارەی کوردی ژمارەی ئینگلیزیش دەدۆزێتەوە (و بە پێچەوانەوە بۆ دەقی کوردی وەک «نهۆمی ٣»)
            variants = list(dict.fromkeys([term, latin(term)]))
            where.append("(" + " OR ".join([one] * len(variants)) + ")")
            for v in variants:
                params += [f"%{v}%"] * 22
    # فلتەر بەپێی بەهای خانەیەکی دیاریکراو: field=key, fop=gt|lt|eq|contains, fval=...
    fk = a.get("field")
    if fk and re.match(r"^[a-z_][a-z0-9_]*$", fk) and a.get("fval") not in (None, ""):
        op = a.get("fop", "eq")
        expr = f"json_extract(r.data, '$.{fk}')"
        if op in ("gt", "lt", "gte", "lte"):
            where.append(f"CAST({expr} AS REAL) {dict(gt='>', lt='<', gte='>=', lte='<=')[op]} ?")
            params.append(to_float(a["fval"]))
        elif op == "contains":
            where.append(f"{expr} LIKE ?")
            params.append(f"%{a['fval']}%")
        else:
            where.append(f"CAST({expr} AS TEXT) = ?")
            params.append(a["fval"])
    return " AND ".join(where), params


@bp.get("/reports")
@require("reports.view")
def list_reports():
    a = request.args
    if a.get("trash") == "1" and not has_perm("reports.restore"):
        return jsonify(error="forbidden"), 403
    w, params = _filters(a)
    sort = SORTABLE.get(a.get("sort"), "r.test_date")
    direction = "ASC" if a.get("dir") == "asc" else "DESC"
    page = max(1, to_int(a.get("page"), 1))
    size = min(500, max(1, to_int(a.get("page_size"), to_int(get_setting("page_size", 25), 25))))
    joins = " FROM reports r JOIN test_types t ON t.id=r.test_type_id LEFT JOIN projects p ON p.id=r.project_id LEFT JOIN project_parts pp ON pp.id=r.part_id "
    total = scalar("SELECT COUNT(*)" + joins + "WHERE " + w, params)
    items = rows(_base_select() + f" WHERE {w} ORDER BY {sort} {direction}, r.id DESC LIMIT ? OFFSET ?",
                 params + [size, (page - 1) * size])
    tags = _tags_for([r["id"] for r in items])
    for r in items:
        _report_out(r)
        r["tags"] = tags.get(r["id"], [])
    counts = {r["result"]: r["n"] for r in rows("SELECT r.result, COUNT(*) n" + joins + "WHERE " + w + " GROUP BY r.result", params)}
    return jsonify(items=items, total=total, page=page, page_size=size, result_counts=counts)


@bp.get("/reports/<int:rid>")
@require("reports.view")
def report_detail(rid):
    r = get_report(rid, include_deleted=has_perm("reports.restore"))
    if not r:
        return jsonify(error="not_found"), 404
    return jsonify(item=r)


@bp.post("/reports")
@require("reports.create")
def create_report():
    d = body()
    try:
        rep, errors, code = save_report(d)
    except _Conflict as e:
        return jsonify(error=str(e)), 409
    if errors:
        return jsonify(error="validation", fields=errors), code
    if d.get("import_token"):
        _attach_import(rep["id"], d["import_token"])
        rep = get_report(rep["id"])
    audit("create", "report", rep["id"], {"report_no": rep["report_no"]})
    return jsonify(item=rep)


def _check_edit(r):
    if r["status"] == "final" and get_setting("lock_final_reports", True) and not has_perm("reports.edit_final"):
        return jsonify(error="report_locked"), 403
    return None


@bp.put("/reports/<int:rid>")
@require("reports.edit")
def update_report(rid):
    r = row("SELECT * FROM reports WHERE id=? AND deleted_at IS NULL", (rid,))
    if not r:
        return jsonify(error="not_found"), 404
    bad = _check_edit(r)
    if bad:
        return bad
    d = body()
    # پاراستن لە دەستکاری هاوکات
    if d.get("updated_at") and r["updated_at"] and d["updated_at"] != r["updated_at"] and not d.get("force"):
        return jsonify(error="conflict", updated_at=r["updated_at"]), 409
    try:
        rep, errors, code = save_report(d, existing=r)
    except _Conflict as e:
        return jsonify(error=str(e)), 409
    if errors:
        return jsonify(error="validation", fields=errors), code
    changes = {}
    old = json.loads(r["data"])
    for k, v in rep["data"].items():
        if old.get(k) != v:
            changes[k] = [old.get(k), v]
    for c in BASIC_COLS + ("status", "result", "report_no"):
        if (r[c] or None) != (rep[c] or None):
            changes[c] = [r[c], rep[c]]
    audit("update", "report", rid, {"report_no": rep["report_no"], "changes": changes})
    return jsonify(item=rep)


@bp.post("/reports/<int:rid>/status")
@require("reports.edit")
def set_status(rid):
    r = row("SELECT * FROM reports WHERE id=? AND deleted_at IS NULL", (rid,))
    if not r:
        return jsonify(error="not_found"), 404
    st = body().get("status")
    if st not in STATUSES:
        return jsonify(error="invalid_status"), 400
    if r["status"] == "final" and st != "final" and get_setting("lock_final_reports", True) and not has_perm("reports.edit_final"):
        return jsonify(error="report_locked"), 403
    if st == "final":
        # پێش کۆتاییکردن خانە پێویستەکان دەپشکنرێن
        rep = get_report(rid)
        ttype = load_type(r["test_type_id"])
        _, errors = clean_data([f for f in ttype["fields"] if f["active"]], rep["data"], True)
        if not r["test_date"]:
            errors["test_date"] = "required"
        if errors:
            return jsonify(error="validation", fields=errors), 422
    with transaction() as con:
        con.execute("UPDATE reports SET status=?, updated_at=?, updated_by=? WHERE id=?", (st, now(), current_user()["id"], rid))
    audit("status", "report", rid, {"from": r["status"], "to": st, "report_no": r["report_no"]})
    return jsonify(item=get_report(rid))


LOOKUP_KINDS = HEADER_TEXT_COLS + ("location", "supplier", "technician")
PROJECT_LOOKUP_COLS = ("supervisor_company", "design_office", "supervisor_engineer", "office_engineer")


def _hidden(kind):
    """ئەو بەهایانەی ناچالاک یان سڕاونەتەوە — لە لیستی هەڵبژاردن دەرناکەون
    (بەڵام لە ڕاپۆرتە کۆنەکاندا وەک خۆیان دەمێننەوە)."""
    return {r["value"] for r in rows("SELECT value FROM lookup_values WHERE kind=? AND (active=0 OR deleted_at IS NOT NULL)", (kind,))}


@bp.get("/reports/suggestions")
@require("reports.view", "reports.create")
def suggestions():
    """بەهاکانی لیستی هەڵبژاردن (تاقیگە، بڕگە، کۆمپانیا، نووسینگە، ئەندازیار...).
    سەرچاوە: ڕاپۆرتەکانی پێشوو + پڕۆژەکان + ئەوانەی ڕاستەوخۆ زیادکراون. هی هەمان پڕۆژە لە پێشەوەن."""
    pid = to_int(request.args.get("project_id"))
    out = {}
    for c in LOOKUP_KINDS:
        vals = rows(f"""SELECT TRIM({c}) v, MAX(CASE WHEN project_id=? THEN 1 ELSE 0 END) mine, COUNT(*) n FROM reports
                        WHERE deleted_at IS NULL AND TRIM(COALESCE({c}, '')) != '' GROUP BY TRIM({c})
                        ORDER BY mine DESC, n DESC LIMIT 200""", (pid or 0,))
        mine = [v["v"] for v in vals if v["mine"]]
        rest = [v["v"] for v in vals if not v["mine"]]
        extra = [x["value"] for x in rows("""SELECT value FROM lookup_values WHERE kind=? AND active=1 AND deleted_at IS NULL
                                             ORDER BY (project_id=?) DESC, value""", (c, pid or 0))]
        if c in PROJECT_LOOKUP_COLS:
            extra += [p["v"] for p in rows(f"SELECT DISTINCT TRIM({c}) v FROM projects WHERE deleted_at IS NULL AND TRIM(COALESCE({c}, '')) != ''")]
        hidden = _hidden(c)
        seen = []
        for v in mine + extra + rest:
            if v not in seen and v not in hidden:
                seen.append(v)
        out[c] = seen
    return jsonify(out)


def _upsert_lookup(kind, value, **cols):
    execute("INSERT OR IGNORE INTO lookup_values(kind, value, project_id, created_at) VALUES(?,?,?,?)",
            (kind, value, cols.pop("project_id", None), now()))
    if cols:
        sets = ", ".join(f"{k}=?" for k in cols)
        execute(f"UPDATE lookup_values SET {sets}, updated_at=? WHERE kind=? AND value=?", tuple(cols.values()) + (now(), kind, value))


@bp.post("/reports/suggestions")
@require("reports.create", "reports.edit")
def add_suggestion():
    """زیادکردنی بەهایەکی نوێ بۆ لیست ڕاستەوخۆ لە ناو فۆرمی ڕاپۆرت (ئەگەر سڕابووەوە، دەگەڕێتەوە)."""
    d = body()
    kind, value = d.get("kind"), (d.get("value") or "").strip()[:200]
    if kind not in LOOKUP_KINDS or not value:
        return jsonify(error="validation"), 400
    _upsert_lookup(kind, value, project_id=to_int(d.get("project_id")), active=1, deleted_at=None)
    return jsonify(ok=True, value=value)


# ------------------------------------------------------------------ بەڕێوەبردنی لیستەکان
@bp.get("/lookups")
@require("tags.manage")
def list_lookups():
    """هەموو بەهاکانی هەر لیستێک لەگەڵ ژمارەی بەکارهێنان و دۆخ."""
    out = {}
    for c in LOOKUP_KINDS:
        items = {}
        for r in rows(f"""SELECT TRIM({c}) v, COUNT(*) n, MAX(test_date) last FROM reports
                          WHERE deleted_at IS NULL AND TRIM(COALESCE({c}, '')) != '' GROUP BY TRIM({c})"""):
            items[r["v"]] = {"value": r["v"], "reports_count": r["n"], "last_used": r["last"], "active": 1, "deleted": False, "projects_count": 0}
        if c in PROJECT_LOOKUP_COLS:
            for r in rows(f"SELECT TRIM({c}) v, COUNT(*) n FROM projects WHERE deleted_at IS NULL AND TRIM(COALESCE({c}, '')) != '' GROUP BY TRIM({c})"):
                items.setdefault(r["v"], {"value": r["v"], "reports_count": 0, "last_used": None, "active": 1, "deleted": False})["projects_count"] = r["n"]
        for r in rows("SELECT value, active, deleted_at FROM lookup_values WHERE kind=?", (c,)):
            it = items.setdefault(r["value"], {"value": r["value"], "reports_count": 0, "last_used": None, "projects_count": 0})
            it["active"] = r["active"]
            it["deleted"] = bool(r["deleted_at"])
        out[c] = sorted(items.values(), key=lambda x: (x["deleted"], not x["active"], x["value"].lower()))
    return jsonify(lists=out, kinds=list(LOOKUP_KINDS))


def _lookup_args():
    d = body()
    kind, value = d.get("kind"), (d.get("value") or "").strip()
    if kind not in LOOKUP_KINDS or not value:
        return None, None, d
    return kind, value, d


@bp.post("/lookups")
@require("tags.manage")
def add_lookup():
    kind, value, d = _lookup_args()
    if not kind:
        return jsonify(error="validation"), 400
    _upsert_lookup(kind, value[:200], active=1, deleted_at=None)
    audit("create", "lookup", None, {"kind": kind, "value": value})
    return jsonify(ok=True)


@bp.put("/lookups/status")
@require("tags.manage")
def lookup_status():
    """چالاک / ناچالاک / سڕینەوە / گەڕاندنەوە. ڕاپۆرتە کۆنەکان هەرگیز ناگۆڕدرێن."""
    kind, value, d = _lookup_args()
    if not kind:
        return jsonify(error="validation"), 400
    action = d.get("action")
    if action == "deactivate":
        _upsert_lookup(kind, value, active=0)
    elif action == "activate" or action == "restore":
        _upsert_lookup(kind, value, active=1, deleted_at=None)
    elif action == "delete":
        _upsert_lookup(kind, value, active=0, deleted_at=now())
    else:
        return jsonify(error="validation"), 400
    audit(action, "lookup", None, {"kind": kind, "value": value})
    return jsonify(ok=True)


@bp.post("/lookups/rename")
@require("tags.manage")
def rename_lookup():
    """ڕاستکردنەوەی ناو. apply_to_reports=true ← لە ڕاپۆرت و پڕۆژەکانیشدا دەگۆڕدرێت؛
    ئەگەرنا ڕاپۆرتە کۆنەکان ناوە کۆنەکە دەپارێزن و ناوە کۆنەکە لە لیست لادەبرێت."""
    kind, value, d = _lookup_args()
    new = (d.get("new_value") or "").strip()[:200]
    if not kind or not new:
        return jsonify(error="validation"), 400
    changed = 0
    if d.get("apply_to_reports"):
        with transaction() as con:
            changed = con.execute(f"UPDATE reports SET {kind}=?, updated_at=? WHERE TRIM({kind})=?", (new, now(), value)).rowcount
            if kind in PROJECT_LOOKUP_COLS:
                con.execute(f"UPDATE projects SET {kind}=? WHERE TRIM({kind})=?", (new, value))
            con.execute("DELETE FROM lookup_values WHERE kind=? AND value=?", (kind, value))
    else:
        _upsert_lookup(kind, value, active=0, deleted_at=now())
    _upsert_lookup(kind, new, active=1, deleted_at=None)
    audit("rename", "lookup", None, {"kind": kind, "from": value, "to": new, "reports_changed": changed})
    return jsonify(ok=True, reports_changed=changed)


@bp.get("/reports/element-defaults")
@require("reports.view", "reports.create")
def element_defaults():
    """کۆتا ئەندازیار/کۆمپانیا کە بۆ هەمان بڕگە (لە هەمان پڕۆژە) بەکارهاتووە —
    چونکە هەر بڕگەیەک دەکرێت ئەندازیاری سەرپەرشتیاری خۆی هەبێت."""
    el = (request.args.get("element") or "").strip()
    if not el:
        return jsonify(item=None)
    pid = to_int(request.args.get("project_id"))
    part = to_int(request.args.get("part_id"))
    cols = "supervisor_company, design_office, supervisor_engineer, office_engineer"
    base = f"SELECT {cols} FROM reports WHERE deleted_at IS NULL AND LOWER(TRIM(element))=LOWER(?)"
    r = None
    if pid and part:
        r = row(base + " AND project_id=? AND part_id=? ORDER BY COALESCE(updated_at, created_at) DESC LIMIT 1", (el, pid, part))
    if not r and pid:
        r = row(base + " AND project_id=? ORDER BY COALESCE(updated_at, created_at) DESC LIMIT 1", (el, pid))
    if r:
        r = {k: (v if v not in _hidden(k) else None) for k, v in r.items()}
    if r and not any(r.values()):
        r = None
    return jsonify(item=r)


@bp.get("/reports/by-no")
@require("reports.view")
def report_by_no():
    """دۆزینەوەی ڕاپۆرت بە ژمارە (بۆ لینکی @ لە تێبینییەکان)."""
    no = (request.args.get("no") or "").strip().lstrip("@")
    r = row("SELECT id, report_no, deleted_at FROM reports WHERE report_no=? COLLATE NOCASE", (no,)) or \
        row("SELECT id, report_no, deleted_at FROM reports WHERE report_no=? COLLATE NOCASE", (latin(no),))
    if not r:
        return jsonify(error="not_found"), 404
    return jsonify(item=r)


MENTION_RE = re.compile(r"@([A-Za-z0-9\u0600-\u06FF][\w\-/.]*[A-Za-z0-9\u0600-\u06FF]|[A-Za-z0-9])")


def mentions_in(text):
    return list(dict.fromkeys(MENTION_RE.findall(text or "")))


@bp.post("/reports/<int:rid>/duplicate")
@require("reports.create")
def duplicate_report(rid):
    r = get_report(rid)
    if not r:
        return jsonify(error="not_found"), 404
    d = {k: r[k] for k in BASIC_COLS + ("test_type_id", "project_id")}
    d.update(data=r["data"], status="draft", tag_ids=[t["id"] for t in r["tags"] if not t["deleted_at"]])
    try:
        rep, errors, code = save_report(d)
    except _Conflict as e:
        return jsonify(error=str(e)), 409
    if errors:
        return jsonify(error="validation", fields=errors), code
    audit("duplicate", "report", rep["id"], {"from": r["report_no"], "report_no": rep["report_no"]})
    return jsonify(item=rep)


@bp.delete("/reports/<int:rid>")
@require("reports.delete")
def delete_report(rid):
    r = row("SELECT * FROM reports WHERE id=?", (rid,))
    if not r:
        return jsonify(error="not_found"), 404
    if request.args.get("permanent") == "1":
        if not has_perm("reports.restore") or not r["deleted_at"]:
            return jsonify(error="forbidden"), 403
        paths = current_app.config["PATHS"]
        # پێش سڕینەوەی هەمیشەیی: دڵنیابوون لەوەی ئەم ڕاپۆرتە لە باکئەپێکدا هەیە
        last = bk.last_backup_time(paths)
        if not last or last < (r["deleted_at"] or "") or last < (r["updated_at"] or r["created_at"] or ""):
            try:
                bk.create_backup(paths, kind="pre_delete", note=f"Automatic before permanent delete of {r['report_no']}",
                                 username=current_user()["username"])
            except Exception as e:  # noqa: BLE001
                return jsonify(error="backup_failed", detail=str(e)), 500
        files = rows("SELECT stored_path FROM attachments WHERE report_id=?", (rid,))
        with transaction() as con:
            con.execute("DELETE FROM attachments WHERE report_id=?", (rid,))
            con.execute("DELETE FROM report_tags WHERE report_id=?", (rid,))
            con.execute("DELETE FROM reports WHERE id=?", (rid,))
        for f in files:
            try:
                os.remove(os.path.join(paths.attachments, f["stored_path"]))
            except OSError:
                pass
        audit("purge", "report", rid, {"report_no": r["report_no"]})
        return jsonify(ok=True)
    bad = _check_edit(r)
    if bad:
        return bad
    with transaction() as con:
        con.execute("UPDATE reports SET deleted_at=?, deleted_by=? WHERE id=?", (now(), current_user()["id"], rid))
    audit("delete", "report", rid, {"report_no": r["report_no"]})
    return jsonify(ok=True)


@bp.post("/reports/<int:rid>/restore")
@require("reports.restore")
def restore_report(rid):
    with transaction() as con:
        con.execute("UPDATE reports SET deleted_at=NULL, deleted_by=NULL WHERE id=?", (rid,))
    audit("restore", "report", rid)
    return jsonify(ok=True)


@bp.post("/reports/bulk")
@require("reports.edit")
def bulk():
    """کردارەکان بە کۆمەڵ: زیادکردن/لابردنی تاگ، گۆڕینی دۆخ، سڕینەوە."""
    d = body()
    ids = int_list(d.get("ids"))
    action = d.get("action")
    if not ids:
        return jsonify(error="no_ids"), 400
    tag_ids = int_list(d.get("tag_ids"))
    done = 0
    lock = get_setting("lock_final_reports", True) and not has_perm("reports.edit_final")
    with transaction() as con:
        for rid in ids:
            r = con.execute("SELECT status FROM reports WHERE id=? AND deleted_at IS NULL", (rid,)).fetchone()
            if not r or (lock and r["status"] == "final"):
                continue
            if action == "add_tags":
                for t in tag_ids:
                    con.execute("INSERT OR IGNORE INTO report_tags(report_id, tag_id) VALUES(?,?)", (rid, t))
            elif action == "remove_tags":
                for t in tag_ids:
                    con.execute("DELETE FROM report_tags WHERE report_id=? AND tag_id=?", (rid, t))
            elif action == "status" and d.get("status") in ("draft", "archived"):
                con.execute("UPDATE reports SET status=?, updated_at=? WHERE id=?", (d["status"], now(), rid))
            elif action == "project":
                con.execute("UPDATE reports SET project_id=?, updated_at=? WHERE id=?", (to_int(d.get("project_id")), now(), rid))
            elif action == "delete" and has_perm("reports.delete"):
                con.execute("UPDATE reports SET deleted_at=?, deleted_by=? WHERE id=?", (now(), current_user()["id"], rid))
            else:
                continue
            done += 1
    audit("bulk_" + str(action), "report", None, {"ids": ids, "tag_ids": tag_ids, "done": done})
    return jsonify(ok=True, done=done)


@bp.get("/reports/next-number")
@require("reports.create")
def preview_number():
    """پیشاندانی ژمارەی داهاتوو بەبێ بەکارهێنانی."""
    ttype = load_type(to_int(request.args.get("test_type_id")))
    if not ttype:
        return jsonify(report_no=None)
    con = get_db()
    with _write_lock:
        con.execute("BEGIN")
        try:
            no = _render_report_no(con, ttype, to_int(request.args.get("project_id")), request.args.get("test_date"))
        finally:
            con.rollback()
    return jsonify(report_no=no)


# ------------------------------------------------------------------ attachments
def _store_file(fs, paths):
    ext = os.path.splitext(fs.filename or "")[1].lower()
    if ext in BLOCKED_EXTENSIONS:
        raise ValueError("blocked_extension")
    sub = datetime.now().strftime("%Y/%m")
    folder = os.path.join(paths.attachments, sub)
    os.makedirs(folder, exist_ok=True)
    name = uuid.uuid4().hex + ext
    full = os.path.join(folder, name)
    fs.save(full)
    size = os.path.getsize(full)
    limit = to_int(get_setting("max_upload_mb", 200), 200) * 1024 * 1024
    if size > limit:
        os.remove(full)
        raise ValueError("file_too_large")
    h = hashlib.sha256()
    with open(full, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    mime = fs.mimetype if fs.mimetype and fs.mimetype != "application/octet-stream" else (mimetypes.guess_type(fs.filename or "")[0] or "application/octet-stream")
    return f"{sub}/{name}", size, h.hexdigest(), mime


@bp.post("/reports/<int:rid>/attachments")
@require("attachments.upload")
def upload_attachments(rid):
    r = row("SELECT * FROM reports WHERE id=? AND deleted_at IS NULL", (rid,))
    if not r:
        return jsonify(error="not_found"), 404
    bad = _check_edit(r)
    if bad:
        return bad
    paths = current_app.config["PATHS"]
    files = request.files.getlist("files") or request.files.getlist("file")
    if not files:
        return jsonify(error="no_file"), 400
    captions = request.form.getlist("captions")
    saved, errors = [], []
    for i, fs in enumerate(files):
        try:
            stored, size, digest, mime = _store_file(fs, paths)
        except ValueError as e:
            errors.append({"name": fs.filename, "error": str(e)})
            continue
        with transaction() as con:
            aid = con.execute("""INSERT INTO attachments(report_id, original_name, stored_path, mime, size, sha256, caption, is_source,
                                 uploaded_by, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                              (rid, os.path.basename(fs.filename or "file"), stored, mime, size, digest,
                               captions[i] if i < len(captions) else None, 1 if request.form.get("is_source") == "1" else 0,
                               current_user()["id"], now())).lastrowid
        saved.append(aid)
        audit("upload", "attachment", aid, {"report_id": rid, "name": fs.filename})
    return jsonify(saved=saved, errors=errors, items=get_report(rid)["attachments"])


def _att(aid):
    return row("SELECT a.*, r.status, r.deleted_at r_deleted FROM attachments a JOIN reports r ON r.id=a.report_id WHERE a.id=?", (aid,))


@bp.get("/attachments/<int:aid>/file")
@require("reports.view")
def attachment_file(aid):
    a = _att(aid)
    if not a or a["deleted_at"]:
        return jsonify(error="not_found"), 404
    path = os.path.join(current_app.config["PATHS"].attachments, a["stored_path"])
    if not os.path.exists(path):
        return jsonify(error="file_missing"), 404
    ext = os.path.splitext(a["original_name"])[1].lower()
    inline = request.args.get("download") != "1" and (ext in IMAGE_EXTENSIONS - {".svg"} or ext == ".pdf")
    return safe_send(path, a["original_name"], a["mime"], inline)


def safe_send(path, name, mime, inline):
    """ناردنی فایلی هاوپێچ بە سەلامەتی: جۆری فایل بەپێی پاشگر (نەک ئەوەی وێبگەڕ ناردوویەتی)
    و CSP sandbox بۆ ئەوەی هیچ فایلێک نەتوانێت کۆد لە ناو بەرنامەکەدا جێبەجێ بکات."""
    guessed = mimetypes.guess_type(name or "")[0]
    if inline:
        mime = guessed or "application/octet-stream"
    resp = send_file(path, mimetype=mime or guessed or "application/octet-stream", as_attachment=not inline, download_name=name, max_age=3600)
    if mime != "application/pdf" or not inline:  # پیشاندەری PDF ی وێبگەڕ لەگەڵ sandbox کار ناکات
        resp.headers["Content-Security-Policy"] = "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; sandbox"
    return resp


@bp.put("/attachments/<int:aid>")
@require("attachments.upload")
def update_attachment(aid):
    a = _att(aid)
    if not a:
        return jsonify(error="not_found"), 404
    with transaction() as con:
        con.execute("UPDATE attachments SET caption=? WHERE id=?", (body().get("caption"), aid))
    return jsonify(ok=True)


@bp.delete("/attachments/<int:aid>")
@require("attachments.delete")
def delete_attachment(aid):
    a = _att(aid)
    if not a:
        return jsonify(error="not_found"), 404
    bad = _check_edit(a)
    if bad:
        return bad
    with transaction() as con:
        con.execute("UPDATE attachments SET deleted_at=? WHERE id=?", (now(), aid))
    audit("delete", "attachment", aid, {"report_id": a["report_id"], "name": a["original_name"]})
    return jsonify(ok=True)


# ------------------------------------------------------------------ import from file
def _import_dir(token):
    if not re.match(r"^[a-f0-9]{32}$", token or ""):
        return None
    p = os.path.join(current_app.config["PATHS"].tmp, "import_" + token)
    return p if os.path.isdir(p) else None


@bp.post("/import/parse")
@require("import.use")
def import_parse():
    fs = request.files.get("file")
    ttype = load_type(to_int(request.form.get("test_type_id")), active_fields_only=True)
    if not fs:
        return jsonify(error="no_file"), 400
    if not ttype:
        return jsonify(error="test_type_required"), 400
    ext = os.path.splitext(fs.filename or "")[1].lower()
    if ext in BLOCKED_EXTENSIONS:
        return jsonify(error="blocked_extension"), 400
    token = uuid.uuid4().hex
    folder = os.path.join(current_app.config["PATHS"].tmp, "import_" + token)
    os.makedirs(folder)
    safe = re.sub(r"[^\w.\- ]", "_", os.path.basename(fs.filename or "file"), flags=re.UNICODE)
    path = os.path.join(folder, safe)
    fs.save(path)
    with open(os.path.join(folder, ".name"), "w", encoding="utf-8") as f:
        f.write(os.path.basename(fs.filename or safe))
    try:
        res = extract.parse_file(path, fs.filename or safe, ttype["fields"])
    except ValueError as e:
        return jsonify(error=str(e), token=token), 400
    except Exception as e:  # noqa: BLE001
        res = {"mode": "attach_only", "records": [], "warning": str(e)}
    # پڕۆژە بە ناو
    projects = rows("SELECT id, name, code FROM projects WHERE deleted_at IS NULL")
    for rec in res.get("records", []):
        pn = (rec["basics"].pop("project", None) or "").strip()
        if pn:
            for p in projects:
                if extract.norm(p["name"]) == extract.norm(pn) or (p["code"] and extract.norm(p["code"]) == extract.norm(pn)):
                    rec["basics"]["project_id"] = p["id"]
                    break
            else:
                rec["basics"]["project_name_unmatched"] = pn
        part = (rec["basics"].pop("part", None) or "").strip()
        if part and rec["basics"].get("project_id"):
            for pp in rows("SELECT id, name FROM project_parts WHERE project_id=? AND deleted_at IS NULL", (rec["basics"]["project_id"],)):
                if extract.norm(pp["name"]) == extract.norm(part):
                    rec["basics"]["part_id"] = pp["id"]
                    break
    res["token"] = token
    res["filename"] = fs.filename
    res["is_image"] = ext in IMAGE_EXTENSIONS
    return jsonify(res)


def _attach_import(rid, token):
    folder = _import_dir(token)
    if not folder:
        return
    paths = current_app.config["PATHS"]
    name_file = os.path.join(folder, ".name")
    original = open(name_file, encoding="utf-8").read() if os.path.exists(name_file) else None
    for fn in os.listdir(folder):
        if fn == ".name":
            continue
        src = os.path.join(folder, fn)
        ext = os.path.splitext(fn)[1].lower()
        sub = datetime.now().strftime("%Y/%m")
        os.makedirs(os.path.join(paths.attachments, sub), exist_ok=True)
        stored = f"{sub}/{uuid.uuid4().hex}{ext}"
        shutil.copy2(src, os.path.join(paths.attachments, stored))
        h = hashlib.sha256(open(src, "rb").read()).hexdigest()
        with transaction() as con:
            con.execute("""INSERT INTO attachments(report_id, original_name, stored_path, mime, size, sha256, caption, is_source,
                           uploaded_by, created_at) VALUES(?,?,?,?,?,?,?,1,?,?)""",
                        (rid, original or fn, stored, mimetypes.guess_type(fn)[0] or "application/octet-stream",
                         os.path.getsize(src), h, None, current_user()["id"], now()))


@bp.post("/import/commit")
@require("import.use", "reports.create")
def import_commit():
    """دروستکردنی چەند ڕاپۆرتێک پێکەوە لە فایلێکی Excel/CSV."""
    d = body()
    recs = d.get("records") or []
    created, failed = [], []
    for i, rec in enumerate(recs):
        payload = dict(rec.get("basics") or {})
        payload.update(test_type_id=d.get("test_type_id"), data=rec.get("values") or {}, status=d.get("status") or "draft",
                       tag_ids=d.get("tag_ids") or [])
        if d.get("project_id") and not payload.get("project_id"):
            payload["project_id"] = d["project_id"]
        try:
            rep, errors, _ = save_report(payload)
        except _Conflict as e:
            failed.append({"index": i, "errors": {"report_no": str(e)}})
            continue
        if errors:
            failed.append({"index": i, "errors": errors})
            continue
        if d.get("attach_source", True) and d.get("token"):
            _attach_import(rep["id"], d["token"])
        created.append({"id": rep["id"], "report_no": rep["report_no"]})
    audit("import", "report", None, {"created": len(created), "failed": len(failed)})
    return jsonify(created=created, failed=failed)


# ------------------------------------------------------------------ export
def _label(o, lang):
    return o.get(f"label_{lang}") or o.get("label_en") or o.get("label_ku") or o.get("label_ar") or o.get("key")


def _tname(o, lang, prefix="name"):
    return o.get(f"{prefix}_{lang}") or o.get(f"{prefix}_en") or o.get(f"{prefix}_ku") or o.get(f"{prefix}_ar") or ""


HEAD = {
    "en": ["Report No", "Test Type", "Laboratory", "Project", "Tower / Section", "Supervising Company", "Engineering Office",
           "Supervising Engineer", "Office Engineer", "Title", "Test Date", "Sample Date", "Sample No", "Location", "Element", "Supplier",
           "Technician", "Status", "Result", "Tags", "Notes", "Created By", "Created At", "Updated At", "Attachments"],
    "ku": ["ژمارەی ڕاپۆرت", "جۆری فەحس", "تاقیگە", "پڕۆژە", "تاوەر / بەش", "کۆمپانیای سەرپەرشتیار", "نووسینگەی ئەندازیاری",
           "ئەندازیاری سەرپەرشتیار", "ئەندازیاری نووسینگە", "ناونیشان", "بەرواری فەحس", "بەرواری نموونە", "ژمارەی نموونە", "شوێن", "بڕگەی کۆنکرێتی / ئەندام",
           "دابینکەر", "تەکنیکار", "دۆخ", "ئەنجام", "تاگەکان", "تێبینی", "دروستکەر", "کاتی دروستکردن", "کاتی نوێکردنەوە", "هاوپێچ"],
    "ar": ["رقم التقرير", "نوع الفحص", "المختبر", "المشروع", "البرج / القسم", "الشركة المشرفة", "المكتب الهندسي",
           "المهندس المشرف", "مهندس المكتب", "العنوان", "تاريخ الفحص", "تاريخ النموذج", "رقم النموذج", "الموقع", "العنصر", "المورد",
           "الفني", "الحالة", "النتيجة", "الوسوم", "ملاحظات", "أنشئ بواسطة", "تاريخ الإنشاء", "تاريخ التحديث", "المرفقات"],
}
WORDS = {
    "en": {"draft": "Draft", "final": "Final", "archived": "Archived", "pass": "Pass", "fail": "Fail", "pending": "Pending", "na": "N/A"},
    "ku": {"draft": "ڕەشنووس", "final": "کۆتایی", "archived": "ئەرشیف", "pass": "سەرکەوتوو", "fail": "شکستخواردوو", "pending": "چاوەڕوان", "na": "نەگونجاو"},
    "ar": {"draft": "مسودة", "final": "نهائي", "archived": "مؤرشف", "pass": "ناجح", "fail": "راسب", "pending": "قيد الانتظار", "na": "غير منطبق"},
}


def _val(v):
    if isinstance(v, bool):
        return "✓" if v else ""
    if isinstance(v, list):
        return ", ".join(map(str, v))
    return v


def build_workbook(reports, lang):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    rtl = lang in ("ku", "ar")
    fill, font = PatternFill("solid", fgColor="1E3A8A"), Font(bold=True, color="FFFFFF")
    w = WORDS.get(lang, WORDS["en"])

    date_re = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    stamp_re = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?$")

    def style(ws, ncols):
        ws.sheet_view.rightToLeft = rtl
        for c in ws[1]:
            c.fill, c.font, c.alignment = fill, font, Alignment(horizontal="center", vertical="center", wrap_text=True)
        # بەروارەکان وەک بەرواری ڕاستەقینەی Excel بە شێوەی dd/mm/yyyy (بۆ ڕیزبەندی و فلتەر لە Excel)
        for row_ in ws.iter_rows(min_row=2):
            for c in row_:
                v = c.value
                if isinstance(v, str):
                    if date_re.match(v):
                        try:
                            c.value = datetime.strptime(v, "%Y-%m-%d").date()
                            c.number_format = "dd/mm/yyyy"
                        except ValueError:
                            pass
                    elif stamp_re.match(v):
                        try:
                            c.value = datetime.fromisoformat(v.replace("T", " "))
                            c.number_format = "dd/mm/yyyy hh:mm"
                        except ValueError:
                            pass
        ws.freeze_panes = "B2"
        for i in range(1, ncols + 1):
            ws.column_dimensions[get_column_letter(i)].width = 18
        ws.auto_filter.ref = ws.dimensions

    ws = wb.active
    ws.title = {"ku": "ڕاپۆرتەکان", "ar": "التقارير"}.get(lang, "Reports")
    ws.append(HEAD.get(lang, HEAD["en"]))
    for r in reports:
        ws.append([r["report_no"], _tname(r, lang, "type_name"), r.get("lab_name"), r.get("project_name"), r.get("part_name"),
                   r.get("supervisor_company"), r.get("design_office"), r.get("supervisor_engineer"), r.get("office_engineer"), r.get("title"), r.get("test_date"),
                   r.get("sample_date"), r.get("sample_no"), r.get("location"), r.get("element"), r.get("supplier"), r.get("technician"),
                   w.get(r["status"], r["status"]), w.get(r["result"], r["result"]),
                   ", ".join(_tname(t, lang) for t in r.get("tags", [])), r.get("notes"),
                   r.get("created_by_name") or r.get("created_by_username"), r.get("created_at"), r.get("updated_at"),
                   r.get("attachments_count")])
    style(ws, len(HEAD["en"]))

    by_type = {}
    for r in reports:
        by_type.setdefault(r["test_type_id"], []).append(r)
    used_names = {ws.title}
    for tid, reps in by_type.items():
        fields = []
        seen = set()
        for r in reps:
            for f in json.loads(row("SELECT field_snapshot FROM reports WHERE id=?", (r["id"],))["field_snapshot"]):
                if f["key"] not in seen:
                    seen.add(f["key"])
                    fields.append(f)
        simple = [f for f in fields if f["type"] != "table"]
        tables = [f for f in fields if f["type"] == "table"]
        name = re.sub(r"[\[\]\*\?/\\:]", "", reps[0]["type_code"].split("~")[0])[:28] or f"T{tid}"
        while name in used_names:
            name = name[:25] + "_" + str(len(used_names))
        used_names.add(name)
        s = wb.create_sheet(name)
        s.append([HEAD.get(lang, HEAD["en"])[0], HEAD.get(lang, HEAD["en"])[10], HEAD.get(lang, HEAD["en"])[3],
                  HEAD.get(lang, HEAD["en"])[18]] + [_label(f, lang) + (f" ({f['unit']})" if f.get("unit") else "") for f in simple])
        for r in reps:
            s.append([r["report_no"], r.get("test_date"), r.get("project_name"), w.get(r["result"], r["result"])] +
                     [_val(r["data"].get(f["key"])) for f in simple])
        style(s, 4 + len(simple))
        for tf in tables:
            cols = tf.get("options", {}).get("columns", [])
            tn = (name + "-" + tf["key"])[:31]
            while tn in used_names:
                tn = tn[:27] + "_" + str(len(used_names))
            used_names.add(tn)
            ts = wb.create_sheet(tn)
            ts.append([HEAD.get(lang, HEAD["en"])[0], "#"] + [_label(c, lang) + (f" ({c['unit']})" if c.get("unit") else "") for c in cols])
            for r in reps:
                for i, rr in enumerate(r["data"].get(tf["key"]) or [], 1):
                    ts.append([r["report_no"], i] + [_val(rr.get(c["key"])) for c in cols])
            style(ts, 2 + len(cols))
    return wb


@bp.get("/reports/export.xlsx")
@require("reports.export")
def export_reports():
    a = request.args
    w, params = _filters(a)
    ids = int_list(a.get("ids"))
    if ids:
        w += f" AND r.id IN ({','.join('?' * len(ids))})"
        params += ids
    items = rows(_base_select() + f" WHERE {w} ORDER BY r.test_date DESC, r.id DESC", params)
    tags = _tags_for([r["id"] for r in items])
    for r in items:
        _report_out(r)
        r["tags"] = tags.get(r["id"], [])
    wb = build_workbook(items, a.get("lang", "en"))
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    audit("export", "report", None, {"count": len(items)})
    return send_file(buf, as_attachment=True, download_name=f"reports_{datetime.now():%Y%m%d_%H%M}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
