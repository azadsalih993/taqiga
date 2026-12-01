"use client";
import { useState } from "react";
import { ExternalLink, Upload } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import { useRows } from "@/lib/hooks";
import { opts, useLookups } from "@/lib/scope-data";
import type { DocumentRow } from "@/lib/types";
import { useScope } from "./providers";
import { Badge, Button, Modal, inputCls } from "./ui";
import { DataTable } from "./ui/data-table";
import { RowActions } from "./row-actions";
import { useToast } from "./ui/toast";

const CATS: DocumentRow["category"][] = ["drawing", "specification", "contract", "report", "other"];
const size = (b?: number) => (!b ? "—" : b > 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.ceil(b / 1e3)} KB`);

export function DocumentsPanel({ projectId, contractId, defaultCategory = "drawing" }: { projectId?: string; contractId?: string; defaultCategory?: DocumentRow["category"] }) {
  const { t, date } = useI18n();
  const toast = useToast();
  const scope = useScope();
  const L = useLookups();
  const pid = projectId || scope.projectId;
  const { rows } = useRows("documents", { eq: { company_id: scope.companyId || undefined, project_id: pid || undefined, contract_id: contractId }, order: { col: "created_at", asc: false } });
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ title: "", category: defaultCategory, tower_id: "", project_id: pid ?? "" });
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);

  const openFile = async (d: DocumentRow) => {
    try { window.open(await getStore().fileUrl(d.file_path), "_blank", "noopener"); } catch (e) { toast((e as Error).message, "error"); }
  };
  const remove = async (d: DocumentRow) => {
    if (!confirm(t("confirmDelete"))) return;
    try { await getStore().removeFile(d.file_path).catch(() => {}); await getStore().remove("documents", d.id); toast(t("deleted")); } catch (e) { toast((e as Error).message, "error"); }
  };
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const project = L.project.get(form.project_id);
    if (!file || !project) return;
    setBusy(true);
    try {
      const safe = file.name.replace(/[^\w.\-]+/g, "_");
      const path = `${project.company_id}/${project.id}/${crypto.randomUUID()}-${safe}`;
      await getStore().upload(path, file);
      await getStore().insert("documents", { project_id: project.id, tower_id: form.tower_id || null, contract_id: contractId ?? null, category: form.category, title: form.title || file.name, file_path: path, file_name: file.name, size: file.size, mime: file.type });
      toast(t("saved")); setOpen(false); setFile(null); setForm((f) => ({ ...f, title: "" }));
    } catch (err) { toast((err as Error).message, "error"); }
    finally { setBusy(false); }
  };

  return (
    <>
      <DataTable rows={rows} initialSort={{ key: "created_at", dir: -1 }}
        toolbar={<Button className="ms-auto" onClick={() => { setForm((f) => ({ ...f, project_id: pid || L.projects[0]?.id || "" })); setOpen(true); }}><Upload size={16} />{t("upload")}</Button>}
        columns={[
          { key: "title", label: t("title"), render: (d) => <button onClick={() => openFile(d)} className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline">{d.title}<ExternalLink size={12} /></button>, value: (d) => d.title },
          { key: "category", label: t("category"), render: (d) => <Badge tone="draft">{t(`dc_${d.category}`)}</Badge>, value: (d) => d.category },
          ...(!pid ? [{ key: "project", label: t("project"), value: (d: DocumentRow) => L.project.get(d.project_id)?.name }] : []),
          { key: "tower", label: t("tower"), value: (d) => (d.tower_id ? L.tower.get(d.tower_id)?.name : "—") },
          { key: "file_name", label: t("file") },
          { key: "size", label: t("size"), value: (d) => d.size ?? 0, render: (d) => size(d.size), align: "end" },
          { key: "created_at", label: t("uploaded"), value: (d) => d.created_at, render: (d) => date(d.created_at) },
          { key: "a", label: "", render: (d) => <RowActions onDelete={() => remove(d)} /> },
        ]} />
      <Modal open={open} onClose={() => setOpen(false)} title={t("upload")}>
        <form onSubmit={submit} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {!projectId && (
            <label className="text-xs font-medium text-slate-600 sm:col-span-2">{t("project")} *
              <select required className={inputCls} value={form.project_id} onChange={(e) => setForm({ ...form, project_id: e.target.value, tower_id: "" })}>
                <option value="">—</option>{L.projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </label>
          )}
          <label className="text-xs font-medium text-slate-600">{t("title")}<input className={inputCls} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></label>
          <label className="text-xs font-medium text-slate-600">{t("category")}
            <select className={inputCls} value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value as DocumentRow["category"] })}>
              {CATS.map((c) => <option key={c} value={c}>{t(`dc_${c}`)}</option>)}
            </select>
          </label>
          <label className="text-xs font-medium text-slate-600">{t("tower")}
            <select className={inputCls} value={form.tower_id} onChange={(e) => setForm({ ...form, tower_id: e.target.value })}>
              <option value="">—</option>{opts(L.towers.filter((x) => x.project_id === form.project_id), (x) => x.name).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </label>
          <label className="text-xs font-medium text-slate-600">{t("file")} *
            <input required type="file" className={inputCls} accept=".pdf,.dwg,.dxf,.png,.jpg,.jpeg,.xlsx,.xls,.docx,.doc,.zip" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </label>
          <div className="flex justify-end gap-2 border-t pt-4 sm:col-span-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>{t("cancel")}</Button>
            <Button type="submit" disabled={busy || !file}>{t("upload")}</Button>
          </div>
        </form>
      </Modal>
    </>
  );
}
