/* ستانداردەکان و ڕێژەکانی قبوڵکردن */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;
  const GROUPS = ["pour", "cube", "core", "rebar", "soil"];

  App.route("/criteria", async () => {
    const d = await App.get("/api/criteria");
    const manage = App.can("criteria.manage");
    const byGrp = {};
    d.items.forEach((c) => (byGrp[c.grp] = byGrp[c.grp] || []).push(c));
    const card = (g) => h("div.card", h("div.card-head", h("h3", t("crit.grp_" + g))),
      h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th", t("crit.name")), h("th", t("crit.value")), h("th", t("crit.default")), h("th", t("crit.source")), h("th", t("crit.updated")), h("th"))),
        h("tbody", (byGrp[g] || []).map((c) => {
          const inp = h("input", { type: "text", inputmode: "decimal", class: "num", value: c.value, disabled: !manage, style: { width: "110px" } });
          const changed = c.value !== c.default_value;
          const save = async (reset) => {
            if (!reset && !(await App.confirm({ title: t("crit.confirm_title"), message: t("crit.confirm_msg", { k: App.loc(c, "label"), a: c.value, b: inp.value }) }))) { inp.value = c.value; return; }
            try { await App.put("/api/criteria/" + c.key, reset ? { reset: true } : { value: inp.value }); await App.refreshCatalog(); App.toast(t("common.saved")); App.render(); }
            catch (e) { App.toast(App.errMsg(e), "err"); }
          };
          return h("tr",
            h("td", h("b", App.loc(c, "label")), h("div.small.faint.ltr", { title: t("crit.key_hint") }, h("code", c.key)), c.description ? h("div.small.muted", c.description) : null),
            h("td", h("div.row.gap-sm", inp, h("span.small.muted", c.unit || ""), changed ? h("span.badge.pending", t("crit.changed")) : null)),
            h("td.num.small.muted", c.default_value),
            h("td.small", c.source || "—"),
            h("td.small.muted", c.updated_by ? c.updated_by + " · " + App.fmtDate(c.updated_at) : "—"),
            h("td.actions-cell", manage ? [h("button.btn.sm.primary", { onclick: () => save(false) }, t("common.save")),
              changed ? h("button.btn.sm.ghost", { title: t("crit.reset"), onclick: () => save(true) }, icon("rotate-ccw", "sm")) : null] : null));
        })))));
    App.renderPage(t("nav.criteria"),
      App.pageHead(t("nav.criteria"), "shield-check", null, t("crit.sub")),
      h("div.alert.warn.mb", icon("alert-triangle"), h("div", h("b", t("crit.warn_title")), h("div.small", t("crit.warn")))),
      h("div.alert.info.mb", icon("info"), t("crit.howto")),
      h("div.stack", { style: { gap: "16px" } }, GROUPS.filter((g) => byGrp[g]).map(card)));
  }, { perm: ["criteria.manage", "testtypes.manage"] });
})();
