/* بەڕێوەبردنی لیستەکان: ناوی تاقیگە، بڕگە، کۆمپانیا، نووسینگە، ئەندازیار...
   ناچالاککردن یان سڕینەوە تەنها لە لیستی هەڵبژاردن لایدەبات —
   ڕاپۆرتە کۆنەکان ناوەکە وەک خۆی دەپارێزن. */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;

  App.route("/lists", async (p, q) => {
    const d = await App.get("/api/lookups");
    const kind = d.kinds.includes(q.kind) ? q.kind : d.kinds[0];
    const showDeleted = q.deleted === "1";
    const reload = () => App.render();
    const items = d.lists[kind].filter((x) => showDeleted || !x.deleted);
    // یەک خانە: نووسین ← لیستەکە فلتەر دەبێت ؛ «زیادکردن» یان Enter ← ناوەکە زیاد دەبێت
    const search = h("input", { type: "text", placeholder: t("lists.type_ph"), style: { flex: "1 1 260px", minWidth: "0" } });
    let justAdded = null;
    const body = h("tbody");

    const setStatus = async (x, action) => {
      if (action === "delete" && !(await App.confirm({ danger: true, confirmText: t("common.delete"),
        message: h("div.stack", h("div", t("lists.confirm_delete", { v: x.value })), x.reports_count ? h("div.alert.info", icon("info"), t("lists.kept_on_reports", { n: x.reports_count })) : null) }))) return;
      try { await App.put("/api/lookups/status", { kind, value: x.value, action }); App.toast(t("common.saved")); reload(); }
      catch (e) { App.toast(App.errMsg(e), "err"); }
    };
    const rename = (x) => {
      const inp = h("input", { type: "text", value: x.value });
      const apply = h("input", { type: "checkbox" });
      const md = App.modal({ title: t("lists.rename"),
        body: h("div.stack", App.field(t("lists.new_name"), inp),
          x.reports_count ? h("label.check", apply, t("lists.apply_reports", { n: x.reports_count })) : null,
          h("div.hint", t("lists.rename_hint"))),
        footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: async () => {
          const nv = inp.value.trim();
          if (!nv || nv === x.value) return md.close();
          try {
            const r = await App.post("/api/lookups/rename", { kind, value: x.value, new_value: nv, apply_to_reports: apply.checked });
            md.close(); App.toast(t("common.saved") + (r.reports_changed ? " — " + t("lists.reports_changed", { n: r.reports_changed }) : "")); reload();
          } catch (e) { App.toast(App.errMsg(e), "err"); }
        } }, t("common.save"))] });
      setTimeout(() => inp.select(), 50);
    };

    const render = () => {
      const s = search.value.trim().toLowerCase();
      App.clear(body);
      items.filter((x) => !s || x.value.toLowerCase().includes(s) || x.value === justAdded).forEach((x) => body.appendChild(h("tr" + (x.deleted || !x.active ? ".fb-inactive" : ""),
        x.value === justAdded ? { style: { background: "color-mix(in srgb, var(--ok) 14%, transparent)" } } : {},
        h("td", h("b", x.value)),
        h("td.num", x.reports_count ? h("a", { href: "#/reports?q=" + encodeURIComponent(x.value) }, x.reports_count) : "0"),
        h("td.num.small", x.last_used ? App.fmtDate(x.last_used) : "—"),
        h("td", x.deleted ? h("span.badge.fail", t("tags.deleted")) : x.active ? h("span.badge.pass", t("common.active")) : h("span.badge.na", t("common.inactive"))),
        h("td.actions-cell",
          x.deleted ? h("button.btn.sm", { onclick: () => setStatus(x, "restore") }, icon("rotate-ccw", "sm"), t("trash.restore")) : [
            h("button.btn.sm", { onclick: () => rename(x) }, icon("pencil", "sm"), t("common.edit")),
            x.active ? h("button.btn.sm", { onclick: () => setStatus(x, "deactivate") }, icon("toggle-left", "sm"), t("lists.deactivate"))
              : h("button.btn.sm", { onclick: () => setStatus(x, "activate") }, icon("circle-check", "sm"), t("lists.activate")),
            h("button.btn.sm.ghost.icon-only", { title: t("common.delete"), onclick: () => setStatus(x, "delete") }, icon("trash-2", "sm"))]))));
      if (!body.children.length) body.appendChild(h("tr", h("td", { colspan: 5 }, s
        ? h("div.empty", h("div", t("lists.not_found", { v: search.value.trim() })), h("button.btn.primary.mt", { onclick: add }, icon("plus"), t("lists.add_this", { v: search.value.trim() })))
        : App.empty("list-checks", t("lists.empty")))));
    };
    search.addEventListener("input", render);
    render();

    async function add() {
      const v = search.value.trim();
      if (!v) { App.toast(t("lists.type_first"), "err"); search.focus(); return; }
      const ex = items.find((x) => x.value.trim().toLowerCase() === v.toLowerCase());
      if (ex && !ex.deleted && ex.active) { justAdded = ex.value; search.value = ""; render(); App.toast(t("lists.exists", { v: ex.value }), "warn"); return; }
      try {
        await App.post("/api/lookups", { kind, value: v });
        if (ex) { ex.deleted = false; ex.active = 1; }
        else items.unshift({ value: v, reports_count: 0, last_used: null, active: 1, deleted: false });
        justAdded = ex ? ex.value : v;
        search.value = "";
        render();
        const cnt = document.getElementById("lists-count");
        if (cnt) cnt.textContent = items.filter((x) => !x.deleted).length;
        App.toast(t("lists.added", { v, k: t("report." + kind) }));
        search.focus();
      } catch (e) { App.toast(App.errMsg(e), "err"); }
    }
    search.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); add(); } });

    App.renderPage(t("nav.lists"),
      App.pageHead(t("nav.lists"), "list-checks", [
        h("label.check", h("input", { type: "checkbox", checked: showDeleted, onchange: (e) => App.go("#/lists?kind=" + kind + (e.target.checked ? "&deleted=1" : "")) }), t("lists.show_deleted"))], t("lists.sub")),
      h("div.tabs.wrap", d.kinds.map((k) => h("button" + (k === kind ? ".on" : ""), { onclick: () => App.go("#/lists?kind=" + k + (showDeleted ? "&deleted=1" : "")) },
        t("report." + k), h("span.badge.outline" + (k === kind ? "#lists-count" : ""), { style: { marginInlineStart: "6px" } }, d.lists[k].filter((x) => !x.deleted).length)))),
      h("div.alert.info.mb", icon("info"), t("lists.note")),
      h("div.card", h("div.card-head", { style: { flexWrap: "wrap", gap: "8px" } },
        h("b.small", { style: { width: "100%" } }, t("lists.add_to", { k: t("report." + kind) })),
        search, h("button.btn.primary", { onclick: add }, icon("plus"), t("common.add"))),
        h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th", t("lists.value")), h("th", t("nav.reports")), h("th", t("lists.last_used")), h("th", t("report.status")), h("th"))), body))));
  }, { perm: "tags.manage", nav: "/lists" });
})();
