"""
بزوێنەری هاوکێشەکان (Formula engine) — سەلامەت، بێ eval.

هەمان ڕێسا لە web/js/formula.js دووبارە کراوەتەوە بۆ ئەوەی ئەنجام لە
کاتی نووسیندا ڕاستەوخۆ دەربکەوێت.

نموونە:
    load * 1000 / (length * width)
    avg(cubes.strength)
    if(slump > 100, 1, 0)
    round(sqrt(a^2 + b^2), 2)

فەنکشنەکان: sqrt abs round min max avg sum count pow log log10 if ceil floor pi stdev
"""
import math
import re

_TOKEN = re.compile(r"\s*(?:(\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+)|([A-Za-z_][A-Za-z0-9_]*)|(<=|>=|==|!=|&&|\|\||[-+*/%^(),.<>!]))")


class FormulaError(Exception):
    pass


def tokenize(src):
    pos, out = 0, []
    src = src or ""
    while pos < len(src):
        if src[pos:].strip() == "":
            break
        m = _TOKEN.match(src, pos)
        if not m:
            raise FormulaError(f"Unexpected character at {pos}: {src[pos]!r}")
        num, ident, op = m.groups()
        if num is not None:
            out.append(("num", float(num)))
        elif ident is not None:
            out.append(("id", ident))
        else:
            out.append(("op", op))
        pos = m.end()
    out.append(("end", None))
    return out


def _flat(args):
    res = []
    for a in args:
        if isinstance(a, (list, tuple)):
            res.extend(_flat(a))
        elif a is not None:
            res.append(float(a))
    return res


def _stdev(*a):
    v = _flat(a)
    if len(v) < 2:
        return 0.0
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def _round(x, n=0):
    n = int(n)
    q = 10 ** n
    return math.floor(abs(x) * q + 0.5) / q * (1 if x >= 0 else -1)


def _pairs(values, keys, key):
    values = values if isinstance(values, (list, tuple)) else []
    keys = keys if isinstance(keys, (list, tuple)) else []
    out = []
    for v, k in zip(values, keys):
        if v is not None and k is not None and float(k) == float(key):
            out.append(float(v))
    return out


def _avgif(values, keys, key):
    v = _pairs(values, keys, key)
    return sum(v) / len(v) if v else None


FUNCS = {
    "sqrt": lambda x: math.sqrt(x),
    "abs": lambda x: abs(x),
    "round": _round,
    "ceil": lambda x: float(math.ceil(x)),
    "floor": lambda x: float(math.floor(x)),
    "pow": lambda a, b: a ** b,
    "log": lambda x: math.log(x),
    "log10": lambda x: math.log10(x),
    "pi": lambda: math.pi,
    "min": lambda *a: min(_flat(a)) if _flat(a) else None,
    "max": lambda *a: max(_flat(a)) if _flat(a) else None,
    "sum": lambda *a: sum(_flat(a)),
    "count": lambda *a: float(len(_flat(a))),
    "avg": lambda *a: (sum(_flat(a)) / len(_flat(a))) if _flat(a) else None,
    "stdev": _stdev,
    # avgif(table.col, table.groupcol, value): تێکڕای ئەو ڕیزانەی گروپەکەیان = value
    "avgif": _avgif,
    # when(condition, value): ئەگەر مەرج ڕاست بێت بەها، ئەگەرنا بەتاڵ (بۆ ئەوەی پشکنین پشتگوێ بخرێت)
    "when": lambda c, v: v if c else None,
    "countif": lambda values, keys, key: float(len(_pairs(values, keys, key))),
    "minif": lambda values, keys, key: min(_pairs(values, keys, key)) if _pairs(values, keys, key) else None,
    "maxif": lambda values, keys, key: max(_pairs(values, keys, key)) if _pairs(values, keys, key) else None,
}


class _Parser:
    def __init__(self, tokens, scope):
        self.t, self.i, self.scope = tokens, 0, scope

    def peek(self):
        return self.t[self.i]

    def take(self, kind=None, val=None):
        tok = self.t[self.i]
        if (kind and tok[0] != kind) or (val and tok[1] != val):
            raise FormulaError(f"Expected {val or kind}, got {tok[1]!r}")
        self.i += 1
        return tok

    def is_op(self, *ops):
        tok = self.peek()
        return tok[0] == "op" and tok[1] in ops

    def parse(self):
        v = self.logic()
        self.take("end")
        return v

    def logic(self):
        v = self.cmp()
        while self.is_op("&&", "||"):
            op = self.take()[1]
            r = self.cmp()
            v = float(bool(v) and bool(r)) if op == "&&" else float(bool(v) or bool(r))
        return v

    def cmp(self):
        v = self.add()
        if self.is_op("<", ">", "<=", ">=", "==", "!="):
            op = self.take()[1]
            r = self.add()
            if v is None or r is None:
                return None
            v = float({"<": v < r, ">": v > r, "<=": v <= r, ">=": v >= r, "==": v == r, "!=": v != r}[op])
        return v

    def add(self):
        v = self.mul()
        while self.is_op("+", "-"):
            op = self.take()[1]
            r = self.mul()
            v = None if v is None or r is None else (v + r if op == "+" else v - r)
        return v

    def mul(self):
        v = self.pow()
        while self.is_op("*", "/", "%"):
            op = self.take()[1]
            r = self.pow()
            if v is None or r is None:
                v = None
            elif op == "*":
                v = v * r
            elif r == 0:
                v = None
            else:
                v = v / r if op == "/" else v % r
        return v

    def pow(self):
        v = self.unary()
        if self.is_op("^"):
            self.take()
            r = self.pow()
            v = None if v is None or r is None else v ** r
        return v

    def unary(self):
        if self.is_op("-"):
            self.take()
            v = self.unary()
            return None if v is None else -v
        if self.is_op("+"):
            self.take()
            return self.unary()
        if self.is_op("!"):
            self.take()
            v = self.unary()
            return None if v is None else float(not v)
        return self.primary()

    def primary(self):
        tok = self.peek()
        if tok[0] == "num":
            self.take()
            return tok[1]
        if self.is_op("("):
            self.take()
            v = self.logic()
            self.take("op", ")")
            return v
        if tok[0] == "id":
            name = self.take()[1]
            if self.is_op("("):
                self.take()
                args = []
                if not self.is_op(")"):
                    args.append(self.logic())
                    while self.is_op(","):
                        self.take()
                        args.append(self.logic())
                self.take("op", ")")
                lname = name.lower()
                if lname == "if":
                    if len(args) != 3:
                        raise FormulaError("if(condition, a, b)")
                    return args[1] if args[0] else args[2]
                if lname not in FUNCS:
                    raise FormulaError(f"Unknown function: {name}")
                if lname not in ("min", "max", "sum", "count", "avg", "stdev", "pi", "when") and any(a is None for a in args):
                    return None
                try:
                    return FUNCS[lname](*args)
                except (ValueError, ZeroDivisionError, TypeError, OverflowError):
                    return None
            if self.is_op("."):
                self.take()
                sub = self.take("id")[1]
                if name not in self.scope:
                    raise FormulaError(f"Unknown field: {name}")
                tbl = self.scope.get(name)
                if not isinstance(tbl, list):
                    return []
                return [_num(r.get(sub)) if isinstance(r, dict) else None for r in tbl]
            if name not in self.scope:
                raise FormulaError(f"Unknown field: {name}")
            v = self.scope[name]
            return v if isinstance(v, list) else _num(v)
        raise FormulaError(f"Unexpected token {tok[1]!r}")


def _num(v):
    if v is None or v == "" or isinstance(v, bool):
        return None if v is None or v == "" else float(v)
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def evaluate(expr, scope):
    """دەگەڕێتەوە ژمارە یان None (ئەگەر داتا تەواو نەبێت)."""
    v = _Parser(tokenize(expr), scope).parse()
    if isinstance(v, list):
        return None
    if v is not None and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def validate(expr, names):
    """پشکنینی ڕستەسازی هاوکێشە — هەڵە دەگەڕێنێتەوە یان None."""
    scope = {n: 1.0 for n in names}
    try:
        _Parser(tokenize(expr), scope).parse()
        return None
    except FormulaError as e:
        return str(e)


def compute_fields(fields, data, consts=None):
    """
    هەموو خانە هاوکێشەییەکان (و ستوونە هاوکێشەییەکانی خشتە) حیساب دەکات.
    دوو جار جێبەجێ دەکرێت چونکە ستوونی خشتە دەتوانێت پشت بە خانەی هاوکێشەیی ببەستێت
    و خانەی هاوکێشەییش دەتوانێت پشت بە ستوونی خشتە ببەستێت.
    """
    consts = consts or {}
    _compute_once(fields, data, consts)
    return _compute_once(fields, data, consts)


def _auto_rows(f, data):
    """خشتەی خۆکار: ڕیزەکان لە بەها جیاوازەکانی ستوونێکی خشتەیەکی تر دروست دەکرێن (بۆ نموونە گروپەکانی کیوب)."""
    src = (f.get("options") or {}).get("auto_rows_from")
    cols = (f.get("options") or {}).get("columns", [])
    if not src or "." not in src or not cols:
        return
    tbl, col = src.split(".", 1)
    seen = []
    for r in data.get(tbl) or []:
        if isinstance(r, dict):
            v = _num(r.get(col))
            if v is not None and v not in seen:
                seen.append(v)
    data[f["key"]] = [{cols[0]["key"]: v} for v in seen]


def _compute_once(fields, data, consts):
    # 1) ستوونە هاوکێشەییەکانی ناو خشتەکان
    for f in fields:
        if f["type"] == "table":
            _auto_rows(f, data)
        if f["type"] == "table" and isinstance(data.get(f["key"]), list):
            cols = (f.get("options") or {}).get("columns", [])
            for r in data[f["key"]]:
                if not isinstance(r, dict):
                    continue
                for c in cols:
                    if c.get("type") == "formula" and c.get("formula"):
                        scope = {**consts, **data, **r}
                        try:
                            val = evaluate(c["formula"], scope)
                        except FormulaError:
                            val = None
                        if val is not None and c.get("decimals") not in (None, ""):
                            val = _round(val, int(c["decimals"]))
                        r[c["key"]] = val
    # 2) خانە هاوکێشەییەکان (چەند جار بۆ پشتگیری هاوکێشەی پشت بە یەک بەستوو)
    formula_fields = [f for f in fields if f["type"] == "formula" and f.get("formula")]
    for _ in range(max(1, len(formula_fields))):
        changed = False
        for f in formula_fields:
            try:
                val = evaluate(f["formula"], {**consts, **data})
            except FormulaError:
                val = None
            if val is not None and f.get("decimals") not in (None, ""):
                val = _round(val, int(f["decimals"]))
            if data.get(f["key"]) != val:
                data[f["key"]] = val
                changed = True
        if not changed:
            break
    return data


def auto_result(fields, data):
    """
    بەپێی سنووری قبوڵکردن (spec_min / spec_max) ئەنجام دیاری دەکات:
    'pass' ، 'fail' یان None (ئەگەر هیچ سنوورێک نەبێت یان داتا نەبێت).
    """
    checked, failed = 0, []
    for f in fields:
        if f["type"] not in ("number", "formula"):
            continue
        lo, hi = f.get("spec_min"), f.get("spec_max")
        if lo is None and hi is None:
            continue
        v = _num(data.get(f["key"]))
        if v is None:
            continue
        checked += 1
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            failed.append(f["key"])
    if not checked:
        return None, []
    return ("fail" if failed else "pass"), failed
