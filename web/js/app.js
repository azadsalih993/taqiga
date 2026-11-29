/* ==========================================================================
   چوارچێوەی سەرەکی — sidebar, topbar, login, boot
   بۆ زیادکردنی بەشێکی نوێ لە لیستی لاتەنیشت: لە NAV زیادی بکە.
   ========================================================================== */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;

  // [hash, icon, i18n key, permission, group]
  const NAV = [
    ["#/new", "plus", "nav.new_test", "reports.create", "main", "primary-action"],
    ["#/dashboard", "layout-dashboard", "nav.dashboard", "dashboard.view", "main"],
    ["#/pours", "hourglass", "nav.pours", "cases.view", "main"],
    ["#/reports", "file-text", "nav.reports", "reports.view", "main"],
    ["#/analytics", "bar-chart-3", "nav.analytics", "analytics.view", "main"],
    ["#/monthly", "calendar", "nav.monthly", "reports.view", "main"],
    ["#/verify", "shield-check", "nav.verify", "reports.view", "main"],
    ["#/import", "file-up", "nav.import", "import.use", "main"],
    ["#/projects", "building-2", "nav.projects", "projects.view", "catalog"],
    ["#/test-types", "flask-conical", "nav.test_types", "testtypes.manage", "catalog"],
    ["#/tags", "tags", "nav.tags", "tags.manage", "catalog"],
    ["#/lists", "list-checks", "nav.lists", "tags.manage", "catalog"],
    ["#/criteria", "shield-check", "nav.criteria", ["criteria.manage", "testtypes.manage"], "catalog"],
    ["#/backup", "database-backup", "nav.backup", ["backup.create", "backup.restore"], "system"],
    ["#/users", "users", "nav.users", "users.manage", "system"],
    ["#/audit", "scroll-text", "nav.audit", "audit.view", "system"],
    ["#/trash", "trash-2", "nav.trash", "reports.restore", "system"],
    ["#/settings", "settings", "nav.settings", null, "system"],
  ];
  App.NAV = NAV;

  async function loadIcons() {
    const r = await fetch("/static/img/icons.svg");
    const div = document.createElement("div");
    div.innerHTML = await r.text();
    document.body.prepend(div.firstElementChild);
  }

  function applyTheme() {
    const s = App.state.settings;
    let theme = localStorage.getItem("lab.theme") || s.theme || "light";
    if (theme === "auto") theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    document.documentElement.dataset.theme = theme;
    if (s.accent) document.documentElement.style.setProperty("--accent", s.accent);
  }
  App.applyTheme = applyTheme;

  function brand() {
    const s = App.state.settings;
    return h("div.brand",
      h("div.brand-logo", s.has_logo ? h("img", { src: "/api/branding/logo?" + Date.now(), alt: "" }) : icon("flask-conical")),
      h("div.grow", { style: { minWidth: 0 } }, h("div.brand-name.ellipsis", App.loc(s, "lab_name")), h("div.brand-sub", t("app.subtitle"))),
      h("button.collapse-btn", { type: "button", title: t("app.collapse_nav"), onclick: () => App.toggleNav() }, icon("chevron-left", "sm")));
  }
  // بچووککردنەوەی لاتەنیشت — لە localStorage دەمێنێتەوە
  App.toggleNav = function (force) {
    const on = force != null ? force : !document.body.classList.contains("nav-collapsed");
    document.body.classList.toggle("nav-collapsed", on);
    try { localStorage.setItem("lab.navCollapsed", on ? "1" : "0"); } catch (e) {}
  };
  try { if (localStorage.getItem("lab.navCollapsed") === "1") document.body.classList.add("nav-collapsed"); } catch (e) {}

  function shell() {
    const u = App.state.user;
    const nav = h("nav.nav");
    let group = null;
    for (const [href, ic, key, perm, grp, cls] of NAV) {
      if (perm && ![].concat(perm).some(App.can)) continue;
      if (grp !== group && grp !== "main") nav.appendChild(h("div.nav-group", t("nav.group_" + grp)));
      group = grp;
      nav.appendChild(h("a" + (cls ? "." + cls : ""), { href, title: t(key), dataset: { nav: href.slice(1) } }, icon(ic), h("span", t(key)),
        href === "#/pours" ? h("span.badge-count.hidden#pours-badge") : null));
    }
    const status = h("div.sidebar-foot", h("span.dot.ok#backup-dot"), h("span#backup-status.ellipsis", t("app.version") + " " + (App.version || "")));
    const search = h("input", { type: "search", placeholder: t("app.search_placeholder"), id: "global-search" });
    search.addEventListener("keydown", (e) => { if (e.key === "Enter") { App.go("#/reports?q=" + encodeURIComponent(search.value.trim())); } });

    const langBtn = App.dropdown(h("button.btn.ghost.sm", { title: t("settings.language") }, icon("globe", "sm"), App.LANGS[App.state.lang].name),
      Object.keys(App.LANGS).map((l) => ({ label: App.LANGS[l].name, onClick: () => switchLang(l) })));
    const themeBtn = h("button.btn.ghost.icon-only", { title: t("settings.theme"), onclick: () => {
      const cur = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      try { localStorage.setItem("lab.theme", cur); } catch (e) {}
      applyTheme();
      App.clear(themeBtn).appendChild(icon(cur === "dark" ? "sun" : "moon"));
    } }, icon(document.documentElement.dataset.theme === "dark" ? "sun" : "moon"));
    const userBtn = App.dropdown(h("button.btn.ghost", { style: { paddingInline: "6px" } }, h("span.avatar", App.initials(u.full_name || u.username)),
      h("span.ellipsis", { style: { maxWidth: "140px" } }, u.full_name || u.username)), [
      { label: h("span", h("b", u.full_name || u.username), h("div.small.muted", App.loc(u, "role_name"))), icon: "user", onClick: () => App.go("#/settings?tab=account") },
      "-",
      { label: t("settings.change_password"), icon: "key-round", onClick: () => App.go("#/settings?tab=account") },
      App.isAndroidApp() ? { label: t("app.change_server"), icon: "globe", onClick: () => window.LabAndroid.changeServer() } : null,
      { label: t("auth.logout"), icon: "log-out", danger: true, onClick: logout },
    ]);

    const root = h("div.app",
      h("aside.sidebar", brand(), nav, status),
      h("div.backdrop-nav", { onclick: () => document.body.classList.remove("nav-open") }),
      h("div.main",
        h("header.topbar",
          h("button.btn.ghost.icon-only.menu-btn", { onclick: () => document.body.classList.toggle("nav-open"), "aria-label": "menu" }, icon("menu")),
          h("button.btn.ghost.icon-only.desk-menu-btn", { title: t("app.collapse_nav"), onclick: () => App.toggleNav() }, icon("menu")),
          h("div.page-title#page-title"),
          h("div.search-box", icon("search", "sm"), search, h("kbd", "Ctrl K")),
          h("div.row.gap-sm.lang-switch", langBtn, themeBtn, userBtn)),
        h("main.content#content")));
    const appEl = document.getElementById("app");
    App.clear(appEl).appendChild(root);
    updateBackupStatus();
    App.updateCaseAlerts();
  }

  App.highlightNav = function (path) {
    document.querySelectorAll(".nav a").forEach((a) => {
      const p = a.dataset.nav;
      a.classList.toggle("active", path === p || (p !== "/new" && path.startsWith(p + "/")) || (p === "/new" && path.startsWith("/new")));
    });
  };

  async function updateBackupStatus() {
    if (!(App.can("backup.create") || App.can("backup.restore"))) return;
    try {
      const b = await App.get("/api/backup");
      const dot = document.getElementById("backup-dot"), st = document.getElementById("backup-status");
      if (!dot) return;
      const age = b.last ? (Date.now() - new Date(b.last.replace(" ", "T")).getTime()) / 3600000 : Infinity;
      const critical = (b.db_health && !b.db_health.ok) || b.integrity_alert || (b.damaged || []).length;
      const bad = critical || b.scheduler_error || age > (b.interval_hours || 24) * 2 || b.mirror_failed || !b.offsite || b.clock_problem || b.location_risk;
      dot.className = "dot " + (bad ? (b.last && !critical ? "warn" : "bad") : "ok");
      st.textContent = b.last ? t("backup.last") + ": " + App.fmtDateTime(b.last) : t("backup.never");
      st.title = [b.scheduler_error, b.mirror_failed ? t("safety.mirror_failed") : "", !b.offsite ? t("safety.no_offsite") : "",
        b.db_health && !b.db_health.ok ? t("safety.db_bad") : "", b.integrity_alert ? t("safety.files_changed") : "",
        (b.damaged || []).length ? t("safety.backup_damaged", { n: b.damaged.length }) : "", b.clock_problem ? t("safety.clock") : "",
        b.location_risk ? t("safety.loc_" + b.location_risk) : ""].filter(Boolean).join("\n");
    } catch (e) { /* ignore */ }
  }
  App.updateBackupStatus = updateBackupStatus;

  /** ژمارەی هەڵواسراوەکان لە لیستی لاتەنیشت + پەنجەرەی بیرخستنەوە (ڕۆژانە جارێک) */
  App.updateCaseAlerts = async function (showPopup) {
    if (!App.can("cases.view")) return;
    let a;
    try { a = await App.get("/api/cases/alerts"); } catch (e) { return; }
    const b = document.getElementById("pours-badge");
    if (b) { b.textContent = a.badge; b.classList.toggle("hidden", !a.badge); b.style.background = a.overdue.length ? "var(--bad)" : ""; }
    if (!showPopup || (!a.overdue.length && !a.due.length && !a.action.length && !a.early_low.length)) return;
    const key = "lab.reminded." + App.state.user.id;
    let last = null;
    try { last = localStorage.getItem(key); } catch (e) {}
    if (last === App.today()) return;
    // لە کاتی نووسینی ڕاپۆرت یان کاتێک پەنجەرەیەکی تر کراوەیە، بیرخستنەوە دوادەخرێت بۆ گواستنەوەی داهاتوو
    const { path } = App.parseHash();
    if (document.querySelector(".overlay") || path.startsWith("/new") || /\/edit$/.test(path)) { App.pendingReminder = true; return; }
    App.pendingReminder = false;
    try { localStorage.setItem(key, App.today()); } catch (e) {}
    const line = (c, txt, cls) => h("div.row.between", { style: { padding: "8px 0", borderBottom: "1px dashed var(--border)" } },
      h("div", h("a", { href: "#/pours/" + c.id, onclick: () => md.close() }, h("b.ltr", c.case_no)), " · ", [c.element, c.location, c.project_name].filter(Boolean).join(" · ")),
      h("span.badge." + cls, txt));
    const md = App.modal({ title: t("pours.reminder_title"), body: h("div",
      a.overdue.length ? [h("h3.spec-bad", { style: { margin: "4px 0" } }, t("pours.alert_overdue") + " (" + a.overdue.length + ")"),
        a.overdue.map((c) => line(c, t("pours.days_late", { n: c.days_overdue }), "fail"))] : null,
      a.early_low.length ? [h("h3.spec-bad", { style: { margin: "14px 0 4px" } }, t("pours.alert_early") + " (" + a.early_low.length + ")"),
        a.early_low.map((c) => line(c, t("pours.early_short"), "fail"))] : null,
      a.due.length ? [h("h3", { style: { margin: "14px 0 4px" } }, t("pours.alert_due") + " (" + a.due.length + ")"),
        a.due.map((c) => line(c, c.days_to_due > 0 ? t("pours.in_days", { n: c.days_to_due }) : t("pours.today"), "pending"))] : null,
      a.action.length ? [h("h3", { style: { margin: "14px 0 4px" } }, t("pours.alert_action") + " (" + a.action.length + ")"),
        a.action.map((c) => line(c, t("stage." + c.stage), "draft"))] : null),
      footer: [h("button.btn", { onclick: () => md.close() }, t("common.close")), h("a.btn.primary", { href: "#/pours", onclick: () => md.close() }, t("pours.open_list"))] });
  };

  async function switchLang(l) {
    App.setLang(l);
    try { await App.put("/api/me", { lang: l }); } catch (e) {}
    App.state.user.lang = l;
    shell();
    App.render();
  }

  async function logout() {
    if (App.state.dirty && !(await App.confirm({ title: t("common.unsaved_title"), message: t("common.unsaved_msg"), danger: true }))) return;
    App.state.dirty = false;
    await App.post("/api/logout");
    App.state.user = null;
    App.showLogin();
  }

  /* ---------------- login / setup ---------------- */
  function authLayout(formEl) {
    const s = App.state.settings;
    const langs = h("div.btn-group", Object.keys(App.LANGS).map((l) => h("button.btn.sm" + (App.state.lang === l ? ".on" : ""), { type: "button", onclick: () => { App.setLang(l); App.showLogin(); } }, App.LANGS[l].name)));
    return h("div.auth-wrap",
      h("div.auth-art",
        h("div.row", h("div.brand-logo", { style: { width: "48px", height: "48px", background: "rgba(255,255,255,.15)" } }, s.has_logo ? h("img", { src: "/api/branding/logo" }) : icon("flask-conical", "lg"))),
        h("div", h("h1", App.loc(s, "lab_name")), h("p", t("auth.hero"))),
        h("div.small", { style: { opacity: ".7" } }, "© " + new Date().getFullYear() + " · v" + (App.version || ""))),
      h("div.auth-form", h("div", { style: { width: "100%", maxWidth: "360px" } }, h("div.row.mb", { style: { justifyContent: "flex-end" } }, langs), formEl)));
  }

  App.showLogin = function () {
    document.body.classList.remove("nav-open");
    const err = h("div.alert.err.hidden");
    const user = h("input", { type: "text", name: "username", autocomplete: "username", required: true });
    const pass = h("input", { type: "password", name: "password", autocomplete: "current-password", required: true });
    const btn = h("button.btn.primary.lg", { type: "submit", style: { width: "100%" } }, t("auth.login"));
    const form = h("form.stack", { onsubmit: async (e) => {
      e.preventDefault();
      btn.disabled = true;
      err.classList.add("hidden");
      try {
        const r = await App.post("/api/login", { username: user.value, password: pass.value }, { noAuthRedirect: true });
        App.state.user = r.user;
        if (r.user.lang) App.setLang(r.user.lang);
        await start();
      } catch (ex) {
        err.textContent = ex.status === 429 ? t("err.locked", { s: ex.data.wait }) : App.errMsg(ex);
        err.classList.remove("hidden");
        btn.disabled = false;
      }
    } }, h("div", h("h1", t("auth.welcome")), h("div.muted", t("auth.login_sub"))), err,
      App.field(t("auth.username"), user), App.field(t("auth.password"), pass), btn);
    App.clear(document.getElementById("app")).appendChild(authLayout(form));
    setTimeout(() => user.focus(), 50);
  };

  function showSetup() {
    const err = h("div.alert.err.hidden");
    const f = {
      lab: h("input", { type: "text", value: App.loc(App.state.settings, "lab_name") }),
      name: h("input", { type: "text", placeholder: t("users.full_name") }),
      user: h("input", { type: "text", value: "admin", autocomplete: "username" }),
      pass: h("input", { type: "password", autocomplete: "new-password" }),
      pass2: h("input", { type: "password", autocomplete: "new-password" }),
      token: h("input", { type: "text", class: "ltr", autocomplete: "off" }),
    };
    const form = h("form.stack", { onsubmit: async (e) => {
      e.preventDefault();
      err.classList.add("hidden");
      if (f.pass.value.length < 6) { err.textContent = t("err.password_too_short"); err.classList.remove("hidden"); return; }
      if (f.pass.value !== f.pass2.value) { err.textContent = t("err.password_mismatch"); err.classList.remove("hidden"); return; }
      try {
        const r = await App.post("/api/setup", { setup_token: f.token.value.trim(), username: f.user.value.trim(), password: f.pass.value, full_name: f.name.value, lab_name: f.lab.value, lang: App.state.lang });
        App.state.user = r.user;
        App.state.settings.lab_name_ku = f.lab.value;
        await start();
        App.toast(t("auth.setup_done"));
      } catch (ex) { err.textContent = App.errMsg(ex); err.classList.remove("hidden"); }
    } },
      h("div", h("h1", t("auth.setup_title")), h("div.muted", t("auth.setup_sub"))), err,
      App.state.setupTokenRequired ? App.field(t("auth.setup_token"), f.token, { req: true, hint: t("auth.setup_token_hint") }) : null,
      App.field(t("settings.lab_name"), f.lab), App.field(t("users.full_name"), f.name),
      App.field(t("auth.username"), f.user, { req: true }), App.field(t("auth.password"), f.pass, { req: true, hint: t("auth.password_hint") }),
      App.field(t("auth.password_repeat"), f.pass2, { req: true }),
      h("button.btn.primary.lg", { type: "submit" }, t("auth.create_admin")));
    App.clear(document.getElementById("app")).appendChild(authLayout(form));
  }

  async function start() {
    const s = await App.get("/api/settings");
    Object.assign(App.state.settings, s.settings);
    applyTheme();
    await App.refreshCatalog();
    shell();
    if (!location.hash || location.hash === "#/" || location.hash === "#") {
      location.hash = App.can("dashboard.view") ? "#/dashboard" : "#/reports";
    }
    App.render();
    setTimeout(() => App.updateCaseAlerts(true), 800);
  }
  App.restart = start;
  App.rebuildShell = shell;

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      const s = document.getElementById("global-search");
      if (s) { e.preventDefault(); s.focus(); s.select(); }
    }
  });

  App.boot = async function () {
    await loadIcons();
    let saved = null;
    try { saved = localStorage.getItem("lab.lang"); } catch (e) {}
    const b = await App.get("/api/bootstrap");
    App.version = b.version;
    App.state.settings = b.settings;
    App.setLang(b.user && b.user.lang ? b.user.lang : saved || b.settings.default_lang || "ku");
    applyTheme();
    App.state.setupTokenRequired = !!b.setup_token_required;
    if (b.needs_setup) return showSetup();
    if (!b.user) return App.showLogin();
    App.state.user = b.user;
    await start();
  };
  document.addEventListener("DOMContentLoaded", () => App.boot().catch((e) => {
    document.getElementById("app").innerHTML = '<div style="padding:40px;font-family:sans-serif">Cannot connect to server: ' + App.esc(e.message) + "</div>";
  }));
})();
