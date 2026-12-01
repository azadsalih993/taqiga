"use client";
import { useRouter } from "next/navigation";
import { Download, Plus } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import { useLookups, useScoped } from "@/lib/scope-data";
import { contractCalc } from "@/lib/calc";
import { exportExcel } from "@/lib/excel";
import type { Contract } from "@/lib/types";
import { useScope } from "@/components/providers";
import { Badge, Button, Card, PageHeader, ProgressBar, Stat } from "@/components/ui";
import { DataTable } from "@/components/ui/data-table";
import { FormModal, useEditor } from "@/components/ui/form";
import { contractFields } from "@/components/contract-fields";
import { RowActions, useDelete } from "@/components/row-actions";

export default function ContractsPage() {
  const { t, money, num, date } = useI18n();
  const router = useRouter();
  const scope = useScope();
  const del = useDelete();
  const L = useLookups();
  const { rows: contracts } = useScoped("contracts");
  const { rows: variations } = useScoped("contract_variations");
  const { rows: payments } = useScoped("payments");
  const { rows: boq } = useScoped("boq_items");
  const ed = useEditor<Contract>();
  const calc = new Map(contracts.map((c) => [c.id, contractCalc(c, variations, payments, boq)]));
  const sum = (k: keyof ReturnType<typeof contractCalc>) => [...calc.values()].reduce((s, c) => s + (c[k] as number), 0);
  const cc = (c: Contract) => calc.get(c.id)!;

  const doExport = () => exportExcel("Contracts", [{
    name: "Contracts",
    columns: [["contract_no", "Contract No"], ["contractor", "Contractor"], ["project", "Project"], ["tower", "Tower"], ["scope", "Scope"], ["contract_date", "Contract Date"], ["start_date", "Start"], ["end_date", "End"], ["original", "Original Value"], ["variations", "Approved Variations"], ["revised", "Revised Value"], ["advance", "Advance Payments"], ["progress", "Progress Payments (gross)"], ["retention", "Retention"], ["paid", "Net Paid"], ["outstanding", "Outstanding"], ["status", "Status"]].map(([key, header]) => ({ key, header })),
    rows: contracts.map((c) => { const x = cc(c); return { ...c, contractor: L.contractor.get(c.contractor_id ?? "")?.name, project: L.project.get(c.project_id)?.name, tower: L.tower.get(c.tower_id ?? "")?.name, original: x.original, variations: x.approvedVariations, revised: x.revised, advance: x.advance, progress: x.progressGross, retention: x.retention, paid: x.netPaid, outstanding: x.outstanding }; }),
  }]);

  return (
    <div>
      <PageHeader title={t("nav_contracts")} actions={<><Button variant="secondary" onClick={doExport}><Download size={16} />{t("exportExcel")}</Button><Button onClick={ed.add}><Plus size={16} />{t("add")}</Button></>} />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Stat label={t("revisedValue")} value={money(sum("revised"))} sub={`${contracts.length} ${t("contract")}`} />
        <Stat label={t("approvedVariations")} value={money(sum("approvedVariations"))} tone="slate" />
        <Stat label={t("netPaid")} value={money(sum("netPaid"))} tone="green" />
        <Stat label={t("retention")} value={money(sum("retention"))} tone="amber" />
        <Stat label={t("outstanding")} value={money(sum("outstanding"))} tone="red" />
      </div>
      <Card>
        <DataTable rows={contracts} onRowClick={(c) => router.push(`/contracts/view?id=${c.id}`)}
          columns={[
            { key: "contract_no", label: t("contractNo"), render: (c) => <span className="font-mono text-xs font-semibold">{c.contract_no}</span>, value: (c) => c.contract_no },
            { key: "contractor", label: t("contractor"), value: (c) => L.contractor.get(c.contractor_id ?? "")?.name },
            ...(!scope.projectId ? [{ key: "project", label: t("project"), value: (c: Contract) => L.project.get(c.project_id)?.name }] : []),
            { key: "scope", label: t("scope"), className: "max-w-[200px] truncate" },
            { key: "start_date", label: t("startDate"), render: (c) => date(c.start_date) }, { key: "end_date", label: t("endDate"), render: (c) => date(c.end_date) },
            { key: "original", label: t("originalValue"), align: "end", value: (c) => cc(c).original, render: (c) => num(cc(c).original, 0) },
            { key: "var", label: t("variations"), align: "end", value: (c) => cc(c).approvedVariations, render: (c) => num(cc(c).approvedVariations, 0) },
            { key: "revised", label: t("revisedValue"), align: "end", value: (c) => cc(c).revised, render: (c) => <b>{num(cc(c).revised, 0)}</b> },
            { key: "paid", label: t("netPaid"), align: "end", value: (c) => cc(c).netPaid, render: (c) => num(cc(c).netPaid, 0) },
            { key: "ret", label: t("retention"), align: "end", value: (c) => cc(c).retention, render: (c) => num(cc(c).retention, 0) },
            { key: "out", label: t("outstanding"), align: "end", value: (c) => cc(c).outstanding, render: (c) => num(cc(c).outstanding, 0) },
            { key: "progress", label: t("progress"), value: (c) => cc(c).progress, render: (c) => <ProgressBar value={cc(c).progress} className="w-28" /> },
            { key: "status", label: t("status"), render: (c) => <Badge tone={c.status}>{t(`st_${c.status}`)}</Badge>, value: (c) => c.status },
            { key: "a", label: "", render: (c) => <RowActions onEdit={() => ed.edit(c)} onDelete={() => del("contracts", c.id)} /> },
          ]} />
      </Card>
      <FormModal open={ed.open} onClose={ed.close} title={ed.row ? t("edit") : t("add")} fields={(v) => contractFields(t, L, v)}
        initial={ed.row ?? { project_id: scope.projectId || L.projects[0]?.id, status: "active", retention_pct: 5, advance_pct: 10, original_value: 0, contract_date: new Date().toISOString().slice(0, 10) }}
        onSubmit={(v) => (ed.row ? getStore().update("contracts", ed.row.id, v) : getStore().insert("contracts", v))} />
    </div>
  );
}
