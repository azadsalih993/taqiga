"use client";
import { useMemo, useState } from "react";
import { AlertTriangle, Plus } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import { opts, useLookups, useScoped } from "@/lib/scope-data";
import { stockByMaterial } from "@/lib/calc";
import type { Material, MaterialTx } from "@/lib/types";
import { useScope } from "@/components/providers";
import { Badge, Button, Card, PageHeader, Stat, Tabs } from "@/components/ui";
import { DataTable } from "@/components/ui/data-table";
import { FormModal, useEditor } from "@/components/ui/form";
import { RowActions, useDelete } from "@/components/row-actions";

export default function MaterialsPage() {
  const { t, num, money, date } = useI18n();
  const scope = useScope();
  const del = useDelete();
  const L = useLookups();
  const { rows: materials } = useScoped("materials");
  const { rows: txs } = useScoped("material_transactions");
  const me = useEditor<Material>(), te = useEditor<MaterialTx>();
  const [tab, setTab] = useState<"stock" | "tx">("stock");
  const stock = useMemo(() => stockByMaterial(txs), [txs]);
  const matMap = new Map(materials.map((m) => [m.id, m]));
  const st = (m: Material) => stock.get(m.id) ?? { in: 0, out: 0, balance: 0 };
  const totalValue = materials.reduce((s, m) => s + st(m).balance * m.unit_cost, 0);
  const consumedValue = materials.reduce((s, m) => s + st(m).out * m.unit_cost, 0);
  const low = materials.filter((m) => st(m).balance < m.min_stock);

  return (
    <div>
      <PageHeader title={t("nav_materials")} actions={<>
        <Button variant="secondary" onClick={me.add}><Plus size={16} />{t("materials")}</Button>
        <Button onClick={te.add} disabled={!materials.length}><Plus size={16} />{t("addTransaction")}</Button>
      </>} />
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label={t("materials")} value={materials.length} />
        <Stat label={t("stockValue")} value={money(totalValue)} tone="green" />
        <Stat label={t("stockOut")} value={money(consumedValue)} tone="slate" />
        <Stat label={t("lowStock")} value={low.length} tone={low.length ? "red" : "green"} icon={<AlertTriangle size={18} />} />
      </div>
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "stock", label: t("materialStock") }, { id: "tx", label: t("transactions") }]} />
      {tab === "stock" ? (
        <Card>
          <DataTable rows={materials} columns={[
            { key: "code", label: t("code") }, { key: "name", label: t("name"), render: (m) => <span className="font-medium">{m.name}</span>, value: (m) => m.name },
            ...(!scope.projectId ? [{ key: "project", label: t("project"), value: (m: Material) => L.project.get(m.project_id)?.name }] : []),
            { key: "unit", label: t("unit") },
            { key: "in", label: t("stockIn"), align: "end", value: (m) => st(m).in, render: (m) => num(st(m).in) },
            { key: "out", label: t("stockOut"), align: "end", value: (m) => st(m).out, render: (m) => num(st(m).out) },
            { key: "bal", label: t("balance"), align: "end", value: (m) => st(m).balance, render: (m) => <span className="font-semibold">{num(st(m).balance)}</span> },
            { key: "min_stock", label: t("minStock"), align: "end", render: (m) => num(m.min_stock) },
            { key: "unit_cost", label: t("unitCost"), align: "end", render: (m) => num(m.unit_cost) },
            { key: "val", label: t("stockValue"), align: "end", value: (m) => st(m).balance * m.unit_cost, render: (m) => num(st(m).balance * m.unit_cost, 0), total: (r) => num(r.reduce((s, m) => s + st(m).balance * m.unit_cost, 0), 0) },
            { key: "s", label: t("status"), value: (m) => (st(m).balance < m.min_stock ? 0 : 1), render: (m) => (st(m).balance < m.min_stock ? <Badge tone="delayed">{t("lowStock")}</Badge> : <Badge tone="active">OK</Badge>) },
            { key: "a", label: "", render: (m) => <RowActions onEdit={() => me.edit(m)} onDelete={() => del("materials", m.id)} /> },
          ]} />
        </Card>
      ) : (
        <Card>
          <DataTable rows={txs} initialSort={{ key: "date", dir: -1 }} columns={[
            { key: "date", label: t("date"), render: (x) => date(x.date) },
            { key: "material", label: t("materials"), value: (x) => matMap.get(x.material_id)?.name },
            { key: "type", label: t("type"), value: (x) => x.type, render: (x) => <Badge tone={x.type === "in" ? "active" : "pending"}>{t(`tx_${x.type}`)}</Badge> },
            { key: "quantity", label: t("quantity"), align: "end", render: (x) => `${num(x.quantity)} ${matMap.get(x.material_id)?.unit ?? ""}` },
            { key: "value", label: t("amount"), align: "end", value: (x) => x.quantity * (matMap.get(x.material_id)?.unit_cost ?? 0), render: (x) => num(x.quantity * (matMap.get(x.material_id)?.unit_cost ?? 0), 0) },
            { key: "tower", label: t("tower"), value: (x) => L.tower.get(x.tower_id ?? "")?.name },
            { key: "ref", label: t("reference") }, { key: "note", label: t("notes") },
            { key: "a", label: "", render: (x) => <RowActions onEdit={() => te.edit(x)} onDelete={() => del("material_transactions", x.id)} /> },
          ]} />
        </Card>
      )}
      <FormModal open={me.open} onClose={me.close} title={me.row ? t("edit") : t("add")}
        initial={me.row ?? { project_id: scope.projectId || L.projects[0]?.id, unit: "ton", unit_cost: 0, min_stock: 0 }}
        fields={[
          { name: "project_id", label: t("project"), type: "select", required: true, options: opts(L.projects, (p) => p.name) },
          { name: "name", label: t("name"), required: true }, { name: "code", label: t("code") }, { name: "unit", label: t("unit"), required: true },
          { name: "unit_cost", label: t("unitCost"), type: "number" }, { name: "min_stock", label: t("minStock"), type: "number" },
        ]}
        onSubmit={(v) => (me.row ? getStore().update("materials", me.row.id, v) : getStore().insert("materials", v))} />
      <FormModal open={te.open} onClose={te.close} title={te.row ? t("edit") : t("addTransaction")}
        initial={te.row ?? { material_id: materials[0]?.id, type: "in", date: new Date().toISOString().slice(0, 10), quantity: 0 }}
        fields={(v) => [
          { name: "material_id", label: t("materials"), type: "select", required: true, options: opts(materials, (m) => `${m.name} (${m.unit})`) },
          { name: "type", label: t("type"), type: "select", required: true, options: (["in", "out"] as const).map((x) => ({ value: x, label: t(`tx_${x}`) })) },
          { name: "quantity", label: t("quantity"), type: "number", required: true, hint: v.material_id ? `${t("balance")}: ${num(stock.get(v.material_id as string)?.balance ?? 0)}` : undefined },
          { name: "date", label: t("date"), type: "date", required: true },
          { name: "tower_id", label: t("tower"), type: "select", options: opts(L.towers.filter((x) => x.project_id === matMap.get(v.material_id as string)?.project_id), (x) => x.name) },
          { name: "ref", label: t("reference") }, { name: "note", label: t("notes"), type: "textarea" },
        ]}
        onSubmit={async (v) => {
          const m = matMap.get(v.material_id as string);
          if (!m) throw new Error(t("required"));
          const bal = (stock.get(m.id)?.balance ?? 0) + (te.row ? (te.row.type === "out" ? te.row.quantity : -te.row.quantity) : 0);
          if (v.type === "out" && Number(v.quantity) > bal) throw new Error(`${t("balance")}: ${num(bal)} ${m.unit}`);
          return te.row ? getStore().update("material_transactions", te.row.id, v) : getStore().insert("material_transactions", { ...v, project_id: m.project_id });
        }} />
    </div>
  );
}
