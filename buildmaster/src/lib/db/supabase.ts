import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { PROJECT_CHILD_TABLES, type TableName } from "../types";
import { clean, emitChange, type DataStore, type ListQuery } from "./store";

const GENERATED = ["remaining_qty", "contract_value", "executed_value", "remaining_value"];

function payload(table: TableName, row: Record<string, unknown>) {
  const r = clean({ ...row });
  for (const g of GENERATED) delete r[g];
  if (PROJECT_CHILD_TABLES.includes(table)) delete r.company_id; // derived by trigger
  if (table === "companies") delete r.created_by;
  return r;
}

export function supabaseStore(url: string, key: string): DataStore {
  const sb: SupabaseClient = createClient(url, key);
  const ok = <T>(r: { data: T; error: { message: string } | null }) => { if (r.error) throw new Error(r.error.message); return r.data; };
  return {
    mode: "supabase",
    async list(table, q?: ListQuery) {
      const out: never[] = [];
      for (let from = 0; ; from += 1000) {
        let qb = sb.from(table).select("*");
        for (const [k, v] of Object.entries(q?.eq ?? {})) if (v !== undefined && v !== "") qb = v === null ? qb.is(k, null) : qb.eq(k, v);
        qb = qb.order(q?.order?.col ?? "created_at", { ascending: q?.order?.asc ?? true }).range(from, from + 999);
        const page = ok(await qb) as never[];
        out.push(...page);
        if (page.length < 1000) break;
      }
      return out;
    },
    async insert(table, rows) {
      const arr = (Array.isArray(rows) ? rows : [rows]).map((r) => payload(table, r as Record<string, unknown>));
      const data = ok(await sb.from(table).insert(arr).select()) as never[];
      emitChange(table);
      if (table === "progress_entries") emitChange("boq_items");
      return data;
    },
    async update(table, id, patch) {
      const data = ok(await sb.from(table).update(payload(table, patch as Record<string, unknown>)).eq("id", id).select().single()) as never;
      emitChange(table);
      if (table === "progress_entries") emitChange("boq_items");
      return data;
    },
    async remove(table, id) {
      ok(await sb.from(table).delete().eq("id", id));
      emitChange(table);
      if (table === "progress_entries") emitChange("boq_items");
    },
    async upload(path, file) {
      ok(await sb.storage.from("documents").upload(path, file, { upsert: false, contentType: file.type }));
      return path;
    },
    async fileUrl(path) {
      const d = ok(await sb.storage.from("documents").createSignedUrl(path, 600)) as { signedUrl: string };
      return d.signedUrl;
    },
    async removeFile(path) { ok(await sb.storage.from("documents").remove([path])); },
    async getUser() {
      const { data } = await sb.auth.getUser();
      return data.user ? { id: data.user.id, email: data.user.email ?? "" } : null;
    },
    async signIn(email, password) { const { error } = await sb.auth.signInWithPassword({ email, password }); if (error) throw error; },
    async signUp(email, password) { const { error } = await sb.auth.signUp({ email, password }); if (error) throw error; },
    async signOut() { await sb.auth.signOut(); },
    onAuth(cb) {
      const { data } = sb.auth.onAuthStateChange((_e, s) => cb(s?.user ? { id: s.user.id, email: s.user.email ?? "" } : null));
      return () => data.subscription.unsubscribe();
    },
  };
}
