/* بەکارهێنەران و ڕۆڵەکان (دەسەڵاتەکان) */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;

  App.route("/users", async (p, q) => {
    const tab = q.tab || "users";
    const [us, rs] = await Promise.all([App.get("/api/users"), App.get("/api/roles")]);
    const roles = rs.items;
    const reload = () => App.render();
    const isSuper = App.state.user.role_key === "super_admin";

    function userModal(u) {
      const d = Object.assign({ username: "", full_name: "", email: "", phone: "", role_id: (roles.find((r) => r.key === "viewer") || roles[0]).id, active: 1, lang: App.state.lang, password: "" }, u || {});
      d.password = "";
      const inp = (k, type, attrs) => h("input", Object.assign({ type: type || "text", value: d[k] || "", oninput: (e) => (d[k] = e.target.value) }, attrs || {}));
      const roleSel = App.select(roles.filter((r) => isSuper || r.key !== "super_admin").map((r) => ({ value: r.id, label: App.loc(r) })), d.role_id, { onchange: (e) => (d.role_id = Number(e.target.value)) });
      const md = App.modal({ title: u ? t("users.edit") : t("users.new"), size: "lg",
        body: h("div.form-grid",
          App.field(t("auth.username"), inp("username", "text", { class: "ltr", autocomplete: "off" }), { cls: "w-half", req: true }),
          App.field(t("users.full_name"), inp("full_name"), { cls: "w-half" }),
          App.field(t("users.role"), roleSel, { cls: "w-half", req: true }),
          App.field(t("settings.language"), App.select(Object.keys(App.LANGS).map((l) => ({ value: l, label: App.LANGS[l].name })), d.lang, { onchange: (e) => (d.lang = e.target.value) }), { cls: "w-half" }),
          App.field(t("settings.email"), inp("email", "email", { class: "ltr" }), { cls: "w-half" }),
          App.field(t("settings.phone"), inp("phone", "tel", { class: "ltr" }), { cls: "w-half" }),
          App.field(u ? t("users.new_password") : t("auth.password"), inp("password", "password", { autocomplete: "new-password" }), { cls: "w-half", req: !u, hint: u ? t("users.password_keep") : t("auth.password_hint") }),
          h("div.field.w-half", h("label.lbl", t("report.status")), App.switchEl(!!d.active, (v) => (d.active = v ? 1 : 0), t("common.active")))),
        footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: async () => {
          try {
            if (u) await App.put("/api/users/" + u.id, d); else await App.post("/api/users", d);
            md.close(); App.toast(t("common.saved")); reload();
          } catch (e) { App.toast(App.errMsg(e), "err"); }
        } }, t("common.save"))] });
    }

    function roleModal(r) {
      const d = Object.assign({ name_ku: "", name_en: "", name_ar: "", permissions: [] }, r ? JSON.parse(JSON.stringify(r)) : {});
      const perms = new Set(d.permissions);
      const locked = r && r.key === "super_admin";
      const groups = {};
      Object.entries(rs.all_permissions).forEach(([p, g]) => (groups[g] = groups[g] || []).push(p));
      const inp = (k, dir) => h("input", { type: "text", value: d[k] || "", dir, oninput: (e) => (d[k] = e.target.value) });
      const md = App.modal({ title: r ? t("users.edit_role") : t("users.new_role"), size: "lg",
        body: h("div.stack",
          h("div.form-grid", App.field(t("lang.ku"), inp("name_ku", "rtl"), { cls: "w-third" }), App.field(t("lang.en"), inp("name_en", "ltr"), { cls: "w-third" }), App.field(t("lang.ar"), inp("name_ar", "rtl"), { cls: "w-third" })),
          locked ? h("div.alert.info", icon("shield-check"), t("users.super_all")) : null,
          Object.entries(groups).map(([g, ps]) => h("div.card", { style: { boxShadow: "none" } }, h("div.card-head", h("b", t("perm.group_" + g)),
            !locked ? h("div.actions", h("button.btn.sm.ghost", { type: "button", onclick: (e) => { const all = ps.every((x) => perms.has(x)); ps.forEach((x) => (all ? perms.delete(x) : perms.add(x))); e.target.closest(".card").querySelectorAll("input").forEach((c) => (c.checked = !all)); } }, t("users.toggle_all"))) : null),
            h("div.card-body.grid.c2", { style: { gap: "8px" } }, ps.map((x) => h("label.check", h("input", { type: "checkbox", checked: locked || perms.has(x), disabled: locked, onchange: (e) => (e.target.checked ? perms.add(x) : perms.delete(x)) }), h("span", t("perm." + x)))))))),
        footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), !locked || true ? h("button.btn.primary", { onclick: async () => {
          d.permissions = [...perms];
          try { if (r) await App.put("/api/roles/" + r.id, d); else await App.post("/api/roles", d); md.close(); App.toast(t("common.saved")); reload(); }
          catch (e) { App.toast(App.errMsg(e), "err"); }
        } }, t("common.save")) : null] });
    }

    let content;
    if (tab === "users") {
      content = h("div.card", h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th", t("users.user")), h("th", t("users.role")), h("th", t("users.last_login")), h("th", t("nav.reports")), h("th", t("report.status")), h("th"))),
        h("tbody", us.items.map((u) => h("tr" + (u.active ? "" : ".fb-inactive"),
          h("td", h("div.row", h("span.avatar", App.initials(u.full_name || u.username)), h("div", h("b", u.full_name || u.username), h("div.small.faint.ltr", u.username + (u.email ? " · " + u.email : ""))))),
          h("td", h("span.badge" + (u.role_key === "super_admin" ? ".final" : ".outline"), App.loc(u, "role_name"))),
          h("td.num.small", App.fmtDateTime(u.last_login)),
          h("td.num", u.reports_count),
          h("td", u.active ? h("span.badge.pass", t("common.active")) : h("span.badge.na", t("common.inactive"))),
          h("td.actions-cell", h("button.btn.sm", { onclick: () => userModal(u) }, icon("pencil", "sm"), t("common.edit")),
            u.id !== App.state.user.id ? h("button.btn.sm.ghost.icon-only", { title: t("common.delete"), onclick: async () => {
              if (!(await App.confirm({ message: t("users.confirm_delete", { u: u.username }), danger: true }))) return;
              try { await App.del("/api/users/" + u.id); reload(); } catch (e) { App.toast(App.errMsg(e), "err"); }
            } }, icon("trash-2", "sm")) : null)))))));
    } else {
      const permKeys = Object.keys(rs.all_permissions);
      content = h("div.stack",
        h("div.card", h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th", t("users.role")), h("th", t("users.perm_count")), h("th", t("nav.users")), h("th"))),
          h("tbody", roles.map((r) => h("tr", h("td", h("b", App.loc(r)), r.is_system ? h("span.badge.outline", { style: { marginInlineStart: "8px" } }, t("users.system")) : null),
            h("td.num", r.permissions.length + " / " + permKeys.length), h("td.num", r.users_count),
            h("td.actions-cell", h("button.btn.sm", { onclick: () => roleModal(r) }, icon("pencil", "sm"), t("common.edit")),
              !r.is_system && r.key !== "super_admin" ? h("button.btn.sm.ghost.icon-only", { onclick: async () => {
                if (!(await App.confirm({ message: t("users.confirm_delete_role"), danger: true }))) return;
                try { await App.del("/api/roles/" + r.id); reload(); } catch (e) { App.toast(App.errMsg(e), "err"); }
              } }, icon("trash-2", "sm")) : null))))))),
        h("div.card", h("div.card-head", h("h3", t("users.matrix"))), h("div.table-wrap", h("table.tbl.compact.perm-matrix",
          h("thead", h("tr", h("th", t("users.permission")), roles.map((r) => h("th", App.loc(r))))),
          h("tbody", permKeys.map((pk) => h("tr", h("td.small", t("perm." + pk)), roles.map((r) => h("td", r.permissions.includes(pk) ? icon("check", "sm spec-ok") : h("span.faint", "·"))))))))));
    }
    App.renderPage(t("nav.users"),
      App.pageHead(t("nav.users"), "users", tab === "users" ? [h("button.btn.primary", { onclick: () => userModal(null) }, icon("plus"), t("users.new"))] : [h("button.btn.primary", { onclick: () => roleModal(null) }, icon("plus"), t("users.new_role"))], t("users.sub")),
      h("div.tabs", h("button" + (tab === "users" ? ".on" : ""), { onclick: () => App.go("#/users") }, icon("users", "sm"), t("nav.users")), h("button" + (tab === "roles" ? ".on" : ""), { onclick: () => App.go("#/users?tab=roles") }, icon("shield-check", "sm"), t("users.roles"))),
      content);
  }, { perm: "users.manage" });
})();
