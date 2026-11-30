import pytest

from engreport import backup, numbering, notifications, search
from engreport import progress as pg
from engreport.db import DuplicateError


def test_project_create_edit_keeps_reports(db):
    pid = db.create_project({"name": "A", "start_date": "2026-01-01", "end_date": "2026-12-31"})
    assert db.get_project(pid)["code"] == "PRJ-0001"
    assert db.create_project({"name": "B"}) and db.get_project(2)["code"] == "PRJ-0002"
    rid = db.create_report(pid, "2026-01", {"actual_pct": 5})
    before = db.get_report(rid)
    db.update_project(pid, {"name": "A2", "contractor": "X"})
    assert db.get_report(rid) == before
    with pytest.raises(ValueError):
        db.create_project({"name": "  "})


def test_numbering_unique_and_override(db):
    pid = db.create_project({"name": "A"})
    nums = [db.get_report(db.create_report(pid, f"2026-0{m}", {"report_date": f"2026-0{m}-01"}))["report_number"]
            for m in range(1, 4)]
    assert nums == ["REP-2026-001", "REP-2026-002", "REP-2026-003"]
    with pytest.raises(DuplicateError):
        db.create_report(pid, "2026-01")
    with pytest.raises(DuplicateError):
        db.create_report(pid, "2026-05", number="rep-2026-002")  # case-insensitive
    rid = db.create_report(pid, "2026-05", {"report_date": "2026-05-01"}, number="REP-2026-020", overridden=True)
    assert numbering.next_number(db, 2026)[0] == "REP-2026-021"
    db.soft_delete("reports", rid)
    assert numbering.next_number(db, 2026)[0] == "REP-2026-021"  # deleted numbers never reused
    assert numbering.next_number(db, 2027)[0] == "REP-2027-001"
    db.set_setting("report_prefix", "MR")
    assert numbering.next_number(db, 2026)[0] == "MR-2026-021"  # yearly sequence continues


def test_progress_engine(db):
    pid = db.create_project({"name": "A", "start_date": "2026-01-01", "end_date": "2026-12-31",
                             "baseline_mode": "table"})
    db.replace_schedule(pid, [{"month": "2026-01", "planned_pct": 10}, {"month": "2026-04", "planned_pct": 40}])
    r1 = db.create_report(pid, "2026-01", {"actual_pct": 9, "prev_pct": 0})
    r2 = db.create_report(pid, "2026-02", {"actual_pct": 14})
    p2 = pg.compute_for_report(db, r2)
    assert p2.planned == 20.0 and p2.planned_source == "interpolated"
    assert p2.previous == 9 and p2.monthly == 5 and p2.variance == -6 and p2.remaining_work == 86
    assert p2.status == pg.YELLOW
    db.update_report(r2, {"actual_pct": 8})
    assert pg.compute_for_report(db, r2).status == pg.RED
    db.update_report(r2, {"planned_pct": 12})  # value typed in the report overrides the baseline
    p = pg.compute_for_report(db, r2)
    assert p.planned_source == "report" and p.variance == -4 and p.status == pg.GREEN
    db.update_report(r1, {"actual_pct": 100})
    assert pg.compute_for_report(db, r1).status == pg.BLUE


def test_no_baseline_is_not_classified_as_delayed(db):
    pid = db.create_project({"name": "A", "start_date": "2026-01-01", "end_date": "2026-12-31",
                             "baseline_mode": "table"})
    r = db.create_report(pid, "2026-06", {"actual_pct": 1})
    p = pg.compute_for_report(db, r)
    assert p.status == pg.GRAY and p.planned is None
    db.update_project(pid, {"baseline_mode": "linear"})
    p = pg.compute_for_report(db, r)
    assert p.planned_source == "linear" and p.status == pg.RED


def test_extension_and_expired_contract(db):
    pid = db.create_project({"name": "A", "start_date": "2025-01-01", "end_date": "2025-06-30",
                             "baseline_mode": "linear"})
    db.replace_extensions(pid, [{"days": 30}, {"days": 15}])
    assert db.total_extension_days(pid) == 45
    r = db.create_report(pid, "2026-01", {"actual_pct": 99, "report_date": "2026-01-31"})
    p = pg.compute_for_report(db, r)
    assert str(p.revised_end) == "2025-08-14" and p.remaining_days < 0 and p.status == pg.RED


def test_duplicate_report_does_not_touch_source(db):
    pid = db.create_project({"name": "A"})
    src = db.create_report(pid, "2026-01", {"actual_pct": 10, "summary_general": "x"})
    db.set_items(src, "completed", [{"description": "a"}])
    db.set_items(src, "delays", [{"problem": "p"}])
    before = db.get_report(src)
    new = db.duplicate_report(src, "2026-02")
    assert db.get_report(src) == before
    r = db.get_report(new)
    assert r["summary_general"] == "x" and r["report_number"] != before["report_number"]
    assert db.get_items(new, "completed") == [] and db.get_items(new, "delays") == [{"problem": "p"}]
    with pytest.raises(DuplicateError):
        db.duplicate_report(src, "2026-02")


def test_soft_delete_restore_purge(db):
    pid = db.create_project({"name": "A"})
    rid = db.create_report(pid, "2026-01")
    db.soft_delete("reports", rid)
    assert db.list_reports() == []
    assert any(t["table"] == "reports" for t in db.trash())
    db.restore("reports", rid)
    assert len(db.list_reports()) == 1
    db.soft_delete("reports", rid)
    num = db.get_report(rid)["report_number"]
    db.purge("reports", rid)
    assert db.number_exists(num)  # tombstone keeps the number reserved
    assert not any(t["table"] == "reports" for t in db.trash())
    with pytest.raises(ValueError):
        db.purge("projects", pid)  # not in recycle bin


def test_backup_restore_roundtrip(db, sample, tmp_path):
    from engreport import attachments
    from engreport.db import Database
    b = backup.create_backup(db, tmp_path / "bk")
    m = backup.verify_backup(b)
    assert m["counts"]["reports"] == 3
    db.soft_delete("projects", sample["project_id"])
    new, safety = backup.restore_backup(Database, db, b)
    try:
        assert len(new.list_reports()) == 3 and safety.exists()
        for a in new.list_attachments():
            assert attachments.stored_path(a["stored_name"]).exists()
    finally:
        new.close()


def test_verify_rejects_garbage(tmp_path):
    import zipfile
    z = tmp_path / "x.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("a.txt", "x")
    with pytest.raises(ValueError):
        backup.verify_backup(z)


def test_notifications_and_search(db, sample):
    n = notifications.compute(db)
    kinds = {x["kind"] for x in n}
    assert "warning" in kinds or "pending" in kinds
    assert "missing_report" in kinds  # months after March have no report
    key = n[0]["key"]
    db.dismiss(key)
    assert key not in {x["key"] for x in notifications.compute(db)}
    assert {r["type"] for r in search.search(db, "REP-2026")} == {"report"}
    assert search.search(db, "TEST-001")[0]["type"] == "project"
    assert search.search(db, "C-TEST-2026")[0]["type"] == "project"


def test_attachment_exif_and_quality(db, sample):
    from engreport import attachments
    a = db.list_attachments("report", sample["report_ids"][0], images_only=True)[0]
    stream, w, h = attachments.export_image_bytes(a, 2400, 92)
    assert max(w, h) == 2400 and stream.getbuffer().nbytes > 1000
    small = [x for x in db.list_attachments("report", sample["report_ids"][0], images_only=True) if x["width"] == 1200][0]
    _, w2, h2 = attachments.export_image_bytes(small, 2400, 92)
    assert (w2, h2) == (1200, 1800)  # never enlarged
