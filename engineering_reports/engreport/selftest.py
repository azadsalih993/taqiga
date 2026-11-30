"""End-to-end self test:  EngReport.exe --selftest

Runs entirely inside a temporary folder with a sample TEST project, so the
user's real database is never touched.  Exit code 0 = all checks passed."""
from __future__ import annotations

import os
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path


def run(out_dir: str | None = None) -> int:
    tmp = Path(tempfile.mkdtemp(prefix="engreport-selftest-"))
    from . import paths
    paths.set_data_dir(tmp / "data")
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    out = Path(out_dir) if out_dir else tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    results: list[tuple[str, bool, str]] = []

    def check(name, fn):
        t0 = time.time()
        try:
            msg = fn() or ""
            results.append((name, True, f"{msg} ({time.time() - t0:.1f}s)"))
        except Exception as e:  # noqa: BLE001
            results.append((name, False, f"{e}\n{traceback.format_exc()}"))

    from .qt_runtime import ensure_gui
    app = ensure_gui()
    from . import attachments, backup, export_docx, export_pdf, notifications, numbering, sample, search
    from . import progress as pg
    from .db import Database, DuplicateError
    db = Database()
    ctx = {}

    def t_sample():
        ctx.update(sample.build(db, tmp / "work"))
        return f"project {ctx['project_id']}, reports {ctx['report_ids']}"
    check("project registration + sample data", t_sample)

    def t_edit_project():
        pid = ctx["project_id"]
        before = [db.get_report(r)["updated_at"] for r in ctx["report_ids"]]
        db.update_project(pid, {"contractor": "جێبەجێکاری نوێ"})
        assert db.get_project(pid)["contractor"] == "جێبەجێکاری نوێ"
        assert before == [db.get_report(r)["updated_at"] for r in ctx["report_ids"]], "reports changed"
    check("project editing keeps reports", t_edit_project)

    def t_numbering():
        nums = [db.get_report(r)["report_number"] for r in ctx["report_ids"]]
        assert len(set(nums)) == len(nums), nums
        assert nums[0].startswith("REP-2026-"), nums
        try:
            db.create_report(ctx["project_id"], "2026-01")
            raise AssertionError("duplicate month allowed")
        except DuplicateError:
            pass
        rid = db.create_report(ctx["project_id"], "2026-04", {"report_date": "2026-04-28"},
                               number="REP-2026-050", overridden=True)
        nxt = numbering.next_number(db, 2026)[0]
        assert nxt == "REP-2026-051", nxt
        try:
            db.change_report_number(ctx["report_ids"][0], "REP-2026-050")
            raise AssertionError("duplicate number allowed")
        except DuplicateError:
            pass
        db.soft_delete("reports", rid)
        assert numbering.next_number(db, 2026)[0] == "REP-2026-051"
        return f"{nums} next={nxt}"
    check("automatic report numbering", t_numbering)

    def t_progress():
        p3 = pg.compute_for_report(db, ctx["report_ids"][2])
        assert p3.previous == 10.0 and p3.actual == 15.0 and p3.monthly == 5.0, p3
        assert p3.planned == 20.0 and p3.variance == -5.0 and p3.remaining_work == 85.0, p3
        assert p3.status == pg.GREEN, p3.status
        pid2 = db.create_project({"name": "بێ خشتە", "start_date": "2026-01-01", "end_date": "2026-12-31"})
        r = db.create_report(pid2, "2026-03", {"actual_pct": 3})
        assert pg.compute_for_report(db, r).status == pg.GRAY, "classified without baseline"
        return f"planned={p3.planned} actual={p3.actual} var={p3.variance}"
    check("progress calculations", t_progress)

    def t_dup():
        new = db.duplicate_report(ctx["report_ids"][2], "2026-05")
        assert db.get_items(new, "ongoing") and not db.get_items(new, "completed")
        assert db.get_report(ctx["report_ids"][2])["month"] == "2026-03"
        ctx["dup"] = new
    check("duplicate previous month", t_dup)

    def t_word():
        rid = ctx["report_ids"][2]
        files = []
        for mode in ("complete", "full"):
            p = export_docx.build_report(db, rid, out / f"report_{mode}.docx", mode)
            files.append(p)
            with zipfile.ZipFile(p) as z:
                xml = z.read("word/document.xml").decode("utf8")
                media = [n for n in z.namelist() if n.startswith("word/media/")]
            assert "<w:bidi/>" in xml and "<w:bidiVisual/>" in xml, "RTL missing"
            for txt in ("بەڵگەی وێنەیی", "پوختەی جێبەجێکار", "کارە تەواوکراوەکان", "واژوو", "REP-2026-003",
                        "دواکەوتنی گەیاندنی ئاسن", "W-03"):
                assert txt in xml, f"missing {txt}"
            need = 5 if mode == "complete" else 7
            assert len(media) >= need, f"{mode}: only {len(media)} images"
        h = export_docx.build_history(db, ctx["project_id"], out / "history.docx")
        files.append(h)
        return ", ".join(f"{f.name} {f.stat().st_size // 1024}KB" for f in files)
    check("Word export (3 types) + images + RTL", t_word)

    def t_pdf():
        pdf, method = export_pdf.convert(out / "report_complete.docx", out / "report_complete.pdf",
                                         "REP", "Test", prefer="builtin")
        assert pdf.stat().st_size > 10000
        return method
    check("PDF export (built-in renderer)", t_pdf)

    def t_notes():
        n = notifications.compute(db)
        assert any(x["kind"] == "warning" for x in n), n
        assert search.search(db, "REP-2026-002"), "search"
        assert search.search(db, "W-02"), "warning search"
        return f"{len(n)} notifications"
    check("notifications + search", t_notes)

    def t_backup():
        b = backup.create_backup(db, tmp / "bk")
        backup.verify_backup(b)
        n_before = len(db.list_reports())
        db.soft_delete("projects", ctx["project_id"])
        assert len(db.list_reports()) < n_before
        new_db, safety = backup.restore_backup(Database, db, b)
        assert len(new_db.list_reports()) == n_before, "restore count"
        a = new_db.list_attachments("report", ctx["report_ids"][0])[0]
        assert attachments.stored_path(a["stored_name"]).exists(), "attachment file missing after restore"
        ctx["db"] = new_db
        return f"{b.name} restored, safety={safety.name}"
    check("backup & restore", t_backup)

    def t_gui():
        from PySide6.QtCore import Qt
        from .ui import theme
        from .ui.main_window import NAV, MainWindow
        app.setLayoutDirection(Qt.RightToLeft)
        app.setStyleSheet(theme.QSS)
        w = MainWindow(ctx.get("db") or db)
        for key, _, _ in NAV:
            if key in ("add_project",):
                w.open_project(None)
            elif key == "new_report":
                continue
            else:
                w.goto(key)
            app.processEvents()
        w.open_project(ctx["project_id"])
        w.open_report(ctx["report_ids"][2])
        ed = w.pages["report_editor"]
        ed.summary["summary_general"].setPlainText("نووسینی تاقیکردنەوە")
        assert ed.save(silent=True)
        assert w.db.get_report(ctx["report_ids"][2])["summary_general"] == "نووسینی تاقیکردنەوە"
        w.resize(1400, 900)
        w.goto("dashboard")
        app.processEvents()
        w.grab().save(str(out / "screenshot_dashboard.png"))
        w.open_report(ctx["report_ids"][2])
        app.processEvents()
        w.grab().save(str(out / "screenshot_report.png"))
        w.db.close()
        return "all pages opened"
    check("user interface (all pages)", t_gui)

    ok = all(r[1] for r in results)
    lines = [f"Engineering Report System self-test — {'PASSED' if ok else 'FAILED'}", f"output: {out}", ""]
    for name, passed, msg in results:
        lines.append(f"[{'OK' if passed else 'FAIL'}] {name}: {msg}")
    text = "\n".join(lines)
    (out / "selftest.txt").write_text(text, encoding="utf-8")
    try:
        print(text)
    except Exception:
        pass
    return 0 if ok else 1
