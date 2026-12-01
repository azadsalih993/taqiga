import { describe, expect, it } from "vitest";
import { boqCalc, boqTotals, contractCalc, generateFloors, isDelayed, paymentBreakdown, plannedProgress, stockByMaterial, weightedProgress } from "@/lib/calc";
import type { Activity, BoqItem, Contract, Payment, Variation } from "@/lib/types";

const item = (o: Partial<BoqItem> = {}): BoqItem => ({ id: "b1", project_id: "p", item_code: "X", description: "", unit: "m3", contract_qty: 100, approved_qty: 120, executed_qty: 30, unit_rate: 50, status: "in_progress", ...o });

describe("BOQ", () => {
  it("applies the specified formulas", () => {
    const c = boqCalc(item());
    expect(c.remainingQty).toBe(90);          // approved - executed
    expect(c.executedValue).toBe(1500);       // executed × rate
    expect(c.remainingValue).toBe(4500);      // remaining × rate
    expect(c.contractValue).toBe(5000);       // contract qty × rate
    expect(c.progress).toBe(25);              // executed / approved × 100
  });
  it("handles zero approved qty and totals", () => {
    expect(boqCalc(item({ approved_qty: 0 })).progress).toBe(0);
    const t = boqTotals([item(), item({ id: "b2", executed_qty: 120 })]);
    expect(t.executed).toBe(1500 + 6000);
    expect(t.progress).toBeCloseTo((7500 / 12000) * 100);
  });
});

describe("contracts", () => {
  const c: Contract = { id: "c", project_id: "p", contract_no: "C1", original_value: 0, retention_pct: 5, advance_pct: 10, status: "active" };
  const vs: Variation[] = [{ id: "v1", project_id: "p", contract_id: "c", amount: 1000, status: "approved" }, { id: "v2", project_id: "p", contract_id: "c", amount: 999, status: "pending" }];
  const ps: Payment[] = [
    { id: "1", project_id: "p", contract_id: "c", type: "advance", gross_amount: 600, retention_amount: 0, advance_recovery: 0, net_amount: 600, status: "paid" },
    { id: "2", project_id: "p", contract_id: "c", type: "progress", gross_amount: 2000, retention_amount: 100, advance_recovery: 200, net_amount: 1700, status: "paid" },
    { id: "3", project_id: "p", contract_id: "c", type: "progress", gross_amount: 1000, retention_amount: 50, advance_recovery: 100, net_amount: 850, status: "certified" },
  ];
  it("derives original from linked BOQ, adds approved variations only", () => {
    const x = contractCalc(c, vs, ps, [item({ contract_id: "c" })]);
    expect(x.original).toBe(5000);
    expect(x.revised).toBe(6000);
    expect(x.netPaid).toBe(2300);             // certified-but-unpaid excluded
    expect(x.retention).toBe(150);
    expect(x.advanceOutstanding).toBe(300);
    expect(x.outstanding).toBe(3700);
  });
  it("suggests payment deductions capped by outstanding advance", () => {
    expect(paymentBreakdown(10000, 5, 10, 300)).toEqual({ retention: 500, recovery: 300, net: 9200 });
  });
});

describe("schedule", () => {
  const a: Activity = { id: "a", project_id: "p", name: "A", planned_start: "2026-01-01", planned_end: "2026-01-10", weight: 1, progress: 20, status: "in_progress" };
  it("computes linear planned progress", () => {
    expect(plannedProgress(a, new Date("2025-12-01T00:00:00"))).toBe(0);
    expect(plannedProgress(a, new Date("2026-01-06T00:00:00"))).toBeCloseTo(50);
    expect(plannedProgress(a, new Date("2026-02-01T00:00:00"))).toBe(100);
  });
  it("flags delays and weights progress", () => {
    expect(isDelayed(a, new Date("2026-01-06T00:00:00"))).toBe(true);
    expect(isDelayed({ ...a, progress: 100 }, new Date("2026-03-01"))).toBe(false);
    expect(weightedProgress([a, { ...a, id: "b", weight: 3, progress: 100 }], new Date("2026-03-01")).actual).toBe(80);
  });
});

describe("floors & stock", () => {
  it("generates basement/ground/typical/roof with elevations", () => {
    const f = generateFloors(2, 3, 3.2);
    expect(f.map((x) => x.name)).toEqual(["B2", "B1", "GF", "F1", "F2", "F3", "Roof"]);
    expect(f[0].elevation).toBe(-6.4);
    expect(f[6]).toMatchObject({ level_type: "roof", elevation: 12.8 });
  });
  it("balances stock", () => {
    const s = stockByMaterial([{ id: "1", project_id: "p", material_id: "m", type: "in", quantity: 10, date: "" }, { id: "2", project_id: "p", material_id: "m", type: "out", quantity: 4, date: "" }]);
    expect(s.get("m")).toEqual({ in: 10, out: 4, balance: 6 });
  });
});
