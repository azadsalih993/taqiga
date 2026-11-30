from __future__ import annotations

import os
import subprocess
import sys

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QSpinBox, QSplitter, QVBoxLayout, QWidget)

from .. import attachments as am
from .. import labels
from .icons import icon
from .widgets import (DateField, LongText, ask, button, card, choice_combo, combo_get, combo_set, error, form,
                      h2, hbox, muted, pick_files)

DOC_ICON = {".pdf": "pdf", ".doc": "word", ".docx": "word"}


def open_path(path):
    path = str(path)
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))


class DropList(QListWidget):
    def __init__(self, on_drop):
        super().__init__()
        self.on_drop = on_drop
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        files = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if files:
            self.on_drop(files)
        e.acceptProposedAction()


class AttachmentPanel(QWidget):
    """Thumbnails + metadata editor for the attachments of one owner
    (project / report / warning)."""

    def __init__(self, app, owner_type: str, owner_id: int, project_id: int, compact: bool = False):
        super().__init__()
        self.app, self.db = app, app.db
        self.owner_type, self.owner_id, self.project_id = owner_type, owner_id, project_id
        self.current: int | None = None
        self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(hbox(button("زیادکردنی وێنە/فایل", "attach", "Primary", self.add),
                           button("کردنەوە", "open", "", self.open_current),
                           button("پێشتر", "up", "", lambda: self.move(-1)),
                           button("دواتر", "down", "", lambda: self.move(1)),
                           None, button("سڕینەوە", "trash", "Danger", self.delete), stretch_end=False))
        lay.addWidget(muted("دەتوانیت فایلەکان ڕاکێشیت و لێرە دایانبنێیت (Drag & Drop). فایلی ڕەسەن بە قەبارەی تەواو "
                            "هەڵدەگیرێت؛ لە Word دا بە کوالیتی بەرز و بێ تێکچوون قەبارەی گونجاو دەدرێت."))
        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split, 1)
        self.list = DropList(self.add_files)
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setIconSize(QSize(150, 112))
        self.list.setGridSize(QSize(176, 160))
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setMovement(QListWidget.Static)
        self.list.setWordWrap(True)
        self.list.currentItemChanged.connect(self._select)
        self.list.itemDoubleClicked.connect(lambda *_: self.open_current())
        split.addWidget(self.list)

        ed = QWidget()
        f = form()
        ed.setLayout(f)
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(150 if not compact else 100)
        self.category = choice_combo(am.CATEGORIES)
        self.photo_no = QSpinBox()
        self.photo_no.setRange(0, 9999)
        self.taken = DateField()
        self.caption = QLineEdit()
        self.caption.setPlaceholderText("ئەو نووسینەی لە ژێر وێنە لە ڕاپۆرتدا دەردەکەوێت")
        self.description = LongText(height=60)
        self.location = QLineEdit()
        self.activity = QLineEdit()
        self.include = QCheckBox("لە ڕاپۆرتی Word دا دابنرێت")
        self.placement = choice_combo({"default": "بەپێی ڕێکخستنی ڕاپۆرت", "inline": "لەناو ڕاپۆرت",
                                       "appendix": "لە پاشکۆ"})
        self.file_info = muted("")
        f.addRow(self.preview)
        f.addRow("جۆر", self.category)
        f.addRow("ژمارەی وێنە", self.photo_no)
        f.addRow("بەروار", self.taken)
        f.addRow("ناونیشان (Caption)", self.caption)
        f.addRow("وەسف", self.description)
        f.addRow("شوێن", self.location)
        f.addRow("چالاکی پەیوەندیدار", self.activity)
        f.addRow("", self.include)
        f.addRow("شوێنی دانان", self.placement)
        f.addRow(self.file_info)
        split.addWidget(ed)
        split.setSizes([520, 360])
        for w in (self.caption, self.location, self.activity):
            w.editingFinished.connect(self.save_meta)
        self.description.textChanged.connect(self.save_meta)
        self.taken.changed.connect(self.save_meta)
        for w in (self.category, self.placement):
            w.currentIndexChanged.connect(self.save_meta)
        self.photo_no.valueChanged.connect(self.save_meta)
        self.include.toggled.connect(self.save_meta)
        self._enable(False)
        self.reload()

    def _enable(self, on: bool):
        for w in (self.category, self.photo_no, self.taken, self.caption, self.description, self.location,
                  self.activity, self.include, self.placement):
            w.setEnabled(on)

    def reload(self, select: int | None = None):
        self.list.clear()
        rows = self.db.list_attachments(self.owner_type, self.owner_id)
        for a in rows:
            if a["is_image"]:
                ic = am.thumbnail(a, 220)
                it = QListWidgetItem(ic if not ic.isNull() else icon("photos"), "")
            else:
                it = QListWidgetItem(icon(DOC_ICON.get(a["ext"], "attach"), "#2f6fdb", 128), "")
            no = f"({a['photo_no']}) " if a["is_image"] and a["photo_no"] else ""
            txt = no + (a["caption"] or a["description"] or a["original_name"])
            if not a["include_in_report"]:
                txt = "⊘ " + txt
            it.setText(txt[:60])
            it.setToolTip(f"{a['original_name']}\n{am.CATEGORIES.get(a['category'], '')}")
            it.setData(Qt.UserRole, a["id"])
            self.list.addItem(it)
            if select and a["id"] == select:
                self.list.setCurrentItem(it)
        if self.list.currentItem() is None:
            self.current = None
            self._enable(False)
            self.preview.clear()
            self.file_info.setText(f"{len(rows)} فایل")

    def _select(self, it, _prev=None):
        if it is None:
            return
        self.current = it.data(Qt.UserRole)
        a = self.db.get_attachment(self.current)
        if not a:
            return
        self._loading = True
        combo_set(self.category, a["category"])
        self.photo_no.setValue(a["photo_no"] or 0)
        self.taken.set(a["taken_date"])
        self.caption.setText(a["caption"] or "")
        self.description.set(a["description"])
        self.location.setText(a["location"] or "")
        self.activity.setText(a["activity"] or "")
        self.include.setChecked(bool(a["include_in_report"]))
        combo_set(self.placement, a["placement"])
        if a["is_image"]:
            pm = am.thumbnail(a, 360)
            self.preview.setPixmap(pm.scaled(340, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.preview.setPixmap(icon(DOC_ICON.get(a["ext"], "attach"), "#2f6fdb", 96).pixmap(80, 80))
        size_kb = (a["size_bytes"] or 0) / 1024
        dims = f" — {a['width']}×{a['height']} px" if a["is_image"] else ""
        self.file_info.setText(f"{a['original_name']} — {size_kb:,.0f} KB{dims}")
        self._enable(True)
        self._loading = False

    def save_meta(self, *_):
        if self._loading or not self.current:
            return
        self.db.update_attachment(self.current, {
            "category": combo_get(self.category), "photo_no": self.photo_no.value() or None,
            "taken_date": self.taken.get(), "caption": self.caption.text().strip(),
            "description": self.description.get(), "location": self.location.text().strip(),
            "activity": self.activity.text().strip(), "include_in_report": 1 if self.include.isChecked() else 0,
            "placement": combo_get(self.placement)})
        it = self.list.currentItem()
        if it:
            a = self.db.get_attachment(self.current)
            no = f"({a['photo_no']}) " if a["is_image"] and a["photo_no"] else ""
            txt = no + (a["caption"] or a["description"] or a["original_name"])
            it.setText(("" if a["include_in_report"] else "⊘ ") + txt[:60])

    def add(self):
        self.add_files(pick_files(self, "هەڵبژاردنی وێنە و بەڵگەنامە"))

    def add_files(self, files):
        added, failed = None, []
        for fpath in files:
            try:
                added = am.add_file(self.db, fpath, self.owner_type, self.owner_id, self.project_id)
            except Exception as e:
                failed.append(f"{fpath}: {e}")
        self.reload(added)
        if failed:
            error(self, "هاوپێچ", "ئەم فایلانە زیاد نەکران:\n" + "\n".join(failed))
        elif files:
            self.app.status(f"{len(files)} فایل زیادکرا ✓")

    def open_current(self):
        if not self.current:
            return
        a = self.db.get_attachment(self.current)
        p = am.stored_path(a["stored_name"])
        if p.exists():
            open_path(p)
        else:
            error(self, "هاوپێچ", "فایلەکە نەدۆزرایەوە.")

    def move(self, d: int):
        rows = self.db.list_attachments(self.owner_type, self.owner_id)
        ids = [r["id"] for r in rows]
        if self.current not in ids:
            return
        i = ids.index(self.current)
        j = i + d
        if j < 0 or j >= len(ids):
            return
        ids[i], ids[j] = ids[j], ids[i]
        for k, aid in enumerate(ids):
            self.db.update_attachment(aid, {"sort_order": k})
        # keep photo numbers in display order
        n = 0
        for aid in ids:
            a = self.db.get_attachment(aid)
            if a["is_image"]:
                n += 1
                self.db.update_attachment(aid, {"photo_no": n})
        self.reload(self.current)

    def delete(self):
        if not self.current:
            return
        a = self.db.get_attachment(self.current)
        if ask(self, "سڕینەوە", f"«{a['original_name']}» بگوازرێتەوە بۆ سەبەتەی سڕاوەکان؟", danger=True):
            self.db.soft_delete("attachments", self.current)
            self.current = None
            self.reload()


class AttachmentsPage(QWidget):
    title = "وێنە و هاوپێچەکان — Photographs & Attachments"

    def __init__(self, app):
        super().__init__()
        self.app, self.db = app, app.db
        self.setObjectName("Page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 20)
        self.project = QComboBox()
        self.owner = QComboBox()
        self.project.currentIndexChanged.connect(self._fill_owners)
        self.owner.currentIndexChanged.connect(self._show)
        lay.addLayout(hbox(QLabel("پڕۆژە:"), self.project, QLabel("بەش:"), self.owner))
        self.holder = QVBoxLayout()
        lay.addLayout(self.holder, 1)
        self.panel = None
        f, l = card()
        l.addWidget(muted("هەر وێنەیەک: ژمارە، بەروار، وەسف، شوێن، چالاکی و ناونیشانی هەیە. ئەو وێنانەی «لە ڕاپۆرتی Word دا "
                          "دابنرێت»یان هەڵبژێردراوە بە خۆکاری لە بەشی «بەڵگەی وێنەیی» (Photographic Documentation) "
                          "یان لە پاشکۆ ڕێکدەخرێن."))
        lay.addWidget(f)

    def refresh(self, project_id: int | None = None, report_id: int | None = None):
        cur = project_id or self.project.currentData()
        self.project.blockSignals(True)
        self.project.clear()
        for p in self.db.list_projects():
            self.project.addItem(f"{p['code']} — {p['name']}", p["id"])
        self.project.blockSignals(False)
        if cur:
            combo_set(self.project, cur)
        self._fill_owners(report_id=report_id)

    def _fill_owners(self, *_, report_id=None):
        pid = self.project.currentData()
        cur = report_id or self.owner.currentData()
        self.owner.blockSignals(True)
        self.owner.clear()
        if pid:
            self.owner.addItem("وێنەکانی پڕۆژە (گشتی)", f"project:{pid}")
            for r in sorted(self.db.list_reports(pid), key=lambda r: r["month"], reverse=True):
                self.owner.addItem(f"ڕاپۆرتی {r['report_number']} — {labels.month_label(r['month'], False)}",
                                   f"report:{r['id']}")
            for w in self.db.list_warnings(pid):
                self.owner.addItem(f"ئاگادارکردنەوە {w['warning_no']} — {w['subject']}", f"warning:{w['id']}")
        self.owner.blockSignals(False)
        if report_id:
            combo_set(self.owner, f"report:{report_id}")
        elif cur and self.owner.findData(cur) >= 0:
            combo_set(self.owner, cur)
        self._show()

    def _show(self, *_):
        if self.panel:
            self.panel.setParent(None)
            self.panel = None
        data = self.owner.currentData()
        pid = self.project.currentData()
        if not data or not pid:
            self.panel = muted("هیچ پڕۆژەیەک نییە. سەرەتا پڕۆژەیەک تۆمار بکە.")
        else:
            kind, oid = data.split(":")
            self.panel = AttachmentPanel(self.app, kind, int(oid), pid)
        self.holder.addWidget(self.panel)


del h2
