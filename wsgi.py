"""
خاڵی دەستپێکردن بۆ سێرڤەری ئینتەرنێت.
  * Linux/Oracle:  waitress-serve --host=127.0.0.1 --port=8765 --threads=8 wsgi:app
  * PythonAnywhere: فایلی WSGI ی Web tab ← `from wsgi import application`
ڕێکخستن لە ژینگە یان لە فایلی ~/.taqiga.env:
  LAB_DATA_DIR ، LAB_BEHIND_PROXY=1 ، LAB_SETUP_TOKEN ، LAB_NO_SCHEDULER ، LAB_MAX_SERVER_BACKUPS
"""
import os


def _load_env(path=os.path.expanduser("~/.taqiga.env")):
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
    except OSError:
        pass


_load_env()

from server import create_app  # noqa: E402

app = application = create_app()
