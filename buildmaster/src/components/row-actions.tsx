"use client";
import { Pencil, Trash2 } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n } from "@/lib/i18n";
import type { TableName } from "@/lib/types";
import { useToast } from "./ui/toast";

export function RowActions({ onEdit, onDelete }: { onEdit?: () => void; onDelete?: () => void }) {
  const { t } = useI18n();
  return (
    <div className="flex justify-end gap-1" onClick={(e) => e.stopPropagation()}>
      {onEdit && <button onClick={onEdit} className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-brand-600" title={t("edit")} aria-label={t("edit")}><Pencil size={15} /></button>}
      {onDelete && <button onClick={onDelete} className="rounded p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600" title={t("delete")} aria-label={t("delete")}><Trash2 size={15} /></button>}
    </div>
  );
}

export function useDelete() {
  const { t } = useI18n();
  const toast = useToast();
  return async (table: TableName, id: string) => {
    if (!confirm(t("confirmDelete"))) return;
    try { await getStore().remove(table, id); toast(t("deleted")); } catch (e) { toast((e as Error).message, "error"); }
  };
}

