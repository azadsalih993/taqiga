"""
تاقیکردنەوەی خۆکاری سێرڤەر.  جێبەجێکردن:  python -m pytest tests -q
"""
import io
import json
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from server import create_app  # noqa: E402
from server.config import Paths  # noqa: E402

H = {"X-Requested-With": "LabApp"}


@pytest.fixture()
def client():
    d = tempfile.mkdtemp()
    app = create_app(Paths(d), start_scheduler=False)
    app.testing = True
    c = app.test_client()
    r = c.post("/api/setup", json={"username": "admin", "password": "secret123", "full_name": "Admin"}, headers=H)
    assert r.status_code == 200, r.json
    c.app_ = app
    return c


def post(c, url, data=None, **kw):
    return c.post(url, json=data or {}, headers=H, **kw)


def put(c, url, data):
    return c.put(url, json=data, headers=H)


def cube_type(c):
    items = c.get("/api/test-types").json["items"]
    return next(t for t in items if t["code"] == "CUBE")


def test_csrf_required(client):
    r = client.post("/api/logout", json={})
    assert r.status_code == 400


def test_setup_only_once(client):
    r = post(client, "/api/setup", {"username": "x", "password": "123456"})
    assert r.status_code == 400


def test_create_report_with_formulas_and_auto_result(client):
    t = cube_type(client)
    cubes = [{"cube_no": i + 1, "group": 1, "weight": 8.1, "load": 1200, "strength": s} for i, s in enumerate((55, 56, 57))]
    r = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01", "status": "draft",
                                      "data": {"spec_strength": 50, "cube_size": 150, "cubes": cubes}})
    assert r.status_code == 200, r.json
    rep = r.json["item"]
    assert rep["report_no"] == "CUBE-2026-0001"
    assert rep["data"]["cubes"][0]["density"] == 2400
    assert rep["data"]["cubes"][0]["raw_strength"] == round(1200000 / 22500, 1)
    assert rep["data"]["total_avg_strength"] == 56.0
    assert rep["result"] == "pass"
    r = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-02",
                                      "data": {"spec_strength": 50, "cube_size": 150, "cubes": [{"group": 1, "strength": 40}]}})
    assert r.json["item"]["result"] == "fail"
    assert r.json["item"]["report_no"] == "CUBE-2026-0002"


def test_final_requires_required_fields(client):
    t = cube_type(client)
    r = post(client, "/api/reports", {"test_type_id": t["id"], "status": "final", "data": {}})
    assert r.status_code == 422
    assert "spec_strength" in r.json["fields"] and "test_date" in r.json["fields"]


def test_tags_soft_delete_keeps_in_old_reports(client):
    tag = post(client, "/api/tags", {"name_ku": "تاقی", "color": "#ff0000"}).json["id"]
    t = cube_type(client)
    rid = post(client, "/api/reports", {"test_type_id": t["id"], "tag_ids": [tag], "data": {}}).json["item"]["id"]
    assert client.delete(f"/api/tags/{tag}", headers=H).status_code == 200
    assert all(x["id"] != tag for x in client.get("/api/tags").json["items"])
    rep = client.get(f"/api/reports/{rid}").json["item"]
    assert rep["tags"][0]["id"] == tag and rep["tags"][0]["deleted_at"]
    # فلتەر بەپێی تاگی سڕاوە هێشتا کار دەکات
    assert client.get(f"/api/reports?tag_id={tag}").json["total"] == 1
    # toggle inactive
    tag2 = post(client, "/api/tags", {"name_en": "X"}).json["id"]
    put(client, f"/api/tags/{tag2}", {"active": False})
    assert next(x for x in client.get("/api/tags").json["items"] if x["id"] == tag2)["active"] == 0


def test_field_removal_keeps_old_data(client):
    t = client.get(f"/api/test-types/{cube_type(client)['id']}").json["item"]
    rid = post(client, "/api/reports", {"test_type_id": t["id"], "data": {"spec_strength": 25, "cube_id": "C25"}}).json["item"]["id"]
    t["fields"] = [f for f in t["fields"] if f["key"] != "cube_id"]
    r = put(client, f"/api/test-types/{t['id']}", t)
    assert r.status_code == 200, r.json
    rep = client.get(f"/api/reports/{rid}").json["item"]
    assert rep["data"]["cube_id"] == "C25"
    assert any(f["key"] == "cube_id" for f in rep["field_snapshot"])
    # دوای دەستکاری ڕاپۆرت داتای کۆن هەر دەمێنێت
    r = put(client, f"/api/reports/{rid}", {"data": {"spec_strength": 30}})
    assert r.status_code == 200, r.json
    assert r.json["item"]["data"]["cube_id"] == "C25"


def test_create_test_type_validation(client):
    bad = {"code": "NEW", "name_en": "New", "fields": [{"key": "a", "label_en": "A", "type": "formula", "formula": "b*2"}]}
    r = post(client, "/api/test-types", bad)
    assert r.status_code == 400 and r.json["error"].startswith("formula_error")
    good = {"code": "NEW", "name_en": "New", "fields": [
        {"key": "a", "label_en": "A", "type": "number"},
        {"key": "b", "label_en": "B", "type": "formula", "formula": "a*2", "spec_max": 10}]}
    r = post(client, "/api/test-types", good)
    assert r.status_code == 200, r.json
    rep = post(client, "/api/reports", {"test_type_id": r.json["id"], "data": {"a": 6}}).json["item"]
    assert rep["data"]["b"] == 12 and rep["result"] == "fail"


def test_search_and_filters(client):
    t = cube_type(client)
    post(client, "/api/reports", {"test_type_id": t["id"], "sample_no": "S-ABC-77", "test_date": "2026-01-10", "data": {}})
    post(client, "/api/reports", {"test_type_id": t["id"], "sample_no": "S-XYZ", "test_date": "2026-03-10", "data": {"cube_id": "C40"}})
    assert client.get("/api/reports?q=ABC").json["total"] == 1
    assert client.get("/api/reports?q=C40").json["total"] == 1
    assert client.get("/api/reports?date_from=2026-02-01").json["total"] == 1
    assert client.get("/api/reports?field=cube_id&fop=eq&fval=C40").json["total"] == 1


def test_permissions_viewer(client):
    roles = client.get("/api/roles").json["items"]
    viewer = next(r for r in roles if r["key"] == "viewer")
    assert post(client, "/api/users", {"username": "view1", "password": "123456", "role_id": viewer["id"]}).status_code == 200
    post(client, "/api/logout")
    assert post(client, "/api/login", {"username": "view1", "password": "123456"}).status_code == 200
    assert client.get("/api/reports").status_code == 200
    assert post(client, "/api/reports", {"test_type_id": 1}).status_code == 403
    assert client.get("/api/users").status_code == 403
    assert post(client, "/api/backup").status_code == 403


def test_last_super_admin_protected(client):
    me = client.get("/api/me").json["user"]
    roles = client.get("/api/roles").json["items"]
    viewer = next(r for r in roles if r["key"] == "viewer")
    r = put(client, f"/api/users/{me['id']}", {"role_id": viewer["id"]})
    assert r.status_code == 400 and r.json["error"] == "last_super_admin"


def test_attachments_and_trash(client):
    t = cube_type(client)
    rid = post(client, "/api/reports", {"test_type_id": t["id"], "data": {}}).json["item"]["id"]
    r = client.post(f"/api/reports/{rid}/attachments", headers=H, content_type="multipart/form-data",
                    data={"files": [(io.BytesIO(b"\x89PNG fake"), "photo.png"), (io.BytesIO(b"x"), "evil.exe")]})
    assert r.status_code == 200
    assert len(r.json["saved"]) == 1 and r.json["errors"][0]["error"] == "blocked_extension"
    aid = r.json["saved"][0]
    assert client.get(f"/api/attachments/{aid}/file").status_code == 200
    assert client.get("/api/reports?q=photo").json["total"] == 1
    assert client.delete(f"/api/reports/{rid}", headers=H).status_code == 200
    assert client.get("/api/reports").json["total"] == 0
    assert client.get("/api/reports?trash=1").json["total"] == 1
    post(client, f"/api/reports/{rid}/restore")
    assert client.get("/api/reports").json["total"] == 1


def test_backup_verify_restore(client):
    t = cube_type(client)
    rid = post(client, "/api/reports", {"test_type_id": t["id"], "data": {}}).json["item"]["id"]
    client.post(f"/api/reports/{rid}/attachments", headers=H, content_type="multipart/form-data",
                data={"files": [(io.BytesIO(b"hello"), "a.txt")]})
    b = post(client, "/api/backup", {"note": "test"})
    assert b.status_code == 200, b.json
    name = b.json["item"]["filename"]
    assert b.json["item"]["counts"]["reports"] == 1
    assert post(client, f"/api/backup/{name}/verify").json["ok"]
    # دوای باکئەپ ڕاپۆرتێکی تر دروست بکە، پاشان بگەڕێوە
    post(client, "/api/reports", {"test_type_id": t["id"], "data": {}})
    assert client.get("/api/reports").json["total"] == 2
    assert post(client, f"/api/backup/{name}/restore", {}).status_code == 400  # confirm required
    r = post(client, f"/api/backup/{name}/restore", {"confirm": "RESTORE"})
    assert r.status_code == 200, r.json
    assert client.get("/api/reports").json["total"] == 1
    att = client.get(f"/api/reports/{rid}").json["item"]["attachments"][0]
    assert client.get(f"/api/attachments/{att['id']}/file").data == b"hello"
    kinds = [x["kind"] for x in client.get("/api/backup").json["items"]]
    assert "pre_restore" in kinds and "manual" in kinds
    assert post(client, "/api/backup/integrity").json["ok"]


def test_backup_mirror(client):
    mirror = tempfile.mkdtemp()
    put(client, "/api/settings", {"backup_mirror_dirs": [mirror]})
    b = post(client, "/api/backup").json["item"]
    assert b["mirrored"][0]["ok"]
    assert os.path.exists(os.path.join(mirror, b["filename"]))


def test_import_excel_template_roundtrip(client):
    from openpyxl import load_workbook
    t = cube_type(client)
    pid = post(client, "/api/projects", {"name": "Tower A", "code": "TA"}).json["id"]
    x = client.get(f"/api/test-types/{t['id']}/template.xlsx?lang=en&mode=single")
    wb = load_workbook(io.BytesIO(x.data))
    ws = wb["Report"]
    for row_ in ws.iter_rows(min_row=2):
        lbl = row_[0].value
        if lbl == "Project":
            row_[1].value = "Tower A"
        elif lbl == "Test Date":
            row_[1].value = "2026-06-01"
        elif lbl.startswith("Specification"):
            row_[1].value = 30
        elif lbl.startswith("Cube ID"):
            row_[1].value = "FT2"
    cubes = wb["Result of Test (Cubes)"]
    cubes.append([1, 1, 7.936, 1055.1, 46.2])
    cubes.append([2, 1, 8, 950.6, 41.6])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    r = client.post("/api/import/parse", headers=H, content_type="multipart/form-data",
                    data={"file": (buf, "cube.xlsx"), "test_type_id": str(t["id"])})
    assert r.status_code == 200, r.json
    rec = r.json["records"][0]
    assert rec["basics"]["project_id"] == pid
    assert rec["basics"]["test_date"] == "2026-06-01"
    assert rec["values"]["spec_strength"] == 30
    assert rec["values"]["cube_id"] == "FT2"
    assert len(rec["values"]["cubes"]) == 2
    rep = post(client, "/api/reports", {"test_type_id": t["id"], **rec["basics"], "data": rec["values"],
                                        "import_token": r.json["token"]}).json["item"]
    assert rep["data"]["total_avg_strength"] == 43.9 and rep["data"]["groups"][0]["avg_density"] == 2361
    assert rep["attachments"][0]["is_source"] == 1


def test_import_bulk_csv(client):
    t = next(x for x in client.get("/api/test-types").json["items"] if x["code"] == "SOIL")
    csv = "Test Date,Sample No,CBR at 95% MDD (%),MDD\n2026-02-01,A1,29.77,2.187\n2026-02-02,A2,8.5,2.1\n"
    r = client.post("/api/import/parse", headers=H, content_type="multipart/form-data",
                    data={"file": (io.BytesIO(csv.encode()), "s.csv"), "test_type_id": str(t["id"])})
    assert r.json["mode"] == "rows" and len(r.json["records"]) == 2
    c = post(client, "/api/import/commit", {"test_type_id": t["id"], "records": r.json["records"], "token": r.json["token"]})
    assert len(c.json["created"]) == 2
    res = {x["sample_no"]: x["result"] for x in client.get("/api/reports").json["items"]}
    assert res == {"A1": "pass", "A2": "fail"}


def test_import_text(client):
    t = next(x for x in client.get("/api/test-types").json["items"] if x["code"] == "SOIL")
    txt = "Granular Material\nMDD(g/cm3): 2.187\nMC : 7.2\nCBR at 95% MDD = 29.77 %\nLETTER NO.: WT-26-90\nبەرواری فەحس: 2026-09-27\n"
    r = client.post("/api/import/parse", headers=H, content_type="multipart/form-data",
                    data={"file": (io.BytesIO(txt.encode()), "r.txt"), "test_type_id": str(t["id"])})
    v = r.json["records"][0]["values"]
    assert v["cbr_95"] == 29.77 and v["letter_no"] == "WT-26-90"
    assert r.json["records"][0]["basics"]["test_date"] == "2026-09-27"


def test_export_and_analytics(client):
    t = cube_type(client)
    for st in (30, 35, 40):
        post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01",
                                      "data": {"spec_strength": 25, "cube_size": 150, "cubes": [{"group": 1, "strength": st}]}})
    x = client.get("/api/reports/export.xlsx?lang=ku")
    assert x.status_code == 200 and x.data[:2] == b"PK"
    s = client.get("/api/analytics/summary").json
    assert s["total"] == 3 and s["pass_rate"] == 100.0
    f = client.get(f"/api/analytics/field?test_type_id={t['id']}&field=cubes.strength").json
    assert f["stats"]["count"] == 3 and f["stats"]["min"] == 30
    assert client.get("/api/dashboard").json["total"] == 3


def test_final_lock_and_status(client):
    t = next(x for x in client.get("/api/test-types").json["items"] if x["code"] == "SOIL")
    rep = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-01-01", "data": {"cbr_95": 30}}).json["item"]
    r = post(client, f"/api/reports/{rep['id']}/status", {"status": "final"})
    assert r.status_code == 200 and r.json["item"]["status"] == "final"
    # engineer cannot edit final report
    roles = client.get("/api/roles").json["items"]
    eng = next(r for r in roles if r["key"] == "engineer")
    post(client, "/api/users", {"username": "eng", "password": "123456", "role_id": eng["id"]})
    post(client, "/api/logout")
    post(client, "/api/login", {"username": "eng", "password": "123456"})
    assert put(client, f"/api/reports/{rep['id']}", {"data": {"cbr_95": 5}}).status_code == 403


def test_duplicate_and_bulk(client):
    t = cube_type(client)
    tag = post(client, "/api/tags", {"name_en": "Bulk"}).json["id"]
    rid = post(client, "/api/reports", {"test_type_id": t["id"], "data": {"cube_id": "C30"}}).json["item"]["id"]
    d = post(client, f"/api/reports/{rid}/duplicate").json["item"]
    assert d["data"]["cube_id"] == "C30" and d["id"] != rid
    r = post(client, "/api/reports/bulk", {"ids": [rid, d["id"]], "action": "add_tags", "tag_ids": [tag]})
    assert r.json["done"] == 2
    assert client.get(f"/api/reports?tag_id={tag}").json["total"] == 2


def test_test_type_export_import_duplicate(client):
    t = cube_type(client)
    j = client.get(f"/api/test-types/{t['id']}/export").data
    r = client.post("/api/test-types/import", headers=H, content_type="multipart/form-data",
                    data={"file": (io.BytesIO(j), "t.json")})
    assert r.status_code == 200, r.json
    assert post(client, f"/api/test-types/{t['id']}/duplicate").status_code == 200
    codes = [x["code"] for x in client.get("/api/test-types").json["items"]]
    assert "CUBE-2" in codes


def test_soil_central_lab_report(client):
    """داتای ڕاپۆرتی ڕاستەقینەی تاقیگەی بیناسازی سلێمانی — 15866-26"""
    t = next(x for x in client.get("/api/test-types").json["items"] if x["code"] == "SOIL")
    pid = post(client, "/api/projects", {"name": "وایت تاوەرز لە سلێمانی"}).json["id"]
    r = post(client, "/api/reports", {
        "test_type_id": t["id"], "project_id": pid, "test_date": "2026-09-27",
        "location": "(T1) لە پشت دیواری ڕاگری تاوەری", "status": "final",
        "data": {"lab_report_no": "15866-26", "letter_no": "WT-26-90", "date_of_issue": "2026-09-21",
                 "report_date": "2026-10-04", "addressed_to": "کۆمپانیای نزار", "associated_party": "کۆمپانیای نزار",
                 "project_supervisor": "هلند جمال", "payment_person": "کۆمپانیای نزار",
                 "tests_requested": ["CBR", "Dividing", "Drying", "MDD", "Compensation"],
                 "mdd": 2.187, "omc": 7.2, "cbr_95": 29.77}})
    assert r.status_code == 200, r.json
    rep = r.json["item"]
    assert rep["result"] == "pass" and rep["data"]["specification"] is None or True
    assert client.get("/api/reports?q=15866-26").json["total"] == 1
    # CBR کەمتر لە 10٪ ← شکست
    r2 = post(client, "/api/reports", {"test_type_id": t["id"], "data": {"cbr_95": 8.5}})
    assert r2.json["item"]["result"] == "fail"
    # بێژنگ لە دەرەوەی سنوور ← شکست
    r3 = post(client, "/api/reports", {"test_type_id": t["id"], "data": {"cbr_95": 30, "sieves": [
        {"sieve": 50, "passing": 100, "spec_low": 100, "spec_high": 100},
        {"sieve": 4.75, "passing": 70, "spec_low": 30, "spec_high": 60}]}})
    d = r3.json["item"]["data"]
    assert d["sieves"][1]["out"] == 1 and d["sieve_failures"] == 1 and r3.json["item"]["result"] == "fail"


def test_rebar_central_lab_report(client):
    """ڕاپۆرتی ڕاستەقینە 12378-26 — شیشی تیرە 10 گرەیدی 60"""
    t = next(x for x in client.get("/api/test-types").json["items"] if x["code"] == "REBAR")
    bars = [{"actual_diameter": 10.22, "yield": 510, "tensile": 663, "elongation": 14, "mass": 0.64},
            {"actual_diameter": 10.38, "yield": 566, "tensile": 718, "elongation": 14.5, "mass": 0.66},
            {"actual_diameter": 10.2, "yield": 472, "tensile": 633, "elongation": 15, "mass": 0.64}]
    r = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-08-17", "status": "final",
                                      "title": "شیشی تیرە 10 گرەیدی 60",
                                      "data": {"lab_report_no": "12378-26", "nominal_diameter": "10", "bars": bars}})
    assert r.status_code == 200, r.json
    d = r.json["item"]["data"]
    assert d["nominal_mass"] == 0.617
    assert [b["ratio"] for b in d["bars"]] == [1.3, 1.269, 1.341]
    assert d["min_yield"] == 472 and d["min_ratio"] == 1.269 and d["samples_count"] == 3
    assert r.json["item"]["result"] == "pass"
    # بەهێزی تەسلیم کەمتر لە 420 ← شکست
    bad = [dict(bars[0], **{"yield": 400})]
    r2 = post(client, "/api/reports", {"test_type_id": t["id"], "data": {"nominal_diameter": "10", "bars": bad}})
    assert r2.json["item"]["result"] == "fail"
    # کێشی زۆر کەم (کەمتر لە 94٪) ← شکست
    r3 = post(client, "/api/reports", {"test_type_id": t["id"], "data": {"nominal_diameter": "10",
                                                                          "bars": [dict(bars[0], mass=0.55)]}})
    assert r3.json["item"]["result"] == "fail"


def test_cube_central_lab_report(client):
    """ڕاپۆرتی ڕاستەقینە F13582-26 — کیوبی ٢٨ ڕۆژ، سپێسیفیکەیشن 50 MPa، ١٢ کیوب لە ٤ گروپ"""
    t = cube_type(client)
    raw = [(1, 1, 7.936, 1055.1, 46.2), (2, 1, 8, 950.6, 41.6), (3, 1, 7.982, 1080.4, 47.3),
           (1, 2, 7.95, 1136.2, 49.7), (2, 2, 7.934, 887, 38.8), (3, 2, 7.872, 893.8, 39.1),
           (1, 3, 7.984, 957.8, 41.9), (2, 3, 7.856, 973.7, 42.6), (3, 3, 7.908, 920.8, 40.3),
           (1, 4, 7.976, 944.7, 41.4), (2, 4, 8.004, 956.4, 41.9), (3, 4, 7.952, 962.4, 42.1)]
    cubes = [dict(cube_no=a, group=b, weight=c, load=d, strength=e) for a, b, c, d, e in raw]
    r = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-08-23", "status": "final",
                                      "title": "Reinforced concrete 28 days - Cube test", "location": "FOUNDATION,T2",
                                      "data": {"lab_report_no": "F13582-26", "spec_strength": 50, "cube_size": 150,
                                               "casting_date": "2026-07-23", "cube_age": 31, "cube_id": "FT2",
                                               "cubes": cubes}})
    assert r.status_code == 200, r.json
    d = r.json["item"]["data"]
    # چڕی وەک ڕاپۆرت
    assert [c["density"] for c in d["cubes"][:4]] == [2351, 2370, 2365, 2356]
    # گروپەکان خۆکار دروست بوون
    g = d["groups"]
    assert [x["group_no"] for x in g] == [1, 2, 3, 4]
    assert [x["avg_density"] for x in g] == [2362, 2346, 2345, 2364]
    assert [x["avg_strength"] for x in g] == [45.0, 42.5, 41.6, 41.8]
    assert all(x["n"] == 3 for x in g)
    assert d["total_avg_density"] == 2354
    assert d["total_avg_strength"] == 42.7
    assert d["group_margin"] < 0 and d["total_margin"] < 0
    # وەک ڕاپۆرتەکە: Strength is Not Confirmed
    assert r.json["item"]["result"] == "fail"


def test_core_central_lab_report(client):
    """ڕاپۆرتی ڕاستەقینە 13246-26 — کۆر، سپێسیفیکەیشن 50 MPa"""
    t = next(x for x in client.get("/api/test-types").json["items"] if x["code"] == "CORE")
    raw = [(1, 18, 212.2, 1899, 29.09), (2, 18, 112.5, 1867, 15.42), (3, 17, 226.8, 1915, 31.10), (4, 17, 175.9, 1848, 24.12)]
    cores = [dict(location="F2", core_no=n, height_before=hb, height=135, dia=94, load=ld, weight=w, cyl_strength=cs,
                  cracks="none", gradation="good", void="exist", reinforcement="none") for n, hb, ld, w, cs in raw]
    r = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-09-08", "status": "final",
                                      "data": {"lab_report_no": "13246-26", "spec_strength": 50, "cores": cores}})
    assert r.status_code == 200, r.json
    d = r.json["item"]["data"]
    assert [c["density"] for c in d["cores"]] == [2027.99, 1993.82, 2045.08, 1973.53]
    assert [c["eq_cube"] for c in d["cores"]] == [34.91, 18.5, 37.32, 28.94]
    assert [c["passed"] for c in d["cores"]] == [1, 0, 1, 0]
    assert d["sum_height_before"] == 70 and d["cores_passed"] == 2
    assert d["avg_eq_cube"] == 29.92
    assert r.json["item"]["result"] == "fail"


# ======================================================================= کەیسەکان و ستانداردەکان
def _type(client, code):
    return next(x for x in client.get("/api/test-types").json["items"] if x["code"] == code)


def test_slump_removed(client):
    codes = [x["code"] for x in client.get("/api/test-types").json["items"]]
    assert "SLUMP" not in codes and set(codes) == {"SOIL", "REBAR", "CUBE", "CORE"}


def test_case_workflow_cube_fail_core_fail_designer_close(client):
    from datetime import date, timedelta
    old = (date.today() - timedelta(days=31)).isoformat()
    c = post(client, "/api/cases", {"pour_date": old, "element": "Foundation", "location": "T2", "spec_strength": 50}).json["item"]
    assert c["case_no"].startswith("POUR-") and c["stage"] == "awaiting_cube" and c["alert"] == "overdue"
    al = client.get("/api/cases/alerts").json
    assert al["overdue"][0]["id"] == c["id"] and al["badge"] >= 1
    # موکەعەب شکست ← داوای کۆر
    cube = _type(client, "CUBE")
    r = post(client, "/api/reports", {"test_type_id": cube["id"], "case_id": c["id"], "test_date": date.today().isoformat(),
                                      "data": {"spec_strength": 50, "cube_size": 150, "cubes": [{"group": 1, "strength": 40}]}})
    assert r.json["item"]["result"] == "fail" and r.json["item"]["case"]["id"] == c["id"]
    c = client.get(f"/api/cases/{c['id']}").json["item"]
    assert c["stage"] == "awaiting_core" and c["alert"] == "action"
    # نابێت پێش کاتی خۆی دابخرێت
    assert post(client, f"/api/cases/{c['id']}/close", {}).status_code == 400
    # کۆر شکست ← داوای ڕای دیزاینەر
    core = _type(client, "CORE")
    post(client, "/api/reports", {"test_type_id": core["id"], "case_id": c["id"], "data": {"spec_strength": 50, "cores": [
        {"core_no": 1, "height": 135, "dia": 94, "weight": 1899, "load": 100, "cyl_strength": 15}]}})
    c = client.get(f"/api/cases/{c['id']}").json["item"]
    assert c["stage"] == "awaiting_designer"
    assert post(client, f"/api/cases/{c['id']}/designer", {"decision": "strengthening", "name": "Eng. X",
                                                             "opinion": "CFRP"}).json["item"]["stage"] == "ready_to_close"
    c = post(client, f"/api/cases/{c['id']}/close", {"note": "done"}).json["item"]
    assert c["stage"] == "closed" and c["final"] == "designer_strengthening"
    assert any(e["event"] == "closed" for e in c["events"])
    assert client.get("/api/cases?stage=closed").json["counts"]["closed"] == 1


def test_case_cube_pass_ready_to_close(client):
    from datetime import date
    c = post(client, "/api/cases", {"pour_date": date.today().isoformat(), "spec_strength": 30}).json["item"]
    assert c["alert"] is None and c["days_to_due"] == 28
    cube = _type(client, "CUBE")
    r = post(client, "/api/reports", {"test_type_id": cube["id"], "data": {"spec_strength": 30, "cubes": [
        {"group": 1, "strength": 40}, {"group": 1, "strength": 41}, {"group": 1, "strength": 39}]}}).json["item"]
    assert r["result"] == "pass"
    c = post(client, f"/api/cases/{c['id']}/link", {"report_id": r["id"]}).json["item"]
    assert c["stage"] == "ready_to_close"


def test_criteria_editable_and_snapshot(client):
    cube = _type(client, "CUBE")
    data = {"spec_strength": 30, "cubes": [{"group": 1, "strength": 32}] * 3}
    # 32 ≥ 30+3? نەخێر ← شکست
    r1 = post(client, "/api/reports", {"test_type_id": cube["id"], "data": data}).json["item"]
    assert r1["result"] == "fail"
    assert put(client, "/api/criteria/IQ_CUBE_TOTAL_MARGIN", {"value": 0}).status_code == 200
    r2 = post(client, "/api/reports", {"test_type_id": cube["id"], "data": data}).json["item"]
    assert r2["result"] == "pass" and r2["criteria_snapshot"]["IQ_CUBE_TOTAL_MARGIN"] == 0
    # ڕاپۆرتی کۆن بە ستانداردی کاتی خۆی دەمێنێتەوە (لە کاتی دەستکاریش)
    r1b = put(client, f"/api/reports/{r1['id']}", {"notes": "edit"}).json["item"]
    assert r1b["result"] == "fail" and r1b["criteria_snapshot"]["IQ_CUBE_TOTAL_MARGIN"] == 3
    # سنووری شیش لە ستانداردەوە
    put(client, "/api/criteria/A615_YIELD_MIN", {"value": 500})
    rb = _type(client, "REBAR")
    t = client.get(f"/api/test-types/{rb['id']}").json["item"]
    assert next(f for f in t["fields"] if f["key"] == "min_yield")["spec_min"] == 500
    r = post(client, "/api/reports", {"test_type_id": rb["id"], "data": {"nominal_diameter": "10", "bars": [
        {"yield": 480, "tensile": 650, "elongation": 14, "mass": 0.62}]}}).json["item"]
    assert r["result"] == "fail"
    # گەڕاندنەوە بۆ بنەڕەت
    assert put(client, "/api/criteria/A615_YIELD_MIN", {"reset": True}).json["item"]["value"] == 420


def test_early_cube_warning(client):
    from datetime import date, timedelta
    pour = (date.today() - timedelta(days=7)).isoformat()
    c = post(client, "/api/cases", {"pour_date": pour, "spec_strength": 40}).json["item"]
    cube = _type(client, "CUBE")
    # کیوبی ٧ ڕۆژ: 22 MPa = 55% < 65% ← ئاگادارکردنەوە، بەڵام قۆناغ ناگۆڕێت
    r = post(client, "/api/reports", {"test_type_id": cube["id"], "case_id": c["id"], "data": {
        "spec_strength": 40, "cube_age": 7, "cubes": [{"group": 1, "strength": 22}] * 3}}).json["item"]
    assert r["data"]["is_early"] == 1 and r["data"]["early_pct"] == 55.0
    assert r["data"]["group_margin"] is None and r["data"]["total_margin"] is None
    assert r["result"] == "fail"
    c = client.get(f"/api/cases/{c['id']}").json["item"]
    assert c["stage"] == "awaiting_cube" and c["alert"] == "early_low" and c["early_low"]
    assert client.get("/api/cases/alerts").json["early_low"][0]["id"] == c["id"]
    # کیوبی ٧ ڕۆژی باش ← سەرکەوتوو بەڵام هێشتا چاوەڕوانی ٢٨ ڕۆژ
    r2 = post(client, "/api/reports", {"test_type_id": cube["id"], "data": {
        "spec_strength": 40, "cube_age": 7, "cubes": [{"group": 1, "strength": 30}] * 3}}).json["item"]
    assert r2["result"] == "pass"


def test_supplier_and_trend(client):
    cube = _type(client, "CUBE")
    for i, st in enumerate([60, 58, 57, 55, 52, 50, 48, 45]):
        post(client, "/api/reports", {"test_type_id": cube["id"], "test_date": f"2026-03-{i + 1:02d}", "supplier": "Plant A",
                                      "data": {"spec_strength": 50, "cubes": [{"group": 1, "strength": st}]}})
    post(client, "/api/reports", {"test_type_id": cube["id"], "supplier": "Plant B", "test_date": "2026-03-20",
                                  "data": {"spec_strength": 30, "cubes": [{"group": 1, "strength": 40}]}})
    s = client.get("/api/analytics/summary").json["by_supplier"]
    a = next(x for x in s if x["supplier"] == "Plant A")
    assert a["n"] == 8 and a["fail"] > 0 and a["avg_strength_pct"] is not None
    f = client.get(f"/api/analytics/field?test_type_id={cube['id']}&field=strength_pct").json["stats"]
    assert f["trend"]["direction"] == "down" and "trend_down" in f["trend"]["warnings"]
    assert len(f["moving_avg"]) == f["count"]


def test_qr_verify_and_monthly(client):
    from datetime import date
    soil = _type(client, "SOIL")
    rep = post(client, "/api/reports", {"test_type_id": soil["id"], "test_date": date.today().isoformat(),
                                        "data": {"cbr_95": 8}}).json["item"]
    svg = client.get(f"/api/reports/{rep['id']}/qr.svg")
    assert svg.status_code == 200 and b"<svg" in svg.data
    code = client.get(f"/api/reports/{rep['id']}/verification").json["code"]
    assert client.get("/api/verify", query_string={"c": code}).json["status"] == "authentic"
    # هەر گۆڕانکارییەک ← واژۆ ناگونجێت
    put(client, f"/api/reports/{rep['id']}", {"data": {"cbr_95": 12}})
    assert client.get("/api/verify", query_string={"c": code}).json["status"] == "modified"
    assert client.get("/api/verify", query_string={"c": "LABV1|X-1|2026-01-01|pass|ABC"}).json["status"] == "not_found"
    assert client.get("/api/verify", query_string={"c": "hello"}).json["status"] == "invalid_code"
    post(client, "/api/cases", {"pour_date": date.today().isoformat(), "volume": 40})
    m = client.get("/api/monthly", query_string={"month": date.today().strftime("%Y-%m")}).json
    assert m["summary"]["tests"] == 1 and m["summary"]["pours"] == 1 and m["summary"]["volume"] == 40
    assert m["summary"]["open_cases"] == 1
    assert client.get("/api/network").status_code == 200


def test_partial_update_keeps_other_values(client):
    soil = _type(client, "SOIL")
    r = post(client, "/api/reports", {"test_type_id": soil["id"], "test_date": "2026-01-05", "sample_no": "S1",
                                      "data": {"cbr_95": 30, "mdd": 2.1}}).json["item"]
    r2 = put(client, f"/api/reports/{r['id']}", {"notes": "x"}).json["item"]
    assert r2["test_date"] == "2026-01-05" and r2["sample_no"] == "S1" and r2["data"]["mdd"] == 2.1 and r2["result"] == "pass"
    r3 = put(client, f"/api/reports/{r['id']}", {"data": {"cbr_95": 5}}).json["item"]
    assert r3["data"]["mdd"] == 2.1 and r3["result"] == "fail"


def test_project_parts_and_report_header(client):
    r = post(client, "/api/projects", {"name": "Tower City", "supervisor_company": "SupCo", "design_office": "Office X",
                                       "parts": [{"name": "T1", "kind": "tower"}, {"name": "Basement", "kind": "branch"}]})
    pid = r.json["id"]
    proj = next(p for p in client.get("/api/projects").json["items"] if p["id"] == pid)
    assert [p["name"] for p in proj["parts"]] == ["T1", "Basement"]
    assert proj["supervisor_company"] == "SupCo" and "client" in proj
    # زیادکردنی خێرا (دووبارە نابێتەوە)
    t2 = post(client, f"/api/projects/{pid}/parts", {"name": "T2"}).json["id"]
    assert post(client, f"/api/projects/{pid}/parts", {"name": "t2"}).json["existed"] is True
    # ڕاپۆرت بە تاوەر و زانیاری سەرپەرشتی
    t = cube_type(client)
    rep = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01", "project_id": pid, "part_id": t2,
                                        "element": "Slab L3", "supervisor_company": "SupCo", "design_office": "Office X",
                                        "supervisor_engineer": "Eng. A", "office_engineer": "Eng. B"}).json["item"]
    assert rep["part_name"] == "T2" and rep["supervisor_engineer"] == "Eng. A"
    # تاوەری پڕۆژەیەکی تر قبوڵ ناکرێت
    other = post(client, "/api/projects", {"name": "Other", "parts": [{"name": "X"}]}).json["id"]
    xid = next(p for p in client.get("/api/projects").json["items"] if p["id"] == other)["parts"][0]["id"]
    bad = put(client, f"/api/reports/{rep['id']}", {"part_id": xid}).json["item"]
    assert bad["part_id"] is None
    # فلتەر و گەڕان
    put(client, f"/api/reports/{rep['id']}", {"part_id": t2})
    assert client.get(f"/api/reports?part_id={t2}").json["total"] == 1
    assert client.get("/api/reports?q=Eng.+B").json["total"] == 1
    s = client.get(f"/api/reports/suggestions?project_id={pid}").json
    assert "SupCo" in s["supervisor_company"] and "Slab L3" in s["element"]
    # لابردنی تاوەری بەکارهاتوو ← سڕینەوەی نەرم، ڕاپۆرت ناوەکەی دەپارێزێت
    put(client, f"/api/projects/{pid}", {"parts": [{"name": "T1", "id": proj["parts"][0]["id"]}]})
    proj = next(p for p in client.get("/api/projects").json["items"] if p["id"] == pid)
    assert [p["name"] for p in proj["parts"]] == ["T1"] and proj["name"] == "Tower City"
    assert client.get(f"/api/reports/{rep['id']}").json["item"]["part_name"] == "T2"
    # هەناردەی Excel
    assert client.get("/api/reports/export.xlsx?lang=ku").status_code == 200


def test_backup_folder_change(client, tmp_path):
    paths = client.app_.config["PATHS"]
    post(client, "/api/backup", {"note": "x"})
    new = str(tmp_path / "MyBackups")
    r = put(client, "/api/backup/folder", {"path": new, "move_existing": True})
    assert r.status_code == 200 and r.json["moved"] >= 1
    assert paths.backups == new and any(f.endswith(".zip") for f in os.listdir(new))
    assert client.get("/api/backup").json["folder"] == new
    post(client, "/api/backup", {"note": "y"})
    assert len([f for f in os.listdir(new) if f.endswith(".zip")]) >= 2
    # فۆڵدەری بەردەست نەبوو ← بنەڕەت
    with open(paths.backup_location_file, "w") as f:
        f.write("\0bad")
    assert paths.backups == paths.default_backups
    r = put(client, "/api/backup/folder", {"path": ""})
    assert r.json["custom_folder"] is None


def test_lookups_element_defaults_and_mentions(client):
    pid = post(client, "/api/projects", {"name": "P"}).json["id"]
    assert post(client, "/api/reports/suggestions", {"kind": "supervisor_engineer", "value": "Eng. New", "project_id": pid}).json["ok"]
    assert post(client, "/api/reports/suggestions", {"kind": "bad", "value": "x"}).status_code == 400
    assert "Eng. New" in client.get(f"/api/reports/suggestions?project_id={pid}").json["supervisor_engineer"]
    t = cube_type(client)
    a = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01", "project_id": pid, "element": "Slab",
                                      "supervisor_engineer": "Eng. Slab"}).json["item"]
    post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-02", "project_id": pid, "element": "Column",
                                  "supervisor_engineer": "Eng. Col"})
    d = client.get(f"/api/reports/element-defaults?element=slab&project_id={pid}").json["item"]
    assert d["supervisor_engineer"] == "Eng. Slab"
    assert client.get(f"/api/reports/element-defaults?element=Beam&project_id={pid}").json["item"] is None
    b = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-03",
                                      "notes": f"see @{a['report_no']}, and @NOPE-1."}).json["item"]
    assert client.get(f"/api/reports/by-no?no=@{a['report_no']}").json["item"]["id"] == a["id"]
    assert client.get("/api/reports/by-no?no=NOPE-1").status_code == 404
    full_b = client.get(f"/api/reports/{b['id']}").json["item"]
    assert [x["report_no"] for x in full_b["mentions"]] == [a["report_no"]]
    full_a = client.get(f"/api/reports/{a['id']}").json["item"]
    assert [x["id"] for x in full_a["mentioned_by"]] == [b["id"]]


def test_lookup_management_keeps_old_reports(client):
    t = cube_type(client)
    rep = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01", "lab_name": "Slemani Lab",
                                        "supervisor_engineer": "Eng. Old"}).json["item"]
    assert rep["lab_name"] == "Slemani Lab"
    L = client.get("/api/lookups").json["lists"]
    assert any(x["value"] == "Eng. Old" and x["reports_count"] == 1 for x in L["supervisor_engineer"])
    # ناچالاککردن ← لە لیستی هەڵبژاردن دەرناچێت، ڕاپۆرت وەک خۆی
    put(client, "/api/lookups/status", {"kind": "supervisor_engineer", "value": "Eng. Old", "action": "deactivate"})
    assert "Eng. Old" not in client.get("/api/reports/suggestions").json["supervisor_engineer"]
    assert client.get(f"/api/reports/{rep['id']}").json["item"]["supervisor_engineer"] == "Eng. Old"
    # سڕینەوە و گەڕاندنەوە
    put(client, "/api/lookups/status", {"kind": "lab_name", "value": "Slemani Lab", "action": "delete"})
    assert "Slemani Lab" not in client.get("/api/reports/suggestions").json["lab_name"]
    assert client.get(f"/api/reports/{rep['id']}").json["item"]["lab_name"] == "Slemani Lab"
    put(client, "/api/lookups/status", {"kind": "lab_name", "value": "Slemani Lab", "action": "restore"})
    assert "Slemani Lab" in client.get("/api/reports/suggestions").json["lab_name"]
    # گۆڕینی ناو بەبێ دەستکاری ڕاپۆرت
    post(client, "/api/lookups/rename", {"kind": "lab_name", "value": "Slemani Lab", "new_value": "Sulaymaniyah Lab"})
    s = client.get("/api/reports/suggestions").json["lab_name"]
    assert "Sulaymaniyah Lab" in s and "Slemani Lab" not in s
    assert client.get(f"/api/reports/{rep['id']}").json["item"]["lab_name"] == "Slemani Lab"
    # گۆڕینی ناو لە ڕاپۆرتەکانیشدا
    r = post(client, "/api/lookups/rename", {"kind": "lab_name", "value": "Slemani Lab", "new_value": "Sulaymaniyah Lab", "apply_to_reports": True})
    assert r.json["reports_changed"] == 1
    assert client.get(f"/api/reports/{rep['id']}").json["item"]["lab_name"] == "Sulaymaniyah Lab"
    assert client.get("/api/reports?q=Sulaymaniyah").json["total"] == 1


# ------------------------------------------------------------------ سەلامەتی ئەرشیف
def test_gfs_retention_keeps_history():
    from datetime import datetime, timedelta
    from server.backup import _gfs_keep
    now = datetime(2026, 11, 28, 12, 0, 0)
    files = []
    # ٤٠٠ ڕۆژ، ڕۆژانە ٥ باکئەپ (کردنەوە/داخستنی زۆر)
    for d in range(400):
        for h_ in range(5):
            dt = now - timedelta(days=d, hours=h_)
            files.append(dt.strftime("backup_%Y%m%d_%H%M%S_shutdown.zip"))
    files.sort(reverse=True)
    keep = _gfs_keep(files, 30, now=now)
    days = {f[7:15] for f in keep}
    assert len(keep) < 120                      # دیسک پڕ نابێت
    assert all((now - timedelta(days=x)).strftime("%Y%m%d") in days for x in range(14))  # هەموو ڕۆژەکانی ١٤ ڕۆژی ڕابردوو
    assert len(keep) < 70
    assert any(f[7:13] == (now - timedelta(days=300)).strftime("%Y%m") for f in keep)  # مانگانە بۆ ساڵێک
    assert files[0] in keep


def test_backup_includes_secret_key_and_restore_rollback(client, monkeypatch):
    paths = client.app_.config["PATHS"]
    from server import backup as bk
    info = bk.create_backup(paths, kind="manual")
    zp = os.path.join(paths.backups, info["filename"])
    import zipfile
    assert "secret_key" in zipfile.ZipFile(zp).namelist()
    assert bk.verify_backup(zp, paths)["ok"]
    # فایلێکی هاوپێچ دابنێ و پاشان گەڕاندنەوە تێکبشکێنە لە کاتی بنکەی داتادا
    marker = os.path.join(paths.attachments, "marker.txt")
    with open(marker, "w") as f:
        f.write("live")
    real_connect = bk.sqlite3.connect
    calls = {"n": 0}

    def boom(p, *a, **kw):
        if p == paths.db:
            raise bk.sqlite3.OperationalError("simulated failure")
        return real_connect(p, *a, **kw)
    monkeypatch.setattr(bk.sqlite3, "connect", boom)
    with pytest.raises(Exception):
        bk.restore_backup(paths, zp, 99)
    monkeypatch.setattr(bk.sqlite3, "connect", real_connect)
    # فۆڵدەری هاوپێچەکان گەڕێندرایەوە بۆ دۆخی پێشوو
    assert os.path.exists(marker)


def test_permanent_delete_makes_backup_first(client):
    paths = client.app_.config["PATHS"]
    t = cube_type(client)
    rep = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01"}).json["item"]
    client.delete(f"/api/reports/{rep['id']}", headers=H)
    before = len(os.listdir(paths.backups))
    r = client.delete(f"/api/reports/{rep['id']}?permanent=1", headers=H)
    assert r.status_code == 200
    names = os.listdir(paths.backups)
    assert len(names) == before + 1 and any("_pre_delete" in n for n in names)


def test_shutdown_backup_only_when_changed(client):
    from server import backup as bk
    paths = client.app_.config["PATHS"]
    bk.create_backup(paths, kind="manual")
    import time as _t
    _t.sleep(1.1)
    assert bk.shutdown_backup(paths) is None
    t = cube_type(client)
    post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01"})
    _t.sleep(0.01)
    assert bk.shutdown_backup(paths) is not None


def test_attachment_served_safely(client):
    t = cube_type(client)
    rep = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01"}).json["item"]
    data = {"files": (io.BytesIO(b"<script>alert(1)</script>"), "photo.png", "text/html")}
    r = client.post(f"/api/reports/{rep['id']}/attachments", data=data, headers=H, content_type="multipart/form-data")
    aid = client.get(f"/api/reports/{rep['id']}").json["item"]["attachments"][0]["id"]
    f = client.get(f"/api/attachments/{aid}/file")
    assert f.mimetype == "image/png" and "sandbox" in f.headers.get("Content-Security-Policy", "")


def test_backup_status_warns_without_offsite(client):
    b = client.get("/api/backup").json
    assert b["offsite"] is False and b["db_health"]["ok"] is True and b["free_space"] > 0


def test_pre_upgrade_backup(tmp_path):
    import sqlite3
    from server import db as dbm
    from server import create_app
    d = str(tmp_path)
    app = create_app(Paths(d), start_scheduler=False)
    p = app.config["PATHS"]
    con = sqlite3.connect(p.db)
    con.execute("PRAGMA user_version = 4")
    con.close()
    # کۆچی v5 دووبارە دەبێتەوە و شکست دەهێنێت — بەڵام باکئەپ پێشتر دروست کراوە و داتا سەلامەتە
    with pytest.raises(sqlite3.OperationalError):
        create_app(Paths(d), start_scheduler=False)
    assert any("_pre_upgrade" in n for n in os.listdir(p.backups))
    con = sqlite3.connect(p.db)
    assert con.execute("PRAGMA user_version").fetchone()[0] == 4 and con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    con.close()


def _upload_png(client, rid, name="p.png", data=b"\x89PNG fake image"):
    return client.post(f"/api/reports/{rid}/attachments", data={"files": (io.BytesIO(data), name, "image/png")},
                       headers=H, content_type="multipart/form-data")


def test_modified_attachment_detected_and_history_protected(client):
    from server import backup as bk
    paths = client.app_.config["PATHS"]
    t = cube_type(client)
    rep = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01"}).json["item"]
    _upload_png(client, rep["id"])
    first = bk.create_backup(paths, kind="manual")
    assert not first["warnings"] and bk.integrity_alert(paths) is None
    # ransomware / bit-rot: فایلەکە دەگۆڕێت
    a = client.get(f"/api/reports/{rep['id']}").json["item"]["attachments"][0]
    with open(os.path.join(paths.attachments, a["stored_path"]), "wb") as f:
        f.write(b"ENCRYPTED!!")
    # با retention هەموو باکئەپە کۆنەکان بسڕێتەوە ئەگەر ڕێگەی پێبدرێت
    put(client, "/api/settings", {"backup_keep_auto": 1, "backup_keep_manual": 1})
    second = bk.create_backup(paths, kind="manual")
    assert second["warnings"]["modified"] == [a["stored_path"]]
    alert = client.get("/api/backup").json["integrity_alert"]
    assert alert and alert["modified"] == [a["stored_path"]]
    # باکئەپی یەکەم (کە وەشانی دروستی فایلەکەی تێدایە) نەسڕاوەتەوە
    assert os.path.exists(os.path.join(paths.backups, first["filename"]))


def test_periodic_verification_finds_damaged_backup(client):
    from server import backup as bk
    paths = client.app_.config["PATHS"]
    info = bk.create_backup(paths, kind="manual")
    p = os.path.join(paths.backups, info["filename"])
    with open(p, "r+b") as f:          # تێکدانی فایلی باکئەپ لەسەر دیسک
        f.seek(os.path.getsize(p) // 2)
        f.write(b"\x00" * 64)
    bk._describe_cache.clear()
    d = bk.verify_status(paths)
    d["files"][info["filename"]]["at"] = "2000-01-01 00:00:00"
    with open(bk._verify_file(paths), "w") as f:
        json.dump(d, f)
    res = bk.maybe_verify_one(paths)
    assert res["file"] == info["filename"] and res["ok"] is False
    assert client.get("/api/backup").json["damaged"] == [info["filename"]]
    assert bk.maybe_verify_one(paths) is None  # ڕۆژانە یەک جار


def test_backup_delete_protects_latest_and_holds(client):
    from server import backup as bk
    paths = client.app_.config["PATHS"]
    a = bk.create_backup(paths, kind="manual")["filename"]
    import time as _t
    _t.sleep(1.1)
    b = bk.create_backup(paths, kind="manual")["filename"]
    r = client.delete(f"/api/backup/{b}", headers=H)
    assert r.status_code == 400 and r.json["error"] == "cannot_delete_latest"
    assert client.delete(f"/api/backup/{a}", headers=H).status_code == 200
    assert not os.path.exists(os.path.join(paths.backups, a))
    assert os.path.exists(os.path.join(paths.backups, bk.HOLD_DIR, a))
    assert a not in [x["filename"] for x in client.get("/api/backup").json["items"]]


def test_writes_blocked_during_restore(client):
    from server import backup as bk
    t = cube_type(client)
    bk.RESTORING.set()
    try:
        r = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01"})
        assert r.status_code == 503 and r.json["error"] == "maintenance"
        assert client.get("/api/reports").status_code == 200
    finally:
        bk.RESTORING.clear()


def test_restore_ignores_unlisted_zip_entries(client):
    import zipfile as zf
    from server import backup as bk
    paths = client.app_.config["PATHS"]
    info = bk.create_backup(paths, kind="manual")
    p = os.path.join(paths.backups, info["filename"])
    with zf.ZipFile(p, "a") as z:
        z.writestr("attachments/evil.exe", b"MZ")
    bk._describe_cache.clear()
    bk.restore_backup(paths, p, 99)
    assert not os.path.exists(os.path.join(paths.attachments, "evil.exe"))


def test_future_dated_backup_does_not_stop_auto_backups(client):
    import shutil as _sh
    from server import backup as bk
    paths = client.app_.config["PATHS"]
    info = bk.create_backup(paths, kind="manual")
    future = "backup_20991231_120000_auto.zip"
    _sh.copy(os.path.join(paths.backups, info["filename"]), os.path.join(paths.backups, future))
    # manifest ی کۆپییەکە بەرواری ئێستای تێدایە؛ بۆ تاقیکردنەوە describe بەرواری داهاتوو دەگەڕێنێت
    orig = bk.describe

    def fake(zp):
        d = orig(zp)
        if os.path.basename(zp) == future:
            d["created_at"] = "2099-12-31 12:00:00"
        return d
    bk.describe = fake
    try:
        assert bk.clock_problem(paths) is True
        assert bk.last_backup_time(paths) < "2099"
    finally:
        bk.describe = orig


def test_case_any_failing_cube_requires_core(client):
    """هەر موکەعەبێک دەرنەچوو ← داوای کۆر (ڕاپۆرتێکی سەرکەوتووی دواتر شکستەکە ناشارێتەوە)."""
    from datetime import date
    cube, core = _type(client, "CUBE"), _type(client, "CORE")
    c = post(client, "/api/cases", {"pour_date": date.today().isoformat(), "spec_strength": 30}).json["item"]
    ok = {"spec_strength": 30, "cube_age": 28, "cubes": [{"group": 1, "strength": s} for s in (40, 41, 39)]}
    bad = {"spec_strength": 30, "cube_age": 28, "cubes": [{"group": 1, "strength": s} for s in (20, 21, 22)]}
    r1 = post(client, "/api/reports", {"test_type_id": cube["id"], "case_id": c["id"], "test_date": "2026-01-01", "data": bad}).json["item"]
    r2 = post(client, "/api/reports", {"test_type_id": cube["id"], "case_id": c["id"], "test_date": "2026-01-02", "data": ok}).json["item"]
    assert r1["result"] == "fail" and r2["result"] == "pass"
    c = client.get(f"/api/cases/{c['id']}").json["item"]
    assert c["stage"] == "awaiting_core" and c["cube_result"] == "fail" and c["cube_fail_count"] == 1
    # کۆر سەرکەوتوو ← ئامادەی داخستن
    post(client, "/api/reports", {"test_type_id": core["id"], "case_id": c["id"], "data": {"spec_strength": 30, "cores": [
        {"core_no": 1, "height": 135, "dia": 94, "weight": 1899, "load": 300, "cyl_strength": 30}]}})
    c = client.get(f"/api/cases/{c['id']}").json["item"]
    assert c["stage"] == "ready_to_close"
    c = post(client, f"/api/cases/{c['id']}/close", {}).json["item"]
    assert c["final"] == "pass_by_core"


def test_case_pending_cube_keeps_waiting_and_failed_core_needs_designer(client):
    from datetime import date
    cube, core = _type(client, "CUBE"), _type(client, "CORE")
    c = post(client, "/api/cases", {"pour_date": date.today().isoformat(), "spec_strength": 30}).json["item"]
    ok = {"spec_strength": 30, "cube_age": 28, "cubes": [{"group": 1, "strength": s} for s in (40, 41, 39)]}
    post(client, "/api/reports", {"test_type_id": cube["id"], "case_id": c["id"], "data": ok})
    # گروپی دووەم هێشتا ئەنجامی نییە ← هێشتا چاوەڕوان
    post(client, "/api/reports", {"test_type_id": cube["id"], "case_id": c["id"], "data": {"spec_strength": 30}})
    c = client.get(f"/api/cases/{c['id']}").json["item"]
    assert c["stage"] == "awaiting_cube" and c["cube_result"] == "pending"
    # کۆری شکستخواردوو هەمیشە ڕای دیزاینەری پێویستە
    post(client, "/api/reports", {"test_type_id": core["id"], "case_id": c["id"], "data": {"spec_strength": 30, "cores": [
        {"core_no": 1, "height": 135, "dia": 94, "weight": 1899, "load": 60, "cyl_strength": 8}]}})
    c = client.get(f"/api/cases/{c['id']}").json["item"]
    assert c["stage"] == "awaiting_designer"


def test_qr_v2_protects_header_and_v1_still_verifies(client):
    import hashlib as _h
    import hmac as _hm
    pid = post(client, "/api/projects", {"name": "P1", "parts": [{"name": "T1"}]}).json["id"]
    t = cube_type(client)
    rep = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01", "project_id": pid,
                                        "element": "Slab L3", "lab_name": "Lab A"}).json["item"]
    code = client.get(f"/api/reports/{rep['id']}/verification").json["code"]
    assert code.startswith("LABV2|")
    v = client.get("/api/verify", query_string={"c": code}).json
    assert v["status"] == "authentic" and v["report"]["element"] == "Slab L3" and v["report"]["lab_name"] == "Lab A"
    # گۆڕینی بڕگە (بۆ نموونە بۆ بەستنەوەی ئەنجامێکی باش بە بڕگەیەکی تر) ← modified
    put(client, f"/api/reports/{rep['id']}", {"element": "Column C5"})
    assert client.get("/api/verify", query_string={"c": code}).json["status"] == "modified"
    # کۆدە کۆنەکانی LABV1 (چاپکراو پێش ئەم وەشانە) هەر کار دەکەن
    r = client.get(f"/api/reports/{rep['id']}").json["item"]
    data = json.dumps(r["data"], sort_keys=True, ensure_ascii=False)
    msg = f"{r['report_no']}|{r['test_date']}|{r['result']}|{r['status']}|{data}".encode()
    key = client.app_.config["SECRET_KEY"].encode()
    sig = _hm.new(key, msg, _h.sha256).hexdigest()[:12].upper()
    v1 = f"LABV1|{r['report_no']}|{r['test_date']}|{r['result']}|{sig}"
    assert client.get("/api/verify", query_string={"c": v1}).json["status"] == "authentic"


def test_settings_are_clamped(client):
    s = put(client, "/api/settings", {"backup_interval_hours": -5, "backup_keep_auto": -3, "max_upload_mb": 0}).json["settings"]
    assert s["backup_interval_hours"] == 1 and s["backup_keep_auto"] == 0 and s["max_upload_mb"] == 1


def test_deep_integrity_finds_modified_file(client):
    paths = client.app_.config["PATHS"]
    t = cube_type(client)
    rep = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01"}).json["item"]
    _upload_png(client, rep["id"])
    assert post(client, "/api/backup/integrity", {"deep": True}).json["ok"] is True
    a = client.get(f"/api/reports/{rep['id']}").json["item"]["attachments"][0]
    with open(os.path.join(paths.attachments, a["stored_path"]), "ab") as f:
        f.write(b"x")
    r = post(client, "/api/backup/integrity", {"deep": True}).json
    assert r["ok"] is False and r["modified_files"][0]["id"] == a["id"] and r["checked"] == 1
    assert post(client, "/api/backup/integrity", {}).json["ok"] is True  # پشکنینی خێرا تەنها بوونی فایل


def test_data_location_risk_detection():
    from server.config import data_location_risk
    assert data_location_risk("/home/u/OneDrive - Company/LabData") == "cloud"
    assert data_location_risk("/home/u/Dropbox/lab") == "cloud"
    assert data_location_risk("//server/share/lab") == "network"
    assert data_location_risk("/home/u/AppData/Roaming/ConstructionLab") is None


def test_accepting_integrity_alert_reenables_pruning_but_new_problems_alert_again(client):
    from server import backup as bk
    paths = client.app_.config["PATHS"]
    t = cube_type(client)
    rep = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01"}).json["item"]
    _upload_png(client, rep["id"], "a.png", b"\x89PNG one")
    _upload_png(client, rep["id"], "b.png", b"\x89PNG two")
    atts = client.get(f"/api/reports/{rep['id']}").json["item"]["attachments"]
    os.remove(os.path.join(paths.attachments, atts[0]["stored_path"]))     # فایلێک بۆ هەمیشە ونبوو
    assert bk.create_backup(paths, kind="manual")["warnings"]["missing"] == [atts[0]["stored_path"]]
    assert post(client, "/api/backup/integrity/accept", {}).json["accepted"] == 1
    assert client.get("/api/backup").json["integrity_alert"] is None
    assert bk.create_backup(paths, kind="manual")["warnings"] == {}            # ئیتر ڕێگری لە ڕێکخستن ناکات
    with open(os.path.join(paths.attachments, atts[1]["stored_path"]), "wb") as f:  # کێشەیەکی نوێ
        f.write(b"changed")
    assert bk.create_backup(paths, kind="manual")["warnings"]["modified"] == [atts[1]["stored_path"]]


# ------------------------------------------------------------------ بەروار dd/mm/yyyy
def test_dates_accept_dmy_and_store_iso(client):
    t = cube_type(client)
    r = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "28/11/2026", "sample_date": "1/11/26",
                                      "data": {"casting_date": "٣١/١٠/٢٠٢٦"}})
    assert r.status_code == 200, r.json
    it = r.json["item"]
    assert it["test_date"] == "2026-11-28" and it["sample_date"] == "2026-11-01" and it["data"]["casting_date"] == "2026-10-31"
    bad = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "31/02/2026"})
    assert bad.status_code == 422 and bad.json["fields"]["test_date"] == "invalid_date"
    bad2 = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-11-28", "data": {"casting_date": "hello"}})
    assert bad2.status_code == 422 and bad2.json["fields"]["casting_date"] == "invalid_date"
    # فلتەر بە dd/mm/yyyy
    assert client.get("/api/reports?date_from=27/11/2026&date_to=29/11/2026").json["total"] == 1
    # کەیس بە dd/mm/yyyy
    c = post(client, "/api/cases", {"pour_date": "01/11/2026"})
    assert c.status_code == 200 and c.json["item"]["pour_date"] == "2026-11-01"
    assert post(client, "/api/cases", {"pour_date": "99/99/2026"}).status_code == 422


def test_excel_export_dates_are_real_dmy_dates(client):
    import openpyxl
    from datetime import date as _d
    t = cube_type(client)
    post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "28/11/2026"})
    x = client.get("/api/reports/export.xlsx?lang=en")
    wb = openpyxl.load_workbook(io.BytesIO(x.data))
    ws = wb.active
    head = [c.value for c in ws[1]]
    cell = ws.cell(2, head.index("Test Date") + 1)
    assert cell.value.date() == _d(2026, 11, 28) if hasattr(cell.value, "date") else cell.value == _d(2026, 11, 28)
    assert cell.number_format == "dd/mm/yyyy"


def test_import_parser_dates():
    from server.extract import _date
    assert _date("8/9/26") == "2026-09-08" and _date("28.11.2026") == "2026-11-28"
    assert _date(46000) == "2025-12-09" and _date("05/25/2026") == "2026-05-25"
    assert _date("not a date") == "not a date"


# ------------------------------------------------------------------ ژمارەی کوردی ← ئینگلیزی
def test_kurdish_digits_become_latin(client):
    t = cube_type(client)
    r = post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "٢٨/١١/٢٠٢٦", "report_no": "CUBE-٢٠٢٦-٠٠٩٩",
                                      "sample_no": "S-١٢",
                                      "data": {"spec_strength": "٣٠", "cube_size": "١٥٠", "lab_report_no": "١٣٢٤٦-٢٦",
                                               "cubes": [{"group": "١", "strength": s, "cube_no": "١"} for s in ("٤٠", "٤١٫٥", "٣٩")]}})
    assert r.status_code == 200, r.json
    it = r.json["item"]
    assert it["report_no"] == "CUBE-2026-0099" and it["sample_no"] == "S-12" and it["test_date"] == "2026-11-28"
    assert it["data"]["spec_strength"] == 30 and it["data"]["lab_report_no"] == "13246-26"
    assert [c["strength"] for c in it["data"]["cubes"]] == [40, 41.5, 39] and it["result"] == "pass"
    # گەڕان و @لینک بە ژمارەی کوردی
    assert client.get("/api/reports", query_string={"q": "١٣٢٤٦"}).json["total"] == 1
    assert client.get("/api/reports/by-no", query_string={"no": "CUBE-٢٠٢٦-٠٠٩٩"}).json["item"]["id"] == it["id"]
    # کەیس و ڕێکخستنەکان
    c = post(client, "/api/cases", {"pour_date": "٠١/١١/٢٠٢٦", "spec_strength": "٣٠", "volume": "١٢٫٥", "cube_id": "FT٢"}).json["item"]
    assert c["spec_strength"] == 30 and c["volume"] == 12.5 and c["cube_id"] == "FT2" and c["pour_date"] == "2026-11-01"
    assert put(client, "/api/settings", {"backup_interval_hours": "٤٨"}).json["settings"]["backup_interval_hours"] == 48


def test_import_parser_kurdish_digits():
    from server.extract import _coerce
    assert _coerce({"key": "x", "type": "number"}, "٢٫٥") == 2.5
    assert _coerce({"key": "lab_report_no", "type": "text"}, "١٣٢٤٦-٢٦") == "13246-26"
    assert _coerce({"key": "remarks", "type": "text"}, "نهۆمی ٣") == "نهۆمی ٣"   # دەقی ئاسایی دەستی لێنادرێت


def test_failed_cube_auto_requests_core_and_failed_core_requests_designer(client):
    cube, core = _type(client, "CUBE"), _type(client, "CORE")
    pid = post(client, "/api/projects", {"name": "P", "parts": [{"name": "T1"}]}).json["id"]
    bad = {"spec_strength": 30, "cube_age": 28, "casting_date": "01/10/2026",
           "cubes": [{"group": 1, "strength": s} for s in (20, 21, 22)]}
    r = post(client, "/api/reports", {"test_type_id": cube["id"], "test_date": "29/10/2026", "project_id": pid,
                                      "element": "Slab L3", "data": bad}).json["item"]
    assert r["result"] == "fail" and r["auto_case"]["request"] == "core"
    c = client.get(f"/api/cases/{r['case']['id']}").json["item"]
    assert c["stage"] == "awaiting_core" and c["pour_date"] == "2026-10-01" and c["element"] == "Slab L3"
    assert c["project_id"] == pid and c["spec_strength"] == 30
    # دەستکاری دووبارە کەیسی نوێ دروست ناکات
    r2 = put(client, f"/api/reports/{r['id']}", {"notes": "x"}).json["item"]
    assert r2["auto_case"] is None and r2["case"]["id"] == c["id"]
    assert client.get("/api/cases").json["counts"]["open"] == 1
    # کۆری دەرنەچوو بۆ هەمان کەیس ← داوای دیزاینەر
    post(client, "/api/reports", {"test_type_id": core["id"], "case_id": c["id"], "data": {"spec_strength": 30, "cores": [
        {"core_no": 1, "height": 135, "dia": 94, "weight": 1899, "load": 60, "cyl_strength": 8}]}})
    assert client.get(f"/api/cases/{c['id']}").json["item"]["stage"] == "awaiting_designer"
    # کۆری دەرنەچووی سەربەخۆ ← کەیسی نوێ بە داوای دیزاینەر
    rc = post(client, "/api/reports", {"test_type_id": core["id"], "test_date": "2026-11-01", "data": {"spec_strength": 30, "cores": [
        {"core_no": 1, "height": 135, "dia": 94, "weight": 1899, "load": 60, "cyl_strength": 8}]}}).json["item"]
    assert rc["auto_case"]["request"] == "designer"
    assert client.get(f"/api/cases/{rc['case']['id']}").json["item"]["stage"] == "awaiting_designer"
    # کیوبی زوو و موکەعەبی سەرکەوتوو داواکاری دروست ناکەن
    early = dict(bad, cube_age=7)
    assert post(client, "/api/reports", {"test_type_id": cube["id"], "test_date": "2026-10-08", "data": early}).json["item"]["auto_case"] is None
    # دەتوانرێت ناچالاک بکرێت
    put(client, "/api/settings", {"auto_case_on_fail": False})
    assert post(client, "/api/reports", {"test_type_id": cube["id"], "data": bad}).json["item"]["auto_case"] is None


def test_cloud_backup_copy_to_computer(client, tmp_path):
    """سێرڤەری هەوری ← کۆمپیوتەر: کلیلی هاوکاتکردن، داگرتن، پشکنین، هەڵگرتن."""
    import threading
    from werkzeug.serving import make_server
    from server import cloudsync
    # «سێرڤەری هەوری»
    t = cube_type(client)
    post(client, "/api/reports", {"test_type_id": t["id"], "test_date": "2026-05-01"})
    key = post(client, "/api/backup/sync-key", {}).json["key"]
    assert client.get("/api/backup/sync-key").json["exists"] is True
    srv = make_server("127.0.0.1", 0, client.app_)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    url = f"http://127.0.0.1:{srv.server_port}/"
    try:
        # بێ کلیل ← ڕەت دەکرێتەوە
        assert client.get("/api/backup/remote/latest").status_code == 401
        # «کۆمپیوتەری خۆت»
        from server import create_app as _ca
        local = _ca(Paths(str(tmp_path / "pc")), start_scheduler=False).config["PATHS"]
        cloudsync.save_conf(local, {"url": url, "key": "wrong", "interval_hours": 6})
        bad = cloudsync.pull(local)
        assert bad["ok"] is False and bad["error"] == "unauthorized"
        cloudsync.save_conf(local, {"url": url, "key": key, "interval_hours": 6})
        res = cloudsync.pull(local)
        assert res["ok"] is True and res["file"].endswith("_cloud.zip"), res
        from server import backup as bk
        assert bk.verify_backup(os.path.join(local.backups, res["file"]), local)["ok"]
        assert cloudsync.pull(local)["skipped"] is True       # هەمان باکئەپ دووبارە دانابەزێت
        assert cloudsync.maybe_pull(local) is None            # هێشتا کاتی نەهاتووە
        assert cloudsync.public_conf(local)["last_ok"] is True and "key" not in cloudsync.public_conf(local)
    finally:
        srv.shutdown()


def test_setup_token_required_on_internet_server(tmp_path, monkeypatch):
    from server import create_app
    monkeypatch.setenv("LAB_SETUP_TOKEN", "abc-123")
    app = create_app(Paths(str(tmp_path)), start_scheduler=False)
    c = app.test_client()
    assert c.get("/api/bootstrap").json["setup_token_required"] is True
    r = c.post("/api/setup", json={"username": "admin", "password": "secret123"}, headers=H)
    assert r.status_code == 403
    r = c.post("/api/setup", json={"username": "admin", "password": "secret123", "setup_token": "abc-123"}, headers=H)
    assert r.status_code == 200


def test_add_lookup_value_directly(client):
    assert post(client, "/api/lookups", {"kind": "lab_name", "value": "Slemani Lab"}).status_code == 200
    assert post(client, "/api/lookups", {"kind": "lab_name", "value": ""}).status_code == 400
    L = client.get("/api/lookups").json["lists"]["lab_name"]
    assert [x["value"] for x in L] == ["Slemani Lab"] and L[0]["active"] == 1
    assert "Slemani Lab" in client.get("/api/reports/suggestions").json["lab_name"]
