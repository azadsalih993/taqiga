/* شیکاری — KPI، هێڵکارییەکان، شیکاری ئاماری بۆ هەر خانەیەکی ژمارەیی */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon, C = App.C;

  App.route("/analytics", async (p, q) => {
    const f = { date_from: q.date_from || "", date_to: q.date_to || "", test_type_id: q.test_type_id || "", project_id: q.project_id || "", tag_id: q.tag_id || "", field: q.field || "" };
    const charts = [];
    const kill = () => { charts.forEach((c) => c.destroy()); charts.length = 0; };
    const box = h("div");
    const fieldBox = h("div");

    const typeSel = App.select([{ value: "", label: t("common.all") }].concat(App.state.types.map((x) => ({ value: x.id, label: App.loc(x) }))), f.test_type_id, { onchange: (e) => { f.test_type_id = e.target.value; f.field = ""; load(); } });
    const projSel = App.select([{ value: "", label: t("common.all") }].concat(App.state.projects.map((x) => ({ value: x.id, label: x.name }))), f.project_id, { onchange: (e) => { f.project_id = e.target.value; load(); } });
    const tagSel = App.select([{ value: "", label: t("common.all") }].concat(App.state.tags.map((x) => ({ value: x.id, label: App.loc(x) }))), f.tag_id, { onchange: (e) => { f.tag_id = e.target.value; load(); } });
    const dF = h("input", { type: "date", value: f.date_from, onchange: (e) => { f.date_from = e.target.value; load(); } });
    const dT = h("input", { type: "date", value: f.date_to, onchange: (e) => { f.date_to = e.target.value; load(); } });
    const filters = h("div.card", h("div.filter-panel", { style: { borderBottom: 0, background: "transparent" } },
      App.field(t("report.test_type"), typeSel), App.field(t("report.project"), projSel), App.field(t("nav.tags"), tagSel),
      h("div", h("label.lbl", t("reports.quick_dates")), C.datePresets((a, b) => { f.date_from = dF.value = a; f.date_to = dT.value = b; load(); })),
      App.field(t("reports.date_from"), dF), App.field(t("reports.date_to"), dT)));

    async function load() {
      App.setQuery(f);
      kill();
      App.clear(box).appendChild(App.loading());
      const d = await App.get("/api/analytics/summary", f);
      const kpi = (ic, tone, v, l) => h("div.card.kpi", h("div.kpi-icon.tone-" + tone, icon(ic)), h("div", h("div.kpi-val.num", v), h("div.kpi-label", l)));
      const cv = () => h("canvas");
      const [c1, c2, c3, c4, c5] = [cv(), cv(), cv(), cv(), cv()];
      const card = (title, ic, canvas, cls) => h("div.card" + (cls ? "." + cls : ""), h("div.card-head", h("h3", icon(ic, "sm"), title)), h("div.card-body", h("div.chart-box", canvas)));
      App.add(App.clear(box), 
        h("div.grid.c5",
          kpi("file-text", "blue", d.total, t("dash.total_reports")),
          kpi("circle-check", "green", d.by_result.pass || 0, t("result.pass")),
          kpi("circle-x", "red", d.by_result.fail || 0, t("result.fail")),
          kpi("hourglass", "amber", (d.by_result.pending || 0) + (d.by_result.na || 0), t("result.pending")),
          kpi("sigma", "slate", d.pass_rate == null ? "—" : d.pass_rate + "%", t("dash.pass_rate"))),
        h("div.grid", { style: { gridTemplateColumns: "2fr 1fr", marginTop: "16px" } }, card(t("dash.monthly"), "bar-chart-3", c1), card(t("dash.results"), "circle-check", c2)),
        h("div.grid.c2", { style: { marginTop: "16px" } }, card(t("analytics.by_type"), "flask-conical", c3), card(t("analytics.by_project"), "building-2", c4)),
        h("div.grid.c2", { style: { marginTop: "16px" } }, card(t("analytics.by_tag"), "tags", c5),
          h("div.card", h("div.card-head", h("h3", icon("users", "sm"), t("analytics.by_user"))), h("div.card-body.tight", h("table.tbl.compact", h("tbody", d.by_user.map((u) => h("tr", h("td", u.name || "—"), h("td.num", u.n))))))),
        ),
        h("div.card", { style: { marginTop: "16px" } }, h("div.card-head", h("h3", icon("building-2", "sm"), t("analytics.suppliers")), h("div.actions.small.muted", t("analytics.suppliers_sub"))),
          d.by_supplier.length ? h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th", t("report.supplier")), h("th", t("report.test_type")), h("th", t("analytics.count")),
            h("th", t("result.pass")), h("th", t("result.fail")), h("th", t("dash.pass_rate")), h("th", t("analytics.avg_pct_spec")))),
            h("tbody", d.by_supplier.slice().sort((a, b) => (a.pass_rate ?? 101) - (b.pass_rate ?? 101)).map((x) => h("tr", { style: x.pass_rate != null && x.pass_rate < 80 ? { background: "color-mix(in srgb, var(--bad-soft) 55%, transparent)" } : null },
              h("td", h("b", x.supplier), h("a.small", { href: "#/reports?q=" + encodeURIComponent(x.supplier), style: { marginInlineStart: "8px" } }, t("common.view"))),
              h("td.small.ltr", (x.type_code || "").split("~")[0]), h("td.num", x.n), h("td.num", x.pass || 0), h("td.num", x.fail ? h("b.spec-bad", x.fail) : 0),
              h("td", x.pass_rate == null ? "—" : h("div.row.gap-sm", h("div.progress", { style: { width: "90px" } }, h("div", { style: { width: x.pass_rate + "%", background: x.pass_rate < 80 ? "var(--bad)" : "var(--ok)" } })), h("span.num.small", x.pass_rate + "%"))),
              h("td.num", x.avg_strength_pct != null ? x.avg_strength_pct + "%" : "—"))))))
            : h("div.card-body.small.muted", t("analytics.no_suppliers"))));
      const m = d.monthly;
      const rtl = App.isRTL();
      const axes = (stacked, horizontal) => ({ x: { stacked, grid: { display: false }, reverse: rtl && !horizontal, beginAtZero: true, ticks: { precision: 0 } }, y: { stacked, beginAtZero: true, ticks: { precision: 0 }, position: rtl ? "right" : "left" } });
      charts.push(App.chart(c1, { type: "bar", data: { labels: m.months, datasets: [
        { label: t("result.pass"), data: m.pass, backgroundColor: App.COLORS.pass, borderRadius: 4 },
        { label: t("result.fail"), data: m.fail, backgroundColor: App.COLORS.fail, borderRadius: 4 },
        { label: t("result.pending"), data: m.pending.map((x, i) => x + m.na[i]), backgroundColor: App.COLORS.pending, borderRadius: 4 }] }, options: { scales: axes(true) } }));
      const rk = ["pass", "fail", "pending", "na"];
      charts.push(App.chart(c2, { type: "doughnut", data: { labels: rk.map((k) => t("result." + k)), datasets: [{ data: rk.map((k) => d.by_result[k] || 0), backgroundColor: rk.map((k) => App.COLORS[k]), borderWidth: 0 }] }, options: { cutout: "65%" } }));
      const hbar = (canvas, items, label) => App.chart(canvas, { type: "bar", data: { labels: items.map(label), datasets: [
        { label: t("result.pass"), data: items.map((x) => x.pass || 0), backgroundColor: App.COLORS.pass, borderRadius: 4 },
        { label: t("result.fail"), data: items.map((x) => x.fail || 0), backgroundColor: App.COLORS.fail, borderRadius: 4 },
        { label: t("common.other"), data: items.map((x) => x.n - (x.pass || 0) - (x.fail || 0)), backgroundColor: App.COLORS.na, borderRadius: 4 }] },
        options: { indexAxis: "y", scales: { x: { stacked: true, beginAtZero: true, ticks: { precision: 0 }, reverse: rtl }, y: { stacked: true, position: rtl ? "right" : "left" } } } });
      charts.push(hbar(c3, d.by_type, (x) => App.loc(x)));
      charts.push(hbar(c4, d.by_project, (x) => x.name));
      charts.push(App.chart(c5, { type: "bar", data: { labels: d.by_tag.map((x) => App.loc(x)), datasets: [{ label: t("nav.reports"), data: d.by_tag.map((x) => x.n), backgroundColor: d.by_tag.map((x) => x.color), borderRadius: 4 }] }, options: { plugins: { legend: { display: false } }, scales: axes(false) } }));
      loadFieldSection();
    }

    /* --- شیکاری خانە --- */
    async function loadFieldSection() {
      App.clear(fieldBox);
      const card = h("div.card", { style: { marginTop: "16px" } }, h("div.card-head", h("h3", icon("sigma", "sm"), t("analytics.field_title")), h("div.actions.small.muted", t("analytics.field_sub"))));
      fieldBox.appendChild(card);
      const body = h("div.card-body");
      card.appendChild(body);
      if (!f.test_type_id) { body.appendChild(h("div.alert.info", icon("info"), t("analytics.pick_type"))); return; }
      const nf = (await App.get("/api/analytics/numeric-fields", { test_type_id: f.test_type_id })).items;
      if (!nf.length) { body.appendChild(h("div.faint", t("analytics.no_numeric"))); return; }
      if (!f.field || !nf.some((x) => x.key === f.field)) f.field = nf[0].key;
      const sel = App.select(nf.map((x) => ({ value: x.key, label: (x.table ? App.lbl(x.table) + " › " : "") + App.lbl(x) + (x.unit ? " (" + x.unit + ")" : "") + (x.table ? " — " + t("analytics.avg_per_report") : "") })), f.field, { onchange: (e) => { f.field = e.target.value; App.setQuery(f); loadFieldSection(); } });
      body.appendChild(h("div.row.mb", h("div", { style: { minWidth: "320px" } }, sel)));
      const d = await App.get("/api/analytics/field", Object.assign({}, f, { field: f.field }));
      const s = d.stats;
      const meta = nf.find((x) => x.key === f.field) || {};
      const u = meta.unit ? " " + meta.unit : "";
      if (!s.count) { body.appendChild(App.empty("sigma", t("analytics.no_data"))); return; }
      const mini = (k, v) => h("div.stat-mini", h("div.k", k), h("div.v.num", v));
      body.appendChild(h("div.grid", { style: { gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))", gap: "10px" } },
        mini(t("analytics.count"), s.count), mini(t("analytics.mean"), App.fmtNum(s.mean) + u), mini(t("analytics.stdev"), App.fmtNum(s.stdev)),
        mini(t("analytics.min"), App.fmtNum(s.min) + u), mini(t("analytics.max"), App.fmtNum(s.max) + u), mini(t("analytics.median"), App.fmtNum(s.median) + u),
        mini("CV", s.cv == null ? "—" : s.cv + "%"), mini(t("analytics.characteristic"), s.characteristic == null ? "—" : App.fmtNum(s.characteristic) + u),
        d.spec_min != null ? mini(t("analytics.below_spec") + " (< " + d.spec_min + ")", s.below_spec) : null,
        d.spec_max != null ? mini(t("analytics.above_spec") + " (> " + d.spec_max + ")", s.above_spec) : null));
      const tr = s.trend || {};
      body.appendChild(h("div.row.wrap.mt", { style: { gap: "8px" } },
        h("span.badge." + (tr.direction === "down" ? "fail" : tr.direction === "up" ? "pass" : "na"), icon(tr.direction === "down" ? "arrow-down" : tr.direction === "up" ? "arrow-up" : "info", "sm"),
          t("analytics.trend") + ": " + t("analytics.trend_" + (tr.direction || "na"))),
        tr.recent_mean != null ? h("span.badge.outline", t("analytics.recent_mean") + ": " + App.fmtNum(tr.recent_mean) + u) : null));
      (tr.warnings || []).forEach((w) => body.appendChild(h("div.alert.warn", { style: { marginTop: "8px" } }, icon("alert-triangle"), t("analytics.w_" + w))));
      const lc = h("canvas"), hc = h("canvas");
      body.appendChild(h("div.grid", { style: { gridTemplateColumns: "2fr 1fr", marginTop: "16px" } }, h("div.chart-box.lg", lc), h("div.chart-box.lg", hc)));
      const lines = [{ label: App.lbl(meta), data: d.series.map((x) => x.value), borderColor: App.COLORS.total, backgroundColor: App.COLORS.total, tension: .25, pointRadius: 3,
        pointBackgroundColor: d.series.map((x) => (d.spec_min != null && x.value < d.spec_min) || (d.spec_max != null && x.value > d.spec_max) ? App.COLORS.fail : App.COLORS.total) }];
      lines.push({ label: t("analytics.mean"), data: d.series.map(() => s.mean), borderColor: "#94a3b8", borderDash: [4, 4], pointRadius: 0 });
      if (s.moving_avg) lines.push({ label: t("analytics.moving_avg"), data: s.moving_avg, borderColor: "#9333ea", borderWidth: 2.5, pointRadius: 0, tension: .3 });
      if (d.spec_min != null) lines.push({ label: t("types.spec_min"), data: d.series.map(() => d.spec_min), borderColor: App.COLORS.fail, borderDash: [6, 3], pointRadius: 0 });
      if (d.spec_max != null) lines.push({ label: t("types.spec_max"), data: d.series.map(() => d.spec_max), borderColor: App.COLORS.pending, borderDash: [6, 3], pointRadius: 0 });
      charts.push(App.chart(lc, { type: "line", data: { labels: d.series.map((x) => x.date + " · " + x.report_no), datasets: lines },
        options: { onClick: (e, els) => { const el = els.find((x) => x.datasetIndex === 0); if (el) App.go("#/reports/" + d.series[el.index].id); },
          scales: { x: { reverse: App.isRTL(), ticks: { callback: function (v) { return this.getLabelForValue(v).split(" · ")[0]; }, maxRotation: 0, autoSkip: true } }, y: { position: App.isRTL() ? "right" : "left" } } } }));
      const he = s.histogram;
      charts.push(App.chart(hc, { type: "bar", data: { labels: he.counts.map((_, i) => App.fmtNum(he.edges[i]) + "–" + App.fmtNum(he.edges[i + 1])), datasets: [{ label: t("analytics.distribution"), data: he.counts, backgroundColor: App.COLORS.total, borderRadius: 3 }] },
        options: { plugins: { legend: { display: false } }, scales: { x: { reverse: App.isRTL() }, y: { beginAtZero: true, ticks: { precision: 0 }, position: App.isRTL() ? "right" : "left" } } } }));
    }

    App.renderPage(t("nav.analytics"), App.pageHead(t("nav.analytics"), "bar-chart-3", null, t("analytics.sub")), filters, h("div", { style: { marginTop: "16px" } }, box), fieldBox);
    window.addEventListener("hashchange", kill, { once: true });
    load();
  }, { perm: "analytics.view" });
})();
