/* داشبۆرد */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;

  App.charts = App.charts || {};
  /** دروستکردنی هێڵکاری Chart.js لەگەڵ ڕەنگەکانی ڕووکار */
  App.chart = function (canvas, config) {
    const css = getComputedStyle(document.documentElement);
    Chart.defaults.font.family = "Vazirmatn, Segoe UI, sans-serif";
    Chart.defaults.color = css.getPropertyValue("--text-2").trim();
    Chart.defaults.borderColor = css.getPropertyValue("--border").trim();
    config.options = Object.assign({ responsive: true, maintainAspectRatio: false, animation: { duration: 400 } }, config.options || {});
    config.options.plugins = Object.assign({ legend: { position: "bottom", rtl: App.isRTL(), labels: { usePointStyle: true, boxWidth: 8 } }, tooltip: { rtl: App.isRTL() } }, config.options.plugins || {});
    return new Chart(canvas, config);
  };
  App.COLORS = { pass: "#16a34a", fail: "#dc2626", pending: "#d97706", na: "#94a3b8", total: "#2563eb" };

  App.route("/dashboard", async () => {
    App.renderPage(t("nav.dashboard"), App.loading());
    const d = await App.get("/api/dashboard");
    const decided = (d.by_result.pass || 0) + (d.by_result.fail || 0);
    const rate = decided ? Math.round((d.by_result.pass || 0) / decided * 1000) / 10 : null;
    const kpi = (ic, tone, val, label, href) => h("a.card.kpi", { href: href || null, style: { textDecoration: "none", color: "inherit" } },
      h("div.kpi-icon.tone-" + tone, icon(ic)), h("div", h("div.kpi-val.num", val), h("div.kpi-label", label)));

    const quick = h("div.grid.c4",
      kpi("file-text", "blue", d.total, t("dash.total_reports"), "#/reports"),
      kpi("calendar", "slate", d.this_month, t("dash.this_month"), "#/reports?date_from=" + App.today().slice(0, 8) + "01"),
      kpi("circle-check", "green", rate == null ? "—" : rate + "%", t("dash.pass_rate"), "#/reports?result=pass"),
      kpi("circle-x", "red", d.by_result.fail || 0, t("dash.failed"), "#/reports?result=fail"));

    const typesCard = h("div.card", h("div.card-head", h("h3", icon("flask-conical", "sm"), t("dash.start_test"))),
      h("div.card-body", h("div.grid.c2", { style: { gap: "10px" } },
        App.state.types.filter((x) => x.active && !x.deleted_at).slice(0, 8).map((ty) =>
          h("a.btn", { href: "#/new/" + ty.id, style: { justifyContent: "flex-start", height: "auto", padding: "10px 12px", whiteSpace: "normal", textAlign: "start" } },
            h("span.type-dot", { style: { "--c": ty.color } }), h("span.grow", App.loc(ty)), h("span.faint.small.ltr", ty.code))))));
    if (!App.can("reports.create")) typesCard.classList.add("hidden");

    const monthlyCanvas = h("canvas");
    const resultCanvas = h("canvas");
    const charts = h("div.grid", { style: { gridTemplateColumns: "2fr 1fr" } },
      h("div.card", h("div.card-head", h("h3", icon("bar-chart-3", "sm"), t("dash.monthly"))), h("div.card-body", h("div.chart-box", monthlyCanvas))),
      h("div.card", h("div.card-head", h("h3", t("dash.results"))), h("div.card-body", h("div.chart-box", resultCanvas))));

    const recent = h("div.card", h("div.card-head", h("h3", icon("clock", "sm"), t("dash.recent")), h("div.actions", h("a.btn.sm.ghost", { href: "#/reports" }, t("common.view_all")))),
      d.recent.length ? h("div.table-wrap", h("table.tbl", h("tbody", d.recent.map((r) => h("tr.clickable", { onclick: () => App.go("#/reports/" + r.id) },
        h("td", h("b.ltr", r.report_no), h("div.small.muted", r.project_name || "")),
        h("td", App.typeLabel(r)), h("td.num.muted", App.fmtDate(r.test_date)), h("td", App.resultBadge(r.result)), h("td", App.statusBadge(r.status)))))))
        : App.empty("file-text", t("dash.no_reports"), null, App.can("reports.create") ? h("a.btn.primary", { href: "#/new" }, icon("plus"), t("nav.new_test")) : null));

    const side = h("div.stack");
    if (App.can("cases.view")) {
      try {
        const a = await App.get("/api/cases/alerts");
        const list = [...a.overdue.map((c) => [c, "fail", t("pours.days_late", { n: c.days_overdue })]),
          ...a.early_low.map((c) => [c, "fail", t("pours.early_short")]),
          ...a.due.map((c) => [c, "pending", c.days_to_due > 0 ? t("pours.in_days", { n: c.days_to_due }) : t("pours.today")]),
          ...a.action.map((c) => [c, "draft", t("stage." + c.stage)])].slice(0, 7);
        side.appendChild(h("div.card", h("div.card-head", h("h3", icon("hourglass", "sm" + (a.overdue.length ? " spec-bad" : "")), t("nav.pours")),
          h("div.actions", h("span.badge.outline", t("pours.open_n", { n: a.open })), App.can("cases.manage") ? h("button.btn.sm.icon-only", { title: t("pours.new"), onclick: () => App.pages.pourModal(null, (c) => App.go("#/pours/" + c.id)) }, icon("plus", "sm")) : null)),
          list.length ? h("div.card-body.tight", h("table.tbl.compact", h("tbody", list.map(([c, cls, txt]) => h("tr.clickable", { onclick: () => App.go("#/pours/" + c.id) },
            h("td", h("b.ltr", c.case_no), h("div.small.muted", [c.element, c.location].filter(Boolean).join(" · "))), h("td", h("span.badge." + cls, txt)))))))
            : h("div.card-body.small.muted", t("pours.all_clear"))));
      } catch (e) { /* ignore */ }
    }
    if (d.recent_fails.length) {
      side.appendChild(h("div.card", h("div.card-head", h("h3", icon("alert-triangle", "sm spec-bad"), t("dash.recent_fails"))),
        h("div.card-body.tight", h("table.tbl.compact", h("tbody", d.recent_fails.map((r) => h("tr.clickable", { onclick: () => App.go("#/reports/" + r.id) },
          h("td", h("b.ltr", r.report_no), h("div.small.muted", r.project_name || "")), h("td.num.small.muted", App.fmtDate(r.test_date)))))))));
    }
    if (d.projects.length) {
      side.appendChild(h("div.card", h("div.card-head", h("h3", icon("building-2", "sm"), t("nav.projects"))),
        h("div.card-body.tight", h("table.tbl.compact", h("tbody", d.projects.map((p) => h("tr.clickable", { onclick: () => App.go("#/reports?project_id=" + p.id) },
          h("td", p.name), h("td.num", p.n), h("td", p.fail ? h("span.badge.fail", p.fail) : null))))))));
    }
    if ("last_backup" in d) {
      const age = d.last_backup ? (Date.now() - new Date(d.last_backup.replace(" ", "T")).getTime()) / 3600000 : null;
      side.appendChild(h("a.card.kpi", { href: "#/backup", style: { textDecoration: "none", color: "inherit" } },
        h("div.kpi-icon.tone-" + (d.backup_error || age == null || age > 48 ? "amber" : "green"), icon("database-backup")),
        h("div", h("div", h("b", t("backup.last"))), h("div.small.muted", d.last_backup ? App.fmtDateTime(d.last_backup) : t("backup.never")),
          d.backup_error ? h("div.small.spec-bad", d.backup_error) : null)));
    }

    App.renderPage(t("nav.dashboard"),
      App.pageHead(t("dash.hello", { name: App.state.user.full_name || App.state.user.username }), null,
        App.can("reports.create") ? [h("a.btn.primary", { href: "#/new" }, icon("plus"), t("nav.new_test"))] : null, App.loc(App.state.settings, "lab_name")),
      quick, charts,
      h("div.grid", { style: { gridTemplateColumns: "2fr 1fr", marginTop: "16px" } }, h("div.stack", recent, typesCard), side));

    const m = d.monthly;
    App.chart(monthlyCanvas, { type: "bar", data: { labels: m.months.map(App.fmtMonth), datasets: [
      { label: t("result.pass"), data: m.pass, backgroundColor: App.COLORS.pass, borderRadius: 4, stack: "s" },
      { label: t("result.fail"), data: m.fail, backgroundColor: App.COLORS.fail, borderRadius: 4, stack: "s" },
      { label: t("result.pending"), data: m.pending.map((x, i) => x + (m.na[i] || 0)), backgroundColor: App.COLORS.pending, borderRadius: 4, stack: "s" },
    ] }, options: { scales: { x: { stacked: true, grid: { display: false }, reverse: App.isRTL() }, y: { stacked: true, beginAtZero: true, ticks: { precision: 0 }, position: App.isRTL() ? "right" : "left" } } } });
    const keys = ["pass", "fail", "pending", "na"];
    App.chart(resultCanvas, { type: "doughnut", data: { labels: keys.map((k) => t("result." + k)), datasets: [{ data: keys.map((k) => d.by_result[k] || 0), backgroundColor: keys.map((k) => App.COLORS[k]), borderWidth: 0 }] }, options: { cutout: "68%" } });
  }, { perm: "dashboard.view" });
})();
