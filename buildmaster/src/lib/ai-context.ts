import { boqTotals, contractCalc, isDelayed, plannedProgress, stockByMaterial, weightedProgress } from "./calc";
import type { Activity, BoqItem, Contract, Contractor, Material, MaterialTx, Payment, Project, Tower, Variation } from "./types";

/** Compact, numbers-only snapshot sent to the AI model (no personal data). */
export function buildAiContext(d: {
  projects: Project[]; towers: Tower[]; boq: BoqItem[]; acts: Activity[]; contracts: Contract[]; variations: Variation[];
  payments: Payment[]; contractors: Contractor[]; materials: Material[]; mtx: MaterialTx[];
}) {
  const today = new Date();
  const cname = new Map(d.contractors.map((c) => [c.id, c.name]));
  const stock = stockByMaterial(d.mtx);
  return {
    today: today.toISOString().slice(0, 10),
    projects: d.projects.map((p) => {
      const boq = d.boq.filter((b) => b.project_id === p.id), acts = d.acts.filter((a) => a.project_id === p.id);
      const tot = boqTotals(boq), wp = weightedProgress(acts, today);
      const contracts = d.contracts.filter((c) => c.project_id === p.id).map((c) => {
        const x = contractCalc(c, d.variations, d.payments, d.boq);
        return { no: c.contract_no, contractor: cname.get(c.contractor_id ?? ""), scope: c.scope, original: Math.round(x.original), approvedVariations: Math.round(x.approvedVariations), revised: Math.round(x.revised), executed: Math.round(x.executedValue), netPaid: Math.round(x.netPaid), retention: Math.round(x.retention), advanceOutstanding: Math.round(x.advanceOutstanding), outstanding: Math.round(x.outstanding), progressPct: +x.progress.toFixed(1) };
      });
      const delayed = acts.filter((a) => isDelayed(a, today)).map((a) => ({ name: a.name, contractor: cname.get(a.contractor_id ?? ""), plannedEnd: a.planned_end, plannedPct: +plannedProgress(a, today).toFixed(0), actualPct: a.progress }))
        .sort((a, b) => (b.plannedPct - b.actualPct) - (a.plannedPct - a.actualPct)).slice(0, 25);
      return {
        name: p.name, code: p.code, status: p.status, budget: p.budget, start: p.start_date, end: p.end_date,
        towers: d.towers.filter((t) => t.project_id === p.id).map((t) => ({ name: t.name, basements: t.basements, typicalFloors: t.typical_floors })),
        boq: { items: boq.length, contractValue: Math.round(tot.contract), approvedValue: Math.round(tot.approved), executedValue: Math.round(tot.executed), remainingValue: Math.round(tot.remaining), progressPct: +tot.progress.toFixed(1) },
        schedule: { activities: acts.length, plannedPct: +wp.planned.toFixed(1), actualPct: +wp.actual.toFixed(1), delayedCount: acts.filter((a) => isDelayed(a, today)).length, topDelayed: delayed },
        contracts,
        materials: d.materials.filter((m) => m.project_id === p.id).map((m) => { const s = stock.get(m.id) ?? { in: 0, out: 0, balance: 0 }; return { name: m.name, unit: m.unit, received: s.in, consumed: s.out, balance: s.balance, minStock: m.min_stock, unitCost: m.unit_cost }; }),
      };
    }),
  };
}
