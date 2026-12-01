"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { useState } from "react";
import { ArrowLeft, Pencil, Plus } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import { useRows } from "@/lib/hooks";
import { boqCalc, contractCalc, paymentBreakdown } from "@/lib/calc";
import { useLookups } from "@/lib/scope-data";
import type { Payment, Variation } from "@/lib/types";
import { Badge, Button, Card, PageHeader, ProgressBar, Stat, Tabs } from "@/components/ui";
import { DataTable } from "@/components/ui/data-table";
import { FormModal, useEditor, type FormValues } from "@/components/ui/form";
import { RowActions, useDelete } from "@/components/row-actions";
import { DocumentsPanel } from "@/components/documents-panel";
import { contractFields } from "@/components/contract-fields";

export default function Page() { return <Suspense><ContractDetail /></Suspense>; }

function ContractDetail() {
  const id = useSearchParams().get("id") ?? "";
  const { t, money, num, date } = useI18n();
  const L = useLookups();
  const del = useDelete();
  const [tab, setTab] = useState<"items" | "variations" | "payments" | "documents">("payments");
  const { rows: [contract] } = useRows("contracts", { eq: { id } });
  const { rows: variations } = useRows("contract_variations", { eq: { contract_id: id }, order: { col: "date" } });
  const { rows: payments } = useRows("payments", { eq: { contract_id: id }, order: { col: "date" } });
  const { rows: items } = useRows("boq_items", { eq: { contract_id: id } });
  const ce = useEditor<typeof contract>(), ve = useEditor<Variation>(), pe = useEditor<Payment>();
  if (!contract) return <div className="text-slate-500">{t("loading")}</div>;
  const c = contractCalc(contract, variations, payments, items);
  const contractor = L.contractor.get(contract.contractor_id ?? "");

  return (
    <div>
      <Link href="/contracts" className="mb-2 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-600"><ArrowLeft size={14} className="rtl:rotate-180" />{t("nav_contracts")}</Link>
      <PageHeader title={<span className="font-mono">{contract.contract_no}</span>}
        subtitle={<span className="flex flex-wrap items-center gap-2">{contractor?.name} · {L.project.get(contract.project_id)?.name}{contract.tower_id && ` · ${L.tower.get(contract.tower_id)?.name}`} <Badge tone={contract.status}>{t(`st_${contract.status}`)}</Badge></span>}
        actions={<Button variant="secondary" onClick={() => ce.edit(contract)}><Pencil size={15} />{t("edit")}</Button>} />
      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
        <Stat label={t("originalValue")} value={money(c.original)} />
        <Stat label={t("approvedVariations")} value={money(c.approvedVariations)} tone="slate" />
        <Stat label={t("revisedValue")} value={money(c.revised)} />
        <Stat label={t("advancePayments")} value={money(c.advance)} sub={`${t("advanceOutstanding")}: ${money(c.advanceOutstanding)}`} tone="slate" />
        <Stat label={t("progressPayments")} value={money(c.progressGross)} tone="green" />
        <Stat label={t("retention")} value={money(c.retention)} sub={`${contract.retention_pct}%`} tone="amber" />
        <Stat label={t("netPaid")} value={money(c.netPaid)} tone="green" />
        <Stat label={t("outstanding")} value={money(c.outstanding)} tone="red" />
      </div>
      <Card className="mb-4">
        <div className="grid gap-4 md:grid-cols-3">
          <div className="md:col-span-2"><div className="mb-1 text-xs text-slate-500">{t("executedValue")}: {money(c.executedValue)} / {money(c.revised)}</div><ProgressBar value={c.progress} /></div>
          <div className="text-sm text-slate-600"><div>{t("contractDate")}: {date(contract.contract_date)}</div><div>{date(contract.start_date)} → {date(contract.end_date)}</div></div>
          {contract.scope && <p className="text-sm text-slate-700 md:col-span-3"><b>{t("scope")}:</b> {contract.scope}</p>}
        </div>
      </Card>
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "payments", label: `${t("payments")} (${payments.length})` }, { id: "variations", label: `${t("variations")} (${variations.length})` }, { id: "items", label: `${t("contractItems")} (${items.length})` }, { id: "documents", label: t("contractDocuments") }]} />

      {tab === "payments" && (
        <Card>
          <DataTable rows={payments} searchable={false} toolbar={<Button className="ms-auto" onClick={pe.add}><Plus size={16} />{t("add")}</Button>} columns={[
            { key: "ref", label: t("reference") }, { key: "type", label: t("type"), render: (p) => t(`pt_${p.type}`), value: (p) => p.type }, { key: "date", label: t("date"), render: (p) => date(p.date) },
            { key: "gross_amount", label: t("grossAmount"), align: "end", render: (p) => num(p.gross_amount, 0), total: (r) => num(r.reduce((s, p) => s + p.gross_amount, 0), 0) },
            { key: "retention_amount", label: t("retentionAmount"), align: "end", render: (p) => num(p.retention_amount, 0), total: (r) => num(r.reduce((s, p) => s + p.retention_amount, 0), 0) },
            { key: "advance_recovery", label: t("advanceRecovery"), align: "end", render: (p) => num(p.advance_recovery, 0), total: (r) => num(r.reduce((s, p) => s + p.advance_recovery, 0), 0) },
            { key: "net_amount", label: t("netAmount"), align: "end", render: (p) => <b>{num(p.net_amount, 0)}</b>, total: (r) => num(r.reduce((s, p) => s + p.net_amount, 0), 0) },
            { key: "status", label: t("status"), render: (p) => <Badge tone={p.status}>{t(`st_${p.status}`)}</Badge>, value: (p) => p.status },
            { key: "a", label: "", render: (p) => <RowActions onEdit={() => pe.edit(p)} onDelete={() => del("payments", p.id)} /> },
          ]} />
        </Card>
      )}
      {tab === "variations" && (
        <Card>
          <DataTable rows={variations} searchable={false} toolbar={<Button className="ms-auto" onClick={ve.add}><Plus size={16} />{t("add")}</Button>} columns={[
            { key: "ref", label: t("reference") }, { key: "description", label: t("description") }, { key: "date", label: t("date"), render: (v) => date(v.date) },
            { key: "amount", label: t("amount"), align: "end", render: (v) => num(v.amount, 0), total: (r) => num(r.filter((v) => v.status === "approved").reduce((s, v) => s + v.amount, 0), 0) },
            { key: "status", label: t("status"), render: (v) => <Badge tone={v.status}>{t(`st_${v.status}`)}</Badge>, value: (v) => v.status },
            { key: "a", label: "", render: (v) => <RowActions onEdit={() => ve.edit(v)} onDelete={() => del("contract_variations", v.id)} /> },
          ]} />
        </Card>
      )}
      {tab === "items" && (
        <Card>
          <DataTable rows={items} dense columns={[
            { key: "item_code", label: t("itemCode"), render: (i) => <span className="font-mono text-xs">{i.item_code}</span>, value: (i) => i.item_code },
            { key: "description", label: t("description"), className: "max-w-[260px] truncate" },
            { key: "unit", label: t("unit"), render: (i) => t(`u_${i.unit}`) },
            { key: "contract_qty", label: t("contractQty"), align: "end", render: (i) => num(i.contract_qty) },
            { key: "unit_rate", label: t("unitRate"), align: "end", render: (i) => num(i.unit_rate) },
            { key: "cv", label: t("totalContractValue_short"), align: "end", value: (i) => boqCalc(i).contractValue, render: (i) => num(boqCalc(i).contractValue, 0), total: (r) => num(r.reduce((s, i) => s + boqCalc(i).contractValue, 0), 0) },
            { key: "executed_qty", label: t("executedQty"), align: "end", render: (i) => num(i.executed_qty) },
            { key: "ev", label: t("executedValue"), align: "end", value: (i) => boqCalc(i).executedValue, render: (i) => num(boqCalc(i).executedValue, 0), total: (r) => num(r.reduce((s, i) => s + boqCalc(i).executedValue, 0), 0) },
            { key: "p", label: t("progress"), value: (i) => boqCalc(i).progress, render: (i) => <ProgressBar value={boqCalc(i).progress} className="w-28" /> },
          ]} />
        </Card>
      )}
      {tab === "documents" && <Card><DocumentsPanel projectId={contract.project_id} contractId={contract.id} defaultCategory="contract" /></Card>}

      <FormModal open={ce.open} onClose={ce.close} title={t("edit")} initial={contract} fields={(v) => contractFields(t, L, v)}
        onSubmit={(v) => getStore().update("contracts", contract.id, v)} />
      <FormModal open={ve.open} onClose={ve.close} title={ve.row ? t("edit") : t("add")}
        initial={ve.row ?? { ref: `${contract.contract_no}-VO${variations.length + 1}`, status: "pending", date: new Date().toISOString().slice(0, 10), amount: 0 }}
        fields={[
          { name: "ref", label: t("reference"), required: true }, { name: "date", label: t("date"), type: "date" },
          { name: "description", label: t("description"), type: "textarea" }, { name: "amount", label: t("amount"), type: "number", required: true },
          { name: "status", label: t("status"), type: "select", required: true, options: (["pending", "approved", "rejected"] as const).map((s) => ({ value: s, label: t(`st_${s}`) })) },
        ]}
        onSubmit={(v) => (ve.row ? getStore().update("contract_variations", ve.row.id, v) : getStore().insert("contract_variations", { ...v, project_id: contract.project_id, contract_id: id }))} />
      <FormModal open={pe.open} onClose={pe.close} title={pe.row ? t("edit") : t("add")}
        initial={pe.row ?? { ref: `${contract.contract_no}-IPC${payments.filter((p) => p.type !== "advance").length + 1}`, type: "progress", status: "certified", date: new Date().toISOString().slice(0, 10), gross_amount: 0, retention_amount: 0, advance_recovery: 0, net_amount: 0 }}
        fields={[
          { name: "ref", label: t("reference"), required: true },
          { name: "type", label: t("type"), type: "select", required: true, options: (["advance", "progress", "final"] as const).map((s) => ({ value: s, label: t(`pt_${s}`) })) },
          { name: "date", label: t("date"), type: "date" },
          { name: "status", label: t("status"), type: "select", required: true, options: (["certified", "paid"] as const).map((s) => ({ value: s, label: t(`st_${s}`) })) },
          { name: "gross_amount", label: t("grossAmount"), type: "number", required: true, hint: t("autoCalc") },
          { name: "retention_amount", label: t("retentionAmount"), type: "number" },
          { name: "advance_recovery", label: t("advanceRecovery"), type: "number" },
          { name: "net_amount", label: t("netAmount"), type: "number" },
        ]}
        onChange={(name, v): FormValues => {
          if (name === "gross_amount" || name === "type") {
            const gross = Number(v.gross_amount) || 0;
            if (v.type === "advance") return { ...v, retention_amount: 0, advance_recovery: 0, net_amount: gross };
            const b = paymentBreakdown(gross, contract.retention_pct, contract.advance_pct, c.advanceOutstanding + (pe.row?.advance_recovery ?? 0));
            return { ...v, retention_amount: b.retention, advance_recovery: b.recovery, net_amount: b.net };
          }
          if (name === "retention_amount" || name === "advance_recovery")
            return { ...v, net_amount: (Number(v.gross_amount) || 0) - (Number(v.retention_amount) || 0) - (Number(v.advance_recovery) || 0) };
          return v;
        }}
        onSubmit={(v) => (pe.row ? getStore().update("payments", pe.row.id, v) : getStore().insert("payments", { ...v, project_id: contract.project_id, contract_id: id }))} />
    </div>
  );
}
