import type { Activity, BoqItem, Contract, Floor, LevelType, MaterialTx, Payment, Variation } from "./types";

const n = (v: unknown) => (typeof v === "number" ? v : Number(v) || 0);
export const round = (v: number, d = 2) => Math.round((v + Number.EPSILON) * 10 ** d) / 10 ** d;

// ───────────── BOQ ─────────────
export function boqCalc(i: Pick<BoqItem, "contract_qty" | "approved_qty" | "executed_qty" | "unit_rate">) {
  const contractQty = n(i.contract_qty), approved = n(i.approved_qty), executed = n(i.executed_qty), rate = n(i.unit_rate);
  const remainingQty = approved - executed;
  return {
    remainingQty,
    contractValue: contractQty * rate,
    approvedValue: approved * rate,
    executedValue: executed * rate,
    remainingValue: remainingQty * rate,
    progress: approved > 0 ? Math.min(100, (executed / approved) * 100) : 0,
  };
}

export function boqTotals(items: BoqItem[]) {
  let contract = 0, approved = 0, executed = 0, remaining = 0;
  for (const i of items) {
    const c = boqCalc(i);
    contract += c.contractValue; approved += c.approvedValue; executed += c.executedValue; remaining += c.remainingValue;
  }
  return { contract, approved, executed, remaining, progress: approved > 0 ? (executed / approved) * 100 : 0 };
}

// ───────────── Contracts ─────────────
export function contractCalc(c: Contract, variations: Variation[], payments: Payment[], items: BoqItem[]) {
  const own = <T extends { contract_id: string }>(xs: T[]) => xs.filter((x) => x.contract_id === c.id);
  const linked = items.filter((i) => i.contract_id === c.id);
  const boqValue = linked.reduce((s, i) => s + boqCalc(i).contractValue, 0);
  const original = n(c.original_value) || boqValue;
  const approvedVariations = own(variations).filter((v) => v.status === "approved").reduce((s, v) => s + n(v.amount), 0);
  const revised = original + approvedVariations;
  const ps = own(payments);
  const sum = (f: (p: Payment) => number, pred: (p: Payment) => boolean = () => true) => ps.filter(pred).reduce((s, p) => s + f(p), 0);
  const advance = sum((p) => n(p.gross_amount), (p) => p.type === "advance");
  const progressGross = sum((p) => n(p.gross_amount), (p) => p.type !== "advance");
  const retention = sum((p) => n(p.retention_amount));
  const advanceRecovered = sum((p) => n(p.advance_recovery));
  const netPaid = sum((p) => n(p.net_amount), (p) => p.status === "paid");
  const executedValue = linked.reduce((s, i) => s + boqCalc(i).executedValue, 0);
  return {
    boqValue, original, approvedVariations, revised, advance, progressGross, retention, advanceRecovered, netPaid,
    executedValue,
    advanceOutstanding: advance - advanceRecovered,
    // balance still owed to contractor on the revised contract (retention is still owed until released)
    outstanding: revised - netPaid,
    progress: revised > 0 ? (executedValue / revised) * 100 : 0,
  };
}

/** Suggested deductions for a progress payment of `gross` */
export function paymentBreakdown(gross: number, retentionPct: number, advancePct: number, advanceOutstanding: number) {
  const retention = round((gross * retentionPct) / 100);
  const recovery = round(Math.min(Math.max(advanceOutstanding, 0), (gross * advancePct) / 100));
  return { retention, recovery, net: round(gross - retention - recovery) };
}

// ───────────── Schedule ─────────────
const DAY = 86_400_000;
const toTime = (d?: string | null) => (d ? new Date(d + (d.length === 10 ? "T00:00:00" : "")).getTime() : NaN);

/** Linear planned % complete of an activity at `date` */
export function plannedProgress(a: Pick<Activity, "planned_start" | "planned_end">, date: Date = new Date()) {
  const s = toTime(a.planned_start), e = toTime(a.planned_end), t = date.getTime();
  if (isNaN(s) || isNaN(e)) return 0;
  if (t <= s) return 0;
  if (t >= e + DAY) return 100;
  return Math.min(100, ((t - s) / (e + DAY - s)) * 100);
}

export function weightedProgress(acts: Activity[], date: Date = new Date()) {
  const w = acts.reduce((s, a) => s + (n(a.weight) || 1), 0);
  if (!w) return { planned: 0, actual: 0 };
  return {
    planned: acts.reduce((s, a) => s + plannedProgress(a, date) * (n(a.weight) || 1), 0) / w,
    actual: acts.reduce((s, a) => s + n(a.progress) * (n(a.weight) || 1), 0) / w,
  };
}

export function isDelayed(a: Activity, date: Date = new Date(), tolerance = 5) {
  if (n(a.progress) >= 100 || a.status === "completed") return false;
  return plannedProgress(a, date) - n(a.progress) > tolerance;
}

export function isUpcoming(a: Activity, date: Date = new Date(), days = 14) {
  const s = toTime(a.planned_start), t = date.getTime();
  return n(a.progress) === 0 && s > t && s - t <= days * DAY;
}

// ───────────── Floors ─────────────
export function generateFloors(basements: number, typical: number, height: number, groundElevation = 0) {
  const out: Pick<Floor, "name" | "level_type" | "level_no" | "elevation">[] = [];
  for (let b = basements; b >= 1; b--) out.push({ name: `B${b}`, level_type: "basement", level_no: -b, elevation: round(groundElevation - b * height) });
  out.push({ name: "GF", level_type: "ground", level_no: 0, elevation: groundElevation });
  for (let f = 1; f <= typical; f++) out.push({ name: `F${f}`, level_type: "typical", level_no: f, elevation: round(groundElevation + f * height) });
  out.push({ name: "Roof", level_type: "roof" as LevelType, level_no: typical + 1, elevation: round(groundElevation + (typical + 1) * height) });
  return out;
}

// ───────────── Materials ─────────────
export function stockByMaterial(txs: MaterialTx[]) {
  const m = new Map<string, { in: number; out: number; balance: number }>();
  for (const t of txs) {
    const r = m.get(t.material_id) ?? { in: 0, out: 0, balance: 0 };
    if (t.type === "in") r.in += n(t.quantity); else r.out += n(t.quantity);
    r.balance = r.in - r.out;
    m.set(t.material_id, r);
  }
  return m;
}

export const monthKey = (d?: string | null) => (d ? d.slice(0, 7) : "");
