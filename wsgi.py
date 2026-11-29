"""
خاڵی دەستپێکردن بۆ سێرڤەری ئینتەرنێت (waitress لە پشت Caddy).
    waitress-serve --host=127.0.0.1 --port=8765 --threads=8 wsgi:app
ژینگە: LAB_DATA_DIR ، LAB_BEHIND_PROXY=1 ، LAB_SETUP_TOKEN
"""
from server import create_app

app = create_app()
