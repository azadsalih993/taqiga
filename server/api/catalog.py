"""
API: پڕۆژەکان، تاگەکان، جۆرەکانی فەحس و خانەکانیان.
"""
import io
import json
import re

from flask import Blueprint, jsonify, request, send_file

from . import body, to_int, to_float
from ..auth import require, login_required, audit, has_perm
from ..dates import try_parse_date
from ..db import rows, row, scalar, execute, now, transaction
from ..formula import validate as validate_formula
from .. import criteria as criteria_mod
from ..criteria import KEY_RE as CRIT_KEY_RE
from ..seed import insert_test_type

bp = Blueprint("catalog", __name__, url_prefix="/api")

FIELD_TYPES = ("text", "textarea", "number", "date", "select", "multiselect", "checkbox", "formula", "table")
COLUMN_TYPES = ("text", "number", "select", "date", "formula", "checkbox")
KEY_RE = re.compile(r"^[a-z_][a-z0-9_]{0,40}$")
RESERVED = {"if", "sqrt", "abs", "round", "min", "max", "avg", "sum", "count", "pow", "log", "log10", "pi",
            "ceil", "floor", "stdev", "id", "report_no", "title", "notes", "status", "result"}


# ================================================================== projects
PROJECT_COLS = ("code", "name", "contractor", "location", "start_date", "end_date", "notes", "active",
                "supervisor_company", "design_office", "supervisor_engineer", "office_engineer")
PART_KINDS = ("tower", "branch", "other")


def _parts_for(pids, include_deleted=False):
    out = {}
    if not pids:
        return out
    q = ",".join("?" * len(pids))
    for p in rows(f"""SELECT pp.*, (SELECT COUNT(*) FROM reports r WHERE r.part_id=pp.id AND r.deleted_at IS NULL) reports_count
                      FROM project_parts pp WHERE pp.project_id IN ({q}) {'' if include_deleted else 'AND pp.deleted_at IS NULL'}
                      ORDER BY pp.sort_order, pp.id""", tuple(pids)):
        out.setdefault(p["project_id"], []).append(p)
    return out


@bp.get("/projects")
@login_required
def list_projects():
    inc = request.args.get("include_deleted") == "1"
    items = rows(f"""SELECT p.*, (SELECT COUNT(*) FROM reports r WHERE r.project_id=p.id AND r.deleted_at IS NULL) reports_count,
                            (SELECT MAX(test_date) FROM reports r WHERE r.project_id=p.id AND r.deleted_at IS NULL) last_test
                     FROM projects p {'' if inc else 'WHERE p.deleted_at IS NULL'} ORDER BY p.active DESC, p.name""")
    parts = _parts_for([p["id"] for p in items])
    for p in items:
        p["parts"] = parts.get(p["id"], [])
    return jsonify(items=items)


def _project_values(d):
    out = []
    for k in PROJECT_COLS:
        v = d.get(k)
        if k == "active":
            v = 1 if d.get("active", True) else 0
        elif k in ("start_date", "end_date"):
            v = try_parse_date(v)
        elif isinstance(v, str):
            v = v.strip() or None
        out.append(v)
    return tuple(out)


def _sync_parts(pid, parts):
    """پاشەکەوتکردنی لیستی تاوەر/بەشەکان: نوێ زیاد دەکرێت، هەبوو نوێ دەکرێتەوە،
    ئەوەی لە لیست نەماوە: ئەگەر بەکارهاتبێت → سڕینەوەی نەرم، ئەگەرنا سڕینەوە."""
    if parts is None:
        return
    keep = set()
    for i, x in enumerate(parts):
        name = (x.get("name") or "").strip()
        if not name:
            continue
        kind = x.get("kind") if x.get("kind") in PART_KINDS else "tower"
        active = 1 if x.get("active", True) else 0
        if x.get("id") and row("SELECT id FROM project_parts WHERE id=? AND project_id=?", (x["id"], pid)):
            execute("UPDATE project_parts SET name=?, kind=?, active=?, sort_order=?, notes=?, deleted_at=NULL, updated_at=? WHERE id=?",
                    (name, kind, active, i, x.get("notes"), now(), x["id"]))
            keep.add(x["id"])
        else:
            keep.add(execute("INSERT INTO project_parts(project_id, kind, name, notes, active, sort_order, created_at) VALUES(?,?,?,?,?,?,?)",
                             (pid, kind, name, x.get("notes"), active, i, now())))
    for p in rows("SELECT id FROM project_parts WHERE project_id=? AND deleted_at IS NULL", (pid,)):
        if p["id"] in keep:
            continue
        used = scalar("SELECT COUNT(*) FROM reports WHERE part_id=?", (p["id"],)) + scalar("SELECT COUNT(*) FROM cases WHERE part_id=?", (p["id"],))
        if used:
            execute("UPDATE project_parts SET deleted_at=?, active=0 WHERE id=?", (now(), p["id"]))
        else:
            execute("DELETE FROM project_parts WHERE id=?", (p["id"],))


@bp.post("/projects")
@require("projects.manage", "reports.create")
def create_project():
    d = body()
    if not (d.get("name") or "").strip():
        return jsonify(error="name_required"), 400
    if not has_perm("projects.manage"):
        # زیادکردنی خێرا لە فۆرمی ڕاپۆرت: تەنها ناو
        d = {"name": d["name"], "reuse_existing": True}
    dup = row("SELECT id FROM projects WHERE LOWER(TRIM(name))=LOWER(TRIM(?)) AND deleted_at IS NULL", (d["name"],))
    if dup and d.get("reuse_existing"):
        return jsonify(id=dup["id"], existed=True)
    cols = ",".join(PROJECT_COLS)
    pid = execute(f"INSERT INTO projects({cols},created_at) VALUES({','.join('?' * len(PROJECT_COLS))},?)", _project_values(d) + (now(),))
    _sync_parts(pid, d.get("parts"))
    audit("create", "project", pid, {"name": d.get("name")})
    return jsonify(id=pid)


@bp.put("/projects/<int:pid>")
@require("projects.manage")
def update_project(pid):
    d = body()
    cur = row("SELECT * FROM projects WHERE id=?", (pid,))
    if not cur:
        return jsonify(error="not_found"), 404
    merged = {k: cur.get(k) for k in PROJECT_COLS}
    merged.update({k: d[k] for k in PROJECT_COLS if k in d})
    if not (merged.get("name") or "").strip():
        return jsonify(error="name_required"), 400
    sets = ",".join(f"{k}=?" for k in PROJECT_COLS)
    execute(f"UPDATE projects SET {sets}, updated_at=? WHERE id=?", _project_values(merged) + (now(), pid))
    _sync_parts(pid, d.get("parts"))
    audit("update", "project", pid, {k: v for k, v in d.items() if k != "parts"})
    return jsonify(ok=True)


@bp.post("/projects/<int:pid>/parts")
@require("projects.manage", "reports.create")
def add_part(pid):
    """زیادکردنی خێرای تاوەر/بەش لە ناو فۆرمی ڕاپۆرت."""
    d = body()
    name = (d.get("name") or "").strip()
    if not name:
        return jsonify(error="name_required"), 400
    if not row("SELECT id FROM projects WHERE id=? AND deleted_at IS NULL", (pid,)):
        return jsonify(error="not_found"), 404
    ex = row("SELECT id FROM project_parts WHERE project_id=? AND LOWER(TRIM(name))=LOWER(?) AND deleted_at IS NULL", (pid, name))
    if ex:
        return jsonify(id=ex["id"], existed=True)
    kind = d.get("kind") if d.get("kind") in PART_KINDS else "tower"
    order = (scalar("SELECT MAX(sort_order) FROM project_parts WHERE project_id=?", (pid,)) or 0) + 1
    nid = execute("INSERT INTO project_parts(project_id, kind, name, active, sort_order, created_at) VALUES(?,?,?,?,?,?)",
                  (pid, kind, name, 1, order, now()))
    audit("create", "project_part", nid, {"project_id": pid, "name": name})
    return jsonify(id=nid)


@bp.delete("/projects/<int:pid>")
@require("projects.manage")
def delete_project(pid):
    p = row("SELECT * FROM projects WHERE id=?", (pid,))
    if not p:
        return jsonify(error="not_found"), 404
    used = scalar("SELECT COUNT(*) FROM reports WHERE project_id=?", (pid,)) + scalar("SELECT COUNT(*) FROM cases WHERE project_id=?", (pid,))
    if used:
        execute("UPDATE projects SET deleted_at=?, active=0 WHERE id=?", (now(), pid))
    else:
        execute("DELETE FROM project_parts WHERE project_id=?", (pid,))
        execute("DELETE FROM projects WHERE id=?", (pid,))
    audit("delete", "project", pid, {"name": p["name"], "soft": bool(used)})
    return jsonify(ok=True, soft=bool(used))


@bp.post("/projects/<int:pid>/restore")
@require("projects.manage")
def restore_project(pid):
    execute("UPDATE projects SET deleted_at=NULL, active=1 WHERE id=?", (pid,))
    audit("restore", "project", pid)
    return jsonify(ok=True)


# ================================================================== tags
@bp.get("/tags")
@login_required
def list_tags():
    inc = request.args.get("include_deleted") == "1"
    items = rows(f"""SELECT t.*, (SELECT COUNT(*) FROM report_tags rt JOIN reports r ON r.id=rt.report_id
                                 WHERE rt.tag_id=t.id AND r.deleted_at IS NULL) usage
                     FROM tags t {'' if inc else 'WHERE t.deleted_at IS NULL'}
                     ORDER BY t.deleted_at IS NOT NULL, t.active DESC, COALESCE(t.name_ku,t.name_en,t.name_ar)""")
    return jsonify(items=items)


def _tag_ok(d):
    return any((d.get(k) or "").strip() for k in ("name_ku", "name_en", "name_ar"))


@bp.post("/tags")
@require("tags.manage")
def create_tag():
    d = body()
    if not _tag_ok(d):
        return jsonify(error="name_required"), 400
    tid = execute("INSERT INTO tags(name_ku,name_en,name_ar,color,description,active,created_at) VALUES(?,?,?,?,?,?,?)",
                  (d.get("name_ku"), d.get("name_en"), d.get("name_ar"), d.get("color") or "#64748b", d.get("description"),
                   1 if d.get("active", True) else 0, now()))
    audit("create", "tag", tid, d)
    return jsonify(id=tid)


@bp.put("/tags/<int:tid>")
@require("tags.manage")
def update_tag(tid):
    t = row("SELECT * FROM tags WHERE id=?", (tid,))
    if not t:
        return jsonify(error="not_found"), 404
    d = body()
    merged = {k: d.get(k, t[k]) for k in ("name_ku", "name_en", "name_ar", "color", "description", "active")}
    if not _tag_ok(merged):
        return jsonify(error="name_required"), 400
    execute("UPDATE tags SET name_ku=?,name_en=?,name_ar=?,color=?,description=?,active=?,updated_at=? WHERE id=?",
            (merged["name_ku"], merged["name_en"], merged["name_ar"], merged["color"], merged["description"],
             1 if merged["active"] else 0, now(), tid))
    audit("update", "tag", tid, d)
    return jsonify(ok=True)


@bp.delete("/tags/<int:tid>")
@require("tags.manage")
def delete_tag(tid):
    """سڕینەوەی نەرم: لە ڕاپۆرتە کۆنەکان دەمێنێتەوە بەڵام بۆ ڕاپۆرتی نوێ دەرناکەوێت."""
    t = row("SELECT * FROM tags WHERE id=?", (tid,))
    if not t:
        return jsonify(error="not_found"), 404
    execute("UPDATE tags SET deleted_at=?, active=0, updated_at=? WHERE id=?", (now(), now(), tid))
    audit("delete", "tag", tid, {"name": t["name_ku"] or t["name_en"]})
    return jsonify(ok=True)


@bp.post("/tags/<int:tid>/restore")
@require("tags.manage")
def restore_tag(tid):
    execute("UPDATE tags SET deleted_at=NULL, active=1, updated_at=? WHERE id=?", (now(), tid))
    audit("restore", "tag", tid)
    return jsonify(ok=True)


@bp.post("/tags/merge")
@require("tags.manage")
def merge_tags():
    """یەکخستنی چەند تاگێک لە یەک تاگدا."""
    d = body()
    target, sources = to_int(d.get("target")), [to_int(x) for x in d.get("sources", []) if to_int(x) != to_int(d.get("target"))]
    if not target or not sources:
        return jsonify(error="invalid_input"), 400
    with transaction() as con:
        for s in sources:
            con.execute("INSERT OR IGNORE INTO report_tags(report_id, tag_id) SELECT report_id, ? FROM report_tags WHERE tag_id=?", (target, s))
            con.execute("DELETE FROM report_tags WHERE tag_id=?", (s,))
            con.execute("UPDATE tags SET deleted_at=?, active=0 WHERE id=?", (now(), s))
    audit("merge", "tag", target, {"sources": sources})
    return jsonify(ok=True)


# ================================================================== test types
def field_out(f):
    f = dict(f)
    if f.get("options"):
        try:
            f["options"] = json.loads(f["options"])
        except ValueError:
            f["options"] = None
    return f


def load_type(tid, active_fields_only=False, crit=None):
    t = row("SELECT * FROM test_types WHERE id=?", (tid,))
    if not t:
        return None
    q = "SELECT * FROM test_fields WHERE test_type_id=?" + (" AND active=1" if active_fields_only else "") + " ORDER BY sort_order, id"
    t["fields"] = criteria_mod.resolve_fields([field_out(f) for f in rows(q, (tid,))], crit if crit is not None else criteria_mod.current())
    return t


@bp.get("/test-types")
@login_required
def list_types():
    inc = request.args.get("include_deleted") == "1"
    items = rows(f"""SELECT t.*, (SELECT COUNT(*) FROM test_fields f WHERE f.test_type_id=t.id) fields_count,
                            (SELECT COUNT(*) FROM reports r WHERE r.test_type_id=t.id AND r.deleted_at IS NULL) reports_count
                     FROM test_types t {'' if inc else 'WHERE t.deleted_at IS NULL'} ORDER BY t.sort_order, t.id""")
    if request.args.get("with_fields") == "1":
        for t in items:
            t["fields"] = load_type(t["id"])["fields"]
    return jsonify(items=items)


@bp.get("/test-types/<int:tid>")
@login_required
def get_type(tid):
    t = load_type(tid)
    if not t:
        return jsonify(error="not_found"), 404
    return jsonify(item=t)


def _ref(v):
    v = (v or "").strip().upper()
    return v if CRIT_KEY_RE.match(v) else None


def _clean_options(ftype, opts):
    if ftype in ("select", "multiselect"):
        if isinstance(opts, str):
            opts = [x.strip() for x in opts.splitlines() if x.strip()]
        return [str(x).strip() for x in (opts or []) if str(x).strip()]
    if ftype == "table":
        opts = opts or {}
        cols = []
        seen = set()
        for c in opts.get("columns", []):
            key = (c.get("key") or "").strip()
            if not KEY_RE.match(key) or key in seen or key in RESERVED:
                raise ValueError(f"invalid_column_key:{key}")
            seen.add(key)
            ct = c.get("type") if c.get("type") in COLUMN_TYPES else "text"
            col = {"key": key, "label_ku": c.get("label_ku"), "label_en": c.get("label_en"), "label_ar": c.get("label_ar"),
                   "type": ct, "unit": c.get("unit") or None,
                   "decimals": to_int(c.get("decimals")), "formula": c.get("formula") or None,
                   "spec_min": to_float(c.get("spec_min")), "spec_max": to_float(c.get("spec_max")),
                   "spec_min_ref": _ref(c.get("spec_min_ref")), "spec_max_ref": _ref(c.get("spec_max_ref"))}
            if ct == "select":
                col["options"] = _clean_options("select", c.get("options"))
            cols.append(col)
        if not cols:
            raise ValueError("table_needs_columns")
        out = {"columns": cols, "rows": max(0, min(200, to_int(opts.get("rows"), 3))),
               "show_avg": bool(opts.get("show_avg", True))}
        src = (opts.get("auto_rows_from") or "").strip()
        if src:
            if not re.match(r"^[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*$", src):
                raise ValueError("invalid_auto_rows")
            out["auto_rows_from"] = src
        return out
    return None


def _validate_fields(fields):
    crit_names = list(criteria_mod.current())
    keys = set()
    tables = {}
    for f in fields:
        k = (f.get("key") or "").strip()
        if not KEY_RE.match(k) or k in RESERVED:
            return f"invalid_key:{k}"
        if k in keys:
            return f"duplicate_key:{k}"
        keys.add(k)
        if f.get("type") not in FIELD_TYPES:
            return f"invalid_type:{k}"
        if not any((f.get(x) or "").strip() for x in ("label_ku", "label_en", "label_ar")):
            return f"label_required:{k}"
        if f["type"] == "table":
            tables[k] = [c["key"] for c in (f.get("options") or {}).get("columns", [])]
    names = list(keys)
    for f in fields:
        if f["type"] == "formula":
            if not f.get("formula"):
                return f"formula_required:{f['key']}"
            err = validate_formula(f["formula"], [n for n in names if n not in tables] + list(tables) + crit_names)
            if err:
                return f"formula_error:{f['key']}:{err}"
            if re.search(r"\b" + re.escape(f["key"]) + r"\b", f["formula"]):
                return f"formula_self_reference:{f['key']}"
        if f["type"] == "table":
            cols = f["options"]["columns"]
            for c in cols:
                if c["type"] == "formula":
                    if not c.get("formula"):
                        return f"formula_required:{f['key']}.{c['key']}"
                    scope = [x["key"] for x in cols] + names + crit_names
                    err = validate_formula(c["formula"], scope)
                    if err:
                        return f"formula_error:{f['key']}.{c['key']}:{err}"
    return None


def _normalize_field(f, i):
    ftype = f.get("type") if f.get("type") in FIELD_TYPES else "text"
    return {
        "id": to_int(f.get("id")),
        "key": (f.get("key") or "").strip(),
        "label_ku": (f.get("label_ku") or "").strip() or None,
        "label_en": (f.get("label_en") or "").strip() or None,
        "label_ar": (f.get("label_ar") or "").strip() or None,
        "type": ftype,
        "unit": (f.get("unit") or "").strip() or None,
        "required": 1 if f.get("required") else 0,
        "options": _clean_options(ftype, f.get("options")),
        "default_value": f.get("default_value") if f.get("default_value") not in ("",) else None,
        "min_value": to_float(f.get("min_value")),
        "max_value": to_float(f.get("max_value")),
        "spec_min": to_float(f.get("spec_min")),
        "spec_max": to_float(f.get("spec_max")),
        "spec_min_ref": _ref(f.get("spec_min_ref")),
        "spec_max_ref": _ref(f.get("spec_max_ref")),
        "decimals": to_int(f.get("decimals")),
        "formula": (f.get("formula") or "").strip() or None,
        "help": f.get("help") or None,
        "section": (f.get("section") or "").strip() or None,
        "width": f.get("width") if f.get("width") in ("half", "full", "third") else ("full" if ftype in ("table", "textarea") else "half"),
        "sort_order": i,
        "active": 0 if f.get("active") in (0, False, "0") else 1,
    }


def _save_type(d, tid=None):
    code = (d.get("code") or "").strip().upper()
    if not re.match(r"^[A-Z0-9][A-Z0-9_-]{0,19}$", code):
        return None, "invalid_code"
    dup = scalar("SELECT id FROM test_types WHERE code=? AND id != ?", (code, tid or 0))
    if dup:
        return None, "code_taken"
    if not any((d.get(k) or "").strip() for k in ("name_ku", "name_en", "name_ar")):
        return None, "name_required"
    try:
        fields = [_normalize_field(f, i) for i, f in enumerate(d.get("fields", []))]
    except ValueError as e:
        return None, str(e)
    if tid:
        # کلیلی خانەی هەبوو ناگۆڕێت (بۆ پاراستنی داتای ڕاپۆرتە کۆنەکان)
        existing = {f["id"]: f["key"] for f in rows("SELECT id,key FROM test_fields WHERE test_type_id=?", (tid,))}
        for f in fields:
            if f["id"] in existing:
                f["key"] = existing[f["id"]]
            else:
                f["id"] = None
    err = _validate_fields(fields)
    if err:
        return None, err
    ts = now()
    with transaction() as con:
        vals = (code, d.get("name_ku"), d.get("name_en"), d.get("name_ar"), d.get("category"), d.get("standard"),
                d.get("description"), d.get("color") or "#2563eb", 1 if d.get("active", True) else 0, to_int(d.get("sort_order"), 0))
        if tid:
            con.execute("""UPDATE test_types SET code=?,name_ku=?,name_en=?,name_ar=?,category=?,standard=?,description=?,color=?,
                           active=?,sort_order=?,updated_at=? WHERE id=?""", vals + (ts, tid))
        else:
            tid = con.execute("""INSERT INTO test_types(code,name_ku,name_en,name_ar,category,standard,description,color,active,
                                 sort_order,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""", vals + (ts,)).lastrowid
        keep = [f["id"] for f in fields if f["id"]]
        if keep:
            con.execute(f"DELETE FROM test_fields WHERE test_type_id=? AND id NOT IN ({','.join('?' * len(keep))})", [tid] + keep)
        else:
            con.execute("DELETE FROM test_fields WHERE test_type_id=?", (tid,))
        # کلیلی خانەی سڕاوە ڕەنگە بەکاربهێنرێتەوە — ئەوەش ڕێگەپێدراوە
        for f in fields:
            opts = json.dumps(f["options"], ensure_ascii=False) if f["options"] is not None else None
            cols = (f["label_ku"], f["label_en"], f["label_ar"], f["type"], f["unit"], f["required"], opts, f["default_value"],
                    f["min_value"], f["max_value"], f["spec_min"], f["spec_max"], f["decimals"], f["formula"], f["help"],
                    f["section"], f["width"], f["sort_order"], f["active"], f["spec_min_ref"], f["spec_max_ref"])
            if f["id"]:
                con.execute("""UPDATE test_fields SET label_ku=?,label_en=?,label_ar=?,type=?,unit=?,required=?,options=?,default_value=?,
                               min_value=?,max_value=?,spec_min=?,spec_max=?,decimals=?,formula=?,help=?,section=?,width=?,sort_order=?,active=?,
                               spec_min_ref=?,spec_max_ref=? WHERE id=?""", cols + (f["id"],))
            else:
                con.execute("""INSERT INTO test_fields(label_ku,label_en,label_ar,type,unit,required,options,default_value,min_value,max_value,
                               spec_min,spec_max,decimals,formula,help,section,width,sort_order,active,spec_min_ref,spec_max_ref,test_type_id,key)
                               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", cols + (tid, f["key"]))
    return tid, None


@bp.post("/test-types")
@require("testtypes.manage")
def create_type():
    tid, err = _save_type(body())
    if err:
        return jsonify(error=err), 400
    audit("create", "test_type", tid, {"code": body().get("code")})
    return jsonify(id=tid, item=load_type(tid))


@bp.put("/test-types/<int:tid>")
@require("testtypes.manage")
def update_type(tid):
    if not row("SELECT id FROM test_types WHERE id=?", (tid,)):
        return jsonify(error="not_found"), 404
    _, err = _save_type(body(), tid)
    if err:
        return jsonify(error=err), 400
    audit("update", "test_type", tid, {"code": body().get("code"), "fields": len(body().get("fields", []))})
    return jsonify(id=tid, item=load_type(tid))


@bp.post("/test-types/<int:tid>/toggle")
@require("testtypes.manage")
def toggle_type(tid):
    execute("UPDATE test_types SET active = 1 - active, updated_at=? WHERE id=?", (now(), tid))
    audit("toggle", "test_type", tid)
    return jsonify(ok=True)


@bp.delete("/test-types/<int:tid>")
@require("testtypes.manage")
def delete_type(tid):
    t = row("SELECT * FROM test_types WHERE id=?", (tid,))
    if not t:
        return jsonify(error="not_found"), 404
    used = scalar("SELECT COUNT(*) FROM reports WHERE test_type_id=?", (tid,))
    if used:
        execute("UPDATE test_types SET deleted_at=?, active=0, code=code||'~'||id WHERE id=?", (now(), tid))
    else:
        execute("DELETE FROM test_types WHERE id=?", (tid,))
    audit("delete", "test_type", tid, {"code": t["code"], "soft": bool(used)})
    return jsonify(ok=True, soft=bool(used))


@bp.post("/test-types/<int:tid>/restore")
@require("testtypes.manage")
def restore_type(tid):
    t = row("SELECT * FROM test_types WHERE id=?", (tid,))
    if not t:
        return jsonify(error="not_found"), 404
    code = t["code"].split("~")[0]
    if scalar("SELECT id FROM test_types WHERE code=? AND id!=?", (code, tid)):
        code = f"{code}{tid}"
    execute("UPDATE test_types SET deleted_at=NULL, active=1, code=? WHERE id=?", (code, tid))
    audit("restore", "test_type", tid)
    return jsonify(ok=True)


@bp.post("/test-types/<int:tid>/duplicate")
@require("testtypes.manage")
def duplicate_type(tid):
    t = load_type(tid)
    if not t:
        return jsonify(error="not_found"), 404
    base = t["code"].split("~")[0][:16]
    code, n = f"{base}-2", 2
    while scalar("SELECT id FROM test_types WHERE code=?", (code,)):
        n += 1
        code = f"{base}-{n}"
    t["code"] = code
    for k in ("name_ku", "name_en", "name_ar"):
        if t.get(k):
            t[k] += " (2)"
    with transaction() as con:
        new_id = insert_test_type(con, t, now())
    audit("duplicate", "test_type", new_id, {"from": tid})
    return jsonify(id=new_id)


@bp.get("/test-types/<int:tid>/export")
@require("testtypes.manage")
def export_type(tid):
    t = load_type(tid)
    if not t:
        return jsonify(error="not_found"), 404
    out = {k: t[k] for k in ("code", "name_ku", "name_en", "name_ar", "category", "standard", "description", "color")}
    out["fields"] = [{k: v for k, v in f.items() if k not in ("id", "test_type_id")} for f in t["fields"]]
    buf = io.BytesIO(json.dumps({"format": "lab-test-type", "version": 1, "type": out}, ensure_ascii=False, indent=2).encode("utf-8"))
    return send_file(buf, mimetype="application/json", as_attachment=True, download_name=f"test_type_{t['code']}.json")


@bp.post("/test-types/import")
@require("testtypes.manage")
def import_type():
    f = request.files.get("file")
    try:
        data = json.load(f.stream) if f else body()
        t = data.get("type", data)
    except (ValueError, AttributeError):
        return jsonify(error="invalid_file"), 400
    base = (t.get("code") or "IMP").upper()
    code, n = base, 1
    while scalar("SELECT id FROM test_types WHERE code=?", (code,)):
        n += 1
        code = f"{base[:16]}-{n}"
    t["code"] = code
    tid, err = _save_type(t)
    if err:
        return jsonify(error=err), 400
    audit("import", "test_type", tid, {"code": code})
    return jsonify(id=tid)


@bp.get("/test-types/<int:tid>/template.xlsx")
@login_required
def type_template(tid):
    """قاڵبی Excel بۆ پڕکردنەوە و هێنانەوە (ڕێک دەگونجێت لەگەڵ دەرهێنانی داتا)."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    t = load_type(tid, active_fields_only=True)
    if not t:
        return jsonify(error="not_found"), 404
    lang = request.args.get("lang", "en")
    mode = request.args.get("mode", "single")
    lab = lambda o: o.get(f"label_{lang}") or o.get("label_en") or o.get("label_ku") or o.get("label_ar") or o["key"]  # noqa
    head_fill = PatternFill("solid", fgColor="1E3A8A")
    head_font = Font(bold=True, color="FFFFFF")
    basics = {"en": ["Report No", "Project", "Test Date", "Sample Date", "Sample No", "Location", "Element", "Supplier", "Technician", "Notes"],
              "ku": ["ژمارەی ڕاپۆرت", "پڕۆژە", "بەرواری فەحس", "بەرواری نموونە", "ژمارەی نموونە", "شوێن", "بەشی بیناسازی", "دابینکەر", "تەکنیکار", "تێبینی"],
              "ar": ["رقم التقرير", "المشروع", "تاريخ الفحص", "تاريخ النموذج", "رقم النموذج", "الموقع", "العنصر", "المورد", "الفني", "ملاحظات"]}
    basic_labels = basics.get(lang, basics["en"])
    simple = [f for f in t["fields"] if f["type"] not in ("table", "formula")]
    tables = [f for f in t["fields"] if f["type"] == "table"]
    wb = Workbook()
    ws = wb.active
    if lang in ("ku", "ar"):
        ws.sheet_view.rightToLeft = True
    if mode == "bulk":
        ws.title = "Data"
        headers = basic_labels + [lab(f) + (f" ({f['unit']})" if f.get("unit") else "") for f in simple]
        ws.append(headers)
        for c in ws[1]:
            c.fill, c.font, c.alignment = head_fill, head_font, Alignment(horizontal="center", wrap_text=True)
        for i in range(1, len(headers) + 1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = 20
        # ستوونەکانی بەروار: dd/mm/yyyy
        date_cols = [3, 4] + [len(basic_labels) + 1 + j for j, f in enumerate(simple) if f["type"] == "date"]
        for ci in date_cols:
            letter = ws.cell(1, ci).column_letter
            for r_ in range(2, 202):
                ws[f"{letter}{r_}"].number_format = "dd/mm/yyyy"
    else:
        ws.title = "Report"
        ws.append(["Field", "Value"])
        for c in ws[1]:
            c.fill, c.font = head_fill, head_font
        for i_, b in enumerate(basic_labels):
            ws.append([b, None, "dd/mm/yyyy" if i_ in (2, 3) else None])
            if i_ in (2, 3):
                ws.cell(ws.max_row, 2).number_format = "dd/mm/yyyy"
        for f in simple:
            hint = ""
            if f["type"] in ("select", "multiselect") and f.get("options"):
                hint = " / ".join(map(str, f["options"]))
            elif f["type"] == "date":
                hint = "dd/mm/yyyy"
            ws.append([lab(f) + (f" ({f['unit']})" if f.get("unit") else ""), None, hint])
            if f["type"] == "date":
                ws.cell(ws.max_row, 2).number_format = "dd/mm/yyyy"
        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width, ws.column_dimensions["C"].width = 36, 28, 40
    for tf in tables:
        s = wb.create_sheet(re.sub(r"[\[\]\*\?/\\:]", "", lab(tf))[:30] or tf["key"])
        if lang in ("ku", "ar"):
            s.sheet_view.rightToLeft = True
        cols = [c for c in tf["options"]["columns"] if c["type"] != "formula"]
        s.append([lab(c) + (f" ({c['unit']})" if c.get("unit") else "") for c in cols])
        for c in s[1]:
            c.fill, c.font = head_fill, head_font
        for i in range(1, len(cols) + 1):
            s.column_dimensions[s.cell(1, i).column_letter].width = 18
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=f"template_{t['code']}_{mode}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
