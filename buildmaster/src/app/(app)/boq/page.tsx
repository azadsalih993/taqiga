"use client";
import { useMemo, useRef, useState } from "react";
import { Download, FileDown, Plus, Upload } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import { useRows } from "@/lib/hooks";
import { opts, useLookups, useScoped } from "@/lib/scope-data";
import { boqCalc, boqTotals } from "@/lib/calc";
import { exportExcel, readExcel } from "@/lib/excel";
import { UNITS, type BoqItem, type Unit } from "@/lib/types";
import { useScope } from "@/components/providers";
import { Badge, Button, Card, Modal, PageHeader, ProgressBar, Select, Stat } from "@/components/ui";
import { DataTable, type Column } from "@/components/ui/data-table";
import { FormModal, useEditor } from "@/components/ui/form";
import { RowActions, useDelete } from "@/components/row-actions";
import { useToast } from "@/components/ui/toast";
import { boqFields, boqOnChange, STATUSES } from "@/components/boq-fields";

const XL_COLS = [
  ["item_code", "Item Code"], ["description", "Description"], ["discipline", "Discipline"], ["tower", "Tower"], ["floor", "Floor"], ["zone", "Zone"],
  ["unit", "Unit"], ["contract_qty", "Contract Qty"], ["approved_qty", "Approved Qty"], ["executed_qty", "Executed Qty"], ["remaining_qty", "Remaining Qty"],
  ["unit_rate", "Unit Rate"], ["contract_value", "Contract Value"], ["executed_value", "Executed Value"], ["remaining_value", "Remaining Value"],
  ["progress", "Progress %"], ["contractor", "Contractor"], ["contract_ref", "Contract Ref"], ["start_date", "Start Date"], ["completion_date", "Completion Date"], ["status", "Status"],
] as const;
const UNIT_ALIASES: Record<string, Unit> = { m: "m", "m2": "m2", "m²": "m2", sqm: "m2", "m3": "m3", "m³": "m3", cum: "m3", kg: "kg", ton: "ton", t: "ton", tonne: "ton", pcs: "pcs", piece: "pcs", nr: "pcs", no: "pcs", ls: "ls", "lump sum": "ls", lumpsum: "ls" };

export default function BoqPage() {
  const { t, num, money, date } = useI18n();
  const toast = useToast();
  const scope = useScope();
  const del = useDelete();
  const L = useLookups();
  const { rows: items } = useScoped("boq_items", { tower: true });
  const ed = useEditor<BoqItem>();
  const [detail, setDetail] = useState<BoqItem | null>(null);
  const [f, setF] = useState({ discipline: "", floor: "", contractor: "", status: "", unit: "" });
  const fileRef = useRef<HTMLInputElement>(null);

  const filtered = useMemo(() => items.filter((i) =>
    (!f.discipline || i.discipline_id === f.discipline) && (!f.floor || i.floor_id === f.floor) && (!f.contractor || i.contractor_id === f.contractor) &&
    (!f.status || i.status === f.status) && (!f.unit || i.unit === f.unit)), [items, f]);
  const tot = useMemo(() => boqTotals(filtered), [filtered]);
  const floorsForFilter = L.floors.filter((x) => !scope.towerId || x.tower_id === scope.towerId).sort((a, b) => a.level_no - b.level_no);

  const sumCol = (fn: (i: BoqItem) => number, fmt = (v: number) => num(v)) => (rows: BoqItem[]) => fmt(rows.reduce((s, i) => s + fn(i), 0));
  const columns: Column<BoqItem>[] = [
    { key: "item_code", label: t("itemCode"), render: (i) => <span className="font-mono text-xs font-semibold text-slate-900">{i.item_code}</span>, value: (i) => i.item_code },
    { key: "description", label: t("description"), className: "max-w-[280px] truncate", render: (i) => <span title={i.description}>{i.description}</span>, value: (i) => i.description },
    { key: "discipline", label: t("discipline"), value: (i) => L.discipline.get(i.discipline_id ?? "")?.name },
    ...(!scope.projectId ? [{ key: "project", label: t("project"), value: (i: BoqItem) => L.project.get(i.project_id)?.code || L.project.get(i.project_id)?.name }] : []),
    { key: "tower", label: t("tower"), value: (i) => L.tower.get(i.tower_id ?? "")?.name },
    { key: "floor", label: t("floor"), value: (i) => L.floor.get(i.floor_id ?? "")?.name },
    { key: "zone", label: t("zone"), value: (i) => L.zone.get(i.zone_id ?? "")?.name },
    { key: "unit", label: t("unit"), render: (i) => t(`u_${i.unit}`), value: (i) => i.unit },
    { key: "contract_qty", label: t("contractQty"), align: "end", render: (i) => num(i.contract_qty) },
    { key: "approved_qty", label: t("approvedQty"), align: "end", render: (i) => num(i.approved_qty) },
    { key: "executed_qty", label: t("executedQty"), align: "end", render: (i) => num(i.executed_qty) },
    { key: "remaining_qty", label: t("remainingQty"), align: "end", value: (i) => boqCalc(i).remainingQty, render: (i) => { const r = boqCalc(i).remainingQty; return <span className={r < 0 ? "text-red-600" : ""}>{num(r)}</span>; } },
    { key: "unit_rate", label: t("unitRate"), align: "end", render: (i) => num(i.unit_rate) },
    { key: "contract_value", label: t("totalContractValue_short"), align: "end", value: (i) => boqCalc(i).contractValue, render: (i) => num(boqCalc(i).contractValue, 0), total: sumCol((i) => boqCalc(i).contractValue, (v) => num(v, 0)) },
    { key: "executed_value", label: t("executedValue"), align: "end", value: (i) => boqCalc(i).executedValue, render: (i) => num(boqCalc(i).executedValue, 0), total: sumCol((i) => boqCalc(i).executedValue, (v) => num(v, 0)) },
    { key: "remaining_value", label: t("remainingValue"), align: "end", value: (i) => boqCalc(i).remainingValue, render: (i) => num(boqCalc(i).remainingValue, 0), total: sumCol((i) => boqCalc(i).remainingValue, (v) => num(v, 0)) },
    { key: "progress", label: t("progress"), value: (i) => boqCalc(i).progress, render: (i) => <ProgressBar value={boqCalc(i).progress} className="w-32" /> },
    { key: "contractor", label: t("contractor"), value: (i) => L.contractor.get(i.contractor_id ?? "")?.name },
    { key: "contract", label: t("contractRef"), value: (i) => L.contract.get(i.contract_id ?? "")?.contract_no },
    { key: "start_date", label: t("startDate"), render: (i) => date(i.start_date) },
    { key: "completion_date", label: t("completionDate"), render: (i) => date(i.completion_date) },
    { key: "status", label: t("status"), render: (i) => <Badge tone={i.status}>{t(`st_${i.status}`)}</Badge>, value: (i) => i.status },
    { key: "a", label: "", render: (i) => <RowActions onEdit={() => ed.edit(i)} onDelete={() => del("boq_items", i.id)} /> },
  ];

  const toXlRow = (i: BoqItem) => {
    const c = boqCalc(i);
    return {
      ...i, discipline: L.discipline.get(i.discipline_id ?? "")?.name, tower: L.tower.get(i.tower_id ?? "")?.name, floor: L.floor.get(i.floor_id ?? "")?.name,
      zone: L.zone.get(i.zone_id ?? "")?.name, contractor: L.contractor.get(i.contractor_id ?? "")?.name, contract_ref: L.contract.get(i.contract_id ?? "")?.contract_no,
      remaining_qty: c.remainingQty, contract_value: c.contractValue, executed_value: c.executedValue, remaining_value: c.remainingValue, progress: Number(c.progress.toFixed(2)),
    };
  };
  const doExport = () => exportExcel(`BOQ-${L.project.get(scope.projectId)?.code ?? "all"}-${new Date().toISOString().slice(0, 10)}`,
    [{ name: "BOQ", columns: XL_COLS.map(([key, header]) => ({ key, header })), rows: filtered.map(toXlRow) }]);
  const doTemplate = () => exportExcel("BOQ-import-template", [{
    name: "BOQ", columns: XL_COLS.filter(([k]) => !["remaining_qty", "contract_value", "executed_value", "remaining_value", "progress"].includes(k)).map(([key, header]) => ({ key, header })),
    rows: [{ item_code: "STR-001", description: "Reinforced concrete C35 for slabs", discipline: "Structural", tower: "Tower A", floor: "F1", zone: "", unit: "m3", contract_qty: 180, approved_qty: 180, executed_qty: 0, unit_rate: 115, contractor: "", contract_ref: "", start_date: "2026-01-01", completion_date: "2026-02-01", status: "not_started" }],
  }]);

  const doImport = async (file: File) => {
    const project = L.project.get(scope.projectId);
    if (!project) { toast(t("selectProjectFirst"), "error"); return; }
    try {
      const raw = await readExcel(file);
      const find = <T extends { id: string }>(rows: T[], label: (r: T) => string | undefined, v: unknown) => {
        const s = String(v ?? "").trim().toLowerCase(); if (!s) return null;
        return rows.find((r) => label(r)?.trim().toLowerCase() === s)?.id ?? null;
      };
      const existing = new Map(items.filter((i) => i.project_id === project.id).map((i) => [i.item_code.toLowerCase(), i]));
      let ok = 0, bad = 0;
      const inserts: Partial<BoqItem>[] = [];
      for (const r of raw) {
        const g = (h: string) => r[h.toLowerCase()];
        const code = String(g("Item Code") ?? "").trim(), desc = String(g("Description") ?? "").trim();
        const unit = UNIT_ALIASES[String(g("Unit") ?? "").trim().toLowerCase()];
        if (!code || !desc || !unit) { bad++; continue; }
        const towerId = find(L.towers.filter((x) => x.project_id === project.id), (x) => x.name, g("Tower"));
        const floorId = find(L.floors.filter((x) => x.tower_id === towerId), (x) => x.name, g("Floor"));
        const contractId = find(L.contracts.filter((c) => c.project_id === project.id), (c) => c.contract_no, g("Contract Ref"));
        const statusRaw = String(g("Status") ?? "").trim().toLowerCase().replace(/\s+/g, "_");
        const row: Partial<BoqItem> = {
          project_id: project.id, item_code: code, description: desc, unit,
          discipline_id: find(L.disciplines, (d) => d.name, g("Discipline")), tower_id: towerId, floor_id: floorId,
          zone_id: find(L.zones.filter((z) => z.floor_id === floorId), (z) => z.name, g("Zone")),
          contract_qty: Number(g("Contract Qty")) || 0, approved_qty: Number(g("Approved Qty") ?? g("Contract Qty")) || 0,
          executed_qty: Number(g("Executed Qty")) || 0, unit_rate: Number(g("Unit Rate")) || 0,
          contract_id: contractId, contractor_id: find(L.contractors, (c) => c.name, g("Contractor")) ?? (contractId ? L.contract.get(contractId)?.contractor_id : null) ?? null,
          start_date: g("Start Date") ? String(g("Start Date")).slice(0, 10) : null, completion_date: g("Completion Date") ? String(g("Completion Date")).slice(0, 10) : null,
          status: (STATUSES as readonly string[]).includes(statusRaw) ? (statusRaw as BoqItem["status"]) : "not_started",
        };
        const ex = existing.get(code.toLowerCase());
        if (ex) await getStore().update("boq_items", ex.id, row); else inserts.push(row);
        ok++;
      }
      for (let k = 0; k < inserts.length; k += 500) await getStore().insert("boq_items", inserts.slice(k, k + 500));
      toast(t("imported", { n: ok }) + (bad ? ` · ${t("importErrors", { n: bad })}` : ""), bad ? "error" : "ok");
    } catch (e) { toast((e as Error).message, "error"); }
  };

  return (
    <div>
      <PageHeader title={t("nav_boq")} actions={<>
        <Button variant="secondary" onClick={doTemplate}><FileDown size={16} />{t("downloadTemplate")}</Button>
        <Button variant="secondary" onClick={() => (scope.projectId ? fileRef.current?.click() : toast(t("selectProjectFirst"), "error"))}><Upload size={16} />{t("importExcel")}</Button>
        <Button variant="secondary" onClick={doExport}><Download size={16} />{t("exportExcel")}</Button>
        <Button onClick={ed.add}><Plus size={16} />{t("add")}</Button>
        <input ref={fileRef} type="file" accept=".xlsx" hidden onChange={(e) => { const fl = e.target.files?.[0]; if (fl) doImport(fl); e.target.value = ""; }} />
      </>} />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label={t("totalContractValue")} value={money(tot.contract)} sub={`${filtered.length} ${t("boqItems")}`} />
        <Stat label={t("executedValue")} value={money(tot.executed)} tone="green" />
        <Stat label={t("remainingValue")} value={money(tot.remaining)} tone="amber" />
        <Stat label={t("progress")} value={`${tot.progress.toFixed(1)}%`} tone="slate" />
      </div>
      <Card>
        <DataTable rows={filtered} columns={columns} onRowClick={setDetail} pageSize={50}
          toolbar={<>
            <Select className="w-36" label={t("discipline")} value={f.discipline} onChange={(v) => setF({ ...f, discipline: v })} placeholder={`${t("discipline")}: ${t("all")}`} options={opts(L.disciplines, (d) => d.name)} />
            {scope.projectId && <Select className="w-32" label={t("floor")} value={f.floor} onChange={(v) => setF({ ...f, floor: v })} placeholder={`${t("floor")}: ${t("all")}`} options={floorsForFilter.map((x) => ({ value: x.id, label: `${L.tower.get(x.tower_id)?.name ?? ""} ${x.name}` }))} />}
            <Select className="w-40" label={t("contractor")} value={f.contractor} onChange={(v) => setF({ ...f, contractor: v })} placeholder={`${t("contractor")}: ${t("all")}`} options={opts(L.contractors, (c) => c.name)} />
            <Select className="w-36" label={t("status")} value={f.status} onChange={(v) => setF({ ...f, status: v })} placeholder={`${t("status")}: ${t("all")}`} options={STATUSES.map((s) => ({ value: s, label: t(`st_${s}`) }))} />
            <Select className="w-28" label={t("unit")} value={f.unit} onChange={(v) => setF({ ...f, unit: v })} placeholder={`${t("unit")}: ${t("all")}`} options={UNITS.map((u) => ({ value: u, label: t(`u_${u}`) }))} />
            {Object.values(f).some(Boolean) && <Button variant="ghost" size="sm" onClick={() => setF({ discipline: "", floor: "", contractor: "", status: "", unit: "" })}>{t("clearFilters")}</Button>}
          </>} />
      </Card>

      <FormModal open={ed.open} onClose={ed.close} title={ed.row ? `${t("edit")} — ${ed.row.item_code}` : t("add")}
        initial={ed.row ?? { project_id: scope.projectId || L.projects[0]?.id, tower_id: scope.towerId || null, unit: "m3", status: "not_started", contract_qty: 0, approved_qty: 0, executed_qty: 0, unit_rate: 0 }}
        fields={(v) => boqFields(t, L, v)} onChange={boqOnChange(L)}
        extra={(v) => { const c = boqCalc(v as unknown as BoqItem); return (
          <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-3 text-xs sm:grid-cols-4">
            <div>{t("remainingQty")}<div className="font-semibold tabular-nums">{num(c.remainingQty)}</div></div>
            <div>{t("totalContractValue_short")}<div className="font-semibold tabular-nums">{num(c.contractValue)}</div></div>
            <div>{t("executedValue")}<div className="font-semibold tabular-nums">{num(c.executedValue)}</div></div>
            <div>{t("progress")}<div className="font-semibold tabular-nums">{c.progress.toFixed(1)}%</div></div>
          </div>); }}
        onSubmit={(v) => (ed.row ? getStore().update("boq_items", ed.row.id, v) : getStore().insert("boq_items", v))} />
      {detail && <BoqDetail item={items.find((i) => i.id === detail.id) ?? detail} onClose={() => setDetail(null)} onEdit={() => { ed.edit(detail); setDetail(null); }} />}
    </div>
  );
}

function BoqDetail({ item, onClose, onEdit }: { item: BoqItem; onClose: () => void; onEdit: () => void }) {
  const { t, num, date } = useI18n();
  const L = useLookups();
  const del = useDelete();
  const c = boqCalc(item);
  const { rows: entries } = useRows("progress_entries", { eq: { boq_item_id: item.id }, order: { col: "date", asc: false } });
  const [add, setAdd] = useState(false);
  const info: [string, React.ReactNode][] = [
    [t("project"), L.project.get(item.project_id)?.name], [t("tower"), L.tower.get(item.tower_id ?? "")?.name], [t("floor"), L.floor.get(item.floor_id ?? "")?.name],
    [t("zone"), L.zone.get(item.zone_id ?? "")?.name], [t("discipline"), L.discipline.get(item.discipline_id ?? "")?.name], [t("activity"), L.activity.get(item.activity_id ?? "")?.name],
    [t("contractor"), L.contractor.get(item.contractor_id ?? "")?.name], [t("contractRef"), L.contract.get(item.contract_id ?? "")?.contract_no],
    [t("startDate"), date(item.start_date)], [t("completionDate"), date(item.completion_date)], [t("unit"), t(`u_${item.unit}`)], [t("unitRate"), num(item.unit_rate)],
    [t("contractQty"), num(item.contract_qty)], [t("approvedQty"), num(item.approved_qty)], [t("executedQty"), num(item.executed_qty)], [t("remainingQty"), num(c.remainingQty)],
    [t("totalContractValue_short"), num(c.contractValue)], [t("executedValue"), num(c.executedValue)], [t("remainingValue"), num(c.remainingValue)],
    [t("status"), <Badge key="s" tone={item.status}>{t(`st_${item.status}`)}</Badge>],
  ];
  return (
    <Modal open onClose={onClose} wide title={<span><span className="font-mono">{item.item_code}</span> — {item.description}</span>}>
      <div className="mb-4"><ProgressBar value={c.progress} /></div>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-4">
        {info.map(([k, v]) => <div key={k}><dt className="text-xs text-slate-500">{k}</dt><dd className="font-medium text-slate-800">{v || "—"}</dd></div>)}
      </dl>
      <div className="mt-6">
        <div className="mb-2 flex items-center justify-between">
          <h4 className="text-sm font-semibold">{t("progressEntries")}</h4>
          <div className="flex gap-2"><Button size="sm" variant="secondary" onClick={onEdit}>{t("edit")}</Button><Button size="sm" onClick={() => setAdd(true)}><Plus size={14} />{t("addProgress")}</Button></div>
        </div>
        <DataTable rows={entries} searchable={false} dense pageSize={10} columns={[
          { key: "date", label: t("date") }, { key: "quantity", label: `${t("quantity")} (${t(`u_${item.unit}`)})`, align: "end", render: (e) => num(e.quantity), total: (r) => num(r.reduce((s, e) => s + e.quantity, 0)) },
          { key: "value", label: t("executedValue"), align: "end", value: (e) => e.quantity * item.unit_rate, render: (e) => num(e.quantity * item.unit_rate, 0) },
          { key: "note", label: t("notes") }, { key: "a", label: "", render: (e) => <RowActions onDelete={() => del("progress_entries", e.id)} /> },
        ]} />
      </div>
      <FormModal open={add} onClose={() => setAdd(false)} title={t("addProgress")} initial={{ date: new Date().toISOString().slice(0, 10), quantity: "" }}
        fields={[{ name: "date", label: t("date"), type: "date", required: true }, { name: "quantity", label: `${t("quantity")} (${t(`u_${item.unit}`)})`, type: "number", required: true, hint: `${t("remainingQty")}: ${num(c.remainingQty)}` }, { name: "note", label: t("notes"), type: "textarea" }]}
        onSubmit={async (v) => {
          await getStore().insert("progress_entries", { ...v, project_id: item.project_id, boq_item_id: item.id });
          const executed = item.executed_qty + Number(v.quantity);
          const status = executed >= item.approved_qty && item.approved_qty > 0 ? "completed" : executed > 0 ? "in_progress" : item.status;
          if (status !== item.status) await getStore().update("boq_items", item.id, { status });
        }} />
    </Modal>
  );
}
