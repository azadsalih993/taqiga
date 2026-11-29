/* باکئەپ و گەڕاندنەوە */
(function () {
  "use strict";
  const App = window.App, h = App.h, t = App.t, icon = App.icon, C = App.C;

  App.route("/backup", async () => {
    const [d, st, storage, cloud, skey] = await Promise.all([App.get("/api/backup"), App.get("/api/settings"), App.get("/api/storage").catch(() => null),
      App.get("/api/backup/cloud").catch(() => null), App.get("/api/backup/sync-key").catch(() => null)]);
    const s = st.settings;
    const canRestore = App.can("backup.restore");
    const reload = () => { App.updateBackupStatus(); App.render(); };

    /* status */
    const last = d.last ? new Date(d.last.replace(" ", "T")) : null;
    const next = last && s.backup_auto_enabled ? new Date(last.getTime() + s.backup_interval_hours * 3600000) : null;
    const ageH = last ? (Date.now() - last.getTime()) / 3600000 : null;
    const healthy = last && ageH < s.backup_interval_hours * 2 && !d.scheduler_error;
    const note = h("input", { type: "text", placeholder: t("backup.note_ph") });
    const nowBtn = h("button.btn.primary.lg", { onclick: async () => {
      nowBtn.disabled = true;
      App.add(App.clear(nowBtn), h("span.spinner", { style: { width: "16px", height: "16px", borderTopColor: "#fff" } }), t("backup.working"));
      try {
        const r = await App.post("/api/backup", { note: note.value });
        const mirr = (r.item.mirrored || []);
        App.toast(t("backup.created") + " — " + App.fmtSize(r.item.size));
        mirr.filter((m) => !m.ok).forEach((m) => App.toast(t("backup.mirror_failed") + ": " + m.dir + " — " + m.error, "err"));
        reload();
      } catch (e) { App.toast(App.errMsg(e), "err"); nowBtn.disabled = false; }
    } }, icon("database-backup"), t("backup.now"));

    const statusCard = h("div.card", h("div.card-body", h("div.row.top.wrap", { style: { gap: "24px" } },
      h("div.kpi", { style: { padding: 0 } }, h("div.kpi-icon.tone-" + (healthy ? "green" : "amber"), icon(healthy ? "shield-check" : "alert-triangle", "lg")),
        h("div", h("div.kpi-val", { style: { fontSize: "18px" } }, healthy ? t("backup.healthy") : last ? t("backup.attention") : t("backup.never")),
          h("div.kpi-label", t("backup.last") + ": " + (d.last ? App.fmtDateTime(d.last) : "—")),
          h("div.kpi-label", t("backup.next") + ": " + (s.backup_auto_enabled ? (next ? App.fmtDateTime(App.localStamp(next)) : t("backup.soon")) : t("backup.auto_off"))))),
      h("div.grow", { style: { minWidth: "260px" } }, h("div.stack.gap-sm", note, h("div", nowBtn))),
      storage ? h("div.small", { style: { minWidth: "220px" } }, h("table.kv-table", h("tbody",
        h("tr", h("td", t("backup.db_size")), h("td.num", App.fmtSize(storage.db))),
        h("tr", h("td", t("backup.files_size")), h("td.num", App.fmtSize(storage.attachments))),
        h("tr", h("td", t("backup.backups_size")), h("td.num", App.fmtSize(storage.backups)))))) : null),
      d.scheduler_error ? h("div.alert.err.mt", icon("alert-triangle"), d.scheduler_error) : null,
      h("div.small.muted.mt", t("backup.folder") + ": ", h("code.ltr", d.folder))));

    /* list */
    const kindBadge = (k) => h("span.badge." + ({ manual: "final", auto: "draft", startup: "draft", shutdown: "draft", pre_restore: "pending", pre_upgrade: "pending", pre_delete: "pending", imported: "na" }[k] || "na"), t("backup.kind_" + k));
    // دۆخی پشکنین: ✓ کەی پشکنراوە، ✗ تێکچووە
    const verBadge = (b) => !b.verified ? h("span.small.faint", t("backup.not_verified"))
      : b.verified.ok ? h("span.small", { style: { color: "var(--ok)" }, title: t("backup.verified_at") + ": " + b.verified.at }, "✓ " + App.fmtDate(b.verified.at))
        : h("span.badge.fail", { title: (b.verified.errors || []).join("\n") }, "✗ " + t("backup.damaged"));
    const tbody = h("tbody", d.items.map((b) => h("tr",
      h("td", h("div.num", App.fmtDateTime(b.created_at || b.modified)), h("div.small.faint.ltr", b.filename)),
      h("td", kindBadge(b.kind)),
      h("td.small", b.note || ""),
      h("td.num", App.fmtSize(b.size)),
      h("td.small", b.counts ? t("backup.counts", { r: b.counts.reports, a: b.counts.attachments }) : b.invalid ? h("span.spec-bad", t("backup.invalid")) : "—",
        b.warnings && (b.warnings.modified || b.warnings.missing) ? h("div.spec-bad", "⚠ " + t("backup.has_warnings", { m: b.warnings.modified || 0, x: b.warnings.missing || 0 })) : null),
      h("td", verBadge(b)),
      h("td.actions-cell",
        h("button.btn.sm", { title: t("backup.verify"), onclick: async (e) => {
          const btn = e.target.closest("button"); btn.disabled = true;
          const r = await App.post(`/api/backup/${b.filename}/verify`);
          btn.disabled = false;
          if (r.ok) App.toast(t("backup.verify_ok")); else App.toast(t("backup.verify_fail") + ": " + r.errors.join("; "), "err");
          reload();
        } }, icon("shield-check", "sm"), t("backup.verify")),
        h("button.btn.sm.ghost.icon-only", { title: t("common.download"), onclick: () => App.download(`/api/backup/${b.filename}/download`) }, icon("download", "sm")),
        canRestore ? h("button.btn.sm.danger-ghost", { onclick: () => restore(b) }, icon("rotate-ccw", "sm"), t("backup.restore")) : null,
        canRestore ? h("button.btn.sm.ghost.icon-only", { title: t("common.delete"), onclick: async () => {
          if (!(await App.confirm({ message: h("div.stack", h("div", t("backup.confirm_delete", { f: b.filename })), h("div.small.muted", t("backup.delete_hold"))), danger: true }))) return;
          try { await App.del(`/api/backup/${b.filename}`); App.toast(t("backup.deleted_hold")); reload(); }
          catch (e) { App.toast(App.errMsg(e), "err"); }
        } }, icon("trash-2", "sm")) : null))));

    async function restore(b) {
      const ok = await App.confirm({ title: t("backup.restore_title"), danger: true, confirmText: t("backup.restore"), typeToConfirm: "RESTORE",
        message: h("div.stack", h("div", t("backup.restore_msg", { d: App.fmtDateTime(b.created_at) })), h("div.alert.warn", icon("info"), t("backup.restore_safety"))) });
      if (!ok) return;
      const md = App.modal({ title: t("backup.restoring"), body: h("div.row", h("span.spinner"), t("backup.working")), closeOnBackdrop: false });
      try {
        const r = await App.post(`/api/backup/${b.filename}/restore`, { confirm: "RESTORE" });
        md.close();
        await App.confirm({ title: t("backup.restored"), message: t("backup.restored_msg", { f: r.safety_backup }), confirmText: t("common.ok") });
        location.reload();
      } catch (e) { md.close(); App.toast(App.errMsg(e), "err"); }
    }

    const uploadInput = h("input", { type: "file", accept: ".zip", class: "hidden", onchange: async (e) => {
      const fd = new FormData(); fd.append("file", e.target.files[0]);
      try { await App.upload("/api/backup/upload", fd); App.toast(t("backup.uploaded")); reload(); }
      catch (ex) { App.toast(App.errMsg(ex) + (ex.data && ex.data.details ? " — " + ex.data.details.join("; ") : ""), "err"); }
    } });

    /* settings */
    const cfg = { backup_auto_enabled: s.backup_auto_enabled, backup_interval_hours: s.backup_interval_hours, backup_keep_auto: s.backup_keep_auto, backup_keep_manual: s.backup_keep_manual,
      backup_on_startup: s.backup_on_startup, backup_on_exit: s.backup_on_exit, backup_mirror_dirs: (s.backup_mirror_dirs || []).join("\n") };
    // خانەی ژمارە: ژمارەی کوردی خۆکار دەبێتە ئینگلیزی (لە core.js)
    const num = (k, attrs) => h("input", Object.assign({ type: "text", inputmode: "numeric", class: "num", value: cfg[k], oninput: (e) => (cfg[k] = Number(App.latinNumber(e.target.value)) || 0) }, attrs || {}));
    const settingsCard = canRestore || App.can("settings.manage") ? h("div.card", h("div.card-head", h("h3", icon("settings", "sm"), t("backup.settings"))), h("div.card-body", h("div.form-grid",
      h("div.field.w-full", h("div.row.wrap", { style: { gap: "24px" } },
        App.switchEl(cfg.backup_auto_enabled, (v) => (cfg.backup_auto_enabled = v), t("backup.auto_enabled")),
        App.switchEl(cfg.backup_on_startup, (v) => (cfg.backup_on_startup = v), t("backup.on_startup")),
        App.switchEl(cfg.backup_on_exit, (v) => (cfg.backup_on_exit = v), t("backup.on_exit")))),
      App.field(t("backup.interval"), h("div.input-group", num("backup_interval_hours", { min: 1 }), h("span.addon", t("backup.hours"))), { cls: "w-third", hint: t("backup.interval_hint") }),
      App.field(t("backup.keep_auto"), num("backup_keep_auto"), { cls: "w-third", hint: t("backup.keep_hint") }),
      App.field(t("backup.keep_manual"), num("backup_keep_manual"), { cls: "w-third", hint: t("backup.keep_hint") }),
      App.field(t("backup.mirror"), h("textarea", { rows: 3, class: "ltr mono", value: cfg.backup_mirror_dirs, placeholder: "D:\\LabBackups\nE:\\USB\\Backup\nC:\\Users\\me\\OneDrive\\LabBackup", oninput: (e) => (cfg.backup_mirror_dirs = e.target.value) }), { cls: "w-full", hint: t("backup.mirror_hint") }),
      h("div.w-full", h("button.btn.primary", { onclick: async () => {
        try { await App.put("/api/settings", Object.assign({}, cfg, { backup_mirror_dirs: cfg.backup_mirror_dirs.split("\n").map((x) => x.trim()).filter(Boolean) })); App.toast(t("common.saved")); reload(); }
        catch (e) { App.toast(App.errMsg(e), "err"); }
      } }, icon("save"), t("common.save")))))) : null;

    /* folder */
    const folderInp = h("input", { type: "text", class: "ltr mono", value: d.custom_folder || "", placeholder: d.default_folder });
    const moveChk = h("input", { type: "checkbox", checked: true });
    const saveFolder = async (path) => {
      try {
        const r = await App.put("/api/backup/folder", { path, move_existing: moveChk.checked });
        App.toast(t("backup.folder_changed") + (r.moved ? " — " + t("backup.folder_moved", { n: r.moved }) : ""));
        (r.failed || []).forEach((f) => App.toast(f, "err"));
        reload();
      } catch (e) { App.toast(App.errMsg(e), "err"); }
    };
    const folderCard = canRestore ? h("div.card", h("div.card-head", h("h3", icon("hard-drive", "sm"), t("backup.folder"))), h("div.card-body.stack",
      d.custom_unavailable ? h("div.alert.warn", icon("alert-triangle"), t("backup.folder_unavailable", { f: d.custom_folder })) : null,
      h("div.small.muted", t("backup.folder_current") + ": ", h("code.ltr", d.folder)),
      h("div.row.wrap.gap-sm", h("div.grow", { style: { minWidth: "260px" } }, folderInp),
        d.can_pick ? h("button.btn", { onclick: async () => {
          try { const r = await App.post("/api/backup/pick-folder"); if (r.path) folderInp.value = r.path; } catch (e) { App.toast(t("backup.pick_unavailable"), "warn"); }
        } }, icon("hard-drive"), t("backup.browse")) : null,
        h("button.btn.primary", { onclick: () => { if (!folderInp.value.trim()) return App.toast(t("backup.folder_empty"), "err"); saveFolder(folderInp.value.trim()); } }, icon("save"), t("common.save")),
        d.custom_folder ? h("button.btn.ghost", { onclick: () => { folderInp.value = ""; saveFolder(""); } }, icon("rotate-ccw"), t("backup.folder_default")) : null),
      h("label.check", moveChk, t("backup.folder_move")),
      h("div.hint", t("backup.folder_hint")))) : null;

    /* کۆپی لە سێرڤەری ئینتەرنێتەوە بۆ ئەم کۆمپیوتەرە */
    let cloudCard = null, keyCard = null;
    if (canRestore && cloud) {
      const cu = h("input", { type: "text", class: "ltr", value: cloud.url || "", placeholder: "https://taqiga-name.duckdns.org" });
      const ck = h("input", { type: "password", class: "ltr", autocomplete: "off", placeholder: cloud.has_key ? "••••••••  (" + t("cloud.key_saved") + ")" : "lab_…" });
      const ci = h("input", { type: "text", inputmode: "numeric", class: "num", value: cloud.interval_hours || 6, style: { maxWidth: "90px" } });
      const st2 = cloud.last_pull ? h("div.alert." + (cloud.last_ok ? "ok" : "err"), icon(cloud.last_ok ? "circle-check" : "alert-triangle"),
        h("div.small", t("cloud.last") + ": " + App.fmtDateTime(cloud.last_pull) + " — " + (cloud.last_ok ? (cloud.last_file || "") : t("cloud.err_" + (cloud.last_error === "unauthorized" ? "key" : "net")) + " (" + (cloud.last_error || "") + ")"))) : null;
      cloudCard = h("div.card", h("div.card-head", h("h3", icon("download", "sm"), t("cloud.title"))), h("div.card-body.stack",
        h("div.small.muted", t("cloud.sub")), st2,
        h("div.form-grid", App.field(t("cloud.url"), cu, { cls: "w-full" }), App.field(t("cloud.key"), ck, { cls: "w-half", hint: t("cloud.key_hint") }),
          App.field(t("cloud.every"), h("div.input-group", ci, h("span.addon", t("backup.hours"))), { cls: "w-third" })),
        h("div.row.wrap.gap-sm",
          h("button.btn.primary", { onclick: async () => {
            try { await App.put("/api/backup/cloud", { url: cu.value, key: ck.value, interval_hours: Number(ci.value) || 6 }); App.toast(t("common.saved")); reload(); }
            catch (e) { App.toast(App.errMsg(e), "err"); }
          } }, icon("save"), t("common.save")),
          cloud.enabled ? h("button.btn", { onclick: async (e) => {
            const b = e.target.closest("button"); b.disabled = true; App.toast(t("cloud.pulling"), "warn");
            try { const r = await App.post("/api/backup/cloud/pull"); App.toast(r.skipped ? t("cloud.up_to_date") : t("cloud.done") + " — " + r.file); }
            catch (ex) { App.toast(t("cloud.failed") + ": " + ((ex.data && ex.data.error) || ""), "err"); }
            reload();
          } }, icon("download"), t("cloud.pull_now")) : null,
          cloud.enabled ? h("button.btn.ghost", { onclick: async () => {
            if (!(await App.confirm({ message: t("cloud.stop_confirm") }))) return;
            await App.put("/api/backup/cloud", { clear: true }); reload();
          } }, t("cloud.stop")) : null)));
    }
    if (canRestore && skey) {
      keyCard = h("div.card", h("div.card-head", h("h3", icon("key-round", "sm"), t("cloud.key_title"))), h("div.card-body.stack",
        h("div.small.muted", t("cloud.key_sub")),
        skey.exists ? h("div.small", "✓ " + t("cloud.key_exists") + " " + App.fmtDateTime(skey.created_at)) : null,
        h("div.row.wrap.gap-sm",
          h("button.btn", { onclick: async () => {
            if (skey.exists && !(await App.confirm({ message: t("cloud.key_replace"), danger: true }))) return;
            const r = await App.post("/api/backup/sync-key");
            const box = h("input", { type: "text", class: "ltr mono", value: r.key, readOnly: true, style: { width: "100%" } });
            App.modal({ title: t("cloud.key_title"), body: h("div.stack", h("div.alert.warn", icon("alert-triangle"), t("cloud.key_once")), box,
              h("button.btn.primary", { onclick: () => { box.select(); try { navigator.clipboard.writeText(r.key); } catch (e) {} App.toast(t("cloud.copied")); } }, icon("copy"), t("cloud.copy"))) });
            setTimeout(() => box.select(), 100);
          } }, icon("key-round"), skey.exists ? t("cloud.key_new2") : t("cloud.key_new")),
          skey.exists ? h("button.btn.ghost", { onclick: async () => { await App.del("/api/backup/sync-key"); reload(); } }, t("cloud.key_revoke")) : null)));
    }

    const integrityBox = h("div");
    const tools = h("div.card", h("div.card-head", h("h3", icon("hard-drive", "sm"), t("backup.tools"))), h("div.card-body.stack",
      h("div.row.wrap",
        ...[false, true].map((deep) => h("button.btn", { title: deep ? t("backup.deep_hint") : "", onclick: async () => {
          App.clear(integrityBox).appendChild(h("div.row", h("span.spinner"), deep ? t("backup.deep_working") : ""));
          const r = await App.post("/api/backup/integrity", { deep });
          const ref = (m) => "• " + m.original_name + (m.report_id ? " (#" + m.report_id + ")" : m.case_id ? " (" + t("pours.case") + " #" + m.case_id + ")" : "");
          App.clear(integrityBox).appendChild(h("div.alert." + (r.ok ? "ok" : "err"), icon(r.ok ? "circle-check" : "alert-triangle"), h("div",
            h("div", t("backup.db_check") + ": " + r.db), h("div", t("backup.fk_errors") + ": " + r.foreign_key_errors),
            h("div", t("backup.missing_files") + ": " + r.missing_files.length), r.missing_files.slice(0, 10).map((m) => h("div.small", ref(m))),
            r.deep ? h("div", t("backup.modified_files", { n: r.modified_files.length, c: r.checked })) : null,
            (r.modified_files || []).slice(0, 10).map((m) => h("div.small", ref(m))))));
        } }, icon("shield-check"), deep ? t("backup.deep_check") : t("backup.integrity"))),
        h("button.btn", { onclick: () => App.download("/api/backup/export-all.xlsx?lang=" + App.state.lang) }, icon("file-spreadsheet"), t("backup.export_all")),
        canRestore ? [h("button.btn", { onclick: () => uploadInput.click() }, icon("upload"), t("backup.upload")), uploadInput] : null),
      integrityBox, h("div.small.muted", t("backup.tools_hint"))));

    /* ئاگادارکردنەوەکانی سەلامەتی ئەرشیف */
    const warns = [];
    if (d.integrity_alert) warns.push(h("div.alert.err", icon("alert-triangle"), h("div", h("b", t("safety.files_changed")),
      h("div.small", t("safety.files_changed_hint", { m: (d.integrity_alert.modified || []).length, x: (d.integrity_alert.missing || []).length })),
      [...(d.integrity_alert.modified || []).slice(0, 5), ...(d.integrity_alert.missing || []).slice(0, 5)].map((f) => h("div.small.ltr.faint", f)),
      canRestore ? h("div.mt", h("button.btn.sm", { onclick: async () => {
        if (!(await App.confirm({ danger: true, confirmText: t("safety.accept"), message: t("safety.accept_msg") }))) return;
        try { await App.post("/api/backup/integrity/accept"); App.toast(t("common.saved")); reload(); } catch (e) { App.toast(App.errMsg(e), "err"); }
      } }, t("safety.accept"))) : null)));
    if ((d.damaged || []).length) warns.push(h("div.alert.err", icon("alert-triangle"), h("div", h("b", t("safety.backup_damaged", { n: d.damaged.length })),
      d.damaged.slice(0, 5).map((f) => h("div.small.ltr", f)), h("div.small", t("safety.backup_damaged_hint")))));
    if (d.location_risk) warns.push(h("div.alert.err", icon("alert-triangle"), h("div", h("b", t("safety.loc_" + d.location_risk)),
      h("div.small.ltr", d.data_dir), h("div.small", t("safety.loc_hint")))));
    if (d.clock_problem) warns.push(h("div.alert.warn", icon("clock"), h("div", h("b", t("safety.clock")), h("div.small", t("safety.clock_hint")))));
    if (d.db_health && !d.db_health.ok) warns.push(h("div.alert.err", icon("alert-triangle"), h("div", h("b", t("safety.db_bad")), h("div.small.ltr", d.db_health.detail), h("div.small", t("safety.db_bad_hint")))));
    if (!d.offsite) warns.push(h("div.alert.warn", icon("alert-triangle"), h("div", h("b", t("safety.no_offsite")), h("div.small", t("safety.no_offsite_hint")))));
    if (d.mirror_failed) warns.push(h("div.alert.err", icon("alert-triangle"), h("div", h("b", t("safety.mirror_failed")),
      (d.mirror_status.results || []).filter((r) => !r.ok).map((r) => h("div.small.ltr", r.dir + " — " + r.error)), h("div.small", t("safety.mirror_failed_hint")))));
    if (d.free_space != null && d.free_space < Math.max(d.data_size * 3, 1024 * 1024 * 1024))
      warns.push(h("div.alert.warn", icon("hard-drive"), h("div", h("b", t("safety.low_space")), h("div.small", t("safety.low_space_hint", { free: App.fmtSize(d.free_space), data: App.fmtSize(d.data_size) })))));
    App.renderPage(t("nav.backup"),
      App.pageHead(t("nav.backup"), "database-backup", null, t("backup.sub")),
      warns.length ? h("div.stack.mb", warns) : null,
      statusCard,
      folderCard,
      cloudCard || keyCard ? h("div.grid.c2", { style: { marginBottom: "16px" } }, cloudCard || h("div"), keyCard || h("div")) : null,
      h("div.card", h("div.card-head", h("h3", icon("archive", "sm"), t("backup.list")), h("span.badge.outline", d.items.length)),
        d.items.length ? h("div.table-wrap", h("table.tbl", h("thead", h("tr", h("th", t("backup.date")), h("th", t("backup.kind")), h("th", t("backup.note")), h("th", t("backup.size")), h("th", t("backup.content")), h("th", t("backup.verified_col")), h("th"))), tbody))
          : App.empty("database-backup", t("backup.none"))),
      h("div.grid.c2", { style: { marginTop: "16px" } }, settingsCard || h("div"), tools));
  }, { perm: ["backup.create", "backup.restore"] });
})();
