/* ڕێکخستنەکان */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;

  App.route("/settings", async (p, q) => {
    const manage = App.can("settings.manage");
    const tab = q.tab || (manage ? "general" : "account");
    const s = Object.assign({}, (await App.get("/api/settings")).settings);
    const tabs = (manage ? ["general", "reports", "appearance", "network"] : ["appearance"]).concat(["account", "about"]);
    const changed = {};
    const bind = (k, attrs) => h("input", Object.assign({ type: "text", value: s[k] ?? "", oninput: (e) => { changed[k] = s[k] = e.target.dataset.num ? Number(App.latinNumber(e.target.value)) : e.target.value; } }, attrs || {}));
    const sw = (k, label) => App.switchEl(!!s[k], (v) => (changed[k] = s[k] = v), label);
    const saveBtn = () => h("div.mt", h("button.btn.primary", { onclick: async () => {
      try {
        const r = await App.put("/api/settings", changed);
        Object.assign(App.state.settings, r.settings);
        App.applyTheme();
        App.toast(t("common.saved"));
        App.rebuildShell();
        App.render();
      } catch (e) { App.toast(App.errMsg(e), "err"); }
    } }, icon("save"), t("common.save")));

    let content;
    if (tab === "general") {
      const logoBox = h("div.row");
      const renderLogo = () => {
        App.add(App.clear(logoBox), 
          h("div.brand-logo", { style: { width: "64px", height: "64px", borderRadius: "12px" } }, App.state.settings.has_logo ? h("img", { src: "/api/branding/logo?" + Date.now() }) : icon("image", "lg")),
          h("label.btn", icon("upload"), t("settings.upload_logo"), h("input", { type: "file", accept: "image/png,image/jpeg,image/webp", class: "hidden", onchange: async (e) => {
            const fd = new FormData(); fd.append("file", e.target.files[0]);
            try { await App.upload("/api/branding/logo", fd); App.state.settings.has_logo = true; renderLogo(); App.rebuildShell(); App.render(); App.toast(t("common.saved")); } catch (ex) { App.toast(App.errMsg(ex), "err"); }
          } })),
          App.state.settings.has_logo ? h("button.btn.ghost.danger-ghost", { onclick: async () => { await App.del("/api/branding/logo"); App.state.settings.has_logo = false; renderLogo(); App.rebuildShell(); App.render(); } }, icon("trash-2"), t("common.remove")) : null);
      };
      renderLogo();
      content = h("div.card", h("div.card-body", h("div.form-grid",
        App.field(t("settings.lab_name") + " — " + t("lang.ku"), bind("lab_name_ku", { dir: "rtl" }), { cls: "w-third" }),
        App.field(t("settings.lab_name") + " — " + t("lang.en"), bind("lab_name_en", { dir: "ltr" }), { cls: "w-third" }),
        App.field(t("settings.lab_name") + " — " + t("lang.ar"), bind("lab_name_ar", { dir: "rtl" }), { cls: "w-third" }),
        App.field(t("settings.logo"), logoBox, { cls: "w-full", hint: t("settings.logo_hint") }),
        App.field(t("settings.address"), bind("lab_address"), { cls: "w-full" }),
        App.field(t("settings.phone"), bind("lab_phone", { class: "ltr" }), { cls: "w-half" }),
        App.field(t("settings.email"), bind("lab_email", { class: "ltr" }), { cls: "w-half" }),
        App.field(t("settings.engineer_name"), bind("engineer_name"), { cls: "w-half", hint: t("settings.engineer_hint") }),
        App.field(t("settings.engineer_title"), bind("engineer_title"), { cls: "w-half" }),
        App.field(t("settings.report_footer"), bind("report_footer"), { cls: "w-full", hint: t("settings.footer_hint") })), saveBtn()));
    } else if (tab === "reports") {
      const preview = h("code.ltr");
      const upd = () => {
        const fmt = s.report_no_format || "{CODE}-{YYYY}-{SEQ}";
        const d = new Date();
        preview.textContent = fmt.replace("{CODE}", "CUBE").replace("{PROJECT}", "TA").replace("{YYYY}", d.getFullYear()).replace("{YY}", String(d.getFullYear()).slice(2)).replace("{MM}", String(d.getMonth() + 1).padStart(2, "0")).replace("{SEQ}", "1".padStart(s.report_seq_digits || 4, "0"));
      };
      const fmtInp = bind("report_no_format", { class: "ltr mono" });
      fmtInp.addEventListener("input", upd);
      const digits = bind("report_seq_digits", { inputmode: "numeric", class: "num", dataset: { num: "1" } });
      digits.addEventListener("input", upd);
      upd();
      content = h("div.card", h("div.card-body", h("div.form-grid",
        App.field(t("settings.no_format"), fmtInp, { cls: "w-half", hint: t("settings.no_format_hint") }),
        App.field(t("settings.seq_digits"), digits, { cls: "w-third" }),
        h("div.field.w-full", h("div.row", h("span.muted", t("common.preview") + ":"), preview)),
        h("div.field.w-full", h("div.stack",
          sw("report_seq_reset_yearly", t("settings.reset_yearly")),
          sw("auto_result", t("settings.auto_result")),
          sw("lock_final_reports", t("settings.lock_final")),
          sw("auto_case_on_fail", t("settings.auto_case")))),
        App.field(t("settings.page_size"), bind("page_size", { inputmode: "numeric", class: "num", dataset: { num: "1" } }), { cls: "w-third" }),
        App.field(t("settings.max_upload"), h("div.input-group", bind("max_upload_mb", { inputmode: "numeric", class: "num", dataset: { num: "1" } }), h("span.addon", "MB")), { cls: "w-third" })), saveBtn()));
    } else if (tab === "appearance") {
      let theme;
      try { theme = localStorage.getItem("lab.theme") || s.theme; } catch (e) { theme = s.theme; }
      content = h("div.card", h("div.card-body.stack",
        h("div", h("label.lbl", t("settings.language")), h("div.btn-group", Object.keys(App.LANGS).map((l) => h("button.btn" + (App.state.lang === l ? ".on" : ""), { onclick: async () => {
          App.setLang(l); await App.put("/api/me", { lang: l }); App.state.user.lang = l; App.rebuildShell(); App.render();
        } }, App.LANGS[l].name)))),
        h("div", h("label.lbl", t("settings.theme")), h("div.btn-group", ["light", "dark", "auto"].map((th) => h("button.btn" + (theme === th ? ".on" : ""), { onclick: () => {
          try { localStorage.setItem("lab.theme", th); } catch (e) {}
          if (manage) changed.theme = th;
          App.applyTheme(); App.render();
        } }, t("settings.theme_" + th))))),
        manage ? h("div", h("label.lbl", t("settings.accent")), h("div.row.wrap.gap-sm", App.C.palette.slice(0, 10).map((c) => h("button", { type: "button", onclick: () => { changed.accent = s.accent = c; document.documentElement.style.setProperty("--accent", c); }, style: { width: "30px", height: "30px", borderRadius: "8px", border: s.accent === c ? "3px solid var(--text)" : 0, background: c, cursor: "pointer" } })),
          h("input", { type: "color", value: s.accent || "#2563eb", oninput: (e) => { changed.accent = s.accent = e.target.value; document.documentElement.style.setProperty("--accent", e.target.value); } }))) : null,
        manage ? h("div", h("label.lbl", t("settings.default_lang")), App.select(Object.keys(App.LANGS).map((l) => ({ value: l, label: App.LANGS[l].name })), s.default_lang, { style: { maxWidth: "240px" }, onchange: (e) => (changed.default_lang = e.target.value) }), h("div.hint", t("settings.default_lang_hint"))) : null,
        manage ? saveBtn() : null));
    } else if (tab === "network") {
      const n = await App.get("/api/network");
      const urls = n.ips.map((ip) => `http://${ip}:${n.running_lan ? n.port : s.lan_port}/`);
      content = h("div.grid.c2",
        h("div.card", h("div.card-head", h("h3", icon("globe", "sm"), t("net.status"))), h("div.card-body.stack",
          h("div.alert." + (n.running_lan ? "ok" : "info"), icon(n.running_lan ? "circle-check" : "info"), n.running_lan ? t("net.running") : t("net.local_only")),
          n.running_lan ? h("div", h("div.small.muted", t("net.addresses")), urls.map((u) => h("div", h("code.ltr", { style: { fontSize: "15px" } }, u)))) : null,
          h("div.small.muted", t("net.hostname") + ": ", h("code", n.hostname)),
          h("div.alert.info", icon("info"), h("div.small", t("net.mobile"))))),
        h("div.card", h("div.card-head", h("h3", icon("settings", "sm"), t("net.settings"))), h("div.card-body.stack",
          sw("lan_enabled", t("net.enable")),
          App.field(t("net.port"), bind("lan_port", { inputmode: "numeric", class: "num", dataset: { num: "1" }, style: { maxWidth: "160px" } }), { hint: t("net.port_hint") }),
          App.field(t("net.public_url"), bind("public_base_url", { class: "ltr", placeholder: urls[0] || "http://192.168.1.10:8765" }), { hint: t("net.public_url_hint") }),
          h("div.alert.warn", icon("alert-triangle"), h("div.small", t("net.restart"))),
          saveBtn())),
        h("div.card.span-all", h("div.card-head", h("h3", icon("info", "sm"), t("net.howto_title"))), h("div.card-body", h("ol", { style: { margin: 0, paddingInlineStart: "20px", lineHeight: 2 } },
          ["net.step1", "net.step2", "net.step3", "net.step4", "net.step5"].map((k) => h("li", t(k)))))));
    } else if (tab === "account") {
      const u = App.state.user;
      const name = h("input", { type: "text", value: u.full_name || "" });
      const cur = h("input", { type: "password", autocomplete: "current-password" });
      const nw = h("input", { type: "password", autocomplete: "new-password" });
      const nw2 = h("input", { type: "password", autocomplete: "new-password" });
      content = h("div.grid.c2",
        h("div.card", h("div.card-head", h("h3", icon("user", "sm"), t("settings.profile"))), h("div.card-body.stack",
          h("div.row", h("span.avatar", { style: { width: "48px", height: "48px", fontSize: "18px" } }, App.initials(u.full_name || u.username)), h("div", h("b", u.username), h("div.small.muted", App.loc(u, "role_name")))),
          App.field(t("users.full_name"), name),
          h("div", h("button.btn.primary", { onclick: async () => { const r = await App.put("/api/me", { full_name: name.value }); App.state.user = r.user; App.rebuildShell(); App.toast(t("common.saved")); App.render(); } }, t("common.save"))))),
        h("div.card", h("div.card-head", h("h3", icon("key-round", "sm"), t("settings.change_password"))), h("div.card-body.stack",
          App.field(t("settings.current_password"), cur), App.field(t("settings.new_password"), nw, { hint: t("auth.password_hint") }), App.field(t("auth.password_repeat"), nw2),
          h("div", h("button.btn.primary", { onclick: async () => {
            if (nw.value !== nw2.value) return App.toast(t("err.password_mismatch"), "err");
            try { await App.post("/api/me/password", { current: cur.value, new: nw.value }); cur.value = nw.value = nw2.value = ""; App.toast(t("settings.password_changed")); }
            catch (e) { App.toast(App.errMsg(e), "err"); }
          } }, t("settings.change_password"))))));
    } else {
      const meta = await App.get("/api/meta");
      content = h("div.card", h("div.card-body", h("table.kv-table", h("tbody",
        h("tr", h("td", t("app.name")), h("td", t("app.full_name"))),
        h("tr", h("td", t("app.version")), h("td.num", meta.version)),
        h("tr", h("td", t("settings.schema")), h("td.num", meta.schema)),
        h("tr", h("td", t("settings.data_dir")), h("td", h("code.ltr", meta.data_dir))),
        h("tr", h("td", t("settings.shortcuts")), h("td", h("div", h("kbd", "Ctrl K"), " ", t("settings.sc_search")), h("div", h("kbd", "Ctrl S"), " ", t("settings.sc_save"))))))));
    }
    App.renderPage(t("nav.settings"), App.pageHead(t("nav.settings"), "settings"),
      h("div.tabs", tabs.map((k) => h("button" + (tab === k ? ".on" : ""), { onclick: () => App.go("#/settings?tab=" + k) }, t("settings.tab_" + k)))), content);
  }, { nav: "/settings" });
})();
