import { opts, type Lookups } from "@/lib/scope-data";
import type { DictKey } from "@/lib/i18n";
import type { FormValues } from "./ui/form";

export const CONTRACT_STATUSES = ["draft", "active", "completed", "terminated"] as const;
export function contractFields(t: (k: DictKey) => string, L: Lookups, v: FormValues) {
  return [
    { name: "project_id", label: t("project"), type: "select" as const, required: true, options: opts(L.projects, (p) => p.name) },
    { name: "contract_no", label: t("contractNo"), required: true },
    { name: "contractor_id", label: t("contractor"), type: "select" as const, required: true, options: opts(L.contractors, (c) => c.name) },
    { name: "tower_id", label: t("tower"), type: "select" as const, options: opts(L.towers.filter((x) => x.project_id === v.project_id), (x) => x.name) },
    { name: "scope", label: t("scope"), type: "textarea" as const },
    { name: "contract_date", label: t("contractDate"), type: "date" as const },
    { name: "status", label: t("status"), type: "select" as const, required: true, options: CONTRACT_STATUSES.map((s) => ({ value: s, label: t(`st_${s}`) })) },
    { name: "start_date", label: t("startDate"), type: "date" as const }, { name: "end_date", label: t("endDate"), type: "date" as const },
    { name: "original_value", label: t("originalValue"), type: "number" as const, hint: t("originalValueHint") },
    { name: "retention_pct", label: t("retentionPct"), type: "number" as const }, { name: "advance_pct", label: t("advancePct"), type: "number" as const },
    { name: "notes", label: t("notes"), type: "textarea" as const },
  ];
}

