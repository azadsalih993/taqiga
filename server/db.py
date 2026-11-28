"""
بنکەی داتا (SQLite) و سیستەمی Migration.

بۆ زیادکردنی گۆڕانکاری لە داهاتوو: تەنها migration ێکی نوێ لە کۆتایی لیستی
MIGRATIONS زیاد بکە. ژمارەی وەشان لە PRAGMA user_version هەڵدەگیرێت و
migration ـەکان بە شێوەیەکی خۆکار جێبەجێ دەکرێن.
"""
import json
import sqlite3
import threading
from datetime import datetime

from flask import g, current_app

_write_lock = threading.RLock()

MIGRATIONS = [
    # ---- v1: بنەڕەتی سیستەم ----
    """
    CREATE TABLE roles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT UNIQUE NOT NULL,
        name_ku TEXT, name_en TEXT, name_ar TEXT,
        permissions TEXT NOT NULL DEFAULT '[]',
        is_system INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    );
    CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        full_name TEXT,
        email TEXT,
        phone TEXT,
        role_id INTEGER NOT NULL REFERENCES roles(id),
        active INTEGER NOT NULL DEFAULT 1,
        lang TEXT DEFAULT 'ku',
        must_change_password INTEGER NOT NULL DEFAULT 0,
        last_login TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT
    );
    CREATE TABLE projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT,
        name TEXT NOT NULL,
        client TEXT,
        contractor TEXT,
        consultant TEXT,
        location TEXT,
        start_date TEXT,
        end_date TEXT,
        notes TEXT,
        active INTEGER NOT NULL DEFAULT 1,
        deleted_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT
    );
    CREATE TABLE test_types (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name_ku TEXT, name_en TEXT, name_ar TEXT,
        category TEXT,
        standard TEXT,
        description TEXT,
        color TEXT DEFAULT '#2563eb',
        active INTEGER NOT NULL DEFAULT 1,
        sort_order INTEGER NOT NULL DEFAULT 0,
        deleted_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT
    );
    CREATE TABLE test_fields (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        test_type_id INTEGER NOT NULL REFERENCES test_types(id) ON DELETE CASCADE,
        key TEXT NOT NULL,
        label_ku TEXT, label_en TEXT, label_ar TEXT,
        type TEXT NOT NULL DEFAULT 'text',
        unit TEXT,
        required INTEGER NOT NULL DEFAULT 0,
        options TEXT,             -- JSON: لیستی هەڵبژاردنەکان یان ستوونەکانی خشتە
        default_value TEXT,
        min_value REAL, max_value REAL,
        spec_min REAL, spec_max REAL,  -- سنووری قبوڵکردن (بۆ دیاریکردنی سەرکەوتن/شکست)
        decimals INTEGER,
        formula TEXT,
        help TEXT,
        section TEXT,
        width TEXT DEFAULT 'half',
        sort_order INTEGER NOT NULL DEFAULT 0,
        active INTEGER NOT NULL DEFAULT 1,
        UNIQUE(test_type_id, key)
    );
    CREATE TABLE tags (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name_ku TEXT, name_en TEXT, name_ar TEXT,
        color TEXT DEFAULT '#64748b',
        description TEXT,
        active INTEGER NOT NULL DEFAULT 1,
        deleted_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT
    );
    CREATE TABLE reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_no TEXT UNIQUE NOT NULL,
        test_type_id INTEGER NOT NULL REFERENCES test_types(id),
        project_id INTEGER REFERENCES projects(id),
        title TEXT,
        test_date TEXT,
        sample_date TEXT,
        sample_no TEXT,
        location TEXT,
        element TEXT,
        supplier TEXT,
        technician TEXT,
        status TEXT NOT NULL DEFAULT 'draft',     -- draft | final | archived
        result TEXT NOT NULL DEFAULT 'pending',   -- pass | fail | pending | na
        result_auto TEXT,
        notes TEXT,
        data TEXT NOT NULL DEFAULT '{}',
        field_snapshot TEXT NOT NULL DEFAULT '[]',
        type_snapshot TEXT,
        created_by INTEGER REFERENCES users(id),
        updated_by INTEGER REFERENCES users(id),
        created_at TEXT NOT NULL,
        updated_at TEXT,
        deleted_at TEXT,
        deleted_by INTEGER
    );
    CREATE INDEX idx_reports_type ON reports(test_type_id);
    CREATE INDEX idx_reports_project ON reports(project_id);
    CREATE INDEX idx_reports_date ON reports(test_date);
    CREATE INDEX idx_reports_deleted ON reports(deleted_at);
    CREATE TABLE report_tags (
        report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
        tag_id INTEGER NOT NULL REFERENCES tags(id),
        PRIMARY KEY (report_id, tag_id)
    );
    CREATE TABLE attachments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
        original_name TEXT NOT NULL,
        stored_path TEXT NOT NULL,
        mime TEXT,
        size INTEGER,
        sha256 TEXT,
        caption TEXT,
        is_source INTEGER NOT NULL DEFAULT 0,
        uploaded_by INTEGER,
        created_at TEXT NOT NULL,
        deleted_at TEXT
    );
    CREATE INDEX idx_att_report ON attachments(report_id);
    CREATE TABLE settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );
    CREATE TABLE counters (
        key TEXT PRIMARY KEY,
        value INTEGER NOT NULL
    );
    CREATE TABLE audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        username TEXT,
        action TEXT NOT NULL,
        entity TEXT,
        entity_id INTEGER,
        details TEXT,
        ip TEXT,
        created_at TEXT NOT NULL
    );
    CREATE INDEX idx_audit_entity ON audit_log(entity, entity_id);
    """,
    # ---- v2: ستانداردەکان، کەیسەکانی ڕشتنی کۆنکریت (هەڵواسراوەکان) ----
    """
    CREATE TABLE criteria (
        key TEXT PRIMARY KEY,
        grp TEXT NOT NULL,
        label_ku TEXT, label_en TEXT, label_ar TEXT,
        value REAL,
        default_value REAL,
        unit TEXT,
        source TEXT,
        description TEXT,
        sort_order INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT,
        updated_by TEXT
    );
    ALTER TABLE test_fields ADD COLUMN spec_min_ref TEXT;
    ALTER TABLE test_fields ADD COLUMN spec_max_ref TEXT;
    CREATE TABLE cases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        case_no TEXT UNIQUE NOT NULL,
        project_id INTEGER REFERENCES projects(id),
        pour_date TEXT NOT NULL,
        element TEXT,
        location TEXT,
        spec_strength REAL,
        volume REAL,
        supplier TEXT,
        cube_id TEXT,
        notes TEXT,
        designer_name TEXT,
        designer_date TEXT,
        designer_decision TEXT,
        designer_opinion TEXT,
        closed_at TEXT,
        closed_by TEXT,
        closure_note TEXT,
        created_by INTEGER,
        created_at TEXT NOT NULL,
        updated_at TEXT,
        deleted_at TEXT
    );
    CREATE INDEX idx_cases_pour ON cases(pour_date);
    CREATE TABLE case_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        case_id INTEGER NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
        event TEXT NOT NULL,
        details TEXT,
        username TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE case_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        case_id INTEGER NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
        original_name TEXT NOT NULL,
        stored_path TEXT NOT NULL,
        mime TEXT,
        size INTEGER,
        sha256 TEXT,
        caption TEXT,
        uploaded_by INTEGER,
        created_at TEXT NOT NULL,
        deleted_at TEXT
    );
    ALTER TABLE reports ADD COLUMN case_id INTEGER REFERENCES cases(id);
    ALTER TABLE reports ADD COLUMN criteria_snapshot TEXT;
    CREATE INDEX idx_reports_case ON reports(case_id);
    """,
    # ---- v3: تاوەر/بەشەکانی پڕۆژە + زانیاری سەرپەرشتی لە سەرەی ڕاپۆرت ----
    """
    CREATE TABLE project_parts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        kind TEXT NOT NULL DEFAULT 'tower',      -- tower | branch | other
        name TEXT NOT NULL,
        notes TEXT,
        active INTEGER NOT NULL DEFAULT 1,
        sort_order INTEGER NOT NULL DEFAULT 0,
        deleted_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT
    );
    CREATE INDEX idx_parts_project ON project_parts(project_id);
    ALTER TABLE projects ADD COLUMN supervisor_company TEXT;
    ALTER TABLE projects ADD COLUMN design_office TEXT;
    ALTER TABLE projects ADD COLUMN supervisor_engineer TEXT;
    ALTER TABLE projects ADD COLUMN office_engineer TEXT;
    UPDATE projects SET design_office = consultant WHERE COALESCE(consultant, '') != '';
    ALTER TABLE reports ADD COLUMN part_id INTEGER REFERENCES project_parts(id);
    ALTER TABLE reports ADD COLUMN supervisor_company TEXT;
    ALTER TABLE reports ADD COLUMN design_office TEXT;
    ALTER TABLE reports ADD COLUMN supervisor_engineer TEXT;
    ALTER TABLE reports ADD COLUMN office_engineer TEXT;
    CREATE INDEX idx_reports_part ON reports(part_id);
    ALTER TABLE cases ADD COLUMN part_id INTEGER REFERENCES project_parts(id);
    """,
    # ---- v4: لیستی بەهاکان (بڕگە، کۆمپانیا، ئەندازیار...) بۆ لیستی هەڵبژاردن ----
    """
    CREATE TABLE lookup_values (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,
        value TEXT NOT NULL,
        project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
        created_at TEXT NOT NULL,
        UNIQUE(kind, value)
    );
    """,
    # ---- v5: چالاک/ناچالاک/سڕینەوەی بەهاکانی لیست + ناوی تاقیگە ----
    """
    ALTER TABLE lookup_values ADD COLUMN active INTEGER NOT NULL DEFAULT 1;
    ALTER TABLE lookup_values ADD COLUMN deleted_at TEXT;
    ALTER TABLE lookup_values ADD COLUMN updated_at TEXT;
    ALTER TABLE reports ADD COLUMN lab_name TEXT;
    """,
    # ---- v6 (نموونە بۆ داهاتوو) ----
    # "ALTER TABLE reports ADD COLUMN weather TEXT;",
]


def now():
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def connect(path):
    con = sqlite3.connect(path, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    # FULL: لە کاتی بڕانی کارەبا هیچ گۆڕانکارییەکی پاشەکەوتکراو نافەوتێت (کەمێک هێواشتر، بەڵام سەلامەتتر)
    con.execute("PRAGMA synchronous = FULL")
    con.execute("PRAGMA busy_timeout = 30000")
    return con


def migrate(path):
    con = connect(path)
    try:
        ver = con.execute("PRAGMA user_version").fetchone()[0]
        for i, script in enumerate(MIGRATIONS[ver:], start=ver + 1):
            con.executescript("BEGIN;" + script + f"; PRAGMA user_version = {i}; COMMIT;")
        return con.execute("PRAGMA user_version").fetchone()[0]
    finally:
        con.close()


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["PATHS"].db)
    return g.db


def close_db(_exc=None):
    con = g.pop("db", None)
    if con is not None:
        con.close()


def rows(sql, params=()):
    return [dict(r) for r in get_db().execute(sql, params).fetchall()]


def row(sql, params=()):
    r = get_db().execute(sql, params).fetchone()
    return dict(r) if r else None


def scalar(sql, params=()):
    r = get_db().execute(sql, params).fetchone()
    return r[0] if r else None


def execute(sql, params=()):
    with _write_lock:
        con = get_db()
        cur = con.execute(sql, params)
        con.commit()
        return cur.lastrowid


class transaction:
    """with transaction() as con: ... — هەموو گۆڕانکارییەکان پێکەوە یان هیچیان."""

    def __enter__(self):
        _write_lock.acquire()
        self.con = get_db()
        self.con.execute("BEGIN")
        return self.con

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None:
                self.con.commit()
            else:
                self.con.rollback()
        finally:
            _write_lock.release()
        return False


def get_setting(key, default=None):
    v = scalar("SELECT value FROM settings WHERE key=?", (key,))
    if v is None:
        return default
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return v


def set_setting(key, value, con=None):
    sql = "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value"
    params = (key, json.dumps(value, ensure_ascii=False))
    if con is not None:
        con.execute(sql, params)
    else:
        execute(sql, params)


def next_counter(con, key):
    con.execute(
        "INSERT INTO counters(key,value) VALUES(?,1) ON CONFLICT(key) DO UPDATE SET value=value+1", (key,)
    )
    return con.execute("SELECT value FROM counters WHERE key=?", (key,)).fetchone()[0]
