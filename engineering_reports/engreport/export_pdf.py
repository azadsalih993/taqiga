"""PDF export.

The PDF is always produced from the finished Word report so both contain
exactly the same content.  Converters, best first:
  1. Microsoft Word (if installed, via COM) – identical layout, TOC page numbers
  2. LibreOffice (if installed)
  3. Built-in renderer (Qt): converts the .docx structure (headings,
     paragraphs, tables, images) to RTL HTML and prints it to an A4 PDF with
     header and page numbers.  Always available, fully offline.
"""
from __future__ import annotations

import base64
import html
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


# --------------------------------------------------------------- MS Word
def word_available() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import win32com.client  # noqa: F401
        return bool(win32com.client)
    except Exception:
        return False


def word_update_and_convert(docx: Path, pdf: Path | None = None) -> bool:
    """Open in Word, update all fields (TOC page numbers), save; optionally PDF."""
    if not word_available():
        return False
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        try:
            doc = word.Documents.Open(str(docx.resolve()), ReadOnly=False, AddToRecentFiles=False)
            try:
                for i in range(1, doc.TablesOfContents.Count + 1):
                    doc.TablesOfContents(i).Update()
                doc.Fields.Update()
                doc.Save()
                if pdf is not None:
                    doc.SaveAs2(str(pdf.resolve()), FileFormat=17)
            finally:
                doc.Close(False)
        finally:
            word.Quit()
        return pdf is None or pdf.exists()
    except Exception:
        return False


# ----------------------------------------------------------- LibreOffice
def find_soffice() -> str | None:
    for name in ("soffice", "libreoffice"):
        p = shutil.which(name)
        if p:
            return p
    for p in (r"C:\Program Files\LibreOffice\program\soffice.exe",
              r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
              "/Applications/LibreOffice.app/Contents/MacOS/soffice"):
        if os.path.exists(p):
            return p
    return None


def libreoffice_convert(docx: Path, pdf: Path) -> bool:
    exe = find_soffice()
    if not exe:
        return False
    with tempfile.TemporaryDirectory() as td:
        try:
            flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
            subprocess.run([exe, "--headless", f"-env:UserInstallation=file:///{td}/profile".replace("\\", "/"),
                            "--convert-to", "pdf", "--outdir", td, str(docx)],
                           check=True, timeout=240, capture_output=True, creationflags=flags)
        except Exception:
            return False
        out = Path(td) / (docx.stem + ".pdf")
        if not out.exists():
            return False
        shutil.move(str(out), str(pdf))
    return True


# ------------------------------------------------------ built-in renderer
def _run_html(run) -> str:
    t = html.escape(run.text or "")
    if not t:
        return ""
    style = []
    if run.bold:
        t = f"<b>{t}</b>"
    if run.font.color is not None and run.font.color.type is not None and run.font.color.rgb is not None:
        style.append(f"color:#{run.font.color.rgb}")
    if run.font.size:
        style.append(f"font-size:{run.font.size.pt:.1f}pt")
    return f'<span style="{";".join(style)}">{t}</span>' if style else t


def _images_in(par, doc_part) -> list[tuple[str, float]]:
    out = []
    for blip in par._p.iter(qn("a:blip")):
        rid = blip.get(qn("r:embed"))
        if not rid:
            continue
        try:
            part = doc_part.related_parts[rid]
        except KeyError:
            continue
        ext = blip.getparent().getparent().getparent()
        width_cm = 8.0
        for anc in blip.iterancestors():
            if anc.tag == qn("wp:inline") or anc.tag == qn("wp:anchor"):
                e = anc.find(qn("wp:extent"))
                if e is not None:
                    width_cm = int(e.get("cx")) / 360000
                break
        del ext
        mime = part.content_type or "image/png"
        out.append((f"data:{mime};base64," + base64.b64encode(part.blob).decode(), width_cm))
    return out


def _para_html(par, doc_part) -> str:
    style = (par.style.name if par.style is not None else "") or ""
    align = par.alignment
    al = "right"
    if align is not None:
        al = {1: "center", 3: "justify", 0: "left", 2: "right"}.get(int(align), "right")
    imgs = _images_in(par, doc_part)
    inner = "".join(_run_html(r) for r in par.runs)
    # field results (TOC entries) are not runs of the paragraph object in python-docx
    if not inner and par._p.findall(".//" + qn("w:instrText")):
        texts = [t.text for t in par._p.iter(qn("w:t")) if t.text]
        inner = "<br>".join(html.escape(x) for x in texts)
    for src, wcm in imgs:
        inner += f'<img src="{src}" width="{int(wcm * 37.8)}">'
    pb = ""
    if par.paragraph_format.page_break_before:
        pb = "page-break-before:always;"
    if style.startswith("Heading"):
        lvl = style[-1] if style[-1].isdigit() else "2"
        return f'<h{lvl} dir="rtl" style="{pb}">{inner}</h{lvl}>'
    if not inner.strip():
        return f'<p style="margin:0;{pb}">&nbsp;</p>'
    return f'<p dir="rtl" align="{al}" style="margin-top:2px;margin-bottom:4px;{pb}">{inner}</p>'


def _cell_fill(cell) -> str | None:
    tcPr = cell._tc.tcPr
    if tcPr is None:
        return None
    shd = tcPr.find(qn("w:shd"))
    if shd is None:
        return None
    f = shd.get(qn("w:fill"))
    return None if not f or f == "auto" else f


def _table_html(tbl, doc_part) -> str:
    rows = []
    for row in tbl.rows:
        cells = []
        seen = set()
        for cell in row.cells:
            if id(cell._tc) in seen:
                continue
            seen.add(id(cell._tc))
            fill = _cell_fill(cell)
            bg = f' bgcolor="#{fill}"' if fill else ""
            content = "".join(_para_html(p, doc_part) for p in cell.paragraphs)
            for t in cell.tables:
                content += _table_html(t, doc_part)
            cells.append(f"<td{bg} valign=middle>{content}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return ('<table dir="rtl" width="100%" border="1" cellspacing="0" cellpadding="4" '
            'style="border-collapse:collapse;border-color:#a6b4c8;margin-bottom:6px">' + "".join(rows) + "</table>")


def docx_to_html(path: Path, font: str = "Arial") -> str:
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = Document(str(path))
    parts = []
    body = d.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            par = Paragraph(child, d)
            parts.append(_para_html(par, d.part))
            if child.find(".//" + qn("w:sectPr")) is not None:
                parts.append('<p style="page-break-after:always;margin:0"></p>')
        elif child.tag == qn("w:tbl"):
            parts.append(_table_html(Table(child, d), d.part))
    css = (f"body{{font-family:'{font}','Noto Sans Arabic';font-size:11pt;}}"
           "h1{color:#1f3864;font-size:16pt;border-bottom:1px solid #1f3864;margin-top:14px}"
           "h2{color:#2e75b6;font-size:13pt;margin-top:10px}h3{color:#1f3864;font-size:11.5pt}")
    return f'<html dir="rtl"><head><meta charset="utf-8"><style>{css}</style></head><body dir="rtl">' \
           + "".join(parts) + "</body></html>"


def qt_render(docx: Path, pdf: Path, header: str = "", footer: str = "", font: str = "Arial") -> bool:
    from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt
    from PySide6.QtGui import (QAbstractTextDocumentLayout, QFont, QPageLayout, QPageSize, QPainter,
                               QPdfWriter, QTextDocument, QTextOption)
    from .qt_runtime import ensure_gui
    ensure_gui()
    writer = QPdfWriter(str(pdf))
    writer.setResolution(150)
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait, QMarginsF(0, 0, 0, 0)))
    dpi = 150
    page_w = 210 / 25.4 * dpi
    page_h = 297 / 25.4 * dpi
    margin = 20 / 25.4 * dpi
    top = 26 / 25.4 * dpi
    bottom = 22 / 25.4 * dpi
    body_w = page_w - 2 * margin
    body_h = page_h - top - bottom

    doc = QTextDocument()
    doc.setDocumentMargin(0)
    opt = QTextOption()
    opt.setTextDirection(Qt.RightToLeft)
    doc.setDefaultTextOption(opt)
    f = QFont(font)
    f.setPointSizeF(11)
    doc.setDefaultFont(f)
    # QTextDocument units are "pixels" at the paint device resolution; layout at 96 dpi then scale
    scale = dpi / 96
    doc.setPageSize(QSizeF(body_w / scale, body_h / scale))
    doc.setHtml(docx_to_html(docx, font))
    pages = doc.pageCount()
    p = QPainter(writer)
    small = QFont(font)
    small.setPointSizeF(8)
    for i in range(pages):
        if i:
            writer.newPage()
        p.save()
        p.translate(margin, top)
        p.scale(scale, scale)
        clip = QRectF(0, i * body_h / scale, body_w / scale, body_h / scale)
        p.translate(0, -clip.top())
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.clip = clip
        doc.documentLayout().draw(p, ctx)
        p.restore()
        if i > 0:
            p.setFont(small)
            p.setPen(Qt.darkGray)
            p.drawText(QRectF(margin, top * 0.35, body_w, top * 0.4), Qt.AlignRight | Qt.AlignVCenter, header)
            p.drawLine(int(margin), int(top * 0.8), int(page_w - margin), int(top * 0.8))
            p.drawText(QRectF(margin, page_h - bottom * 0.7, body_w, bottom * 0.4), Qt.AlignCenter,
                       f"{footer}   |   پەڕە {i + 1} لە {pages}")
    p.end()
    return pdf.exists()


def convert(docx: Path, pdf: Path | None = None, header: str = "", footer: str = "",
            font: str = "Arial", prefer: str = "auto") -> tuple[Path, str]:
    """Convert; returns (pdf_path, method used)."""
    docx = Path(docx)
    pdf = Path(pdf) if pdf else docx.with_suffix(".pdf")
    if prefer in ("auto", "word") and word_update_and_convert(docx, pdf):
        return pdf, "Microsoft Word"
    if prefer in ("auto", "libreoffice") and libreoffice_convert(docx, pdf):
        return pdf, "LibreOffice"
    if qt_render(docx, pdf, header, footer, font):
        return pdf, "built-in"
    raise RuntimeError("دروستکردنی PDF سەرکەوتوو نەبوو")
