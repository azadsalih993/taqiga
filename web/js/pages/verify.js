/* پشکنینی ڕەسەنایەتی ڕاپۆرتی چاپکراو (کۆدی QR) */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;

  App.route("/verify", (p, q) => {
    const out = h("div");
    const inp = h("input", { type: "text", class: "ltr mono", placeholder: "LABV2|…", value: q.c || "", style: { fontSize: "15px", height: "46px" } });
    async function check() {
      const c = inp.value.trim();
      if (!c) return;
      App.clear(out).appendChild(App.loading());
      const r = await App.get("/api/verify", { c });
      const tone = { authentic: "ok", modified: "warn", deleted: "err", not_found: "err", invalid_code: "err" }[r.status];
      const ic = { authentic: "shield-check", modified: "alert-triangle" }[r.status] || "circle-x";
      App.clear(out).appendChild(h("div.alert." + tone, { style: { padding: "18px", fontSize: "15px" } }, icon(ic, "lg"), h("div.stack.gap-sm",
        h("b", { style: { fontSize: "17px" } }, t("verify." + r.status)), h("div", t("verify." + r.status + "_sub")),
        r.report ? h("div.info-grid", { style: { marginTop: "8px" } },
          ...[[t("report.report_no"), r.report.report_no], [t("report.test_type"), App.loc(r.report, "type_name")], [t("report.project"), r.report.project_name],
            [t("report.part"), r.report.part_name], [t("report.element"), r.report.element], [t("report.lab_name"), r.report.lab_name],
            [t("report.supervisor_engineer"), r.report.supervisor_engineer],
            [t("report.test_date"), App.fmtDate(r.report.test_date)], [t("report.result"), App.resultBadge(r.report.result)], [t("report.updated_at"), App.fmtDateTime(r.report.updated_at)]]
            .map(([k, v]) => h("div.info-item", h("div.k", k), h("div.v", v || "—")))) : null,
        r.printed ? h("div.small", t("verify.printed_values", { d: App.fmtDate(r.printed.test_date), r: t("result." + r.printed.result) })) : null,
        r.report && r.report.code_version === "LABV1" && r.status === "authentic" ? h("div.small.muted", t("verify.v1_note")) : null,
        r.status === "authentic" ? h("div.small", h("b", t("verify.compare_hint"))) : null,
        r.report && !r.report.deleted_at ? h("div", h("a.btn.sm", { href: "#/reports/" + r.report.id }, icon("eye", "sm"), t("common.view"))) : null)));
    }
    inp.addEventListener("keydown", (e) => e.key === "Enter" && check());
    App.renderPage(t("nav.verify"), App.pageHead(t("nav.verify"), "shield-check", null, t("verify.sub")),
      h("div.card", h("div.card-body.stack", h("div.alert.info", icon("info"), t("verify.howto")),
        h("div.row", inp, h("button.btn.primary.lg", { onclick: check }, icon("search"), t("verify.check"))), out)));
    setTimeout(() => inp.focus(), 50);
    if (q.c) check();
  }, { perm: "reports.view" });
})();
