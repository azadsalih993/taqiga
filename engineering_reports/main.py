"""Engineering Project Monitoring & Monthly Reporting System — entry point.

    python main.py              start the application
    python main.py --selftest   run the built-in end-to-end test in a temporary
                                folder (never touches the real data) and exit
    python main.py --data DIR   use another data folder
"""
from __future__ import annotations

import sys

from engreport.app import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
