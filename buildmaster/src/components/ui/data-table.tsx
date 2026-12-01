"use client";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import { cn, inputCls } from ".";

export interface Column<T> {
  key: string;
  label: ReactNode;
  /** raw value used for sorting, searching and export */
  value?: (r: T) => string | number | null | undefined;
  render?: (r: T) => ReactNode;
  align?: "start" | "end" | "center";
  total?: (rows: T[]) => ReactNode;
  className?: string;
}

export function DataTable<T extends { id: string }>({
  rows, columns, onRowClick, toolbar, pageSize = 25, searchable = true, emptyText, initialSort, dense,
}: {
  rows: T[]; columns: Column<T>[]; onRowClick?: (r: T) => void; toolbar?: ReactNode; pageSize?: number;
  searchable?: boolean; emptyText?: ReactNode; initialSort?: { key: string; dir: 1 | -1 }; dense?: boolean;
}) {
  const { t } = useI18n();
  const [q, setQ] = useState("");
  const [sort, setSort] = useState(initialSort ?? { key: "", dir: 1 as 1 | -1 });
  const [page, setPage] = useState(0);

  const val = (c: Column<T>, r: T) => (c.value ? c.value(r) : (r as Record<string, unknown>)[c.key] as string | number | null | undefined);
  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    let out = needle ? rows.filter((r) => columns.some((c) => String(val(c, r) ?? "").toLowerCase().includes(needle))) : rows;
    const col = columns.find((c) => c.key === sort.key);
    if (col) {
      out = [...out].sort((a, b) => {
        const x = val(col, a), y = val(col, b);
        if (typeof x === "number" && typeof y === "number") return (x - y) * sort.dir;
        return String(x ?? "").localeCompare(String(y ?? ""), undefined, { numeric: true }) * sort.dir;
      });
    }
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, columns, q, sort]);
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const cur = Math.min(page, pages - 1);
  const view = filtered.slice(cur * pageSize, cur * pageSize + pageSize);
  const hasTotals = columns.some((c) => c.total);
  const alignCls = (a?: string) => (a === "end" ? "text-end" : a === "center" ? "text-center" : "text-start");

  return (
    <div>
      {(searchable || toolbar) && (
        <div className="mb-3 flex flex-wrap items-center gap-2">
          {searchable && (
            <div className="relative w-full sm:w-64">
              <Search size={15} className="pointer-events-none absolute start-2.5 top-2.5 text-slate-400" />
              <input value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} placeholder={t("search")} className={cn(inputCls, "py-1.5 ps-8")} />
            </div>
          )}
          {toolbar}
        </div>
      )}
      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50">
            <tr>
              {columns.map((c) => (
                <th key={c.key} scope="col"
                  className={cn("cursor-pointer select-none whitespace-nowrap px-3 py-2.5 text-xs font-semibold uppercase tracking-wide text-slate-600 hover:text-slate-900", alignCls(c.align), c.className)}
                  onClick={() => setSort((s) => ({ key: c.key, dir: s.key === c.key ? ((-s.dir) as 1 | -1) : 1 }))}>
                  <span className="inline-flex items-center gap-1">{c.label}{sort.key === c.key && (sort.dir === 1 ? <ArrowUp size={12} /> : <ArrowDown size={12} />)}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {view.length === 0 && (
              <tr><td colSpan={columns.length} className="px-3 py-10 text-center text-slate-500">{emptyText ?? t("noData")}</td></tr>
            )}
            {view.map((r) => (
              <tr key={r.id} onClick={onRowClick ? () => onRowClick(r) : undefined} className={cn(onRowClick && "cursor-pointer", "hover:bg-slate-50")}>
                {columns.map((c) => (
                  <td key={c.key} className={cn("whitespace-nowrap px-3 text-slate-700", dense ? "py-1.5" : "py-2.5", alignCls(c.align), c.align === "end" && "tabular-nums", c.className)}>
                    {c.render ? c.render(r) : String(val(c, r) ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
          {hasTotals && filtered.length > 0 && (
            <tfoot className="bg-slate-50 font-semibold">
              <tr>{columns.map((c, i) => <td key={c.key} className={cn("whitespace-nowrap px-3 py-2.5 tabular-nums", alignCls(c.align))}>{c.total ? c.total(filtered) : i === 0 ? t("total") : ""}</td>)}</tr>
            </tfoot>
          )}
        </table>
      </div>
      <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
        <span>{filtered.length} {t("rows")}</span>
        {pages > 1 && (
          <div className="flex items-center gap-2">
            <button className="rounded p-1 hover:bg-slate-100 disabled:opacity-40 rtl:rotate-180" disabled={cur === 0} onClick={() => setPage(cur - 1)} aria-label="previous"><ChevronLeft size={16} /></button>
            <span>{t("page")} {cur + 1} {t("of")} {pages}</span>
            <button className="rounded p-1 hover:bg-slate-100 disabled:opacity-40 rtl:rotate-180" disabled={cur >= pages - 1} onClick={() => setPage(cur + 1)} aria-label="next"><ChevronRight size={16} /></button>
          </div>
        )}
      </div>
    </div>
  );
}
