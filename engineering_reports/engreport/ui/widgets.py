"""Reusable form widgets."""
from __future__ import annotations

import re
from datetime import date

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCalendarWidget, QComboBox, QDialog, QFileDialog,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QInputDialog,
                               QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox,
                               QStyledItemDelegate, QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout,
                               QWidget)

from .. import labels
from .icons import icon

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫،", "01234567890123456789..")


def to_latin_digits(s: str) -> str:
    return (s or "").translate(DIGITS)


def parse_float(s) -> float | None:
    s = to_latin_digits(str(s or "")).replace(",", "").replace("%", "").strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


# ----------------------------------------------------------------- dialogs
def ask(parent, title: str, text: str, danger: bool = False) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Warning if danger else QMessageBox.Question)
    yes = box.addButton("بەڵێ", QMessageBox.YesRole)
    box.addButton("نەخێر", QMessageBox.NoRole)
    box.setDefaultButton(box.buttons()[1])
    box.exec()
    return box.clickedButton() is yes


def info(parent, title: str, text: str):
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Information)
    box.addButton("باشە", QMessageBox.AcceptRole)
    box.exec()


def error(parent, title: str, text: str):
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Critical)
    box.addButton("باشە", QMessageBox.AcceptRole)
    box.exec()


def confirm_typed(parent, title: str, text: str, word: str = "سڕینەوە") -> bool:
    """Extra-safe confirmation for irreversible actions: the user types a word."""
    val, ok = QInputDialog.getText(parent, title, f"{text}\n\nبۆ دڵنیابوون بنووسە: {word}")
    return ok and val.strip() == word


# ----------------------------------------------------------------- layout
def card(parent=None, margins: int = 14) -> tuple[QFrame, QVBoxLayout]:
    f = QFrame(parent)
    f.setObjectName("Card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(margins, margins, margins, margins)
    lay.setSpacing(8)
    return f, lay


def h2(text: str) -> QLabel:
    l = QLabel(text)
    l.setObjectName("H2")
    return l


def muted(text: str) -> QLabel:
    l = QLabel(text)
    l.setObjectName("Muted")
    l.setWordWrap(True)
    return l


def button(text: str, icon_name: str | None = None, kind: str = "", slot=None, tip: str = "") -> QPushButton:
    b = QPushButton(text)
    if icon_name:
        b.setIcon(icon(icon_name, "#ffffff" if kind == "Primary" else ("#d64545" if kind == "Danger" else "#2f6fdb")))
    if kind:
        b.setObjectName(kind)
    if slot:
        b.clicked.connect(slot)
    if tip:
        b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    return b


def hbox(*widgets, stretch_end: bool = True, spacing: int = 8) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    for w in widgets:
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, QWidget):
            lay.addWidget(w)
        else:
            lay.addLayout(w)
    if stretch_end:
        lay.addStretch(1)
    return lay


class StatCard(QFrame):
    clicked = Signal()

    def __init__(self, label: str, color: str, icon_name: str):
        super().__init__()
        self.setObjectName("StatCard")
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        ic = QLabel()
        ic.setPixmap(icon(icon_name, color).pixmap(30, 30))
        ic.setFixedSize(46, 46)
        ic.setAlignment(Qt.AlignCenter)
        ic.setStyleSheet(f"background:{QColor(color).lighter(185).name()}; border-radius:12px;")
        col = QVBoxLayout()
        col.setSpacing(0)
        self.value = QLabel("0")
        self.value.setObjectName("StatValue")
        self.value.setStyleSheet(f"color:{color};")
        lab = QLabel(label)
        lab.setObjectName("StatLabel")
        lab.setWordWrap(True)
        col.addWidget(self.value)
        col.addWidget(lab)
        lay.addWidget(ic)
        lay.addLayout(col, 1)

    def set(self, v):
        self.value.setText(str(v))

    def mousePressEvent(self, e):
        self.clicked.emit()
        super().mousePressEvent(e)


# ----------------------------------------------------------------- fields
class DateField(QWidget):
    """Optional date (YYYY-MM-DD) with a calendar popup; may be empty."""
    changed = Signal()

    def __init__(self, parent=None, value: str | None = None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("YYYY-MM-DD")
        self.edit.setLayoutDirection(Qt.LeftToRight)
        self.edit.setMaximumWidth(140)
        self.edit.textChanged.connect(self._norm)
        b = QToolButton()
        b.setIcon(icon("calendar", "#2f6fdb"))
        b.setToolTip("هەڵبژاردن لە ڕۆژژمێر")
        b.clicked.connect(self._pick)
        lay.addWidget(self.edit)
        lay.addWidget(b)
        lay.addStretch(1)
        if value:
            self.set(value)

    def _norm(self, t):
        lt = to_latin_digits(t)
        if lt != t:
            self.edit.setText(lt)
            return
        ok = not t or re.fullmatch(r"\d{4}-\d{2}-\d{2}", t) and QDate.fromString(t, "yyyy-MM-dd").isValid()
        self.edit.setStyleSheet("" if ok else "border:1px solid #d64545;")
        self.changed.emit()

    def _pick(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("بەروار")
        lay = QVBoxLayout(dlg)
        cal = QCalendarWidget()
        cal.setGridVisible(True)
        d = QDate.fromString(self.get() or "", "yyyy-MM-dd")
        cal.setSelectedDate(d if d.isValid() else QDate.currentDate())
        lay.addWidget(cal)
        row = QHBoxLayout()
        clear = QPushButton("بەتاڵکردنەوە")
        okb = QPushButton("هەڵبژاردن")
        okb.setObjectName("Primary")
        row.addWidget(okb)
        row.addWidget(clear)
        row.addStretch(1)
        lay.addLayout(row)
        cal.activated.connect(lambda _: dlg.accept())
        okb.clicked.connect(dlg.accept)
        clear.clicked.connect(lambda: (self.edit.clear(), dlg.reject()))
        if dlg.exec():
            self.edit.setText(cal.selectedDate().toString("yyyy-MM-dd"))

    def get(self) -> str | None:
        t = self.edit.text().strip()
        if not t:
            return None
        return t if QDate.fromString(t, "yyyy-MM-dd").isValid() else None

    def set(self, v: str | None):
        self.edit.setText((v or "")[:10])

    def is_valid(self) -> bool:
        t = self.edit.text().strip()
        return not t or self.get() is not None


class MonthField(QWidget):
    changed = Signal()

    def __init__(self, parent=None, value: str | None = None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.month = QComboBox()
        for i, m in enumerate(labels.MONTHS_KU):
            self.month.addItem(f"{i + 1:02d} — {m}", i + 1)
        self.year = QSpinBox()
        self.year.setRange(2000, 2100)
        self.year.setLayoutDirection(Qt.LeftToRight)
        lay.addWidget(self.month)
        lay.addWidget(self.year)
        lay.addStretch(1)
        self.set(value or date.today().strftime("%Y-%m"))
        self.month.currentIndexChanged.connect(lambda *_: self.changed.emit())
        self.year.valueChanged.connect(lambda *_: self.changed.emit())

    def get(self) -> str:
        return f"{self.year.value():04d}-{self.month.currentData():02d}"

    def set(self, v: str):
        if v and len(v) >= 7:
            self.year.setValue(int(v[:4]))
            self.month.setCurrentIndex(int(v[5:7]) - 1)


class NumField(QLineEdit):
    """Number that may be empty; accepts Kurdish/Arabic digits."""

    def __init__(self, parent=None, placeholder: str = "", suffix_pct: bool = False, lo=None, hi=None):
        super().__init__(parent)
        self.lo, self.hi = lo, hi
        self.setPlaceholderText(placeholder)
        self.setLayoutDirection(Qt.LeftToRight)
        self.setMaximumWidth(170)
        self.textChanged.connect(self._norm)

    def _norm(self, t):
        lt = to_latin_digits(t)
        if lt != t:
            self.setText(lt)
            return
        v = parse_float(t)
        bad = bool(t.strip()) and (v is None or (self.lo is not None and v < self.lo)
                                   or (self.hi is not None and v > self.hi))
        self.setStyleSheet("border:1px solid #d64545;" if bad else "")

    def get(self) -> float | None:
        v = parse_float(self.text())
        if v is None:
            return None
        if self.lo is not None:
            v = max(self.lo, v)
        if self.hi is not None:
            v = min(self.hi, v)
        return v

    def set(self, v):
        if v is None or v == "":
            self.setText("")
        else:
            f = float(v)
            self.setText(str(int(f)) if f.is_integer() else f"{f:g}")


class LongText(QPlainTextEdit):
    def __init__(self, parent=None, height: int = 80, placeholder: str = ""):
        super().__init__(parent)
        self.setFixedHeight(height)
        self.setPlaceholderText(placeholder)
        self.setTabChangesFocus(True)

    def get(self) -> str:
        return self.toPlainText().strip()

    def set(self, v):
        self.setPlainText(v or "")


def choice_combo(items: dict | list, editable: bool = False) -> QComboBox:
    c = QComboBox()
    c.setEditable(editable)
    if isinstance(items, dict):
        for k, v in items.items():
            c.addItem(v, k)
    else:
        for v in items:
            c.addItem(v, v)
    return c


def combo_set(c: QComboBox, value):
    i = c.findData(value)
    if i >= 0:
        c.setCurrentIndex(i)
    elif c.isEditable():
        c.setEditText(value or "")
    elif value:
        c.addItem(str(value), value)
        c.setCurrentIndex(c.count() - 1)


def combo_get(c: QComboBox):
    if c.isEditable():
        t = c.currentText().strip()
        i = c.findText(t)
        return c.itemData(i) if i >= 0 else t
    return c.currentData()


# ----------------------------------------------------------- row tables
class _ChoiceDelegate(QStyledItemDelegate):
    def __init__(self, choices, parent=None):
        super().__init__(parent)
        self.choices = choices

    def createEditor(self, parent, option, index):
        c = QComboBox(parent)
        c.setEditable(True)
        c.addItems(self.choices)
        return c

    def setEditorData(self, editor, index):
        editor.setEditText(index.data() or "")

    def setModelData(self, editor, model, index):
        model.setData(index, editor.currentText())


class _NumDelegate(QStyledItemDelegate):
    def setModelData(self, editor, model, index):
        t = to_latin_digits(editor.text())
        model.setData(index, t)


class RowTable(QWidget):
    """Editable table with unlimited rows (add / insert / duplicate / delete / move)."""
    changed = Signal()

    def __init__(self, cols: list[tuple], choices: dict | None = None, parent=None, min_height: int = 220):
        super().__init__(parent)
        self.cols = cols
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.t = QTableWidget(0, len(cols))
        self.t.setHorizontalHeaderLabels([f"{c[1]}\n{c[2]}" for c in cols])
        self.t.setAlternatingRowColors(True)
        self.t.setWordWrap(True)
        self.t.setMinimumHeight(min_height)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.setEditTriggers(QAbstractItemView.AllEditTriggers)
        hh = self.t.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Interactive)
        hh.setStretchLastSection(True)
        hh.setMinimumHeight(44)
        for i, c in enumerate(cols):
            kind = c[3]
            self.t.setColumnWidth(i, 230 if kind == "text" else 120)
            if kind.startswith("choice:") and choices:
                self.t.setItemDelegateForColumn(i, _ChoiceDelegate(choices[kind.split(":")[1]], self.t))
            elif kind in ("number", "pct", "date"):
                self.t.setItemDelegateForColumn(i, _NumDelegate(self.t))
        self.t.itemChanged.connect(lambda *_: self.changed.emit())
        for text, ic, fn in (("ڕیزی نوێ", "plus", self.add_row), ("کۆپیکردنی ڕیز", "copy", self.dup_row),
                             ("بەرز", "up", lambda: self.move(-1)), ("نزم", "down", lambda: self.move(1)),
                             ("سڕینەوەی ڕیز", "trash", self.del_row)):
            b = button(text, ic, "Danger" if ic == "trash" else "", fn)
            bar.addWidget(b)
        bar.addStretch(1)
        self.count_lbl = muted("")
        bar.addWidget(self.count_lbl)
        lay.addLayout(bar)
        lay.addWidget(self.t)
        self.changed.connect(self._count)

    def _count(self):
        self.count_lbl.setText(f"{self.t.rowCount()} ڕیز")

    def _set_row(self, r: int, data: dict):
        self.t.blockSignals(True)
        for i, c in enumerate(self.cols):
            v = data.get(c[0])
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            it = QTableWidgetItem("" if v is None else str(v))
            if c[3] in ("number", "pct", "date"):
                it.setTextAlignment(Qt.AlignCenter)
            self.t.setItem(r, i, it)
        self.t.blockSignals(False)

    def add_row(self, data: dict | None = None):
        r = self.t.currentRow() + 1 if self.t.currentRow() >= 0 and data is None else self.t.rowCount()
        self.t.insertRow(r)
        self._set_row(r, data or {})
        if data is None:
            self.t.setCurrentCell(r, 0)
            self.t.editItem(self.t.item(r, 0))
        self.changed.emit()

    def dup_row(self):
        r = self.t.currentRow()
        if r < 0:
            return
        data = self.row_data(r)
        self.t.insertRow(r + 1)
        self._set_row(r + 1, data)
        self.changed.emit()

    def del_row(self):
        r = self.t.currentRow()
        if r < 0:
            return
        data = self.row_data(r)
        if any(str(v).strip() for v in data.values()) and not ask(self, "سڕینەوە", "ئەم ڕیزە بسڕدرێتەوە؟"):
            return
        self.t.removeRow(r)
        self.changed.emit()

    def move(self, d: int):
        r = self.t.currentRow()
        n = r + d
        if r < 0 or n < 0 or n >= self.t.rowCount():
            return
        a, b = self.row_data(r), self.row_data(n)
        self._set_row(r, b)
        self._set_row(n, a)
        self.t.setCurrentCell(n, self.t.currentColumn())
        self.changed.emit()

    def row_data(self, r: int) -> dict:
        out = {}
        for i, c in enumerate(self.cols):
            it = self.t.item(r, i)
            v = it.text().strip() if it else ""
            if c[3] in ("number", "pct") and v:
                f = parse_float(v)
                out[c[0]] = f if f is not None else v
            else:
                out[c[0]] = v
        return out

    def get_rows(self) -> list[dict]:
        rows = [self.row_data(r) for r in range(self.t.rowCount())]
        return [r for r in rows if any(str(v).strip() for v in r.values())]

    def set_rows(self, rows: list[dict]):
        self.t.blockSignals(True)
        self.t.setRowCount(0)
        for r in rows:
            n = self.t.rowCount()
            self.t.insertRow(n)
            self._set_row(n, r)
        self.t.blockSignals(False)
        self.t.resizeRowsToContents()
        self._count()


def form(parent=None) -> QFormLayout:
    f = QFormLayout()
    f.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
    f.setFormAlignment(Qt.AlignRight | Qt.AlignTop)
    f.setHorizontalSpacing(14)
    f.setVerticalSpacing(8)
    f.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
    return f


def grid() -> QGridLayout:
    g = QGridLayout()
    g.setHorizontalSpacing(14)
    g.setVerticalSpacing(8)
    return g


def pick_files(parent, title: str, filt: str = "") -> list[str]:
    files, _ = QFileDialog.getOpenFileNames(parent, title, "", filt or
                                            "هەموو فایلەکان (*.*);;وێنە (*.jpg *.jpeg *.png *.bmp *.tif *.tiff *.webp);;PDF (*.pdf)")
    return files


def status_chip(text: str, color: str) -> QLabel:
    l = QLabel(text)
    l.setAlignment(Qt.AlignCenter)
    l.setStyleSheet(f"background:{color}; color:white; border-radius:9px; padding:3px 10px; font-weight:bold;")
    l.setFixedHeight(28)
    return l


def colored_item(text: str, color: str | None = None, bold: bool = False, align_center: bool = False):
    it = QTableWidgetItem(text)
    if color:
        it.setForeground(QColor("white"))
        it.setBackground(QColor(color))
    if bold:
        f = it.font()
        f.setBold(True)
        it.setFont(f)
    if align_center:
        it.setTextAlignment(Qt.AlignCenter)
    return it


def readonly_table(headers: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setAlternatingRowColors(True)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setStretchLastSection(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    return t


def fill_table(t: QTableWidget, rows: list[list], ids: list | None = None):
    t.setSortingEnabled(False)
    t.setRowCount(0)
    for r, row in enumerate(rows):
        t.insertRow(r)
        for c, v in enumerate(row):
            it = v if isinstance(v, QTableWidgetItem) else QTableWidgetItem("" if v is None else str(v))
            if c == 0 and ids is not None:
                it.setData(Qt.UserRole, ids[r])
            t.setItem(r, c, it)
    t.setSortingEnabled(True)


def selected_id(t: QTableWidget):
    r = t.currentRow()
    if r < 0:
        return None
    it = t.item(r, 0)
    return it.data(Qt.UserRole) if it else None
