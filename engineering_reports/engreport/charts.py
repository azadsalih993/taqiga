"""Charts drawn with QPainter — used both on screen (widgets) and in the Word
export (rendered to PNG at high resolution), so both always look the same."""
from __future__ import annotations

import math

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

NAVY = QColor("#1f3864")
PLAN = QColor("#8a94a6")
ACTUAL = QColor("#2f6fdb")
GRID = QColor("#e3e8ef")
TEXT = QColor("#3b4656")
FONT_FAMILY = "Noto Sans Arabic"


def _font(px: float, bold: bool = False) -> QFont:
    f = QFont(FONT_FAMILY)
    f.setPixelSize(max(6, int(px)))
    f.setBold(bold)
    return f


def paint_progress(p: QPainter, rect: QRectF, points: list[tuple[str, float | None, float | None]],
                   title: str = "", s: float = 1.0, dark: bool = False) -> None:
    """S-curve: planned vs actual cumulative progress per month.
    points = [(label, planned, actual), ...]"""
    text_c = QColor("#d7dde6") if dark else TEXT
    grid_c = QColor("#3a4352") if dark else GRID
    p.setRenderHint(QPainter.Antialiasing)
    top = rect.top() + (28 * s if title else 8 * s)
    if title:
        p.setFont(_font(14 * s, True))
        p.setPen(text_c)
        p.drawText(QRectF(rect.left(), rect.top(), rect.width(), 24 * s), Qt.AlignCenter, title)
    legend_h = 22 * s
    left, right = rect.left() + 46 * s, rect.right() - 16 * s
    bottom = rect.bottom() - 34 * s - legend_h
    plot = QRectF(left, top, right - left, bottom - top)
    p.setFont(_font(10 * s))
    for v in range(0, 101, 20):
        y = plot.bottom() - plot.height() * v / 100
        p.setPen(QPen(grid_c, 1 * s))
        p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        p.setPen(text_c)
        p.drawText(QRectF(rect.left(), y - 8 * s, 40 * s, 16 * s), Qt.AlignRight | Qt.AlignVCenter, f"{v}%")
    n = len(points)
    if n == 0:
        p.setPen(text_c)
        p.setFont(_font(12 * s))
        p.drawText(plot, Qt.AlignCenter, "هیچ داتایەک نییە")
        return

    def xy(i, v):
        x = plot.left() + (plot.width() * (i + 0.5) / n)
        return QPointF(x, plot.bottom() - plot.height() * max(0, min(100, v)) / 100)

    step = max(1, math.ceil(n / 12))
    p.setPen(text_c)
    p.setFont(_font(9.5 * s))
    for i, (lab, _, _) in enumerate(points):
        if i % step == 0 or i == n - 1:
            x = xy(i, 0).x()
            p.drawText(QRectF(x - 40 * s, plot.bottom() + 4 * s, 80 * s, 16 * s), Qt.AlignCenter, lab)

    for idx, (color, dashed) in enumerate(((PLAN, True), (ACTUAL, False))):
        pts = [(i, pt[1 + idx]) for i, pt in enumerate(points) if pt[1 + idx] is not None]
        if not pts:
            continue
        pen = QPen(color, (2.2 if dashed else 3) * s)
        if dashed:
            pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        path = QPainterPath(xy(*pts[0]))
        for i, v in pts[1:]:
            path.lineTo(xy(i, v))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setBrush(QBrush(color))
        p.setPen(QPen(QColor("white"), 1.2 * s))
        for i, v in pts:
            p.drawEllipse(xy(i, v), 4 * s, 4 * s)
        if not dashed and n <= 14:
            p.setPen(color.darker(130))
            p.setFont(_font(9 * s, True))
            for i, v in pts:
                pt = xy(i, v)
                p.drawText(QRectF(pt.x() - 30 * s, pt.y() - 22 * s, 60 * s, 14 * s), Qt.AlignCenter, f"{v:.1f}")

    # legend
    ly = rect.bottom() - legend_h + 4 * s
    cx = rect.center().x()
    p.setFont(_font(10.5 * s))
    for k, (label, color, dashed) in enumerate((("پلانی پەسەندکراو (Planned)", PLAN, True),
                                                ("پێشکەوتنی کرداری (Actual)", ACTUAL, False))):
        x0 = cx + (10 * s if k == 0 else -190 * s)
        pen = QPen(color, 3 * s)
        if dashed:
            pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.drawLine(QPointF(x0, ly + 8 * s), QPointF(x0 + 26 * s, ly + 8 * s))
        p.setPen(text_c)
        p.drawText(QRectF(x0 + 32 * s, ly, 150 * s, 16 * s), Qt.AlignLeft | Qt.AlignVCenter, label)


def paint_hbars(p: QPainter, rect: QRectF, rows: list[tuple[str, float | None, float | None, str]],
                s: float = 1.0, dark: bool = False) -> None:
    """Per project: planned (thin gray) vs actual (colored by status).
    rows = [(name, planned, actual, color_hex)]"""
    text_c = QColor("#d7dde6") if dark else TEXT
    p.setRenderHint(QPainter.Antialiasing)
    if not rows:
        p.setPen(text_c)
        p.setFont(_font(12 * s))
        p.drawText(rect, Qt.AlignCenter, "هیچ پڕۆژەیەک ڕاپۆرتی نییە")
        return
    label_w = min(220 * s, rect.width() * 0.38)
    row_h = min(38 * s, (rect.height() - 10 * s) / len(rows))
    bar_l = rect.left() + 12 * s
    bar_r = rect.right() - label_w - 12 * s
    for i, (name, planned, actual, color) in enumerate(rows):
        y = rect.top() + i * row_h + 4 * s
        p.setPen(text_c)
        p.setFont(_font(11 * s))
        fm_rect = QRectF(rect.right() - label_w, y, label_w, row_h - 6 * s)
        el = p.fontMetrics().elidedText(name, Qt.ElideRight, int(label_w))
        p.drawText(fm_rect, Qt.AlignRight | Qt.AlignVCenter, el)
        w = bar_r - bar_l
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2a3240") if dark else QColor("#edf1f6"))
        bh = (row_h - 10 * s) * 0.55
        p.drawRoundedRect(QRectF(bar_l, y + 2 * s, w, bh), 4 * s, 4 * s)
        if actual is not None:
            p.setBrush(QColor(color))
            aw = w * max(0, min(100, actual)) / 100
            p.drawRoundedRect(QRectF(bar_r - aw, y + 2 * s, aw, bh), 4 * s, 4 * s)
        if planned is not None:
            pw = w * max(0, min(100, planned)) / 100
            p.setBrush(PLAN)
            p.drawRect(QRectF(bar_r - pw, y + 3 * s + bh, pw, 3 * s))
            p.setBrush(NAVY)
            p.drawRect(QRectF(bar_r - pw - 1.5 * s, y, 3 * s, bh + 7 * s))
        p.setFont(_font(9.5 * s, True))
        p.setPen(QColor(color) if actual is not None else text_c)
        p.drawText(QRectF(bar_l, y + bh + 4 * s, w, 14 * s), Qt.AlignRight | Qt.AlignVCenter,
                   f"{actual:.1f}%" if actual is not None else "—")
        if planned is not None:
            p.setPen(PLAN.darker(140))
            p.setFont(_font(9 * s))
            p.drawText(QRectF(bar_l, y + bh + 4 * s, w * 0.6, 14 * s), Qt.AlignLeft | Qt.AlignVCenter,
                       f"plan {planned:.1f}%")


def paint_donut(p: QPainter, rect: QRectF, parts: list[tuple[str, int, str]], s: float = 1.0,
                dark: bool = False) -> None:
    text_c = QColor("#d7dde6") if dark else TEXT
    p.setRenderHint(QPainter.Antialiasing)
    total = sum(v for _, v, _ in parts)
    d = min(rect.height() - 10 * s, rect.width() * 0.45)
    circle = QRectF(rect.right() - d - 10 * s, rect.center().y() - d / 2, d, d)
    if total == 0:
        p.setPen(QPen(QColor("#3a4352") if dark else GRID, 18 * s))
        p.drawEllipse(circle.adjusted(9 * s, 9 * s, -9 * s, -9 * s))
    else:
        start = 90 * 16
        for _, v, c in parts:
            if v <= 0:
                continue
            span = -int(round(360 * 16 * v / total))
            p.setPen(QPen(QColor(c), 18 * s, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(circle.adjusted(9 * s, 9 * s, -9 * s, -9 * s), start, span)
            start += span
    p.setPen(text_c)
    p.setFont(_font(22 * s, True))
    p.drawText(circle, Qt.AlignCenter, str(total))
    p.setFont(_font(11 * s))
    y = rect.center().y() - len(parts) * 12 * s
    for label, v, c in parts:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c))
        x_r = circle.left() - 16 * s
        p.drawRoundedRect(QRectF(x_r - 12 * s, y + 5 * s, 12 * s, 12 * s), 3 * s, 3 * s)
        p.setPen(text_c)
        p.drawText(QRectF(rect.left(), y, x_r - 20 * s - rect.left(), 22 * s),
                   Qt.AlignRight | Qt.AlignVCenter, f"{label}: {v}")
        y += 24 * s


def render_png(paint_fn, width_px: int, height_px: int, *args, scale: float = 2.0, **kw) -> bytes:
    """Render a chart to PNG bytes (``scale`` = pixel density for print)."""
    img = QImage(int(width_px * scale), int(height_px * scale), QImage.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    paint_fn(p, QRectF(0, 0, width_px * scale, height_px * scale), *args, s=scale, **kw)
    p.end()
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba)


class ChartWidget(QWidget):
    def __init__(self, kind: str = "progress", parent=None, min_h: int = 260):
        super().__init__(parent)
        self.kind = kind
        self.data: list = []
        self.title = ""
        self.setMinimumHeight(min_h)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_data(self, data, title: str = ""):
        self.data = data
        self.title = title
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        r = QRectF(self.rect()).adjusted(6, 6, -6, -6)
        if self.kind == "progress":
            paint_progress(p, r, self.data, self.title)
        elif self.kind == "hbars":
            paint_hbars(p, r, self.data)
        elif self.kind == "donut":
            paint_donut(p, r, self.data)
        p.end()
