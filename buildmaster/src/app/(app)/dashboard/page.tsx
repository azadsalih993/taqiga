"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { AlertTriangle, Building, CalendarClock, DollarSign, FolderKanban, Gauge, Package, Wallet } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { useLookups, useScoped } from "@/lib/scope-data";
import { boqTotals, contractCalc, isDelayed, isUpcoming, monthKey, plannedProgress, stockByMaterial, weightedProgress } from "@/lib/calc";
import { Badge, Card, Empty, ProgressBar, Stat, inputCls } from "@/components/ui";
import { Bars, Lines } from "@/components/charts";

function monthsBetween(from: string, to: string) {
  const out: string[] = [];
  const d = new Date(from.slice(0, 7) + "-01T00:00:00"), end = new Date(to.slice(0, 7) + "-01T00:00:00");
  while (d <= end && out.length < 60) { out.push(d.toISOString().slice(0, 7)); d.setMonth(d.getMonth() + 1); }
  return out;
}
const monthEnd = (m: string) => { const d = new Date(m + "-01T00:00:00"); d.setMonth(d.getMonth() + 1); d.setDate(0); return d; };

export default function Dashboard() {
  const { t, money, pct, date, num } = useI18n();
  const L = useLookups();
  const today = new Date();
  const [range, setRange] = useState(() => {
    const f = new Date(today); f.setMonth(f.getMonth() - 11); f.setDate(1);
    const e = new Date(today); e.setMonth(e.getMonth() + 3);
    return { from: f.toISOString().slice(0, 10), to: e.toISOString().slice(0, 10) };
  });

  const { rows: projects } = useScoped("projects");
  const { rows: towers } = useScoped("towers");
  const { rows: boq } = useScoped("boq_items", { tower: true });
  const { rows: acts } = useScoped("activities", { tower: true });
  const { rows: contracts } = useScoped("contracts");
  const { rows: variations } = useScoped("contract_variations");
  const { rows: payments } = useScoped("payments");
  const { rows: entries } = useScoped("progress_entries");
  const { rows: materials } = useScoped("materials");
  const { rows: mtx } = useScoped("material_transactions");

  const d = useMemo(() => {
    const boqMap = new Map(boq.map((b) => [b.id, b]));
    const inRange = (x?: string | null) => !!x && x >= range.from && x <= range.to;
    const tot = boqTotals(boq);
    const wp = weightedProgress(acts, today);
    const cc = contracts.map((c) => ({ c, x: contractCalc(c, variations, payments, boq) }));
    const contractValue = cc.reduce((s, { x }) => s + x.revised, 0);
    const paid = payments.filter((p) => p.status === "paid").reduce((s, p) => s + p.net_amount, 0);
    const budget = projects.reduce((s, p) => s + p.budget, 0);
    const delayed = acts.filter((a) => isDelayed(a, today));
    const upcoming = acts.filter((a) => isUpcoming(a, today)).sort((a, b) => (a.planned_start ?? "").localeCompare(b.planned_start ?? ""));

    const months = monthsBetween(range.from, range.to);
    const execByMonth = new Map<string, number>();
    for (const e of entries) {
      const b = boqMap.get(e.boq_item_id);
      if (!b || !inRange(e.date)) continue;
      execByMonth.set(monthKey(e.date), (execByMonth.get(monthKey(e.date)) ?? 0) + e.quantity * b.unit_rate);
    }
    const monthly = months.map((m) => ({ month: m, value: Math.round(execByMonth.get(m) ?? 0) }));

    // S-curve: planned = weighted linear plan; actual = cumulative executed value / approved value
    const sortedEntries = entries.filter((e) => boqMap.has(e.boq_item_id)).sort((a, b) => a.date.localeCompare(b.date));
    const currentMonth = today.toISOString().slice(0, 7);
    const scurve = months.map((m) => {
      const end = monthEnd(m), endStr = end.toISOString().slice(0, 10);
      const cum = sortedEntries.filter((e) => e.date <= endStr).reduce((s, e) => s + e.quantity * boqMap.get(e.boq_item_id)!.unit_rate, 0);
      return { month: m, planned: +weightedProgress(acts, end).planned.toFixed(1), actual: m <= currentMonth && tot.approved ? +((cum / tot.approved) * 100).toFixed(1) : null };
    });

    const financial = projects.map((p) => {
      const pc = cc.filter(({ c }) => c.project_id === p.id);
      return { name: p.code || p.name, contract: Math.round(pc.reduce((s, { x }) => s + x.revised, 0)), executed: Math.round(boqTotals(boq.filter((b) => b.project_id === p.id)).executed), paid: Math.round(pc.reduce((s, { x }) => s + x.netPaid, 0)) };
    }).filter((r) => r.contract || r.executed || r.paid);

    const matMap = new Map(materials.map((m) => [m.id, m]));
    const consByMonth = new Map<string, number>();
    for (const x of mtx) if (x.type === "out" && inRange(x.date)) consByMonth.set(monthKey(x.date), (consByMonth.get(monthKey(x.date)) ?? 0) + x.quantity * (matMap.get(x.material_id)?.unit_cost ?? 0));
    const consumption = months.filter((m) => m <= currentMonth).map((m) => ({ month: m, value: Math.round(consByMonth.get(m) ?? 0) }));

    const perf = L.contractors.map((ct) => {
      const items = boq.filter((b) => b.contractor_id === ct.id);
      const ta = acts.filter((a) => a.contractor_id === ct.id);
      const w = weightedProgress(ta, today);
      return { name: ct.name, progress: +boqTotals(items).progress.toFixed(1), spi: w.planned ? +(w.actual / w.planned).toFixed(2) : 1, delayed: ta.filter((a) => isDelayed(a, today)).length, n: items.length };
    }).filter((r) => r.n).sort((a, b) => b.progress - a.progress);

    const stock = stockByMaterial(mtx);
    const stockRows = materials.map((m) => ({ m, s: stock.get(m.id) ?? { in: 0, out: 0, balance: 0 } })).sort((a, b) => (a.s.balance / (a.m.min_stock || 1)) - (b.s.balance / (b.m.min_stock || 1)));
    return { tot, wp, contractValue, paid, budget, delayed, upcoming, monthly, scurve, financial, consumption, perf, stockRows };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projects, boq, acts, contracts, variations, payments, entries, materials, mtx, range, L.contractors]);

  const active = projects.filter((p) => p.status === "active").length;
  const fmtMoney = (v: number) => money(v);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="text-xl font-semibold text-slate-900 sm:text-2xl">{t("nav_dashboard")}</h1><p className="text-sm text-slate-500">{date(today.toISOString())}</p></div>
        <div className="flex items-center gap-2 text-xs text-slate-600">
          <label className="flex items-center gap-1">{t("from")}<input type="date" className={`${inputCls} w-36 py-1.5`} value={range.from} onChange={(e) => e.target.value && setRange({ ...range, from: e.target.value })} /></label>
          <label className="flex items-center gap-1">{t("to")}<input type="date" className={`${inputCls} w-36 py-1.5`} value={range.to} onChange={(e) => e.target.value && setRange({ ...range, to: e.target.value })} /></label>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat label={t("totalProjects")} value={projects.length} icon={<FolderKanban size={18} />} />
        <Stat label={t("activeProjects")} value={active} icon={<Gauge size={18} />} tone="green" />
        <Stat label={t("totalTowers")} value={towers.length} icon={<Building size={18} />} tone="slate" />
        <Stat label={t("overallProgress")} value={pct(d.tot.progress)} sub={`${t("executedValue")}: ${money(d.tot.executed)}`} icon={<Gauge size={18} />} />
        <Stat label={t("plannedProgress")} value={pct(d.wp.planned)} icon={<CalendarClock size={18} />} tone="slate" />
        <Stat label={t("actualProgress")} value={pct(d.wp.actual)} sub={`${t("variance")}: ${(d.wp.actual - d.wp.planned).toFixed(1)}%`} icon={<Gauge size={18} />} tone={d.wp.actual + 5 < d.wp.planned ? "red" : "green"} />
        <Stat label={t("totalContractValue")} value={money(d.contractValue)} icon={<DollarSign size={18} />} />
        <Stat label={t("totalPayments")} value={money(d.paid)} icon={<Wallet size={18} />} tone="green" />
        <Stat label={t("remainingBudget")} value={money(d.budget - d.paid)} sub={`${t("budget")}: ${money(d.budget)}`} icon={<Wallet size={18} />} tone="amber" />
        <Stat label={t("delayedActivities")} value={d.delayed.length} icon={<AlertTriangle size={18} />} tone={d.delayed.length ? "red" : "green"} />
        <Stat label={t("upcomingActivities")} value={d.upcoming.length} icon={<CalendarClock size={18} />} tone="slate" />
        <Stat label={t("materials")} value={materials.length} sub={`${t("lowStock")}: ${d.stockRows.filter((r) => r.s.balance < r.m.min_stock).length}`} icon={<Package size={18} />} tone="slate" />
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title={t("plannedVsActual")}>
          <Lines data={d.scurve} x="month" fmt={(v) => `${v}%`} series={[{ key: "planned", name: t("planned"), dashed: true }, { key: "actual", name: t("actual") }]} />
        </Card>
        <Card title={t("monthlyProgress")}>
          <Bars data={d.monthly} x="month" fmt={fmtMoney} series={[{ key: "value", name: t("executedValue") }]} />
        </Card>
        <Card title={t("financialPerformance")}>
          {d.financial.length ? <Bars data={d.financial} x="name" fmt={fmtMoney} series={[{ key: "contract", name: t("contractValue") }, { key: "executed", name: t("executedValue") }, { key: "paid", name: t("paid") }]} /> : <Empty>{t("noData")}</Empty>}
        </Card>
        <Card title={t("materialConsumption")}>
          <Bars data={d.consumption} x="month" fmt={fmtMoney} series={[{ key: "value", name: t("stockOut") }]} />
        </Card>
        <Card title={t("contractorPerformance")}>
          {d.perf.length ? <Bars data={d.perf} x="name" layout="vertical" height={Math.max(180, d.perf.length * 38)} fmt={(v) => `${v}%`} series={[{ key: "progress", name: t("progress") }]} /> : <Empty>{t("noData")}</Empty>}
          {d.perf.length > 0 && (
            <table className="mt-3 w-full text-xs">
              <thead className="text-slate-500"><tr><th className="text-start font-medium">{t("contractor")}</th><th className="text-end font-medium">{t("progress")}</th><th className="text-end font-medium">SPI</th><th className="text-end font-medium">{t("delayed")}</th></tr></thead>
              <tbody>{d.perf.map((r) => <tr key={r.name} className="border-t border-slate-100"><td className="py-1">{r.name}</td><td className="text-end tabular-nums">{r.progress}%</td><td className={`text-end tabular-nums ${r.spi < 0.9 ? "text-red-600" : ""}`}>{r.spi}</td><td className="text-end tabular-nums">{r.delayed}</td></tr>)}</tbody>
            </table>
          )}
        </Card>
        <Card title={t("materialStock")} actions={<Link href="/materials" className="text-xs text-brand-600 hover:underline">{t("open")}</Link>}>
          {d.stockRows.length ? (
            <table className="w-full text-sm">
              <thead className="text-xs text-slate-500"><tr><th className="text-start font-medium">{t("name")}</th><th className="text-end font-medium">{t("balance")}</th><th className="text-end font-medium">{t("minStock")}</th><th className="text-end font-medium">{t("status")}</th></tr></thead>
              <tbody>{d.stockRows.slice(0, 8).map(({ m, s }) => (
                <tr key={m.id} className="border-t border-slate-100">
                  <td className="py-1.5">{m.name}<span className="ms-1 text-xs text-slate-400">{L.project.get(m.project_id)?.code}</span></td>
                  <td className="text-end tabular-nums">{num(s.balance)} {m.unit}</td><td className="text-end tabular-nums text-slate-500">{num(m.min_stock)}</td>
                  <td className="text-end">{s.balance < m.min_stock ? <Badge tone="delayed">{t("lowStock")}</Badge> : <Badge tone="active">OK</Badge>}</td>
                </tr>))}
              </tbody>
            </table>
          ) : <Empty>{t("noData")}</Empty>}
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title={<span className="flex items-center gap-2"><AlertTriangle size={16} className="text-red-500" />{t("delayedActivities")} ({d.delayed.length})</span>} actions={<Link href="/schedule" className="text-xs text-brand-600 hover:underline">{t("open")}</Link>}>
          <ActivityList acts={[...d.delayed].sort((a, b) => (plannedProgress(b, today) - b.progress) - (plannedProgress(a, today) - a.progress)).slice(0, 8)} showPlanned />
        </Card>
        <Card title={<span className="flex items-center gap-2"><CalendarClock size={16} className="text-brand-600" />{t("upcomingActivities")}</span>}>
          <ActivityList acts={d.upcoming.slice(0, 8)} />
        </Card>
      </div>
    </div>
  );

  function ActivityList({ acts, showPlanned }: { acts: typeof d.delayed; showPlanned?: boolean }) {
    if (!acts.length) return <Empty>{t("noData")}</Empty>;
    return (
      <ul className="divide-y divide-slate-100">
        {acts.map((a) => (
          <li key={a.id} className="flex items-center gap-3 py-2 text-sm">
            <div className="min-w-0 flex-1">
              <div className="truncate font-medium text-slate-800">{a.name}</div>
              <div className="truncate text-xs text-slate-500">{L.project.get(a.project_id)?.code} · {L.tower.get(a.tower_id ?? "")?.name} · {L.contractor.get(a.contractor_id ?? "")?.name} · {date(a.planned_start)} → {date(a.planned_end)}</div>
            </div>
            {showPlanned ? <ProgressBar value={a.progress} planned={plannedProgress(a, today)} className="w-36" /> : <span className="text-xs text-slate-500">{date(a.planned_start)}</span>}
          </li>
        ))}
      </ul>
    );
  }
}
