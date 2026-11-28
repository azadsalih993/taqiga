"""API blueprints."""
from ..digits import latin
from flask import request


def body():
    return request.get_json(silent=True) or {}


def to_int(v, default=None):
    try:
        return int(latin(v).strip() if isinstance(v, str) else v)
    except (TypeError, ValueError):
        return default


def to_float(v):
    if v in (None, ""):
        return None
    try:
        return float(latin(v).replace(",", "").strip() if isinstance(v, str) else v)
    except (TypeError, ValueError):
        return None


def int_list(v):
    """'1,2,3' یان [1,2] → [1,2,3]"""
    if v is None or v == "":
        return []
    if isinstance(v, (list, tuple)):
        items = v
    else:
        items = str(v).split(",")
    out = []
    for x in items:
        i = to_int(x)
        if i is not None:
            out.append(i)
    return out
