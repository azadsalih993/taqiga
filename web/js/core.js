/* ==========================================================================
   ناوەکی ڕووکار — API, router, helpers
   هەموو شتێک لە window.App دایە بۆ ئەوەی بە ئاسانی دەستکاری بکرێت.
   ========================================================================== */
(function () {
  "use strict";
  const App = (window.App = window.App || {});
  App.state = { user: null, settings: {}, lang: "ku", types: [], tags: [], projects: [], dirty: false };
  App.pages = {};

  /* ---------------- i18n ---------------- */
  const LANGS = { ku: { dir: "rtl", name: "کوردی" }, ar: { dir: "rtl", name: "العربية" }, en: { dir: "ltr", name: "English" } };
  App.LANGS = LANGS;
  const IDX = { ku: 0, en: 1, ar: 2 };
  App.t = function (key, vars) {
    const e = (App.I18N || {})[key];
    let s = e ? e[IDX[App.state.lang]] || e[1] || e[0] : key;
    if (vars) for (const k in vars) s = s.split("{" + k + "}").join(vars[k]);
    return s;
  };
  const t = App.t;
  App.setLang = function (lang) {
    if (!LANGS[lang]) lang = "ku";
    App.state.lang = lang;
    document.documentElement.lang = lang === "ku" ? "ckb" : lang;
    document.documentElement.dir = LANGS[lang].dir;
    try { localStorage.setItem("lab.lang", lang); } catch (e) {}
  };
  /** ناوی بابەتێک بە زمانی ئێستا (name_ku / name_en / name_ar) */
  App.loc = function (o, prefix) {
    if (!o) return "";
    prefix = prefix || "name";
    const l = App.state.lang;
    return o[prefix + "_" + l] || o[prefix + "_en"] || o[prefix + "_ku"] || o[prefix + "_ar"] || o.key || o.code || "";
  };
  App.lbl = (f) => App.loc(f, "label");
  App.isRTL = () => LANGS[App.state.lang].dir === "rtl";

  /* ---------------- DOM builder ---------------- */
  /** h("div.card#id", {onclick, class, style...}, children...) */
  function h(sel, attrs, ...kids) {
    let tag = "div", m;
    const classes = [];
    let id = null;
    const re = /([.#]?)([^.#]+)/g;
    while ((m = re.exec(sel))) {
      if (m[1] === ".") classes.push(m[2]);
      else if (m[1] === "#") id = m[2];
      else tag = m[2];
    }
    const el = document.createElement(tag);
    if (id) el.id = id;
    if (classes.length) el.className = classes.join(" ");
    if (attrs != null && attrs !== false && (typeof attrs !== "object" || attrs instanceof Node || Array.isArray(attrs))) { kids.unshift(attrs); attrs = null; }
    else if (attrs === false) attrs = null;
    if (attrs) {
      for (const k in attrs) {
        const v = attrs[k];
        if (v == null || v === false) continue;
        if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2).toLowerCase(), v);
        else if (k === "class") el.className = (el.className ? el.className + " " : "") + v;
        else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
        else if (k === "html") el.innerHTML = v;
        else if (k === "value") el.value = v;
        else if (k === "checked" || k === "disabled" || k === "selected" || k === "readOnly" || k === "multiple") el[k] = !!v;
        else if (k === "dataset") Object.assign(el.dataset, v);
        else el.setAttribute(k, v === true ? "" : v);
      }
    }
    append(el, kids);
    return el;
  }
  function append(el, kids) {
    for (const k of kids) {
      if (k == null || k === false) continue;
      if (Array.isArray(k)) append(el, k);
      else el.appendChild(k instanceof Node ? k : document.createTextNode(String(k)));
    }
  }
  App.h = h;
  App.icon = function (name, cls) {
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    s.setAttribute("class", "icon " + (cls || ""));
    s.setAttribute("aria-hidden", "true");
    const u = document.createElementNS(ns, "use");
    u.setAttribute("href", "#i-" + name);
    s.appendChild(u);
    return s;
  };
  App.clear = (el) => { while (el.firstChild) el.removeChild(el.firstChild); return el; };
  /** وەک el.append بەڵام null/false پشتگوێ دەخات */
  App.add = (el, ...kids) => { append(el, kids); return el; };
  App.esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ---------------- API ---------------- */
  class ApiError extends Error {
    constructor(status, data) { super((data && data.error) || "error"); this.status = status; this.data = data || {}; }
  }
  App.ApiError = ApiError;
  App.api = async function (method, url, data, opts) {
    opts = opts || {};
    const init = { method, headers: { "X-Requested-With": "LabApp" }, credentials: "same-origin" };
    if (data instanceof FormData) init.body = data;
    else if (data !== undefined && method !== "GET") { init.headers["Content-Type"] = "application/json"; init.body = JSON.stringify(data); }
    if (method === "GET" && data) url += (url.includes("?") ? "&" : "?") + App.qs(data);
    let res;
    try { res = await fetch(url, init); }
    catch (e) { throw new ApiError(0, { error: "network" }); }
    let body = null;
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("json")) body = await res.json();
    if (!res.ok) {
      if (res.status === 401 && !opts.noAuthRedirect) { App.state.user = null; App.boot && App.showLogin(); }
      throw new ApiError(res.status, body);
    }
    return body;
  };
  ["get", "post", "put", "del"].forEach((m) => {
    App[m] = (url, data, opts) => App.api(m === "del" ? "DELETE" : m.toUpperCase(), url, data, opts);
  });
  App.qs = function (o) {
    const p = new URLSearchParams();
    for (const k in o) {
      const v = o[k];
      if (v == null || v === "" || (Array.isArray(v) && !v.length)) continue;
      p.set(k, Array.isArray(v) ? v.join(",") : v);
    }
    return p.toString();
  };
  /** بارکردنی فایل لەگەڵ پیشاندانی ڕێژەی پێشکەوتن */
  App.upload = function (url, form, onProgress) {
    return new Promise((resolve, reject) => {
      const x = new XMLHttpRequest();
      x.open("POST", url);
      x.setRequestHeader("X-Requested-With", "LabApp");
      x.responseType = "json";
      if (onProgress) x.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
      x.onload = () => (x.status >= 200 && x.status < 300 ? resolve(x.response) : reject(new ApiError(x.status, x.response)));
      x.onerror = () => reject(new ApiError(0, { error: "network" }));
      x.send(form);
    });
  };
  /** چاپکردن — لە ئەپی Android لە ڕێگای سیستەمی چاپی مۆبایلەوە (PDF یان چاپکەر) */
  App.isAndroidApp = () => !!(window.LabAndroid && window.LabAndroid.print);
  App.printPage = function () {
    document.body.classList.add("printing");
    const done = () => document.body.classList.remove("printing");
    if (App.isAndroidApp()) { App.afterPrint = done; window.LabAndroid.print(); }
    else { window.print(); setTimeout(done, 500); }
  };
  App.download = function (url) {
    const a = h("a", { href: url, download: "" });
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  /** وەرگێڕانی هەڵەکانی سێرڤەر بۆ پەیامی خوێندراو */
  App.errMsg = function (e) {
    if (!e) return t("err.generic");
    const code = (e.data && e.data.error) || e.message || "";
    const base = code.split(":")[0];
    const key = "err." + base;
    let msg = App.I18N[key] ? t(key) : t("err.generic") + (code ? " (" + code + ")" : "");
    if (code.includes(":")) msg += " — " + code.split(":").slice(1).join(":");
    if (e.data && e.data.detail) msg += " — " + e.data.detail;
    return msg;
  };

  /* ---------------- permissions ---------------- */
  App.can = function (perm) {
    const u = App.state.user;
    if (!u) return false;
    return u.role_key === "super_admin" || (u.permissions || []).includes(perm);
  };

  /* ---------------- formatting ---------------- */
  App.fmtNum = function (v, dec) {
    if (v == null || v === "" || isNaN(v)) return "—";
    const n = Number(v);
    if (dec != null && dec !== "") return n.toFixed(Number(dec));
    return Math.abs(n) >= 1000 ? n.toLocaleString("en-US", { maximumFractionDigits: 3 }) : String(Math.round(n * 1e4) / 1e4);
  };
  /* ---------------- بەروار: هەمیشە dd/mm/yyyy (بەبێ گوێدانە ڕێکخستنی Windows) ----------------
     لە ناوخۆدا (بنکەی داتا و API) بەروار وەک yyyy-mm-dd دەمێنێتەوە؛ تەنها پیشاندان و نووسین dd/mm/yyyy ـە. */
  const DIGITS = { "٠": 0, "١": 1, "٢": 2, "٣": 3, "٤": 4, "٥": 5, "٦": 6, "٧": 7, "٨": 8, "٩": 9,
    "۰": 0, "۱": 1, "۲": 2, "۳": 3, "۴": 4, "۵": 5, "۶": 6, "۷": 7, "۸": 8, "۹": 9 };
  App.latinDigits = (s) => String(s ?? "").replace(/[٠-٩۰-۹]/g, (c) => DIGITS[c]);
  /** ژمارەی کوردی/عەرەبی ← ئینگلیزی، هەروەها «٫» ← «.» و «٬» ← «,» (یەک پیت بە یەک پیت، شوێنی نووسەر ناگۆڕێت) */
  App.latinNumber = (s) => App.latinDigits(s).replace(/٫/g, ".").replace(/٬/g, ",");
  /*
   * ئەو خانانەی ژمارەکەیان دەبێت ئینگلیزی بێت (ژمارە، بەروار، ژمارەی ڕاپۆرت/نموونە، کۆد، هاوکێشە...):
   * ئەگەر ژمارەی کوردی بنووسرێت، لە کاتی نووسیندا خۆکار دەکرێت بە ئینگلیزی.
   * نیشانەکردن: class="num" یان class="ltr" یان inputmode="decimal|numeric" یان dir="ltr" یان data-latin.
   */
  const LATIN_SEL = 'input.num, input.ltr, input[inputmode="decimal"], input[inputmode="numeric"], input[dir="ltr"], input[data-latin], textarea.ltr, textarea[data-latin]';
  const EASTERN = /[٠-٩۰-۹٫٬]/;
  document.addEventListener("input", (e) => {
    const el = e.target;
    if (!el || !el.matches || !el.matches(LATIN_SEL) || !EASTERN.test(el.value)) return;
    const a = el.selectionStart, b = el.selectionEnd;
    el.value = App.latinNumber(el.value);
    try { el.setSelectionRange(a, b); } catch (x) { /* هەندێک جۆری input شوێنی نووسەریان نییە */ }
  }, true);  // capture: پێش ئەوەی خانەکە خۆی بەهاکە بخوێنێتەوە
  App.isoToDmy = (s) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(s || "")); return m ? `${m[3]}/${m[2]}/${m[1]}` : String(s || ""); };
  App.fmtDate = (s) => (s ? App.isoToDmy(s) : "—");
  App.fmtDateTime = function (s) {
    if (!s) return "—";
    const m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/.exec(String(s));
    return m ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}:${m[5]}` : App.isoToDmy(s);
  };
  App.fmtMonth = (s) => { const m = /^(\d{4})-(\d{2})/.exec(String(s || "")); return m ? `${m[2]}/${m[1]}` : String(s || ""); };
  /** کاتی ناوخۆیی بە شێوەی "yyyy-mm-dd HH:MM:SS" (بۆ Date ی جاڤاسکریپت) */
  App.localStamp = (d) => { d = d || new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 19).replace("T", " "); };
  App.nowText = () => App.fmtDateTime(App.localStamp());
  /** خوێندنەوەی بەرواری نووسراو: dd/mm/yyyy (هەروەها d/m/yy، dd-mm-yyyy، dd.mm.yyyy، ddmmyyyy، ژمارەی کوردی/عەرەبی).
      "" ← بەتاڵ ، null ← هەڵە ، ئەگەرنا yyyy-mm-dd */
  App.parseDmy = function (txt) {
    const s = App.latinDigits(txt).trim();
    if (!s) return "";
    let m, d, mo, y;
    if ((m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s))) { y = +m[1]; mo = +m[2]; d = +m[3]; }
    else if ((m = /^(\d{1,2})[\/.\-\s](\d{1,2})[\/.\-\s](\d{4}|\d{2})$/.exec(s))) { d = +m[1]; mo = +m[2]; y = +m[3] + (m[3].length === 2 ? 2000 : 0); }
    else if ((m = /^(\d{2})(\d{2})(\d{4})$/.exec(s))) { d = +m[1]; mo = +m[2]; y = +m[3]; }
    else return null;
    const dt = new Date(Date.UTC(y, mo - 1, d));
    if (y < 1900 || y > 2200 || dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) return null;
    return `${y}-${String(mo).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  };
  App.fmtSize = function (b) {
    if (b == null) return "—";
    const u = ["B", "KB", "MB", "GB"];
    let i = 0;
    while (b >= 1024 && i < u.length - 1) { b /= 1024; i++; }
    return (i ? b.toFixed(1) : b) + " " + u[i];
  };
  App.today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  App.debounce = function (fn, ms) {
    let tm;
    return function (...a) { clearTimeout(tm); tm = setTimeout(() => fn.apply(this, a), ms || 300); };
  };
  App.initials = (s) => (s || "?").trim().split(/\s+/).map((x) => x[0]).slice(0, 2).join("");

  /* ---------------- badges ---------------- */
  App.resultBadge = (r) => h("span.badge." + (r || "pending"), App.icon({ pass: "circle-check", fail: "circle-x", pending: "hourglass", na: "info" }[r] || "hourglass", "sm"), t("result." + (r || "pending")));
  App.statusBadge = (s) => h("span.badge." + (s || "draft"), t("status." + (s || "draft")));
  App.tagChip = function (tag) {
    const c = h("span.tag-chip" + (tag.deleted_at ? ".deleted" : ""), { style: { "--c": tag.color || "#64748b" }, title: tag.deleted_at ? t("tags.deleted_hint") : "" }, h("span.dot"), App.loc(tag));
    return c;
  };
  App.typeLabel = (r) => h("span.row.gap-sm", h("span.type-dot", { style: { "--c": r.type_color || r.color } }), h("span", App.loc(r, r.type_name_ku !== undefined || r.type_name_en !== undefined ? "type_name" : "name")));

  /* ---------------- toast ---------------- */
  App.toast = function (msg, type) {
    let box = document.querySelector(".toasts");
    if (!box) { box = h("div.toasts"); document.body.appendChild(box); }
    const el = h("div.toast." + (type || "ok"), App.icon(type === "err" ? "circle-x" : type === "warn" ? "alert-triangle" : "circle-check"), h("span", msg));
    box.appendChild(el);
    setTimeout(() => { el.style.opacity = "0"; el.style.transition = "opacity .3s"; setTimeout(() => el.remove(), 300); }, type === "err" ? 6000 : 3200);
  };

  /* ---------------- modal ---------------- */
  App.modal = function ({ title, body, footer, size, onClose, closeOnBackdrop = true }) {
    const close = () => { ov.remove(); document.removeEventListener("keydown", onKey); onClose && onClose(); };
    const onKey = (e) => { if (e.key === "Escape") close(); };
    const m = h("div.modal" + (size ? "." + size : ""), { role: "dialog", "aria-modal": "true" },
      h("div.modal-head", h("h2", title || ""), h("button.btn.ghost.icon-only.sm", { onclick: close, "aria-label": t("common.close") }, App.icon("x"))),
      h("div.modal-body", body),
      footer ? h("div.modal-foot", footer) : null);
    const ov = h("div.overlay", { onmousedown: (e) => { if (closeOnBackdrop && e.target === ov) close(); } }, m);
    document.body.appendChild(ov);
    document.addEventListener("keydown", onKey);
    setTimeout(() => { const f = m.querySelector("input:not([type=hidden]):not([readonly]), select, textarea"); f && f.focus(); }, 30);
    return { close, el: m, body: m.querySelector(".modal-body") };
  };
  /** پەنجەرەی دڵنیابوونەوە — Promise<boolean> */
  App.confirm = function ({ title, message, danger, confirmText, typeToConfirm }) {
    return new Promise((resolve) => {
      let done = false;
      const input = typeToConfirm ? h("input", { type: "text", placeholder: typeToConfirm, class: "ltr" }) : null;
      const ok = h("button.btn." + (danger ? "danger" : "primary"), { disabled: !!typeToConfirm, onclick: () => { done = true; md.close(); resolve(true); } }, confirmText || t("common.confirm"));
      if (input) input.addEventListener("input", () => (ok.disabled = input.value.trim() !== typeToConfirm));
      const md = App.modal({
        title: title || t("common.are_you_sure"), size: "sm",
        body: h("div.stack", h("div", message || ""), input ? h("div", h("div.small.muted.mb", t("common.type_to_confirm", { word: typeToConfirm })), input) : null),
        footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), ok],
        onClose: () => { if (!done) resolve(false); },
      });
    });
  };
  /** دەقی ناوخۆیی بۆ پەنجەرە */
  App.prompt = function ({ title, label, value, placeholder }) {
    return new Promise((resolve) => {
      let done = false;
      const inp = h("input", { type: "text", value: value || "", placeholder: placeholder || "" });
      const submit = () => { done = true; md.close(); resolve(inp.value); };
      inp.addEventListener("keydown", (e) => e.key === "Enter" && submit());
      const md = App.modal({ title, size: "sm", body: h("div.field", label ? h("label.lbl", label) : null, inp),
        footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: submit }, t("common.ok"))],
        onClose: () => { if (!done) resolve(null); } });
    });
  };

  /** لیستی هەڵبژاردن (dropdown menu) */
  App.dropdown = function (trigger, items, opts) {
    const wrap = h("div.dropdown", trigger);
    let menu = null;
    const close = () => { menu && menu.remove(); menu = null; document.removeEventListener("mousedown", outside); };
    const outside = (e) => { if (!wrap.contains(e.target)) close(); };
    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      if (menu) return close();
      const list = typeof items === "function" ? items() : items;
      menu = h("div.menu" + (opts && opts.start ? ".start" : ""), list.filter(Boolean).map((it) => it === "-" ? h("div.sep") :
        h("button" + (it.danger ? ".danger" : ""), { type: "button", onclick: (ev) => { ev.stopPropagation(); close(); it.onClick(); } }, it.icon ? App.icon(it.icon, "sm") : null, it.label)));
      wrap.appendChild(menu);
      document.addEventListener("mousedown", outside);
    });
    return wrap;
  };

  /* ---------------- form helpers ---------------- */
  App.field = function (label, input, opts) {
    opts = opts || {};
    return h("div.field" + (opts.cls ? "." + opts.cls : ""), label ? h("label.lbl", label, opts.req ? h("span.req", "*") : null) : null, input, opts.hint ? h("div.hint", opts.hint) : null);
  };
  App.input = (attrs) => h("input", Object.assign({ type: "text" }, attrs));
  App.select = function (options, value, attrs) {
    const s = h("select", attrs || {});
    for (const o of options) {
      const opt = h("option", { value: o.value }, o.label);
      if (String(o.value) === String(value ?? "")) opt.selected = true;
      s.appendChild(opt);
    }
    return s;
  };
  /**
   * خانەی بەروار بە شێوەی dd/mm/yyyy — نووسین بە دەست یان هەڵبژاردن لە ڕۆژژمێر.
   * value و onChange بە yyyy-mm-dd ن (هەمان شێوەی بنکەی داتا). el.setValue(iso) / el.getValue()
   */
  App.dateInput = function (value, onChange, opts) {
    opts = opts || {};
    let iso = value || "";
    const txt = h("input", { type: "text", class: "num date-text", dir: "ltr", inputmode: "numeric", autocomplete: "off",
      placeholder: "dd/mm/yyyy", maxlength: 10, value: App.isoToDmy(iso), title: "dd/mm/yyyy" });
    const native = h("input", { type: "date", class: "date-native", tabindex: -1, "aria-hidden": "true", value: iso });
    const btn = h("button.date-btn", { type: "button", tabindex: -1, title: t("date.pick") }, App.icon("calendar", "sm"));
    const wrap = h("div.date-input" + (opts.cls ? "." + opts.cls : ""), opts.style ? { style: opts.style } : {}, txt, btn, native);
    const emit = (v) => { if (v === iso) return; iso = v; native.value = v || ""; onChange && onChange(v || ""); };
    txt.addEventListener("input", (e) => {
      let v = App.latinDigits(txt.value).replace(/\/{2,}/g, "/");
      // ئاسانکاری: دوای ڕۆژ و مانگ «/» خۆکار دادەنرێت
      if (e.inputType === "insertText" && /^\d{2}$|^\d{1,2}\/\d{2}$/.test(v)) v += "/";
      if (v !== txt.value) txt.value = v;
      const p = App.parseDmy(v);
      wrap.classList.toggle("bad", p === null && v.length >= 6);
      if (p !== null) emit(p);
    });
    txt.addEventListener("blur", () => {
      const p = App.parseDmy(txt.value);
      if (p) txt.value = App.isoToDmy(p);
      wrap.classList.toggle("bad", p === null);
    });
    btn.onclick = () => {
      native.value = iso || App.today();
      try { native.showPicker(); } catch (e) { native.focus(); native.click(); }
    };
    native.addEventListener("change", () => { txt.value = App.isoToDmy(native.value); wrap.classList.remove("bad"); emit(native.value); });
    wrap.setValue = (v) => { iso = v || ""; txt.value = App.isoToDmy(iso); native.value = iso; wrap.classList.remove("bad"); };
    wrap.getValue = () => iso;
    wrap.input = txt;
    return wrap;
  };
  /** مانگ بە شێوەی mm/yyyy (دوو لیستی هەڵبژاردن). value/onChange: "yyyy-mm" */
  App.monthInput = function (value, onChange) {
    const now = new Date().getFullYear();
    let [y, m] = (value || App.today().slice(0, 7)).split("-");
    const years = [];
    for (let i = now + 1; i >= now - 15; i--) years.push(String(i));
    if (!years.includes(y)) years.push(y);
    const fire = () => onChange && onChange(`${y}-${m}`);
    const ms = App.select(Array.from({ length: 12 }, (_, i) => ({ value: String(i + 1).padStart(2, "0"), label: String(i + 1).padStart(2, "0") })), m,
      { class: "num", style: { width: "84px" }, onchange: (e) => { m = e.target.value; fire(); } });
    const ys = App.select(years.map((x) => ({ value: x, label: x })), y, { class: "num", style: { width: "104px" }, onchange: (e) => { y = e.target.value; fire(); } });
    return h("div.row.gap-sm.month-input", { dir: "ltr" }, ms, h("span.faint", "/"), ys);
  };
  App.switchEl = function (checked, onChange, label) {
    const inp = h("input", { type: "checkbox", checked });
    inp.addEventListener("change", () => onChange && onChange(inp.checked));
    return h("label.switch", inp, h("span.track"), label ? h("span", label) : null);
  };
  /** کۆکردنەوەی بەهاکانی فۆرم بە پێی name */
  App.formData = function (root) {
    const out = {};
    root.querySelectorAll("[name]").forEach((el) => {
      if (el.type === "checkbox") out[el.name] = el.checked;
      else out[el.name] = el.value;
    });
    return out;
  };
  App.loading = () => h("div.loading-block", h("span.spinner"));
  App.empty = (iconName, title, sub, action) => h("div.empty", App.icon(iconName || "info"), h("h3", title), sub ? h("div", sub) : null, action ? h("div.mt", action) : null);

  /** پەنجەرەی بینینی وێنە بە گەورەیی */
  App.lightbox = function (images, index) {
    let i = index || 0;
    const img = h("img");
    const cap = h("span.grow");
    const show = () => { img.src = images[i].src; cap.textContent = images[i].caption || ""; };
    const close = () => { lb.remove(); document.removeEventListener("keydown", key); };
    const key = (e) => {
      if (e.key === "Escape") close();
      if (e.key === "ArrowRight") { i = (i + (App.isRTL() ? -1 : 1) + images.length) % images.length; show(); }
      if (e.key === "ArrowLeft") { i = (i + (App.isRTL() ? 1 : -1) + images.length) % images.length; show(); }
    };
    const lb = h("div.lightbox", { onclick: (e) => e.target === lb && close() },
      img, h("div.lb-bar", cap, h("a.btn.sm", { href: "", onclick: (e) => { e.preventDefault(); App.download(images[i].src + (images[i].src.includes("?") ? "&" : "?") + "download=1"); } }, App.icon("download", "sm"), t("common.download")), h("button.btn.sm", { onclick: close }, App.icon("x", "sm"), t("common.close"))),
      images.length > 1 ? [h("button.btn.icon-only.lb-nav.lb-prev", { onclick: () => { i = (i - 1 + images.length) % images.length; show(); } }, App.icon("chevron-left", "flip-rtl")),
        h("button.btn.icon-only.lb-nav.lb-next", { onclick: () => { i = (i + 1) % images.length; show(); } }, App.icon("chevron-right", "flip-rtl"))] : null);
    document.body.appendChild(lb);
    document.addEventListener("keydown", key);
    show();
  };

  /* ---------------- catalog cache ---------------- */
  App.refreshCatalog = async function () {
    const [types, tags, projects, crit] = await Promise.all([
      App.get("/api/test-types", { with_fields: 1 }),
      App.get("/api/tags", { include_deleted: 1 }),
      App.can("projects.view") ? App.get("/api/projects") : Promise.resolve({ items: [] }),
      App.get("/api/criteria").catch(() => ({ items: [] })),
    ]);
    App.state.criteria = crit.items;
    App.state.critValues = Object.fromEntries(crit.items.map((c) => [c.key, c.value]));
    App.state.types = types.items;
    App.state.tags = tags.items;
    App.state.projects = projects.items;
  };
  App.typeById = (id) => App.state.types.find((x) => x.id === Number(id));
  App.activeTags = () => App.state.tags.filter((x) => x.active && !x.deleted_at);

  /* ---------------- router ---------------- */
  const routes = [];
  App.route = function (pattern, handler, opts) {
    const keys = [];
    const re = new RegExp("^" + pattern.replace(/:(\w+)/g, (_, k) => { keys.push(k); return "([^/]+)"; }) + "$");
    routes.push({ re, keys, handler, opts: opts || {} });
  };
  App.parseHash = function () {
    const raw = location.hash.slice(1) || "/dashboard";
    const [path, q] = raw.split("?");
    return { path, query: Object.fromEntries(new URLSearchParams(q || "")) };
  };
  App.go = function (hash) { if (location.hash === hash) App.render(); else location.hash = hash; };
  App.setQuery = function (q) {
    const { path } = App.parseHash();
    const s = App.qs(q);
    history.replaceState(null, "", "#" + path + (s ? "?" + s : ""));
  };
  let lastHash = location.hash;
  App.render = async function () {
    if (!App.state.user) return;
    if (App.state.dirty && location.hash !== lastHash) {
      const ok = await App.confirm({ title: t("common.unsaved_title"), message: t("common.unsaved_msg"), danger: true, confirmText: t("common.leave") });
      if (!ok) { history.replaceState(null, "", lastHash || "#/dashboard"); return; }
      App.state.dirty = false;
      // بەکارهێنەر بە ئاگاداری گۆڕانکارییەکانی فڕێدا ← ڕەشنووسی پاشەکەوتکراوی خۆکاریش دەسڕدرێتەوە
      if (App.onDiscard) { try { App.onDiscard(); } catch (e) { /* ignore */ } }
    }
    if (location.hash !== lastHash) App.onDiscard = null;
    lastHash = location.hash;
    const { path, query } = App.parseHash();
    for (const r of routes) {
      const m = path.match(r.re);
      if (!m) continue;
      if (r.opts.perm && ![].concat(r.opts.perm).some(App.can)) return App.renderPage(t("err.forbidden"), App.empty("shield-check", t("err.forbidden"), t("err.forbidden_sub")));
      const params = {};
      r.keys.forEach((k, i) => (params[k] = decodeURIComponent(m[i + 1])));
      App.highlightNav(r.opts.nav || path);
      try { await r.handler(params, query); }
      catch (e) { console.error(e); App.renderPage(t("err.generic"), h("div.alert.err", App.icon("alert-triangle"), App.errMsg(e))); }
      window.scrollTo(0, 0);
      if (App.pendingReminder && App.updateCaseAlerts) setTimeout(() => App.updateCaseAlerts(true), 300);
      return;
    }
    App.go("#/dashboard");
  };
  window.addEventListener("hashchange", () => App.render());
  window.addEventListener("beforeunload", (e) => { if (App.state.dirty) { e.preventDefault(); e.returnValue = ""; } });

  /** نمایشکردنی لاپەڕە لە ناوچەی سەرەکی */
  App.renderPage = function (title, ...content) {
    const main = document.getElementById("content");
    if (!main) return;
    App.clear(main);
    document.getElementById("page-title").textContent = title || "";
    document.title = (title ? title + " · " : "") + App.loc(App.state.settings, "lab_name");
    append(main, content);
    document.body.classList.remove("nav-open");
  };
  App.pageHead = (title, iconName, actions, sub) => h("div.page-head", h("div", h("h1", iconName ? App.icon(iconName, "lg") : null, title), sub ? h("div.muted.small", sub) : null), actions ? h("div.actions", actions) : null);
})();
