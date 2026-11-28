/* ڕاپۆرتی مانگانەی سەرپەرشتیار — بۆ چاپ / PDF */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon;

  App.route("/monthly", async (p, q) => {
    const f = { month: q.month || App.today().slice(0, 7), project_id: q.project_id || "" };
    const box = h("div");
    const monthInp = App.monthInput(f.month, (v) => { f.month = v; load(); });
    const proj = App.select([{ value: "", label: t("monthly.all_projects") }].concat(App.state.projects.map((x) => ({ value: x.id, label: x.name }))), f.project_id,
      { style: { maxWidth: "300px" }, onchange: (e) => { f.project_id = e.target.value; load(); } });
    let sheet = null;

    function build(d) {
      const s = App.state.settings;
      const sm = d.summary;
      const tbl = (head, rowsArr) => h("table.pr-table", h("thead", h("tr", head.map((x) => h("th", x)))), h("tbody", rowsArr.length ? rowsArr : h("tr", h("td", { colspan: head.length, style: { textAlign: "center", color: "#777" } }, "—"))));
      const kpi = (k, v, color) => h("div", { style: { border: "1px solid #cbd5e1", borderRadius: "6px", padding: "8px", textAlign: "center" } },
        h("div", { style: { fontSize: "20px", fontWeight: 700, color: color || "#1e3a8a" } }, v ?? "—"), h("div", { style: { fontSize: "10.5px", color: "#555" } }, k));
      return h("div.sheet.print-root", { dir: App.LANGS[App.state.lang].dir },
        h("div.pr-head", s.has_logo ? h("img", { src: "/api/branding/logo" }) : null,
          h("div", h("div.pr-lab", App.loc(s, "lab_name")), h("div.pr-sub", [s.lab_address, s.lab_phone].filter(Boolean).join(" · "))),
          h("div.pr-no", h("div", { style: { fontSize: "11px", color: "#555" } }, t("monthly.title")), h("div", { style: { fontWeight: 700, fontSize: "15px", direction: "ltr" } }, App.fmtMonth(d.month)))),
        h("div.pr-title", t("monthly.title") + " — " + App.fmtMonth(d.month), h("div", { style: { fontSize: "12px", fontWeight: 400 } }, d.project ? d.project.name : t("monthly.all_projects"))),
        h("div", { style: { display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: "6px", margin: "10px 0" } },
          kpi(t("monthly.k_tests"), sm.tests), kpi(t("result.pass"), sm.pass, "#166534"), kpi(t("result.fail"), sm.fail, sm.fail ? "#b91c1c" : null),
          kpi(t("dash.pass_rate"), sm.pass_rate != null ? sm.pass_rate + "%" : "—"), kpi(t("monthly.k_pours"), sm.pours + (sm.volume ? " / " + sm.volume + " m³" : "")),
          kpi(t("monthly.k_open"), sm.open_cases), kpi(t("pours.tab_overdue"), sm.overdue, sm.overdue ? "#b91c1c" : null), kpi(t("monthly.k_closed"), sm.closed_cases)),
        h("div.pr-section", t("monthly.s_by_type")),
        tbl([t("report.test_type"), t("analytics.count"), t("result.pass"), t("result.fail"), t("result.pending")],
          d.by_type.map((x) => h("tr", h("td", App.loc(x)), h("td", x.n), h("td", x.pass || 0), h("td", { style: { color: x.fail ? "#b91c1c" : "", fontWeight: x.fail ? 700 : 400 } }, x.fail || 0), h("td", x.pending || 0)))),
        h("div.pr-section", t("monthly.s_fails")),
        tbl([t("report.report_no"), t("report.test_type"), t("report.test_date"), t("report.element") + " / " + t("report.location"), t("report.supplier"), t("monthly.case")],
          d.fails.map((x) => h("tr", h("td", { style: { direction: "ltr" } }, x.report_no), h("td", (x.type_code || "").split("~")[0]), h("td", x.test_date ? App.fmtDate(x.test_date) : ""),
            h("td", [x.element, x.location].filter(Boolean).join(" · ")), h("td", x.supplier || ""), h("td", x.case_id ? "✓" : "")))),
        h("div.pr-section", t("monthly.s_pours")),
        tbl([t("pours.case"), t("pours.pour_date"), t("report.element") + " / " + t("report.location"), t("pours.spec"), t("pours.volume"), t("report.status")],
          d.poured.map((c) => h("tr", h("td", { style: { direction: "ltr" } }, c.case_no), h("td", App.fmtDate(c.pour_date)), h("td", [c.element, c.location].filter(Boolean).join(" · ")),
            h("td", c.spec_strength != null ? c.spec_strength + " MPa" : ""), h("td", c.volume != null ? c.volume + " m³" : ""), h("td", t("stage." + c.stage))))),
        h("div.pr-section", t("monthly.s_open")),
        tbl([t("pours.case"), t("pours.pour_date"), t("report.project"), t("report.element") + " / " + t("report.location"), t("report.status")],
          d.open_cases.map((c) => h("tr", { style: c.alert === "overdue" ? { color: "#b91c1c", fontWeight: 700 } : null }, h("td", { style: { direction: "ltr" } }, c.case_no), h("td", App.fmtDate(c.pour_date)), h("td", c.project_name || ""),
            h("td", [c.element, c.location].filter(Boolean).join(" · ")), h("td", t("stage." + c.stage) + (c.alert === "overdue" ? " — " + t("pours.days_late", { n: c.days_overdue }) : ""))))),
        h("div.pr-section", t("monthly.s_all")),
        tbl([t("report.report_no"), t("report.test_type"), t("report.test_date"), t("report.element"), t("report.result")],
          d.reports.map((x) => h("tr", h("td", { style: { direction: "ltr" } }, x.report_no), h("td", (x.type_code || "").split("~")[0]), h("td", x.test_date ? App.fmtDate(x.test_date) : ""), h("td", x.element || ""), h("td", t("result." + x.result))))),
        h("div.pr-signs", h("div", t("monthly.prepared_by"), h("br"), App.state.user.full_name || ""), h("div", t("print.checked_by")), h("div", t("print.approved_by"), h("br"), s.engineer_name || "")),
        h("div.pr-foot", h("span", s.report_footer || ""), h("span.ltr", t("print.printed") + ": " + App.nowText())));
    }
    async function load() {
      App.setQuery(f);
      App.clear(box).appendChild(App.loading());
      const d = await App.get("/api/monthly", f);
      sheet = build(d);
      App.clear(box).appendChild(h("div", { style: { background: "#525659", padding: "24px", borderRadius: "12px", overflowX: "auto" } }, sheet));
    }
    const print = () => {
      if (!sheet) return;
      const pv = h("div.print-preview", h("div.pp-bar.no-print", h("button.btn.primary", { onclick: () => { document.body.classList.add("printing"); window.print(); setTimeout(() => document.body.classList.remove("printing"), 500); } }, icon("printer"), t("report.print")),
        h("span.grow"), h("span.small", { style: { opacity: ".7" } }, t("print.pdf_hint")), h("button.btn", { onclick: () => pv.remove() }, icon("x"), t("common.close"))), sheet.cloneNode(true));
      document.body.appendChild(pv);
      window.addEventListener("hashchange", () => pv.remove(), { once: true });
    };
    App.renderPage(t("nav.monthly"), App.pageHead(t("nav.monthly"), "calendar", [h("button.btn.primary", { onclick: print }, icon("printer"), t("report.print"))], t("monthly.sub")),
      h("div.row.wrap.mb", monthInp, proj), box);
    load();
  }, { perm: "reports.view" });
})();
