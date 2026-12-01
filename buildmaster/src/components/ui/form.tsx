"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import { useToast } from "./toast";
import { Button, Modal, cn, inputCls } from ".";

export interface Field {
  name: string;
  label: string;
  type?: "text" | "number" | "date" | "select" | "textarea" | "email";
  options?: { value: string; label: string }[];
  required?: boolean;
  hint?: string;
  span?: 1 | 2;
  step?: string;
  placeholder?: string;
  /** hide the field based on current values */
  hidden?: (v: Record<string, unknown>) => boolean;
}

/** Kurdish/Arabic-Indic digits → Latin, Arabic decimal separator → "." */
export function normalizeDigits(s: string) {
  return s.replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x660)).replace(/[۰-۹]/g, (d) => String(d.charCodeAt(0) - 0x6f0)).replace(/[٫,]/g, ".");
}

export type FormValues = Record<string, unknown>;

export function FormModal({
  open, title, fields, initial, onSubmit, onClose, onChange, extra,
}: {
  open: boolean; title: ReactNode; fields: Field[] | ((v: FormValues) => Field[]); initial?: object; onClose: () => void;
  onSubmit: (v: FormValues) => Promise<unknown> | unknown;
  /** lets callers derive values (e.g. auto-calc) when a field changes */
  onChange?: (name: string, v: FormValues) => FormValues;
  extra?: (v: FormValues) => ReactNode;
}) {
  const { t } = useI18n();
  const toast = useToast();
  const [v, setV] = useState<FormValues>({});
  const [busy, setBusy] = useState(false);
  const initRef = useRef(initial); initRef.current = initial;
  useEffect(() => { if (open) setV({ ...(initRef.current ?? {}) } as FormValues); }, [open]);

  const set = (name: string, value: unknown) => setV((prev) => {
    const next = { ...prev, [name]: value };
    return onChange ? onChange(name, next) : next;
  });

  const fieldList = typeof fields === "function" ? fields(v) : fields;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const out: FormValues = { ...v };
    for (const f of fieldList) {
      if (f.type === "number") out[f.name] = v[f.name] === "" || v[f.name] == null ? 0 : Number(v[f.name]);
      else if (out[f.name] === undefined) out[f.name] = f.type === "select" || f.type === "date" ? null : "";
    }
    setBusy(true);
    try { await onSubmit(out); toast(t("saved")); onClose(); }
    catch (err) { toast((err as Error).message, "error"); }
    finally { setBusy(false); }
  };

  return (
    <Modal open={open} onClose={onClose} title={title}>
      <form onSubmit={submit} className="space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {fieldList.filter((f) => !f.hidden?.(v)).map((f) => {
            const id = `f-${f.name}`;
            const common = { id, required: f.required, className: inputCls, placeholder: f.placeholder };
            const raw = v[f.name];
            const value = raw === null || raw === undefined ? "" : String(raw);
            return (
              <div key={f.name} className={cn(f.span === 2 || f.type === "textarea" ? "sm:col-span-2" : "")}>
                <label htmlFor={id} className="mb-1 block text-xs font-medium text-slate-600">{f.label}{f.required && <span className="text-red-500"> *</span>}</label>
                {f.type === "select" ? (
                  <select {...common} value={value} onChange={(e) => set(f.name, e.target.value || null)}>
                    {!f.required && <option value="">—</option>}
                    {f.required && !value && <option value="">—</option>}
                    {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                ) : f.type === "textarea" ? (
                  <textarea {...common} rows={3} value={value} onChange={(e) => set(f.name, e.target.value)} />
                ) : (
                  <input {...common} type={f.type === "number" ? "text" : f.type ?? "text"} inputMode={f.type === "number" ? "decimal" : undefined}
                    pattern={f.type === "number" ? "-?[0-9]*[.]?[0-9]*" : undefined} value={value}
                    dir={f.type === "number" || f.type === "email" ? "ltr" : undefined}
                    onChange={(e) => set(f.name, f.type === "number" ? normalizeDigits(e.target.value) : e.target.value)} />
                )}
                {f.hint && <p className="mt-1 text-xs text-slate-500">{f.hint}</p>}
              </div>
            );
          })}
        </div>
        {extra?.(v)}
        <div className="flex justify-end gap-2 border-t pt-4">
          <Button type="button" variant="secondary" onClick={onClose}>{t("cancel")}</Button>
          <Button type="submit" disabled={busy}>{t("save")}</Button>
        </div>
      </form>
    </Modal>
  );
}

/** Small helper for "add / edit" modal state */
export function useEditor<T>() {
  const [state, setState] = useState<{ open: boolean; row: T | null }>({ open: false, row: null });
  return {
    open: state.open, row: state.row,
    add: () => setState({ open: true, row: null }),
    edit: (row: T) => setState({ open: true, row }),
    close: () => setState({ open: false, row: null }),
  };
}
