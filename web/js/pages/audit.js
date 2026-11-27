/* تۆماری چالاکییەکان */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;
  const ENTITIES = ["report", "attachment", "test_type", "tag", "project", "user", "role", "settings", "backup", "logo"];

  App.route("/audit", async (p, q) => {
    const f = { entity: q.entity || "", action: q.action || "", q: q.q || "", date_from: q.date_from || "", date_to: q.date_to || "", page: Number(q.page) || 1 };
    const box = h("div");
    const link = (x) => {
      if (x.entity === "report" && x.entity_id) return h("a", { href: "#/reports/" + x.entity_id }, "#" + x.entity_id);
      if (x.entity === "test_type" && x.entity_id) return h("a", { href: "#/test-types/" + x.entity_id }, "#" + x.entity_id);
      return x.entity_id ? "#" + x.entity_id : "";
    };
    async function load() {
      App.setQuery(f);
      App.clear(box).appendChild(App.loading());
      const d = await App.get("/api/audit", Object.assign({ page_size: 50 }, f));
      const pages = Math.max(1, Math.ceil(d.total / d.page_size));
      App.add(App.clear(box), 
        h("div.table-wrap", h("table.tbl.compact", h("thead", h("tr", h("th", t("backup.date")), h("th", t("users.user")), h("th", t("audit.action")), h("th", t("audit.entity")), h("th", t("audit.details")))),
          h("tbody", d.items.map((x) => {
            let det = x.details || "";
            try { const j = JSON.parse(det); det = j && j.changes ? Object.keys(j.changes).join(", ") + (j.report_no ? " · " + j.report_no : "") : j && (j.report_no || j.name || j.file || j.username || j.code) || (typeof j === "object" ? JSON.stringify(j).slice(0, 160) : j); } catch (e) {}
            return h("tr", h("td.num.small", App.fmtDateTime(x.created_at)), h("td", x.username || "—"), h("td", h("span.badge.outline", t("audit.action_" + x.action))),
              h("td.small", t("audit.e_" + (x.entity || "none")), " ", link(x)), h("td.small.muted", { title: x.details || "", style: { maxWidth: "420px" } }, h("div.ellipsis", det)));
          })))),
        h("div.pager", h("span.grow", t("reports.total", { n: d.total })),
          h("button.btn.sm.icon-only", { disabled: f.page <= 1, onclick: () => { f.page--; load(); } }, icon("chevron-left", "sm flip-rtl")),
          h("span.num.small", f.page + " / " + pages),
          h("button.btn.sm.icon-only", { disabled: f.page >= pages, onclick: () => { f.page++; load(); } }, icon("chevron-right", "sm flip-rtl"))));
    }
    const ent = App.select([{ value: "", label: t("common.all") }].concat(ENTITIES.map((e) => ({ value: e, label: t("audit.e_" + e) }))), f.entity, { onchange: (e) => { f.entity = e.target.value; f.page = 1; load(); } });
    const act = App.select([{ value: "", label: t("common.all") }].concat(["create", "update", "delete", "restore", "status", "login", "logout", "upload", "import", "export", "purge", "duplicate", "toggle", "merge"].map((a) => ({ value: a, label: t("audit.action_" + a) }))), f.action, { onchange: (e) => { f.action = e.target.value; f.page = 1; load(); } });
    const qs = h("input", { type: "search", value: f.q, placeholder: t("common.search"), oninput: App.debounce((e) => { f.q = e.target.value; f.page = 1; load(); }, 400) });
    const df = h("input", { type: "date", value: f.date_from, onchange: (e) => { f.date_from = e.target.value; load(); } });
    const dt = h("input", { type: "date", value: f.date_to, onchange: (e) => { f.date_to = e.target.value; load(); } });
    App.renderPage(t("nav.audit"), App.pageHead(t("nav.audit"), "scroll-text", null, t("audit.sub")),
      h("div.card", h("div.filter-panel", App.field(t("audit.entity"), ent), App.field(t("audit.action"), act), App.field(t("reports.date_from"), df), App.field(t("reports.date_to"), dt), h("div.span-all", qs)), box));
    load();
  }, { perm: "audit.view" });
})();
