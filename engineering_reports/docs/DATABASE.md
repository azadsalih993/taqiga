# Local database structure (SQLite — `engreport.db`)

Single-file SQLite database (WAL mode, foreign keys on). Schema version in `PRAGMA user_version`;
migrations live in `engreport/db.py` (`_migrate`). Rows are **soft deleted** (`deleted_at`) and shown in the
recycle bin; permanent deletion keeps a tombstone row for reports so a report number is never issued twice.

| Table | Purpose | Key columns |
|---|---|---|
| `settings` | key/value settings | org names, engineer/supervisor, `report_prefix`, `override_pin`, report font, delay thresholds, backup options |
| `projects` | permanent project profile | `code` (PRJ-0001, unique), name, project/contract number, location, type, investor, contractor, consultant, supervising engineer, contract value/currency, start/end dates, duration, `status`, description, specifications, `baseline_mode` (table / linear / none) |
| `project_extensions` | approved extension periods | project_id, days, approval_date, reference, reason |
| `project_schedule` | approved planned-progress baseline | project_id, month (YYYY-MM), planned_pct — UNIQUE(project_id, month) |
| `milestones` | milestones, required inspections, deadlines | project_id, title, kind, due_date, done |
| `reports` | one monthly report | project_id, `report_number` (UNIQUE, case-insensitive, never reused), num_year/num_seq, number_overridden, month, dates, engineer, status (draft/submitted/approved), executive summary (4), planned/actual/prev %, quality (5), recommendations (4), final assessment (4), photo placement/layout, supervisor/approver — UNIQUE(project_id, month) among non-deleted rows |
| `report_items` | unlimited-row tables of a report | report_id, section (`completed` / `ongoing` / `delays` / `plan`), sort, data (JSON) |
| `warnings` | warnings & official notifications | project_id, report_id (optional), warning_no, date, subject, recipient, description, corrective action, deadline, response status/date/notes |
| `attachments` | photos & documents of a project / report / warning | owner_type, owner_id, category, original_name, stored_name (file under `files/`), is_image, size, sha256, photo_no, taken_date, description, location, activity, caption, include_in_report, placement, sort_order |
| `activity_log` | history of changes (dashboard "recent updates") | ts, project_id, entity, action, details |
| `dismissed_notifications` | notifications hidden by the user | key |

Files: attachments are copied into `files/YYYY/MM/<uuid>.<ext>`; originals are never modified.
Backups: ZIP with a consistent snapshot of the database (SQLite online-backup API), all files and `manifest.json`.
