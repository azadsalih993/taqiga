/* ==========================================================================
   هەڵواسراوەکان — کەیسەکانی ڕشتنی کۆنکریت
   ڕشتن ← موکەعەب ← (ئەگەر دەرنەچوو) کۆر ← (ئەگەر دەرنەچوو) ڕای دیزاینەر ← داخستن
   ========================================================================== */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon, C = App.C;
  const STAGE_CLS = { awaiting_cube: "draft", awaiting_core: "pending", awaiting_designer: "fail", ready_to_close: "pass", closed: "na" };
  const ELEMENTS = ["Foundation", "Raft", "Column", "Beam", "Slab", "Wall", "Retaining Wall", "Stairs", "Tank", "Pile"];

  const typeByCode = (code) => App.state.types.find((x) => (x.code || "").split("~")[0] === code && x.active && !x.deleted_at);
  App.stageBadge = (c) => h("span.badge." + (c.alert === "overdue" ? "fail" : STAGE_CLS[c.stage] || "na"),
    icon({ awaiting_cube: "hourglass", awaiting_core: "flask-conical", awaiting_designer: "user", ready_to_close: "circle-check", closed: "archive" }[c.stage] || "info", "sm"),
    t("stage." + c.stage));
  const alertText = (c) => {
    if (c.stage === "closed") return null;
    if (c.alert === "overdue") return h("span.spec-bad.small", icon("alert-triangle", "sm"), " " + t("pours.days_late", { n: c.days_overdue }));
    if (c.alert === "early_low") return h("span.spec-bad.small", icon("alert-triangle", "sm"), " " + t("pours.early_low", { p: c.early_pct }));
    if (c.stage === "awaiting_cube") return h("span.small.muted", c.days_to_due > 0 ? t("pours.cube_in", { n: c.days_to_due }) : t("pours.cube_due_now"));
    return h("span.small", { style: { color: "var(--warn)" } }, t("next." + c.stage));
  };

  /* ---------------- modal: ڕشتنی نوێ / دەستکاری ---------------- */
  function pourModal(c, done) {
    const d = Object.assign({ pour_date: App.today(), project_id: null, part_id: null, element: "", location: "", spec_strength: "", volume: "", supplier: "", cube_id: "", notes: "" }, c || {});
    const inp = (k, attrs) => h("input", Object.assign({ type: "text", value: d[k] ?? "", oninput: (e) => (d[k] = e.target.value) }, attrs || {}));
    const partBox = h("div", C.partPicker(d.project_id, d.part_id, (x) => (d.part_id = x)));
    const md = App.modal({ title: c ? t("pours.edit") : t("pours.new"), size: "lg",
      body: h("div.form-grid",
        h("div.field.w-half", h("label.lbl", t("report.project")), C.projectPicker(d.project_id, (v) => { d.project_id = v; d.part_id = null; App.clear(partBox).appendChild(C.partPicker(v, null, (x) => (d.part_id = x))); })),
        h("div.field.w-half", h("label.lbl", t("report.part")), partBox),
        App.field(t("pours.pour_date"), App.dateInput(d.pour_date || "", (v) => (d.pour_date = v)), { cls: "w-third", req: true, hint: t("pours.pour_date_hint", { a: App.state.critValues.POUR_CUBE_DUE_DAYS, b: App.state.critValues.POUR_REMIND_DAYS }) }),
        App.field(t("report.element"), inp("element", { list: "pour-elements", placeholder: "Foundation / Slab / Column…" }), { cls: "w-third" }),
        App.field(t("report.location"), inp("location", { placeholder: "T2, Block A, 3rd floor…" }), { cls: "w-third" }),
        App.field(t("pours.spec"), h("div.input-group", inp("spec_strength", { inputmode: "decimal", class: "num" }), h("span.addon", "MPa")), { cls: "w-third" }),
        App.field(t("pours.volume"), h("div.input-group", inp("volume", { inputmode: "decimal", class: "num" }), h("span.addon", "m³")), { cls: "w-third" }),
        App.field(t("report.supplier"), inp("supplier"), { cls: "w-third" }),
        App.field(t("pours.cube_id"), inp("cube_id", { placeholder: "FT2", class: "ltr", dir: "ltr" }), { cls: "w-third" }),
        App.field(t("report.notes"), C.mentionArea(h("textarea", { rows: 2, value: d.notes || "", placeholder: t("mention.ph"), oninput: (e) => (d.notes = e.target.value) })), { cls: "w-full" }),
        h("datalist#pour-elements", ELEMENTS.map((x) => h("option", { value: x })))),
      footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: async () => {
        try {
          const r = c ? await App.put("/api/cases/" + c.id, d) : await App.post("/api/cases", d);
          md.close(); App.toast(t("common.saved")); App.updateCaseAlerts(); done && done(r.item);
        } catch (e) { App.toast(App.errMsg(e), "err"); }
      } }, t("common.save"))] });
  }
  App.pages.pourModal = pourModal;

  /* ---------------- لیست ---------------- */
  App.route("/pours", async (p, q) => {
    const f = { stage: q.stage || "open", q: q.q || "", project_id: q.project_id || "" };
    const box = h("div");
    const tabsBox = h("div.tabs");
    async function load() {
      App.setQuery(f);
      App.clear(box).appendChild(App.loading());
      const d = await App.get("/api/cases", f);
      App.clear(tabsBox);
      for (const k of ["open", "overdue", "awaiting_cube", "awaiting_core", "awaiting_designer", "ready_to_close", "closed", "all"]) {
        const n = k === "all" ? Object.keys(d.counts).filter((x) => !["open", "overdue"].includes(x)).reduce((s, x) => s + d.counts[x], 0) : d.counts[k];
        tabsBox.appendChild(h("button" + (f.stage === k ? ".on" : ""), { onclick: () => { f.stage = k; load(); } },
          k === "overdue" && n ? icon("alert-triangle", "sm spec-bad") : null, t(k === "open" || k === "all" || k === "overdue" ? "pours.tab_" + k : "stage." + k),
          h("span.badge" + (k === "overdue" && n ? ".fail" : ".outline"), n)));
      }
      App.clear(box);
      if (!d.items.length) {
        box.appendChild(h("div.card", App.empty("hourglass", t("pours.none"), t("pours.none_sub"),
          App.can("cases.manage") ? h("button.btn.primary", { onclick: () => pourModal(null, (c) => App.go("#/pours/" + c.id)) }, icon("plus"), t("pours.new")) : null)));
        return;
      }
      box.appendChild(h("div.card", h("div.table-wrap", h("table.tbl",
        h("thead", h("tr", h("th", t("pours.case")), h("th", t("pours.pour_date")), h("th", t("report.project")), h("th", t("report.element")),
          h("th", t("pours.spec")), h("th", t("pours.age")), h("th", t("report.status")), h("th", t("pours.next")), h("th", t("pours.results")))),
        h("tbody", d.items.map((c) => h("tr.clickable", { onclick: () => App.go("#/pours/" + c.id), style: c.alert === "overdue" ? { background: "color-mix(in srgb, var(--bad-soft) 55%, transparent)" } : null },
          h("td", h("b.ltr", c.case_no)),
          h("td.num", App.fmtDate(c.pour_date)),
          h("td.small", c.project_name || "—", c.part_name ? h("div.faint", c.part_name) : null),
          h("td.small", [c.element, c.location].filter(Boolean).join(" · ") || "—"),
          h("td.num", c.spec_strength != null ? c.spec_strength + " MPa" : "—"),
          h("td.num", c.stage === "closed" ? "—" : t("pours.n_days", { n: c.age_days })),
          h("td", App.stageBadge(c)),
          h("td", alertText(c)),
          h("td", h("div.chips", c.reports.map((r) => h("span.badge." + r.result, (r.type_code || "").split("~")[0] + " · " + t("result." + r.result))))))))))));
    }
    const search = h("input", { type: "search", value: f.q, placeholder: t("common.search"), style: { maxWidth: "300px" }, oninput: App.debounce((e) => { f.q = e.target.value; load(); }, 350) });
    const proj = App.select([{ value: "", label: t("report.project") + ": " + t("common.all") }].concat(App.state.projects.map((x) => ({ value: x.id, label: x.name }))), f.project_id,
      { style: { maxWidth: "260px" }, onchange: (e) => { f.project_id = e.target.value; load(); } });
    App.renderPage(t("nav.pours"),
      App.pageHead(t("nav.pours"), "hourglass", App.can("cases.manage") ? [h("button.btn.primary", { onclick: () => pourModal(null, (c) => App.go("#/pours/" + c.id)) }, icon("plus"), t("pours.new"))] : null, t("pours.sub")),
      h("div.alert.info.mb", icon("info"), t("pours.flow_hint", { a: App.state.critValues.POUR_CUBE_DUE_DAYS, b: App.state.critValues.POUR_REMIND_DAYS })),
      tabsBox, h("div.row.mb", search, proj), box);
    load();
  }, { perm: "cases.view" });

  /* ---------------- وردەکاری کەیس ---------------- */
  App.route("/pours/:id", async (p) => {
    let c = (await App.get("/api/cases/" + p.id)).item;
    const manage = App.can("cases.manage");
    const reload = () => App.render();
    const cubeType = typeByCode("CUBE"), coreType = typeByCode("CORE");
    const cubes = c.reports.filter((r) => (r.type_code || "").startsWith("CUBE"));
    const cores = c.reports.filter((r) => (r.type_code || "").startsWith("CORE"));

    /* stepper */
    const stepIdx = { awaiting_cube: 1, awaiting_core: 2, awaiting_designer: 3, ready_to_close: 4, closed: 5 }[c.stage];
    const cubePassed = c.cube_result === "pass", corePassed = c.core_result === "pass";
    const coreFailed = c.core_result === "fail";
    // ئەنجام: pass=سەوز، fail=سوور، pending=چاوەڕوان (هێشتا هەموو ڕاپۆرتەکان ئەنجامیان نییە)
    const st = (res, idx) => res === "pass" ? "done" : res === "fail" ? "bad" : stepIdx === idx ? "current" : "todo";
    const resLabel = (res, n) => t("result." + res) + (res === "fail" && n > 1 ? " ×" + n : "");
    const steps = [
      ["pours.step_pour", App.fmtDate(c.pour_date), "done"],
      ["pours.step_cube", c.cube_result ? resLabel(c.cube_result, c.cube_fail_count) : t("pours.due") + " " + App.fmtDate(c.due_date), st(c.cube_result, 1)],
      ["pours.step_core", cubePassed && !c.core_result ? t("pours.not_needed") : c.core_result ? resLabel(c.core_result, c.core_fail_count) : "—", cubePassed && !c.core_result ? "skip" : st(c.core_result, 2)],
      ["pours.step_designer", !coreFailed && (cubePassed || corePassed) ? t("pours.not_needed") : c.designer_decision ? t("decision." + c.designer_decision) : "—", !coreFailed && (cubePassed || corePassed) ? "skip" : c.designer_decision ? "done" : stepIdx === 3 ? "current" : "todo"],
      ["pours.step_close", c.closed_at ? App.fmtDate(c.closed_at) : "—", c.closed_at ? "done" : stepIdx === 4 ? "current" : "todo"],
    ];
    const COL = { done: "var(--ok)", bad: "var(--bad)", current: "var(--accent)", todo: "var(--border-strong)", skip: "var(--text-3)" };
    const stepper = h("div.card", h("div.card-body", h("div", { style: { display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: "8px" } },
      steps.map(([k, sub, st], i) => h("div", { style: { textAlign: "center", opacity: st === "skip" ? .5 : 1 } },
        h("div", { style: { height: "6px", borderRadius: "99px", background: COL[st], marginBottom: "10px" } }),
        h("div.row", { style: { justifyContent: "center", gap: "6px" } },
          h("span", { style: { width: "24px", height: "24px", borderRadius: "50%", display: "grid", placeItems: "center", color: "#fff", background: COL[st], fontSize: "12px", fontWeight: 700 } },
            st === "done" ? "✓" : st === "bad" ? "✕" : i + 1),
          h("b", t(k))),
        h("div.small.muted", { style: { marginTop: "4px" } }, sub))))));

    /* next action */
    const linkBtn = (codes) => manage ? h("button.btn", { onclick: () => linkModal(codes) }, icon("paperclip"), t("pours.link_existing")) : null;
    const newReportBtn = (type, label) => type && App.can("reports.create") ? h("a.btn.primary", { href: `#/new/${type.id}?case=${c.id}` }, icon("plus"), label) : null;
    let action;
    if (c.stage === "awaiting_cube") {
      action = [h("div", h("h3", t("next.awaiting_cube")), h("div.muted", c.alert === "overdue" ? h("span.spec-bad", t("pours.overdue_msg", { d: App.fmtDate(c.remind_date), n: c.days_overdue })) : t("pours.cube_due_msg", { d: App.fmtDate(c.due_date), n: Math.max(0, c.days_to_due) }))),
        h("div.row.wrap", newReportBtn(cubeType, t("pours.enter_cube")), linkBtn(["CUBE"]))];
    } else if (c.stage === "awaiting_core") {
      action = [h("div", h("h3", t("next.awaiting_core")), h("div.muted", t("pours.core_msg"))), h("div.row.wrap", newReportBtn(coreType, t("pours.enter_core")), linkBtn(["CORE"]))];
    } else if (c.stage === "awaiting_designer") {
      action = [h("div", h("h3", t("next.awaiting_designer")), h("div.muted", t("pours.designer_msg"))), manage ? h("button.btn.primary", { onclick: designerModal }, icon("user"), t("pours.record_designer")) : null];
    } else if (c.stage === "ready_to_close") {
      action = [h("div", h("h3", t("next.ready_to_close")), h("div.muted", t("pours.close_msg"))), App.can("cases.close") ? h("button.btn.success", { onclick: closeModal }, icon("circle-check"), t("pours.close_case")) : null];
    } else {
      action = [h("div", h("h3", t("pours.closed_title")), h("div.muted", t("pours.final") + ": " + (c.final ? t("final." + c.final) : "—") + (c.closure_note ? " — " + c.closure_note : ""))),
        App.can("cases.close") ? h("button.btn", { onclick: async () => { await App.post(`/api/cases/${c.id}/reopen`); App.updateCaseAlerts(); reload(); } }, icon("rotate-ccw"), t("pours.reopen")) : null];
    }
    const earlyCard = c.early_pct != null ? h("div.alert." + (c.early_low ? "err" : "ok"), { style: { marginTop: "12px" } }, icon(c.early_low ? "alert-triangle" : "circle-check"),
      h("div", h("b", t("pours.early_title")), " — ", t(c.early_low ? "pours.early_bad" : "pours.early_ok", { p: c.early_pct, m: App.state.critValues.CUBE_EARLY_MIN_PCT }))) : null;
    const tone = c.alert === "overdue" || c.stage === "awaiting_designer" ? "err" : c.stage === "ready_to_close" ? "ok" : c.stage === "closed" ? "info" : "warn";
    const actionCard = h("div.alert." + tone, { style: { padding: "16px 18px", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "14px", marginTop: "16px" } }, action);

    function linkModal(codes) {
      const types = App.state.types.filter((x) => codes.includes((x.code || "").split("~")[0]));
      const list = h("div", App.loading());
      const md = App.modal({ title: t("pours.link_existing"), size: "lg", body: list });
      App.get("/api/reports", { test_type_id: types.map((x) => x.id), page_size: 100, sort: "test_date" }).then((d) => {
        App.clear(list);
        const items = d.items.filter((r) => r.case_id !== c.id);
        if (!items.length) return list.appendChild(App.empty("file-text", t("reports.none")));
        list.appendChild(h("table.tbl.compact", h("tbody", items.map((r) => h("tr.clickable", { onclick: async () => {
          await App.post(`/api/cases/${c.id}/link`, { report_id: r.id }); md.close(); App.toast(t("common.done")); App.updateCaseAlerts(); reload();
        } }, h("td", h("b.ltr", r.report_no)), h("td.small", r.project_name || ""), h("td.num.small", r.test_date ? App.fmtDate(r.test_date) : ""), h("td", App.resultBadge(r.result)),
          h("td.small.muted", r.case_id ? t("pours.linked_other") : ""))))));
      });
    }
    function designerModal() {
      const d = { name: c.designer_name || "", date: c.designer_date || App.today(), decision: c.designer_decision || "", opinion: c.designer_opinion || "" };
      const md = App.modal({ title: t("pours.record_designer"), size: "lg", body: h("div.form-grid",
        App.field(t("pours.designer_name"), h("input", { type: "text", value: d.name, oninput: (e) => (d.name = e.target.value) }), { cls: "w-half" }),
        App.field(t("pours.designer_date"), App.dateInput(d.date || "", (v) => (d.date = v)), { cls: "w-half" }),
        h("div.field.w-full", h("label.lbl", t("pours.decision"), h("span.req", "*")), h("div.stack.gap-sm", ["accepted", "accepted_conditions", "strengthening", "demolish", "further_tests"].map((k) =>
          h("label.check", h("input", { type: "radio", name: "dec", checked: d.decision === k, onchange: () => (d.decision = k) }), t("decision." + k))))),
        App.field(t("pours.opinion"), h("textarea", { rows: 4, value: d.opinion, oninput: (e) => (d.opinion = e.target.value) }), { cls: "w-full", hint: t("pours.opinion_hint") })),
        footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.primary", { onclick: async () => {
          if (!d.decision) return App.toast(t("valid.required") + ": " + t("pours.decision"), "err");
          await App.post(`/api/cases/${c.id}/designer`, d); md.close(); App.toast(t("common.saved")); App.updateCaseAlerts(); reload();
        } }, t("common.save"))] });
    }
    function closeModal() {
      let note = "";
      const md = App.modal({ title: t("pours.close_case"), body: h("div.stack", h("div", t("pours.close_confirm", { no: c.case_no })),
        App.field(t("pours.closure_note"), h("textarea", { rows: 3, oninput: (e) => (note = e.target.value) }))),
        footer: [h("button.btn", { onclick: () => md.close() }, t("common.cancel")), h("button.btn.success", { onclick: async () => {
          await App.post(`/api/cases/${c.id}/close`, { note }); md.close(); App.toast(t("pours.closed_toast")); App.updateCaseAlerts(); reload();
        } }, icon("circle-check"), t("pours.close_case"))] });
    }

    const info = (k, v) => h("div.info-item", h("div.k", k), h("div.v", v == null || v === "" ? h("span.faint", "—") : v));
    const reportsCard = h("div.card", h("div.card-head", h("h3", icon("file-text", "sm"), t("pours.linked_reports"), h("span.badge.outline", c.reports.length))),
      c.reports.length ? h("div.table-wrap", h("table.tbl", h("tbody", c.reports.map((r) => h("tr.clickable", { onclick: (e) => !e.target.closest("button") && App.go("#/reports/" + r.id) },
        h("td", h("b.ltr", r.report_no)), h("td", App.typeLabel(r)), h("td.num.small", App.fmtDate(r.test_date)), h("td", App.resultBadge(r.result)), h("td", App.statusBadge(r.status)),
        h("td.actions-cell", manage ? h("button.btn.sm.ghost", { title: t("pours.unlink"), onclick: async () => {
          if (!(await App.confirm({ message: t("pours.unlink_confirm", { no: r.report_no }) }))) return;
          await App.post(`/api/cases/${c.id}/link`, { report_id: r.id, unlink: true }); reload();
        } }, icon("x", "sm"), t("pours.unlink")) : null))))))
        : h("div.card-body.faint.small", t("pours.no_reports")));

    const designerCard = c.designer_decision ? h("div.card", h("div.card-head", h("h3", icon("user", "sm"), t("pours.step_designer")), manage && !c.closed_at ? h("div.actions", h("button.btn.sm", { onclick: designerModal }, icon("pencil", "sm"), t("common.edit"))) : null),
      h("div.card-body.stack", h("div.info-grid", info(t("pours.designer_name"), c.designer_name), info(t("pours.designer_date"), c.designer_date ? App.fmtDate(c.designer_date) : null), info(t("pours.decision"), h("b", t("decision." + c.designer_decision)))),
        c.designer_opinion ? h("div", { style: { whiteSpace: "pre-wrap" } }, c.designer_opinion) : null)) : null;

    const filesCard = h("div.card", h("div.card-head", h("h3", icon("paperclip", "sm"), t("pours.files"), h("span.badge.outline", c.files.length))),
      h("div.card-body", c.files.length ? h("div.file-list", { style: { marginTop: 0, marginBottom: "12px" } }, c.files.map((f) => C.fileCard({ name: f.original_name, size: f.size, src: "/api/case-files/" + f.id, caption: f.caption,
        onOpen: () => window.open("/api/case-files/" + f.id, "_blank"),
        onRemove: manage ? async () => { if (await App.confirm({ message: t("files.confirm_delete", { name: f.original_name }), danger: true })) { await App.del("/api/case-files/" + f.id); reload(); } } : null }))) : null,
        manage ? C.dropzone({ title: t("pours.files_drop"), sub: t("pours.files_sub"), onFiles: async (fs) => {
          const fd = new FormData(); fs.forEach((x) => fd.append("files", x));
          try { await App.upload(`/api/cases/${c.id}/files`, fd); reload(); } catch (e) { App.toast(App.errMsg(e), "err"); }
        } }) : null));

    const noteInp = h("input", { type: "text", placeholder: t("pours.add_note_ph") });
    const timeline = h("div.card", h("div.card-head", h("h3", icon("clock", "sm"), t("pours.timeline"))), h("div.card-body",
      manage ? h("div.row.mb", noteInp, h("button.btn", { onclick: async () => { if (!noteInp.value.trim()) return; await App.post(`/api/cases/${c.id}/note`, { text: noteInp.value }); reload(); } }, t("pours.add_note"))) : null,
      h("ul.timeline", c.events.map((e) => {
        let d = null; try { d = JSON.parse(e.details || "null"); } catch (x) {}
        const extra = d ? d.text || d.report_no || (d.decision ? t("decision." + d.decision) : "") || d.note || d.name || "" : "";
        return h("li", h("div.row.between", h("span", h("b", t("event." + e.event)), extra ? [" — ", e.event === "note" ? C.linkify(extra, true) : extra] : ""), h("span.small.faint", (e.username || "") + " · " + App.fmtDateTime(e.created_at))));
      }))));

    App.renderPage(c.case_no,
      App.pageHead(h("span.row", h("span.ltr", c.case_no), App.stageBadge(c)), "hourglass",
        [h("a.btn.ghost", { href: "#/pours" }, t("common.back")),
          manage ? h("button.btn", { onclick: () => pourModal(c, reload) }, icon("pencil"), t("common.edit")) : null,
          manage ? h("button.btn.ghost.icon-only", { title: t("common.delete"), onclick: async () => {
            if (!(await App.confirm({ message: t("pours.delete_confirm"), danger: true }))) return;
            await App.del("/api/cases/" + c.id); App.updateCaseAlerts(); App.go("#/pours");
          } }, icon("trash-2")) : null],
        [c.project_name, c.part_name, c.element, c.location].filter(Boolean).join(" · ")),
      stepper, actionCard, earlyCard,
      h("div.grid", { style: { gridTemplateColumns: "minmax(0,2fr) minmax(0,1fr)", marginTop: "16px" } },
        h("div.stack", { style: { gap: "16px" } }, reportsCard, designerCard, filesCard, timeline),
        h("div.card", h("div.card-head", h("h3", icon("info", "sm"), t("form.basic_info"))), h("div.card-body", h("div.stack",
          info(t("pours.pour_date"), h("span.num", App.fmtDate(c.pour_date))), info(t("pours.age"), t("pours.n_days", { n: c.age_days })),
          info(t("pours.due"), h("span.num", App.fmtDate(c.due_date))), info(t("pours.remind"), h("span.num", App.fmtDate(c.remind_date))),
          info(t("report.project"), c.project_name), info(t("report.part"), c.part_name), info(t("report.element"), c.element), info(t("report.location"), c.location),
          info(t("pours.spec"), c.spec_strength != null ? c.spec_strength + " MPa" : null), info(t("pours.volume"), c.volume != null ? c.volume + " m³" : null),
          info(t("report.supplier"), c.supplier), info(t("pours.cube_id"), c.cube_id),
          c.notes ? info(t("report.notes"), C.linkify(c.notes)) : null)))));
  }, { perm: "cases.view", nav: "/pours" });
})();
