/* جۆرەکانی فەحس و دروستکەری خانەکان (Field builder) */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon, C = App.C;
  const FIELD_TYPES = ["text", "textarea", "number", "date", "select", "multiselect", "checkbox", "formula", "table"];
  const COL_TYPES = ["text", "number", "select", "date", "formula", "checkbox"];

  /* ---------- لیست ---------- */
  App.route("/test-types", async (p, q) => {
    const showDeleted = q.deleted === "1";
    const d = await App.get("/api/test-types", { include_deleted: showDeleted ? 1 : "" });
    const importInput = h("input", { type: "file", accept: ".json", class: "hidden", onchange: async (e) => {
      const fd = new FormData(); fd.append("file", e.target.files[0]);
      try { const r = await App.upload("/api/test-types/import", fd); App.toast(t("types.imported")); await App.refreshCatalog(); App.go("#/test-types/" + r.id); }
      catch (ex) { App.toast(App.errMsg(ex), "err"); }
    } });
    const rowsEl = d.items.map((ty) => h("tr" + (ty.deleted_at ? ".fb-inactive" : ""),
      h("td", h("div.row", h("span.type-dot", { style: { "--c": ty.color, width: "14px", height: "14px" } }), h("div", h("b", App.loc(ty)), h("div.small.faint.ltr", ty.code + (ty.standard ? " · " + ty.standard : ""))))),
      h("td.small", ty.category || "—"),
      h("td.num", ty.fields_count), h("td.num", ty.reports_count),
      h("td", ty.deleted_at ? h("span.badge.fail", t("tags.deleted")) : App.switchEl(!!ty.active, async () => { await App.post(`/api/test-types/${ty.id}/toggle`); await App.refreshCatalog(); App.toast(t("common.saved")); })),
      h("td.actions-cell", ty.deleted_at
        ? h("button.btn.sm", { onclick: async () => { await App.post(`/api/test-types/${ty.id}/restore`); await App.refreshCatalog(); App.render(); } }, icon("archive-restore", "sm"), t("trash.restore"))
        : [h("a.btn.sm", { href: "#/test-types/" + ty.id }, icon("pencil", "sm"), t("common.edit")),
          App.dropdown(h("button.btn.sm.ghost.icon-only", icon("menu", "sm")), [
            { label: t("types.duplicate"), icon: "copy", onClick: async () => { const r = await App.post(`/api/test-types/${ty.id}/duplicate`); await App.refreshCatalog(); App.go("#/test-types/" + r.id); } },
            { label: t("types.export_json"), icon: "download", onClick: () => App.download(`/api/test-types/${ty.id}/export`) },
            { label: t("import.template") + " (1)", icon: "file-spreadsheet", onClick: () => App.download(`/api/test-types/${ty.id}/template.xlsx?lang=${App.state.lang}&mode=single`) },
            { label: t("import.template_bulk"), icon: "file-spreadsheet", onClick: () => App.download(`/api/test-types/${ty.id}/template.xlsx?lang=${App.state.lang}&mode=bulk`) },
            "-",
            { label: t("common.delete"), icon: "trash-2", danger: true, onClick: async () => {
              if (!(await App.confirm({ message: ty.reports_count ? t("types.confirm_delete_used", { n: ty.reports_count }) : t("types.confirm_delete"), danger: true }))) return;
              await App.del("/api/test-types/" + ty.id); await App.refreshCatalog(); App.toast(t("common.deleted")); App.render();
            } },
          ])])));
    App.renderPage(t("nav.test_types"),
      App.pageHead(t("nav.test_types"), "flask-conical", [
        h("label.check", h("input", { type: "checkbox", checked: showDeleted, onchange: (e) => App.go("#/test-types" + (e.target.checked ? "?deleted=1" : "")) }), t("types.show_deleted")),
        h("button.btn", { onclick: () => importInput.click() }, icon("upload"), t("types.import_json")), importInput,
        h("a.btn.primary", { href: "#/test-types/new" }, icon("plus"), t("types.new"))], t("types.sub")),
      h("div.card", d.items.length ? h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th", t("types.name")), h("th", t("types.category")), h("th", t("types.fields")), h("th", t("nav.reports")), h("th", t("common.active")), h("th"))), h("tbody", rowsEl)))
        : App.empty("flask-conical", t("types.none"), t("types.none_sub"))));
  }, { perm: "testtypes.manage" });

  /* ---------- دەستکاری / دروستکردن ---------- */
  App.route("/test-types/:id", async (p) => {
    const isNew = p.id === "new";
    const ty = isNew ? { code: "", name_ku: "", name_en: "", name_ar: "", category: "", standard: "", description: "", color: C.palette[0], active: 1, sort_order: 0, fields: [] }
      : JSON.parse(JSON.stringify((await App.get("/api/test-types/" + p.id)).item));
    ty.fields.forEach((f) => (f._uid = Math.random().toString(36).slice(2)));
    let openUid = null;
    const markDirty = () => (App.state.dirty = true);

    const inp = (obj, key, attrs) => h("input", Object.assign({ type: "text", value: obj[key] ?? "", oninput: (e) => { obj[key] = e.target.value; markDirty(); } }, attrs || {}));
    const colorPicker = () => h("div.row.wrap.gap-sm", C.palette.map((c) => h("button", { type: "button", title: c, onclick: () => { ty.color = c; colorInp.value = c; markDirty(); }, style: { width: "24px", height: "24px", borderRadius: "6px", border: "0", background: c, cursor: "pointer" } })), colorInp);
    const colorInp = h("input", { type: "color", value: ty.color || "#2563eb", oninput: (e) => { ty.color = e.target.value; markDirty(); } });

    const head = h("div.card", h("div.card-head", h("h3", icon("info", "sm"), t("types.basic"))), h("div.card-body", h("div.form-grid",
      App.field(t("types.code"), inp(ty, "code", { class: "ltr", maxlength: 20, placeholder: "CUBE", oninput: (e) => { e.target.value = e.target.value.toUpperCase().replace(/[^A-Z0-9_-]/g, ""); ty.code = e.target.value; markDirty(); } }), { cls: "w-third", req: true, hint: t("types.code_hint") }),
      App.field(t("types.category"), inp(ty, "category", { list: "cat-list", placeholder: "Concrete / Soil / Steel…" }), { cls: "w-third" }),
      App.field(t("types.standard"), inp(ty, "standard", { placeholder: "ASTM C39 / BS EN 12390" }), { cls: "w-third" }),
      App.field(t("lang.ku"), inp(ty, "name_ku", { dir: "rtl" }), { cls: "w-third", req: true }),
      App.field(t("lang.en"), inp(ty, "name_en", { dir: "ltr" }), { cls: "w-third" }),
      App.field(t("lang.ar"), inp(ty, "name_ar", { dir: "rtl" }), { cls: "w-third" }),
      App.field(t("types.color"), colorPicker(), { cls: "w-half" }),
      h("div.field.w-half", h("label.lbl", t("common.active")), App.switchEl(!!ty.active, (v) => { ty.active = v ? 1 : 0; markDirty(); }, t("types.active_hint"))),
      App.field(t("types.description"), h("textarea", { rows: 2, value: ty.description || "", oninput: (e) => { ty.description = e.target.value; markDirty(); } }), { cls: "w-full" }),
      h("datalist#cat-list", [...new Set(App.state.types.map((x) => x.category).filter(Boolean))].map((c) => h("option", { value: c }))))));

    const list = h("div");
    const keyify = (s) => (s || "").toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").replace(/^(\d)/, "f_$1").slice(0, 40);
    const uniqueKey = (base, arr, self) => { let k = base || "field", n = 1; while (arr.some((x) => x !== self && x.key === k)) k = (base || "field") + "_" + ++n; return k; };

    function renderList() {
      App.clear(list);
      if (!ty.fields.length) list.appendChild(App.empty("list-checks", t("types.no_fields"), t("types.no_fields_sub")));
      ty.fields.forEach((f, i) => list.appendChild(fieldItem(f, i)));
    }

    let dragFrom = null;
    function fieldItem(f, i) {
      const open = openUid === f._uid;
      const item = h("div.field-builder-item" + (open ? ".open" : "") + (f.active === 0 ? ".fb-inactive" : ""), { draggable: true });
      item.addEventListener("dragstart", (e) => { dragFrom = i; item.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; });
      item.addEventListener("dragend", () => item.classList.remove("dragging"));
      item.addEventListener("dragover", (e) => { e.preventDefault(); item.classList.add("drop-above"); });
      item.addEventListener("dragleave", () => item.classList.remove("drop-above"));
      item.addEventListener("drop", (e) => { e.preventDefault(); item.classList.remove("drop-above"); if (dragFrom == null || dragFrom === i) return; const [m] = ty.fields.splice(dragFrom, 1); ty.fields.splice(dragFrom < i ? i - 1 : i, 0, m); dragFrom = null; markDirty(); renderList(); });
      const move = (dir) => (e) => { e.stopPropagation(); const j = i + dir; if (j < 0 || j >= ty.fields.length) return; [ty.fields[i], ty.fields[j]] = [ty.fields[j], ty.fields[i]]; markDirty(); renderList(); };
      const sp = C.specText(f);
      item.appendChild(h("div.fb-head", { onclick: (e) => { if (e.target.closest("button")) return; openUid = open ? null : f._uid; renderList(); } },
        h("span.grip", icon("grip-vertical", "sm")),
        h("span.num.faint.small", i + 1),
        h("b.grow.ellipsis", App.lbl(f) || h("span.faint", t("types.untitled")), f.required ? h("span.req", " *") : null),
        sp ? h("span.spec-tag", sp) : null,
        f.unit ? h("span.faint.small", f.unit) : null,
        h("span.fb-type", t("ftype." + f.type)),
        h("code.ltr", f.key),
        h("button.btn.ghost.sm.icon-only", { type: "button", title: t("common.up"), onclick: move(-1) }, icon("chevron-up", "sm")),
        h("button.btn.ghost.sm.icon-only", { type: "button", title: t("common.down"), onclick: move(1) }, icon("chevron-down", "sm")),
        h("button.btn.ghost.sm.icon-only", { type: "button", title: t("types.duplicate_field"), onclick: (e) => { e.stopPropagation(); const c = JSON.parse(JSON.stringify(f)); delete c.id; c._uid = Math.random().toString(36).slice(2); c.key = uniqueKey(f.key, ty.fields); ty.fields.splice(i + 1, 0, c); openUid = c._uid; markDirty(); renderList(); } }, icon("copy", "sm")),
        h("button.btn.ghost.sm.icon-only", { type: "button", title: t("common.delete"), onclick: async (e) => { e.stopPropagation(); if (!(await App.confirm({ message: t("types.confirm_delete_field", { name: App.lbl(f) || f.key }), danger: true }))) return; ty.fields.splice(i, 1); markDirty(); renderList(); } }, icon("trash-2", "sm"))));
      if (open) item.appendChild(fieldEditor(f));
      return item;
    }

    function fieldEditor(f) {
      const body = h("div.fb-body");
      const set = (k) => (e) => { f[k] = e.target.type === "checkbox" ? e.target.checked : e.target.value; markDirty(); };
      const refreshHead = App.debounce(() => renderList(), 600);
      const label = (l) => h("input", { type: "text", value: f["label_" + l] || "", dir: l === "en" ? "ltr" : "rtl", oninput: (e) => {
        f["label_" + l] = e.target.value; markDirty();
        if (!f.id && l === "en" && !f._keyTouched) { f.key = uniqueKey(keyify(e.target.value), ty.fields, f); keyInp.value = f.key; }
        refreshHead();
      } });
      const keyInp = h("input", { type: "text", class: "ltr mono", value: f.key, disabled: !!f.id, oninput: (e) => { f._keyTouched = true; e.target.value = e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, ""); f.key = e.target.value; markDirty(); } });
      const typeSel = App.select(FIELD_TYPES.map((x) => ({ value: x, label: t("ftype." + x) })), f.type, { onchange: (e) => {
        f.type = e.target.value;
        if (f.type === "table" && (!f.options || !f.options.columns)) f.options = { rows: 3, show_avg: true, columns: [{ key: "value", label_ku: "بەها", label_en: "Value", label_ar: "القيمة", type: "number" }] };
        if ((f.type === "select" || f.type === "multiselect") && !Array.isArray(f.options)) f.options = [];
        if (f.type === "table" || f.type === "textarea") f.width = "full";
        markDirty(); renderList();
      } });
      const widthSel = App.select([["third", t("types.w_third")], ["half", t("types.w_half")], ["full", t("types.w_full")]].map(([v, l]) => ({ value: v, label: l })), f.width || "half", { onchange: set("width") });
      body.appendChild(h("div.form-grid", { style: { marginTop: "12px" } },
        App.field(t("lang.ku"), label("ku"), { cls: "w-third", req: true }), App.field(t("lang.en"), label("en"), { cls: "w-third" }), App.field(t("lang.ar"), label("ar"), { cls: "w-third" }),
        App.field(t("types.field_type"), typeSel, { cls: "w-third" }),
        App.field(t("types.key"), keyInp, { cls: "w-third", hint: f.id ? t("types.key_locked") : t("types.key_hint") }),
        App.field(t("types.width"), widthSel, { cls: "w-third" }),
        f.type !== "table" && f.type !== "checkbox" ? App.field(t("print.unit"), h("input", { type: "text", value: f.unit || "", placeholder: "MPa, kN, mm, %, °C…", oninput: (e) => { f.unit = e.target.value; markDirty(); refreshHead(); } }), { cls: "w-third" }) : null,
        App.field(t("types.section"), h("input", { type: "text", value: f.section || "", placeholder: t("types.section_ph"), oninput: set("section") }), { cls: "w-third" }),
        h("div.field.w-third", h("label.lbl", " "), h("div.row", { style: { height: "38px", gap: "18px" } },
          f.type !== "formula" ? h("label.check", h("input", { type: "checkbox", checked: !!f.required, onchange: (e) => { f.required = e.target.checked ? 1 : 0; markDirty(); refreshHead(); } }), t("types.required")) : null,
          h("label.check", h("input", { type: "checkbox", checked: f.active !== 0, onchange: (e) => { f.active = e.target.checked ? 1 : 0; markDirty(); refreshHead(); } }), t("common.active")))),
        typeSpecific(f),
        App.field(t("types.help"), h("input", { type: "text", value: f.help || "", placeholder: t("types.help_ph"), oninput: set("help") }), { cls: "w-full" })));
      return body;
    }

    function numInp(o, k, ph) {
      return h("input", { type: "text", inputmode: "decimal", class: "num", value: o[k] ?? "", placeholder: ph || "", oninput: (e) => { const v = e.target.value.trim(); o[k] = v === "" ? null : Number(v); markDirty(); } });
    }

    /** سنوور: ژمارەیەکی جێگیر یان ستانداردێک لە لاپەڕەی ستانداردەکان */
    function specInput(o, side) {
      const refKey = "spec_" + side + "_ref";
      const num = numInp(o, "spec_" + side, side === "min" ? "≥" : "≤");
      const sync = () => { num.disabled = !!o[refKey]; if (o[refKey]) num.value = App.state.critValues[o[refKey]] ?? ""; };
      const sel = App.select([{ value: "", label: t("types.fixed_number") }].concat((App.state.criteria || []).map((c) => ({ value: c.key, label: "📏 " + App.loc(c, "label") + " (" + c.value + " " + (c.unit || "") + ")" }))),
        o[refKey] || "", { onchange: (e) => { o[refKey] = e.target.value || null; sync(); markDirty(); } });
      sync();
      return h("div.stack.gap-sm", num, sel);
    }

    function formulaBox(target, names, tableNames) {
      const status = h("div.hint");
      const inpF = h("input", { type: "text", class: "ltr mono", value: target.formula || "", placeholder: "load * 1000 / (length * width)" });
      const check = (user) => {
        const v = inpF.value.trim();
        target.formula = v;
        if (user === true) markDirty();
        if (!v) { status.textContent = ""; return; }
        const err = Formula.validate(v, names.concat(tableNames || [], Object.keys(App.state.critValues || {})));
        status.className = "hint " + (err ? "spec-bad" : "spec-ok");
        status.textContent = err ? "✗ " + err : "✓ " + t("types.formula_ok");
      };
      inpF.addEventListener("input", () => check(true));
      check();
      const insert = (s) => { const p = inpF.selectionStart ?? inpF.value.length; inpF.value = inpF.value.slice(0, p) + s + inpF.value.slice(inpF.selectionEnd ?? p); inpF.focus(); check(true); };
      return h("div.stack.gap-sm", inpF, status,
        h("div.small.muted", t("types.formula_vars") + ":"),
        h("div.chips", names.map((n) => h("button.var-chip", { type: "button", onclick: () => insert(n) }, n)),
          (tableNames || []).map((n) => h("button.var-chip", { type: "button", onclick: () => insert(n) }, n))),
        (App.state.criteria || []).length ? [h("div.small.muted", t("types.formula_criteria") + ":"),
          h("div.chips", App.state.criteria.map((c) => h("button.var-chip", { type: "button", title: App.loc(c, "label") + " = " + c.value, onclick: () => insert(c.key) }, c.key)))] : null,
        h("div.small.muted", t("types.formula_funcs") + ":"),
        h("div.chips", ["avg()", "sum()", "min()", "max()", "count()", "stdev()", "round(x, 2)", "sqrt()", "abs()", "if(c, a, b)", "avgif(t.col, t.group, g)", "countif(t.col, t.group, g)", "^"].map((n) => h("button.var-chip", { type: "button", onclick: () => insert(n.replace("x, 2", ", 2").replace("c, a, b", "").replace("t.col, t.group, g", "")) }, n))));
    }

    function typeSpecific(f) {
      const others = ty.fields.filter((x) => x !== f && x.type !== "table").map((x) => x.key).filter(Boolean);
      const tableRefs = ty.fields.filter((x) => x.type === "table").flatMap((x) => ((x.options || {}).columns || []).map((c) => x.key + "." + c.key));
      if (f.type === "number" || f.type === "formula") {
        return [
          f.type === "formula" ? h("div.field.w-full", h("label.lbl", t("types.formula"), h("span.req", "*")), formulaBox(f, others, tableRefs)) : null,
          f.type === "number" ? App.field(t("types.min"), numInp(f, "min_value"), { cls: "w-third", hint: t("types.min_hint") }) : null,
          f.type === "number" ? App.field(t("types.max"), numInp(f, "max_value"), { cls: "w-third" }) : null,
          App.field(t("types.decimals"), numInp(f, "decimals", "2"), { cls: "w-third" }),
          h("div.field.w-full", h("div.alert.info", icon("shield-check"), h("div.grow", h("b", t("types.spec_title")), h("div.small", t("types.spec_hint")),
            h("div.row.mt", { style: { marginTop: "8px" } }, h("div.grow", h("label.lbl", t("types.spec_min")), specInput(f, "min")), h("div.grow", h("label.lbl", t("types.spec_max")), specInput(f, "max")))))),
          f.type === "number" ? App.field(t("types.default"), h("input", { type: "text", value: f.default_value ?? "", oninput: (e) => { f.default_value = e.target.value; markDirty(); } }), { cls: "w-third" }) : null,
        ];
      }
      if (f.type === "select" || f.type === "multiselect") {
        return [App.field(t("types.options"), h("textarea", { rows: 5, value: (Array.isArray(f.options) ? f.options : []).join("\n"), oninput: (e) => { f.options = e.target.value.split("\n").map((x) => x.trim()).filter(Boolean); markDirty(); } }), { cls: "w-half", hint: t("types.options_hint") }),
          f.type === "select" ? App.field(t("types.default"), h("input", { type: "text", value: f.default_value ?? "", oninput: (e) => { f.default_value = e.target.value; markDirty(); } }), { cls: "w-half" }) : null];
      }
      if (f.type === "text" || f.type === "date" || f.type === "textarea" || f.type === "checkbox") {
        return App.field(t("types.default"), f.type === "checkbox" ? App.select([{ value: "", label: t("common.no") }, { value: "1", label: t("common.yes") }], f.default_value, { onchange: (e) => { f.default_value = e.target.value; markDirty(); } })
          : f.type === "date" ? App.dateInput(f.default_value ?? "", (v) => { f.default_value = v; markDirty(); })
            : h("input", { type: "text", value: f.default_value ?? "", oninput: (e) => { f.default_value = e.target.value; markDirty(); } }), { cls: "w-third" });
      }
      if (f.type === "table") return h("div.field.w-full", tableColumnsEditor(f, others, tableRefs.filter((r) => !r.startsWith(f.key + "."))));
      return null;
    }

    function tableColumnsEditor(f, topNames, otherTableRefs) {
      f.options = f.options || { rows: 3, show_avg: true, columns: [] };
      const cols = f.options.columns;
      const box = h("div");
      const render = () => {
        App.clear(box);
        const colNames = cols.map((c) => c.key).filter(Boolean);
        App.add(box, 
          h("div.row.wrap.mb", h("b.grow", t("types.columns")),
            h("label.row.gap-sm.small", t("types.default_rows"), h("input", { type: "text", inputmode: "numeric", class: "num", value: f.options.rows ?? 3, style: { width: "80px" }, oninput: (e) => { f.options.rows = Math.max(0, Math.min(200, Number(e.target.value) || 0)); markDirty(); } })),
            h("label.check.small", h("input", { type: "checkbox", checked: f.options.show_avg !== false, onchange: (e) => { f.options.show_avg = e.target.checked; markDirty(); } }), t("types.show_avg")),
            h("label.row.gap-sm.small", { title: t("types.auto_rows_hint") }, t("types.auto_rows"),
              App.select([{ value: "", label: "—" }].concat((otherTableRefs || []).map((r) => ({ value: r, label: r }))), f.options.auto_rows_from || "",
                { style: { width: "auto" }, onchange: (e) => { f.options.auto_rows_from = e.target.value || undefined; markDirty(); } }))),
          h("div.table-wrap", h("table.tbl.compact.data-table",
            h("thead", h("tr", h("th", "#"), h("th", t("lang.ku")), h("th", t("lang.en")), h("th", t("lang.ar")), h("th", t("types.key")), h("th", t("types.field_type")), h("th", t("print.unit")), h("th", t("types.decimals")), h("th", t("types.spec_short")), h("th"))),
            h("tbody", cols.map((c, i) => {
              const tr = h("tr",
                h("td.rn", i + 1),
                ["ku", "en", "ar"].map((l) => h("td", h("input", { type: "text", value: c["label_" + l] || "", dir: l === "en" ? "ltr" : "rtl", oninput: (e) => { c["label_" + l] = e.target.value; if (l === "en" && !c._keyTouched && !c._saved) { c.key = uniqueKey(keyify(e.target.value) || "col", cols, c); tr.querySelector(".mono").value = c.key; } markDirty(); } }))),
                h("td", h("input", { type: "text", class: "ltr mono", value: c.key || "", style: { minWidth: "90px" }, oninput: (e) => { c._keyTouched = true; e.target.value = e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, ""); c.key = e.target.value; markDirty(); } })),
                h("td", App.select(COL_TYPES.map((x) => ({ value: x, label: t("ftype." + x) })), c.type || "text", { onchange: (e) => { c.type = e.target.value; markDirty(); render(); } })),
                h("td", h("input", { type: "text", value: c.unit || "", style: { minWidth: "60px", width: "70px" }, oninput: (e) => { c.unit = e.target.value; markDirty(); } })),
                h("td", h("input", { type: "text", inputmode: "numeric", class: "num", value: c.decimals ?? "", style: { width: "64px", minWidth: "56px" }, oninput: (e) => { c.decimals = e.target.value === "" ? null : Number(e.target.value); markDirty(); } })),
                h("td", h("div.row.gap-sm", numInp(c, "spec_min", "min"), numInp(c, "spec_max", "max"))),
                h("td", h("div.row.gap-sm",
                  h("button.btn.ghost.sm.icon-only", { type: "button", onclick: () => { if (i > 0) { [cols[i - 1], cols[i]] = [cols[i], cols[i - 1]]; markDirty(); render(); } } }, icon("chevron-up", "sm")),
                  h("button.btn.ghost.sm.icon-only", { type: "button", onclick: () => { cols.splice(i, 1); markDirty(); render(); } }, icon("x", "sm")))));
              const extra = [];
              if (c.type === "formula") extra.push(h("tr", h("td"), h("td", { colspan: 9 }, h("div.small.muted", t("types.formula") + " — " + t("types.col_formula_hint")), formulaBox(c, colNames.filter((k) => k !== c.key).concat(topNames), otherTableRefs))));
              if (c.type === "select") extra.push(h("tr", h("td"), h("td", { colspan: 9 }, h("input", { type: "text", placeholder: t("types.col_options_ph"), value: (c.options || []).join(", "), oninput: (e) => { c.options = e.target.value.split(",").map((x) => x.trim()).filter(Boolean); markDirty(); } }))));
              return [tr, ...extra];
            })))),
          h("button.btn.sm.mt", { type: "button", style: { marginTop: "8px" }, onclick: () => { cols.push({ key: uniqueKey("col", cols), type: "number" }); markDirty(); render(); } }, icon("plus", "sm"), t("types.add_column")));
      };
      cols.forEach((c) => (c._saved = !!f.id));
      render();
      return h("div.card", { style: { padding: "12px", background: "var(--surface-2)", boxShadow: "none" } }, box);
    }

    const addField = (type) => {
      const f = { _uid: Math.random().toString(36).slice(2), key: uniqueKey("field_" + (ty.fields.length + 1), ty.fields), type, label_ku: "", label_en: "", label_ar: "", required: 0, active: 1, width: type === "table" || type === "textarea" ? "full" : "half" };
      if (type === "select" || type === "multiselect") f.options = [];
      if (type === "table") f.options = { rows: 3, show_avg: true, columns: [{ key: "value", label_ku: "بەها", label_en: "Value", label_ar: "القيمة", type: "number" }] };
      ty.fields.push(f);
      openUid = f._uid;
      markDirty();
      renderList();
      setTimeout(() => { const el = list.lastChild; el && el.scrollIntoView({ behavior: "smooth", block: "center" }); const i = el && el.querySelector("input"); i && i.focus(); }, 50);
    };
    const addMenu = App.dropdown(h("button.btn.primary", { type: "button" }, icon("plus"), t("types.add_field"), icon("chevron-down", "sm")),
      FIELD_TYPES.map((x) => ({ label: h("span", h("b", t("ftype." + x)), h("div.small.muted", t("ftype." + x + "_desc"))), onClick: () => addField(x) })));

    const preview = () => {
      const data = {};
      const flds = ty.fields.filter((f) => f.active !== 0);
      App.modal({ title: t("types.preview") + " — " + (App.loc(ty) || ty.code), size: "xl", body: h("div", h("div.alert.info.mb", icon("info"), t("types.preview_hint")), C.dynamicForm(flds, data, () => {})) });
    };

    async function save() {
      const payload = JSON.parse(JSON.stringify(ty, (k, v) => (k.startsWith("_") ? undefined : v)));
      try {
        const r = isNew ? await App.post("/api/test-types", payload) : await App.put("/api/test-types/" + ty.id, payload);
        App.state.dirty = false;
        await App.refreshCatalog();
        App.toast(t("common.saved"));
        if (isNew) App.go("#/test-types/" + r.id); else App.render();
      } catch (e) {
        const code = (e.data && e.data.error) || "";
        const [kind, key, ...rest] = code.split(":");
        let msg = App.I18N["err." + kind] ? t("err." + kind) : App.errMsg(e);
        if (key) {
          const f = ty.fields.find((x) => x.key === key.split(".")[0]);
          msg += " — " + (f ? App.lbl(f) || key : key) + (rest.length ? ": " + rest.join(":") : "");
          if (f) { openUid = f._uid; renderList(); }
        }
        App.toast(msg, "err");
      }
    }

    renderList();
    App.renderPage(isNew ? t("types.new") : App.loc(ty),
      App.pageHead(isNew ? t("types.new") : t("types.edit") + ": " + App.loc(ty), "flask-conical",
        [h("a.btn.ghost", { href: "#/test-types" }, t("common.back")), h("button.btn", { onclick: preview }, icon("eye"), t("types.preview")),
          !isNew ? h("button.btn", { onclick: () => App.download(`/api/test-types/${ty.id}/template.xlsx?lang=${App.state.lang}&mode=single`) }, icon("file-spreadsheet"), t("import.template")) : null,
          h("button.btn.primary", { onclick: save }, icon("save"), t("common.save"))]),
      !isNew && ty.fields.length ? h("div.alert.info.mb", icon("info"), t("types.edit_safe_hint")) : null,
      head,
      h("div.card", h("div.card-head", h("h3", icon("list-checks", "sm"), t("types.fields"), h("span.badge.outline", ty.fields.length)), h("div.actions", addMenu)),
        h("div.card-body", list)),
      h("div.sticky-foot", h("button.btn.primary", { onclick: save }, icon("save"), t("common.save")), h("button.btn", { onclick: preview }, icon("eye"), t("types.preview")), h("span.grow")));
    App.state.dirty = false;
  }, { perm: "testtypes.manage", nav: "/test-types" });
})();
