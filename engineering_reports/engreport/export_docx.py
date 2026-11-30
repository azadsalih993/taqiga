"""Official Microsoft Word (.docx) reports — RTL Kurdish, A4.

Three exports:
  * MODE_COMPLETE  – the complete monthly report (all sections, photographs
                     selected for the report, attachment index)
  * MODE_FULL      – the same + every photograph + appendices with the
                     attached documents (images embedded, PDF pages rendered,
                     other files copied beside the .docx)
  * build_history  – project monthly history & comparative progress report
"""
from __future__ import annotations

import io
import shutil
from datetime import date, datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.shared import Cm, Pt

from . import attachments as att_mod
from . import labels, paths
from . import progress as pg
from .docx_rtl import (add_field, add_text, align, cell_shade, cell_valign,
                       keep_table_together, para_border, para_rtl, row_no_split,
                       section_rtl, set_update_fields_on_open, setup_styles, spacing, table_borders,
                       table_cell_margins, table_fixed, table_rtl)
from .sections import (COMPLETED_COLS, DELAY_COLS, FINAL_FIELDS, ONGOING_COLS, PLAN_COLS, QUALITY_FIELDS,
                       REC_FIELDS, SUMMARY_FIELDS)

MODE_COMPLETE = "complete"
MODE_FULL = "full"

PRIMARY = "1F3864"
ACCENT = "2E75B6"
HEAD_FILL = "1F3864"
ALT_FILL = "F2F6FB"
LABEL_FILL = "E8EEF7"
PAGE_W = 17.0  # usable width in cm (A4 21cm - 2 x 2cm)

STATUS_FILL = {pg.GREEN: "1E9E5A", pg.YELLOW: "E0A800", pg.RED: "D64545", pg.BLUE: "2F6FDB", pg.GRAY: "8A94A6"}


def _s(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


class Writer:
    def __init__(self, db):
        self.db = db
        self.font = db.get_setting("report_font") or "Arial"
        try:
            self.size = float(db.get_setting("report_font_size") or 12)
        except ValueError:
            self.size = 12.0
        self.doc = Document()
        setup_styles(self.doc, self.font, self.size, PRIMARY, ACCENT)
        set_update_fields_on_open(self.doc)
        s = self.doc.sections[0]
        self._page_setup(s)
        section_rtl(s)
        self.headings: list[tuple[int, str]] = []
        self.photo_counter = 0
        self.table_counter = 0

    # ----------------------------------------------------------- primitives
    @staticmethod
    def _page_setup(s):
        s.page_width, s.page_height = Cm(21.0), Cm(29.7)
        s.orientation = WD_ORIENT.PORTRAIT
        s.top_margin, s.bottom_margin = Cm(2.3), Cm(2.0)
        s.right_margin, s.left_margin = Cm(2.0), Cm(2.0)
        s.header_distance, s.footer_distance = Cm(1.0), Cm(1.0)

    def p(self, text: str = "", size: float | None = None, bold: bool = False, color: str | None = None,
          how: str = "start", before: float | None = None, after: float | None = None, container=None,
          style: str | None = None, keep_next: bool = False, italic: bool = False):
        c = container if container is not None else self.doc
        par = c.add_paragraph(style=style) if style else c.add_paragraph()
        para_rtl(par)
        align(par, how)
        spacing(par, before, after)
        if keep_next:
            par.paragraph_format.keep_with_next = True
        if text:
            add_text(par, text, self.font, size or self.size, bold, color, italic)
        return par

    def cell_text(self, cell, text, size=None, bold=False, color=None, how="start", fill=None):
        cell.text = ""
        par = cell.paragraphs[0]
        para_rtl(par)
        align(par, how)
        spacing(par, 1, 1)
        lines = _s(text).split("\n") if text not in (None, "") else [""]
        for i, line in enumerate(lines):
            if i:
                par = cell.add_paragraph()
                para_rtl(par)
                align(par, how)
                spacing(par, 0, 1)
            add_text(par, line, self.font, size or self.size - 1.5, bold, color)
        if fill:
            cell_shade(cell, fill)
        cell_valign(cell, "center")

    def heading(self, text: str, level: int = 1, page_break: bool = False):
        h = self.doc.add_paragraph(style=f"Heading {level}")
        para_rtl(h)
        if page_break:
            h.paragraph_format.page_break_before = True
        add_text(h, text, self.font, {1: self.size + 5, 2: self.size + 2, 3: self.size + 0.5}[level], True,
                 PRIMARY if level != 2 else ACCENT)
        self.headings.append((level, text))
        return h

    def text_block(self, text: str, empty: str = "—"):
        text = (text or "").strip()
        if not text:
            self.p(empty, color="7F7F7F", after=6)
            return
        for line in text.splitlines():
            line = line.rstrip()
            if not line.strip():
                continue
            bullet = line.lstrip().startswith(("-", "•", "*", "–"))
            if bullet:
                line = "•  " + line.lstrip()[1:].strip()
            par = self.p(line, how="justify", after=3)
            if bullet:
                par.paragraph_format.right_indent = Cm(0.6)

    def empty_note(self, text="هیچ تۆمارێک بۆ ئەم بەشە لەم مانگەدا نییە (No records this month)."):
        self.p(text, color="7F7F7F", italic=False, after=8, size=self.size - 1)

    def table(self, rows: int, cols: int, widths: list[float]):
        t = self.doc.add_table(rows=rows, cols=cols)
        table_rtl(t)
        table_borders(t)
        table_fixed(t, widths)
        table_cell_margins(t)
        self.table_counter += 1
        return t

    def grid(self, cols: list[tuple], rows: list[dict], number_col: bool = True, size: float | None = None,
             keep_together: bool | None = None):
        """Data table with navy header row (repeated on every page)."""
        size = size or self.size - 2
        widths = [c[4] for c in cols]
        if number_col:
            widths = [0.8] + widths
        scale = PAGE_W / sum(widths)
        widths = [w * scale for w in widths]
        t = self.table(1 + len(rows), len(widths), widths)
        hdr = t.rows[0]
        row_no_split(hdr, header=True)
        heads = (["#"] if number_col else []) + [f"{c[1]}\n{c[2]}" for c in cols]
        for cell, h in zip(hdr.cells, heads):
            self.cell_text(cell, h, size, True, "FFFFFF", "center", HEAD_FILL)
            for par in cell.paragraphs[1:]:
                for r in par.runs:
                    r.font.size = Pt(size - 1.5)
        for i, row in enumerate(rows):
            cells = t.rows[i + 1].cells
            vals = ([str(i + 1)] if number_col else []) + [self._fmt(row.get(c[0]), c[3]) for c in cols]
            fill = ALT_FILL if i % 2 else None
            for j, (cell, v) in enumerate(zip(cells, vals)):
                kind = "num" if number_col and j == 0 else (cols[j - (1 if number_col else 0)][3])
                how = "center" if kind in ("num", "number", "pct", "date") else "start"
                self.cell_text(cell, v, size, False, None, how, fill)
            row_no_split(t.rows[i + 1])
        if keep_together if keep_together is not None else len(rows) <= 12:
            keep_table_together(t)
        self.p("", after=4, size=4)
        return t

    @staticmethod
    def _fmt(v, kind):
        if v in (None, ""):
            return "—"
        if kind == "pct":
            try:
                return f"{float(v):g}%"
            except (TypeError, ValueError):
                return str(v)
        if kind == "number":
            try:
                f = float(v)
                return f"{f:,.2f}".rstrip("0").rstrip(".") if not f.is_integer() else f"{int(f):,}"
            except (TypeError, ValueError):
                return str(v)
        return str(v)

    def kv(self, pairs: list[tuple[str, str]], two_col: bool = True, label_w: float = 4.0,
           size: float | None = None, keep_together: bool = True):
        """Label/value table. two_col → label|value|label|value."""
        size = size or self.size - 1.5
        if two_col:
            vw = PAGE_W / 2 - label_w
            n = (len(pairs) + 1) // 2
            t = self.table(n, 4, [label_w, vw, label_w, vw])
            for i, (k, v) in enumerate(pairs):
                r, c = divmod(i, 2)
                cells = t.rows[r].cells
                self.cell_text(cells[c * 2], k, size, True, PRIMARY, "start", LABEL_FILL)
                self.cell_text(cells[c * 2 + 1], v if v not in (None, "") else "—", size)
            if len(pairs) % 2:
                cells = t.rows[n - 1].cells
                self.cell_text(cells[2], "", size, fill=LABEL_FILL)
                self.cell_text(cells[3], "", size)
        else:
            t = self.table(len(pairs), 2, [label_w + 1.2, PAGE_W - label_w - 1.2])
            for i, (k, v) in enumerate(pairs):
                cells = t.rows[i].cells
                self.cell_text(cells[0], k, size, True, PRIMARY, "start", LABEL_FILL)
                self.cell_text(cells[1], v if v not in (None, "") else "—", size)
        for row in t.rows:
            row_no_split(row)
        if keep_together:
            keep_table_together(t)
        self.p("", after=4, size=4)
        return t

    def picture(self, container_par, stream, w_px, h_px, max_w_cm, max_h_cm):
        ratio = min(max_w_cm / (w_px / 96 * 2.54), max_h_cm / (h_px / 96 * 2.54))
        w_cm = w_px / 96 * 2.54 * ratio
        h_cm = h_px / 96 * 2.54 * ratio
        # scale to the box, keeping aspect ratio (full-resolution pixels are embedded)
        run = container_par.add_run()
        run.add_picture(stream, width=Cm(w_cm), height=Cm(h_cm))
        return run

    # ------------------------------------------------------ header / footer
    def header_footer(self, section, report_no: str, project: str, month_label: str):
        section.header.is_linked_to_previous = False
        section.footer.is_linked_to_previous = False
        hdr = section.header
        hp = hdr.paragraphs[0]
        hp.text = ""
        t = hdr.add_table(1, 3, Cm(PAGE_W))
        table_rtl(t)
        table_borders(t, none=True)
        table_fixed(t, [6.2, 6.6, 4.2])
        org = self.db.get_setting("org_name_ku")
        c = t.rows[0].cells
        self.cell_text(c[0], org, self.size - 3, True, PRIMARY, "start")
        self.cell_text(c[1], f"{project}\n{month_label}", self.size - 3.5, False, "404040", "center")
        self.cell_text(c[2], report_no, self.size - 3, True, ACCENT, "end")
        # move the table before the (empty) first paragraph and give that paragraph the rule
        hp._p.addprevious(t._tbl)
        para_rtl(hp)
        spacing(hp, 0, 0)
        para_border(hp, "bottom", PRIMARY, 8, 1)
        for r in hp.runs:
            r.font.size = Pt(2)

        fp = section.footer.paragraphs[0]
        fp.text = ""
        para_rtl(fp)
        align(fp, "center")
        para_border(fp, "top", "A6B4C8", 4, 4)
        sz = self.size - 3
        add_text(fp, "پەڕە ", self.font, sz, color="595959")
        add_field(fp, "PAGE", "1", self.font, sz, True, "595959")
        add_text(fp, " لە ", self.font, sz, color="595959")
        add_field(fp, "NUMPAGES", "1", self.font, sz, True, "595959")
        add_text(fp, "   |   ", self.font, sz, color="A6B4C8")
        add_text(fp, self.db.get_setting("org_name_en") or "", self.font, sz, color="595959")

    def new_body_section(self, report_no, project, month_label):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        self._page_setup(sec)
        section_rtl(sec)
        sec.different_first_page_header_footer = False
        self.header_footer(sec, report_no, project, month_label)
        return sec

    # ----------------------------------------------------------------- cover
    def cover(self, title_ku: str, title_en: str, project: dict, info: list[tuple[str, str]],
              status: pg.Progress | None = None, cover_photo: dict | None = None):
        logo = (self.db.get_setting("logo_path") or "").strip()
        if logo and Path(logo).is_file():
            par = self.p(how="center", after=4)
            try:
                par.add_run().add_picture(logo, height=Cm(2.6))
            except Exception:
                pass
        else:
            self.p("", after=6)
        parent = self.db.get_setting("org_parent_ku")
        if parent:
            self.p(parent, self.size + 1, True, "404040", "center", after=2)
        self.p(self.db.get_setting("org_name_ku"), self.size + 6, True, PRIMARY, "center", after=0)
        self.p(self.db.get_setting("org_name_en"), self.size + 1, False, ACCENT, "center", after=6)
        rule = self.p("", how="center", after=10)
        para_border(rule, "bottom", ACCENT, 18, 1)

        self.p(title_ku, self.size + 12, True, PRIMARY, "center", after=2)
        self.p(title_en, self.size + 3, False, "595959", "center", after=10)

        t = self.table(1, 1, [PAGE_W - 2])
        cell = t.rows[0].cells[0]
        self.cell_text(cell, project["name"], self.size + 6, True, "FFFFFF", "center", HEAD_FILL)
        par = cell.add_paragraph()
        para_rtl(par)
        align(par, "center")
        add_text(par, f"{project['code']}   •   {project.get('location') or ''}", self.font, self.size,
                 False, "DCE6F2")
        table_borders(t, none=True)
        self.p("", after=4, size=4)

        if cover_photo:
            try:
                stream, w, h = att_mod.export_image_bytes(cover_photo, 1600, 88)
                par = self.p(how="center", after=8)
                self.picture(par, stream, w, h, 10.0, 4.4)
            except Exception:
                pass

        self.kv(info, two_col=False, label_w=4.6, size=self.size - 2)
        if status is not None:
            t = self.table(1, 1, [PAGE_W - 6])
            self.cell_text(t.rows[0].cells[0], "دۆخی پێشکەوتن: " + pg.STATUS_LABELS[status.status],
                           self.size - 0.5, True, "FFFFFF", "center", STATUS_FILL[status.status])
            table_borders(t, none=True)
        self.p(f"ئامادەکراوە بە: {datetime.now().strftime('%Y-%m-%d')}  —  بۆ بەکارهێنانی فەرمی",
               self.size - 3, False, "7F7F7F", "center", before=4, after=0)

    def toc(self, entries: list[str]):
        h = self.p("ناوەڕۆک (Table of Contents)", self.size + 5, True, PRIMARY, "start", after=8)
        para_border(h, "bottom", PRIMARY, 8, 2)
        par = self.p(after=4)
        # Field result pre-filled with the section list; Word refreshes it (with page numbers) on open.
        add_field(par, 'TOC \\o "1-2" \\h \\z \\u', "", self.font, self.size)
        # replace the empty placeholder by one line per entry (inside the field result)
        from docx.oxml import OxmlElement
        placeholder = par.runs[-2]._r
        for i, e in enumerate(entries):
            if i:
                br_r = OxmlElement("w:r")
                br_r.append(OxmlElement("w:br"))
                placeholder.addprevious(br_r)
            placeholder.addprevious(OxmlElement_run(e, self.font, self.size))
        self.p("(ژمارەی پەڕەکان لە کاتی کردنەوەی فایل لە Microsoft Word نوێ دەکرێنەوە — "
               "ئەگەر پرسیاری کرد «Yes» هەڵبژێرە)", self.size - 3, False, "7F7F7F", after=4, before=8)

    # ------------------------------------------------------------ signatures
    def signatures(self, engineer: str, supervisor: str, approver: str, sign_date: str = ""):
        self.heading("واژوو و پەسەندکردن (Signatures & Approval)", 1)
        st = self.db.all_settings()
        w = PAGE_W / 3
        t = self.table(6, 3, [w, w, w])
        heads = ["ئامادەکرا لەلایەن\nPrepared by", "پێداچوونەوە لەلایەن\nReviewed by",
                 "پەسەندکرا لەلایەن\nApproved by"]
        names = [engineer, supervisor, approver]
        titles = [st.get("engineer_title"), st.get("supervisor_title"), st.get("approver_title")]
        for j in range(3):
            self.cell_text(t.rows[0].cells[j], heads[j], self.size - 1.5, True, "FFFFFF", "center", HEAD_FILL)
            self.cell_text(t.rows[1].cells[j], "ناو: " + (names[j] or "........................"),
                           self.size - 1, False, None, "start")
            self.cell_text(t.rows[2].cells[j], "پلە: " + (titles[j] or "........................"),
                           self.size - 1, False, None, "start")
            self.cell_text(t.rows[3].cells[j], "واژوو (Signature):", self.size - 1.5, False, "595959", "start")
            self.cell_text(t.rows[4].cells[j], "بەروار: " + (sign_date or "....../....../.........."),
                           self.size - 1.5, False, None, "start")
            stamp = "شوێنی مۆری فەرمی\nOfficial stamp" if j == 2 else ""
            self.cell_text(t.rows[5].cells[j], stamp, self.size - 2, False, "A6A6A6", "center",
                           "FAFBFD" if j == 2 else None)
        t.rows[3].height = Cm(1.8)
        t.rows[5].height = Cm(3.2)
        keep_table_together(t)


def OxmlElement_run(text, font, size):
    """Bare <w:r> for use inside a field result."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    for a in ("w:ascii", "w:hAnsi", "w:cs"):
        rf.set(qn(a), font)
    rpr.append(rf)
    for tag in ("w:sz", "w:szCs"):
        e = OxmlElement(tag)
        e.set(qn("w:val"), str(int(size * 2)))
        rpr.append(e)
    rpr.append(OxmlElement("w:rtl"))
    r.append(rpr)
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    r.append(t)
    return r


# ====================================================================== data
def collect(db, rid: int) -> dict:
    r = db.get_report(rid)
    if not r or r.get("status") == "purged":
        raise ValueError("ڕاپۆرت نەدۆزرایەوە")
    p = db.get_project(r["project_id"])
    photos = db.list_attachments("report", rid, images_only=True)
    docs = db.list_attachments("report", rid, images_only=False)
    warnings = db.warnings_for_report(rid)
    for w in warnings:
        w["docs"] = db.list_attachments("warning", w["id"])
    return {
        "report": r, "project": p, "progress": pg.compute_for_report(db, rid),
        "history": pg.project_history(db, p["id"]),
        "extensions": db.list_extensions(p["id"]), "ext_days": db.total_extension_days(p["id"]),
        "items": {s: db.get_items(rid, s) for s in ("completed", "ongoing", "delays", "plan")},
        "warnings": warnings, "photos": photos, "docs": docs,
        "project_photos": db.list_attachments("project", p["id"], images_only=True),
    }


def project_pairs(db, p: dict, ext_days: int, rev_end) -> list[tuple[str, str]]:
    return [
        ("ناسنامەی پڕۆژە (Project ID)", p["code"]),
        ("ناوی پڕۆژە", p["name"]),
        ("ژمارەی پڕۆژە", p.get("project_number")),
        ("ژمارەی گرێبەست", p.get("contract_number")),
        ("شوێنی پڕۆژە", p.get("location")),
        ("جۆری پڕۆژە", p.get("project_type")),
        ("وەبەرهێنەر / کۆمپانیا", p.get("investor")),
        ("کۆمپانیای جێبەجێکار", p.get("contractor")),
        ("ئەندازیار/کۆمپانیای ڕاوێژکار", p.get("consultant")),
        ("ئەندازیاری سەرپەرشتیار", p.get("supervising_engineer")),
        ("بەهای گرێبەست", labels.fmt_money(p.get("contract_value"), p.get("currency"))),
        ("دۆخی پڕۆژە", labels.PROJECT_STATUS.get(p.get("status"), p.get("status"))),
        ("بەرواری دەستپێکردن", p.get("start_date")),
        ("بەرواری تەواوبوون (گرێبەست)", p.get("end_date")),
        ("ماوەی گرێبەست", f"{p['duration_days']} ڕۆژ" if p.get("duration_days") else "—"),
        ("درێژکردنەوەی پەسەندکراو", f"{ext_days} ڕۆژ" if ext_days else "نییە"),
        ("بەرواری تەواوبوونی نوێکراوە", str(rev_end) if rev_end else "—"),
    ]


def progress_pairs(pr: pg.Progress) -> list[tuple[str, str]]:
    src = {"report": "لە ڕاپۆرت", "schedule": "لە خشتەی کات", "interpolated": "لە خشتەی کات (ناوەندی)",
           "linear": "پلانی هێڵی لە ماوەی گرێبەست", "none": "خشتە نییە"}[pr.planned_source]
    return [
        ("ڕێژەی پێشکەوتنی پلانکراو (کۆ)", f"{labels.fmt_pct(pr.planned)}  ({src})"),
        ("ڕێژەی پێشکەوتنی کرداری (کۆ)", labels.fmt_pct(pr.actual)),
        ("پێشکەوتنی کۆی مانگی پێشوو", labels.fmt_pct(pr.previous)),
        ("پێشکەوتنی ئەم مانگە", labels.fmt_signed(pr.monthly)),
        ("پێشکەوتنی پلانکراوی ئەم مانگە", labels.fmt_signed(pr.planned_month)),
        ("کۆی پێشکەوتنی کەڵەکەبوو", labels.fmt_pct(pr.actual)),
        ("جیاوازی (کرداری − پلان)", labels.fmt_signed(pr.variance)),
        ("ڕێژەی کاری ماوە", labels.fmt_pct(pr.remaining_work)),
        ("ڕێژەی کاتی تێپەڕیو", labels.fmt_pct(pr.elapsed_pct, 1)),
        ("ماوەی ماوە (ڕۆژ)", "—" if pr.remaining_days is None else
         (f"{pr.remaining_days} ڕۆژ" if pr.remaining_days >= 0 else f"{-pr.remaining_days} ڕۆژ تێپەڕیوە")),
        ("پێوەری کارایی خشتە (SPI)", "—" if pr.spi is None else f"{pr.spi:.2f}"),
        ("هەڵسەنگاندن", pg.STATUS_SHORT[pr.status]),
    ]


def _history_table(w: Writer, hist, highlight_month: str | None = None):
    cols = ["#", "ژمارەی ڕاپۆرت\nReport No.", "مانگ\nMonth", "پلان %\nPlanned", "کرداری %\nActual",
            "پێشکەوتنی مانگ\nMonthly", "جیاوازی\nVariance", "هەڵسەنگاندن\nStatus"]
    widths = [0.8, 2.8, 2.4, 1.8, 1.8, 2.1, 2.0, 3.3]
    t = w.table(1 + len(hist), len(cols), widths)
    row_no_split(t.rows[0], header=True)
    for c, h in zip(t.rows[0].cells, cols):
        w.cell_text(c, h, w.size - 3, True, "FFFFFF", "center", HEAD_FILL)
    for i, (r, pr) in enumerate(hist):
        cells = t.rows[i + 1].cells
        fill = "FFF4CE" if r["month"] == highlight_month else (ALT_FILL if i % 2 else None)
        vals = [str(i + 1), r["report_number"], labels.month_label(r["month"], False), labels.fmt_pct(pr.planned),
                labels.fmt_pct(pr.actual), labels.fmt_signed(pr.monthly), labels.fmt_signed(pr.variance)]
        for c, v in zip(cells, vals):
            w.cell_text(c, v, w.size - 2.5, False, None, "center", fill)
        w.cell_text(cells[7], pg.STATUS_SHORT[pr.status], w.size - 2.5, True, "FFFFFF", "center",
                    STATUS_FILL[pr.status])
        row_no_split(t.rows[i + 1])
    if len(hist) <= 14:
        keep_table_together(t)
    w.p("", after=4, size=4)


def _chart(w: Writer, hist, title: str = ""):
    from . import charts
    from .qt_runtime import ensure_gui
    ensure_gui()
    pts = [(r["month"][2:].replace("-", "/"), pr.planned, pr.actual) for r, pr in hist]
    png = charts.render_png(charts.paint_progress, 620, 290, pts, title, scale=3.0)
    par = w.p(how="center", after=2, keep_next=True)
    par.add_run().add_picture(io.BytesIO(png), width=Cm(16.0))
    w.p("شێوەی (1): بەراوردی پێشکەوتنی پلانکراو و کرداری (Planned vs Actual Progress)",
        w.size - 2.5, False, "595959", "center", after=8)


def _cards(w: Writer, items: list[dict], cols: list[tuple], title_fmt: str):
    for i, it in enumerate(items):
        par = w.p(title_fmt.format(n=i + 1), w.size - 0.5, True, ACCENT, keep_next=True, before=4, after=2)
        del par
        pairs = [(f"{c[1]}", Writer._fmt(it.get(c[0]), c[3])) for c in cols]
        w.kv(pairs, two_col=False, label_w=3.6, size=w.size - 2)


def _photo_section(w: Writer, photos: list[dict], layout: str, heading: str, level: int = 1,
                   page_break: bool = False):
    if not photos:
        return
    w.heading(heading, level, page_break)
    try:
        max_px = int(w.db.get_setting("image_max_px") or 2400)
        quality = int(w.db.get_setting("image_quality") or 92)
    except ValueError:
        max_px, quality = 2400, 92
    per_row = 2 if layout == "grid2" else 1
    box_w = {"grid2": 8.0, "large": 15.5, "medium": 12.0}.get(layout, 8.0)
    box_h = {"grid2": 6.4, "large": 11.5, "medium": 9.0}.get(layout, 6.4)
    rows = (len(photos) + per_row - 1) // per_row
    t = w.table(rows * 2, per_row, [PAGE_W / per_row] * per_row)
    table_borders(t, "D0D7E2", 4, inside=False)
    for idx, ph in enumerate(photos):
        r, c = divmod(idx, per_row)
        img_cell = t.rows[r * 2].cells[c]
        cap_cell = t.rows[r * 2 + 1].cells[c]
        img_cell.text = ""
        par = img_cell.paragraphs[0]
        para_rtl(par)
        align(par, "center")
        spacing(par, 4, 2)
        par.paragraph_format.keep_with_next = True
        w.photo_counter += 1
        try:
            stream, pw, ph_ = att_mod.export_image_bytes(ph, max_px, quality)
            w.picture(par, stream, pw, ph_, box_w, box_h)
        except Exception as e:  # never silently drop: write what failed
            add_text(par, f"[وێنە نەخوێندرایەوە: {ph['original_name']} — {e}]", w.font, w.size - 2,
                     color="C00000")
        no = ph.get("photo_no") or w.photo_counter
        cap = ph.get("caption") or ph.get("description") or ""
        w.cell_text(cap_cell, f"وێنەی ژمارە ({no}): {cap}", w.size - 2, True, PRIMARY, "center")
        meta = " | ".join(x for x in (
            ph.get("taken_date") and f"بەروار: {ph['taken_date']}",
            ph.get("location") and f"شوێن: {ph['location']}",
            ph.get("activity") and f"چالاکی: {ph['activity']}") if x)
        if meta or (ph.get("description") and ph.get("description") != cap):
            mp = cap_cell.add_paragraph()
            para_rtl(mp)
            align(mp, "center")
            spacing(mp, 0, 4)
            if ph.get("description") and ph.get("description") != cap:
                add_text(mp, ph["description"] + ("\n" if meta else ""), w.font, w.size - 3, color="404040")
            if meta:
                add_text(mp, meta, w.font, w.size - 3.5, color="7F7F7F")
        row_no_split(t.rows[r * 2])
        row_no_split(t.rows[r * 2 + 1])
    w.p("", after=4, size=4)


def _attachment_index(w: Writer, docs: list[dict], title: str):
    if not docs:
        return
    w.heading(title, 2)
    cols = [("original_name", "ناوی فایل", "File", "text", 5.0),
            ("category_l", "جۆر", "Type", "text", 3.6),
            ("taken_date", "بەروار", "Date", "date", 2.2),
            ("description", "وەسف", "Description", "text", 5.4)]
    rows = [{**d, "category_l": att_mod.CATEGORIES.get(d["category"], d["category"])} for d in docs]
    w.grid(cols, rows)


def _render_pdf_pages(path: Path, max_pages: int):
    from .qt_runtime import ensure_gui
    ensure_gui()
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize
    from PySide6.QtPdf import QPdfDocument
    doc = QPdfDocument(None)
    doc.load(str(path))
    if doc.status() != QPdfDocument.Status.Ready:
        raise ValueError("PDF ناخوێندرێتەوە")
    out = []
    n = doc.pageCount()
    for i in range(min(n, max_pages)):
        sz = doc.pagePointSize(i)
        scale = 1600 / max(sz.width(), sz.height())
        img = doc.render(i, QSize(int(sz.width() * scale), int(sz.height() * scale)))
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        out.append((bytes(ba), img.width(), img.height()))
    doc.close()
    return out, n


def _appendix_documents(w: Writer, docs: list[dict], out_path: Path, letter: str):
    """Embed attached documents: images, rendered PDF pages; copy the rest."""
    try:
        max_pages = int(w.db.get_setting("pdf_pages_in_appendix") or 10)
    except ValueError:
        max_pages = 10
    copied_dir = out_path.parent / f"{out_path.stem}_attachments"
    for k, d in enumerate(docs, 1):
        src = att_mod.stored_path(d["stored_name"])
        title = f"پاشکۆی {letter}-{k}: {d.get('description') or d['original_name']}"
        w.heading(title, 2, page_break=True)
        w.kv([("ناوی فایل", d["original_name"]),
              ("جۆر", att_mod.CATEGORIES.get(d["category"], d["category"])),
              ("بەروار", d.get("taken_date"))], two_col=False, size=w.size - 2)
        if not src.exists():
            w.p(f"[فایل نەدۆزرایەوە: {d['original_name']}]", color="C00000")
            continue
        if d["is_image"]:
            stream, pw, ph = att_mod.export_image_bytes(d, 2400, 92)
            w.picture(w.p(how="center"), stream, pw, ph, PAGE_W, 21.0)
        elif d["ext"] == ".pdf":
            try:
                pages, total = _render_pdf_pages(src, max_pages)
                for i, (png, pw, ph) in enumerate(pages, 1):
                    par = w.p(how="center", after=2)
                    if i > 1:
                        par.paragraph_format.page_break_before = True
                    w.picture(par, io.BytesIO(png), pw, ph, PAGE_W, 21.5)
                    w.p(f"پەڕەی {i} لە {total}", w.size - 3, False, "7F7F7F", "center")
                if total > len(pages):
                    w.p(f"تێبینی: تەنها {len(pages)} پەڕەی یەکەم لێرە دانراوە؛ فایلی تەواو لە فۆڵدەری "
                        f"«{copied_dir.name}» دایە.", w.size - 2, color="7F7F7F")
                    copied_dir.mkdir(exist_ok=True)
                    shutil.copy2(src, copied_dir / d["original_name"])
            except Exception as e:
                copied_dir.mkdir(exist_ok=True)
                shutil.copy2(src, copied_dir / d["original_name"])
                w.p(f"[PDF نەتوانرا نیشان بدرێت ({e}) — فایلەکە کۆپی کرا بۆ «{copied_dir.name}»]",
                    color="C00000")
        else:
            copied_dir.mkdir(exist_ok=True)
            shutil.copy2(src, copied_dir / d["original_name"])
            w.p(f"ئەم بەڵگەنامەیە ({d['ext']}) ناتوانرێت لەناو Word نیشان بدرێت؛ کۆپییەکی لە فۆڵدەری "
                f"«{copied_dir.name}» لە تەنیشت ئەم ڕاپۆرتە دانراوە.", w.size - 1, color="595959")


# ================================================================ monthly report
def build_report(db, rid: int, out_path: str | Path, mode: str = MODE_COMPLETE) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    d = collect(db, rid)
    r, p, pr = d["report"], d["project"], d["progress"]
    w = Writer(db)
    mlabel = labels.month_label(r["month"])

    # ---- cover
    info = [("ژمارەی ڕاپۆرت (Report No.)", r["report_number"]),
            ("مانگی ڕاپۆرت (Reporting month)", mlabel),
            ("بەرواری ڕاپۆرت (Report date)", r.get("report_date")),
            ("ناسنامەی پڕۆژە (Project ID)", p["code"]),
            ("شوێنی پڕۆژە (Location)", p.get("location")),
            ("ئەندازیاری ڕاپۆرتنووس (Reporting engineer)", r.get("engineer")),
            ("بەرواری ئامادەکردن (Preparation date)", r.get("prep_date")),
            ("دۆخی ڕاپۆرت", labels.REPORT_STATUS.get(r["status"], r["status"]))]
    cover_photo = d["project_photos"][0] if d["project_photos"] else None
    w.cover("ڕاپۆرتی مانگانەی ئەندازیاری", "Monthly Engineering Progress Report", p, info, pr, cover_photo)

    # ---- body section
    w.new_body_section(r["report_number"], p["name"], mlabel)

    sections_titles = [
        "1. زانیاری ڕاپۆرت و پڕۆژە (Report & Project Information)",
        "2. پوختەی جێبەجێکار (Executive Summary)",
        "3. پێشکەوتنی فیزیکی (Physical Progress)",
        "4. کارە تەواوکراوەکان (Completed Works)",
        "5. کارە بەردەوامەکان (Ongoing Works)",
        "6. دواکەوتن و ڕێگرییەکان (Delays & Obstacles)",
        "7. ئاگادارکردنەوە و نووسراوە فەرمییەکان (Warnings & Official Notifications)",
        "8. چاودێری جۆری و تێبینییە تەکنیکییەکان (Quality & Technical Observations)",
        "9. پلانی کاری مانگی داهاتوو (Next Month's Work Plan)",
        "10. ڕاسپاردە و داواکارییەکان (Recommendations & Requests)",
        "11. هەڵسەنگاندنی کۆتایی و دەرئەنجامە ئەندازیارییەکان (Final Assessment & Conclusions)",
    ]
    all_photos = d["photos"]
    if mode == MODE_FULL:
        selected = all_photos
    else:
        selected = [x for x in all_photos if x["include_in_report"]]

    def placement(ph):
        pl = ph.get("placement") or "default"
        return r["photo_placement"] if pl == "default" else pl
    inline_photos = [x for x in selected if placement(x) == "inline"]
    appendix_photos = [x for x in selected if placement(x) == "appendix"]
    warn_docs = [doc for wn in d["warnings"] for doc in wn["docs"]]
    all_docs = d["docs"] + warn_docs
    toc_entries = list(sections_titles)
    if inline_photos:
        toc_entries.append("12. بەڵگەی وێنەیی (Photographic Documentation)")
    toc_entries.append("پاشکۆکان (Appendices & Attachments)")
    toc_entries.append("واژوو و پەسەندکردن (Signatures & Approval)")
    w.toc(toc_entries)

    # 1. information
    w.heading(sections_titles[0], 1, page_break=True)
    w.heading("1.1 زانیاری ڕاپۆرت (Report information)", 2)
    w.kv(info[:7])
    w.heading("1.2 زانیاری پڕۆژە (Project information)", 2)
    w.kv(project_pairs(db, p, d["ext_days"], pr.revised_end))
    if d["extensions"]:
        w.heading("1.3 درێژکردنەوە پەسەندکراوەکان (Approved extensions)", 2)
        w.grid([("days", "ماوە (ڕۆژ)", "Days", "number", 2.0),
                ("approval_date", "بەرواری پەسەندکردن", "Approval date", "date", 3.0),
                ("reference", "ژمارەی نووسراو", "Reference", "text", 3.5),
                ("reason", "هۆکار", "Reason", "text", 7.0)], d["extensions"])
    if (p.get("description") or "").strip():
        w.heading("وەسفی پڕۆژە (Project description)", 3)
        w.text_block(p["description"])
    if (p.get("specifications") or "").strip():
        w.heading("تایبەتمەندییەکانی پڕۆژە (Project specifications)", 3)
        w.text_block(p["specifications"])

    # 2. executive summary
    w.heading(sections_titles[1], 1)
    for key, ku, en in SUMMARY_FIELDS:
        w.heading(f"{ku} ({en})", 3)
        w.text_block(r.get(key))

    # 3. physical progress
    w.heading(sections_titles[2], 1)
    w.heading("3.1 پوختەی پێشکەوتن (Progress summary)", 2)
    w.kv(progress_pairs(pr))
    t = w.table(1, 1, [PAGE_W])
    w.cell_text(t.rows[0].cells[0], pr.label + ("\n" + " — ".join(pr.reasons) if pr.reasons else ""),
                w.size - 1, True, "FFFFFF", "center", STATUS_FILL[pr.status])
    table_borders(t, none=True)
    w.p("", after=4, size=4)
    w.heading("3.2 خشتەی پلان بەرامبەر کرداری (Planned vs Actual Progress)", 2)
    hist = [h for h in d["history"] if h[0]["month"] <= r["month"]]
    _history_table(w, hist, r["month"])
    if hist:
        _chart(w, hist)

    # 4-6
    w.heading(sections_titles[3], 1)
    if d["items"]["completed"]:
        w.grid(COMPLETED_COLS, d["items"]["completed"])
    else:
        w.empty_note()
    w.heading(sections_titles[4], 1)
    if d["items"]["ongoing"]:
        w.grid(ONGOING_COLS, d["items"]["ongoing"])
    else:
        w.empty_note()
    w.heading(sections_titles[5], 1)
    if d["items"]["delays"]:
        _cards(w, d["items"]["delays"], DELAY_COLS, "کێشە / دواکەوتنی ژمارە ({n})")
    else:
        w.empty_note("هیچ دواکەوتن یان ڕێگرییەک لەم مانگەدا تۆمار نەکراوە.")

    # 7 warnings
    w.heading(sections_titles[6], 1)
    if d["warnings"]:
        for i, wn in enumerate(d["warnings"], 1):
            w.p(f"ئاگادارکردنەوەی ژمارە ({i}): {wn.get('warning_no') or ''}", w.size - 0.5, True, ACCENT,
                keep_next=True, before=4, after=2)
            docs_txt = "، ".join(x["original_name"] for x in wn["docs"]) or "—"
            w.kv([("ژمارەی ئاگادارکردنەوە", wn.get("warning_no")), ("بەروار", wn.get("warning_date")),
                  ("بابەت", wn.get("subject")), ("ئاراستەکراو بۆ", wn.get("recipient")),
                  ("وەسف", wn.get("description")), ("کرداری چاکسازی داواکراو", wn.get("corrective_action")),
                  ("دوا وادەی وەڵام", wn.get("deadline")),
                  ("دۆخی وەڵام", labels.WARNING_STATUS.get(wn["response_status"], wn["response_status"])
                   + (f" ({wn['response_date']})" if wn.get("response_date") else "")),
                  ("تێبینی وەڵام", wn.get("response_notes")),
                  ("بەڵگەنامە پاڵپشتەکان", docs_txt)], two_col=False, size=w.size - 2)
    else:
        w.empty_note("هیچ ئاگادارکردنەوە یان نووسراوێکی فەرمی لەم مانگەدا تۆمار نەکراوە.")

    # 8 quality
    w.heading(sections_titles[7], 1)
    w.kv([(f"{ku}\n{en}", r.get(k) or "—") for k, ku, en in QUALITY_FIELDS], two_col=False, label_w=4.0,
         size=w.size - 1.5, keep_together=False)

    # 9 plan
    w.heading(sections_titles[8], 1)
    if d["items"]["plan"]:
        w.grid(PLAN_COLS, d["items"]["plan"])
    else:
        w.empty_note()

    # 10 recommendations
    w.heading(sections_titles[9], 1)
    w.kv([(f"{ku}\n{en}", r.get(k) or "—") for k, ku, en in REC_FIELDS], two_col=False, label_w=4.0,
         size=w.size - 1.5, keep_together=False)

    # 11 final assessment
    w.heading(sections_titles[10], 1)
    vals = []
    for k, ku, en in FINAL_FIELDS:
        v = r.get(k)
        if k == "final_on_schedule":
            v = labels.ON_SCHEDULE.get(v or "", v)
        vals.append((f"{ku}\n{en}", v or "—"))
    vals.insert(1, ("هەڵسەنگاندنی سیستەم بەپێی خشتەی پەسەندکراو\nSchedule-based assessment",
                    pr.label))
    w.kv(vals, two_col=False, label_w=4.0, size=w.size - 1.5, keep_together=False)

    # 12 photographs (inline)
    if inline_photos:
        _photo_section(w, inline_photos, r.get("photo_layout") or "grid2",
                       "12. بەڵگەی وێنەیی (Photographic Documentation)", 1, page_break=True)

    # appendices
    w.heading("پاشکۆکان (Appendices & Attachments)", 1, page_break=True)
    letter = ord("A")
    if appendix_photos:
        _photo_section(w, appendix_photos, r.get("photo_layout") or "grid2",
                       f"پاشکۆی {chr(letter)}: بەڵگەی وێنەیی (Appendix {chr(letter)}: Photographic Documentation)",
                       2)
        letter += 1
    if mode == MODE_FULL and d["project_photos"]:
        _photo_section(w, d["project_photos"], "grid2",
                       f"پاشکۆی {chr(letter)}: وێنەکانی پڕۆژە (Appendix {chr(letter)}: Project photographs)", 2)
        letter += 1
    if all_docs:
        _attachment_index(w, all_docs, f"پاشکۆی {chr(letter)}: لیستی هاوپێچەکان (Appendix {chr(letter)}: "
                                       "List of attachments)")
        if mode == MODE_FULL:
            _appendix_documents(w, all_docs, out_path, chr(letter))
        letter += 1
    if letter == ord("A"):
        w.empty_note("هیچ پاشکۆیەک بۆ ئەم ڕاپۆرتە نییە (No appendices).")

    # signatures
    w.signatures(r.get("engineer") or db.get_setting("engineer_name"),
                 r.get("supervisor_name") or db.get_setting("supervisor_name"),
                 r.get("approver_name") or "", "")
    w.doc.core_properties.title = f"{r['report_number']} — {p['name']} — {r['month']}"
    w.doc.core_properties.author = r.get("engineer") or ""
    w.doc.core_properties.subject = "Monthly Engineering Progress Report"
    w.doc.save(str(out_path))
    db.log("report", rid, "export", f"{mode}: {out_path.name}", p["id"])
    return out_path


# ============================================================ history report
def compare_rows(db, rid_a: int, rid_b: int) -> list[tuple[str, str, str, str]]:
    ra, rb = db.get_report(rid_a), db.get_report(rid_b)
    pa, pb = pg.compute_for_report(db, rid_a), pg.compute_for_report(db, rid_b)

    def num(a, b, f=labels.fmt_pct):
        diff = "—" if a is None or b is None else f"{b - a:+.2f}"
        return f(a), f(b), diff

    def cnt(sec):
        a, b = len(db.get_items(rid_a, sec)), len(db.get_items(rid_b, sec))
        return str(a), str(b), f"{b - a:+d}"
    wa, wb = len(db.warnings_for_report(rid_a)), len(db.warnings_for_report(rid_b))
    fa, fb = len(db.list_attachments("report", rid_a, images_only=True)), \
        len(db.list_attachments("report", rid_b, images_only=True))
    rows = [
        ("ژمارەی ڕاپۆرت", ra["report_number"], rb["report_number"], ""),
        ("مانگ", labels.month_label(ra["month"], False), labels.month_label(rb["month"], False), ""),
        ("پێشکەوتنی پلانکراو", *num(pa.planned, pb.planned)),
        ("پێشکەوتنی کرداری", *num(pa.actual, pb.actual)),
        ("پێشکەوتنی مانگانە", *num(pa.monthly, pb.monthly, labels.fmt_signed)),
        ("جیاوازی لە پلان", *num(pa.variance, pb.variance, labels.fmt_signed)),
        ("کاری ماوە", *num(pa.remaining_work, pb.remaining_work)),
        ("کاتی تێپەڕیو", *num(pa.elapsed_pct, pb.elapsed_pct)),
        ("هەڵسەنگاندن", pg.STATUS_SHORT[pa.status], pg.STATUS_SHORT[pb.status], ""),
        ("ژمارەی کارە تەواوکراوەکان", *cnt("completed")),
        ("ژمارەی کارە بەردەوامەکان", *cnt("ongoing")),
        ("ژمارەی دواکەوتن/ڕێگری", *cnt("delays")),
        ("ژمارەی ئاگادارکردنەوەکان", str(wa), str(wb), f"{wb - wa:+d}"),
        ("ژمارەی وێنەکان", str(fa), str(fb), f"{fb - fa:+d}"),
    ]
    return rows


def build_history(db, pid: int, out_path: str | Path, rid_a: int | None = None,
                  rid_b: int | None = None) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    p = db.get_project(pid)
    hist = pg.project_history(db, pid)
    w = Writer(db)
    ext = db.total_extension_days(pid)
    last = hist[-1][1] if hist else None
    period = f"{labels.month_label(hist[0][0]['month'], False)} — {labels.month_label(hist[-1][0]['month'], False)}" \
        if hist else "—"
    info = [("ناسنامەی پڕۆژە (Project ID)", p["code"]), ("شوێن (Location)", p.get("location")),
            ("ماوەی ڕاپۆرتەکان (Period)", period), ("ژمارەی ڕاپۆرتەکان", str(len(hist))),
            ("دوایین پێشکەوتنی کرداری", labels.fmt_pct(last.actual) if last else "—"),
            ("بەرواری ئامادەکردن", date.today().isoformat())]
    pphotos = db.list_attachments("project", pid, images_only=True)
    w.cover("ڕاپۆرتی مێژووی مانگانە و بەراوردی پێشکەوتن",
            "Project Monthly History & Comparative Progress Report", p, info, last,
            pphotos[0] if pphotos else None)
    w.new_body_section(f"HIST-{p['code']}", p["name"], period)
    titles = ["1. زانیاری پڕۆژە (Project Information)",
              "2. مێژووی پێشکەوتنی مانگانە (Monthly Progress History)",
              "3. بەراوردی دوو مانگ (Two-Month Comparison)",
              "4. پوختەی ڕاپۆرتە مانگانەکان (Monthly Report Summaries)",
              "5. تۆماری ئاگادارکردنەوەکان (Warnings Register)",
              "6. تۆماری دواکەوتن و ڕێگرییەکان (Delays Register)"]
    w.toc(titles + ["واژوو و پەسەندکردن (Signatures & Approval)"])
    w.heading(titles[0], 1, page_break=True)
    w.kv(project_pairs(db, p, ext, pg.revised_end(p, ext)))

    w.heading(titles[1], 1)
    if hist:
        _history_table(w, hist)
        _chart(w, hist)
    else:
        w.empty_note("هیچ ڕاپۆرتێکی مانگانە بۆ ئەم پڕۆژەیە نییە.")

    w.heading(titles[2], 1)
    if len(hist) >= 2 or (rid_a and rid_b):
        a = rid_a or hist[0][0]["id"]
        b = rid_b or hist[-1][0]["id"]
        rows = compare_rows(db, a, b)
        t = w.table(1 + len(rows), 4, [5.0, 4.2, 4.2, 3.6])
        row_no_split(t.rows[0], header=True)
        for c, h in zip(t.rows[0].cells, ["پێوەر\nIndicator", "ڕاپۆرتی یەکەم\nReport A",
                                          "ڕاپۆرتی دووەم\nReport B", "گۆڕانکاری\nChange"]):
            w.cell_text(c, h, w.size - 2, True, "FFFFFF", "center", HEAD_FILL)
        for i, row in enumerate(rows):
            for j, (c, v) in enumerate(zip(t.rows[i + 1].cells, row)):
                w.cell_text(c, v or "", w.size - 2, j == 0, PRIMARY if j == 0 else None,
                            "start" if j == 0 else "center", LABEL_FILL if j == 0 else (ALT_FILL if i % 2 else None))
        keep_table_together(t)
        w.p("", after=4, size=4)
    else:
        w.empty_note("بۆ بەراورد لانیکەم دوو ڕاپۆرت پێویستە.")

    w.heading(titles[3], 1)
    for r, pr in hist:
        w.heading(f"{r['report_number']} — {labels.month_label(r['month'])}", 2)
        w.kv([("پلان / کرداری", f"{labels.fmt_pct(pr.planned)} / {labels.fmt_pct(pr.actual)}"),
              ("پێشکەوتنی مانگ", labels.fmt_signed(pr.monthly)),
              ("جیاوازی", labels.fmt_signed(pr.variance)), ("هەڵسەنگاندن", pg.STATUS_SHORT[pr.status])],
             size=w.size - 2)
        for key, ku, en in (SUMMARY_FIELDS[0], SUMMARY_FIELDS[2], FINAL_FIELDS[2]):
            if (r.get(key) or "").strip():
                w.p(f"{ku}:", w.size - 1, True, ACCENT, keep_next=True, after=1)
                w.text_block(r.get(key))
    if not hist:
        w.empty_note()

    w.heading(titles[4], 1)
    warns = db.list_warnings(pid)
    if warns:
        cols = [("warning_no", "ژمارە", "No.", "text", 2.4), ("warning_date", "بەروار", "Date", "date", 2.2),
                ("subject", "بابەت", "Subject", "text", 4.4), ("recipient", "بۆ", "Recipient", "text", 2.6),
                ("deadline", "دوا وادە", "Deadline", "date", 2.2), ("status_l", "دۆخ", "Status", "text", 2.4)]
        w.grid(cols, [{**x, "status_l": labels.WARNING_STATUS.get(x["response_status"], x["response_status"])}
                      for x in reversed(warns)])
    else:
        w.empty_note("هیچ ئاگادارکردنەوەیەک تۆمار نەکراوە.")

    w.heading(titles[5], 1)
    drows = []
    for r, _ in hist:
        for it in db.get_items(r["id"], "delays"):
            drows.append({**it, "month": r["month"]})
    if drows:
        w.grid([("month", "مانگ", "Month", "text", 1.8)] + [c[:4] + (2.6 if c[0] in ("problem", "reason", "solution")
                                                                   else 1.9,) for c in DELAY_COLS[:7]], drows,
               keep_together=False)
    else:
        w.empty_note("هیچ دواکەوتنێک تۆمار نەکراوە.")

    w.signatures(db.get_setting("engineer_name"), db.get_setting("supervisor_name"), "", "")
    w.doc.core_properties.title = f"History — {p['name']}"
    w.doc.save(str(out_path))
    db.log("project", pid, "export", f"history: {out_path.name}", pid)
    return out_path


def default_filename(db, rid: int, mode: str) -> Path:
    r = db.get_report(rid)
    p = db.get_project(r["project_id"])
    safe = "".join(ch for ch in p["name"] if ch not in '<>:"/\\|?*').strip()[:60]
    suffix = "" if mode == MODE_COMPLETE else "_full"
    return paths.exports_dir() / f"{r['report_number']}_{r['month']}_{safe}{suffix}.docx"


def default_history_filename(db, pid: int) -> Path:
    p = db.get_project(pid)
    safe = "".join(ch for ch in p["name"] if ch not in '<>:"/\\|?*').strip()[:60]
    return paths.exports_dir() / f"History_{p['code']}_{safe}_{date.today().isoformat()}.docx"


