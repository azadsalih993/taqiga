/* پڕۆژەکان */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;

  App.pages.projectModal = function (p, done) {
    const d = Object.assign({ code: "", name: "", client: "", contractor: "", consultant: "", location: "", start_date: "", end_date: "", notes: "", active: 1 }, p || {});
    const inp = (k, type) => h("input", { type: type || "text", value: d[k] || "", oninput: (e) => (d[k] = e.target.value) });
    const md = App.modal({
      title: p ? t("projects.edit") : t("projects.new"), size: "lg",
      body: h("div.form-grid",
        App.field(t("projects.name"), inp("name"), { cls: "w-full", req: true }),
        App.field(t("projects.code"), inp("code"), { cls: "w-third", hint: t("projects.code_hint") }),
        App.field(t("projects.client"), inp("client"), { cls: "w-third" }),
        App.field(t("projects.contractor"), inp("contractor"), { cls: "w-third" }),
        App.field(t("projects.consultant"), inp("consultant"), { cls: "w-third" }),
        App.field(t("report.location"), inp("location"), { cls: "w-third" }),
        h("div.field.w-third", h("label.lbl", t("common.active")), App.switchEl(!!d.active, (v) => (d.active = v ? 1 : 0))),
        App.field(t("projects.start"), inp("start_date", "date"), { cls: "w-third" }),
        App.field(t("projects.end"), inp("end_date", "date"), { cls: "w-third" }),
        App.field(t("report.notes"), h("textarea", { rows: 3, value: d.notes || "", oninput: (e) => (d.notes = e.target.value) }), { cls: "w-full" })),
      footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: async () => {
        if (!d.name.trim()) return App.toast(t("err.name_required"), "err");
        try {
          const r = p ? await App.put("/api/projects/" + p.id, d) : await App.post("/api/projects", d);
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
      d.items.filter((x) => !s || [x.name, x.code, x.client, x.contractor, x.location].join(" ").toLowerCase().includes(s)).forEach((x) => body.appendChild(h("tr.clickable" + (x.active ? "" : ".fb-inactive"), { onclick: (e) => !e.target.closest("button,.dropdown") && App.go("#/reports?project_id=" + x.id) },
        h("td", h("b", x.name), x.code ? h("div.small.faint.ltr", x.code) : null),
        h("td.small", x.client || "—"), h("td.small", x.contractor || "—"), h("td.small", x.location || "—"),
        h("td.num", x.reports_count), h("td.num.small", App.fmtDate(x.last_test)),
        h("td", x.deleted_at ? h("span.badge.fail", t("tags.deleted")) : x.active ? h("span.badge.pass", t("common.active")) : h("span.badge.na", t("common.inactive"))),
        h("td.actions-cell", manage ? (x.deleted_at ? h("button.btn.sm", { onclick: async () => { await App.post(`/api/projects/${x.id}/restore`); reload(); } }, t("trash.restore")) :
          [h("button.btn.sm", { onclick: () => App.pages.projectModal(x, reload) }, icon("pencil", "sm"), t("common.edit")),
            h("button.btn.sm.ghost.icon-only", { onclick: async () => {
              if (!(await App.confirm({ message: x.reports_count ? t("projects.confirm_delete_used", { n: x.reports_count }) : t("projects.confirm_delete"), danger: true }))) return;
              await App.del("/api/projects/" + x.id); await App.refreshCatalog(); reload();
            } }, icon("trash-2", "sm"))]) : null))));
      if (!body.children.length) body.appendChild(h("tr", h("td", { colspan: 8 }, App.empty("building-2", t("projects.none")))));
    };
    search.addEventListener("input", render);
    render();
    App.renderPage(t("nav.projects"),
      App.pageHead(t("nav.projects"), "building-2", [
        manage ? h("label.check", h("input", { type: "checkbox", checked: !!q.deleted, onchange: (e) => App.go("#/projects" + (e.target.checked ? "?deleted=1" : "")) }), t("types.show_deleted")) : null,
        manage ? h("button.btn.primary", { onclick: () => App.pages.projectModal(null, reload) }, icon("plus"), t("projects.new")) : null], t("projects.sub")),
      h("div.card", h("div.card-head", search), h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th", t("projects.name")), h("th", t("projects.client")), h("th", t("projects.contractor")), h("th", t("report.location")), h("th", t("nav.reports")), h("th", t("projects.last_test")), h("th", t("report.status")), h("th"))), body))));
  }, { perm: "projects.view" });
})();
