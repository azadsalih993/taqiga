"""
ڕێکخستنی گشتی سیستەم — Application configuration.

شوێنی داتاکان (Data directory) بەم شێوەیە دیاری دەکرێت:
  1. ئەگەر گۆڕاوی ژینگەیی LAB_DATA_DIR دانرابێت → ئەوە بەکاردێت.
  2. ئەگەر فایلێکی بە ناوی "portable.txt" لە تەنیشت بەرنامەکە هەبێت → فۆڵدەری "LabData" لە تەنیشتی.
  3. ئەگەرنا → %APPDATA%/ConstructionLab (Windows) یان ~/.construction_lab (Linux/Mac).
"""
import os
import sys
import secrets

APP_NAME = "ConstructionLab"
APP_VERSION = "1.6.3"


def app_base_dir():
    """فۆڵدەری بەرنامەکە (لە کاتی exe بوون، فۆڵدەری فایلە exeـەکە)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource_dir():
    """فۆڵدەری فایلە ناوخۆییەکان (web/) — لە PyInstaller دا sys._MEIPASS."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def data_dir():
    env = os.environ.get("LAB_DATA_DIR")
    if env:
        path = env
    elif os.path.exists(os.path.join(app_base_dir(), "portable.txt")):
        path = os.path.join(app_base_dir(), "LabData")
    elif os.name == "nt":
        path = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
    else:
        path = os.path.join(os.path.expanduser("~"), ".construction_lab")
    os.makedirs(path, exist_ok=True)
    return path


class Paths:
    def __init__(self, root=None):
        self.root = root or data_dir()
        self.db = os.path.join(self.root, "lab.db")
        self.attachments = os.path.join(self.root, "attachments")
        self.default_backups = os.path.join(self.root, "backups")
        self.branding = os.path.join(self.root, "branding")
        self.tmp = os.path.join(self.root, "tmp")
        self.logs = os.path.join(self.root, "logs")
        for p in (self.attachments, self.default_backups, self.branding, self.tmp, self.logs):
            os.makedirs(p, exist_ok=True)

    # ---- فۆڵدەری باکئەپ (دەتوانرێت بگۆڕدرێت) ----
    @property
    def backup_location_file(self):
        return os.path.join(self.root, "backup_location.txt")

    def custom_backup_dir(self):
        try:
            with open(self.backup_location_file, encoding="utf-8") as f:
                v = f.read().strip()
            return v or None
        except OSError:
            return None

    @property
    def backups(self):
        """فۆڵدەری باکئەپی سەرەکی. ئەگەر فۆڵدەرێکی تایبەت دیاری کرابێت و بەردەست بێت ئەوە،
        ئەگەرنا (بۆ نموونە فلاشەکە لابراوە) فۆڵدەری بنەڕەتی."""
        c = self.custom_backup_dir()
        if c:
            try:
                os.makedirs(c, exist_ok=True)
                return c
            except (OSError, ValueError):
                pass
        return self.default_backups

    def set_backup_dir(self, path):
        if not path:
            try:
                os.remove(self.backup_location_file)
            except OSError:
                pass
            return
        with open(self.backup_location_file, "w", encoding="utf-8") as f:
            f.write(path)

    def secret_key(self):
        """کلیلی نهێنی سێشن — یەکجار دروست دەکرێت و هەڵدەگیرێت."""
        p = os.path.join(self.root, ".secret_key")
        if not os.path.exists(p):
            with open(p, "w") as f:
                f.write(secrets.token_hex(32))
        with open(p) as f:
            return f.read().strip()


CLOUD_SYNC_MARKERS = ("onedrive", "dropbox", "google drive", "googledrive", "my drive", "icloud", "nextcloud",
                      "owncloud", "box sync", "yandex.disk", "pcloud")


def data_location_risk(path):
    """
    ئایا فۆڵدەری داتا لە شوێنێکی مەترسیدارە بۆ SQLite؟
      * "cloud"   ← ناو فۆڵدەری OneDrive/Dropbox/Google Drive: بەرنامەی هاوکاتکردن لە کاتی نووسیندا
                    فایلەکە کۆپی دەکات ← مەترسی تێکچوونی بنکەی داتا
      * "network" ← دیسکی تۆڕ (//server/share): SQLite لە تۆڕدا (WAL) پشتگیری نەکراوە
    باکئەپ (فایلی ZIP) لەو شوێنانە کێشە نییە — تەنها داتای زیندوو.
    """
    p = os.path.abspath(path)
    low = p.replace("\\", "/").lower()
    if low.startswith("//"):
        return "network"
    if os.name == "nt":
        try:
            import ctypes
            drive = os.path.splitdrive(p)[0] + "\\"
            if ctypes.windll.kernel32.GetDriveTypeW(drive) == 4:  # DRIVE_REMOTE
                return "network"
        except Exception:  # noqa: BLE001
            pass
    parts = [x for x in low.split("/") if x]
    if any(m in part for part in parts for m in CLOUD_SYNC_MARKERS):
        return "cloud"
    return None


WEB_DIR = os.path.join(resource_dir(), "web")

# پاشگرە ڕێگەپێنەدراوەکان بۆ هاوپێچ (بۆ پاراستن)
BLOCKED_EXTENSIONS = {".exe", ".bat", ".cmd", ".com", ".msi", ".scr", ".vbs", ".ps1", ".js", ".jar", ".dll", ".sh"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg"}
