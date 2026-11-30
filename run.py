"""
دەستپێکردنی بەرنامە — Program launcher.

    python run.py              ← پەنجەرەی بەرنامە (ئەگەر pywebview دامەزرابێت) یان وێبگەڕ
    python run.py --browser    ← کردنەوە لە وێبگەڕ
    python run.py --lan        ← بەکارهێنان لە تۆڕی ناوخۆ (کۆمپیوتەری تریش دەتوانن بچنە ژوورەوە)
    python run.py --port 8765  ← دیاریکردنی پۆرت
    python run.py --data D:\\LabData  ← دیاریکردنی شوێنی داتاکان

لە کاتی دروستکردنی exe (PyInstaller) هەمان ئەم فایلە خاڵی دەستپێکە.
"""
import argparse
import logging
import os
import socket
import sys
import threading
import time
import webbrowser

from werkzeug.serving import make_server


def free_port(preferred):
    for port in [preferred] + list(range(preferred + 1, preferred + 50)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def running_instance(ports, data_root):
    """ئەگەر بەرنامەکە (بە هەمان فۆڵدەری داتا) پێشتر کراوەتەوە، ناونیشانەکەی دەگەڕێنێتەوە.
    بۆ ئەوەی دوو سێرڤەر و دوو باکئەپی خۆکار لەسەر هەمان بنکەی داتا کار نەکەن."""
    import hashlib
    import json
    import urllib.request
    want = hashlib.sha256(os.path.abspath(data_root).encode("utf-8")).hexdigest()[:12]
    for port in dict.fromkeys(p for p in ports if p):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1.5) as r:
                d = json.loads(r.read().decode("utf-8"))
            if d.get("app") == "ConstructionLab" and d.get("data_id") == want:
                return f"http://127.0.0.1:{port}/"
        except Exception:  # noqa: BLE001
            continue
    return None


def _saved_lan_port(db_path):
    try:
        import json
        import sqlite3
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2)
        try:
            r = con.execute("SELECT value FROM settings WHERE key='lan_port'").fetchone()
            return int(json.loads(r[0])) if r else None
        finally:
            con.close()
    except Exception:  # noqa: BLE001
        return None


def _allow_downloads(webview):
    """pywebview بە بنەڕەت هەموو داگرتنێک ڕەت دەکاتەوە (Excel، باکئەپ، قاڵب...).
    بە چالاککردنی، Windows پەنجەرەی «پاشەکەوتکردن وەک» نیشان دەدات بە ناوی فایلەکەوە."""
    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
    except Exception:  # noqa: BLE001 — وەشانی کۆنی pywebview
        pass


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main():
    ap = argparse.ArgumentParser(description="Construction Lab Management System")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--lan", action="store_true", help="listen on all network interfaces")
    ap.add_argument("--browser", action="store_true", help="open in the default web browser")
    ap.add_argument("--server", action="store_true", help="run server only (no window)")
    ap.add_argument("--data", help="data folder")
    args = ap.parse_args()

    if args.data:
        os.environ["LAB_DATA_DIR"] = args.data

    from server.config import data_dir
    root = data_dir()
    existing = running_instance([args.port, 8765, _saved_lan_port(os.path.join(root, "lab.db"))], root)
    if existing:
        print(f"Construction Lab is already running: {existing}")
        if args.server:
            return
        try:
            import webview  # pywebview
            _allow_downloads(webview)
            webview.create_window("Construction Lab — تاقیگەی مەوادی بیناسازی", existing, width=1400, height=900,
                                  min_size=(1000, 650), text_select=True)
            webview.start(private_mode=False)
        except Exception:  # noqa: BLE001
            webbrowser.open(existing)
        return

    from server import create_app
    from server import backup as bk

    app = create_app()
    paths = app.config["PATHS"]
    logging.basicConfig(filename=os.path.join(paths.logs, "app.log"), level=logging.WARNING,
                        format="%(asctime)s %(levelname)s %(message)s")

    # دۆخی تۆڕ: لە ڕێکخستنەکانی بەرنامە یان بە --lan
    import json
    from server.db import connect
    con = connect(paths.db)
    st = {r[0]: json.loads(r[1]) for r in con.execute("SELECT key, value FROM settings WHERE key IN ('lan_enabled','lan_port')")}
    con.close()
    lan = args.lan or bool(st.get("lan_enabled"))
    if lan:
        host = "0.0.0.0"
        port = args.port if args.port != 8765 else int(st.get("lan_port") or 8765)
    else:
        host, port = "127.0.0.1", free_port(args.port)
    app.config.update(RUN_HOST=host, RUN_PORT=port)
    srv = make_server(host, port, app, threaded=True)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    url = f"http://127.0.0.1:{port}/"
    print(f"Construction Lab is running: {url}")
    if lan:
        print(f"LAN address: http://{lan_ip()}:{port}/")
    print(f"Data folder: {paths.root}")

    def on_exit():
        try:
            import json
            from server.db import connect
            con = connect(paths.db)
            r = con.execute("SELECT value FROM settings WHERE key='backup_on_exit'").fetchone()
            con.close()
            if r is None or json.loads(r[0]):
                bk.shutdown_backup(paths)
        except Exception as e:  # noqa: BLE001
            logging.error("exit backup failed: %s", e)
        srv.shutdown()

    if args.server:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            on_exit()
        return

    window_ok = False
    if not args.browser:
        try:
            import webview  # pywebview
            _allow_downloads(webview)
            win = webview.create_window("Construction Lab — تاقیگەی مەوادی بیناسازی", url, width=1400, height=900,
                                        min_size=(1000, 650), confirm_close=False, text_select=True)
            app.config["WEBVIEW_WINDOW"] = win  # بۆ پەنجەرەی هەڵبژاردنی فۆڵدەر
            window_ok = True
            webview.start(private_mode=False)
        except ImportError:
            window_ok = False
        except Exception as e:  # noqa: BLE001
            logging.error("webview failed: %s", e)
            window_ok = False
    if window_ok:
        on_exit()
        return
    webbrowser.open(url)
    print("Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        on_exit()


if __name__ == "__main__":
    sys.exit(main())
