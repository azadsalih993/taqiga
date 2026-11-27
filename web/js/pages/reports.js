/* لیستی ڕاپۆرتەکان — گەڕان، فلتەر، کرداری بە کۆمەڵ، هەناردە */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon, C = App.C;
  const FILTER_KEYS = ["q", "test_type_id", "project_id", "part_id", "status", "result", "tag_id", "tag_mode", "date_from", "date_to", "created_by", "has_attachments", "field", "fop", "fval", "sort", "dir", "page", "page_size"];

  App.route("/reports", (p, q) => listPage(q, false), { perm: "reports.view" });
  App.route("/trash", (p, q) => listPage(q, true), { perm: "reports.restore" });

  function listPage(query, trash) {
    const f = {};
    FILTER_KEYS.forEach((k) => query[k] != null && (f[k] = query[k]));
    const multi = (k) => new Set((f[k] || "").split(",").filter(Boolean));
    const sel = { test_type_id: multi("test_type_id"), project_id: multi("project_id"), part_id: multi("part_id"), status: multi("status"), result: multi("result"), tag_id: multi("tag_id") };
    const selectedIds = new Set();
    let lastData = null;
    let panelOpen = FILTER_KEYS.slice(1, 15).some((k) => f[k]);

    const tableBox = h("div");
    const countsBox = h("div.chips");
    const search = h("input", { type: "search", value: f.q || "", placeholder: t("reports.search_ph"), style: { paddingInlineStart: "36px" } });
    search.addEventListener("input", App.debounce(() => { f.q = search.value.trim(); f.page = 1; load(); }, 350));

    const sync = () => {
      for (const k in sel) f[k] = [...sel[k]].join(",");
      App.setQuery(f);
    };

    /* ---------- filter panel ---------- */
    const chipGroup = (key, items) => h("div.chips", items.map(([val, label, color]) => {
      const b = h("button.tag-chip.selectable" + (sel[key].has(String(val)) ? ".on" : ""), { type: "button", style: { "--c": color || "var(--accent)" } }, label);
      b.onclick = () => { const v = String(val); sel[key].has(v) ? sel[key].delete(v) : sel[key].add(v); b.classList.toggle("on"); f.page = 1; load(); };
      return b;
    }));
    const dFrom = h("input", { type: "date", value: f.date_from || "", onchange: (e) => { f.date_from = e.target.value; f.page = 1; load(); } });
    const dTo = h("input", { type: "date", value: f.date_to || "", onchange: (e) => { f.date_to = e.target.value; f.page = 1; load(); } });
    const fieldFilter = h("div.span-2");
    const renderFieldFilter = () => {
      App.clear(fieldFilter);
      if (sel.test_type_id.size !== 1) { fieldFilter.appendChild(h("div.small.faint", { style: { paddingTop: "26px" } }, t("reports.field_filter_hint"))); return; }
      const ty = App.typeById([...sel.test_type_id][0]);
      const flds = (ty && ty.fields || []).filter((x) => x.type !== "table");
      const fs = App.select([{ value: "", label: "—" }].concat(flds.map((x) => ({ value: x.key, label: App.lbl(x) }))), f.field, { onchange: (e) => { f.field = e.target.value; load(); } });
      const op = App.select([["eq", "="], ["gt", ">"], ["gte", "≥"], ["lt", "<"], ["lte", "≤"], ["contains", t("reports.contains")]].map(([v, l]) => ({ value: v, label: l })), f.fop || "eq", { onchange: (e) => { f.fop = e.target.value; load(); }, style: { maxWidth: "110px" } });
      const val = h("input", { type: "text", value: f.fval || "", oninput: App.debounce((e) => { f.fval = e.target.value; load(); }, 400) });
      fieldFilter.appendChild(h("div", h("label.lbl", t("reports.field_filter")), h("div.row.gap-sm", fs, op, val)));
    };
    const partsFilter = h("div.span-2");
    const renderPartsFilter = () => {
      App.clear(partsFilter);
      const projs = App.state.projects.filter((x) => sel.project_id.size ? sel.project_id.has(String(x.id)) : false);
      const parts = [].concat(...projs.map((x) => (x.parts || []).map((pp) => [pp.id, (projs.length > 1 ? x.name + " · " : "") + pp.name, pp.kind === "tower" ? "#0891b2" : "#9333ea"])));
      // تاوەری هەڵبژێردراو کە هی پڕۆژەی هەڵبژێردراو نییە لادەبرێت
      const valid = new Set(parts.map((x) => String(x[0])));
      [...sel.part_id].forEach((v) => { if (!valid.has(v)) sel.part_id.delete(v); });
      if (parts.length) partsFilter.appendChild(h("div", h("label.lbl", t("report.part")), chipGroup("part_id", parts)));
    };
    const users = h("div");
    if (App.can("users.manage")) {
      App.get("/api/users").then((r) => users.appendChild(App.field(t("reports.created_by"), App.select([{ value: "", label: t("common.all") }].concat(r.items.map((u) => ({ value: u.id, label: u.full_name || u.username }))), f.created_by, { onchange: (e) => { f.created_by = e.target.value; load(); } })))).catch(() => {});
    }
    const panel = h("div.filter-panel" + (panelOpen ? "" : ".hidden"),
      h("div.span-2", h("label.lbl", t("report.test_type")), chipGroup("test_type_id", App.state.types.map((x) => [x.id, App.loc(x), x.color]))),
      h("div.span-2", h("label.lbl", t("nav.tags")), h("div.row.top", chipGroup("tag_id", App.state.tags.map((x) => [x.id, App.loc(x) + (x.deleted_at ? " ✕" : ""), x.color])),
        h("div.btn-group", ["any", "all"].map((m) => h("button.btn.sm" + ((f.tag_mode || "any") === m ? ".on" : ""), { type: "button", onclick: (e) => { f.tag_mode = m; e.target.parentNode.querySelectorAll(".btn").forEach((b) => b.classList.remove("on")); e.target.classList.add("on"); load(); } }, t("reports.tag_" + m)))))),
      h("div", h("label.lbl", t("report.result")), chipGroup("result", ["pass", "fail", "pending", "na"].map((r) => [r, t("result." + r), App.COLORS[r]]))),
      h("div", h("label.lbl", t("report.status")), chipGroup("status", ["draft", "final", "archived"].map((s) => [s, t("status." + s)]))),
      h("div.span-2", h("label.lbl", t("report.project")), App.state.projects.length ? chipGroup("project_id", App.state.projects.map((x) => [x.id, x.name])) : h("span.faint.small", "—")),
      partsFilter,
      h("div", App.field(t("reports.date_from"), dFrom)),
      h("div", App.field(t("reports.date_to"), dTo)),
      h("div.span-2", h("label.lbl", t("reports.quick_dates")), C.datePresets((a, b) => { f.date_from = dFrom.value = a; f.date_to = dTo.value = b; f.page = 1; load(); })),
      fieldFilter, users,
      h("div", { style: { paddingTop: "26px" } }, h("label.check", h("input", { type: "checkbox", checked: f.has_attachments === "1", onchange: (e) => { f.has_attachments = e.target.checked ? "1" : ""; load(); } }), t("reports.has_attachments"))),
      h("div.span-all.row", { style: { justifyContent: "flex-end" } }, h("button.btn.sm.ghost", { onclick: () => App.go(trash ? "#/trash" : "#/reports") }, icon("rotate-ccw", "sm"), t("reports.clear_filters"))));
    renderFieldFilter();

    const filterBtn = h("button.btn" + (panelOpen ? ".on" : ""), { onclick: () => { panel.classList.toggle("hidden"); } }, icon("filter"), t("reports.filters"));

    /* ---------- table ---------- */
    async function load() {
      renderPartsFilter();
      sync();
      renderFieldFilter();
      App.clear(tableBox).appendChild(App.loading());
      const params = Object.assign({}, f, trash ? { trash: 1 } : {});
      let d;
      try { d = await App.get("/api/reports", params); }
      catch (e) { App.clear(tableBox).appendChild(h("div.alert.err", App.errMsg(e))); return; }
      lastData = d;
      renderCounts(d);
      renderTable(d);
    }
    function renderCounts(d) {
      App.clear(countsBox);
      countsBox.appendChild(h("span.badge.outline", t("reports.total", { n: d.total })));
      ["pass", "fail", "pending", "na"].forEach((r) => d.result_counts[r] && countsBox.appendChild(App.resultBadge(r)).appendChild(h("b.num", " " + d.result_counts[r])));
    }
    const sortTh = (key, label) => {
      const on = (f.sort || "test_date") === key;
      return h("th.sortable", { onclick: () => { f.dir = on && f.dir !== "asc" ? "asc" : "desc"; f.sort = key; load(); } }, label, on ? icon(f.dir === "asc" ? "arrow-up" : "arrow-down", "sm") : null);
    };
    function bulkBar() {
      if (!selectedIds.size || trash) return null;
      const ids = [...selectedIds];
      const tagAction = (action) => async () => {
        const chosen = new Set();
        const md = App.modal({ title: t(action === "add_tags" ? "reports.bulk_add_tags" : "reports.bulk_remove_tags"), body: C.tagPicker(chosen),
          footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: async () => {
            await App.post("/api/reports/bulk", { ids, action, tag_ids: [...chosen] }); md.close(); App.toast(t("common.done")); load();
          } }, t("common.apply"))] });
      };
      return h("div.bulk-bar", h("b", t("reports.selected", { n: ids.length })),
        App.can("reports.edit") ? [h("button.btn.sm", { onclick: tagAction("add_tags") }, icon("tag", "sm"), t("reports.bulk_add_tags")),
          h("button.btn.sm", { onclick: tagAction("remove_tags") }, t("reports.bulk_remove_tags")),
          h("button.btn.sm", { onclick: async () => { await App.post("/api/reports/bulk", { ids, action: "status", status: "archived" }); App.toast(t("common.done")); load(); } }, icon("archive", "sm"), t("reports.archive"))] : null,
        App.can("reports.export") ? h("button.btn.sm", { onclick: () => App.download("/api/reports/export.xlsx?" + App.qs({ ids, lang: App.state.lang })) }, icon("file-spreadsheet", "sm"), t("reports.export_selected")) : null,
        App.can("reports.delete") ? h("button.btn.sm.danger-ghost", { onclick: async () => {
          if (!(await App.confirm({ message: t("reports.confirm_bulk_delete", { n: ids.length }), danger: true }))) return;
          await App.post("/api/reports/bulk", { ids, action: "delete" }); selectedIds.clear(); App.toast(t("common.done")); load();
        } }, icon("trash-2", "sm"), t("common.delete")) : null,
        h("span.grow"), h("button.btn.sm.ghost", { onclick: () => { selectedIds.clear(); renderTable(lastData); } }, t("common.clear")));
    }
    function renderTable(d) {
      App.clear(tableBox);
      if (!d.items.length) {
        tableBox.appendChild(App.empty(trash ? "trash-2" : "search", trash ? t("trash.empty") : t("reports.none"), trash ? null : t("reports.none_sub"),
          !trash && App.can("reports.create") ? h("a.btn.primary", { href: "#/new" }, icon("plus"), t("nav.new_test")) : null));
        return;
      }
      const allOn = d.items.every((r) => selectedIds.has(r.id));
      const head = h("tr",
        h("th.w-check", h("input", { type: "checkbox", checked: allOn, onchange: (e) => { d.items.forEach((r) => (e.target.checked ? selectedIds.add(r.id) : selectedIds.delete(r.id))); renderTable(d); } })),
        sortTh("report_no", t("report.report_no")), sortTh("type", t("report.test_type")), sortTh("project", t("report.project")),
        sortTh("test_date", t("report.test_date")), h("th", t("report.sample_no")), sortTh("result", t("report.result")), sortTh("status", t("report.status")),
        h("th", t("nav.tags")), h("th", icon("paperclip", "sm")), h("th"));
      const body = h("tbody", d.items.map((r) => {
        const tr = h("tr.clickable" + (selectedIds.has(r.id) ? ".selected" : ""));
        tr.onclick = (e) => { if (e.target.closest("input,button,a,.dropdown")) return; App.go("#/reports/" + r.id); };
        const actions = trash
          ? h("td.actions-cell", h("button.btn.sm", { onclick: async () => { await App.post(`/api/reports/${r.id}/restore`); App.toast(t("trash.restored")); load(); } }, icon("archive-restore", "sm"), t("trash.restore")),
            h("button.btn.sm.danger-ghost", { onclick: async () => {
              if (!(await App.confirm({ message: t("trash.confirm_purge", { no: r.report_no }), danger: true, typeToConfirm: r.report_no }))) return;
              await App.del(`/api/reports/${r.id}?permanent=1`); App.toast(t("common.deleted")); load();
            } }, icon("trash-2", "sm")))
          : h("td.actions-cell", App.dropdown(h("button.btn.ghost.sm.icon-only", icon("menu", "sm")), [
            { label: t("common.view"), icon: "eye", onClick: () => App.go("#/reports/" + r.id) },
            App.can("reports.edit") ? { label: t("common.edit"), icon: "pencil", onClick: () => App.go(`#/reports/${r.id}/edit`) } : null,
            { label: t("report.print"), icon: "printer", onClick: () => App.go(`#/reports/${r.id}/print`) },
            App.can("reports.create") ? { label: t("report.duplicate"), icon: "copy", onClick: async () => { const x = await App.post(`/api/reports/${r.id}/duplicate`); App.go(`#/reports/${x.item.id}/edit`); } } : null,
            App.can("reports.delete") ? "-" : null,
            App.can("reports.delete") ? { label: t("common.delete"), icon: "trash-2", danger: true, onClick: async () => {
              if (!(await App.confirm({ message: t("reports.confirm_delete", { no: r.report_no }), danger: true }))) return;
              try { await App.del("/api/reports/" + r.id); App.toast(t("reports.moved_to_trash")); load(); } catch (e) { App.toast(App.errMsg(e), "err"); }
            } } : null,
          ]));
        App.add(tr, 
          h("td", h("input", { type: "checkbox", checked: selectedIds.has(r.id), onchange: (e) => { e.target.checked ? selectedIds.add(r.id) : selectedIds.delete(r.id); renderTable(d); } })),
          h("td", h("b.ltr", r.report_no), r.title ? h("div.small.muted.ellipsis", { style: { maxWidth: "220px" } }, r.title) : null),
          h("td", App.typeLabel(r)),
          h("td.small", r.project_name || h("span.faint", "—"), r.part_name ? h("div.faint", r.part_name) : null),
          h("td.num.small", App.fmtDate(r.test_date)),
          h("td.small", r.sample_no || ""),
          h("td", App.resultBadge(r.result)),
          h("td", App.statusBadge(r.status)),
          h("td", h("div.chips", r.tags.slice(0, 3).map(App.tagChip), r.tags.length > 3 ? h("span.faint.small", "+" + (r.tags.length - 3)) : null)),
          h("td.small.muted", r.attachments_count || ""),
          actions);
        return tr;
      }));
      const pages = Math.max(1, Math.ceil(d.total / d.page_size));
      const pager = h("div.pager",
        h("span.grow", t("reports.showing", { a: (d.page - 1) * d.page_size + 1, b: Math.min(d.total, d.page * d.page_size), n: d.total })),
        App.select([10, 25, 50, 100, 200].map((n) => ({ value: n, label: n + " / " + t("reports.page") })), d.page_size, { style: { width: "auto" }, onchange: (e) => { f.page_size = e.target.value; f.page = 1; load(); } }),
        h("button.btn.sm.icon-only", { disabled: d.page <= 1, onclick: () => { f.page = d.page - 1; load(); } }, icon("chevron-left", "sm flip-rtl")),
        h("span.num.small", d.page + " / " + pages),
        h("button.btn.sm.icon-only", { disabled: d.page >= pages, onclick: () => { f.page = d.page + 1; load(); } }, icon("chevron-right", "sm flip-rtl")));
      App.add(tableBox, bulkBar() || "", h("div.table-wrap", h("table.tbl", h("thead", head), body)), pager);
    }

    const actions = [];
    if (!trash && App.can("reports.export")) actions.push(h("button.btn", { onclick: () => App.download("/api/reports/export.xlsx?" + App.qs(Object.assign({}, f, { lang: App.state.lang, page: "", page_size: "" }))) }, icon("file-spreadsheet"), t("reports.export_excel")));
    if (!trash && App.can("reports.create")) actions.push(h("a.btn.primary", { href: "#/new" }, icon("plus"), t("nav.new_test")));

    App.renderPage(trash ? t("nav.trash") : t("nav.reports"),
      App.pageHead(trash ? t("nav.trash") : t("nav.reports"), trash ? "trash-2" : "file-text", actions, trash ? t("trash.sub") : null),
      h("div.card",
        h("div.card-head", h("div.search-box", { style: { margin: 0, width: "min(460px, 100%)" } }, icon("search", "sm"), search), filterBtn, h("div.actions", countsBox)),
        panel, tableBox));
    load();
    if (f.q) search.focus();
  }
})();
