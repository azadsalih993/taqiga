/* فەحسی نوێ / دەستکاری ڕاپۆرت */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon, C = App.C;

  /* ---------- هەنگاوی ١: هەڵبژاردنی جۆری فەحس ---------- */
  App.route("/new", () => {
    const types = App.state.types.filter((x) => x.active && !x.deleted_at);
    const byCat = {};
    types.forEach((ty) => (byCat[ty.category || t("types.uncategorized")] = byCat[ty.category || t("types.uncategorized")] || []).push(ty));
    App.renderPage(t("nav.new_test"),
      App.pageHead(t("form.choose_type"), "flask-conical", App.can("testtypes.manage") ? [h("a.btn", { href: "#/test-types/new" }, icon("plus"), t("types.new"))] : null, t("form.choose_type_sub")),
      types.length ? Object.keys(byCat).map((cat) => h("div.mb", h("div.nav-group", { style: { color: "var(--text-3)", paddingInline: 0 } }, cat),
        h("div.grid.c3", byCat[cat].map((ty) => h("button.card.type-card", { style: { "--c": ty.color }, onclick: () => App.go("#/new/" + ty.id) },
          h("div.tc-icon", icon("flask-conical")),
          h("div.grow", h("h3", App.loc(ty)), h("div.tc-code", ty.code + (ty.standard ? " · " + ty.standard : "")),
            h("div.small.muted.mt", { style: { marginTop: "6px" } }, t("types.fields_count", { n: (ty.fields || []).filter((f) => f.active).length }) + " · " + t("types.reports_count", { n: ty.reports_count }))))))))
        : App.empty("flask-conical", t("types.none"), t("types.none_sub"), App.can("testtypes.manage") ? h("a.btn.primary", { href: "#/test-types/new" }, icon("plus"), t("types.new")) : null));
  }, { perm: "reports.create", nav: "/new" });

  App.route("/new/:typeId", (p, q) => openForm({ typeId: Number(p.typeId), caseId: q.case ? Number(q.case) : null }), { perm: "reports.create", nav: "/new" });
  App.route("/reports/:id/edit", (p) => openForm({ id: Number(p.id) }), { perm: "reports.edit", nav: "/reports" });

  async function openForm({ typeId, id, caseId }) {
    App.renderPage(t("nav.new_test"), App.loading());
    await App.refreshCatalog();
    let existing = null;
    if (id) {
      existing = (await App.get("/api/reports/" + id)).item;
      typeId = existing.test_type_id;
    }
    const type = App.typeById(typeId) || (await App.get("/api/test-types/" + typeId)).item;
    if (!type) return App.go("#/new");
    // ستانداردەکان: ڕاپۆرتی کۆن بەهای کاتی خۆی بەکاردەهێنێت
    const crit = Object.assign({}, App.state.critValues, (existing && existing.criteria_snapshot) || {});
    const fields = Formula.resolveSpecs((type.fields || []).filter((f) => f.active), crit);
    let theCase = null;
    if (caseId) { try { theCase = (await App.get("/api/cases/" + caseId)).item; } catch (e) { theCase = null; } }
    const rep = existing
      ? { ...existing, data: JSON.parse(JSON.stringify(existing.data || {})), tag_ids: new Set(existing.tags.map((x) => x.id)), result_mode: existing.result === existing.result_auto && existing.result_auto ? "auto" : "manual" }
      : { test_type_id: type.id, status: "draft", result: "pending", result_mode: "auto", test_date: App.today(), data: {}, tag_ids: new Set(), technician: App.state.user.full_name || "" };
    if (theCase) {
      // پڕکردنەوەی خۆکار لە زانیاری کەیسی ڕشتن
      rep.case_id = theCase.id;
      if (theCase.project_id) rep.project_id = theCase.project_id;
      if (theCase.part_id) rep.part_id = theCase.part_id;
      if (theCase.element) rep.element = theCase.element;
      if (theCase.location) rep.location = theCase.location;
      if (theCase.supplier) rep.supplier = theCase.supplier;
      const has = (k) => fields.some((f) => f.key === k);
      if (has("casting_date")) rep.data.casting_date = theCase.pour_date;
      if (has("spec_strength") && theCase.spec_strength != null) rep.data.spec_strength = theCase.spec_strength;
      if (has("cube_id") && theCase.cube_id) rep.data.cube_id = theCase.cube_id;
      if (has("cube_age")) rep.data.cube_age = Math.round((new Date(rep.test_date) - new Date(theCase.pour_date)) / 86400000);
      if (has("structural_member") && theCase.element) rep.data.structural_member = theCase.element;
    }
    const legacy = existing ? (existing.field_snapshot || []).filter((f) => !fields.some((x) => x.key === f.key) && existing.data[f.key] != null) : [];
    const pending = []; // {file, caption}
    let importToken = null;
    let errors = {};
    let saving = false;

    /* --- پاشەکەوتی خۆکاری ڕەشنووس (بۆ بڕانی کارەبا / داخستنی کتوپڕی بەرنامە) --- */
    const uid = (App.state.user || {}).id;
    const draftKey = "lab.draft." + uid + "." + (existing ? "r" + existing.id : "t" + type.id + (caseId ? "c" + caseId : ""));
    const dropDraft = () => { try { localStorage.removeItem(draftKey); } catch (e) { /* ignore */ } };
    const saveDraft = App.debounce(() => {
      if (!App.state.dirty) return;
      const copy = Object.assign({}, rep, { tag_ids: [...rep.tag_ids] });
      ["attachments", "tags", "field_snapshot", "type_snapshot", "criteria_snapshot", "mentions", "mentioned_by", "case"].forEach((k) => delete copy[k]);
      try { localStorage.setItem(draftKey, JSON.stringify({ at: new Date().toISOString(), base: existing ? existing.updated_at : null, rep: copy })); }
      catch (e) { /* پڕبوونی localStorage — تەنها ڕەشنووس */ }
    }, 700);
    const markDirty = () => { App.state.dirty = true; saveDraft(); };
    let restored = false;
    let draft = null;
    try { draft = JSON.parse(localStorage.getItem(draftKey) || "null"); } catch (e) { draft = null; }
    if (draft && draft.rep) {
      const choice = await new Promise((resolve) => {
        let done = false;
        const pick = (v) => { done = true; md.close(); resolve(v); };
        const changed = existing && draft.base && draft.base !== existing.updated_at;
        const md = App.modal({ title: t("draft.title"), size: "sm",
          body: h("div.stack", h("div", t("draft.msg", { d: App.fmtDateTime(draft.at.slice(0, 19).replace("T", " ")) })),
            changed ? h("div.alert.warn", icon("alert-triangle"), t("draft.changed_since")) : null,
            h("div.small.muted", t("draft.files_note"))),
          footer: [h("button.btn.danger-ghost", { onclick: () => pick("discard") }, icon("trash-2", "sm"), t("draft.discard")),
            h("button.btn.primary", { onclick: () => pick("restore") }, icon("rotate-ccw", "sm"), t("draft.restore"))],
          onClose: () => { if (!done) resolve(null); } });
      });
      if (choice === "restore") {
        Object.assign(rep, draft.rep);
        rep.tag_ids = new Set(draft.rep.tag_ids || []);
        restored = true;
      } else if (choice === "discard") dropDraft();
    }
    App.onDiscard = dropDraft;
    // ڕەشنووسی کۆنتر لە ٣٠ ڕۆژ لادەبرێن
    try {
      const old = Date.now() - 30 * 86400000;
      Object.keys(localStorage).filter((k) => k.startsWith("lab.draft.")).forEach((k) => {
        try { const d = JSON.parse(localStorage.getItem(k)); if (!d || Date.parse(d.at) < old) localStorage.removeItem(k); } catch (e) { localStorage.removeItem(k); }
      });
    } catch (e) { /* ignore */ }
    const root = h("div");

    /* --- report no preview --- */
    const rno = h("input", { type: "text", class: "ltr", value: existing ? existing.report_no : "", placeholder: "…", oninput: (e) => { rep.report_no = e.target.value; markDirty(); } });
    const loadPreview = async () => {
      if (existing) return;
      try { const r = await App.get("/api/reports/next-number", { test_type_id: type.id, project_id: rep.project_id, test_date: rep.test_date }); rno.placeholder = r.report_no + "  (" + t("form.auto") + ")"; } catch (e) {}
    };

    /* --- هەنگاوی ١: سەرەی ڕاپۆرت --- */
    // ڕاپۆرتی نوێ ← لە هەنگاوی ١ دەست پێدەکات؛ دەستکاری ← سەرە پێچراوەتەوە
    let step = existing || (theCase && theCase.project_id) ? 2 : 1;
    let sugg = {};
    const HEAD_KEYS = ["supervisor_company", "design_office", "supervisor_engineer", "office_engineer"];
    const applyProjectDefaults = (pid, onlyEmpty) => {
      const p = App.state.projects.find((x) => x.id === pid);
      if (!p) return;
      HEAD_KEYS.forEach((k) => { if (p[k] && (!onlyEmpty || !rep[k])) rep[k] = p[k]; });
    };
    if (!existing && rep.project_id) applyProjectDefaults(rep.project_id, true);
    if (!existing && !rep.lab_name) { try { rep.lab_name = localStorage.getItem("lab.lastLabName") || ""; } catch (e) {} }
    let suggLoaded = false;
    const loadSugg = async (rebuild) => {
      try { sugg = await App.get("/api/reports/suggestions", { project_id: rep.project_id || "" }); } catch (e) { sugg = {}; }
      suggLoaded = true;
      if (rebuild && step === 1) return build();
      for (const k of Object.keys(sugg)) {
        const dl = root.querySelector("#sg-" + k);
        if (dl) App.add(App.clear(dl), sugg[k].map((v) => h("option", { value: v })));
      }
    };
    const datalists = () => h("div.hidden", HEAD_KEYS.concat(["element", "location", "supplier", "technician"]).map((k) => h("datalist#sg-" + k, (sugg[k] || []).map((v) => h("option", { value: v })))));
    const bind = (key, attrs) => h("input", Object.assign({ type: "text", value: rep[key] || "", list: "sg-" + key, autocomplete: "off", oninput: (e) => { rep[key] = e.target.value; markDirty(); } }, attrs || {}));
    const dateInp = App.dateInput(rep.test_date || "", (v) => { rep.test_date = v; markDirty(); loadPreview(); });
    // لیستی هەڵبژاردن بۆ خانە دەقییەکانی سەرە: هەڵبژاردن یان زیادکردنی ڕاستەوخۆ
    const pick = (key, ph, onPicked) => C.combo({
      items: (sugg[key] || []).concat(rep[key] && !(sugg[key] || []).includes(rep[key]) ? [rep[key]] : []).map((v) => ({ value: v, label: v })),
      value: rep[key] || null, placeholder: ph || t("form.pick_or_add"), createLabel: t("common.add"),
      onChange: (v) => { rep[key] = v || ""; markDirty(); onPicked && onPicked(v); },
      onCreate: async (text) => {
        await App.post("/api/reports/suggestions", { kind: key, value: text, project_id: rep.project_id });
        (sugg[key] = sugg[key] || []).unshift(text);
        return text;
      },
    });
    // هەر بڕگەیەک دەکرێت ئەندازیار/کۆمپانیای جیاوازی هەبێت ← کۆتا بەهاکانی هەمان بڕگە پڕ دەکرێنەوە
    const onElement = async (el) => {
      if (!el) return;
      try {
        const r = (await App.get("/api/reports/element-defaults", { element: el, project_id: rep.project_id || "", part_id: rep.part_id || "" })).item;
        if (r) {
          let n = 0;
          HEAD_KEYS.forEach((k) => { if (r[k] && rep[k] !== r[k]) { rep[k] = r[k]; n++; } });
          if (n) { build(); App.toast(t("form.element_filled", { e: el })); }
        }
      } catch (e) { /* ignore */ }
    };
    const partBox = h("div");
    const renderPart = () => App.clear(partBox).appendChild(C.partPicker(rep.project_id, rep.part_id, (v) => { rep.part_id = v; markDirty(); }));
    const headerGrid = () => h("div.form-grid",
      h("div.field.w-half" + (errors.project_id ? ".invalid" : ""), h("label.lbl", t("report.project"), h("span.req", "*")),
        C.projectPicker(rep.project_id, (v) => {
          rep.project_id = v; rep.part_id = null; markDirty(); loadPreview();
          applyProjectDefaults(v, false); loadSugg(true);
        }), h("div.hint", t("form.project_hint"))),
      h("div.field.w-half", h("label.lbl", t("report.part")), partBox, h("div.hint", t("form.part_hint"))),
      App.field(t("report.element"), pick("element", t("form.element_pick"), onElement), { cls: "w-half", hint: t("form.element_hint") }),
      App.field(t("report.lab_name"), pick("lab_name", t("form.lab_pick"), (v) => { try { localStorage.setItem("lab.lastLabName", v || ""); } catch (e) {} }), { cls: "w-half", hint: t("form.lab_hint") }),
      h("div.form-sep", icon("users", "sm"), t("form.supervision")),
      App.field(t("report.supervisor_company"), pick("supervisor_company"), { cls: "w-half" }),
      App.field(t("report.design_office"), pick("design_office"), { cls: "w-half" }),
      App.field(t("report.supervisor_engineer"), pick("supervisor_engineer"), { cls: "w-half" }),
      App.field(t("report.office_engineer"), pick("office_engineer"), { cls: "w-half" }),
      h("div.form-sep", icon("file-text", "sm"), t("form.report_details")),
      h("div.field.w-third", h("label.lbl", t("report.report_no")), rno, h("div.hint", t("form.report_no_hint"))),
      h("div.field.w-third" + (errors.test_date ? ".invalid" : ""), h("label.lbl", t("report.test_date"), h("span.req", "*")), dateInp, errors.test_date ? h("div.err", t("valid." + errors.test_date)) : null),
      App.field(t("report.sample_date"), App.dateInput(rep.sample_date || "", (v) => { rep.sample_date = v; markDirty(); }), { cls: "w-third" }),
      App.field(t("report.title"), bind("title", { placeholder: t("form.title_ph"), list: null }), { cls: "w-half" }),
      App.field(t("report.sample_no"), bind("sample_no", { list: null, class: "ltr", dir: "ltr" }), { cls: "w-half" }),
      App.field(t("report.location"), bind("location"), { cls: "w-third" }),
      App.field(t("report.supplier"), bind("supplier"), { cls: "w-third" }),
      App.field(t("report.technician"), bind("technician"), { cls: "w-third" }),
      datalists());
    const partName = () => { const p = App.state.projects.find((x) => x.id === rep.project_id); const pp = p && (p.parts || []).find((x) => x.id === rep.part_id); return pp ? pp.name : ""; };
    const headerSummary = () => {
      const p = App.state.projects.find((x) => x.id === rep.project_id);
      const item = (k, v) => v ? h("div.hs", h("span.k", k), h("span.v", v)) : null;
      return h("div.head-summary",
        item(t("report.project"), p ? p.name : t("report.no_project")), item(t("report.part"), partName()), item(t("report.element"), rep.element),
        item(t("report.lab_name"), rep.lab_name),
        item(t("report.supervisor_company"), rep.supervisor_company), item(t("report.design_office"), rep.design_office),
        item(t("report.supervisor_engineer"), rep.supervisor_engineer), item(t("report.office_engineer"), rep.office_engineer),
        item(t("report.test_date"), rep.test_date ? App.fmtDate(rep.test_date) : ""), item(t("report.report_no"), rep.report_no || (existing && existing.report_no)));
    };
    const goStep = (n) => {
      if (n === 2 && !rep.project_id && !existing) {
        errors = Object.assign({}, errors, { project_id: "required" });
        build();
        return App.toast(t("form.project_required"), "err");
      }
      if (n === 2 && errors.project_id) { errors = Object.assign({}, errors); delete errors.project_id; }
      step = n; build(); window.scrollTo({ top: 0, behavior: "smooth" });
    };

    /* --- result --- */
    const autoBadge = h("span");
    const resultGroup = h("div.btn-group");
    // سنوورەکانی شیش بۆ Grade 60 دانراون — ئاگادارکردنەوە بۆ گرەیدی تر
    const gradeWarn = h("div");
    const renderGradeWarn = () => {
      App.clear(gradeWarn);
      const g = rep.data && rep.data.steel_grade;
      if (g && !/grade\s*60/i.test(g) && fields.some((f) => f.key === "steel_grade"))
        gradeWarn.appendChild(h("div.alert.warn.mb", icon("alert-triangle"), t("form.grade_warn", { g })));
    };
    const renderResult = () => {
      renderGradeWarn();
      const auto = Formula.autoResult(fields, rep.data);
      App.clear(autoBadge).appendChild(auto ? App.resultBadge(auto) : h("span.faint.small", t("form.no_auto")));
      App.clear(resultGroup);
      const opts = [["auto", t("form.result_auto")], ["pass", t("result.pass")], ["fail", t("result.fail")], ["pending", t("result.pending")], ["na", t("result.na")]];
      for (const [k, label] of opts) {
        const on = k === "auto" ? rep.result_mode === "auto" : rep.result_mode !== "auto" && rep.result === k;
        resultGroup.appendChild(h("button.btn.sm" + (on ? ".on" : ""), { type: "button", onclick: () => {
          if (k === "auto") rep.result_mode = "auto"; else { rep.result_mode = "manual"; rep.result = k; }
          markDirty(); renderResult();
        } }, label));
      }
    };

    /* --- dynamic fields --- */
    const dataBox = h("div");
    const renderData = () => App.clear(dataBox).appendChild(fields.length ? C.dynamicForm(fields, rep.data, () => { markDirty(); renderResult(); }, errors, crit)
      : h("div.alert.info", icon("info"), t("form.no_fields"), App.can("testtypes.manage") ? h("a", { href: "#/test-types/" + type.id }, " " + t("types.edit")) : null));

    /* --- import --- */
    const importInfo = h("div");
    const importCard = h("div.card", h("div.card-head", h("h3", icon("file-up", "sm"), t("import.from_file")),
      h("div.actions", h("button.btn.sm.ghost", { type: "button", onclick: () => App.download(`/api/test-types/${type.id}/template.xlsx?lang=${App.state.lang}&mode=single`) }, icon("download", "sm"), t("import.template")))),
      h("div.card-body", C.dropzone({ multiple: false, title: t("import.drop_title"), sub: t("import.drop_sub"), iconName: "file-up", accept: ".xlsx,.xlsm,.csv,.pdf,.docx,.txt,.json,image/*", onFiles: (fs) => doImport(fs[0]) }), importInfo));

    async function doImport(file) {
      App.clear(importInfo).appendChild(h("div.row.mt", h("span.spinner"), t("import.reading")));
      const fd = new FormData();
      fd.append("file", file);
      fd.append("test_type_id", type.id);
      let res;
      try { res = await App.upload("/api/import/parse", fd); }
      catch (e) { App.clear(importInfo).appendChild(h("div.alert.err.mt", icon("alert-triangle"), App.errMsg(e))); return; }
      const recs = res.records || [];
      if (recs.length > 1) return bulkPrompt(res, file);
      if (existing) pending.push({ file, caption: t("files.source"), source: true });
      else importToken = res.token;
      if (!recs.length) {
        App.clear(importInfo).appendChild(h("div.alert.warn.mt", icon("info"), res.mode === "attach_only" ? t("import.attach_only") : t("import.no_match")));
        renderFiles();
        return;
      }
      applyRecord(recs[0]);
      const rec = recs[0];
      App.clear(importInfo).appendChild(h("div.alert.ok.mt", icon("circle-check"), h("div",
        h("b", t("import.filled", { n: rec.matched.length })), " — ", file.name,
        rec.unmatched.length ? h("div.small", t("import.unmatched") + ": " + rec.unmatched.slice(0, 12).map((u) => u.label).join("، ")) : null,
        rec.basics.project_name_unmatched ? h("div.small", t("import.project_unmatched") + ": " + rec.basics.project_name_unmatched) : null)));
      renderFiles();
      App.toast(t("import.filled", { n: rec.matched.length }));
    }
    function applyRecord(rec) {
      const b = rec.basics || {};
      for (const k of ["report_no", "title", "test_date", "sample_date", "sample_no", "location", "element", "supplier", "technician", "notes", "project_id", "part_id", "supervisor_company", "design_office", "supervisor_engineer", "office_engineer", "lab_name"]) {
        if (b[k] != null && b[k] !== "") rep[k] = b[k];
      }
      Object.assign(rep.data, rec.values || {});
      markDirty();
      build();
    }
    function bulkPrompt(res, file) {
      App.clear(importInfo).appendChild(h("div.alert.info.mt", icon("info"), h("div", t("import.multi", { n: res.records.length }),
        h("div.row.mt", h("button.btn.primary.sm", { onclick: () => { sessionStorage.setItem("lab.import", JSON.stringify({ res, type: type.id, filename: file.name })); App.state.dirty = false; App.go("#/import?resume=1"); } }, t("import.go_bulk")),
          h("button.btn.sm", { onclick: () => { importToken = existing ? null : res.token; applyRecord(res.records[0]); App.clear(importInfo); } }, t("import.use_first"))))));
    }

    /* --- tags --- */
    const tagsBox = h("div");
    const renderTags = () => App.clear(tagsBox).appendChild(C.tagPicker(rep.tag_ids, () => markDirty(), { allowCreate: true }));

    /* --- attachments --- */
    const filesBox = h("div.file-list");
    const renderFiles = () => {
      App.clear(filesBox);
      if (existing) {
        for (const a of existing.attachments) {
          filesBox.appendChild(C.fileCard({ name: a.original_name, size: a.size, src: `/api/attachments/${a.id}/file`, caption: a.caption, isSource: a.is_source,
            onOpen: () => window.open(`/api/attachments/${a.id}/file`, "_blank"),
            onCaption: (v) => App.put(`/api/attachments/${a.id}`, { caption: v }),
            onRemove: App.can("attachments.delete") ? async () => {
              if (!(await App.confirm({ message: t("files.confirm_delete", { name: a.original_name }), danger: true }))) return;
              await App.del(`/api/attachments/${a.id}`);
              existing.attachments = existing.attachments.filter((x) => x.id !== a.id);
              renderFiles();
            } : null }));
        }
      }
      if (importToken && !existing) filesBox.appendChild(h("div.file-card", h("div.thumb", icon("file-up")), h("div.meta", h("div.name", t("files.source")), h("div.faint", t("import.will_attach"))), h("span.badge.final.src-badge", t("files.source"))));
      pending.forEach((p, i) => filesBox.appendChild(C.fileCard({ name: p.file.name, size: p.file.size, file: p.file, caption: p.caption, isSource: p.source,
        onCaption: (v) => (p.caption = v), onRemove: () => { pending.splice(i, 1); renderFiles(); } })));
    };
    const attachCard = App.can("attachments.upload") ? h("div.card", h("div.card-head", h("h3", icon("paperclip", "sm"), t("files.attachments"))),
      h("div.card-body", C.dropzone({ onFiles: (fs) => { fs.forEach((f) => pending.push({ file: f, caption: "" })); markDirty(); renderFiles(); } }), filesBox)) : null;

    const notes = h("textarea", { rows: 3, value: rep.notes || "", placeholder: t("mention.ph"), oninput: (e) => { rep.notes = e.target.value; markDirty(); } });
    const notesBox = C.mentionArea(notes);

    /* --- save --- */
    const btnDraft = h("button.btn", { type: "button", onclick: () => save("draft") }, icon("save"), t("form.save_draft"));
    const btnFinal = h("button.btn.success", { type: "button", onclick: () => save("final") }, icon("circle-check"), t("form.save_final"));
    async function save(status, force) {
      if (saving) return;
      saving = true;
      btnDraft.disabled = btnFinal.disabled = true;
      const payload = { ...rep, status, tag_ids: [...rep.tag_ids], import_token: importToken, force: !!force };
      delete payload.attachments; delete payload.tags; delete payload.field_snapshot; delete payload.type_snapshot;
      try {
        const r = existing ? await App.put("/api/reports/" + existing.id, payload) : await App.post("/api/reports", payload);
        const saved = r.item;
        if (pending.length) {
          const fd = new FormData();
          pending.forEach((p) => { fd.append("files", p.file); fd.append("captions", p.caption || ""); });
          const prog = h("div.progress", h("div", { style: { width: "0%" } }));
          App.toast(t("files.uploading"), "warn");
          try {
            const up = await App.upload(`/api/reports/${saved.id}/attachments`, fd, (x) => (prog.firstChild.style.width = x * 100 + "%"));
            if (up.errors && up.errors.length) App.toast(up.errors.map((e) => e.name + ": " + t("err." + e.error)).join("\n"), "err");
          } catch (e) { App.toast(App.errMsg(e), "err"); }
        }
        App.state.dirty = false;
        dropDraft();
        App.toast(t("form.saved", { no: saved.report_no }));
        if (saved.auto_case) App.toast(t(saved.auto_case.request === "core" ? "failreq.toast_core" : "failreq.toast_designer", { no: saved.auto_case.case_no }), "warn");
        App.updateCaseAlerts && App.updateCaseAlerts();
        App.go(rep.case_id && !existing ? "#/pours/" + rep.case_id : "#/reports/" + saved.id);
      } catch (e) {
        if (e.status === 422 && e.data.fields) {
          errors = e.data.fields;
          if (errors.project_id || errors.test_date) step = 1;
          build();
          App.toast(t("form.fix_errors", { n: Object.keys(errors).length }), "err");
          const first = root.querySelector(".field.invalid");
          first && first.scrollIntoView({ behavior: "smooth", block: "center" });
        } else if (e.status === 409 && e.data.error === "conflict") {
          if (await App.confirm({ title: t("form.conflict_title"), message: t("form.conflict_msg"), danger: true, confirmText: t("form.overwrite") })) { saving = false; return save(status, true); }
        } else App.toast(App.errMsg(e), "err");
      } finally {
        saving = false;
        btnDraft.disabled = btnFinal.disabled = false;
      }
    }

    function build() {
      dateInp.setValue(rep.test_date || "");
      rno.value = rep.report_no || "";
      notes.value = rep.notes || "";
      renderPart();
      const stepper = h("div.steps",
        h("button.step" + (step === 1 ? ".on" : ".done"), { type: "button", onclick: () => goStep(1) }, h("span.n", step === 1 ? "1" : "✓"), t("form.step_head")),
        h("span.step-sep"),
        h("button.step" + (step === 2 ? ".on" : ""), { type: "button", onclick: () => goStep(2) }, h("span.n", "2"), t("form.step_data")));
      const top = [
        App.pageHead(existing ? t("form.edit_title", { no: existing.report_no }) : t("nav.new_test"), null,
          [h("a.btn.ghost", { href: existing ? "#/reports/" + existing.id : "#/new" }, t("common.cancel"))],
          h("span.row.gap-sm", h("span.type-dot", { style: { "--c": type.color } }), App.loc(type), type.standard ? h("span.faint", "· " + type.standard) : null)),
        existing && existing.status === "final" ? h("div.alert.warn.mb", icon("alert-triangle"), t("form.editing_final")) : null,
        theCase ? h("div.alert.info.mb", icon("hourglass"), h("div", t("form.for_case", { no: theCase.case_no, d: App.fmtDate(theCase.pour_date) }), " — ", h("a", { href: "#/pours/" + theCase.id }, t("common.view")))) : null,
        stepper];
      if (step === 1) {
        App.add(App.clear(root), ...top,
          h("div.card", h("div.card-head", h("h3", icon("info", "sm"), t("form.step_head")), h("div.actions", h("span.small.muted", t("form.step_head_sub")))), h("div.card-body", headerGrid())),
          h("div.sticky-foot", h("button.btn.primary", { type: "button", onclick: () => goStep(2) }, t("form.next_data"), icon("chevron-right", "flip-rtl")),
            existing ? btnDraft : null, h("span.grow"), h("span.small.faint", t("form.step_hint"))));
        if (!suggLoaded) loadSugg(true);
        return;
      }
      renderData(); renderResult(); renderTags(); renderFiles();
      App.add(App.clear(root), ...top,
        h("div.card.collapsed-head", h("div.card-head", h("h3", icon("info", "sm"), t("form.step_head")),
          h("div.actions", h("button.btn.sm", { type: "button", onclick: () => goStep(1) }, icon("pencil", "sm"), t("common.edit")))),
          h("div.card-body", headerSummary())),
        existing && existing.criteria_snapshot && Object.keys(existing.criteria_snapshot).some((k) => existing.criteria_snapshot[k] !== App.state.critValues[k])
          ? h("div.alert.info.mb", icon("shield-check"), t("form.old_criteria")) : null,
        importCard,
        gradeWarn,
        h("div.card", h("div.card-head", h("h3", icon("flask-conical", "sm"), t("form.test_data")), h("div.actions", h("span.small.muted", t("form.spec_hint")))), h("div.card-body", dataBox,
          legacy.length ? h("div.alert.info.mt", icon("archive"), h("div", h("b", t("form.legacy_fields")), h("div.small", legacy.map((f) => App.lbl(f) + ": " + JSON.stringify(rep.data[f.key])).join(" · ")))) : null)),
        h("div.grid.c2", { style: { marginTop: "16px" } },
          h("div.card", h("div.card-head", h("h3", icon("circle-check", "sm"), t("report.result")), h("div.actions", h("span.small.muted", t("form.auto_result") + ": "), autoBadge)),
            h("div.card-body.stack", resultGroup, App.field(t("report.notes"), notesBox, { hint: t("mention.hint") }))),
          h("div.card", h("div.card-head", h("h3", icon("tag", "sm"), t("nav.tags"))), h("div.card-body", tagsBox))),
        attachCard,
        h("div.sticky-foot", h("button.btn.ghost", { type: "button", onclick: () => goStep(1) }, icon("chevron-left", "flip-rtl"), t("form.back_head")),
          btnDraft, btnFinal, h("span.grow"), h("span.small.faint", "Ctrl+S → " + t("form.save_draft"))));
    }
    build();
    loadPreview();
    App.renderPage(existing ? t("form.edit_title", { no: existing.report_no }) : t("nav.new_test"), root);
    App.state.dirty = restored;
    if (restored) App.toast(t("draft.restored"));
    const onKey = (e) => {
      if (!document.body.contains(root)) return document.removeEventListener("keydown", onKey);
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); save(rep.status === "final" ? "final" : "draft"); }
    };
    document.addEventListener("keydown", onKey);
  }
})();
