"use client";
import { useState } from "react";
import { Plus } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import { useRows, byId } from "@/lib/hooks";
import { opts } from "@/lib/scope-data";
import type { Company, Contractor, Discipline } from "@/lib/types";
import { useScope } from "@/components/providers";
import { Button, Card, PageHeader, Tabs } from "@/components/ui";
import { DataTable, type Column } from "@/components/ui/data-table";
import { FormModal, useEditor } from "@/components/ui/form";
import { RowActions, useDelete } from "@/components/row-actions";

export default function CompaniesPage() {
  const { t } = useI18n();
  const scope = useScope();
  const [tab, setTab] = useState<"companies" | "contractors" | "disciplines">("companies");
  const del = useDelete();
  const companies = useRows("companies");
  const contractors = useRows("contractors", { eq: { company_id: scope.companyId || undefined } });
  const disciplines = useRows("disciplines", { eq: { company_id: scope.companyId || undefined } });
  const companyMap = byId(companies.rows);
  const ce = useEditor<Company>(), ke = useEditor<Contractor>(), de = useEditor<Discipline>();
  const companyField = { name: "company_id", label: t("company"), type: "select" as const, required: true, options: opts(companies.rows, (c) => c.name) };
  const coCol: Column<{ id: string; company_id: string }> = { key: "company", label: t("company"), value: (r) => companyMap.get(r.company_id)?.name };

  return (
    <div>
      <PageHeader title={t("nav_companies")} />
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "companies", label: t("companies") }, { id: "contractors", label: t("contractors") }, { id: "disciplines", label: t("disciplines") }]} />

      {tab === "companies" && (
        <Card>
          <DataTable rows={companies.rows} onRowClick={(r) => scope.set({ companyId: r.id })}
            toolbar={<Button className="ms-auto" onClick={ce.add}><Plus size={16} />{t("add")}</Button>}
            columns={[
              { key: "name", label: t("name"), render: (r) => <span className="font-medium text-slate-900">{r.name}{scope.companyId === r.id && <span className="ms-2 rounded bg-brand-50 px-1.5 text-xs text-brand-700">✓</span>}</span>, value: (r) => r.name },
              { key: "code", label: t("code") }, { key: "address", label: t("address") }, { key: "phone", label: t("phone") }, { key: "currency", label: t("currency") },
              { key: "a", label: "", render: (r) => <RowActions onEdit={() => ce.edit(r)} onDelete={() => del("companies", r.id)} /> },
            ]} />
        </Card>
      )}
      {tab === "contractors" && (
        <Card>
          <DataTable rows={contractors.rows}
            toolbar={<Button className="ms-auto" onClick={ke.add}><Plus size={16} />{t("add")}</Button>}
            columns={[
              { key: "name", label: t("name") }, coCol, { key: "specialty", label: t("specialty") }, { key: "phone", label: t("phone") }, { key: "email", label: t("email") },
              { key: "a", label: "", render: (r) => <RowActions onEdit={() => ke.edit(r)} onDelete={() => del("contractors", r.id)} /> },
            ]} />
        </Card>
      )}
      {tab === "disciplines" && (
        <Card>
          <DataTable rows={disciplines.rows}
            toolbar={<Button className="ms-auto" onClick={de.add}><Plus size={16} />{t("add")}</Button>}
            columns={[
              { key: "name", label: t("name") }, { key: "code", label: t("code") }, coCol,
              { key: "a", label: "", render: (r) => <RowActions onEdit={() => de.edit(r)} onDelete={() => del("disciplines", r.id)} /> },
            ]} />
        </Card>
      )}

      <FormModal open={ce.open} onClose={ce.close} title={ce.row ? t("edit") : t("add")} initial={ce.row ?? { currency: "USD" }}
        fields={[
          { name: "name", label: t("name"), required: true }, { name: "code", label: t("code") },
          { name: "address", label: t("address"), span: 2 }, { name: "phone", label: t("phone") },
          { name: "currency", label: t("currency"), type: "select", required: true, options: ["USD", "IQD", "EUR"].map((c) => ({ value: c, label: c })) },
        ]}
        onSubmit={async (v) => {
          const s = getStore();
          if (ce.row) await s.update("companies", ce.row.id, v);
          else { const [c] = await s.insert("companies", v); scope.set({ companyId: c.id }); }
        }} />
      <FormModal open={ke.open} onClose={ke.close} title={ke.row ? t("edit") : t("add")} initial={ke.row ?? { company_id: scope.companyId || companies.rows[0]?.id }}
        fields={[companyField, { name: "name", label: t("name"), required: true }, { name: "specialty", label: t("specialty") }, { name: "phone", label: t("phone") }, { name: "email", label: t("email"), type: "email" }, { name: "notes", label: t("notes"), type: "textarea" }]}
        onSubmit={(v) => (ke.row ? getStore().update("contractors", ke.row.id, v) : getStore().insert("contractors", v))} />
      <FormModal open={de.open} onClose={de.close} title={de.row ? t("edit") : t("add")} initial={de.row ?? { company_id: scope.companyId || companies.rows[0]?.id }}
        fields={[companyField, { name: "name", label: t("name"), required: true }, { name: "code", label: t("code") }]}
        onSubmit={(v) => (de.row ? getStore().update("disciplines", de.row.id, v) : getStore().insert("disciplines", v))} />
    </div>
  );
}
