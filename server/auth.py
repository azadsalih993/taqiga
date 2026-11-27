"""
ناسینەوە و دەسەڵاتەکان — Authentication & permissions.

بۆ زیادکردنی دەسەڵاتێکی نوێ: تەنها لە PERMISSIONS زیادی بکە، پاشان لە
ڕووکاری «بەکارهێنەران ← ڕۆڵەکان» دەتوانیت بیدەیت بە هەر ڕۆڵێک.
"""
import functools
import json

from flask import session, jsonify, request, g
from werkzeug.security import generate_password_hash, check_password_hash

from .db import row, execute, now

# کلیل : گروپ  (ناوەکان لە ڕووکار وەردەگێڕدرێن)
PERMISSIONS = {
    "dashboard.view": "general",
    "reports.view": "reports",
    "reports.create": "reports",
    "reports.edit": "reports",
    "reports.edit_final": "reports",
    "reports.delete": "reports",
    "reports.export": "reports",
    "reports.restore": "reports",
    "attachments.upload": "reports",
    "attachments.delete": "reports",
    "import.use": "reports",
    "cases.view": "cases",
    "cases.manage": "cases",
    "cases.close": "cases",
    "projects.view": "catalog",
    "projects.manage": "catalog",
    "tags.manage": "catalog",
    "testtypes.manage": "catalog",
    "criteria.manage": "catalog",
    "analytics.view": "analytics",
    "backup.create": "system",
    "backup.restore": "system",
    "settings.manage": "system",
    "users.manage": "system",
    "audit.view": "system",
}

SUPER_ADMIN = "super_admin"

DEFAULT_ROLES = [
    (SUPER_ADMIN, "سووپەر ئەدمین", "Super Admin", "المدير العام", list(PERMISSIONS)),
    ("admin", "ئەدمین", "Administrator", "مدير", [p for p in PERMISSIONS if p not in ("users.manage", "backup.restore")]),
    ("engineer", "ئەندازیار", "Engineer", "مهندس", [
        "dashboard.view", "reports.view", "reports.create", "reports.edit", "reports.export",
        "attachments.upload", "import.use", "projects.view", "analytics.view", "backup.create"]),
    ("technician", "تەکنیکار", "Lab Technician", "فني مختبر", [
        "dashboard.view", "reports.view", "reports.create", "reports.edit", "attachments.upload",
        "import.use", "projects.view"]),
    ("viewer", "تەماشاکەر", "Viewer", "مشاهد", ["dashboard.view", "reports.view", "projects.view", "analytics.view"]),
]


def hash_password(pw):
    return generate_password_hash(pw, method="pbkdf2:sha256:600000")


def verify_password(pw_hash, pw):
    return check_password_hash(pw_hash, pw)


def load_user(user_id):
    u = row(
        """SELECT u.*, r.key AS role_key, r.permissions AS role_permissions,
                  r.name_ku AS role_name_ku, r.name_en AS role_name_en, r.name_ar AS role_name_ar
           FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id=?""",
        (user_id,),
    )
    if not u:
        return None
    if u["role_key"] == SUPER_ADMIN:
        perms = set(PERMISSIONS)
    else:
        perms = set(json.loads(u["role_permissions"] or "[]"))
    u["permissions"] = sorted(perms)
    u.pop("password_hash", None)
    u.pop("role_permissions", None)
    return u


def current_user():
    if "user" in g:
        return g.user
    uid = session.get("uid")
    g.user = load_user(uid) if uid else None
    if g.user and not g.user["active"]:
        session.clear()
        g.user = None
    return g.user


def has_perm(perm):
    u = current_user()
    return bool(u) and (u["role_key"] == SUPER_ADMIN or perm in u["permissions"])


def login_required(fn):
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        if not current_user():
            return jsonify(error="auth_required"), 401
        return fn(*a, **kw)
    return wrapper


def require(*perms):
    """پێویستی بە یەکێک لەم دەسەڵاتانە هەیە."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            if not current_user():
                return jsonify(error="auth_required"), 401
            if not any(has_perm(p) for p in perms):
                return jsonify(error="forbidden", required=perms), 403
            return fn(*a, **kw)
        return wrapper
    return deco


def audit(action, entity=None, entity_id=None, details=None):
    u = current_user()
    execute(
        "INSERT INTO audit_log(user_id, username, action, entity, entity_id, details, ip, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (
            u["id"] if u else None,
            u["username"] if u else None,
            action,
            entity,
            entity_id,
            json.dumps(details, ensure_ascii=False) if details is not None else None,
            request.remote_addr if request else None,
            now(),
        ),
    )
