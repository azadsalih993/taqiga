"""
API: کۆدی QR و پشکنینی ڕەسەنایەتی ڕاپۆرت، ڕاپۆرتی مانگانەی سەرپەرشتیار، زانیاری تۆڕ.
"""
import calendar
import hashlib
import hmac
import io
import json
import socket
from datetime import date
from urllib.parse import quote

from flask import Blueprint, jsonify, request, send_file, current_app

from . import to_int
from ..auth import require
from ..db import rows, row, get_setting
from .cases import _enrich, _base as case_base

bp = Blueprint("extras", __name__, url_prefix="/api")


# ================================================================== QR / ڕەسەنایەتی
def _signature(r, version=2):
    """واژۆی دیجیتاڵی ڕاپۆرت — ئەگەر هەر بەهایەک بگۆڕدرێت، واژۆکە ناگونجێت.
    V1 (کۆن): ژمارە، بەروار، ئەنجام، دۆخ، داتای فەحس.
    V2: هەروەها جۆری فەحس، پڕۆژە، تاوەر، بڕگەی کۆنکرێتی و ناوی تاقیگە — بۆ ئەوەی کەس نەتوانێت
        ئەنجامێکی سەرکەوتوو بە بڕگە یان پڕۆژەیەکی ترەوە ببەستێتەوە."""
    data = json.dumps(json.loads(r["data"] or "{}"), sort_keys=True, ensure_ascii=False)
    parts = [r["report_no"], r["test_date"] or "", r["result"], r["status"]]
    if version >= 2:
        parts += [str(r["test_type_id"]), str(r["project_id"] or ""), str(r.get("part_id") or ""),
                  (r.get("element") or "").strip(), (r.get("lab_name") or "").strip()]
    msg = "|".join(parts + [data]).encode("utf-8")
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()[:12].upper()


def verification_code(r):
    return f"LABV2|{r['report_no']}|{r['test_date'] or ''}|{r['result']}|{_signature(r, 2)}"


@bp.get("/reports/<int:rid>/qr.svg")
@require("reports.view")
def report_qr(rid):
    import qrcode
    import qrcode.image.svg
    r = row("SELECT * FROM reports WHERE id=?", (rid,))
    if not r:
        return jsonify(error="not_found"), 404
    code = verification_code(r)
    base = (get_setting("public_base_url", "") or "").strip().rstrip("/")
    content = f"{base}/#/verify?c={quote(code)}" if base else code
    img = qrcode.make(content, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=1,
                      error_correction=qrcode.constants.ERROR_CORRECT_M)
    buf = io.BytesIO()
    img.save(buf)
    buf.seek(0)
    return send_file(buf, mimetype="image/svg+xml", max_age=0)


@bp.get("/reports/<int:rid>/verification")
@require("reports.view")
def report_verification(rid):
    r = row("SELECT * FROM reports WHERE id=?", (rid,))
    if not r:
        return jsonify(error="not_found"), 404
    return jsonify(code=verification_code(r))


@bp.get("/verify")
@require("reports.view")
def verify():
    """پشکنینی کۆدی سەر ڕاپۆرتی چاپکراو."""
    code = (request.args.get("c") or "").strip()
    if "verify?c=" in code:
        from urllib.parse import unquote
        code = unquote(code.split("verify?c=", 1)[1])
    parts = code.split("|")
    if len(parts) != 5 or parts[0] not in ("LABV1", "LABV2"):
        return jsonify(status="invalid_code")
    ver, report_no, test_date, result, sig = parts
    r = row("""SELECT r.*, t.code type_code, t.name_ku type_name_ku, t.name_en type_name_en, t.name_ar type_name_ar,
                      p.name project_name, pp.name part_name FROM reports r JOIN test_types t ON t.id=r.test_type_id
               LEFT JOIN projects p ON p.id=r.project_id LEFT JOIN project_parts pp ON pp.id=r.part_id
               WHERE r.report_no=?""", (report_no,))
    if not r:
        return jsonify(status="not_found", report_no=report_no)
    # هەموو ئەو زانیاریانەی پشکنەر دەبێت لەگەڵ کاغەزەکە بەراوردی بکات
    info = {k: r[k] for k in ("id", "report_no", "test_date", "result", "status", "project_name", "part_name", "element",
                              "lab_name", "supervisor_company", "supervisor_engineer", "type_code",
                              "type_name_ku", "type_name_en", "type_name_ar", "updated_at", "deleted_at")}
    info["code_version"] = ver
    if r["deleted_at"]:
        return jsonify(status="deleted", report=info)
    if hmac.compare_digest(_signature(r, 1 if ver == "LABV1" else 2), sig.upper()):
        return jsonify(status="authentic", report=info)
    return jsonify(status="modified", report=info, printed={"test_date": test_date, "result": result})


# ================================================================== ڕاپۆرتی مانگانە
@bp.get("/monthly")
@require("reports.view")
def monthly():
    month = request.args.get("month") or date.today().strftime("%Y-%m")
    try:
        y, m = map(int, month.split("-"))
        first = date(y, m, 1)
    except ValueError:
        return jsonify(error="invalid_input"), 400
    last = date(y, m, calendar.monthrange(y, m)[1])
    pid = to_int(request.args.get("project_id"))
    pw, pp = ("AND r.project_id=?", [pid]) if pid else ("", [])
    j = """FROM reports r JOIN test_types t ON t.id=r.test_type_id LEFT JOIN projects p ON p.id=r.project_id
           WHERE r.deleted_at IS NULL AND r.test_date BETWEEN ? AND ? """
    params = [first.isoformat(), last.isoformat()] + pp
    by_type = rows(f"""SELECT t.code, t.name_ku, t.name_en, t.name_ar, t.color, COUNT(*) n, SUM(r.result='pass') pass,
                       SUM(r.result='fail') fail, SUM(r.result IN ('pending','na')) pending {j} {pw}
                       GROUP BY t.id ORDER BY n DESC""", params)
    fails = rows(f"""SELECT r.id, r.report_no, r.test_date, r.element, r.location, r.supplier, r.notes, r.case_id, t.code type_code,
                     t.name_ku type_name_ku, t.name_en type_name_en, t.name_ar type_name_ar, p.name project_name
                     {j} {pw} AND r.result='fail' ORDER BY r.test_date""", params)
    reports_list = rows(f"""SELECT r.id, r.report_no, r.test_date, r.element, r.location, r.result, r.status, t.code type_code,
                            p.name project_name {j} {pw} ORDER BY r.test_date, r.id""", params)
    cw, cp = ("AND c.project_id=?", [pid]) if pid else ("", [])
    poured = _enrich(rows(case_base() + f" AND c.pour_date BETWEEN ? AND ? {cw} ORDER BY c.pour_date",
                          [first.isoformat(), last.isoformat()] + cp))
    open_cases = _enrich(rows(case_base() + f" AND c.closed_at IS NULL {cw} ORDER BY c.pour_date", cp))
    closed = rows(case_base() + f" AND substr(c.closed_at,1,7)=? {cw}", [month] + cp)
    project = row("SELECT * FROM projects WHERE id=?", (pid,)) if pid else None
    total = sum(x["n"] for x in by_type)
    passed = sum(x["pass"] or 0 for x in by_type)
    failed = sum(x["fail"] or 0 for x in by_type)
    return jsonify(
        month=month, first=first.isoformat(), last=last.isoformat(), project=project,
        summary={"tests": total, "pass": passed, "fail": failed,
                 "pass_rate": round(passed / (passed + failed) * 100, 1) if passed + failed else None,
                 "pours": len(poured), "volume": round(sum(c["volume"] or 0 for c in poured), 2),
                 "open_cases": len(open_cases), "overdue": sum(1 for c in open_cases if c["alert"] == "overdue"),
                 "closed_cases": len(closed)},
        by_type=by_type, fails=fails, reports=reports_list,
        poured=[{k: c[k] for k in ("id", "case_no", "pour_date", "element", "location", "spec_strength", "volume", "supplier",
                                   "stage", "alert", "cube_result", "core_result")} for c in poured],
        open_cases=[{k: c[k] for k in ("id", "case_no", "pour_date", "element", "location", "stage", "alert", "days_overdue",
                                       "project_name")} for c in open_cases])


# ================================================================== تۆڕ
def _ips():
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ips.add(s.getsockname()[0])
    except OSError:
        pass
    return sorted(i for i in ips if not i.startswith("127."))


@bp.get("/network")
@require("settings.manage")
def network():
    host = current_app.config.get("RUN_HOST", "127.0.0.1")
    port = current_app.config.get("RUN_PORT")
    return jsonify(running_lan=host == "0.0.0.0", port=port, ips=_ips(), hostname=socket.gethostname(),
                   lan_enabled=get_setting("lan_enabled", False), lan_port=get_setting("lan_port", 8765))
