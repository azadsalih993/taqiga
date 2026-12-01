import type { Field, FormValues } from "./ui/form";
import type { Lookups } from "@/lib/scope-data";
import { opts } from "@/lib/scope-data";
import { UNITS } from "@/lib/types";
import type { DictKey } from "@/lib/i18n";

export const STATUSES = ["not_started", "in_progress", "completed", "on_hold"] as const;

export function boqFields(t: (k: DictKey) => string, L: Lookups, v: FormValues): Field[] {
  const pid = v.project_id as string;
  return [
    { name: "project_id", label: t("project"), type: "select", required: true, options: opts(L.projects, (p) => p.name) },
    { name: "item_code", label: t("itemCode"), required: true },
    { name: "description", label: t("description"), required: true, span: 2 },
    { name: "discipline_id", label: t("discipline"), type: "select", options: opts(L.disciplines, (d) => d.name) },
    { name: "unit", label: t("unit"), type: "select", required: true, options: UNITS.map((u) => ({ value: u, label: t(`u_${u}`) })) },
    { name: "tower_id", label: t("tower"), type: "select", options: opts(L.towers.filter((x) => x.project_id === pid), (x) => x.name) },
    { name: "floor_id", label: t("floor"), type: "select", options: opts(L.floors.filter((f) => f.tower_id === v.tower_id).sort((a, b) => a.level_no - b.level_no), (f) => f.name) },
    { name: "zone_id", label: t("zone"), type: "select", options: opts(L.zones.filter((z) => z.floor_id === v.floor_id), (z) => z.name) },
    { name: "activity_id", label: t("activity"), type: "select", options: opts(L.activities.filter((a) => a.project_id === pid && (!v.tower_id || a.tower_id === v.tower_id)), (a) => a.name) },
    { name: "contract_qty", label: t("contractQty"), type: "number" },
    { name: "approved_qty", label: t("approvedQty"), type: "number" },
    { name: "executed_qty", label: t("executedQty"), type: "number" },
    { name: "unit_rate", label: t("unitRate"), type: "number" },
    { name: "contract_id", label: t("contractRef"), type: "select", options: opts(L.contracts.filter((c) => c.project_id === pid), (c) => `${c.contract_no} — ${L.contractor.get(c.contractor_id ?? "")?.name ?? ""}`) },
    { name: "contractor_id", label: t("contractor"), type: "select", options: opts(L.contractors, (c) => c.name), hint: "" },
    { name: "start_date", label: t("startDate"), type: "date" },
    { name: "completion_date", label: t("completionDate"), type: "date" },
    { name: "status", label: t("status"), type: "select", required: true, options: STATUSES.map((s) => ({ value: s, label: t(`st_${s}`) })) },
  ];
}

/** keep hierarchy consistent & default contractor from contract */
export function boqOnChange(L: Lookups) {
  return (name: string, v: FormValues): FormValues => {
    const n = { ...v };
    if (name === "project_id") { n.tower_id = null; n.floor_id = null; n.zone_id = null; n.contract_id = null; n.activity_id = null; }
    if (name === "tower_id") { n.floor_id = null; n.zone_id = null; }
    if (name === "floor_id") n.zone_id = null;
    if (name === "contract_id" && v.contract_id) n.contractor_id = L.contract.get(v.contract_id as string)?.contractor_id ?? n.contractor_id;
    if (name === "contract_qty" && (v.approved_qty === undefined || v.approved_qty === "" || Number(v.approved_qty) === 0)) n.approved_qty = v.contract_qty;
    return n;
  };
}
