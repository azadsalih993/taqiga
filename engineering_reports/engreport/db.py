"""SQLite storage: schema, migrations and the data-access layer.

Design rules (requirements of the system):
* Nothing is ever overwritten: each monthly report is its own row; editing a
  project never touches its reports.
* Records are *soft deleted* (``deleted_at``) and can be restored from the
  recycle bin; permanent deletion is a separate, confirmed action.
* Report numbers are unique for ever (UNIQUE index, deleted rows included),
  so a number is never re-issued.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from . import paths

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS projects (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    code                 TEXT NOT NULL UNIQUE,
    name                 TEXT NOT NULL,
    project_number       TEXT DEFAULT '',
    contract_number      TEXT DEFAULT '',
    location             TEXT DEFAULT '',
    project_type         TEXT DEFAULT '',
    investor             TEXT DEFAULT '',
    contractor           TEXT DEFAULT '',
    consultant           TEXT DEFAULT '',
    supervising_engineer TEXT DEFAULT '',
    contract_value       REAL,
    currency             TEXT DEFAULT 'IQD',
    start_date           TEXT,
    end_date             TEXT,
    duration_days        INTEGER,
    status               TEXT NOT NULL DEFAULT 'active',
    description          TEXT DEFAULT '',
    specifications       TEXT DEFAULT '',
    baseline_mode        TEXT NOT NULL DEFAULT 'table',
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL,
    deleted_at           TEXT
);

CREATE TABLE IF NOT EXISTS project_extensions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id    INTEGER NOT NULL REFERENCES projects(id),
    days          INTEGER NOT NULL DEFAULT 0,
    approval_date TEXT,
    reference     TEXT DEFAULT '',
    reason        TEXT DEFAULT '',
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS project_schedule (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    month       TEXT NOT NULL,
    planned_pct REAL NOT NULL,
    note        TEXT DEFAULT '',
    UNIQUE(project_id, month)
);

CREATE TABLE IF NOT EXISTS milestones (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    title      TEXT NOT NULL,
    kind       TEXT NOT NULL DEFAULT 'milestone',
    due_date   TEXT,
    done       INTEGER NOT NULL DEFAULT 0,
    done_date  TEXT,
    notes      TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    deleted_at TEXT
);

CREATE TABLE IF NOT EXISTS reports (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id           INTEGER NOT NULL REFERENCES projects(id),
    report_number        TEXT NOT NULL,
    num_year             INTEGER,
    num_seq              INTEGER,
    number_overridden    INTEGER NOT NULL DEFAULT 0,
    month                TEXT NOT NULL,
    report_date          TEXT,
    prep_date            TEXT,
    engineer             TEXT DEFAULT '',
    status               TEXT NOT NULL DEFAULT 'draft',
    summary_general      TEXT DEFAULT '',
    summary_status       TEXT DEFAULT '',
    summary_developments TEXT DEFAULT '',
    summary_assessment   TEXT DEFAULT '',
    planned_pct          REAL,
    actual_pct           REAL,
    prev_pct             REAL,
    quality_inspection   TEXT DEFAULT '',
    quality_violations   TEXT DEFAULT '',
    quality_materials    TEXT DEFAULT '',
    quality_safety       TEXT DEFAULT '',
    quality_corrective   TEXT DEFAULT '',
    rec_engineer         TEXT DEFAULT '',
    rec_decisions        TEXT DEFAULT '',
    rec_requests         TEXT DEFAULT '',
    rec_approvals        TEXT DEFAULT '',
    final_condition      TEXT DEFAULT '',
    final_on_schedule    TEXT DEFAULT '',
    final_critical       TEXT DEFAULT '',
    final_remarks        TEXT DEFAULT '',
    photo_placement      TEXT NOT NULL DEFAULT 'inline',
    photo_layout         TEXT NOT NULL DEFAULT 'grid2',
    supervisor_name      TEXT DEFAULT '',
    approver_name        TEXT DEFAULT '',
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL,
    deleted_at           TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_reports_number ON reports(report_number COLLATE NOCASE);
CREATE UNIQUE INDEX IF NOT EXISTS ux_reports_project_month
    ON reports(project_id, month) WHERE deleted_at IS NULL;

CREATE TABLE IF NOT EXISTS report_items (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL REFERENCES reports(id),
    section   TEXT NOT NULL,
    sort      INTEGER NOT NULL DEFAULT 0,
    data      TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ix_items_report ON report_items(report_id, section, sort);

CREATE TABLE IF NOT EXISTS warnings (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id        INTEGER NOT NULL REFERENCES projects(id),
    report_id         INTEGER REFERENCES reports(id),
    warning_no        TEXT DEFAULT '',
    warning_date      TEXT,
    subject           TEXT DEFAULT '',
    recipient         TEXT DEFAULT '',
    description       TEXT DEFAULT '',
    corrective_action TEXT DEFAULT '',
    deadline          TEXT,
    response_status   TEXT NOT NULL DEFAULT 'pending',
    response_date     TEXT,
    response_notes    TEXT DEFAULT '',
    created_at        TEXT NOT NULL,
    updated_at        TEXT NOT NULL,
    deleted_at        TEXT
);

CREATE TABLE IF NOT EXISTS attachments (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_type        TEXT NOT NULL,
    owner_id          INTEGER NOT NULL,
    project_id        INTEGER REFERENCES projects(id),
    category          TEXT NOT NULL DEFAULT 'site_photo',
    original_name     TEXT NOT NULL,
    stored_name       TEXT NOT NULL,
    ext               TEXT DEFAULT '',
    is_image          INTEGER NOT NULL DEFAULT 0,
    width             INTEGER,
    height            INTEGER,
    size_bytes        INTEGER,
    sha256            TEXT,
    photo_no          INTEGER,
    taken_date        TEXT,
    description       TEXT DEFAULT '',
    location          TEXT DEFAULT '',
    activity          TEXT DEFAULT '',
    caption           TEXT DEFAULT '',
    include_in_report INTEGER NOT NULL DEFAULT 1,
    placement         TEXT NOT NULL DEFAULT 'default',
    sort_order        INTEGER NOT NULL DEFAULT 0,
    created_at        TEXT NOT NULL,
    deleted_at        TEXT
);
CREATE INDEX IF NOT EXISTS ix_att_owner ON attachments(owner_type, owner_id);

CREATE TABLE IF NOT EXISTS activity_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ts         TEXT NOT NULL,
    project_id INTEGER,
    entity     TEXT NOT NULL,
    entity_id  INTEGER,
    action     TEXT NOT NULL,
    details    TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS dismissed_notifications (
    key TEXT PRIMARY KEY,
    ts  TEXT NOT NULL
);
"""

DEFAULT_SETTINGS = {
    "org_name_ku": "بەڕێوەبەرایەتی وەبەرهێنانی سلێمانی",
    "org_name_en": "Sulaymaniyah Investment Directorate",
    "org_parent_ku": "حکومەتی هەرێمی کوردستان — دەستەی وەبەرهێنان",
    "engineer_name": "",
    "engineer_title": "ئەندازیاری سەرپەرشتیار",
    "supervisor_name": "",
    "supervisor_title": "بەڕێوەبەری بەش",
    "approver_title": "بەڕێوەبەری گشتی",
    "report_prefix": "REP",
    "report_digits": "3",
    "override_pin": "",
    "report_font": "Arial",
    "report_font_size": "12",
    "minor_delay_threshold": "5",
    "serious_delay_threshold": "10",
    "deadline_warning_days": "30",
    "report_due_day": "10",
    "image_max_px": "2400",
    "image_quality": "92",
    "pdf_pages_in_appendix": "10",
    "auto_backup": "1",
    "auto_backup_keep": "15",
    "backup_dir": "",
    "logo_path": "",
}

PROJECT_FIELDS = [
    "name", "project_number", "contract_number", "location", "project_type",
    "investor", "contractor", "consultant", "supervising_engineer",
    "contract_value", "currency", "start_date", "end_date", "duration_days",
    "status", "description", "specifications", "baseline_mode",
]

REPORT_FIELDS = [
    "month", "report_date", "prep_date", "engineer", "status",
    "summary_general", "summary_status", "summary_developments", "summary_assessment",
    "planned_pct", "actual_pct", "prev_pct",
    "quality_inspection", "quality_violations", "quality_materials",
    "quality_safety", "quality_corrective",
    "rec_engineer", "rec_decisions", "rec_requests", "rec_approvals",
    "final_condition", "final_on_schedule", "final_critical", "final_remarks",
    "photo_placement", "photo_layout", "supervisor_name", "approver_name",
]

WARNING_FIELDS = [
    "project_id", "report_id", "warning_no", "warning_date", "subject", "recipient",
    "description", "corrective_action", "deadline", "response_status",
    "response_date", "response_notes",
]

ATTACHMENT_META_FIELDS = [
    "category", "photo_no", "taken_date", "description", "location", "activity",
    "caption", "include_in_report", "placement", "sort_order",
]

# Sections stored in report_items (unlimited rows each)
ITEM_SECTIONS = ("completed", "ongoing", "delays", "plan")


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class DuplicateError(ValueError):
    pass


class Database:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else paths.db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        self.conn.execute("PRAGMA synchronous = NORMAL")
        self._migrate()

    # ------------------------------------------------------------------ core
    def _migrate(self) -> None:
        with self.lock:
            ver = self.conn.execute("PRAGMA user_version").fetchone()[0]
            if ver < 1:
                self.conn.executescript(SCHEMA)
                self.conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            # future migrations: if ver < 2: ...
            for k, v in DEFAULT_SETTINGS.items():
                self.conn.execute(
                    "INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (k, v))
            self.conn.commit()

    def close(self) -> None:
        with self.lock:
            try:
                self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error:
                pass
            self.conn.close()

    def q(self, sql: str, params: Iterable[Any] = ()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, tuple(params)).fetchall()]

    def q1(self, sql: str, params: Iterable[Any] = ()) -> dict | None:
        with self.lock:
            r = self.conn.execute(sql, tuple(params)).fetchone()
            return dict(r) if r else None

    def exec(self, sql: str, params: Iterable[Any] = ()) -> int:
        with self.lock:
            cur = self.conn.execute(sql, tuple(params))
            self.conn.commit()
            return cur.lastrowid

    def integrity_ok(self) -> bool:
        return self.q1("PRAGMA integrity_check")["integrity_check"] == "ok"

    def log(self, entity: str, entity_id: int | None, action: str,
            details: str = "", project_id: int | None = None) -> None:
        self.exec("INSERT INTO activity_log(ts, project_id, entity, entity_id, action, details)"
                  " VALUES (?,?,?,?,?,?)", (now(), project_id, entity, entity_id, action, details))

    # -------------------------------------------------------------- settings
    def get_setting(self, key: str, default: str = "") -> str:
        r = self.q1("SELECT value FROM settings WHERE key=?", (key,))
        if r is None or r["value"] is None:
            return DEFAULT_SETTINGS.get(key, default)
        return r["value"]

    def get_float(self, key: str, default: float = 0.0) -> float:
        try:
            return float(self.get_setting(key))
        except (TypeError, ValueError):
            return default

    def set_setting(self, key: str, value: Any) -> None:
        self.exec("INSERT INTO settings(key, value) VALUES(?, ?) "
                  "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                  (key, "" if value is None else str(value)))

    def all_settings(self) -> dict[str, str]:
        out = dict(DEFAULT_SETTINGS)
        out.update({r["key"]: r["value"] for r in self.q("SELECT key, value FROM settings")})
        return out

    # -------------------------------------------------------------- projects
    def next_project_code(self) -> str:
        r = self.q1("SELECT MAX(CAST(SUBSTR(code, 5) AS INTEGER)) AS m FROM projects "
                    "WHERE code LIKE 'PRJ-%'")
        n = (r["m"] or 0) + 1
        return f"PRJ-{n:04d}"

    def create_project(self, data: dict) -> int:
        if not (data.get("name") or "").strip():
            raise ValueError("ناوی پڕۆژە پێویستە")
        with self.lock:
            code = self.next_project_code()
            vals = {f: data.get(f) for f in PROJECT_FIELDS}
            vals["status"] = vals["status"] or "active"
            vals["baseline_mode"] = vals["baseline_mode"] or "table"
            vals["currency"] = vals["currency"] or "IQD"
            ts = now()
            cols = ["code"] + PROJECT_FIELDS + ["created_at", "updated_at"]
            pid = self.exec(
                f"INSERT INTO projects({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                [code] + [vals[f] for f in PROJECT_FIELDS] + [ts, ts])
        self.log("project", pid, "create", data.get("name", ""), pid)
        return pid

    def update_project(self, pid: int, data: dict) -> None:
        if "name" in data and not (data.get("name") or "").strip():
            raise ValueError("ناوی پڕۆژە پێویستە")
        fields = [f for f in PROJECT_FIELDS if f in data]
        if not fields:
            return
        sets = ", ".join(f"{f}=?" for f in fields)
        self.exec(f"UPDATE projects SET {sets}, updated_at=? WHERE id=?",
                  [data[f] for f in fields] + [now(), pid])
        self.log("project", pid, "update", data.get("name", ""), pid)

    def get_project(self, pid: int) -> dict | None:
        return self.q1("SELECT * FROM projects WHERE id=?", (pid,))

    def list_projects(self, include_deleted: bool = False, status: str | None = None,
                      text: str = "") -> list[dict]:
        sql = "SELECT * FROM projects WHERE 1=1"
        params: list[Any] = []
        if not include_deleted:
            sql += " AND deleted_at IS NULL"
        if status:
            sql += " AND status=?"
            params.append(status)
        if text:
            like = f"%{text}%"
            sql += (" AND (name LIKE ? OR code LIKE ? OR project_number LIKE ? OR contract_number LIKE ?"
                    " OR contractor LIKE ? OR investor LIKE ? OR location LIKE ? OR consultant LIKE ?)")
            params += [like] * 8
        sql += " ORDER BY id DESC"
        return self.q(sql, params)

    def soft_delete(self, table: str, rid: int) -> None:
        assert table in ("projects", "reports", "warnings", "attachments", "milestones")
        self.exec(f"UPDATE {table} SET deleted_at=? WHERE id=?", (now(), rid))
        self.log(table[:-1], rid, "delete")

    def restore(self, table: str, rid: int) -> None:
        assert table in ("projects", "reports", "warnings", "attachments", "milestones")
        if table == "reports":
            r = self.q1("SELECT project_id, month FROM reports WHERE id=?", (rid,))
            clash = self.q1("SELECT id FROM reports WHERE project_id=? AND month=? AND "
                            "deleted_at IS NULL AND id<>?", (r["project_id"], r["month"], rid))
            if clash:
                raise DuplicateError("ڕاپۆرتێکی تر بۆ هەمان مانگ هەیە — ناتوانرێت بگەڕێندرێتەوە")
        self.exec(f"UPDATE {table} SET deleted_at=NULL WHERE id=?", (rid,))
        self.log(table[:-1], rid, "restore")

    def trash(self) -> list[dict]:
        out = []
        for r in self.q("SELECT id, code||' — '||name AS title, deleted_at FROM projects "
                        "WHERE deleted_at IS NOT NULL AND status<>'purged'"):
            out.append({"table": "projects", **r})
        for r in self.q("SELECT r.id, r.report_number||' — '||p.name||' ('||r.month||')' AS title, "
                        "r.deleted_at FROM reports r JOIN projects p ON p.id=r.project_id "
                        "WHERE r.deleted_at IS NOT NULL AND r.status<>'purged'"):
            out.append({"table": "reports", **r})
        for r in self.q("SELECT id, COALESCE(warning_no,'')||' — '||COALESCE(subject,'') AS title, "
                        "deleted_at FROM warnings WHERE deleted_at IS NOT NULL"):
            out.append({"table": "warnings", **r})
        for r in self.q("SELECT id, original_name AS title, deleted_at FROM attachments "
                        "WHERE deleted_at IS NOT NULL"):
            out.append({"table": "attachments", **r})
        for r in self.q("SELECT id, title, deleted_at FROM milestones WHERE deleted_at IS NOT NULL"):
            out.append({"table": "milestones", **r})
        out.sort(key=lambda x: x["deleted_at"] or "", reverse=True)
        return out

    def purge(self, table: str, rid: int) -> list[str]:
        """Permanently delete a record already in the recycle bin.
        Returns stored file names that the caller should remove from disk."""
        files: list[str] = []
        with self.lock:
            row = self.q1(f"SELECT deleted_at FROM {table} WHERE id=?", (rid,))
            if not row or not row["deleted_at"]:
                raise ValueError("تەنها تۆمارەکانی ناو سەبەتەی سڕاوەکان دەسڕدرێنەوە")
            c = self.conn
            if table == "attachments":
                files += [r["stored_name"] for r in self.q(
                    "SELECT stored_name FROM attachments WHERE id=?", (rid,))]
                c.execute("DELETE FROM attachments WHERE id=?", (rid,))
            elif table == "warnings":
                files += self._purge_attachments("warning", [rid])
                c.execute("DELETE FROM warnings WHERE id=?", (rid,))
            elif table == "milestones":
                c.execute("DELETE FROM milestones WHERE id=?", (rid,))
            elif table == "reports":
                files += self._purge_attachments("report", [rid])
                c.execute("UPDATE warnings SET report_id=NULL WHERE report_id=?", (rid,))
                c.execute("DELETE FROM report_items WHERE report_id=?", (rid,))
                # keep the number reserved: the row stays as a tombstone
                c.execute("UPDATE reports SET " + ", ".join(
                    f"{f}=NULL" for f in REPORT_FIELDS if f not in ("month", "status",
                                                                     "photo_placement", "photo_layout"))
                          + ", status='purged' WHERE id=?", (rid,))
            elif table == "projects":
                rids = [r["id"] for r in self.q("SELECT id FROM reports WHERE project_id=?", (rid,))]
                wids = [r["id"] for r in self.q("SELECT id FROM warnings WHERE project_id=?", (rid,))]
                files += self._purge_attachments("report", rids)
                files += self._purge_attachments("warning", wids)
                files += self._purge_attachments("project", [rid])
                files += [r["stored_name"] for r in self.q(
                    "SELECT stored_name FROM attachments WHERE project_id=?", (rid,))]
                c.execute("DELETE FROM attachments WHERE project_id=?", (rid,))
                c.execute("DELETE FROM warnings WHERE project_id=?", (rid,))
                for r_id in rids:
                    c.execute("DELETE FROM report_items WHERE report_id=?", (r_id,))
                # report rows are kept as tombstones so their numbers are never reused
                c.execute("UPDATE reports SET status='purged', deleted_at=COALESCE(deleted_at, ?)"
                          " WHERE project_id=?", (now(), rid))
                c.execute("DELETE FROM milestones WHERE project_id=?", (rid,))
                c.execute("DELETE FROM project_schedule WHERE project_id=?", (rid,))
                c.execute("DELETE FROM project_extensions WHERE project_id=?", (rid,))
                c.execute("UPDATE projects SET name='(سڕاوە)', status='purged', description='',"
                          " specifications='' WHERE id=?", (rid,))
            c.commit()
        self.log(table[:-1], rid, "purge")
        return files

    def _purge_attachments(self, owner_type: str, ids: list[int]) -> list[str]:
        if not ids:
            return []
        marks = ",".join("?" * len(ids))
        rows = self.q(f"SELECT stored_name FROM attachments WHERE owner_type=? AND owner_id IN ({marks})",
                      [owner_type] + ids)
        self.conn.execute(f"DELETE FROM attachments WHERE owner_type=? AND owner_id IN ({marks})",
                          [owner_type] + ids)
        return [r["stored_name"] for r in rows]

    # ------------------------------------------------- extensions & schedule
    def list_extensions(self, pid: int) -> list[dict]:
        return self.q("SELECT * FROM project_extensions WHERE project_id=? ORDER BY approval_date, id",
                      (pid,))

    def replace_extensions(self, pid: int, rows: list[dict]) -> None:
        with self.lock:
            self.conn.execute("DELETE FROM project_extensions WHERE project_id=?", (pid,))
            for r in rows:
                self.conn.execute(
                    "INSERT INTO project_extensions(project_id, days, approval_date, reference, reason,"
                    " created_at) VALUES (?,?,?,?,?,?)",
                    (pid, int(r.get("days") or 0), r.get("approval_date"), r.get("reference", ""),
                     r.get("reason", ""), now()))
            self.conn.commit()

    def total_extension_days(self, pid: int) -> int:
        r = self.q1("SELECT COALESCE(SUM(days),0) AS d FROM project_extensions WHERE project_id=?", (pid,))
        return int(r["d"])

    def list_schedule(self, pid: int) -> list[dict]:
        return self.q("SELECT * FROM project_schedule WHERE project_id=? ORDER BY month", (pid,))

    def replace_schedule(self, pid: int, rows: list[dict]) -> None:
        seen = set()
        with self.lock:
            self.conn.execute("DELETE FROM project_schedule WHERE project_id=?", (pid,))
            for r in rows:
                m = r.get("month")
                if not m or m in seen or r.get("planned_pct") in (None, ""):
                    continue
                seen.add(m)
                self.conn.execute(
                    "INSERT INTO project_schedule(project_id, month, planned_pct, note) VALUES (?,?,?,?)",
                    (pid, m, float(r["planned_pct"]), r.get("note", "")))
            self.conn.commit()

    # ------------------------------------------------------------ milestones
    def list_milestones(self, pid: int | None = None, include_done: bool = True) -> list[dict]:
        sql = ("SELECT m.*, p.name AS project_name FROM milestones m JOIN projects p ON p.id=m.project_id"
               " WHERE m.deleted_at IS NULL AND p.deleted_at IS NULL")
        params: list[Any] = []
        if pid:
            sql += " AND m.project_id=?"
            params.append(pid)
        if not include_done:
            sql += " AND m.done=0"
        return self.q(sql + " ORDER BY m.due_date", params)

    def save_milestone(self, data: dict, mid: int | None = None) -> int:
        f = ["project_id", "title", "kind", "due_date", "done", "done_date", "notes"]
        if mid:
            self.exec(f"UPDATE milestones SET {', '.join(x + '=?' for x in f)} WHERE id=?",
                      [data.get(x) for x in f] + [mid])
            return mid
        return self.exec(f"INSERT INTO milestones({','.join(f)}, created_at) VALUES "
                         f"({','.join('?' * len(f))}, ?)", [data.get(x) for x in f] + [now()])

    # --------------------------------------------------------------- reports
    def list_reports(self, pid: int | None = None, include_deleted: bool = False,
                     text: str = "", month_from: str = "", month_to: str = "",
                     status: str = "") -> list[dict]:
        sql = ("SELECT r.*, p.name AS project_name, p.code AS project_code, p.contractor, p.investor"
               " FROM reports r JOIN projects p ON p.id=r.project_id WHERE r.status<>'purged'")
        params: list[Any] = []
        if not include_deleted:
            sql += " AND r.deleted_at IS NULL AND p.deleted_at IS NULL"
        if pid:
            sql += " AND r.project_id=?"
            params.append(pid)
        if text:
            like = f"%{text}%"
            sql += (" AND (r.report_number LIKE ? OR p.name LIKE ? OR r.month LIKE ? OR r.engineer LIKE ?"
                    " OR p.contractor LIKE ? OR p.code LIKE ?)")
            params += [like] * 6
        if month_from:
            sql += " AND r.month>=?"
            params.append(month_from)
        if month_to:
            sql += " AND r.month<=?"
            params.append(month_to)
        if status:
            sql += " AND r.status=?"
            params.append(status)
        return self.q(sql + " ORDER BY r.month DESC, r.id DESC", params)

    def get_report(self, rid: int) -> dict | None:
        return self.q1("SELECT * FROM reports WHERE id=?", (rid,))

    def report_for_month(self, pid: int, month: str) -> dict | None:
        return self.q1("SELECT * FROM reports WHERE project_id=? AND month=? AND deleted_at IS NULL",
                       (pid, month))

    def previous_report(self, pid: int, month: str) -> dict | None:
        return self.q1("SELECT * FROM reports WHERE project_id=? AND month<? AND deleted_at IS NULL "
                       "AND status<>'purged' ORDER BY month DESC LIMIT 1", (pid, month))

    def number_exists(self, number: str, exclude_id: int | None = None) -> bool:
        r = self.q1("SELECT id FROM reports WHERE report_number=? COLLATE NOCASE AND id<>?",
                    (number.strip(), exclude_id or -1))
        return r is not None

    def create_report(self, pid: int, month: str, data: dict | None = None,
                      number: str | None = None, overridden: bool = False) -> int:
        from . import numbering
        data = dict(data or {})
        if not self.get_project(pid):
            raise ValueError("پڕۆژە نەدۆزرایەوە")
        if self.report_for_month(pid, month):
            raise DuplicateError(f"ڕاپۆرتی مانگی {month} بۆ ئەم پڕۆژەیە پێشتر دروستکراوە")
        with self.lock:
            report_date = data.get("report_date") or datetime.now().strftime("%Y-%m-%d")
            if number:
                number = number.strip()
                if self.number_exists(number):
                    raise DuplicateError(f"ژمارەی ڕاپۆرت {number} پێشتر بەکارهاتووە")
                year, seq = numbering.parse(number, self.get_setting("report_prefix"))
            else:
                try:
                    num_year = int(str(report_date)[:4])
                except ValueError:
                    num_year = datetime.now().year
                number, year, seq = numbering.next_number(self, num_year)
            data.setdefault("report_date", report_date)
            data.setdefault("prep_date", datetime.now().strftime("%Y-%m-%d"))
            data.setdefault("engineer", self.get_setting("engineer_name"))
            data.setdefault("supervisor_name", self.get_setting("supervisor_name"))
            data["month"] = month
            data.setdefault("status", "draft")
            data.setdefault("photo_placement", "inline")
            data.setdefault("photo_layout", "grid2")
            fields = [f for f in REPORT_FIELDS if f in data]
            ts = now()
            cols = ["project_id", "report_number", "num_year", "num_seq", "number_overridden"] + \
                fields + ["created_at", "updated_at"]
            rid = self.exec(
                f"INSERT INTO reports({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                [pid, number, year, seq, 1 if overridden else 0] + [data[f] for f in fields] + [ts, ts])
        self.log("report", rid, "create", number, pid)
        return rid

    def update_report(self, rid: int, data: dict) -> None:
        fields = [f for f in REPORT_FIELDS if f in data]
        if "month" in data:
            r = self.get_report(rid)
            clash = self.q1("SELECT id FROM reports WHERE project_id=? AND month=? AND deleted_at IS NULL"
                            " AND id<>?", (r["project_id"], data["month"], rid))
            if clash:
                raise DuplicateError(f"ڕاپۆرتی مانگی {data['month']} بۆ ئەم پڕۆژەیە هەیە")
        if not fields:
            return
        self.exec(f"UPDATE reports SET {', '.join(f + '=?' for f in fields)}, updated_at=? WHERE id=?",
                  [data[f] for f in fields] + [now(), rid])

    def change_report_number(self, rid: int, number: str) -> None:
        from . import numbering
        number = number.strip()
        if not number:
            raise ValueError("ژمارە بەتاڵە")
        if self.number_exists(number, rid):
            raise DuplicateError(f"ژمارەی ڕاپۆرت {number} پێشتر بەکارهاتووە")
        year, seq = numbering.parse(number, self.get_setting("report_prefix"))
        self.exec("UPDATE reports SET report_number=?, num_year=?, num_seq=?, number_overridden=1,"
                  " updated_at=? WHERE id=?", (number, year, seq, now(), rid))
        r = self.get_report(rid)
        self.log("report", rid, "renumber", number, r["project_id"])

    def get_items(self, rid: int, section: str) -> list[dict]:
        return [json.loads(r["data"]) for r in self.q(
            "SELECT data FROM report_items WHERE report_id=? AND section=? ORDER BY sort, id",
            (rid, section))]

    def set_items(self, rid: int, section: str, rows: list[dict]) -> None:
        assert section in ITEM_SECTIONS
        with self.lock:
            self.conn.execute("DELETE FROM report_items WHERE report_id=? AND section=?", (rid, section))
            for i, row in enumerate(rows):
                if not any(str(v).strip() for v in row.values() if v is not None):
                    continue
                self.conn.execute("INSERT INTO report_items(report_id, section, sort, data) VALUES (?,?,?,?)",
                                  (rid, section, i, json.dumps(row, ensure_ascii=False)))
            self.conn.commit()

    def duplicate_report(self, src_id: int, month: str) -> int:
        """New report for ``month`` pre-filled from ``src_id`` (the source is untouched)."""
        src = self.get_report(src_id)
        data = {f: src[f] for f in REPORT_FIELDS if f not in (
            "month", "report_date", "prep_date", "status", "planned_pct", "prev_pct")}
        # the previous cumulative becomes the start of the new month
        data["actual_pct"] = src["actual_pct"]
        rid = self.create_report(src["project_id"], month, data)
        for sec in ("ongoing", "delays", "plan"):
            self.set_items(rid, sec, self.get_items(src_id, sec))
        # unresolved delays carry over; completed works start empty for the new month
        self.log("report", rid, "duplicate", f"from {src['report_number']}", src["project_id"])
        return rid

    # -------------------------------------------------------------- warnings
    def list_warnings(self, pid: int | None = None, rid: int | None = None, text: str = "",
                      status: str = "", include_deleted: bool = False) -> list[dict]:
        sql = ("SELECT w.*, p.name AS project_name, r.report_number FROM warnings w "
               "JOIN projects p ON p.id=w.project_id LEFT JOIN reports r ON r.id=w.report_id WHERE 1=1")
        params: list[Any] = []
        if not include_deleted:
            sql += " AND w.deleted_at IS NULL AND p.deleted_at IS NULL"
        if pid:
            sql += " AND w.project_id=?"
            params.append(pid)
        if rid:
            sql += " AND w.report_id=?"
            params.append(rid)
        if status:
            sql += " AND w.response_status=?"
            params.append(status)
        if text:
            like = f"%{text}%"
            sql += " AND (w.warning_no LIKE ? OR w.subject LIKE ? OR w.recipient LIKE ? OR p.name LIKE ?)"
            params += [like] * 4
        return self.q(sql + " ORDER BY w.warning_date DESC, w.id DESC", params)

    def warnings_for_report(self, rid: int) -> list[dict]:
        """Warnings linked to the report, plus unlinked ones dated inside its month."""
        r = self.get_report(rid)
        return self.q(
            "SELECT * FROM warnings WHERE deleted_at IS NULL AND project_id=? AND "
            "(report_id=? OR (report_id IS NULL AND substr(warning_date,1,7)=?)) "
            "ORDER BY warning_date, id", (r["project_id"], rid, r["month"]))

    def save_warning(self, data: dict, wid: int | None = None) -> int:
        fields = [f for f in WARNING_FIELDS if f in data]
        if wid:
            self.exec(f"UPDATE warnings SET {', '.join(f + '=?' for f in fields)}, updated_at=? WHERE id=?",
                      [data[f] for f in fields] + [now(), wid])
            self.log("warning", wid, "update", data.get("warning_no", ""), data.get("project_id"))
            return wid
        ts = now()
        data.setdefault("response_status", "pending")
        fields = [f for f in WARNING_FIELDS if f in data]
        wid = self.exec(f"INSERT INTO warnings({','.join(fields)}, created_at, updated_at) VALUES "
                        f"({','.join('?' * len(fields))}, ?, ?)", [data[f] for f in fields] + [ts, ts])
        self.log("warning", wid, "create", data.get("warning_no", ""), data.get("project_id"))
        return wid

    def get_warning(self, wid: int) -> dict | None:
        return self.q1("SELECT * FROM warnings WHERE id=?", (wid,))

    def next_warning_no(self, pid: int) -> str:
        year = datetime.now().year
        r = self.q1("SELECT COUNT(*) AS c FROM warnings WHERE project_id=?", (pid,))
        p = self.get_project(pid)
        return f"W-{p['code'][4:] if p else '0'}-{year}-{r['c'] + 1:02d}"

    # ----------------------------------------------------------- attachments
    def list_attachments(self, owner_type: str | None = None, owner_id: int | None = None,
                         project_id: int | None = None, images_only: bool | None = None,
                         include_deleted: bool = False) -> list[dict]:
        sql = "SELECT * FROM attachments WHERE 1=1"
        params: list[Any] = []
        if not include_deleted:
            sql += " AND deleted_at IS NULL"
        if owner_type:
            sql += " AND owner_type=?"
            params.append(owner_type)
        if owner_id is not None:
            sql += " AND owner_id=?"
            params.append(owner_id)
        if project_id is not None:
            sql += " AND project_id=?"
            params.append(project_id)
        if images_only is True:
            sql += " AND is_image=1"
        elif images_only is False:
            sql += " AND is_image=0"
        return self.q(sql + " ORDER BY sort_order, photo_no, id", params)

    def get_attachment(self, aid: int) -> dict | None:
        return self.q1("SELECT * FROM attachments WHERE id=?", (aid,))

    def insert_attachment(self, data: dict) -> int:
        cols = list(data.keys()) + ["created_at"]
        return self.exec(f"INSERT INTO attachments({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                         list(data.values()) + [now()])

    def update_attachment(self, aid: int, data: dict) -> None:
        fields = [f for f in ATTACHMENT_META_FIELDS if f in data]
        if fields:
            self.exec(f"UPDATE attachments SET {', '.join(f + '=?' for f in fields)} WHERE id=?",
                      [data[f] for f in fields] + [aid])

    def next_photo_no(self, owner_type: str, owner_id: int) -> int:
        r = self.q1("SELECT MAX(photo_no) AS m FROM attachments WHERE owner_type=? AND owner_id=? "
                    "AND deleted_at IS NULL", (owner_type, owner_id))
        return (r["m"] or 0) + 1

    # -------------------------------------------------------------- activity
    def recent_activity(self, limit: int = 15) -> list[dict]:
        return self.q("SELECT a.*, p.name AS project_name FROM activity_log a "
                      "LEFT JOIN projects p ON p.id=a.project_id ORDER BY a.id DESC LIMIT ?", (limit,))

    # --------------------------------------------------------- notifications
    def dismissed(self) -> set[str]:
        return {r["key"] for r in self.q("SELECT key FROM dismissed_notifications")}

    def dismiss(self, key: str) -> None:
        self.exec("INSERT OR REPLACE INTO dismissed_notifications(key, ts) VALUES (?,?)", (key, now()))

    def undismiss_all(self) -> None:
        self.exec("DELETE FROM dismissed_notifications")
