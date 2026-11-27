/* بەڕێوەبردنی تاگەکان — چالاک/ناچالاک، سڕینەوەی نەرم، گەڕاندنەوە، یەکخستن */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon, C = App.C;

  function tagModal(tag, done) {
    const d = Object.assign({ name_ku: "", name_en: "", name_ar: "", color: C.palette[Math.floor(Math.random() * C.palette.length)], description: "", active: 1 }, tag || {});
    const preview = h("div");
    const rp = () => App.clear(preview).appendChild(App.tagChip(Object.assign({}, d, { deleted_at: null })));
    const inp = (k, dir) => h("input", { type: "text", value: d[k] || "", dir, oninput: (e) => { d[k] = e.target.value; rp(); } });
    const color = h("input", { type: "color", value: d.color, oninput: (e) => { d.color = e.target.value; rp(); } });
    rp();
    const md = App.modal({
      title: tag ? t("tags.edit") : t("tags.new"),
      body: h("div.stack",
        App.field(t("lang.ku"), inp("name_ku", "rtl")), App.field(t("lang.en"), inp("name_en", "ltr")), App.field(t("lang.ar"), inp("name_ar", "rtl")),
        App.field(t("types.color"), h("div.row.wrap.gap-sm", C.palette.map((c) => h("button", { type: "button", onclick: () => { d.color = c; color.value = c; rp(); }, style: { width: "26px", height: "26px", borderRadius: "7px", border: 0, background: c, cursor: "pointer" } })), color)),
        App.field(t("types.description"), h("input", { type: "text", value: d.description || "", oninput: (e) => (d.description = e.target.value) })),
        App.switchEl(!!d.active, (v) => (d.active = v ? 1 : 0), t("common.active")),
        h("div.row", h("span.small.muted", t("common.preview") + ":"), preview)),
      footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: async () => {
        try {
          if (tag) await App.put("/api/tags/" + tag.id, d); else await App.post("/api/tags", d);
          md.close(); App.toast(t("common.saved")); await App.refreshCatalog(); done && done();
        } catch (e) { App.toast(App.errMsg(e), "err"); }
      } }, t("common.save"))],
    });
  }
  App.pages.tagModal = tagModal;

  App.route("/tags", async (p, q) => {
    const filter = q.f || "all";
    const d = await App.get("/api/tags", { include_deleted: 1 });
    const items = d.items.filter((x) => filter === "all" ? !x.deleted_at : filter === "active" ? x.active && !x.deleted_at : filter === "inactive" ? !x.active && !x.deleted_at : x.deleted_at);
    const counts = { all: d.items.filter((x) => !x.deleted_at).length, active: d.items.filter((x) => x.active && !x.deleted_at).length, inactive: d.items.filter((x) => !x.active && !x.deleted_at).length, deleted: d.items.filter((x) => x.deleted_at).length };
    const reload = () => App.render();
    const sel = new Set();
    const mergeBtn = h("button.btn", { disabled: true, onclick: () => {
      const ids = [...sel];
      const target = h("select", ids.map((id) => { const x = d.items.find((y) => y.id === id); return h("option", { value: id }, App.loc(x)); }));
      const md = App.modal({ title: t("tags.merge"), body: h("div.stack", h("div.muted", t("tags.merge_hint", { n: ids.length })), App.field(t("tags.merge_into"), target)),
        footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: async () => {
          await App.post("/api/tags/merge", { target: Number(target.value), sources: ids.filter((x) => x !== Number(target.value)) });
          md.close(); App.toast(t("common.done")); await App.refreshCatalog(); reload();
        } }, t("tags.merge"))] });
    } }, icon("layers"), t("tags.merge"));

    const rowsEl = items.map((x) => h("tr" + (x.active ? "" : ".fb-inactive"),
      h("td.w-check", filter !== "deleted" ? h("input", { type: "checkbox", onchange: (e) => { e.target.checked ? sel.add(x.id) : sel.delete(x.id); mergeBtn.disabled = sel.size < 2; } }) : null),
      h("td", App.tagChip(x)),
      h("td.small", x.name_ku || h("span.faint", "—")), h("td.small.ltr", x.name_en || h("span.faint", "—")), h("td.small", x.name_ar || h("span.faint", "—")),
      h("td", h("a.num", { href: "#/reports?tag_id=" + x.id }, x.usage)),
      h("td", x.deleted_at ? h("span.badge.fail", t("tags.deleted") + " · " + App.fmtDate(x.deleted_at)) :
        App.switchEl(!!x.active, async (v) => { await App.put("/api/tags/" + x.id, { active: v }); await App.refreshCatalog(); App.toast(v ? t("tags.activated") : t("tags.deactivated")); reload(); }, x.active ? t("common.active") : t("common.inactive"))),
      h("td.actions-cell", x.deleted_at
        ? h("button.btn.sm", { onclick: async () => { await App.post(`/api/tags/${x.id}/restore`); await App.refreshCatalog(); App.toast(t("trash.restored")); reload(); } }, icon("archive-restore", "sm"), t("trash.restore"))
        : [h("button.btn.sm", { onclick: () => tagModal(x, reload) }, icon("pencil", "sm"), t("common.edit")),
          h("button.btn.sm.ghost.icon-only", { title: t("common.delete"), onclick: async () => {
            if (!(await App.confirm({ title: t("tags.delete_title"), message: t("tags.delete_msg", { n: x.usage }), danger: true, confirmText: t("common.delete") }))) return;
            await App.del("/api/tags/" + x.id); await App.refreshCatalog(); App.toast(t("common.deleted")); reload();
          } }, icon("trash-2", "sm"))])));

    App.renderPage(t("nav.tags"),
      App.pageHead(t("nav.tags"), "tags", [mergeBtn, h("button.btn.primary", { onclick: () => tagModal(null, reload) }, icon("plus"), t("tags.new"))], t("tags.sub")),
      h("div.tabs", ["all", "active", "inactive", "deleted"].map((k) => h("button" + (filter === k ? ".on" : ""), { onclick: () => App.go("#/tags" + (k === "all" ? "" : "?f=" + k)) }, t("tags.f_" + k), h("span.badge.outline", counts[k])))),
      filter === "deleted" ? h("div.alert.info.mb", icon("info"), t("tags.deleted_info")) : null,
      h("div.card", items.length ? h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th"), h("th", t("tags.tag")), h("th", t("lang.ku")), h("th", t("lang.en")), h("th", t("lang.ar")), h("th", t("tags.usage")), h("th", t("report.status")), h("th"))), h("tbody", rowsEl)))
        : App.empty("tags", t("tags.empty"), null, filter === "all" ? h("button.btn.primary", { onclick: () => tagModal(null, reload) }, icon("plus"), t("tags.new")) : null)));
  }, { perm: "tags.manage" });
})();
