/* بینینی ڕاپۆرت + چاپکردن */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon, C = App.C;

  App.route("/reports/:id", async (p) => {
    App.renderPage(t("nav.reports"), App.loading());
    const r = (await App.get("/api/reports/" + p.id)).item;
    const fields = r.field_snapshot || [];
    const typeName = App.loc(r, "type_name") || App.loc(r.type_snapshot || {});
    const locked = r.status === "final" && App.state.settings.lock_final_reports && !App.can("reports.edit_final");
    const canEdit = App.can("reports.edit") && !locked && !r.deleted_at;

    /* actions */
    const actions = [];
    if (r.deleted_at) {
      actions.push(h("button.btn.primary", { onclick: async () => { await App.post(`/api/reports/${r.id}/restore`); App.toast(t("trash.restored")); App.render(); } }, icon("archive-restore"), t("trash.restore")));
    } else {
      if (canEdit) actions.push(h("a.btn.primary", { href: `#/reports/${r.id}/edit` }, icon("pencil"), t("common.edit")));
      actions.push(h("a.btn", { href: `#/reports/${r.id}/print` }, icon("printer"), t("report.print")));
      const more = [];
      if (App.can("reports.edit") && !locked) {
        if (r.status !== "final") more.push({ label: t("report.finalize"), icon: "circle-check", onClick: () => setStatus("final") });
        if (r.status === "final" && App.can("reports.edit_final")) more.push({ label: t("report.reopen"), icon: "rotate-ccw", onClick: () => setStatus("draft") });
        if (r.status !== "archived") more.push({ label: t("reports.archive"), icon: "archive", onClick: () => setStatus("archived") });
        else more.push({ label: t("report.unarchive"), icon: "archive-restore", onClick: () => setStatus("draft") });
      }
      if (App.can("reports.create")) more.push({ label: t("report.duplicate"), icon: "copy", onClick: async () => { const x = await App.post(`/api/reports/${r.id}/duplicate`); App.toast(t("report.duplicated")); App.go(`#/reports/${x.item.id}/edit`); } });
      if (App.can("reports.export")) more.push({ label: t("reports.export_excel"), icon: "file-spreadsheet", onClick: () => App.download(`/api/reports/export.xlsx?ids=${r.id}&lang=${App.state.lang}`) });
      if (App.can("reports.delete") && !locked) more.push("-", { label: t("common.delete"), icon: "trash-2", danger: true, onClick: async () => {
        if (!(await App.confirm({ message: t("reports.confirm_delete", { no: r.report_no }), danger: true }))) return;
        await App.del("/api/reports/" + r.id); App.toast(t("reports.moved_to_trash")); App.go("#/reports");
      } });
      if (more.length) actions.push(App.dropdown(h("button.btn.icon-only", { title: t("common.more") }, icon("menu")), more));
    }
    async function setStatus(st) {
      try { await App.post(`/api/reports/${r.id}/status`, { status: st }); App.toast(t("common.done")); App.render(); }
      catch (e) {
        if (e.status === 422) {
          const names = Object.keys(e.data.fields || {}).map((k) => { const f = fields.find((x) => x.key === k); return f ? App.lbl(f) : t("report." + k); });
          App.toast(t("report.missing_required") + ": " + names.join("، "), "err");
        } else App.toast(App.errMsg(e), "err");
      }
    }

    const info = (k, v) => h("div.info-item", h("div.k", k), h("div.v", v == null || v === "" ? h("span.faint", "—") : v));
    const basics = h("div.info-grid",
      info(t("report.test_type"), h("span.row.gap-sm", h("span.type-dot", { style: { "--c": r.type_color } }), typeName)),
      info(t("report.project"), r.project_name ? h("a", { href: "#/reports?project_id=" + r.project_id }, r.project_name) : null),
      info(t("report.part"), r.part_name ? h("a", { href: "#/reports?project_id=" + r.project_id + "&part_id=" + r.part_id }, r.part_name) : null),
      info(t("report.lab_name"), r.lab_name),
      info(t("report.supervisor_company"), r.supervisor_company), info(t("report.design_office"), r.design_office),
      info(t("report.supervisor_engineer"), r.supervisor_engineer), info(t("report.office_engineer"), r.office_engineer),
      info(t("report.test_date"), h("span.num", App.fmtDate(r.test_date))),
      info(t("report.sample_date"), r.sample_date ? h("span.num", App.fmtDate(r.sample_date)) : null),
      info(t("report.sample_no"), r.sample_no), info(t("report.location"), r.location), info(t("report.element"), r.element),
      info(t("report.supplier"), r.supplier), info(t("report.technician"), r.technician),
      r.type_snapshot && r.type_snapshot.standard ? info(t("types.standard"), r.type_snapshot.standard) : null);

    /* test data */
    const simple = fields.filter((f) => f.type !== "table");
    const tables = fields.filter((f) => f.type === "table");
    let section = null;
    const kvRows = [];
    for (const f of simple) {
      if (f.section && f.section !== section) { section = f.section; kvRows.push(h("tr", h("td", { colspan: 3, style: { fontWeight: 700, background: "var(--surface-2)" } }, f.section))); }
      const sp = C.specText(f);
      kvRows.push(h("tr", h("td", App.lbl(f)), h("td", C.displayValue(f, r.data[f.key])), h("td.small.faint", sp ? t("field.spec") + ": " + sp : "")));
    }
    const dataCard = h("div.card", h("div.card-head", h("h3", icon("flask-conical", "sm"), t("form.test_data"))),
      simple.length ? h("div.card-body.tight", h("table.kv-table", h("tbody", kvRows))) : null,
      tables.map((f) => h("div.card-body", h("h3.mb", { style: { marginBottom: "10px" } }, App.lbl(f)), C.displayTable(f, r.data[f.key]))),
      !fields.length ? h("div.card-body.faint", t("form.no_fields")) : null);

    /* attachments */
    const atts = r.attachments || [];
    const images = atts.filter((a) => C.isImage(a.original_name)).map((a) => ({ src: `/api/attachments/${a.id}/file`, caption: a.caption || a.original_name }));
    const filesBox = h("div.file-list", atts.map((a) => C.fileCard({
      name: a.original_name, size: a.size, src: `/api/attachments/${a.id}/file`, caption: a.caption, isSource: a.is_source,
      onOpen: () => {
        if (C.isImage(a.original_name)) App.lightbox(images, images.findIndex((x) => x.src.endsWith("/" + a.id + "/file")));
        else window.open(`/api/attachments/${a.id}/file`, "_blank");
      },
    })));
    const upload = canEdit && App.can("attachments.upload") ? C.dropzone({ title: t("files.add_more"), onFiles: async (fs) => {
      const fd = new FormData();
      fs.forEach((f) => fd.append("files", f));
      try {
        const res = await App.upload(`/api/reports/${r.id}/attachments`, fd);
        if (res.errors.length) App.toast(res.errors.map((e) => e.name + ": " + t("err." + e.error)).join("\n"), "err");
        App.toast(t("files.uploaded", { n: res.saved.length }));
        App.render();
      } catch (e) { App.toast(App.errMsg(e), "err"); }
    } }) : null;

    /* history */
    const histBox = h("div");
    const histCard = App.can("audit.view") ? h("div.card", h("div.card-head", h("h3", icon("clock", "sm"), t("report.history")),
      h("div.actions", h("button.btn.sm.ghost", { onclick: async (e) => {
        e.target.closest("button").remove();
        const hs = (await App.get("/api/report-history/" + r.id)).items;
        App.clear(histBox).appendChild(h("ul.timeline", hs.map((x) => {
          const d = x.details ? JSON.parse(x.details) : null;
          const ch = d && d.changes ? Object.entries(d.changes).map(([k, [a, b]]) => { const f = fields.find((ff) => ff.key === k); return (f ? App.lbl(f) : t("report." + k)) + ": " + fmtV(a) + " → " + fmtV(b); }) : [];
          return h("li", h("div.row.between", h("span", h("b", x.username || "—"), " · ", t("audit.action_" + x.action)), h("span.num.faint.small", App.fmtDateTime(x.created_at))),
            ch.length ? h("div.diff", ch.join(" | ")) : d && d.name ? h("div.diff", d.name) : null);
        })));
      } }, t("report.show_history"))))
      , h("div.card-body", histBox)) : null;
    const fmtV = (v) => (v == null || v === "" ? "∅" : typeof v === "object" ? "[…]" : String(v));

    // ڕاپۆرتی دەرنەچوو: موکەعەب ← داوای کۆر ، کۆر ← داوای بڕیاری کۆتایی دیزاینەر (لە هەڵواسراوەکان)
    const tcode = (r.type_code || "").split("~")[0].toUpperCase();
    const isCube = tcode === "CUBE" && !(r.data && r.data.is_early === 1), isCore = tcode === "CORE";
    const coreType = App.state.types.find((x) => x.code === "CORE" && x.active && !x.deleted_at);
    const failAction = r.result === "fail" && (isCube || isCore) && !r.deleted_at ? h("div.alert.err", icon("alert-triangle"), h("div.stack.gap-sm",
      h("b", { style: { fontSize: "15px" } }, t(isCube ? "failreq.cube_title" : "failreq.core_title")),
      h("div", t(isCube ? "failreq.cube_msg" : "failreq.core_msg")),
      r.case ? h("div.small", t("failreq.in_case") + " ", h("a.ltr", { href: "#/pours/" + r.case.id }, h("b", r.case.case_no))) : h("div.small", t("failreq.no_case")),
      h("div.row.wrap.gap-sm",
        isCube && r.case && coreType && App.can("reports.create") ? h("a.btn.primary.sm", { href: `#/new/${coreType.id}?case=${r.case.id}` }, icon("plus", "sm"), t("failreq.add_core")) : null,
        r.case ? h("a.btn.sm", { href: "#/pours/" + r.case.id }, icon("hourglass", "sm"), t(isCube ? "failreq.open_case" : "failreq.designer")) : null))) : null;

    App.renderPage(r.report_no,
      App.pageHead(h("span.row", h("span.ltr", r.report_no), App.resultBadge(r.result), App.statusBadge(r.status)), null, actions, r.title || typeName),
      r.deleted_at ? h("div.alert.err.mb", icon("trash-2"), t("report.in_trash", { d: App.fmtDateTime(r.deleted_at) })) : null,
      locked ? h("div.alert.info.mb", icon("shield-check"), t("report.locked")) : null,
      r.case ? h("div.alert.info.mb", icon("hourglass"), h("div", t("report.part_of_case"), " ", h("a.ltr", { href: "#/pours/" + r.case.id }, h("b", r.case.case_no)), " · " + t("pours.pour_date") + ": " + App.fmtDate(r.case.pour_date))) : null,
      h("div.grid", { style: { gridTemplateColumns: "minmax(0, 2fr) minmax(0, 1fr)" } },
        h("div.stack", { style: { gap: "16px" } },
          h("div.card", h("div.card-head", h("h3", icon("info", "sm"), t("form.basic_info"))), h("div.card-body", basics)),
          r.data && r.data.steel_grade && !/grade\s*60/i.test(r.data.steel_grade) ? h("div.alert.warn", icon("alert-triangle"), t("form.grade_warn", { g: r.data.steel_grade })) : null,
          dataCard,
          failAction,
          h("div.card", h("div.card-head", h("h3", icon("paperclip", "sm"), t("files.attachments"), h("span.badge.outline", atts.length))),
            h("div.card-body", atts.length ? filesBox : h("div.faint.small.mb", t("files.none")), upload)),
          histCard),
        h("div.stack", { style: { gap: "16px" } },
          h("div.card", h("div.card-body.stack", h("div.row.between", h("b", t("report.result")), App.resultBadge(r.result)),
            r.result_auto ? h("div.small.muted", t("form.auto_result") + ": " + t("result." + r.result_auto)) : null,
            r.notes ? h("div", h("div.small.faint", t("report.notes")), C.linkify(r.notes)) : null,
            (r.mentions || []).length ? h("div", h("div.small.faint", t("mention.refs")), h("div.ref-chips", r.mentions.map((x) => h("a.mention", { href: "#/reports/" + x.id }, "@" + x.report_no)))) : null,
            (r.mentioned_by || []).length ? h("div", h("div.small.faint", t("mention.backrefs")), h("div.ref-chips", r.mentioned_by.map((x) => h("a.mention", { href: "#/reports/" + x.id }, "@" + x.report_no)))) : null)),
          h("div.card", h("div.card-head", h("h3", icon("tag", "sm"), t("nav.tags"))), h("div.card-body", r.tags.length ? h("div.chips", r.tags.map(App.tagChip)) : h("span.faint.small", t("tags.none_on_report")))),
          h("div.card", h("div.card-body", h("table.kv-table.small", h("tbody",
            h("tr", h("td", t("report.created_by")), h("td", r.created_by_name || r.created_by_username || "—")),
            h("tr", h("td", t("report.created_at")), h("td.num", App.fmtDateTime(r.created_at))),
            h("tr", h("td", t("report.updated_by")), h("td", r.updated_by_name || "—")),
            h("tr", h("td", t("report.updated_at")), h("td.num", App.fmtDateTime(r.updated_at))))))))));
  }, { perm: "reports.view", nav: "/reports" });

  /* ======================= چاپ ======================= */
  // لینکی @ژمارە ← کردنەوەی ڕاپۆرت
  App.route("/goto", async (p, q) => {
    try { const r = (await App.get("/api/reports/by-no", { no: q.no })).item; location.replace("#/reports/" + r.id); }
    catch (e) { App.renderPage(t("err.generic"), App.empty("file-text", t("mention.not_found", { no: q.no || "" }))); }
  }, { perm: "reports.view" });

  App.route("/reports/:id/print", async (p) => {
    const r = (await App.get("/api/reports/" + p.id)).item;
    const s = App.state.settings;
    const fields = r.field_snapshot || [];
    let withImages = true, withSign = true, withQR = true;
    let vcode = "";
    try { vcode = (await App.get(`/api/reports/${r.id}/verification`)).code; } catch (e) {}
    const lang = App.state.lang;
    const sheet = h("div.sheet.print-root", { dir: App.LANGS[lang].dir });
    const build = () => {
      App.clear(sheet);
      const simple = fields.filter((f) => f.type !== "table");
      const tables = fields.filter((f) => f.type === "table");
      const imgs = r.attachments.filter((a) => C.isImage(a.original_name));
      const info = [
        [t("report.report_no"), r.report_no], [t("report.test_date"), App.fmtDate(r.test_date)],
        [t("report.lab_name"), r.lab_name], [t("report.project"), r.project_name], [t("report.part"), r.part_name],
        [t("report.supervisor_company"), r.supervisor_company], [t("report.design_office"), r.design_office],
        [t("report.supervisor_engineer"), r.supervisor_engineer], [t("report.office_engineer"), r.office_engineer],
        [t("report.sample_no"), r.sample_no],
        [t("report.location"), r.location], [t("report.element"), r.element],
        [t("report.sample_date"), r.sample_date ? App.fmtDate(r.sample_date) : ""], [t("report.supplier"), r.supplier],
        [t("report.technician"), r.technician], [t("types.standard"), (r.type_snapshot || {}).standard],
      ].filter((x) => x[1]);
      const infoRows = [];
      for (let i = 0; i < info.length; i += 2) infoRows.push(h("tr", h("th", info[i][0]), h("td", info[i][1]), info[i + 1] ? [h("th", info[i + 1][0]), h("td", info[i + 1][1])] : h("td", { colspan: 2 })));
      App.add(sheet, 
        h("div.pr-head", s.has_logo ? h("img", { src: "/api/branding/logo" }) : null,
          h("div", h("div.pr-lab", App.loc(s, "lab_name")), h("div.pr-sub", [s.lab_address, s.lab_phone, s.lab_email].filter(Boolean).join(" · "))),
          h("div.pr-no", h("div", { style: { fontSize: "11px", color: "#555" } }, t("report.report_no")), h("div", { style: { fontWeight: 700, fontSize: "15px", direction: "ltr" } }, r.report_no))),
        h("div.pr-title", App.loc(r, "type_name") || App.loc(r.type_snapshot || {}), r.title ? h("div", { style: { fontSize: "12px", fontWeight: 400 } }, r.title) : null),
        h("table.pr-table", h("tbody", infoRows)),
        // خانەکان بەپێی بەش (section) دابەش دەکرێن — هەر بەشێک خشتەیەکی جیا
        (() => {
          const groups = [];
          for (const f of simple) {
            const sec = f.section || t("form.test_data");
            let g = groups.find((x) => x.sec === sec);
            if (!g) groups.push((g = { sec, items: [] }));
            g.items.push(f);
          }
          return groups.map((g) => {
            const hasSpec = g.items.some((f) => C.specText(f));
            const hasUnit = g.items.some((f) => f.unit);
            return [h("div.pr-section", g.sec), h("table.pr-table", h("thead", h("tr", h("th", t("print.parameter")), h("th", t("print.value")), hasUnit ? h("th", t("print.unit")) : null, hasSpec ? h("th", t("field.spec")) : null)),
              h("tbody", g.items.map((f) => {
                const v = r.data[f.key];
                const ok = Formula.specCheck(f, v);
                const val = f.type === "number" || f.type === "formula" ? App.fmtNum(v, f.decimals) : f.type === "checkbox" ? (v ? "✓" : "✗") : Array.isArray(v) ? v.join(", ") : v ?? "—";
                return h("tr", h("td", App.lbl(f)), h("td", { style: { fontWeight: 700, color: ok === false ? "#b91c1c" : "" } }, val), hasUnit ? h("td", f.unit || "") : null, hasSpec ? h("td", C.specText(f) || "") : null);
              })))];
          });
        })(),
        tables.map((f) => {
          const cols = (f.options || {}).columns || [];
          const rows = r.data[f.key] || [];
          if (!rows.length) return null;
          return [h("div.pr-section", App.lbl(f)), h("table.pr-table", h("thead", h("tr", h("th", "#"), cols.map((c) => h("th", App.lbl(c) + (c.unit ? " (" + c.unit + ")" : ""))))),
            h("tbody", rows.map((rr, i) => h("tr", h("td", i + 1), cols.map((c) => h("td", c.type === "number" || c.type === "formula" ? App.fmtNum(rr[c.key], c.decimals) : rr[c.key] ?? ""))))))];
        }),
        h("div.pr-section", t("report.result")),
        h("div.row", { style: { gap: "16px" } }, h("span.pr-result." + r.result, t("result." + r.result)), r.notes ? h("div", { style: { whiteSpace: "pre-wrap", flex: 1 } }, h("b", t("report.notes") + ": "), r.notes) : null),
        withImages && imgs.length ? [h("div.pr-section", t("print.photos")), h("div.pr-images", imgs.map((a) => h("figure", h("img", { src: `/api/attachments/${a.id}/file` }), h("figcaption", a.caption || a.original_name))))] : null,
        withSign ? h("div.pr-signs", h("div", t("print.tested_by"), h("br"), r.technician || ""), h("div", t("print.checked_by")), h("div", t("print.approved_by"), h("br"), s.engineer_name || "", s.engineer_title ? h("div", s.engineer_title) : null)) : null,
        withQR ? h("div", { style: { display: "flex", alignItems: "center", gap: "12px", marginTop: "16px", pageBreakInside: "avoid" } },
          h("img", { src: `/api/reports/${r.id}/qr.svg?` + Date.now(), style: { width: "84px", height: "84px" } }),
          h("div", { style: { fontSize: "10px", color: "#444" } }, h("b", t("print.qr_title")), h("div", t("print.qr_hint")), h("div", { style: { fontFamily: "monospace", direction: "ltr", marginTop: "3px" } }, vcode))) : null,
        h("div.pr-foot", h("span", s.report_footer || ""), h("span.ltr", t("print.printed") + ": " + App.nowText())));
    };
    build();
    const close = () => { pv.remove(); document.body.classList.remove("printing"); history.length > 1 ? history.back() : App.go("#/reports/" + r.id); };
    const pv = h("div.print-preview",
      h("div.pp-bar.no-print",
        h("button.btn.primary", { onclick: () => { document.body.classList.add("printing"); window.print(); setTimeout(() => document.body.classList.remove("printing"), 500); } }, icon("printer"), t("report.print")),
        h("label.check", h("input", { type: "checkbox", checked: true, onchange: (e) => { withImages = e.target.checked; build(); } }), t("print.include_photos")),
        h("label.check", h("input", { type: "checkbox", checked: true, onchange: (e) => { withSign = e.target.checked; build(); } }), t("print.include_signs")),
        h("label.check", h("input", { type: "checkbox", checked: true, onchange: (e) => { withQR = e.target.checked; build(); } }), "QR"),
        h("span.grow"), h("span.small", { style: { opacity: ".7" } }, t("print.pdf_hint")),
        h("button.btn", { onclick: close }, icon("x"), t("common.close"))),
      sheet);
    document.body.appendChild(pv);
    const onHash = () => { pv.remove(); window.removeEventListener("hashchange", onHash); };
    window.addEventListener("hashchange", onHash);
  }, { perm: "reports.view", nav: "/reports" });
})();
