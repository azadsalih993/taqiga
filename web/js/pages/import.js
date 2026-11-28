/* هێنانی داتا بە کۆمەڵ لە Excel / CSV */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon, C = App.C;

  App.route("/import", (p, q) => {
    let typeId = null, res = null, filename = "";
    const st = { project_id: null, tag_ids: new Set(), status: "draft", attach_source: true };
    if (q.resume) {
      try { const s = JSON.parse(sessionStorage.getItem("lab.import")); res = s.res; typeId = s.type; filename = s.filename; } catch (e) {}
      sessionStorage.removeItem("lab.import");
    }
    const root = h("div");
    const types = App.state.types.filter((x) => x.active && !x.deleted_at);

    function render() {
      const type = typeId ? App.typeById(typeId) : null;
      const typeSel = App.select([{ value: "", label: "— " + t("form.choose_type") + " —" }].concat(types.map((x) => ({ value: x.id, label: App.loc(x) + " (" + x.code + ")" }))), typeId || "",
        { onchange: (e) => { typeId = Number(e.target.value) || null; res = null; render(); } });
      const step1 = h("div.card", h("div.card-head", h("h3", h("span.badge.final", "1"), t("import.step_type"))), h("div.card-body.row.wrap", h("div.grow", { style: { maxWidth: "420px" } }, typeSel),
        type ? [h("button.btn", { onclick: () => App.download(`/api/test-types/${type.id}/template.xlsx?lang=${App.state.lang}&mode=bulk`) }, icon("download"), t("import.template_bulk")),
          h("button.btn.ghost", { onclick: () => App.download(`/api/test-types/${type.id}/template.xlsx?lang=${App.state.lang}&mode=single`) }, t("import.template") + " (1)")] : null));
      const info = h("div");
      const step2 = type ? h("div.card", h("div.card-head", h("h3", h("span.badge.final", "2"), t("import.step_file"))), h("div.card-body",
        C.dropzone({ multiple: false, iconName: "file-spreadsheet", title: t("import.drop_title"), sub: t("import.drop_sub_bulk"), accept: ".xlsx,.xlsm,.csv,.tsv,.json,.pdf,.docx,.txt", onFiles: async (fs) => {
          App.clear(info).appendChild(h("div.row.mt", h("span.spinner"), t("import.reading")));
          const fd = new FormData(); fd.append("file", fs[0]); fd.append("test_type_id", type.id);
          try { res = await App.upload("/api/import/parse", fd); filename = fs[0].name; render(); }
          catch (e) { App.clear(info).appendChild(h("div.alert.err.mt", icon("alert-triangle"), App.errMsg(e))); }
        } }), info)) : null;
      let step3 = null;
      if (type && res) {
        const recs = res.records || [];
        const fields = (type.fields || []).filter((f) => f.active && f.type !== "table");
        const usedKeys = fields.filter((f) => recs.some((r) => r.values[f.key] != null));
        const basicsKeys = ["report_no", "test_date", "sample_no", "location", "element"].filter((k) => recs.some((r) => r.basics[k]));
        const headers = res.headers || [];
        const unmatched = headers.filter((x) => !x.match).map((x) => x.header);
        const selected = new Set(recs.map((_, i) => i));
        const table = h("table.tbl.compact", h("thead", h("tr", h("th.w-check", h("input", { type: "checkbox", checked: true, onchange: (e) => { recs.forEach((_, i) => (e.target.checked ? selected.add(i) : selected.delete(i))); table.querySelectorAll("tbody input").forEach((c) => (c.checked = e.target.checked)); } })), h("th", "#"),
          basicsKeys.map((k) => h("th", t("report." + k))), h("th", t("report.project")), usedKeys.map((f) => h("th", App.lbl(f) + (f.unit ? " (" + f.unit + ")" : ""))))),
          h("tbody", recs.map((r, i) => h("tr", h("td", h("input", { type: "checkbox", checked: true, onchange: (e) => (e.target.checked ? selected.add(i) : selected.delete(i)) })), h("td.faint", i + 1),
            basicsKeys.map((k) => h("td.small", k.endsWith("_date") && r.basics[k] ? App.fmtDate(r.basics[k]) : r.basics[k] || "")),
            h("td.small", r.basics.project_id ? (App.state.projects.find((p) => p.id === r.basics.project_id) || {}).name : r.basics.project_name_unmatched ? h("span.spec-bad", r.basics.project_name_unmatched + " ?") : "—"),
            usedKeys.map((f) => h("td.num.small", r.values[f.key] == null ? "" : f.type === "date" ? App.fmtDate(r.values[f.key]) : String(r.values[f.key])))))));
        const resultBox = h("div");
        const btn = h("button.btn.primary.lg", { onclick: async () => {
          const chosen = recs.filter((_, i) => selected.has(i));
          if (!chosen.length) return;
          btn.disabled = true;
          try {
            const r = await App.post("/api/import/commit", { test_type_id: type.id, records: chosen, token: res.token, project_id: st.project_id, tag_ids: [...st.tag_ids], status: st.status, attach_source: st.attach_source });
            App.clear(resultBox).appendChild(h("div.alert." + (r.failed.length ? "warn" : "ok") + ".mt", icon("circle-check"), h("div",
              h("b", t("import.created", { n: r.created.length })),
              r.failed.length ? h("div", t("import.failed", { n: r.failed.length }) + ": " + r.failed.map((x) => "#" + (recs.indexOf(chosen[x.index]) + 1) + " (" + Object.entries(x.errors).map(([k, v]) => k + ": " + t("valid." + v)).join(", ") + ")").join(" · ")) : null,
              h("div.mt", h("a.btn.sm", { href: "#/reports" }, t("import.view_reports"))))));
            App.toast(t("import.created", { n: r.created.length }));
          } catch (e) { App.toast(App.errMsg(e), "err"); btn.disabled = false; }
        } }, icon("check"), t("import.create_n", { n: recs.length }));
        step3 = h("div.card", h("div.card-head", h("h3", h("span.badge.final", "3"), t("import.step_review")), h("div.actions", h("span.badge.outline", filename))),
          h("div.card-body.stack",
            recs.length ? h("div.alert.ok", icon("circle-check"), t("import.found", { n: recs.length, m: usedKeys.length + basicsKeys.length })) : h("div.alert.warn", icon("alert-triangle"), t("import.no_match")),
            unmatched.length ? h("div.alert.warn", icon("info"), h("div", h("b", t("import.unmatched_cols") + ": "), unmatched.join("، "), h("div.small", t("import.unmatched_hint")))) : null,
            recs.length ? h("div.table-wrap", { style: { maxHeight: "420px", border: "1px solid var(--border)", borderRadius: "8px" } }, table) : null,
            recs.length ? h("div.form-grid",
              h("div.field.w-third", h("label.lbl", t("import.default_project")), C.projectSelect(st.project_id, (v) => (st.project_id = v))),
              App.field(t("report.status"), App.select([{ value: "draft", label: t("status.draft") }, { value: "final", label: t("status.final") }], st.status, { onchange: (e) => (st.status = e.target.value) }), { cls: "w-third" }),
              h("div.field.w-third", h("label.lbl", " "), h("label.check", { style: { height: "38px" } }, h("input", { type: "checkbox", checked: st.attach_source, onchange: (e) => (st.attach_source = e.target.checked) }), t("import.attach_source"))),
              h("div.field.w-full", h("label.lbl", t("nav.tags")), C.tagPicker(st.tag_ids))) : null,
            recs.length ? h("div", btn) : null, resultBox));
      }
      App.add(App.clear(root), step1, step2 || "", step3 || "");
    }
    render();
    App.renderPage(t("nav.import"), App.pageHead(t("nav.import"), "file-up", null, t("import.sub")), h("div.alert.info.mb", icon("info"), t("import.how")), root);
  }, { perm: "import.use" });
})();
