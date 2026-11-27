/* ==========================================================================
   بزوێنەری هاوکێشەکان (هاوشێوەی server/formula.py)
   ========================================================================== */
(function () {
  "use strict";
  const TOKEN = /\s*(?:(\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+)|([A-Za-z_][A-Za-z0-9_]*)|(<=|>=|==|!=|&&|\|\||[-+*/%^(),.<>!]))/y;

  function tokenize(src) {
    const out = [];
    let pos = 0;
    src = src || "";
    while (pos < src.length) {
      if (!src.slice(pos).trim()) break;
      TOKEN.lastIndex = pos;
      const m = TOKEN.exec(src);
      if (!m) throw new Error("Unexpected character at " + pos + ": " + src[pos]);
      if (m[1] !== undefined) out.push(["num", parseFloat(m[1])]);
      else if (m[2] !== undefined) out.push(["id", m[2]]);
      else out.push(["op", m[3]]);
      pos = TOKEN.lastIndex;
    }
    out.push(["end", null]);
    return out;
  }
  const flat = (args) => args.flatMap((a) => (Array.isArray(a) ? flat(a) : a == null ? [] : [Number(a)]));
  const round = (x, n) => { n = n || 0; const q = Math.pow(10, n); return (Math.floor(Math.abs(x) * q + 0.5) / q) * (x >= 0 ? 1 : -1); };
  const stdev = (...a) => { const v = flat(a); if (v.length < 2) return 0; const m = v.reduce((s, x) => s + x, 0) / v.length; return Math.sqrt(v.reduce((s, x) => s + (x - m) ** 2, 0) / (v.length - 1)); };
  const pairs = (values, keys, key) => {
    const out = [];
    if (!Array.isArray(values) || !Array.isArray(keys)) return out;
    for (let i = 0; i < Math.min(values.length, keys.length); i++) {
      if (values[i] != null && keys[i] != null && Number(keys[i]) === Number(key)) out.push(Number(values[i]));
    }
    return out;
  };
  const FUNCS = {
    sqrt: Math.sqrt, abs: Math.abs, round, ceil: Math.ceil, floor: Math.floor, pow: Math.pow, log: Math.log, log10: Math.log10,
    pi: () => Math.PI,
    min: (...a) => (flat(a).length ? Math.min(...flat(a)) : null),
    max: (...a) => (flat(a).length ? Math.max(...flat(a)) : null),
    sum: (...a) => flat(a).reduce((s, x) => s + x, 0),
    count: (...a) => flat(a).length,
    avg: (...a) => { const v = flat(a); return v.length ? v.reduce((s, x) => s + x, 0) / v.length : null; },
    stdev,
    when: (c, v) => (c ? v : null),
    avgif: (v, k, key) => { const p = pairs(v, k, key); return p.length ? p.reduce((s, x) => s + x, 0) / p.length : null; },
    countif: (v, k, key) => pairs(v, k, key).length,
    minif: (v, k, key) => { const p = pairs(v, k, key); return p.length ? Math.min(...p) : null; },
    maxif: (v, k, key) => { const p = pairs(v, k, key); return p.length ? Math.max(...p) : null; },
  };
  const AGG = ["min", "max", "sum", "count", "avg", "stdev", "pi", "when"];
  const num = (v) => { if (v == null || v === "") return null; if (typeof v === "boolean") return v ? 1 : 0; const n = parseFloat(String(v).replace(/,/g, "")); return isNaN(n) ? null : n; };

  function Parser(tokens, scope) { this.t = tokens; this.i = 0; this.scope = scope; }
  Parser.prototype = {
    peek() { return this.t[this.i]; },
    take(kind, val) {
      const tk = this.t[this.i];
      if ((kind && tk[0] !== kind) || (val && tk[1] !== val)) throw new Error("Expected " + (val || kind) + ", got " + tk[1]);
      this.i++; return tk;
    },
    isOp(...ops) { const tk = this.peek(); return tk[0] === "op" && ops.includes(tk[1]); },
    parse() { const v = this.logic(); this.take("end"); return v; },
    logic() {
      let v = this.cmp();
      while (this.isOp("&&", "||")) { const op = this.take()[1]; const r = this.cmp(); v = op === "&&" ? +(!!v && !!r) : +(!!v || !!r); }
      return v;
    },
    cmp() {
      let v = this.add();
      if (this.isOp("<", ">", "<=", ">=", "==", "!=")) {
        const op = this.take()[1]; const r = this.add();
        if (v == null || r == null) return null;
        v = +({ "<": v < r, ">": v > r, "<=": v <= r, ">=": v >= r, "==": v === r, "!=": v !== r }[op]);
      }
      return v;
    },
    add() {
      let v = this.mul();
      while (this.isOp("+", "-")) { const op = this.take()[1]; const r = this.mul(); v = v == null || r == null ? null : op === "+" ? v + r : v - r; }
      return v;
    },
    mul() {
      let v = this.pow();
      while (this.isOp("*", "/", "%")) {
        const op = this.take()[1]; const r = this.pow();
        if (v == null || r == null) v = null;
        else if (op === "*") v = v * r;
        else if (r === 0) v = null;
        else v = op === "/" ? v / r : v % r;
      }
      return v;
    },
    pow() {
      const v = this.unary();
      if (this.isOp("^")) { this.take(); const r = this.pow(); return v == null || r == null ? null : Math.pow(v, r); }
      return v;
    },
    unary() {
      if (this.isOp("-")) { this.take(); const v = this.unary(); return v == null ? null : -v; }
      if (this.isOp("+")) { this.take(); return this.unary(); }
      if (this.isOp("!")) { this.take(); const v = this.unary(); return v == null ? null : +!v; }
      return this.primary();
    },
    primary() {
      const tk = this.peek();
      if (tk[0] === "num") { this.take(); return tk[1]; }
      if (this.isOp("(")) { this.take(); const v = this.logic(); this.take("op", ")"); return v; }
      if (tk[0] === "id") {
        const name = this.take()[1];
        if (this.isOp("(")) {
          this.take();
          const args = [];
          if (!this.isOp(")")) { args.push(this.logic()); while (this.isOp(",")) { this.take(); args.push(this.logic()); } }
          this.take("op", ")");
          const ln = name.toLowerCase();
          if (ln === "if") { if (args.length !== 3) throw new Error("if(condition, a, b)"); return args[0] ? args[1] : args[2]; }
          if (!FUNCS[ln]) throw new Error("Unknown function: " + name);
          if (!AGG.includes(ln) && args.some((a) => a == null)) return null;
          const r = FUNCS[ln](...args);
          return r == null || isNaN(r) ? null : r;
        }
        if (this.isOp(".")) {
          this.take();
          const sub = this.take("id")[1];
          if (!(name in this.scope)) throw new Error("Unknown field: " + name);
          const tbl = this.scope[name];
          if (!Array.isArray(tbl)) return [];
          return tbl.map((r) => (r && typeof r === "object" ? num(r[sub]) : null));
        }
        if (!(name in this.scope)) throw new Error("Unknown field: " + name);
        const v = this.scope[name];
        return Array.isArray(v) ? v : num(v);
      }
      throw new Error("Unexpected token " + tk[1]);
    },
  };

  function evaluate(expr, scope) {
    const v = new Parser(tokenize(expr), scope).parse();
    if (Array.isArray(v) || v == null || !isFinite(v)) return null;
    return v;
  }
  function validate(expr, names) {
    const scope = {};
    names.forEach((n) => (scope[n.split(".")[0]] = 1));
    try { new Parser(tokenize(expr), scope).parse(); return null; } catch (e) { return e.message; }
  }
  const dec = (v, d) => (v != null && d != null && d !== "" ? round(v, Number(d)) : v);

  /** هەمان لۆجیکی compute_fields ی سێرڤەر (دوو جار — بۆ پشتبەستنی خشتە و خانەکان بە یەکتر) */
  /** consts: بەهای ستانداردەکان (IQ_CORE_AVG ...) — ئەگەر نەدرا، ستانداردەکانی ئێستا */
  function compute(fields, data, consts) {
    consts = consts || (window.App && App.state && App.state.critValues) || {};
    computeOnce(fields, data, consts);
    return computeOnce(fields, data, consts);
  }
  function autoRows(f, data) {
    const o = f.options || {};
    const src = o.auto_rows_from, cols = o.columns || [];
    if (!src || !src.includes(".") || !cols.length) return;
    const [tbl, col] = src.split(".");
    const seen = [];
    for (const r of data[tbl] || []) {
      const v = r && typeof r === "object" ? num(r[col]) : null;
      if (v != null && !seen.includes(v)) seen.push(v);
    }
    data[f.key] = seen.map((v) => ({ [cols[0].key]: v }));
  }
  function computeOnce(fields, data, consts) {
    for (const f of fields) {
      if (f.type === "table") autoRows(f, data);
      if (f.type === "table" && Array.isArray(data[f.key])) {
        const cols = (f.options && f.options.columns) || [];
        const top = Object.assign({}, consts, data);
        for (const r of data[f.key]) {
          for (const c of cols) {
            if (c.type === "formula" && c.formula) {
              let v = null;
              try { v = evaluate(c.formula, Object.assign({}, top, r)); } catch (e) { v = null; }
              r[c.key] = dec(v, c.decimals);
            }
          }
        }
      }
    }
    const ff = fields.filter((f) => f.type === "formula" && f.formula);
    for (let pass = 0; pass < Math.max(1, ff.length); pass++) {
      let changed = false;
      for (const f of ff) {
        let v = null;
        try { v = evaluate(f.formula, Object.assign({}, consts, data)); } catch (e) { v = null; }
        v = dec(v, f.decimals);
        if (data[f.key] !== v) { data[f.key] = v; changed = true; }
      }
      if (!changed) break;
    }
    return data;
  }
  function specCheck(f, v) {
    const n = num(v);
    if (n == null || (f.spec_min == null && f.spec_max == null)) return null;
    return !((f.spec_min != null && n < f.spec_min) || (f.spec_max != null && n > f.spec_max));
  }
  function autoResult(fields, data) {
    let checked = 0, failed = 0;
    for (const f of fields) {
      if (f.type !== "number" && f.type !== "formula") continue;
      const ok = specCheck(f, data[f.key]);
      if (ok == null) continue;
      checked++;
      if (!ok) failed++;
    }
    return checked ? (failed ? "fail" : "pass") : null;
  }
  /** سنووری قبوڵکردن لە ستانداردەکانەوە (spec_min_ref / spec_max_ref) */
  function resolveSpecs(fields, crit) {
    const one = (o) => ["min", "max"].forEach((s) => { const r = o["spec_" + s + "_ref"]; if (r && crit[r] != null) o["spec_" + s] = crit[r]; });
    const out = JSON.parse(JSON.stringify(fields));
    for (const f of out) { one(f); if (f.type === "table" && f.options && f.options.columns) f.options.columns.forEach(one); }
    return out;
  }
  window.Formula = { resolveSpecs, evaluate, validate, compute, autoResult, specCheck, num, FUNCS: Object.keys(FUNCS).concat(["if"]) };
})();
