"""
API: کەیسەکانی ڕشتنی کۆنکریت — بەشی «هەڵواسراوەکان».

ڕێڕەوی کار (قۆناغەکان خۆکار لە ئەنجامی ڕاپۆرتە بەستراوەکانەوە دیاری دەکرێن):

    ڕشتن ──► چاوەڕوانی موکەعەب (دوای POUR_CUBE_DUE_DAYS ڕۆژ، بیرخستنەوە دوای POUR_REMIND_DAYS)
              │ سەرکەوتوو ─────────────────────────────► ئامادەی داخستن
              │ شکستخواردوو
              ▼
           چاوەڕوانی کۆر
              │ سەرکەوتوو ─────────────────────────────► ئامادەی داخستن
              │ شکستخواردوو
              ▼
           چاوەڕوانی ڕای دیزاینەر ──(ڕا تۆمار کرا)──────► ئامادەی داخستن ──► داخراو
"""
import hashlib
import json
import mimetypes
import os
import uuid
from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, request, send_file, current_app

from . import body, to_int, to_float
from ..auth import require, current_user, audit, has_perm
from ..config import BLOCKED_EXTENSIONS
from ..dates import parse_date, try_parse_date
from ..digits import latin
from ..db import rows, row, scalar, now, transaction, next_counter, get_setting
from .. import criteria as criteria_mod

bp = Blueprint("cases", __name__, url_prefix="/api")

STAGES = ("awaiting_cube", "awaiting_core", "awaiting_designer", "ready_to_close", "closed")
DECISIONS = ("accepted", "accepted_conditions", "strengthening", "demolish", "further_tests")


def _codes(setting, default):
    v = get_setting(setting, default)
    return [x.strip().upper() for x in (v if isinstance(v, list) else str(v).split(",")) if str(x).strip()]


def _linked(case_ids):
    if not case_ids:
        return {}
    q = f"""SELECT r.id, r.case_id, r.report_no, r.test_date, r.status, r.result, r.created_at, t.code type_code,
                   json_extract(r.data, '$.is_early') is_early, json_extract(r.data, '$.early_pct') early_pct,
                   json_extract(r.data, '$.cube_age') cube_age,
                   t.name_ku type_name_ku, t.name_en type_name_en, t.name_ar type_name_ar, t.color type_color
            FROM reports r JOIN test_types t ON t.id=r.test_type_id
            WHERE r.deleted_at IS NULL AND r.case_id IN ({','.join('?' * len(case_ids))})
            ORDER BY COALESCE(r.test_date, r.created_at), r.id"""
    out = {}
    for r in rows(q, case_ids):
        out.setdefault(r["case_id"], []).append(r)
    return out


def evaluate(c, reports, crit):
    """قۆناغ و ڕۆژە گرنگەکانی کەیسێک حیساب دەکات."""
    cube_codes = _codes("case_cube_codes", ["CUBE"])
    core_codes = _codes("case_core_codes", ["CORE"])
    code = lambda r: (r["type_code"] or "").split("~")[0].upper()  # noqa: E731
    all_cubes = [r for r in reports if code(r) in cube_codes]
    early = [r for r in all_cubes if r.get("is_early") == 1]
    cubes = [r for r in all_cubes if r.get("is_early") != 1]  # کیوبی زوو بڕیار لەسەر قۆناغ نادات
    early_min = crit.get("CUBE_EARLY_MIN_PCT") or 65
    early_low = [r for r in early if r.get("early_pct") is not None and r["early_pct"] < early_min]
    cores = [r for r in reports if code(r) in core_codes]
    pour = datetime.fromisoformat(c["pour_date"]).date()
    due = pour + timedelta(days=int(crit.get("POUR_CUBE_DUE_DAYS") or 28))
    remind = pour + timedelta(days=int(crit.get("POUR_REMIND_DAYS") or 30))
    today = date.today()

    # بڕیار لەسەر «هەموو» ڕاپۆرتەکانە نەک تەنها دوایینیان:
    #   هەر موکەعەبێک دەرنەچوو ← داوای کۆر ؛ هەر کۆرێک دەرنەچوو ← داوای ڕای دیزاینەر
    #   (ڕاپۆرتێکی سەرکەوتووی دواتر شکستێکی پێشوو ناشارێتەوە)
    def summary(rs):
        decided = [r for r in rs if r["result"] in ("pass", "fail")]
        pending = [r for r in rs if r["result"] not in ("pass", "fail")]
        failed = any(r["result"] == "fail" for r in decided)
        if failed:
            res = "fail"
        elif decided and not pending:
            res = "pass"
        elif rs:
            res = "pending"
        else:
            res = None
        return res, decided, pending, failed

    cube_res, cube_dec, cube_pend, cube_failed = summary(cubes)
    core_res, core_dec, core_pend, core_failed = summary(cores)

    if c["closed_at"]:
        stage = "closed"
    elif core_failed:
        stage = "ready_to_close" if c["designer_decision"] else "awaiting_designer"
    elif cube_failed:
        stage = "ready_to_close" if core_res == "pass" else "awaiting_core"
    elif cube_res == "pass":
        stage = "ready_to_close"
    else:
        stage = "awaiting_cube"

    alert = None
    if stage == "awaiting_cube" and early_low:
        alert = "early_low"
    elif stage == "awaiting_cube":
        if today > remind:
            alert = "overdue"
        elif today >= due:
            alert = "due"
        elif (due - today).days <= 2:
            alert = "soon"
    elif stage in ("awaiting_core", "awaiting_designer", "ready_to_close"):
        alert = "action"
    final = None
    if stage == "closed":
        if core_failed and c["designer_decision"]:
            final = "designer_" + c["designer_decision"]
        elif cube_failed and core_res == "pass":
            final = "pass_by_core"
        elif cube_res == "pass":
            final = "pass"
        elif c["designer_decision"]:
            final = "designer_" + c["designer_decision"]
    return {
        "stage": stage, "alert": alert, "due_date": due.isoformat(), "remind_date": remind.isoformat(),
        "age_days": (today - pour).days, "days_to_due": (due - today).days, "days_overdue": max(0, (today - remind).days),
        "cube_result": cube_res, "core_result": core_res,
        "cube_fail_count": sum(1 for r in cube_dec if r["result"] == "fail"),
        "core_fail_count": sum(1 for r in core_dec if r["result"] == "fail"),
        "final": final,
        "early_pct": early[-1]["early_pct"] if early else None,
        "early_low": bool(early_low),
    }


def _enrich(items):
    crit = criteria_mod.current()
    linked = _linked([c["id"] for c in items])
    for c in items:
        c["reports"] = linked.get(c["id"], [])
        c.update(evaluate(c, c["reports"], crit))
    return items


def _base():
    return """SELECT c.*, p.name project_name, p.code project_code, pp.name part_name FROM cases c
              LEFT JOIN projects p ON p.id=c.project_id LEFT JOIN project_parts pp ON pp.id=c.part_id WHERE c.deleted_at IS NULL"""


def auto_case_for_failed(con, type_code, data, info, report_id, report_no):
    """
    ڕاپۆرتێکی دەرنەچوو کە بە هیچ کەیسێکەوە نەبەستراوە ← خۆکار کەیسێک لە «هەڵواسراوەکان» دروست دەکرێت:
      موکەعەبی دەرنەچوو (نەک کیوبی زوو) ← داوای کۆر
      کۆری دەرنەچوو ← داوای بڕیاری کۆتایی دیزاینەر
    info: test_date, project_id, part_id, element, location, supplier
    """
    if not get_setting("auto_case_on_fail", True):
        return None
    code = (type_code or "").split("~")[0].upper()
    is_cube = code in _codes("case_cube_codes", ["CUBE"])
    is_core = code in _codes("case_core_codes", ["CORE"])
    if not (is_cube or is_core) or (is_cube and data.get("is_early") == 1):
        return None
    test_date = try_parse_date(info.get("test_date")) or date.today().isoformat()
    pour = try_parse_date(data.get("casting_date"))
    if not pour and is_cube and isinstance(data.get("cube_age"), (int, float)):
        pour = (date.fromisoformat(test_date) - timedelta(days=int(data["cube_age"]))).isoformat()
    pour = pour or test_date
    year = pour[:4]
    seq = next_counter(con, f"case:{year}")
    no = f"POUR-{year}-{seq:04d}"
    while con.execute("SELECT 1 FROM cases WHERE case_no=?", (no,)).fetchone():
        seq = next_counter(con, f"case:{year}")
        no = f"POUR-{year}-{seq:04d}"
    u = current_user()
    spec = data.get("spec_strength") if isinstance(data.get("spec_strength"), (int, float)) else None
    cid = con.execute("""INSERT INTO cases(case_no, project_id, pour_date, element, location, spec_strength, supplier, cube_id,
                         notes, part_id, created_by, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (no, info.get("project_id"), pour, info.get("element") or data.get("structural_member"), info.get("location"),
                       spec, info.get("supplier"), data.get("cube_id"),
                       f"Auto: {report_no}", info.get("part_id") if info.get("project_id") else None,
                       u["id"] if u else None, now(), now())).lastrowid
    con.execute("UPDATE reports SET case_id=? WHERE id=?", (cid, report_id))
    _event(con, cid, "auto_created", {"report_no": report_no, "request": "core" if is_cube else "designer"})
    _event(con, cid, "report_linked", {"report_id": report_id, "report_no": report_no, "type": code})
    return {"id": cid, "case_no": no, "request": "core" if is_cube else "designer"}


def _event(con, cid, event, details=None):
    u = current_user()
    con.execute("INSERT INTO case_events(case_id, event, details, username, created_at) VALUES(?,?,?,?,?)",
                (cid, event, json.dumps(details, ensure_ascii=False) if details is not None else None, u["username"] if u else None, now()))


@bp.get("/cases")
@require("cases.view")
def list_cases():
    a = request.args
    q, params = _base(), []
    if a.get("project_id"):
        q += " AND c.project_id=?"
        params.append(to_int(a["project_id"]))
    if a.get("q"):
        q += " AND (c.case_no LIKE ? OR c.element LIKE ? OR c.location LIKE ? OR c.cube_id LIKE ? OR c.notes LIKE ? OR p.name LIKE ?)"
        params += [f"%{a['q']}%"] * 6
    if a.get("date_from"):
        q += " AND c.pour_date >= ?"
        params.append((try_parse_date(a["date_from"]) or a["date_from"]))
    if a.get("date_to"):
        q += " AND c.pour_date <= ?"
        params.append((try_parse_date(a["date_to"]) or a["date_to"]))
    items = _enrich(rows(q + " ORDER BY c.pour_date DESC, c.id DESC", params))
    counts = {s: 0 for s in STAGES}
    counts["open"] = counts["overdue"] = 0
    for c in items:
        counts[c["stage"]] += 1
        if c["stage"] != "closed":
            counts["open"] += 1
        if c["alert"] == "overdue":
            counts["overdue"] += 1
    stage = a.get("stage")
    if stage == "open":
        items = [c for c in items if c["stage"] != "closed"]
    elif stage == "overdue":
        items = [c for c in items if c["alert"] == "overdue"]
    elif stage in STAGES:
        items = [c for c in items if c["stage"] == stage]
    # ڕیزبەندی: دواکەوتوو، پێویستی بە کار، ئەوانی تر
    order = {"overdue": 0, "early_low": 1, "due": 2, "action": 3, "soon": 4, None: 5}
    items.sort(key=lambda c: (c["stage"] == "closed", order.get(c["alert"], 4), c["due_date"]))
    return jsonify(items=items, counts=counts)


@bp.get("/cases/alerts")
@require("cases.view")
def alerts():
    """بۆ داشبۆرد، لیستی لاتەنیشت و پەنجەرەی بیرخستنەوە."""
    items = _enrich(rows(_base() + " AND c.closed_at IS NULL ORDER BY c.pour_date"))
    pick = lambda c: {k: c[k] for k in ("id", "case_no", "pour_date", "element", "location", "project_name", "part_name", "stage", "alert",  # noqa
                                         "due_date", "remind_date", "days_overdue", "days_to_due", "age_days")}
    overdue = [pick(c) for c in items if c["alert"] == "overdue"]
    due = [pick(c) for c in items if c["alert"] in ("due", "soon")]
    early_low = [pick(c) for c in items if c["alert"] == "early_low"]
    action = [pick(c) for c in items if c["alert"] == "action"]
    return jsonify(overdue=overdue, due=due, action=action, early_low=early_low, open=len(items),
                   badge=len(overdue) + len(action) + len(early_low) + sum(1 for c in items if c["alert"] == "due"))


def _get(cid):
    c = row(_base() + " AND c.id=?", (cid,))
    if not c:
        return None
    _enrich([c])
    c["events"] = rows("SELECT * FROM case_events WHERE case_id=? ORDER BY id DESC", (cid,))
    c["files"] = rows("SELECT * FROM case_files WHERE case_id=? AND deleted_at IS NULL ORDER BY id", (cid,))
    return c


@bp.get("/cases/<int:cid>")
@require("cases.view")
def get_case(cid):
    c = _get(cid)
    if not c:
        return jsonify(error="not_found"), 404
    return jsonify(item=c)


def _values(d):
    return (to_int(d.get("project_id")), d.get("pour_date"), (d.get("element") or "").strip() or None,
            (d.get("location") or "").strip() or None, to_float(d.get("spec_strength")), to_float(d.get("volume")),
            (d.get("supplier") or "").strip() or None, latin((d.get("cube_id") or "").strip()) or None, d.get("notes"),
            to_int(d.get("part_id")) if d.get("project_id") else None)


def _valid_date(d):
    """بەرواری ڕشتن: dd/mm/yyyy یان yyyy-mm-dd ← yyyy-mm-dd لە ناو d دا. False ئەگەر هەڵە/بەتاڵ بێت."""
    try:
        d["pour_date"] = parse_date(d.get("pour_date"))
    except ValueError:
        return False
    return bool(d["pour_date"])


@bp.post("/cases")
@require("cases.manage")
def create_case():
    d = body()
    if not _valid_date(d):
        return jsonify(error="validation", fields={"pour_date": "required"}), 422
    year = d["pour_date"][:4]
    with transaction() as con:
        seq = next_counter(con, f"case:{year}")
        no = f"POUR-{year}-{seq:04d}"
        while con.execute("SELECT 1 FROM cases WHERE case_no=?", (no,)).fetchone():
            seq = next_counter(con, f"case:{year}")
            no = f"POUR-{year}-{seq:04d}"
        cid = con.execute("""INSERT INTO cases(case_no, project_id, pour_date, element, location, spec_strength, volume, supplier,
                             cube_id, notes, part_id, created_by, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (no,) + _values(d) + (current_user()["id"], now(), now())).lastrowid
        _event(con, cid, "created", {"pour_date": d["pour_date"]})
    audit("create", "case", cid, {"case_no": no})
    return jsonify(item=_get(cid))


@bp.put("/cases/<int:cid>")
@require("cases.manage")
def update_case(cid):
    c = row("SELECT * FROM cases WHERE id=? AND deleted_at IS NULL", (cid,))
    if not c:
        return jsonify(error="not_found"), 404
    d = body()
    if not _valid_date(d):
        return jsonify(error="validation", fields={"pour_date": "required"}), 422
    with transaction() as con:
        con.execute("""UPDATE cases SET project_id=?, pour_date=?, element=?, location=?, spec_strength=?, volume=?, supplier=?,
                       cube_id=?, notes=?, part_id=?, updated_at=? WHERE id=?""", _values(d) + (now(), cid))
        _event(con, cid, "updated")
    audit("update", "case", cid, d)
    return jsonify(item=_get(cid))


@bp.delete("/cases/<int:cid>")
@require("cases.manage")
def delete_case(cid):
    with transaction() as con:
        con.execute("UPDATE cases SET deleted_at=? WHERE id=?", (now(), cid))
        con.execute("UPDATE reports SET case_id=NULL WHERE case_id=?", (cid,))
    audit("delete", "case", cid)
    return jsonify(ok=True)


@bp.post("/cases/<int:cid>/link")
@require("cases.manage")
def link_report(cid):
    """بەستنەوەی ڕاپۆرتێکی هەبوو (موکەعەب/کۆر) بەم کەیسە — یان لابردنی بەستنەوە."""
    d = body()
    rid = to_int(d.get("report_id"))
    if not row("SELECT id FROM cases WHERE id=? AND deleted_at IS NULL", (cid,)) or not rid:
        return jsonify(error="not_found"), 404
    r = row("SELECT id, report_no FROM reports WHERE id=? AND deleted_at IS NULL", (rid,))
    if not r:
        return jsonify(error="not_found"), 404
    unlink = bool(d.get("unlink"))
    with transaction() as con:
        con.execute("UPDATE reports SET case_id=? WHERE id=?", (None if unlink else cid, rid))
        _event(con, cid, "report_unlinked" if unlink else "report_linked", {"report_id": rid, "report_no": r["report_no"]})
    audit("unlink" if unlink else "link", "case", cid, {"report_id": rid})
    return jsonify(item=_get(cid))


@bp.post("/cases/<int:cid>/designer")
@require("cases.manage")
def designer(cid):
    d = body()
    if d.get("decision") not in DECISIONS:
        return jsonify(error="validation", fields={"decision": "required"}), 422
    with transaction() as con:
        con.execute("""UPDATE cases SET designer_name=?, designer_date=?, designer_decision=?, designer_opinion=?, updated_at=?
                       WHERE id=?""", (d.get("name"), try_parse_date(d.get("date")) or date.today().isoformat(), d["decision"],
                                       d.get("opinion"), now(), cid))
        _event(con, cid, "designer_opinion", {"decision": d["decision"], "name": d.get("name")})
    audit("designer", "case", cid, d)
    return jsonify(item=_get(cid))


@bp.post("/cases/<int:cid>/close")
@require("cases.close")
def close_case(cid):
    c = _get(cid)
    if not c:
        return jsonify(error="not_found"), 404
    d = body()
    if c["stage"] != "ready_to_close" and not d.get("force"):
        return jsonify(error="case_not_ready", stage=c["stage"]), 400
    with transaction() as con:
        con.execute("UPDATE cases SET closed_at=?, closed_by=?, closure_note=?, updated_at=? WHERE id=?",
                    (now(), current_user()["username"], d.get("note"), now(), cid))
        _event(con, cid, "closed", {"note": d.get("note"), "forced": bool(d.get("force"))})
    audit("close", "case", cid, {"forced": bool(d.get("force"))})
    return jsonify(item=_get(cid))


@bp.post("/cases/<int:cid>/reopen")
@require("cases.close")
def reopen_case(cid):
    with transaction() as con:
        con.execute("UPDATE cases SET closed_at=NULL, closed_by=NULL, updated_at=? WHERE id=?", (now(), cid))
        _event(con, cid, "reopened")
    audit("reopen", "case", cid)
    return jsonify(item=_get(cid))


@bp.post("/cases/<int:cid>/note")
@require("cases.manage")
def add_note(cid):
    txt = (body().get("text") or "").strip()
    if not txt:
        return jsonify(error="invalid_input"), 400
    with transaction() as con:
        _event(con, cid, "note", {"text": txt})
    return jsonify(item=_get(cid))


@bp.post("/cases/<int:cid>/files")
@require("cases.manage")
def upload_files(cid):
    if not row("SELECT id FROM cases WHERE id=?", (cid,)):
        return jsonify(error="not_found"), 404
    paths = current_app.config["PATHS"]
    saved, errors = [], []
    for fs in request.files.getlist("files"):
        ext = os.path.splitext(fs.filename or "")[1].lower()
        if ext in BLOCKED_EXTENSIONS:
            errors.append({"name": fs.filename, "error": "blocked_extension"})
            continue
        sub = "cases/" + datetime.now().strftime("%Y/%m")
        os.makedirs(os.path.join(paths.attachments, sub), exist_ok=True)
        stored = f"{sub}/{uuid.uuid4().hex}{ext}"
        full = os.path.join(paths.attachments, stored)
        fs.save(full)
        digest = hashlib.sha256(open(full, "rb").read()).hexdigest()
        with transaction() as con:
            fid = con.execute("""INSERT INTO case_files(case_id, original_name, stored_path, mime, size, sha256, caption, uploaded_by,
                                 created_at) VALUES(?,?,?,?,?,?,?,?,?)""",
                              (cid, os.path.basename(fs.filename or "file"), stored,
                               mimetypes.guess_type(fs.filename or "")[0] or "application/octet-stream",
                               os.path.getsize(full), digest, request.form.get("caption"), current_user()["id"], now())).lastrowid
            _event(con, cid, "file", {"name": fs.filename})
        saved.append(fid)
    return jsonify(saved=saved, errors=errors, item=_get(cid))


@bp.get("/case-files/<int:fid>")
@require("cases.view")
def case_file(fid):
    f = row("SELECT * FROM case_files WHERE id=? AND deleted_at IS NULL", (fid,))
    if not f:
        return jsonify(error="not_found"), 404
    path = os.path.join(current_app.config["PATHS"].attachments, f["stored_path"])
    inline = request.args.get("download") != "1" and (f["mime"] or "").startswith(("image/", "application/pdf"))
    from .reports import safe_send
    return safe_send(path, f["original_name"], f["mime"], inline)


@bp.delete("/case-files/<int:fid>")
@require("cases.manage")
def delete_case_file(fid):
    with transaction() as con:
        con.execute("UPDATE case_files SET deleted_at=? WHERE id=?", (now(), fid))
    return jsonify(ok=True)


# ================================================================== criteria (ستانداردەکان)
@bp.get("/criteria")
@require("reports.view", "criteria.manage")
def list_criteria():
    return jsonify(items=rows("SELECT * FROM criteria ORDER BY sort_order, key"))


@bp.put("/criteria/<key>")
@require("criteria.manage")
def update_criterion(key):
    c = row("SELECT * FROM criteria WHERE key=?", (key,))
    if not c:
        return jsonify(error="not_found"), 404
    d = body()
    val = to_float(d.get("value")) if not d.get("reset") else c["default_value"]
    if val is None:
        return jsonify(error="invalid_input"), 400
    with transaction() as con:
        con.execute("UPDATE criteria SET value=?, updated_at=?, updated_by=? WHERE key=?",
                    (val, now(), current_user()["username"], key))
    audit("update", "criteria", None, {"key": key, "from": c["value"], "to": val})
    return jsonify(item=row("SELECT * FROM criteria WHERE key=?", (key,)))
