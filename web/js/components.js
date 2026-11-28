/* ==========================================================================
   پێکهاتە هاوبەشەکان — Field renderers, tag picker, dropzone, ...
   ========================================================================== */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;
  const C = (App.C = {});

  const specText = (f) => {
    if (f.spec_min != null && f.spec_max != null) return f.spec_min + " – " + f.spec_max;
    if (f.spec_min != null) return "≥ " + f.spec_min;
    if (f.spec_max != null) return "≤ " + f.spec_max;
    return null;
  };
  C.specText = specText;
  /** تێکڕا تەنها بۆ ستوونی ژمارەیی کە یەکەی هەیە یان هاوکێشەیە (نەک ژمارەی کیوب/گروپ) */
  C.avgable = (c) => (c.type === "number" && !!c.unit) || c.type === "formula";

  /**
   * فۆرمی خانەکانی جۆری فەحس.
   * fields: پێناسەی خانەکان ، data: ئۆبجێکتی بەهاکان (ڕاستەوخۆ دەگۆڕدرێت)
   * onChange(): دوای هەر گۆڕانکارییەک
   */
  C.dynamicForm = function (fields, data, onChange, errors, consts) {
    errors = errors || {};
    const grid = h("div.form-grid");
    const refreshers = [];
    const recompute = () => { Formula.compute(fields, data, consts); refreshers.forEach((r) => r()); onChange && onChange(); };
    let section = null;
    for (const f of fields) {
      if (f.section && f.section !== section) { section = f.section; grid.appendChild(h("div.form-section-title", f.section)); }
      if (data[f.key] === undefined && f.default_value != null && f.default_value !== "") {
        data[f.key] = f.type === "number" ? Formula.num(f.default_value) : f.type === "checkbox" ? ["1", "true"].includes(String(f.default_value)) : f.default_value;
      }
      const w = f.width === "full" || f.type === "table" ? "w-full" : f.width === "third" ? "w-third" : "w-half";
      grid.appendChild(C.fieldInput(f, data, recompute, refreshers, errors[f.key], w));
    }
    Formula.compute(fields, data, consts);
    refreshers.forEach((r) => r());
    return grid;
  };

  C.fieldLabel = function (f) {
    const sp = specText(f);
    return h("label.lbl", App.lbl(f), f.required ? h("span.req", "*") : null, f.unit ? h("span.unit", " (" + f.unit + ")") : null,
      sp ? h("span.spec-tag", { style: { marginInlineStart: "6px" }, title: t("field.spec") }, sp) : null);
  };

  C.fieldInput = function (f, data, recompute, refreshers, error, wcls) {
    const wrap = h("div.field." + wcls + (error ? ".invalid" : ""));
    wrap.dataset.key = f.key;
    wrap.appendChild(C.fieldLabel(f));
    const set = (v) => { data[f.key] = v; wrap.classList.remove("invalid"); const e = wrap.querySelector(".err"); e && e.remove(); recompute(); };
    let el;
    const updateSpec = () => {
      const ok = Formula.specCheck(f, data[f.key]);
      wrap.classList.toggle("out-spec", ok === false);
      wrap.classList.toggle("in-spec", ok === true);
    };
    switch (f.type) {
      case "textarea":
        el = h("textarea", { value: data[f.key] ?? "", rows: 3, oninput: (e) => set(e.target.value) });
        break;
      case "number": {
        const inp = h("input", { type: "text", inputmode: "decimal", class: "num", value: data[f.key] ?? "", placeholder: f.min_value != null || f.max_value != null ? (f.min_value ?? "") + " … " + (f.max_value ?? "") : "",
          oninput: (e) => { const v = e.target.value.trim(); set(v === "" ? null : (isNaN(Number(v.replace(/,/g, ""))) ? v : Number(v.replace(/,/g, "")))); updateSpec(); } });
        el = f.unit ? h("div.input-group", inp, h("span.addon", f.unit)) : inp;
        refreshers.push(updateSpec);
        break;
      }
      case "date":
        el = App.dateInput(data[f.key] ?? "", (v) => set(v || null));
        break;
      case "select":
        el = App.select([{ value: "", label: "—" }].concat((f.options || []).map((o) => ({ value: o, label: o }))), data[f.key], { onchange: (e) => set(e.target.value || null) });
        if (data[f.key] && !(f.options || []).includes(data[f.key])) el.appendChild(h("option", { value: data[f.key], selected: true }, data[f.key]));
        break;
      case "multiselect": {
        const cur = new Set(Array.isArray(data[f.key]) ? data[f.key] : []);
        el = h("div.chips", (f.options || []).map((o) => {
          const chip = h("button.tag-chip.selectable" + (cur.has(o) ? ".on" : ""), { type: "button", style: { "--c": "var(--accent)" } }, o);
          chip.onclick = () => { cur.has(o) ? cur.delete(o) : cur.add(o); chip.classList.toggle("on"); set([...cur]); };
          return chip;
        }));
        break;
      }
      case "checkbox":
        el = h("div", { style: { height: "38px", display: "flex", alignItems: "center" } }, App.switchEl(!!data[f.key], (v) => set(v), t("common.yes")));
        break;
      case "formula": {
        const val = h("span.num");
        const ok = h("span");
        el = h("div.formula-out", h("span.row.gap-sm", icon("sigma", "sm"), val, f.unit ? h("span.faint.small", f.unit) : null, ok), h("span.f.ellipsis", { title: f.formula }, "= " + f.formula));
        refreshers.push(() => {
          val.textContent = App.fmtNum(data[f.key], f.decimals);
          const s = Formula.specCheck(f, data[f.key]);
          App.clear(ok);
          if (s != null) ok.appendChild(icon(s ? "circle-check" : "circle-x", "sm " + (s ? "spec-ok" : "spec-bad")));
        });
        break;
      }
      case "table":
        if (f.options && f.options.auto_rows_from) {
          el = h("div");
          refreshers.push(() => App.clear(el).appendChild(Array.isArray(data[f.key]) && data[f.key].length ? C.displayTable(f, data[f.key])
            : h("div.hint", t("form.auto_table_empty"))));
        } else el = C.tableEditor(f, data, recompute, refreshers);
        break;
      default: {
        // خانەی ژمارەیی وەک «ژمارەی ڕاپۆرتی تاقیگە»، «ژمارەی نووسراو»، «Cube ID» ← ژمارەی ئینگلیزی و چەپ-بۆ-ڕاست
        const ident = C.isIdentKey(f.key);
        el = h("input", Object.assign({ type: "text", value: data[f.key] ?? "", oninput: (e) => set(e.target.value) }, ident ? { class: "ltr", dir: "ltr" } : {}));
      }
    }
    wrap.appendChild(el);
    if (f.help) wrap.appendChild(h("div.hint", f.help));
    if (error) wrap.appendChild(h("div.err", t("valid." + error)));
    return wrap;
  };

  /** خشتەی ڕیزەکان (بۆ نموونە کیوبەکان، بێژنگەکان) */
  C.tableEditor = function (f, data, recompute, refreshers) {
    const opts = f.options || {};
    const cols = opts.columns || [];
    if (!Array.isArray(data[f.key])) data[f.key] = [];
    const rowsArr = data[f.key];
    while (rowsArr.length < (opts.rows || 0)) rowsArr.push({});
    const tbody = h("tbody");
    const tfoot = h("tfoot");
    const calcCells = [];
    const numCols = cols.filter((c) => c.type === "number" || c.type === "formula");
    const renderFoot = () => {
      App.clear(tfoot);
      if (!numCols.length || opts.show_avg === false) return;
      const tr = h("tr", h("td.rn", "x̄"));
      for (const c of cols) {
        if (C.avgable(c)) {
          const v = rowsArr.map((r) => Formula.num(r[c.key])).filter((x) => x != null);
          tr.appendChild(h("td.calc.num", v.length ? App.fmtNum(v.reduce((s, x) => s + x, 0) / v.length, c.decimals ?? 2) : ""));
        } else tr.appendChild(h("td"));
      }
      tr.appendChild(h("td"));
      tfoot.appendChild(tr);
    };
    const renderRows = () => {
      App.clear(tbody);
      calcCells.length = 0;
      rowsArr.forEach((r, i) => {
        const tr = h("tr", h("td.rn", i + 1));
        for (const c of cols) {
          let cell;
          if (c.type === "formula") {
            cell = h("td.calc.num");
            calcCells.push(() => {
              cell.textContent = App.fmtNum(r[c.key], c.decimals);
              const s = Formula.specCheck(c, r[c.key]);
              cell.style.color = s === false ? "var(--bad)" : "";
            });
          } else if (c.type === "select") {
            cell = h("td", App.select([{ value: "", label: "—" }].concat((c.options || []).map((o) => ({ value: o, label: o }))), r[c.key], { onchange: (e) => { r[c.key] = e.target.value || null; recompute(); } }));
          } else if (c.type === "checkbox") {
            cell = h("td", { style: { textAlign: "center" } }, h("input", { type: "checkbox", checked: !!r[c.key], onchange: (e) => { r[c.key] = e.target.checked; recompute(); } }));
          } else if (c.type === "date") {
            cell = h("td", App.dateInput(r[c.key] ?? "", (v) => { r[c.key] = v || null; recompute(); }));
          } else {
            const isNum = c.type === "number";
            const isIdent = !isNum && C.isIdentKey(c.key);
            cell = h("td", h("input", { type: "text", inputmode: isNum ? "decimal" : "text", class: isNum ? "num" : isIdent ? "ltr" : "", value: r[c.key] ?? "",
              oninput: (e) => { const v = e.target.value.trim(); r[c.key] = v === "" ? null : isNum && !isNaN(Number(v.replace(/,/g, ""))) ? Number(v.replace(/,/g, "")) : v; recompute(); },
              onkeydown: (e) => {
                if (e.key === "Enter" || e.key === "ArrowDown" || e.key === "ArrowUp") {
                  e.preventDefault();
                  const idx = [...tr.parentNode.children].indexOf(tr);
                  const colIdx = [...tr.children].indexOf(cell);
                  let next = e.key === "ArrowUp" ? tr.parentNode.children[idx - 1] : tr.parentNode.children[idx + 1];
                  if (!next && e.key !== "ArrowUp") { rowsArr.push({}); renderRows(); recompute(); next = tbody.children[idx + 1]; }
                  const inp = next && next.children[colIdx] && next.children[colIdx].querySelector("input");
                  inp && inp.focus();
                }
              } }));
          }
          tr.appendChild(cell);
        }
        tr.appendChild(h("td", { style: { width: "36px" } }, h("button.btn.ghost.sm.icon-only", { type: "button", title: t("common.remove"), onclick: () => { rowsArr.splice(i, 1); renderRows(); recompute(); } }, icon("x", "sm"))));
        tbody.appendChild(tr);
      });
      calcCells.forEach((c) => c());
      renderFoot();
    };
    refreshers.push(() => { calcCells.forEach((c) => c()); renderFoot(); });
    renderRows();
    const head = h("tr", h("th.rn", "#"), cols.map((c) => h("th", App.lbl(c), c.unit ? h("span.faint", " (" + c.unit + ")") : null, c.type === "formula" ? h("span.faint", " ƒ") : null)), h("th"));
    return h("div.card", { style: { boxShadow: "none" } },
      h("div.table-wrap", h("table.tbl.data-table", h("thead", head), tbody, tfoot)),
      h("div", { style: { padding: "8px" } },
        h("button.btn.sm", { type: "button", onclick: () => { rowsArr.push({}); renderRows(); recompute(); const last = tbody.lastChild && tbody.lastChild.querySelector("input"); last && last.focus(); } }, icon("plus", "sm"), t("form.add_row"))));
  };

  /** ئایا ئەم کلیلە ژمارە/ناسنامەیە؟ (lab_report_no، letter_no، cube_id، sample_number، code...) */
  C.isIdentKey = (key) => /(^|_)(no|num|number|id|code)$/i.test(key || "");

  /** نمایشی بەهای خانەیەک بە شێوەی خوێندنەوە (لە پەڕەی بینینی ڕاپۆرت) */
  C.displayValue = function (f, v) {
    if (v == null || v === "" || (Array.isArray(v) && !v.length)) return h("span.faint", "—");
    if (f.type === "checkbox") return v ? h("span.row.gap-sm", icon("check", "sm spec-ok"), t("common.yes")) : t("common.no");
    if (f.type === "multiselect") return h("div.chips", v.map((x) => h("span.badge.outline", x)));
    if (f.type === "number" || f.type === "formula") {
      const s = Formula.specCheck(f, v);
      return h("span.row.gap-sm", h("b.num", App.fmtNum(v, f.decimals)), f.unit ? h("span.faint", f.unit) : null,
        s != null ? icon(s ? "circle-check" : "circle-x", "sm " + (s ? "spec-ok" : "spec-bad")) : null);
    }
    if (f.type === "textarea") return h("div", { style: { whiteSpace: "pre-wrap" } }, v);
    if (f.type === "date") return h("span.num", App.fmtDate(v));
    return String(v);
  };
  C.displayTable = function (f, rowsArr) {
    const cols = (f.options && f.options.columns) || [];
    rowsArr = Array.isArray(rowsArr) ? rowsArr : [];
    if (!rowsArr.length) return h("span.faint", "—");
    const avg = (c) => { const v = rowsArr.map((r) => Formula.num(r[c.key])).filter((x) => x != null); return v.length ? v.reduce((s, x) => s + x, 0) / v.length : null; };
    return h("div.table-wrap", h("table.tbl.compact",
      h("thead", h("tr", h("th", "#"), cols.map((c) => h("th", App.lbl(c), c.unit ? h("span.faint", " (" + c.unit + ")") : null)))),
      h("tbody", rowsArr.map((r, i) => h("tr", h("td.faint", i + 1), cols.map((c) => {
        const v = r[c.key];
        if (c.type === "number" || c.type === "formula") {
          const s = Formula.specCheck(c, v);
          return h("td.num", { style: { color: s === false ? "var(--bad)" : "" } }, App.fmtNum(v, c.decimals));
        }
        if (c.type === "checkbox") return h("td", v ? "✓" : "");
        if (c.type === "date") return h("td.num", v ? App.fmtDate(v) : "");
        return h("td", v ?? "");
      })))),
      (f.options || {}).show_avg !== false && cols.some((c) => c.type === "number" || c.type === "formula")
        ? h("tfoot", h("tr", h("td", "x̄"), cols.map((c) => h("td.num", C.avgable(c) ? App.fmtNum(avg(c), c.decimals ?? 2) : "")))) : null));
  };

  /** هەڵبژاردنی تاگ — selected: Set of ids */
  C.tagPicker = function (selected, onChange, opts) {
    opts = opts || {};
    const box = h("div.chips");
    const render = () => {
      App.clear(box);
      const visible = App.state.tags.filter((x) => (x.active && !x.deleted_at) || selected.has(x.id));
      if (!visible.length) box.appendChild(h("span.faint.small", t("tags.none")));
      for (const tag of visible) {
        const inactive = !tag.active || tag.deleted_at;
        const chip = h("button.tag-chip.selectable" + (selected.has(tag.id) ? ".on" : ""), { type: "button", style: { "--c": tag.color }, title: inactive ? t("tags.inactive_hint") : "" },
          h("span.dot"), App.loc(tag), inactive ? h("span.faint.small", " (" + (tag.deleted_at ? t("tags.deleted") : t("common.inactive")) + ")") : null);
        chip.onclick = () => { selected.has(tag.id) ? selected.delete(tag.id) : selected.add(tag.id); render(); onChange && onChange(selected); };
        box.appendChild(chip);
      }
      if (opts.allowCreate && App.can("tags.manage")) {
        box.appendChild(h("button.btn.sm.ghost", { type: "button", onclick: async () => {
          const name = await App.prompt({ title: t("tags.new"), label: t("tags.name") });
          if (!name) return;
          const r = await App.post("/api/tags", { ["name_" + App.state.lang]: name, color: C.palette[Math.floor(Math.random() * C.palette.length)] });
          await App.refreshCatalog();
          selected.add(r.id);
          render();
          onChange && onChange(selected);
        } }, icon("plus", "sm"), t("tags.new")));
      }
    };
    render();
    return box;
  };
  C.palette = ["#2563eb", "#0891b2", "#16a34a", "#65a30d", "#ca8a04", "#ea580c", "#dc2626", "#db2777", "#9333ea", "#4f46e5", "#475569", "#0f766e"];

  /** هەڵبژاردنی پڕۆژە لەگەڵ دروستکردنی خێرا */
  C.projectSelect = function (value, onChange) {
    const projects = App.state.projects.filter((p) => !p.deleted_at && (p.active || p.id === value));
    const sel = App.select([{ value: "", label: "— " + t("report.no_project") + " —" }].concat(projects.map((p) => ({ value: p.id, label: (p.code ? p.code + " · " : "") + p.name }))), value || "",
      { onchange: (e) => onChange(e.target.value ? Number(e.target.value) : null) });
    if (!App.can("projects.manage")) return sel;
    return h("div.row.gap-sm", sel, h("button.btn.icon-only", { type: "button", title: t("projects.new"), onclick: () => App.pages.projectModal(null, async (id) => {
      await App.refreshCatalog();
      const nw = C.projectSelect(id, onChange);
      sel.parentNode.replaceWith(nw);
      onChange(id);
    }) }, icon("plus")));
  };

  /**
   * لیستی هەڵبژاردن وەک تاگ: گەڕان + زیادکردنی ڕاستەوخۆ.
   * items: [{value, label, sub, color}] ، onCreate(text) → Promise<value>
   */
  C.combo = function ({ items, value, placeholder, onChange, onCreate, createLabel, disabled, emptyText, icon: ic }) {
    let cur = value ?? null;
    const wrap = h("div.combo" + (disabled ? ".disabled" : ""));
    const btn = h("button.combo-btn", { type: "button", disabled: !!disabled });
    let panel = null;
    const find = (v) => items.find((x) => String(x.value) === String(v));
    const renderBtn = () => {
      const it = cur != null ? find(cur) : null;
      App.add(App.clear(btn),
        ic ? icon(ic, "sm") : null,
        it ? h("span.tag-chip", { style: { "--c": it.color || "var(--accent)" } }, h("span.dot"), it.label, it.sub ? h("span.faint", " · " + it.sub) : null)
          : h("span.faint", placeholder || "—"),
        h("span.grow"),
        it && !disabled ? h("span.combo-clear", { title: t("common.remove"), onclick: (e) => { e.stopPropagation(); set(null); } }, icon("x", "sm")) : null,
        icon("chevron-down", "sm"));
    };
    const set = (v) => { cur = v; renderBtn(); close(); onChange && onChange(v); };
    const close = () => { if (panel) { panel.remove(); panel = null; document.removeEventListener("mousedown", outside); } };
    const outside = (e) => { if (!wrap.contains(e.target)) close(); };
    const open = () => {
      if (panel || disabled) return close();
      const q = h("input", { type: "search", placeholder: t("common.search") + "…" });
      const list = h("div.combo-list");
      let hi = 0, shown = [];
      const draw = () => {
        const s = q.value.trim().toLowerCase();
        shown = items.filter((x) => !s || (x.label + " " + (x.sub || "")).toLowerCase().includes(s));
        const exact = items.some((x) => x.label.trim().toLowerCase() === s);
        App.clear(list);
        shown.forEach((x, i) => list.appendChild(h("button.combo-opt" + (i === hi ? ".hi" : "") + (String(x.value) === String(cur) ? ".on" : ""),
          { type: "button", onmouseenter: () => { hi = i; mark(); }, onclick: () => set(x.value) },
          h("span.dot", { style: { background: x.color || "var(--accent)" } }), h("span.grow", x.label), x.sub ? h("span.small.faint", x.sub) : null)));
        if (onCreate && s && !exact) {
          list.appendChild(h("button.combo-opt.create" + (hi === shown.length ? ".hi" : ""), { type: "button", onclick: create },
            icon("plus", "sm"), h("span", (createLabel || t("common.add")) + ": "), h("b", q.value.trim())));
        }
        if (!list.children.length) list.appendChild(h("div.small.faint", { style: { padding: "10px" } }, emptyText || t("common.no_results")));
      };
      const mark = () => [...list.querySelectorAll(".combo-opt")].forEach((el, i) => el.classList.toggle("hi", i === hi));
      const create = async () => {
        const text = q.value.trim();
        if (!text) return;
        try {
          const v = await onCreate(text);
          if (v == null) return;
          // بەهای نوێ ڕاستەوخۆ دەخرێتە ناو لیستەکە ← یەکسەر دەردەکەوێت و هەڵدەبژێردرێت (بێ جێهێشتنی پەڕە)
          if (!find(v)) items.unshift({ value: v, label: text, color: "var(--accent)" });
          set(v);
        } catch (e) { App.toast(App.errMsg(e), "err"); }
      };
      q.addEventListener("input", () => { hi = 0; draw(); });
      q.addEventListener("keydown", (e) => {
        const n = list.querySelectorAll(".combo-opt").length;
        if (e.key === "ArrowDown") { e.preventDefault(); hi = Math.min(n - 1, hi + 1); mark(); }
        else if (e.key === "ArrowUp") { e.preventDefault(); hi = Math.max(0, hi - 1); mark(); }
        else if (e.key === "Enter") { e.preventDefault(); if (hi < shown.length) set(shown[hi].value); else create(); }
        else if (e.key === "Escape") { close(); btn.focus(); }
      });
      panel = h("div.combo-panel", q, list);
      wrap.appendChild(panel);
      draw();
      document.addEventListener("mousedown", outside);
      setTimeout(() => q.focus(), 0);
    };
    btn.onclick = open;
    renderBtn();
    wrap.appendChild(btn);
    wrap.setValue = (v) => { cur = v; renderBtn(); };
    return wrap;
  };

  C.partLabel = (p) => p ? p.name : "";

  /** پڕۆژە وەک تاگ (لیستی هەڵبژاردن + زیادکردنی ڕاستەوخۆ) */
  C.projectPicker = function (value, onChange) {
    const projects = App.state.projects.filter((p) => !p.deleted_at && (p.active || p.id === value));
    const canCreate = App.can("projects.manage") || App.can("reports.create");
    return C.combo({
      items: projects.map((p, i) => ({ value: p.id, label: p.name, sub: p.code || "", color: C.palette[p.id % C.palette.length] })),
      value, icon: "building-2", placeholder: t("form.pick_project"), createLabel: t("projects.new"),
      onChange,
      onCreate: canCreate ? async (name) => {
        const r = await App.post("/api/projects", { name, reuse_existing: true });
        await App.refreshCatalog();
        App.toast(t("form.project_added", { n: name }));
        return r.id;
      } : null,
    });
  };

  /** تاوەر / بەشی پڕۆژە */
  C.partPicker = function (projectId, value, onChange) {
    const proj = App.state.projects.find((p) => p.id === projectId);
    const parts = proj ? (proj.parts || []).filter((x) => x.active || x.id === value) : [];
    return C.combo({
      items: parts.map((x) => ({ value: x.id, label: x.name, sub: t("parts.kind_" + x.kind), color: x.kind === "tower" ? "#0891b2" : "#9333ea" })),
      value, icon: "layers", disabled: !proj,
      placeholder: proj ? t("form.pick_part") : t("form.pick_project_first"),
      createLabel: t("parts.new"), emptyText: t("parts.none"),
      onChange,
      onCreate: proj && (App.can("projects.manage") || App.can("reports.create")) ? async (name) => {
        const r = await App.post(`/api/projects/${proj.id}/parts`, { name, kind: "tower" });
        await App.refreshCatalog();
        return r.id;
      } : null,
    });
  };

  /* ---------- لینکی @ بۆ ڕاپۆرتەکان لە ناو تێبینی ---------- */
  const MENTION = /@([A-Za-z0-9\u0600-\u06FF][\w\-\/.\u0600-\u06FF]*[A-Za-z0-9\u0600-\u06FF]|[A-Za-z0-9])/g;
  App.openReportNo = async function (no) {
    try { const r = (await App.get("/api/reports/by-no", { no })).item; App.go("#/reports/" + r.id); }
    catch (e) { App.toast(t("mention.not_found", { no }), "err"); }
  };
  /** دەقی تێبینی ← دەق + لینک بۆ هەر @ژمارەی‌ڕاپۆرت */
  C.linkify = function (text, inline) {
    const box = h(inline ? "span" : "div", { style: { whiteSpace: "pre-wrap" } });
    const str = String(text || "");
    let last = 0, m;
    MENTION.lastIndex = 0;
    while ((m = MENTION.exec(str))) {
      if (m.index > last) box.appendChild(document.createTextNode(str.slice(last, m.index)));
      const no = m[1];
      box.appendChild(h("a.mention", { href: "#/goto?no=" + encodeURIComponent(no), title: t("mention.open"), onclick: (e) => { e.preventDefault(); e.stopPropagation(); App.openReportNo(no); } }, "@" + no));
      last = m.index + m[0].length;
    }
    if (last < str.length) box.appendChild(document.createTextNode(str.slice(last)));
    return box;
  };
  /** textarea بە پێشنیاری ژمارەی ڕاپۆرت کاتێک @ دەنووسرێت */
  C.mentionArea = function (ta) {
    const wrap = h("div.mention-wrap");
    ta.parentNode ? ta.replaceWith(wrap) : null;
    wrap.appendChild(ta);
    let pop = null, items = [], hi = 0, token = null, seq = 0;
    const close = () => { pop && pop.remove(); pop = null; token = null; };
    const insert = (no) => {
      if (!token) return;
      const v = ta.value;
      const before = v.slice(0, token.start) + "@" + no + " ";
      ta.value = before + v.slice(token.end);
      ta.selectionStart = ta.selectionEnd = before.length;
      ta.dispatchEvent(new Event("input", { bubbles: true }));
      close(); ta.focus();
    };
    const draw = () => {
      if (!items.length) return close();
      if (!pop) { pop = h("div.mention-pop"); wrap.appendChild(pop); }
      App.clear(pop);
      items.forEach((x, i) => pop.appendChild(h("button.combo-opt" + (i === hi ? ".hi" : ""), { type: "button", onmousedown: (e) => { e.preventDefault(); insert(x.report_no); } },
        h("span.type-dot", { style: { "--c": x.type_color } }), h("b.ltr", x.report_no), h("span.grow.small.muted.ellipsis", [x.element, x.project_name, x.test_date ? App.fmtDate(x.test_date) : ""].filter(Boolean).join(" · ")), App.resultBadge(x.result))));
    };
    const check = App.debounce(async () => {
      const pos = ta.selectionStart, v = ta.value.slice(0, pos);
      const m = /(^|\s)@([^\s@]*)$/.exec(v);
      if (!m) return close();
      token = { start: pos - m[2].length - 1, end: pos };
      const my = ++seq;
      try {
        const r = await App.get("/api/reports", { q: m[2], page_size: 8, sort: "created_at" });
        if (my !== seq) return;
        items = r.items; hi = 0; draw();
      } catch (e) { close(); }
    }, 200);
    ta.addEventListener("input", check);
    ta.addEventListener("click", check);
    ta.addEventListener("blur", () => setTimeout(close, 150));
    ta.addEventListener("keydown", (e) => {
      if (!pop) return;
      if (e.key === "ArrowDown") { e.preventDefault(); hi = Math.min(items.length - 1, hi + 1); draw(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); hi = Math.max(0, hi - 1); draw(); }
      else if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); insert(items[hi].report_no); }
      else if (e.key === "Escape") close();
    });
    return wrap;
  };

  const IMG = /\.(jpe?g|png|gif|webp|bmp)$/i;
  C.isImage = (name) => IMG.test(name || "");
  C.fileIcon = (name) => (/\.(xlsx?|csv)$/i.test(name) ? "file-spreadsheet" : C.isImage(name) ? "image" : /\.pdf$/i.test(name) ? "file-text" : "file");

  /** ناوچەی ڕاکێشان و دانانی فایل */
  C.dropzone = function ({ multiple = true, accept, title, sub, onFiles, iconName }) {
    const input = h("input", { type: "file", multiple, accept: accept || "", class: "hidden" });
    const dz = h("div.dropzone", { tabindex: 0, role: "button" }, icon(iconName || "upload"), h("div.dz-title", title || t("files.drop")), h("div.dz-sub", sub || t("files.drop_sub")), input);
    dz.onclick = () => input.click();
    dz.onkeydown = (e) => (e.key === "Enter" || e.key === " ") && input.click();
    input.onchange = () => { if (input.files.length) onFiles([...input.files]); input.value = ""; };
    dz.ondragover = (e) => { e.preventDefault(); dz.classList.add("over"); };
    dz.ondragleave = () => dz.classList.remove("over");
    dz.ondrop = (e) => { e.preventDefault(); dz.classList.remove("over"); if (e.dataTransfer.files.length) onFiles(multiple ? [...e.dataTransfer.files] : [e.dataTransfer.files[0]]); };
    return dz;
  };

  /** کارتی فایل (بۆ فایلی بارنەکراو یان هاوپێچی هەبوو) */
  C.fileCard = function ({ name, size, src, file, caption, onCaption, onRemove, onOpen, isSource }) {
    const thumb = h("div.thumb", { onclick: onOpen });
    if (C.isImage(name)) {
      const img = h("img", { alt: name, loading: "lazy" });
      if (file) { const u = URL.createObjectURL(file); img.src = u; img.onload = () => URL.revokeObjectURL(u); }
      else img.src = src;
      thumb.appendChild(img);
    } else thumb.appendChild(icon(C.fileIcon(name)));
    const meta = h("div.meta", h("div.name", { title: name }, name), h("div.faint", App.fmtSize(size)));
    if (onCaption) meta.appendChild(h("input", { type: "text", placeholder: t("files.caption"), value: caption || "", oninput: App.debounce((e) => onCaption(e.target.value), 400) }));
    else if (caption) meta.appendChild(h("div.small.muted", caption));
    return h("div.file-card", thumb, meta,
      isSource ? h("span.badge.final.src-badge", t("files.source")) : null,
      onRemove ? h("button.rm", { type: "button", title: t("common.remove"), onclick: onRemove }, icon("x", "sm")) : null);
  };

  /** دیاریکردنی ماوەی کات بە خێرایی */
  C.datePresets = function (onPick) {
    const d = (off) => { const x = new Date(); x.setDate(x.getDate() - off); return App.localStamp(x).slice(0, 10); };
    const y = new Date().getFullYear(), m = String(new Date().getMonth() + 1).padStart(2, "0");
    const presets = [
      ["date.today", App.today(), App.today()], ["date.7d", d(6), App.today()], ["date.30d", d(29), App.today()],
      ["date.month", `${y}-${m}-01`, App.today()], ["date.year", `${y}-01-01`, App.today()], ["date.all", "", ""],
    ];
    return h("div.chips", presets.map(([k, a, b]) => h("button.btn.sm", { type: "button", onclick: () => onPick(a, b) }, t(k))));
  };
})();
