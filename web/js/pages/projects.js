/* پڕۆژەکان */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;

  App.pages.projectModal = function (p, done) {
    const d = Object.assign({ code: "", name: "", contractor: "", location: "", start_date: "", end_date: "", notes: "", active: 1,
      supervisor_company: "", design_office: "", supervisor_engineer: "", office_engineer: "" }, p || {});
    const parts = (p && p.parts ? p.parts : []).map((x) => Object.assign({}, x));
    const inp = (k, type) => h("input", { type: type || "text", value: d[k] || "", oninput: (e) => (d[k] = e.target.value) });
    const partsBox = h("div.parts-list");
    const renderParts = () => {
      App.clear(partsBox);
      if (!parts.length) partsBox.appendChild(h("div.small.faint", t("parts.none")));
      parts.forEach((x, i) => partsBox.appendChild(h("div.part-row",
        App.select(["tower", "branch", "other"].map((k) => ({ value: k, label: t("parts.kind_" + k) })), x.kind || "tower", { onchange: (e) => (x.kind = e.target.value) }),
        h("input", { type: "text", value: x.name || "", placeholder: t("parts.name_ph"), oninput: (e) => (x.name = e.target.value) }),
        App.switchEl(x.active !== 0, (v) => (x.active = v ? 1 : 0), t("common.active")),
        h("button.btn.sm.ghost.icon-only", { type: "button", title: x.reports_count ? t("parts.used", { n: x.reports_count }) : t("common.remove"), onclick: async () => {
          if (x.reports_count && !(await App.confirm({ message: t("parts.confirm_remove_used", { n: x.reports_count }), danger: true }))) return;
          parts.splice(i, 1); renderParts();
        } }, icon("trash-2", "sm")))));
    };
    renderParts();
    const quick = h("input", { type: "text", placeholder: t("parts.quick_ph") });
    const addQuick = () => {
      // دەتوانرێت چەند ناوێک بە کۆما یان هێڵی نوێ جیا بکرێتەوە: T1, T2, T3
      quick.value.split(/[,،\n]+/).map((x) => x.trim()).filter(Boolean).forEach((name) => {
        if (!parts.some((x) => x.name.trim().toLowerCase() === name.toLowerCase())) parts.push({ name, kind: "tower", active: 1 });
      });
      quick.value = ""; renderParts(); quick.focus();
    };
    quick.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); addQuick(); } });
    const md = App.modal({
      title: p ? t("projects.edit") : t("projects.new"), size: "lg",
      body: h("div.form-grid",
        App.field(t("projects.name"), inp("name"), { cls: "w-half", req: true }),
        App.field(t("projects.code"), Object.assign(inp("code"), { className: "ltr", dir: "ltr" }), { cls: "w-third", hint: t("projects.code_hint") }),
        h("div.field.w-third", h("label.lbl", t("common.active")), App.switchEl(!!d.active, (v) => (d.active = v ? 1 : 0))),
        h("div.form-sep", icon("building-2", "sm"), t("parts.title")),
        h("div.field.w-full", partsBox, h("div.row.gap-sm.mt", h("div.grow", quick), h("button.btn", { type: "button", onclick: addQuick }, icon("plus"), t("parts.new"))), h("div.hint", t("parts.hint"))),
        h("div.form-sep", icon("users", "sm"), t("projects.defaults")),
        App.field(t("report.supervisor_company"), inp("supervisor_company"), { cls: "w-half" }),
        App.field(t("report.design_office"), inp("design_office"), { cls: "w-half" }),
        App.field(t("report.supervisor_engineer"), inp("supervisor_engineer"), { cls: "w-half" }),
        App.field(t("report.office_engineer"), inp("office_engineer"), { cls: "w-half" }),
        h("div.hint.w-full", { style: { gridColumn: "1 / -1" } }, t("projects.defaults_hint")),
        h("div.form-sep", icon("info", "sm"), t("common.more")),
        App.field(t("projects.contractor"), inp("contractor"), { cls: "w-third" }),
        App.field(t("report.location"), inp("location"), { cls: "w-third" }),
        App.field(t("projects.start"), App.dateInput(d.start_date || "", (v) => (d.start_date = v)), { cls: "w-third" }),
        App.field(t("projects.end"), App.dateInput(d.end_date || "", (v) => (d.end_date = v)), { cls: "w-third" }),
        App.field(t("report.notes"), h("textarea", { rows: 2, value: d.notes || "", oninput: (e) => (d.notes = e.target.value) }), { cls: "w-full" })),
      footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: async () => {
        if (!d.name.trim()) return App.toast(t("err.name_required"), "err");
        if (quick.value.trim()) addQuick();
        const payload = Object.assign({}, d, { parts: parts.filter((x) => (x.name || "").trim()) });
        delete payload.reports_count; delete payload.last_test;
        try {
          const r = p ? await App.put("/api/projects/" + p.id, payload) : await App.post("/api/projects", payload);
          md.close(); App.toast(t("common.saved")); await App.refreshCatalog(); done && done(p ? p.id : r.id);
        } catch (e) { App.toast(App.errMsg(e), "err"); }
      } }, t("common.save"))],
    });
  };

  App.route("/projects", async (p, q) => {
    const d = await App.get("/api/projects", { include_deleted: q.deleted ? 1 : "" });
    const manage = App.can("projects.manage");
    const reload = () => App.render();
    const search = h("input", { type: "search", placeholder: t("common.search"), style: { maxWidth: "320px" } });
    const body = h("tbody");
    const render = () => {
      const s = search.value.trim().toLowerCase();
      App.clear(body);
      d.items.filter((x) => !s || [x.name, x.code, x.supervisor_company, x.design_office, x.supervisor_engineer, x.contractor, x.location].concat((x.parts || []).map((pp) => pp.name)).join(" ").toLowerCase().includes(s)).forEach((x) => body.appendChild(h("tr.clickable" + (x.active ? "" : ".fb-inactive"), { onclick: (e) => !e.target.closest("a,button,.dropdown") && App.go("#/reports?project_id=" + x.id) },
        h("td", h("b", x.name), x.code ? h("div.small.faint.ltr", x.code) : null),
        h("td", (x.parts || []).length ? h("div.chips", x.parts.slice(0, 8).map((pp) => h("a.tag-chip" + (pp.active ? "" : ".deleted"), { href: "#/reports?project_id=" + x.id + "&part_id=" + pp.id, style: { "--c": pp.kind === "tower" ? "#0891b2" : "#9333ea" } }, h("span.dot"), pp.name)),
          x.parts.length > 8 ? h("span.small.faint", "+" + (x.parts.length - 8)) : null) : h("span.faint", "—")),
        h("td.small", x.supervisor_company || "—", x.design_office ? h("div.faint", x.design_office) : null),
        h("td.num", x.reports_count), h("td.num.small", App.fmtDate(x.last_test)),
        h("td", x.deleted_at ? h("span.badge.fail", t("tags.deleted")) : x.active ? h("span.badge.pass", t("common.active")) : h("span.badge.na", t("common.inactive"))),
        h("td.actions-cell", manage ? (x.deleted_at ? h("button.btn.sm", { onclick: async () => { await App.post(`/api/projects/${x.id}/restore`); reload(); } }, t("trash.restore")) :
          [h("button.btn.sm", { onclick: () => App.pages.projectModal(x, reload) }, icon("pencil", "sm"), t("common.edit")),
            h("button.btn.sm.ghost.icon-only", { onclick: async () => {
              if (!(await App.confirm({ message: x.reports_count ? t("projects.confirm_delete_used", { n: x.reports_count }) : t("projects.confirm_delete"), danger: true }))) return;
              await App.del("/api/projects/" + x.id); await App.refreshCatalog(); reload();
            } }, icon("trash-2", "sm"))]) : null))));
      if (!body.children.length) body.appendChild(h("tr", h("td", { colspan: 7 }, App.empty("building-2", t("projects.none")))));
    };
    search.addEventListener("input", render);
    render();
    App.renderPage(t("nav.projects"),
      App.pageHead(t("nav.projects"), "building-2", [
        manage ? h("label.check", h("input", { type: "checkbox", checked: !!q.deleted, onchange: (e) => App.go("#/projects" + (e.target.checked ? "?deleted=1" : "")) }), t("types.show_deleted")) : null,
        manage ? h("button.btn.primary", { onclick: () => App.pages.projectModal(null, reload) }, icon("plus"), t("projects.new")) : null], t("projects.sub")),
      h("div.card", h("div.card-head", search), h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th", t("projects.name")), h("th", t("parts.title")), h("th", t("report.supervisor_company") + " / " + t("report.design_office")), h("th", t("nav.reports")), h("th", t("projects.last_test")), h("th", t("report.status")), h("th"))), body))));
  }, { perm: "projects.view" });
})();
