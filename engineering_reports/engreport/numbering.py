"""Automatic, unique report numbering:  REP-2026-001, REP-2026-002 ...

The sequence restarts each year.  Numbers already issued (including those of
deleted reports) are never generated again.  A manually overridden number
that follows the pattern advances the sequence so no clash can happen later.
"""
from __future__ import annotations

import re


def fmt(prefix: str, year: int, seq: int, digits: int = 3) -> str:
    return f"{prefix}-{year}-{seq:0{digits}d}"


def parse(number: str, prefix: str = "REP") -> tuple[int | None, int | None]:
    m = re.fullmatch(rf"\s*{re.escape(prefix)}-(\d{{4}})-(\d+)\s*", number or "", re.IGNORECASE)
    if not m:
        return None, None
    return int(m.group(1)), int(m.group(2))


def next_number(db, year: int) -> tuple[str, int, int]:
    prefix = db.get_setting("report_prefix") or "REP"
    try:
        digits = max(1, min(6, int(db.get_setting("report_digits") or 3)))
    except ValueError:
        digits = 3
    r = db.q1("SELECT MAX(num_seq) AS m FROM reports WHERE num_year=?", (year,))
    seq = (r["m"] or 0) + 1
    while True:
        number = fmt(prefix, year, seq, digits)
        if not db.number_exists(number):
            return number, year, seq
        seq += 1


def preview_next(db, year: int) -> str:
    return next_number(db, year)[0]
