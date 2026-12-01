"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { getStore, onChange, type ListQuery } from "./db";
import type { TableName, Tables } from "./types";

/** Live list of rows; re-fetches whenever the table changes anywhere in the app. */
export function useRows<T extends TableName>(table: T, q?: ListQuery, enabled = true) {
  const [rows, setRows] = useState<Tables[T][]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const key = JSON.stringify(q ?? {});
  const qRef = useRef(q); qRef.current = q;
  const load = useCallback(async () => {
    if (!enabled) { setRows([]); setLoading(false); return; }
    try { setRows(await getStore().list(table, qRef.current)); setError(null); }
    catch (e) { setError((e as Error).message); }
    finally { setLoading(false); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [table, key, enabled]);
  useEffect(() => { setLoading(true); load(); }, [load]);
  useEffect(() => onChange((t) => { if (t === table) load(); }), [table, load]);
  return { rows, loading, error, reload: load };
}

export const byId = <T extends { id: string }>(rows: T[]) => new Map(rows.map((r) => [r.id, r]));
