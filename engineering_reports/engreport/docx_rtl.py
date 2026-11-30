"""Low-level helpers for right-to-left (Kurdish Sorani) Word documents.

python-docx has no RTL API, so the OOXML elements are written directly and
always inserted in the order required by the schema (Word refuses to open
files with misordered properties)."""
from __future__ import annotations

import re

from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ARABIC_RE = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")

PPR_ORDER = ["w:pStyle", "w:keepNext", "w:keepLines", "w:pageBreakBefore", "w:framePr", "w:widowControl",
             "w:numPr", "w:suppressLineNumbers", "w:pBdr", "w:shd", "w:tabs", "w:suppressAutoHyphens",
             "w:kinsoku", "w:wordWrap", "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE",
             "w:autoSpaceDN", "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind",
             "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc", "w:textDirection",
             "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr",
             "w:sectPr", "w:pPrChange"]
RPR_ORDER = ["w:rStyle", "w:rFonts", "w:b", "w:bCs", "w:i", "w:iCs", "w:caps", "w:smallCaps", "w:strike",
             "w:dstrike", "w:outline", "w:shadow", "w:emboss", "w:imprint", "w:noProof", "w:snapToGrid",
             "w:vanish", "w:webHidden", "w:color", "w:spacing", "w:w", "w:kern", "w:position", "w:sz",
             "w:szCs", "w:highlight", "w:u", "w:effect", "w:bdr", "w:shd", "w:fitText", "w:vertAlign",
             "w:rtl", "w:cs", "w:em", "w:lang", "w:eastAsianLayout", "w:specVanish", "w:oMath"]
TBLPR_ORDER = ["w:tblStyle", "w:tblpPr", "w:tblOverlap", "w:bidiVisual", "w:tblStyleRowBandSize",
               "w:tblStyleColBandSize", "w:tblW", "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders",
               "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption", "w:tblDescription"]
TCPR_ORDER = ["w:cnfStyle", "w:tcW", "w:gridSpan", "w:hMerge", "w:vMerge", "w:tcBorders", "w:shd",
              "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign", "w:hideMark"]
SECTPR_ORDER = ["w:headerReference", "w:footerReference", "w:footnotePr", "w:endnotePr", "w:type",
                "w:pgSz", "w:pgMar", "w:paperSrc", "w:pgBorders", "w:lnNumType", "w:pgNumType", "w:cols",
                "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg", "w:textDirection", "w:bidi",
                "w:rtlGutter", "w:docGrid", "w:printerSettings", "w:sectPrChange"]


def _ptag(el) -> str:
    return "w:" + el.tag.split("}")[1] if "}" in el.tag else el.tag


def set_child(parent, tag: str, order: list[str], attrs: dict | None = None, replace: bool = True):
    """Get or create ``tag`` under ``parent`` respecting ``order``."""
    el = parent.find(qn(tag))
    if el is not None and replace:
        if attrs:
            for k, v in attrs.items():
                el.set(qn(k), str(v))
        return el
    el = OxmlElement(tag)
    for k, v in (attrs or {}).items():
        el.set(qn(k), str(v))
    pos = order.index(tag)
    later = set(order[pos + 1:])
    for i, ch in enumerate(parent):
        if _ptag(ch) in later:
            parent.insert(i, el)
            return el
    parent.append(el)
    return el


def is_rtl_text(text: str) -> bool:
    return bool(ARABIC_RE.search(text or ""))


def para_rtl(p, rtl: bool = True):
    pPr = p._p.get_or_add_pPr()
    if rtl:
        set_child(pPr, "w:bidi", PPR_ORDER)
    else:
        el = pPr.find(qn("w:bidi"))
        if el is not None:
            pPr.remove(el)
    return p


def style_run(run, font: str | None = None, size: float | None = None, bold: bool | None = None,
              color: str | None = None, italic: bool | None = None, rtl: bool | None = None):
    rPr = run._r.get_or_add_rPr()
    if font:
        set_child(rPr, "w:rFonts", RPR_ORDER, {"w:ascii": font, "w:hAnsi": font, "w:cs": font,
                                               "w:eastAsia": font})
    if bold is not None:
        run.bold = bold
        b = set_child(rPr, "w:bCs", RPR_ORDER)
        if not bold:
            b.set(qn("w:val"), "0")
    if italic is not None:
        run.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color.lstrip("#").upper())
    if size:
        run.font.size = Pt(size)
        set_child(rPr, "w:szCs", RPR_ORDER, {"w:val": int(round(size * 2))})
    if rtl:
        set_child(rPr, "w:rtl", RPR_ORDER)
    return run


def add_text(p, text: str, font: str, size: float, bold: bool = False, color: str | None = None,
             italic: bool = False):
    """Add text to a paragraph, splitting it into RTL / LTR runs so Latin
    words, numbers and codes keep their correct order inside Kurdish text."""
    text = "" if text is None else str(text)
    if not text:
        return p
    if not is_rtl_text(text):
        style_run(p.add_run(text), font, size, bold, color, italic or None, rtl=False)
        return p
    if text.rstrip().endswith((")", ".")):
        text += "\u200f"  # RLM keeps trailing Latin punctuation on the correct side in RTL lines
    style_run(p.add_run(text), font, size, bold, color, italic or None, rtl=True)
    return p


def align(p, how: str = "start"):
    """'start' = right in an RTL paragraph (default), 'center', 'justify', 'end'."""
    if how == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif how == "justify":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    elif how == "end":
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    else:
        p.alignment = None
    return p


def spacing(p, before: float | None = None, after: float | None = None, line: float | None = None):
    pf = p.paragraph_format
    if before is not None:
        pf.space_before = Pt(before)
    if after is not None:
        pf.space_after = Pt(after)
    if line is not None:
        pf.line_spacing = line
    return p


def para_border(p, side: str = "bottom", color: str = "1F3864", size: int = 12, space: int = 4):
    pPr = p._p.get_or_add_pPr()
    bdr = set_child(pPr, "w:pBdr", PPR_ORDER)
    el = OxmlElement(f"w:{side}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(size))
    el.set(qn("w:space"), str(space))
    el.set(qn("w:color"), color)
    bdr.append(el)


def para_shade(p, fill: str):
    pPr = p._p.get_or_add_pPr()
    set_child(pPr, "w:shd", PPR_ORDER, {"w:val": "clear", "w:color": "auto", "w:fill": fill})


def table_rtl(table):
    tblPr = table._tbl.tblPr
    set_child(tblPr, "w:bidiVisual", TBLPR_ORDER)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    return table


def table_borders(table, color: str = "A6B4C8", size: int = 4, inside: bool = True, none: bool = False):
    tblPr = table._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    b = set_child(tblPr, "w:tblBorders", TBLPR_ORDER)
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        if none or (not inside and side.startswith("inside")):
            el.set(qn("w:val"), "nil")
        else:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(size))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), color)
        b.append(el)


def table_fixed(table, widths_cm: list[float]):
    tblPr = table._tbl.tblPr
    set_child(tblPr, "w:tblLayout", TBLPR_ORDER, {"w:type": "fixed"})
    total = sum(widths_cm)
    set_child(tblPr, "w:tblW", TBLPR_ORDER, {"w:w": int(total * 567), "w:type": "dxa"})
    grid = table._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths_cm):
        gc.set(qn("w:w"), str(int(w * 567)))
    for row in table.rows:
        for cell, w in zip(row.cells, widths_cm):
            cell.width = Cm(w)


def table_cell_margins(table, top=60, bottom=60, start=100, end=100):
    tblPr = table._tbl.tblPr
    mar = set_child(tblPr, "w:tblCellMar", TBLPR_ORDER)
    for side, v in (("top", top), ("left", start), ("bottom", bottom), ("right", end)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(v))
        el.set(qn("w:type"), "dxa")
        mar.append(el)


def cell_shade(cell, fill: str):
    tcPr = cell._tc.get_or_add_tcPr()
    set_child(tcPr, "w:shd", TCPR_ORDER, {"w:val": "clear", "w:color": "auto", "w:fill": fill.lstrip("#")})


def cell_valign(cell, how: str = "center"):
    tcPr = cell._tc.get_or_add_tcPr()
    set_child(tcPr, "w:vAlign", TCPR_ORDER, {"w:val": how})


def cell_borders_none(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    b = set_child(tcPr, "w:tcBorders", TCPR_ORDER)
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "nil")
        b.append(el)


def row_no_split(row, header: bool = False):
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))
    if header and trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


def keep_table_together(table):
    """Ask Word to keep a (short) table on one page: every paragraph except
    those of the last row is 'keep with next'."""
    rows = table.rows
    for row in rows[:-1]:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True
    for row in rows:
        row_no_split(row)


def add_field(p, instr: str, placeholder: str, font: str, size: float, bold: bool = False,
              color: str | None = None):
    """Complex field (PAGE, NUMPAGES, TOC ...)."""
    def fld(kind):
        r = p.add_run()
        style_run(r, font, size, bold, color)
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
        if kind == "begin":
            el.set(qn("w:dirty"), "true")
        r._r.append(el)
        return r
    fld("begin")
    r = p.add_run()
    style_run(r, font, size, bold, color)
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r._r.append(it)
    fld("separate")
    style_run(p.add_run(placeholder), font, size, bold, color)
    fld("end")


def section_rtl(section, restart_numbering: bool = False):
    sectPr = section._sectPr
    set_child(sectPr, "w:bidi", SECTPR_ORDER)
    if restart_numbering:
        set_child(sectPr, "w:pgNumType", SECTPR_ORDER, {"w:start": 1})


def set_update_fields_on_open(doc):
    settings = doc.settings.element
    el = settings.find(qn("w:updateFields"))
    if el is None:
        el = OxmlElement("w:updateFields")
        settings.append(el)
    el.set(qn("w:val"), "true")


def setup_styles(doc, font: str, size: float, primary: str = "1F3864", accent: str = "2E75B6"):
    """Document defaults & heading styles for an RTL Kurdish report."""
    styles_el = doc.styles.element
    dd = styles_el.find(qn("w:docDefaults"))
    if dd is None:
        dd = OxmlElement("w:docDefaults")
        styles_el.insert(0, dd)
    rpd = dd.find(qn("w:rPrDefault"))
    if rpd is None:
        rpd = OxmlElement("w:rPrDefault")
        dd.insert(0, rpd)
    rpr = rpd.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        rpd.append(rpr)
    set_child(rpr, "w:rFonts", RPR_ORDER, {"w:ascii": font, "w:hAnsi": font, "w:cs": font, "w:eastAsia": font})
    for t in ("w:sz", "w:szCs"):
        set_child(rpr, t, RPR_ORDER, {"w:val": int(size * 2)})
    set_child(rpr, "w:lang", RPR_ORDER, {"w:val": "en-US", "w:bidi": "ar-IQ"})
    ppd = dd.find(qn("w:pPrDefault"))
    if ppd is None:
        ppd = OxmlElement("w:pPrDefault")
        dd.append(ppd)
    ppr = ppd.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr")
        ppd.append(ppr)
    set_child(ppr, "w:bidi", PPR_ORDER)

    normal = doc.styles["Normal"]
    normal.font.name = font
    normal.font.size = Pt(size)
    npr = normal.element.get_or_add_rPr()
    set_child(npr, "w:rFonts", RPR_ORDER, {"w:ascii": font, "w:hAnsi": font, "w:cs": font})
    set_child(npr, "w:szCs", RPR_ORDER, {"w:val": int(size * 2)})
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.15
    set_child(normal.element.get_or_add_pPr(), "w:bidi", PPR_ORDER)

    spec = {"Heading 1": (size + 5, primary, 14, 6), "Heading 2": (size + 2, accent, 10, 4),
            "Heading 3": (size + 0.5, primary, 8, 3), "Title": (size + 14, primary, 0, 6)}
    for name, (sz, col, before, after) in spec.items():
        st = doc.styles[name]
        st.font.name = font
        st.font.size = Pt(sz)
        st.font.bold = True
        st.font.italic = False
        st.font.color.rgb = RGBColor.from_string(col)
        rpr = st.element.get_or_add_rPr()
        set_child(rpr, "w:rFonts", RPR_ORDER, {"w:ascii": font, "w:hAnsi": font, "w:cs": font,
                                               "w:eastAsia": font})
        set_child(rpr, "w:bCs", RPR_ORDER)
        set_child(rpr, "w:szCs", RPR_ORDER, {"w:val": int(sz * 2)})
        iel = rpr.find(qn("w:i"))
        if iel is not None:
            rpr.remove(iel)
        pf = st.paragraph_format
        pf.space_before = Pt(before)
        pf.space_after = Pt(after)
        pf.keep_with_next = True
        set_child(st.element.get_or_add_pPr(), "w:bidi", PPR_ORDER)
    for name in ("Heading 1", "Heading 2", "Heading 3"):
        # remove theme fonts that would override the chosen font
        rpr = doc.styles[name].element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if rf is not None and rf.get(qn(a)) is not None:
                del rf.attrib[qn(a)]
    h1 = doc.styles["Heading 1"]
    para_border_style(h1, primary)


def para_border_style(style, color: str):
    pPr = style.element.get_or_add_pPr()
    bdr = set_child(pPr, "w:pBdr", PPR_ORDER)
    el = OxmlElement("w:bottom")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), "8")
    el.set(qn("w:space"), "2")
    el.set(qn("w:color"), color)
    bdr.append(el)
