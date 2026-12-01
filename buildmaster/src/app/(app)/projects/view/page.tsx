"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, Building, Layers, Plus, Wand2 } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import { useRows } from "@/lib/hooks";
import { boqTotals, generateFloors, weightedProgress } from "@/lib/calc";
import type { Floor, Tower, Zone } from "@/lib/types";
import { useScope } from "@/components/providers";
import { Badge, Button, Card, Empty, Modal, PageHeader, ProgressBar, Stat, Tabs, cn, inputCls } from "@/components/ui";
import { DataTable } from "@/components/ui/data-table";
import { FormModal, useEditor } from "@/components/ui/form";
import { RowActions, useDelete } from "@/components/row-actions";
import { DocumentsPanel } from "@/components/documents-panel";
import { useToast } from "@/components/ui/toast";

export default function Page() { return <Suspense><ProjectDetail /></Suspense>; }

function ProjectDetail() {
  const id = useSearchParams().get("id") ?? "";
  const { t, money, pct, num, date } = useI18n();
  const scope = useScope();
  const toast = useToast();
  const del = useDelete();
  const [tab, setTab] = useState<"overview" | "structure" | "documents">("overview");
  const { rows: [project] } = useRows("projects", { eq: { id } });
  const eq = { eq: { project_id: id } };
  const { rows: towers } = useRows("towers", eq);
  const { rows: floors } = useRows("floors", { eq: { project_id: id }, order: { col: "level_no" } });
  const { rows: zones } = useRows("zones", eq);
  const { rows: boq } = useRows("boq_items", eq);
  const { rows: acts } = useRows("activities", eq);
  const { rows: payments } = useRows("payments", eq);
  const [towerId, setTowerId] = useState("");
  const [floorId, setFloorId] = useState("");
  const te = useEditor<Tower>(), fe = useEditor<Floor>(), ze = useEditor<Zone>();
  const [gen, setGen] = useState<Tower | null>(null);
  const [genForm, setGenForm] = useState({ basements: 0, typical: 0, height: 3.2, ground: 0 });

  useEffect(() => { if (project && scope.projectId !== project.id) scope.set({ companyId: project.company_id, projectId: project.id }); }, [project, scope]);
  useEffect(() => { if (!towerId && towers[0]) setTowerId(towers[0].id); }, [towers, towerId]);

  const tot = useMemo(() => boqTotals(boq), [boq]);
  const prog = useMemo(() => weightedProgress(acts), [acts]);
  const paid = payments.filter((p) => p.status === "paid").reduce((s, p) => s + p.net_amount, 0);
  const towerFloors = floors.filter((f) => f.tower_id === towerId).sort((a, b) => b.level_no - a.level_no);
  const floorZones = zones.filter((z) => z.floor_id === floorId);

  if (!project) return <div className="text-slate-500">{t("loading")}</div>;

  const runGenerate = async () => {
    if (!gen) return;
    const existing = new Set(floors.filter((f) => f.tower_id === gen.id).map((f) => f.name));
    const rows = generateFloors(genForm.basements, genForm.typical, genForm.height, genForm.ground).filter((f) => !existing.has(f.name)).map((f) => ({ ...f, project_id: id, tower_id: gen.id }));
    try {
      if (rows.length) await getStore().insert("floors", rows);
      await getStore().update("towers", gen.id, { basements: genForm.basements, typical_floors: genForm.typical, floor_height: genForm.height });
      toast(`${rows.length} ${t("floors")}`); setGen(null);
    } catch (e) { toast((e as Error).message, "error"); }
  };

  return (
    <div>
      <Link href="/projects" className="mb-2 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-600"><ArrowLeft size={14} className="rtl:rotate-180" />{t("nav_projects")}</Link>
      <PageHeader title={project.name} subtitle={<span className="flex flex-wrap items-center gap-2">{project.code} · {project.location} · {project.client} <Badge tone={project.status}>{t(`st_${project.status}`)}</Badge></span>} />
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "overview", label: t("overview") }, { id: "structure", label: t("structure") }, { id: "documents", label: t("documents") }]} />

      {tab === "overview" && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label={t("budget")} value={money(project.budget)} sub={`${date(project.start_date)} → ${date(project.end_date)}`} />
            <Stat label={t("totalContractValue")} value={money(tot.contract)} tone="slate" />
            <Stat label={t("executedValue")} value={money(tot.executed)} sub={pct(tot.progress)} tone="green" />
            <Stat label={t("totalPayments")} value={money(paid)} sub={`${t("remainingBudget")}: ${money(project.budget - paid)}`} tone="amber" />
          </div>
          <Card title={t("overallProgress")}>
            <div className="space-y-3">
              <div><div className="mb-1 text-xs text-slate-500">{t("plannedProgress")}</div><ProgressBar value={prog.planned} /></div>
              <div><div className="mb-1 text-xs text-slate-500">{t("actualProgress")}</div><ProgressBar value={prog.actual} planned={prog.planned} /></div>
            </div>
          </Card>
          <Card title={t("towers")}>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {towers.map((tw) => {
                const tt = boqTotals(boq.filter((b) => b.tower_id === tw.id));
                return (
                  <div key={tw.id} className="rounded-lg border p-3">
                    <div className="mb-2 flex items-center gap-2 font-medium"><Building size={16} className="text-brand-600" />{tw.name}</div>
                    <div className="mb-2 text-xs text-slate-500">{floors.filter((f) => f.tower_id === tw.id).length} {t("floors")} · {money(tt.contract)}</div>
                    <ProgressBar value={tt.progress} />
                  </div>
                );
              })}
              {!towers.length && <Empty>{t("noData")}</Empty>}
            </div>
          </Card>
          {project.description && <Card title={t("description")}><p className="whitespace-pre-wrap text-sm text-slate-700">{project.description}</p></Card>}
        </div>
      )}

      {tab === "structure" && (
        <div className="grid gap-4 xl:grid-cols-[320px_1fr]">
          <Card title={t("towers")} actions={<Button size="sm" onClick={te.add}><Plus size={14} />{t("add")}</Button>} bodyClass="p-2">
            <ul className="space-y-1">
              {towers.map((tw) => (
                <li key={tw.id} onClick={() => { setTowerId(tw.id); setFloorId(""); }}
                  className={cn("flex cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-sm", towerId === tw.id ? "bg-brand-50 text-brand-800" : "hover:bg-slate-50")}>
                  <span className="flex items-center gap-2"><Building size={15} />{tw.name}<span className="text-xs text-slate-500">({floors.filter((f) => f.tower_id === tw.id).length})</span></span>
                  <span className="flex" onClick={(e) => e.stopPropagation()}>
                    <button className="rounded p-1.5 text-slate-500 hover:bg-white hover:text-brand-600" title={t("generateFloors")} aria-label={t("generateFloors")}
                      onClick={() => { setGen(tw); setGenForm({ basements: tw.basements, typical: tw.typical_floors, height: tw.floor_height, ground: 0 }); }}><Wand2 size={15} /></button>
                    <RowActions onEdit={() => te.edit(tw)} onDelete={() => del("towers", tw.id)} />
                  </span>
                </li>
              ))}
              {!towers.length && <li className="p-4 text-center text-sm text-slate-500">{t("noData")}</li>}
            </ul>
          </Card>
          <div className="space-y-4">
            <Card title={<span className="flex items-center gap-2"><Layers size={16} />{t("floors")} — {towers.find((x) => x.id === towerId)?.name ?? ""}</span>}
              actions={towerId && <Button size="sm" onClick={fe.add}><Plus size={14} />{t("add")}</Button>}>
              <DataTable rows={towerFloors} searchable={false} dense pageSize={50} onRowClick={(f) => setFloorId(f.id)}
                columns={[
                  { key: "name", label: t("name"), render: (f) => <span className={cn("font-medium", floorId === f.id && "text-brand-700")}>{f.name}</span>, value: (f) => f.name },
                  { key: "level_type", label: t("levelType"), render: (f) => t(`lt_${f.level_type}`), value: (f) => f.level_type },
                  { key: "level_no", label: t("levelNo"), align: "end" },
                  { key: "elevation", label: t("elevation"), align: "end", render: (f) => (f.elevation >= 0 ? "+" : "") + num(f.elevation) },
                  { key: "zones", label: t("zones"), align: "end", value: (f) => zones.filter((z) => z.floor_id === f.id).length },
                  { key: "boq", label: t("contractValue"), align: "end", value: (f) => boqTotals(boq.filter((b) => b.floor_id === f.id)).contract, render: (f) => money(boqTotals(boq.filter((b) => b.floor_id === f.id)).contract) },
                  { key: "a", label: "", render: (f) => <RowActions onEdit={() => fe.edit(f)} onDelete={() => del("floors", f.id)} /> },
                ]} />
            </Card>
            {floorId && (
              <Card title={`${t("zones")} — ${floors.find((f) => f.id === floorId)?.name}`} actions={<Button size="sm" onClick={ze.add}><Plus size={14} />{t("add")}</Button>}>
                <DataTable rows={floorZones} searchable={false} dense columns={[
                  { key: "name", label: t("name") },
                  { key: "a", label: "", render: (z) => <RowActions onEdit={() => ze.edit(z)} onDelete={() => del("zones", z.id)} /> },
                ]} />
              </Card>
            )}
          </div>
        </div>
      )}

      {tab === "documents" && <Card><DocumentsPanel projectId={id} /></Card>}

      <FormModal open={te.open} onClose={te.close} title={te.row ? t("edit") : t("add")} initial={te.row ?? { basements: 0, typical_floors: 0, floor_height: 3.2, status: "active" }}
        fields={[
          { name: "name", label: t("name"), required: true }, { name: "code", label: t("code") },
          { name: "basements", label: t("basements"), type: "number" }, { name: "typical_floors", label: t("typicalFloors"), type: "number" },
          { name: "floor_height", label: t("floorHeight"), type: "number" },
        ]}
        onSubmit={async (v) => {
          if (te.row) return getStore().update("towers", te.row.id, v);
          const [tw] = await getStore().insert("towers", { ...v, project_id: id });
          const fl = generateFloors(Number(v.basements) || 0, Number(v.typical_floors) || 0, Number(v.floor_height) || 3.2);
          if (Number(v.typical_floors) > 0 || Number(v.basements) > 0) await getStore().insert("floors", fl.map((f) => ({ ...f, project_id: id, tower_id: tw.id })));
          setTowerId(tw.id);
        }} />
      <FormModal open={fe.open} onClose={fe.close} title={fe.row ? t("edit") : t("add")} initial={fe.row ?? { level_type: "typical", level_no: towerFloors.length, elevation: 0 }}
        fields={[
          { name: "name", label: t("name"), required: true },
          { name: "level_type", label: t("levelType"), type: "select", required: true, options: (["basement", "ground", "typical", "roof"] as const).map((l) => ({ value: l, label: t(`lt_${l}`) })) },
          { name: "level_no", label: t("levelNo"), type: "number" }, { name: "elevation", label: t("elevation"), type: "number" },
        ]}
        onSubmit={(v) => (fe.row ? getStore().update("floors", fe.row.id, v) : getStore().insert("floors", { ...v, project_id: id, tower_id: towerId }))} />
      <FormModal open={ze.open} onClose={ze.close} title={ze.row ? t("edit") : t("add")} initial={ze.row ?? {}}
        fields={[{ name: "name", label: t("name"), required: true }]}
        onSubmit={(v) => (ze.row ? getStore().update("zones", ze.row.id, v) : getStore().insert("zones", { ...v, project_id: id, tower_id: towerId, floor_id: floorId }))} />
      <Modal open={!!gen} onClose={() => setGen(null)} title={`${t("generateFloors")} — ${gen?.name ?? ""}`}>
        <p className="mb-4 text-sm text-slate-500">{t("generateFloorsHint")}</p>
        <div className="grid grid-cols-2 gap-4">
          {([["basements", t("basements")], ["typical", t("typicalFloors")], ["height", t("floorHeight")], ["ground", `GF ${t("elevation")}`]] as const).map(([k, label]) => (
            <label key={k} className="text-xs font-medium text-slate-600">{label}
              <input type="number" step="any" dir="ltr" className={inputCls} value={genForm[k]} onChange={(e) => setGenForm({ ...genForm, [k]: Number(e.target.value) })} />
            </label>
          ))}
        </div>
        <p className="mt-3 text-xs text-slate-500">{generateFloors(genForm.basements, genForm.typical, genForm.height, genForm.ground).map((f) => f.name).join(" · ")}</p>
        <div className="mt-4 flex justify-end gap-2 border-t pt-4">
          <Button variant="secondary" onClick={() => setGen(null)}>{t("cancel")}</Button>
          <Button onClick={runGenerate}><Wand2 size={15} />{t("generate")}</Button>
        </div>
      </Modal>
    </div>
  );
}
