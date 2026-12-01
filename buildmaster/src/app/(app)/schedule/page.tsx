"use client";
import { useMemo, useState } from "react";
import { Download, Plus } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import { opts, useLookups, useScoped } from "@/lib/scope-data";
import { isDelayed, plannedProgress, weightedProgress } from "@/lib/calc";
import { exportExcel } from "@/lib/excel";
import type { Activity } from "@/lib/types";
import { useScope } from "@/components/providers";
import { Badge, Button, Card, PageHeader, ProgressBar, Select, Stat, Tabs, cn } from "@/components/ui";
import { DataTable } from "@/components/ui/data-table";
import { FormModal, useEditor, type FormValues } from "@/components/ui/form";
import { RowActions, useDelete } from "@/components/row-actions";
import { STATUSES } from "@/components/boq-fields";

const DAY = 86_400_000;
const ts = (d?: string | null) => (d ? new Date(d + "T00:00:00").getTime() : NaN);

export default function SchedulePage() {
  const { t, date, pct } = useI18n();
  const scope = useScope();
  const del = useDelete();
  const L = useLookups();
  const { rows: acts } = useScoped("activities", { tower: true });
  const ed = useEditor<Activity>();
  const [view, setView] = useState<"table" | "gantt">("gantt");
  const [disc, setDisc] = useState("");
  const [onlyDelayed, setOnlyDelayed] = useState(false);
  const now = new Date();

  const shown = useMemo(() => acts
    .filter((a) => (!disc || a.discipline_id === disc) && (!onlyDelayed || isDelayed(a, now)))
    .sort((a, b) => (a.planned_start ?? "").localeCompare(b.planned_start ?? "")),
  // eslint-disable-next-line react-hooks/exhaustive-deps
  [acts, disc, onlyDelayed]);
  const wp = weightedProgress(shown, now);
  const delayedCount = shown.filter((a) => isDelayed(a, now)).length;

  const fields = (v: FormValues) => [
    { name: "project_id", label: t("project"), type: "select" as const, required: true, options: opts(L.projects, (p) => p.name) },
    { name: "code", label: t("code") }, { name: "name", label: t("name"), required: true, span: 2 as const },
    { name: "tower_id", label: t("tower"), type: "select" as const, options: opts(L.towers.filter((x) => x.project_id === v.project_id), (x) => x.name) },
    { name: "floor_id", label: t("floor"), type: "select" as const, options: opts(L.floors.filter((f) => f.tower_id === v.tower_id).sort((a, b) => a.level_no - b.level_no), (f) => f.name) },
    { name: "zone_id", label: t("zone"), type: "select" as const, options: opts(L.zones.filter((z) => z.floor_id === v.floor_id), (z) => z.name) },
    { name: "discipline_id", label: t("discipline"), type: "select" as const, options: opts(L.disciplines, (d) => d.name) },
    { name: "contractor_id", label: t("contractor"), type: "select" as const, options: opts(L.contractors, (c) => c.name) },
    { name: "predecessor_id", label: t("predecessor"), type: "select" as const, options: opts(L.activities.filter((a) => a.project_id === v.project_id && a.id !== v.id), (a) => a.name) },
    { name: "planned_start", label: t("plannedStart"), type: "date" as const, required: true }, { name: "planned_end", label: t("plannedEnd"), type: "date" as const, required: true },
    { name: "actual_start", label: t("actualStart"), type: "date" as const }, { name: "actual_end", label: t("actualEnd"), type: "date" as const },
    { name: "weight", label: t("weight"), type: "number" as const }, { name: "progress", label: `${t("progress")} %`, type: "number" as const },
    { name: "status", label: t("status"), type: "select" as const, required: true, options: STATUSES.map((s) => ({ value: s, label: t(`st_${s}`) })) },
  ];
  const onChange = (name: string, v: FormValues): FormValues => {
    const n = { ...v };
    if (name === "project_id") { n.tower_id = null; n.floor_id = null; n.zone_id = null; n.predecessor_id = null; }
    if (name === "tower_id") { n.floor_id = null; n.zone_id = null; }
    if (name === "progress") {
      const p = Math.max(0, Math.min(100, Number(v.progress) || 0));
      n.status = p >= 100 ? "completed" : p > 0 ? "in_progress" : n.status === "on_hold" ? "on_hold" : "not_started";
      const today = new Date().toISOString().slice(0, 10);
      if (p > 0 && !n.actual_start) n.actual_start = today;
      if (p >= 100 && !n.actual_end) n.actual_end = today;
    }
    if (name === "predecessor_id" && v.predecessor_id) {
      const pred = L.activity.get(v.predecessor_id as string);
      if (pred?.planned_end && (!v.planned_start || String(v.planned_start) <= pred.planned_end)) {
        const s = new Date(ts(pred.planned_end) + DAY).toISOString().slice(0, 10);
        const dur = v.planned_start && v.planned_end ? ts(v.planned_end as string) - ts(v.planned_start as string) : 7 * DAY;
        n.planned_start = s; n.planned_end = new Date(ts(s) + dur).toISOString().slice(0, 10);
      }
    }
    return n;
  };

  const doExport = () => exportExcel("Schedule", [{
    name: "Activities",
    columns: [["code", "Code"], ["name", "Activity"], ["tower", "Tower"], ["floor", "Floor"], ["discipline", "Discipline"], ["contractor", "Contractor"], ["planned_start", "Planned Start"], ["planned_end", "Planned End"], ["actual_start", "Actual Start"], ["actual_end", "Actual End"], ["weight", "Weight"], ["planned", "Planned %"], ["progress", "Actual %"], ["delayed", "Delayed"], ["status", "Status"]].map(([key, header]) => ({ key, header })),
    rows: shown.map((a) => ({ ...a, tower: L.tower.get(a.tower_id ?? "")?.name, floor: L.floor.get(a.floor_id ?? "")?.name, discipline: L.discipline.get(a.discipline_id ?? "")?.name, contractor: L.contractor.get(a.contractor_id ?? "")?.name, planned: Number(plannedProgress(a, now).toFixed(1)), delayed: isDelayed(a, now) ? "YES" : "" })),
  }]);

  return (
    <div>
      <PageHeader title={t("nav_schedule")} actions={<><Button variant="secondary" onClick={doExport}><Download size={16} />{t("exportExcel")}</Button><Button onClick={ed.add}><Plus size={16} />{t("add")}</Button></>} />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label={t("activities")} value={shown.length} />
        <Stat label={t("plannedProgress")} value={pct(wp.planned)} tone="slate" />
        <Stat label={t("actualProgress")} value={pct(wp.actual)} tone={wp.actual + 5 < wp.planned ? "red" : "green"} sub={`${t("variance")}: ${(wp.actual - wp.planned).toFixed(1)}%`} />
        <Stat label={t("delayedActivities")} value={delayedCount} tone={delayedCount ? "red" : "green"} />
      </div>
      <Tabs value={view} onChange={setView} tabs={[{ id: "gantt", label: t("gantt") }, { id: "table", label: t("table") }]} />
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Select className="w-44" label={t("discipline")} value={disc} onChange={setDisc} placeholder={`${t("discipline")}: ${t("all")}`} options={opts(L.disciplines, (d) => d.name)} />
        <label className="flex items-center gap-2 text-sm text-slate-600"><input type="checkbox" checked={onlyDelayed} onChange={(e) => setOnlyDelayed(e.target.checked)} />{t("onlyDelayed")}</label>
      </div>
      {view === "table" ? (
        <Card>
          <DataTable rows={shown} pageSize={50} onRowClick={ed.edit} columns={[
            { key: "code", label: t("code"), render: (a) => <span className="font-mono text-xs">{a.code}</span>, value: (a) => a.code },
            { key: "name", label: t("activity"), render: (a) => <span className="font-medium">{a.name}</span>, value: (a) => a.name },
            { key: "tower", label: t("tower"), value: (a) => L.tower.get(a.tower_id ?? "")?.name },
            { key: "discipline", label: t("discipline"), value: (a) => L.discipline.get(a.discipline_id ?? "")?.name },
            { key: "contractor", label: t("contractor"), value: (a) => L.contractor.get(a.contractor_id ?? "")?.name },
            { key: "planned_start", label: t("plannedStart"), render: (a) => date(a.planned_start) }, { key: "planned_end", label: t("plannedEnd"), render: (a) => date(a.planned_end) },
            { key: "actual_start", label: t("actualStart"), render: (a) => date(a.actual_start) }, { key: "actual_end", label: t("actualEnd"), render: (a) => date(a.actual_end) },
            { key: "weight", label: t("weight"), align: "end" },
            { key: "progress", label: t("progress"), value: (a) => a.progress, render: (a) => <ProgressBar value={a.progress} planned={plannedProgress(a, now)} className="w-36" /> },
            { key: "status", label: t("status"), value: (a) => (isDelayed(a, now) ? "delayed" : a.status), render: (a) => isDelayed(a, now) ? <Badge tone="delayed">{t("delayed")}</Badge> : <Badge tone={a.status}>{t(`st_${a.status}`)}</Badge> },
            { key: "a", label: "", render: (a) => <RowActions onEdit={() => ed.edit(a)} onDelete={() => del("activities", a.id)} /> },
          ]} />
        </Card>
      ) : (
        <Card bodyClass="p-0"><Gantt acts={shown.slice(0, 300)} onClick={ed.edit} /></Card>
      )}
      <FormModal open={ed.open} onClose={ed.close} title={ed.row ? `${t("edit")} — ${ed.row.name}` : t("add")} fields={fields} onChange={onChange}
        initial={ed.row ?? { project_id: scope.projectId || L.projects[0]?.id, tower_id: scope.towerId || null, weight: 1, progress: 0, status: "not_started" }}
        onSubmit={(v) => (ed.row ? getStore().update("activities", ed.row.id, v) : getStore().insert("activities", v))} />
    </div>
  );
}

function Gantt({ acts, onClick }: { acts: Activity[]; onClick: (a: Activity) => void }) {
  const { t } = useI18n();
  const L = useLookups();
  const now = new Date();
  const range = useMemo(() => {
    const times = acts.flatMap((a) => [ts(a.planned_start), ts(a.planned_end), ts(a.actual_end)]).filter((x) => !isNaN(x));
    if (!times.length) return null;
    const min = Math.min(...times, now.getTime()) - 7 * DAY, max = Math.max(...times, now.getTime()) + 7 * DAY;
    const months: { label: string; left: number }[] = [];
    const d = new Date(min); d.setDate(1); d.setMonth(d.getMonth() + 1);
    while (d.getTime() < max) { months.push({ label: d.toISOString().slice(0, 7), left: ((d.getTime() - min) / (max - min)) * 100 }); d.setMonth(d.getMonth() + 1); }
    return { min, max, months };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [acts]);
  if (!range) return <div className="p-10 text-center text-sm text-slate-500">{t("noData")}</div>;
  const pos = (x: number) => ((x - range.min) / (range.max - range.min)) * 100;
  const todayPos = pos(now.getTime());
  return (
    <div className="overflow-x-auto">
      <div className="min-w-[900px]">
        <div className="flex border-b bg-slate-50 text-xs text-slate-500">
          <div className="w-64 shrink-0 px-3 py-2 font-semibold">{t("activity")}</div>
          <div className="relative h-8 flex-1">
            {range.months.map((m) => <div key={m.label} className="absolute top-0 h-full whitespace-nowrap border-s border-slate-200 ps-1 pt-2" style={{ insetInlineStart: `${m.left}%` }}>{m.label}</div>)}
          </div>
        </div>
        <div className="max-h-[65vh] overflow-y-auto">
          {acts.map((a) => {
            const s = ts(a.planned_start), e = ts(a.planned_end) + DAY;
            const delayed = isDelayed(a, now);
            return (
              <div key={a.id} className="group flex cursor-pointer border-b border-slate-100 text-xs hover:bg-slate-50" onClick={() => onClick(a)}>
                <div className="w-64 shrink-0 truncate px-3 py-1.5" title={a.name}>
                  <span className="font-medium text-slate-800">{a.name}</span>
                  <span className="ms-1 text-slate-400">{L.tower.get(a.tower_id ?? "")?.name}</span>
                </div>
                <div className="relative flex-1">
                  {range.months.map((m) => <div key={m.label} className="absolute top-0 h-full border-s border-slate-100" style={{ insetInlineStart: `${m.left}%` }} />)}
                  <div className="absolute top-0 z-10 h-full w-px bg-red-400" style={{ insetInlineStart: `${todayPos}%` }} />
                  {!isNaN(s) && !isNaN(e) && (
                    <div className={cn("absolute top-1.5 h-4 overflow-hidden rounded", delayed ? "bg-red-100 ring-1 ring-red-300" : "bg-blue-100 ring-1 ring-blue-200")}
                      style={{ insetInlineStart: `${pos(s)}%`, width: `${Math.max(0.4, pos(e) - pos(s))}%` }} title={`${a.planned_start} → ${a.planned_end} · ${a.progress}%`}>
                      <div className={cn("h-full", delayed ? "bg-red-500" : a.progress >= 100 ? "bg-emerald-500" : "bg-brand-500")} style={{ width: `${a.progress}%` }} />
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
