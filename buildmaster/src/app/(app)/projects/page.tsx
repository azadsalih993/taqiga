"use client";
import { useRouter } from "next/navigation";
import { useMemo } from "react";
import { Plus } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import { useRows } from "@/lib/hooks";
import { opts, useScoped } from "@/lib/scope-data";
import { boqTotals } from "@/lib/calc";
import type { Project } from "@/lib/types";
import { useScope } from "@/components/providers";
import { Badge, Button, Card, PageHeader, ProgressBar } from "@/components/ui";
import { DataTable } from "@/components/ui/data-table";
import { FormModal, useEditor, type Field } from "@/components/ui/form";
import { RowActions, useDelete } from "@/components/row-actions";

function useProjectFields(): Field[] {
  const { t } = useI18n();
  const { rows: companies } = useRows("companies");
  return [
    { name: "company_id", label: t("company"), type: "select", required: true, options: opts(companies, (c) => c.name) },
    { name: "name", label: t("name"), required: true }, { name: "code", label: t("code") },
    { name: "client", label: t("client") }, { name: "location", label: t("location") },
    { name: "status", label: t("status"), type: "select", required: true, options: (["planning", "active", "on_hold", "completed"] as const).map((s) => ({ value: s, label: t(`st_${s}`) })) },
    { name: "budget", label: t("budget"), type: "number" },
    { name: "start_date", label: t("startDate"), type: "date" }, { name: "end_date", label: t("endDate"), type: "date" },
    { name: "description", label: t("description"), type: "textarea" },
  ];
}

export default function ProjectsPage() {
  const { t, money, date } = useI18n();
  const router = useRouter();
  const scope = useScope();
  const del = useDelete();
  const ed = useEditor<Project>();
  const fields = useProjectFields();
  const { rows: projects } = useRows("projects", { eq: { company_id: scope.companyId || undefined } });
  const { rows: towers } = useScoped("towers");
  const { rows: boq } = useScoped("boq_items");
  const { rows: companies } = useRows("companies");
  const stats = useMemo(() => {
    const m = new Map<string, { towers: number; progress: number; value: number }>();
    for (const p of projects) {
      const items = boq.filter((b) => b.project_id === p.id);
      const tot = boqTotals(items);
      m.set(p.id, { towers: towers.filter((x) => x.project_id === p.id).length, progress: tot.progress, value: tot.contract });
    }
    return m;
  }, [projects, towers, boq]);

  return (
    <div>
      <PageHeader title={t("nav_projects")} actions={<Button onClick={ed.add} disabled={!companies.length}><Plus size={16} />{t("add")}</Button>} />
      <Card>
        <DataTable rows={projects} onRowClick={(p) => { scope.set({ companyId: p.company_id, projectId: p.id }); router.push(`/projects/view?id=${p.id}`); }}
          columns={[
            { key: "name", label: t("name"), render: (p) => <div><div className="font-medium text-slate-900">{p.name}</div><div className="text-xs text-slate-500">{p.code} · {p.location}</div></div>, value: (p) => p.name },
            { key: "company", label: t("company"), value: (p) => companies.find((c) => c.id === p.company_id)?.name },
            { key: "client", label: t("client") },
            { key: "status", label: t("status"), render: (p) => <Badge tone={p.status}>{t(`st_${p.status}`)}</Badge>, value: (p) => p.status },
            { key: "towers", label: t("towers"), value: (p) => stats.get(p.id)?.towers ?? 0, align: "end" },
            { key: "budget", label: t("budget"), value: (p) => p.budget, render: (p) => money(p.budget), align: "end" },
            { key: "value", label: t("contractValue"), value: (p) => stats.get(p.id)?.value ?? 0, render: (p) => money(stats.get(p.id)?.value ?? 0), align: "end" },
            { key: "progress", label: t("progress"), value: (p) => stats.get(p.id)?.progress ?? 0, render: (p) => <ProgressBar value={stats.get(p.id)?.progress ?? 0} className="w-36" /> },
            { key: "start_date", label: t("startDate"), render: (p) => date(p.start_date) }, { key: "end_date", label: t("endDate"), render: (p) => date(p.end_date) },
            { key: "a", label: "", render: (p) => <RowActions onEdit={() => ed.edit(p)} onDelete={() => del("projects", p.id)} /> },
          ]} />
      </Card>
      <FormModal open={ed.open} onClose={ed.close} title={ed.row ? t("edit") : t("add")} fields={fields}
        initial={ed.row ?? { company_id: scope.companyId || companies[0]?.id, status: "planning", budget: 0 }}
        onSubmit={async (v) => {
          if (ed.row) await getStore().update("projects", ed.row.id, v);
          else { const [p] = await getStore().insert("projects", v); scope.set({ companyId: p.company_id, projectId: p.id }); }
        }} />
    </div>
  );
}
