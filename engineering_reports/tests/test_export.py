import re
import zipfile

from docx import Document

from engreport import export_docx, export_pdf


def _xml(p):
    with zipfile.ZipFile(p) as z:
        return z.read("word/document.xml").decode("utf8"), [n for n in z.namelist() if n.startswith("word/media/")]


def test_complete_report_contains_everything(db, sample, tmp_path):
    rid = sample["report_ids"][2]
    p = export_docx.build_report(db, rid, tmp_path / "r.docx")
    xml, media = _xml(p)
    r = db.get_report(rid)
    for txt in [r["report_number"], "ناوەڕۆک", "پوختەی جێبەجێکار", "پێشکەوتنی فیزیکی", "پلان بەرامبەر کرداری",
                "کارە تەواوکراوەکان", "هەڵکەندنی بنچینە", "کارە بەردەوامەکان", "بەستنی ئاسنی بنچینە",
                "دواکەوتن و ڕێگرییەکان", "دابینکەری دووەم", "ئاگادارکردنەوە", "W-03", "چاودێری جۆری",
                "32 MPa", "پلانی کاری مانگی داهاتوو", "ڕاسپاردە", "هەڵسەنگاندنی کۆتایی", "بەڵگەی وێنەیی",
                "وێنەی ژمارە (1)", "پاشکۆکان", "letter3.pdf", "واژوو", "Official stamp", "TOC"]:
        assert txt in xml, txt
    assert "<w:bidi/>" in xml and "<w:bidiVisual/>" in xml and "<w:rtl/>" in xml
    assert "<w:cantSplit/>" in xml and "<w:tblHeader/>" in xml
    assert len(media) >= 5  # cover photo + chart + 3 photos
    with zipfile.ZipFile(p) as z:
        footers = "".join(z.read(n).decode() for n in z.namelist() if n.startswith("word/footer"))
    assert "NUMPAGES" in footers and "PAGE" in footers
    d = Document(str(p))
    sec = d.sections[-1]
    assert round(sec.page_width.cm, 1) == 21.0 and round(sec.page_height.cm, 1) == 29.7
    assert r["report_number"] in "".join(c.text for t in sec.header.tables for c in t._cells)


def test_photos_in_appendix_and_exclusion(db, sample, tmp_path):
    rid = sample["report_ids"][0]
    photos = db.list_attachments("report", rid, images_only=True)
    db.update_attachment(photos[0]["id"], {"include_in_report": 0})
    db.update_report(rid, {"photo_placement": "appendix"})
    xml, media = _xml(export_docx.build_report(db, rid, tmp_path / "a.docx"))
    assert "پاشکۆی A: بەڵگەی وێنەیی" in xml
    assert "12. بەڵگەی وێنەیی" not in xml
    assert xml.count("وێنەی ژمارە (") == 2
    xml2, _ = _xml(export_docx.build_report(db, rid, tmp_path / "f.docx", export_docx.MODE_FULL))
    assert xml2.count("وێنەی ژمارە (") >= 3 + 1  # all report photos + project photo


def test_full_export_embeds_pdf_pages(db, sample, tmp_path):
    rid = sample["report_ids"][1]
    db.set_setting("pdf_pages_in_appendix", "1")
    p = export_docx.build_report(db, rid, tmp_path / "full.docx", export_docx.MODE_FULL)
    xml, media = _xml(p)
    assert "پەڕەی 1 لە 2" in xml
    assert (tmp_path / "full_attachments").is_dir()  # remaining pages -> full file copied beside the report


def test_empty_report_exports(db, tmp_path, qapp):
    pid = db.create_project({"name": "Empty"})
    rid = db.create_report(pid, "2026-02")
    xml, _ = _xml(export_docx.build_report(db, rid, tmp_path / "e.docx"))
    assert "هیچ تۆمارێک" in xml


def test_history_report(db, sample, tmp_path):
    p = export_docx.build_history(db, sample["project_id"], tmp_path / "h.docx",
                                  sample["report_ids"][0], sample["report_ids"][2])
    xml, media = _xml(p)
    for t in ("مێژووی پێشکەوتنی مانگانە", "بەراوردی دوو مانگ", "REP-2026-001", "REP-2026-003", "+10.50",
              "تۆماری ئاگادارکردنەوەکان", "تۆماری دواکەوتن"):
        assert t in xml, t
    assert len(media) >= 1


def test_docx_xml_order_valid(db, sample, tmp_path):
    """Property elements must follow the schema order Word requires."""
    from engreport.docx_rtl import PPR_ORDER, RPR_ORDER, TBLPR_ORDER, TCPR_ORDER
    p = export_docx.build_report(db, sample["report_ids"][2], tmp_path / "o.docx", export_docx.MODE_FULL)
    with zipfile.ZipFile(p) as z:
        xmls = [z.read(n).decode() for n in z.namelist() if re.match(r"word/(document|header\d*|footer\d*|styles)\.xml", n)]
    for xml in xmls:
        for parent, order in (("pPr", PPR_ORDER), ("rPr", RPR_ORDER), ("tblPr", TBLPR_ORDER), ("tcPr", TCPR_ORDER)):
            for m in re.finditer(rf"<w:{parent}>(.*?)</w:{parent}>", xml, re.S):
                inner = re.sub(r"<w:rPr>.*?</w:rPr>", "<w:rPr/>", m.group(1), flags=re.S) if parent == "pPr" else m.group(1)
                tags = ["w:" + t for t in re.findall(r"<w:([A-Za-z]+)[\s/>]", inner)]
                tags = [t for t in tags if t in order]
                top = []
                depth_tags = re.findall(r"<(/?)w:([A-Za-z]+)([^>]*?)(/?)>", inner)
                depth = 0
                for close, name, _, selfclose in depth_tags:
                    if close:
                        depth -= 1
                        continue
                    if depth == 0 and "w:" + name in order:
                        top.append("w:" + name)
                    if not selfclose:
                        depth += 1
                idx = [order.index(t) for t in top]
                assert idx == sorted(idx), (parent, top)
        del tags


def test_builtin_pdf(db, sample, tmp_path):
    d = export_docx.build_report(db, sample["report_ids"][2], tmp_path / "x.docx")
    pdf, method = export_pdf.convert(d, tmp_path / "x.pdf", "h", "f", prefer="builtin")
    assert method == "built-in" and pdf.read_bytes()[:4] == b"%PDF"
