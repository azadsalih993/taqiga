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
        el = h("input", { type: "date", value: data[f.key] ?? "", onchange: (e) => set(e.target.value || null) });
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
      default:
        el = h("input", { type: "text", value: data[f.key] ?? "", oninput: (e) => set(e.target.value) });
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
            cell = h("td", h("input", { type: "date", value: r[c.key] ?? "", onchange: (e) => { r[c.key] = e.target.value || null; recompute(); } }));
          } else {
            const isNum = c.type === "number";
            cell = h("td", h("input", { type: "text", inputmode: isNum ? "decimal" : "text", class: isNum ? "num" : "", value: r[c.key] ?? "",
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
    const d = (off) => { const x = new Date(); x.setDate(x.getDate() - off); return x.toISOString().slice(0, 10); };
    const y = new Date().getFullYear(), m = String(new Date().getMonth() + 1).padStart(2, "0");
    const presets = [
      ["date.today", App.today(), App.today()], ["date.7d", d(6), App.today()], ["date.30d", d(29), App.today()],
      ["date.month", `${y}-${m}-01`, App.today()], ["date.year", `${y}-01-01`, App.today()], ["date.all", "", ""],
    ];
    return h("div.chips", presets.map(([k, a, b]) => h("button.btn.sm", { type: "button", onclick: () => onPick(a, b) }, t(k))));
  };
})();
