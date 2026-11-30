"""Drive the real widgets: fill forms, click buttons, export through the UI."""
import importlib
from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

UI_MODULES = ["engreport.ui.widgets", "engreport.ui.projects", "engreport.ui.reports", "engreport.ui.admin",
              "engreport.ui.attachments_page", "engreport.ui.warnings_page", "engreport.ui.main_window",
              "engreport.ui.analysis"]


@pytest.fixture()
def win(db, qapp, monkeypatch, tmp_path):
    msgs = []
    for name in UI_MODULES:
        m = importlib.import_module(name)
        for fn, ret in (("ask", True), ("info", None), ("error", None), ("confirm_typed", True)):
            if hasattr(m, fn):
                monkeypatch.setattr(m, fn, lambda *a, _r=ret, _fn=fn, **k: msgs.append((_fn, a[-1] if a else "")) or _r)
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    from engreport.ui import main_window as mw
    monkeypatch.setattr(mw.MainWindow, "_done", lambda self, path, extra="": msgs.append(("done", str(path))))
    monkeypatch.setattr(mw.backup, "auto_backup", lambda db: None)
    from engreport.ui.theme import QSS
    qapp.setStyleSheet(QSS)
    w = mw.MainWindow(db)
    w.msgs = msgs
    yield w
    w.close()


def test_add_project_through_form(win, db):
    win.open_project(None)
    f = win.pages["project_form"]
    f.name.setText("پڕۆژەی فۆرم")
    f.contractor.setText("کۆمپانیا")
    f.start_date.set("2026-01-01")
    f.end_date.set("2026-06-30")
    assert f.duration_days.get() == 180
    f._gen_months()  # ask() patched -> linear fill
    assert len(f.sched.get_rows()) == 6
    f.ext.set_rows([{"days": 20, "approval_date": "2026-02-01", "reference": "R1", "reason": "x"}])
    f.ms.set_rows([{"title": "پشکنین", "kind": "پشکنین (Inspection)", "due_date": "2026-03-01", "done": "نەخێر"}])
    assert f.save()
    p = db.list_projects()[0]
    assert p["name"] == "پڕۆژەی فۆرم" and p["code"] == "PRJ-0001" and p["duration_days"] == 180
    assert len(db.list_schedule(p["id"])) == 6
    assert db.total_extension_days(p["id"]) == 20
    assert db.list_milestones(p["id"])[0]["kind"] == "inspection"
    # edit
    f.location.setText("سلێمانی")
    assert f.dirty and f.save()
    assert db.get_project(p["id"])["location"] == "سلێمانی"
    # validation
    win.open_project(None)
    assert not win.pages["project_form"].save()


def test_new_report_dialog_and_editor(win, db, monkeypatch):
    pid = db.create_project({"name": "P", "start_date": "2026-01-01", "end_date": "2026-12-31"})
    db.replace_schedule(pid, [{"month": "2026-01", "planned_pct": 10}, {"month": "2026-02", "planned_pct": 20}])
    from engreport.ui.reports import NewReportDialog
    d = NewReportDialog(win, pid)
    d.month.set("2026-01")
    d._update()
    assert d.ok.isEnabled()
    d._create()
    rid = d.created_id
    assert db.get_report(rid)["report_number"].startswith("REP-")
    d2 = NewReportDialog(win, pid)
    d2.month.set("2026-01")
    d2._update()
    assert not d2.ok.isEnabled()  # month already has a report -> never overwritten

    win.open_report(rid)
    ed = win.pages["report_editor"]
    ed.actual.setText("٨")  # Kurdish digits are converted
    assert ed.actual.get() == 8
    ed.summary["summary_general"].setPlainText("دۆخی گشتی")
    ed.quality["quality_safety"].setPlainText("سەلامەتی")
    ed.tables["completed"].set_rows([{"description": "کار", "quantity": 10, "unit": "m3", "percent": 100}])
    ed.tables["completed"].add_row({"description": "کاری دووەم"})
    ed._mark()
    assert ed.calc["planned"].text() == "10.00%"
    assert ed.calc["variance"].text() == "-2.00%"
    assert ed.save()
    r = db.get_report(rid)
    assert r["actual_pct"] == 8 and r["summary_general"] == "دۆخی گشتی" and r["quality_safety"] == "سەلامەتی"
    assert [x["description"] for x in db.get_items(rid, "completed")] == ["کار", "کاری دووەم"]

    # autosave timer path
    ed.final["final_remarks"].setPlainText("کۆتایی")
    assert ed.timer.isActive()
    ed.timer.timeout.emit()
    assert db.get_report(rid)["final_remarks"] == "کۆتایی"

    # month change to an existing month is refused
    d3 = NewReportDialog(win, pid)
    d3.month.set("2026-02")
    d3.blank.setChecked(True)
    d3._create()
    win.open_report(rid)
    ed.month.set("2026-02")
    assert not ed.save()
    assert db.get_report(rid)["month"] == "2026-01"


def test_exports_through_ui(win, db, sample, tmp_path, monkeypatch):
    out = tmp_path / "ui_out"
    out.mkdir()
    target = {"p": None}
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(target["p"]), "")))
    rid = sample["report_ids"][2]
    for mode, name in (("complete", "a.docx"), ("full", "b.docx")):
        target["p"] = out / name
        win.export_report(rid, mode)
        assert (out / name).stat().st_size > 20000
    target["p"] = out / "c.pdf"
    monkeypatch.setattr("engreport.export_pdf.word_update_and_convert", lambda *a, **k: False)
    monkeypatch.setattr("engreport.export_pdf.libreoffice_convert", lambda *a, **k: False)
    win.export_pdf(rid)
    assert (out / "c.pdf").read_bytes()[:4] == b"%PDF"
    target["p"] = out / "h.docx"
    win.export_history(sample["project_id"])
    assert (out / "h.docx").exists()
    assert sum(1 for m in win.msgs if m[0] == "done") == 4


def test_attachment_panel(win, db, sample, tmp_path):
    from engreport import sample as s
    from engreport.ui.attachments_page import AttachmentPanel
    rid = sample["report_ids"][0]
    panel = AttachmentPanel(win, "report", rid, sample["project_id"])
    n0 = panel.list.count()
    img = s.make_image(tmp_path / "new.png", 800, 600)
    panel.add_files([str(img), str(tmp_path / "missing.jpg")])
    assert panel.list.count() == n0 + 1
    assert any(m[0] == "error" for m in win.msgs)  # missing file reported, not silently ignored
    panel.list.setCurrentRow(panel.list.count() - 1)
    panel.caption.setText("ناونیشانی نوێ")
    panel.save_meta()
    aid = panel.current
    assert db.get_attachment(aid)["caption"] == "ناونیشانی نوێ"
    panel.move(-1)
    assert db.list_attachments("report", rid)[-2]["id"] == aid
    panel.delete()
    assert db.get_attachment(aid)["deleted_at"]


def test_warning_dialog(win, db, sample):
    from engreport.ui.warnings_page import WarningDialog
    d = WarningDialog(win, project_id=sample["project_id"], report_id=sample["report_ids"][2])
    d.subject.setText("ئاگادارکردنەوەی تاقیکردنەوە")
    d.deadline.set("2026-04-01")
    d._save()
    w = db.list_warnings(text="تاقیکردنەوە")[0]
    assert w["report_id"] == sample["report_ids"][2] and w["warning_no"]


def test_all_pages_and_dialogs(win, db, sample):
    for key in win.pages:
        if key in ("project_form", "report_editor"):
            continue
        win.goto(key)
    win.goto("compare", report_id=sample["report_ids"][2])
    assert win.pages["compare"].table.rowCount() > 5
    win.goto("archive", project_id=sample["project_id"])
    assert win.pages["archive"].tree.topLevelItem(0).childCount() == 3
    win.goto("progress", project_id=sample["project_id"])
    assert win.pages["progress"].hist.rowCount() == 3
    from engreport.ui.main_window import NotificationsDialog, SearchDialog
    sd = SearchDialog(win, "REP-2026-001")
    assert sd.list.count() >= 1
    nd = NotificationsDialog(win)
    assert nd.list.count() >= 1
    win.goto("settings")
    st = win.pages["settings"]
    st.f["engineer_name"].setText("ئەندازیار")
    st.save()
    assert db.get_setting("engineer_name") == "ئەندازیار"


def test_backup_page_and_restore(win, db, sample, tmp_path, monkeypatch):
    win.goto("backup")
    bp = win.pages["backup"]
    bp._backup(str(tmp_path / "bk"))
    zips = list((tmp_path / "bk").glob("*.zip"))
    assert zips
    db.soft_delete("projects", sample["project_id"])
    safety = win.restore_backup(zips[0])
    assert Path(safety).exists()
    assert len(win.db.list_reports()) == 3
    assert win.pages["dashboard"].db is win.db


def test_trash_restore_and_purge(win, db, sample):
    rid = sample["report_ids"][0]
    db.soft_delete("reports", rid)
    win.goto("settings")
    st = win.pages["settings"]
    assert st.trash.rowCount() == 1
    st.trash.setCurrentCell(0, 0)
    st._restore()
    assert not db.get_report(rid)["deleted_at"]
    db.soft_delete("reports", rid)
    st._trash()
    st.trash.setCurrentCell(0, 0)
    st._purge()
    assert db.get_report(rid)["status"] == "purged"


