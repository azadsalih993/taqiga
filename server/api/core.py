"""
API: چوونەژوورەوە، بەکارهێنەران، ڕۆڵەکان، ڕێکخستنەکان، تۆماری چالاکییەکان.
"""
import hmac
import json
import os
import time

from flask import Blueprint, jsonify, session, current_app, request, send_file

from . import body, to_int
from ..auth import (PERMISSIONS, SUPER_ADMIN, hash_password, verify_password, current_user,
                    login_required, require, audit, load_user)
from ..config import APP_VERSION, IMAGE_EXTENSIONS
from ..dates import try_parse_date
from ..db import rows, row, scalar, execute, now, get_setting, set_setting, transaction
from ..seed import DEFAULT_SETTINGS

bp = Blueprint("core", __name__, url_prefix="/api")

PUBLIC_SETTINGS = ("lab_name_ku", "lab_name_en", "lab_name_ar", "default_lang", "theme", "accent")
_failed = {}  # username -> [count, first_ts]


# ------------------------------------------------------------------ auth
@bp.get("/bootstrap")
def bootstrap():
    """زانیاری سەرەتایی بۆ ڕووکار (پێش چوونەژوورەوەش)."""
    needs_setup = scalar("SELECT COUNT(*) FROM users") == 0
    public = {k: get_setting(k) for k in PUBLIC_SETTINGS}
    public["has_logo"] = _logo_path() is not None
    return jsonify(needs_setup=needs_setup, setup_token_required=bool(os.environ.get("LAB_SETUP_TOKEN")),
                   user=current_user(), settings=public, version=APP_VERSION)


@bp.post("/setup")
def setup():
    """دروستکردنی یەکەم سووپەر ئەدمین — تەنها کاتێک هیچ بەکارهێنەرێک نەبێت."""
    if scalar("SELECT COUNT(*) FROM users"):
        return jsonify(error="already_setup"), 400
    d = body()
    # لەسەر سێرڤەری ئینتەرنێت: تەنها کەسێک کە کۆدی دامەزراندنی هەیە دەتوانێت یەکەم بەڕێوەبەر دروست بکات
    token = os.environ.get("LAB_SETUP_TOKEN")
    if token and not hmac.compare_digest(str(d.get("setup_token") or "").strip(), token):
        return jsonify(error="setup_token_invalid"), 403
    username, pw = (d.get("username") or "").strip(), d.get("password") or ""
    if len(username) < 3 or len(pw) < 6:
        return jsonify(error="invalid_input"), 400
    rid = scalar("SELECT id FROM roles WHERE key=?", (SUPER_ADMIN,))
    uid = execute(
        "INSERT INTO users(username,password_hash,full_name,role_id,lang,created_at) VALUES(?,?,?,?,?,?)",
        (username, hash_password(pw), d.get("full_name"), rid, d.get("lang") or "ku", now()),
    )
    if d.get("lab_name"):
        set_setting("lab_name_ku", d["lab_name"])
    if d.get("lang"):
        set_setting("default_lang", d["lang"])
    session.permanent = True
    session["uid"] = uid
    audit("setup", "user", uid)
    return jsonify(user=load_user(uid))


@bp.post("/login")
def login():
    d = body()
    username = (d.get("username") or "").strip()
    key = username.lower()
    cnt, first = _failed.get(key, (0, time.time()))
    if cnt >= 5 and time.time() - first < 300:
        return jsonify(error="locked", wait=int(300 - (time.time() - first))), 429
    u = row("SELECT * FROM users WHERE username=?", (username,))
    if not u or not verify_password(u["password_hash"], d.get("password") or ""):
        if time.time() - first >= 300:
            cnt, first = 0, time.time()
        _failed[key] = (cnt + 1, first)
        return jsonify(error="invalid_credentials"), 401
    if not u["active"]:
        return jsonify(error="user_inactive"), 403
    _failed.pop(key, None)
    session.clear()
    session.permanent = bool(d.get("remember", True))
    session["uid"] = u["id"]
    execute("UPDATE users SET last_login=? WHERE id=?", (now(), u["id"]))
    audit("login", "user", u["id"])
    return jsonify(user=load_user(u["id"]))


@bp.post("/logout")
def logout():
    if current_user():
        audit("logout", "user", current_user()["id"])
    session.clear()
    return jsonify(ok=True)


@bp.get("/me")
@login_required
def me():
    return jsonify(user=current_user())


@bp.put("/me")
@login_required
def update_me():
    d = body()
    u = current_user()
    if "lang" in d and d["lang"] in ("ku", "en", "ar"):
        execute("UPDATE users SET lang=? WHERE id=?", (d["lang"], u["id"]))
    if "full_name" in d:
        execute("UPDATE users SET full_name=?, updated_at=? WHERE id=?", (d["full_name"], now(), u["id"]))
    return jsonify(user=load_user(u["id"]))


@bp.post("/me/password")
@login_required
def change_password():
    d = body()
    u = row("SELECT * FROM users WHERE id=?", (current_user()["id"],))
    if not verify_password(u["password_hash"], d.get("current") or ""):
        return jsonify(error="wrong_password"), 400
    if len(d.get("new") or "") < 6:
        return jsonify(error="password_too_short"), 400
    execute("UPDATE users SET password_hash=?, must_change_password=0, updated_at=? WHERE id=?",
            (hash_password(d["new"]), now(), u["id"]))
    audit("password_change", "user", u["id"])
    return jsonify(ok=True)


@bp.get("/meta")
@login_required
def meta():
    return jsonify(permissions=PERMISSIONS, version=APP_VERSION,
                   schema=current_app.config["SCHEMA_VERSION"], data_dir=current_app.config["PATHS"].root)


# ------------------------------------------------------------------ users
def _users():
    return rows("""SELECT u.id,u.username,u.full_name,u.email,u.phone,u.role_id,u.active,u.lang,u.last_login,u.created_at,
                          r.key role_key,r.name_ku role_name_ku,r.name_en role_name_en,r.name_ar role_name_ar,
                          (SELECT COUNT(*) FROM reports WHERE created_by=u.id) reports_count
                   FROM users u JOIN roles r ON r.id=u.role_id ORDER BY u.id""")


@bp.get("/users")
@require("users.manage")
def list_users():
    return jsonify(items=_users())


def _super_admin_count(exclude_id=None):
    return scalar(
        """SELECT COUNT(*) FROM users u JOIN roles r ON r.id=u.role_id
           WHERE r.key=? AND u.active=1 AND u.id != ?""", (SUPER_ADMIN, exclude_id or 0))


def _is_super(role_id):
    return scalar("SELECT key FROM roles WHERE id=?", (role_id,)) == SUPER_ADMIN


@bp.post("/users")
@require("users.manage")
def create_user():
    d = body()
    username = (d.get("username") or "").strip()
    if len(username) < 3 or len(d.get("password") or "") < 6:
        return jsonify(error="invalid_input"), 400
    if scalar("SELECT id FROM users WHERE username=?", (username,)):
        return jsonify(error="username_taken"), 409
    role_id = to_int(d.get("role_id"))
    if not scalar("SELECT id FROM roles WHERE id=?", (role_id,)):
        return jsonify(error="invalid_role"), 400
    if _is_super(role_id) and current_user()["role_key"] != SUPER_ADMIN:
        return jsonify(error="forbidden"), 403
    uid = execute(
        """INSERT INTO users(username,password_hash,full_name,email,phone,role_id,active,lang,must_change_password,created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (username, hash_password(d["password"]), d.get("full_name"), d.get("email"), d.get("phone"), role_id,
         1 if d.get("active", True) else 0, d.get("lang") or "ku", 1 if d.get("must_change_password") else 0, now()),
    )
    audit("create", "user", uid, {"username": username})
    return jsonify(id=uid)


@bp.put("/users/<int:uid>")
@require("users.manage")
def update_user(uid):
    d = body()
    u = row("SELECT * FROM users WHERE id=?", (uid,))
    if not u:
        return jsonify(error="not_found"), 404
    me_ = current_user()
    if _is_super(u["role_id"]) and me_["role_key"] != SUPER_ADMIN:
        return jsonify(error="forbidden"), 403
    role_id = to_int(d.get("role_id"), u["role_id"])
    active = 1 if d.get("active", u["active"]) else 0
    if _is_super(role_id) and me_["role_key"] != SUPER_ADMIN:
        return jsonify(error="forbidden"), 403
    # نابێت دوایین سووپەر ئەدمینی چالاک لاببرێت
    if _is_super(u["role_id"]) and (not _is_super(role_id) or not active) and _super_admin_count(uid) == 0:
        return jsonify(error="last_super_admin"), 400
    if uid == me_["id"] and not active:
        return jsonify(error="cannot_deactivate_self"), 400
    username = (d.get("username") or u["username"]).strip()
    if username.lower() != u["username"].lower() and scalar("SELECT id FROM users WHERE username=?", (username,)):
        return jsonify(error="username_taken"), 409
    execute(
        """UPDATE users SET username=?,full_name=?,email=?,phone=?,role_id=?,active=?,lang=?,updated_at=? WHERE id=?""",
        (username, d.get("full_name", u["full_name"]), d.get("email", u["email"]), d.get("phone", u["phone"]),
         role_id, active, d.get("lang", u["lang"]), now(), uid),
    )
    if d.get("password"):
        if len(d["password"]) < 6:
            return jsonify(error="password_too_short"), 400
        execute("UPDATE users SET password_hash=?, must_change_password=? WHERE id=?",
                (hash_password(d["password"]), 1 if d.get("must_change_password") else 0, uid))
    audit("update", "user", uid, {k: v for k, v in d.items() if k != "password"})
    return jsonify(ok=True)


@bp.delete("/users/<int:uid>")
@require("users.manage")
def delete_user(uid):
    u = row("SELECT * FROM users WHERE id=?", (uid,))
    if not u:
        return jsonify(error="not_found"), 404
    if uid == current_user()["id"]:
        return jsonify(error="cannot_delete_self"), 400
    if _is_super(u["role_id"]) and (current_user()["role_key"] != SUPER_ADMIN or _super_admin_count(uid) == 0):
        return jsonify(error="last_super_admin"), 400
    if scalar("SELECT COUNT(*) FROM reports WHERE created_by=? OR updated_by=?", (uid, uid)):
        return jsonify(error="user_has_reports"), 400
    execute("DELETE FROM users WHERE id=?", (uid,))
    audit("delete", "user", uid, {"username": u["username"]})
    return jsonify(ok=True)


# ------------------------------------------------------------------ roles
@bp.get("/roles")
@login_required
def list_roles():
    items = rows("SELECT r.*, (SELECT COUNT(*) FROM users WHERE role_id=r.id) users_count FROM roles r ORDER BY r.id")
    for r in items:
        r["permissions"] = list(PERMISSIONS) if r["key"] == SUPER_ADMIN else json.loads(r["permissions"] or "[]")
    return jsonify(items=items, all_permissions=PERMISSIONS)


@bp.post("/roles")
@require("users.manage")
def create_role():
    d = body()
    if not (d.get("name_ku") or d.get("name_en") or d.get("name_ar")):
        return jsonify(error="name_required"), 400
    perms = [p for p in d.get("permissions", []) if p in PERMISSIONS]
    key = "role_" + str(int(time.time() * 1000))
    rid = execute("INSERT INTO roles(key,name_ku,name_en,name_ar,permissions,is_system,created_at) VALUES(?,?,?,?,?,0,?)",
                  (key, d.get("name_ku"), d.get("name_en"), d.get("name_ar"), json.dumps(perms), now()))
    audit("create", "role", rid, d)
    return jsonify(id=rid)


@bp.put("/roles/<int:rid>")
@require("users.manage")
def update_role(rid):
    r = row("SELECT * FROM roles WHERE id=?", (rid,))
    if not r:
        return jsonify(error="not_found"), 404
    d = body()
    perms = r["permissions"] if r["key"] == SUPER_ADMIN else json.dumps(
        [p for p in d.get("permissions", json.loads(r["permissions"])) if p in PERMISSIONS])
    execute("UPDATE roles SET name_ku=?,name_en=?,name_ar=?,permissions=? WHERE id=?",
            (d.get("name_ku", r["name_ku"]), d.get("name_en", r["name_en"]), d.get("name_ar", r["name_ar"]), perms, rid))
    audit("update", "role", rid, d)
    return jsonify(ok=True)


@bp.delete("/roles/<int:rid>")
@require("users.manage")
def delete_role(rid):
    r = row("SELECT * FROM roles WHERE id=?", (rid,))
    if not r:
        return jsonify(error="not_found"), 404
    if r["is_system"] or r["key"] == SUPER_ADMIN:
        return jsonify(error="system_role"), 400
    if scalar("SELECT COUNT(*) FROM users WHERE role_id=?", (rid,)):
        return jsonify(error="role_in_use"), 400
    execute("DELETE FROM roles WHERE id=?", (rid,))
    audit("delete", "role", rid)
    return jsonify(ok=True)


# ------------------------------------------------------------------ settings
@bp.get("/settings")
@login_required
def get_settings():
    out = {k: get_setting(k, v) for k, v in DEFAULT_SETTINGS.items()}
    out["has_logo"] = _logo_path() is not None
    return jsonify(settings=out)


SETTING_LIMITS = {
    "backup_interval_hours": (1, 720),     # ١ کاتژمێر تا ٣٠ ڕۆژ
    "backup_keep_auto": (0, 1000),         # 0 = هەمووی بهێڵەرەوە
    "backup_keep_manual": (0, 1000),
    "max_upload_mb": (1, 2048),
    "page_size": (5, 500),
    "report_seq_digits": (1, 8),
    "lan_port": (1024, 65535),
}


@bp.put("/settings")
@require("settings.manage", "backup.create")
def put_settings():
    d = body()
    from ..auth import has_perm
    changed = {}
    with transaction() as con:
        for k, v in d.items():
            if k not in DEFAULT_SETTINGS:
                continue
            # ڕێکخستنی باکئەپ پێویستی بە دەسەڵاتی باکئەپە؛ ئەوانی تر settings.manage
            if k.startswith("backup_"):
                if not has_perm("backup.restore") and not has_perm("settings.manage"):
                    continue
            elif not has_perm("settings.manage"):
                continue
            default = DEFAULT_SETTINGS[k]
            if isinstance(default, bool):
                v = bool(v)
            elif isinstance(default, int):
                v = to_int(v, default)
                # سنووری بەهاکان — بەهای هەڵە (بۆ نموونە 0 یان سالب) نابێت باکئەپ تێکبدات
                lo, hi = SETTING_LIMITS.get(k, (None, None))
                if lo is not None:
                    v = max(lo, min(hi, v))
            elif isinstance(default, list) and isinstance(v, str):
                v = [x.strip() for x in v.splitlines() if x.strip()]
            set_setting(k, v, con)
            changed[k] = v
    audit("update", "settings", None, changed)
    return get_settings()


def _logo_path():
    folder = current_app.config["PATHS"].branding
    for f in os.listdir(folder):
        if f.startswith("logo."):
            return os.path.join(folder, f)
    return None


@bp.get("/branding/logo")
def get_logo():
    p = _logo_path()
    if not p:
        return jsonify(error="not_found"), 404
    return send_file(p, max_age=0)


@bp.post("/branding/logo")
@require("settings.manage")
def upload_logo():
    f = request.files.get("file")
    if not f:
        return jsonify(error="no_file"), 400
    ext = os.path.splitext(f.filename or "")[1].lower()
    if ext not in IMAGE_EXTENSIONS - {".svg"}:
        return jsonify(error="invalid_image"), 400
    old = _logo_path()
    if old:
        os.remove(old)
    f.save(os.path.join(current_app.config["PATHS"].branding, "logo" + ext))
    audit("update", "logo")
    return jsonify(ok=True)


@bp.delete("/branding/logo")
@require("settings.manage")
def delete_logo():
    p = _logo_path()
    if p:
        os.remove(p)
    return jsonify(ok=True)


# ------------------------------------------------------------------ audit
@bp.get("/audit")
@require("audit.view")
def list_audit():
    a = request.args
    where, params = ["1=1"], []
    if a.get("entity"):
        where.append("entity=?")
        params.append(a["entity"])
    if a.get("entity_id"):
        where.append("entity_id=?")
        params.append(to_int(a["entity_id"]))
    if a.get("user_id"):
        where.append("user_id=?")
        params.append(to_int(a["user_id"]))
    if a.get("action"):
        where.append("action=?")
        params.append(a["action"])
    if a.get("date_from"):
        where.append("created_at >= ?")
        params.append((try_parse_date(a["date_from"]) or a["date_from"]))
    if a.get("date_to"):
        where.append("created_at <= ?")
        params.append((try_parse_date(a["date_to"]) or a["date_to"]) + " 23:59:59")
    if a.get("q"):
        where.append("(details LIKE ? OR username LIKE ?)")
        params += [f"%{a['q']}%"] * 2
    page = max(1, to_int(a.get("page"), 1))
    size = min(200, max(1, to_int(a.get("page_size"), 50)))
    w = " AND ".join(where)
    total = scalar(f"SELECT COUNT(*) FROM audit_log WHERE {w}", params)
    items = rows(f"SELECT * FROM audit_log WHERE {w} ORDER BY id DESC LIMIT ? OFFSET ?", params + [size, (page - 1) * size])
    return jsonify(items=items, total=total, page=page, page_size=size)


@bp.get("/report-history/<int:rid>")
@require("reports.view")
def report_history(rid):
    return jsonify(items=rows(
        "SELECT id,username,action,details,created_at FROM audit_log WHERE entity IN ('report','attachment') AND (entity_id=? OR details LIKE ?) ORDER BY id DESC LIMIT 200",
        (rid, f'%"report_id": {rid}%')))
