"""Attachment storage.  Files are copied into the data folder (``files/``)
under a unique name; the original file is never modified.  Images keep their
full original resolution on disk; a quality-preserving copy (orientation
fixed, long side limited to the configured pixels) is produced only at export
time."""
from __future__ import annotations

import hashlib
import io
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps

from . import paths

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp"}

CATEGORIES = {
    "site_photo": "وێنەی شوێنی کار (Site photo)",
    "progress_photo": "وێنەی پێشکەوتنی کار (Progress photo)",
    "before": "وێنەی پێش کار (Before)",
    "after": "وێنەی دوای کار (After)",
    "letter": "نووسراوی فەرمی (Official letter)",
    "technical": "بەڵگەنامەی تەکنیکی (Technical document)",
    "inspection": "بەڵگەنامەی پشکنین (Inspection document)",
    "pdf": "فایلی PDF",
    "other": "هاوپێچی تر (Other)",
}

PHOTO_CATEGORIES = ("site_photo", "progress_photo", "before", "after")


def stored_path(stored_name: str) -> Path:
    return paths.files_dir() / stored_name


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def add_file(db, src: str | Path, owner_type: str, owner_id: int, project_id: int | None,
             category: str | None = None, **meta) -> int:
    src = Path(src)
    if not src.is_file():
        raise FileNotFoundError(str(src))
    ext = src.suffix.lower()
    is_image = ext in IMAGE_EXT
    width = height = None
    taken = meta.pop("taken_date", None)
    if is_image:
        try:
            with Image.open(src) as im:
                im = ImageOps.exif_transpose(im)
                width, height = im.size
                if not taken:
                    exif = im.getexif()
                    dt = exif.get(36867) or exif.get(306)
                    if dt:
                        taken = str(dt)[:10].replace(":", "-")
        except Exception:
            is_image = False
    if category is None:
        category = "site_photo" if is_image else ("pdf" if ext == ".pdf" else "other")
    sub = datetime.now().strftime("%Y/%m")
    stored_name = f"{sub}/{uuid.uuid4().hex}{ext}"
    dest = stored_path(stored_name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    data = {
        "owner_type": owner_type, "owner_id": owner_id, "project_id": project_id,
        "category": category, "original_name": src.name, "stored_name": stored_name,
        "ext": ext, "is_image": 1 if is_image else 0, "width": width, "height": height,
        "size_bytes": dest.stat().st_size, "sha256": sha256_file(dest),
        "photo_no": db.next_photo_no(owner_type, owner_id) if is_image else None,
        "taken_date": taken or datetime.now().strftime("%Y-%m-%d"),
        "description": meta.get("description", ""), "location": meta.get("location", ""),
        "activity": meta.get("activity", ""), "caption": meta.get("caption", ""),
        "include_in_report": int(meta.get("include_in_report", 1)),
        "placement": meta.get("placement", "default"),
        "sort_order": int(meta.get("sort_order", 0)),
    }
    aid = db.insert_attachment(data)
    db.log("attachment", aid, "create", src.name, project_id)
    return aid


def remove_stored_files(names: list[str]) -> None:
    for n in names:
        try:
            stored_path(n).unlink()
        except OSError:
            pass


def export_image_bytes(att: dict, max_px: int = 2400, quality: int = 92) -> tuple[io.BytesIO, int, int]:
    """Image ready for embedding in Word: EXIF orientation applied, converted
    to RGB, long side limited to ``max_px`` (high-quality LANCZOS).  Images
    already smaller are never enlarged.  Returns (stream, width, height)."""
    p = stored_path(att["stored_name"])
    with Image.open(p) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        elif im.mode != "RGB":
            im = im.convert("RGB")
        if max_px and max(im.size) > max_px:
            im.thumbnail((max_px, max_px), Image.LANCZOS)
        out = io.BytesIO()
        fmt_png = att.get("ext") == ".png" and im.size[0] * im.size[1] < 1_500_000
        if fmt_png:
            im.save(out, "PNG", optimize=True)
        else:
            im.save(out, "JPEG", quality=quality, subsampling=0, optimize=True)
        out.seek(0)
        return out, im.size[0], im.size[1]


def thumbnail(att: dict, size: int = 220):
    """QPixmap thumbnail (cached on disk)."""
    from PySide6.QtGui import QPixmap
    cache = paths.data_dir() / "thumbs"
    cache.mkdir(exist_ok=True)
    tp = cache / f"{att['id']}_{size}.jpg"
    if not tp.exists():
        try:
            with Image.open(stored_path(att["stored_name"])) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((size, size), Image.LANCZOS)
                im.save(tp, "JPEG", quality=85)
        except Exception:
            return QPixmap()
    return QPixmap(str(tp))
