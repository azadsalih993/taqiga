import { PROJECT_CHILD_TABLES, type TableName } from "../types";
import { clean, emitChange, type AppUser, type DataStore } from "./store";
import { buildSeed } from "./seed";

const KEY = "buildmaster:data:v1";
const USER_KEY = "buildmaster:demo-user";
type DB = Record<string, Record<string, unknown>[]>;

const FK: Partial<Record<TableName, string[]>> = {
  companies: ["company_id"], projects: ["project_id"], towers: ["tower_id"], floors: ["floor_id"], zones: ["zone_id"],
  activities: ["activity_id", "predecessor_id"], contracts: ["contract_id"], boq_items: ["boq_item_id"],
  materials: ["material_id"], contractors: ["contractor_id"], disciplines: ["discipline_id"],
};
// children deleted with their parent (others get their reference set to null) — mirrors the SQL schema
const CASCADE: Partial<Record<TableName, TableName[]>> = {
  companies: ["contractors", "disciplines", "projects"],
  projects: PROJECT_CHILD_TABLES,
  towers: ["floors", "zones"],
  floors: ["zones"],
  contracts: ["contract_variations", "payments"],
  boq_items: ["progress_entries"],
  materials: ["material_transactions"],
};
const ALL: TableName[] = ["companies", "contractors", "disciplines", "projects", ...PROJECT_CHILD_TABLES];

let db: DB | null = null;
function load(): DB {
  if (db) return db;
  try { const raw = localStorage.getItem(KEY); if (raw) db = JSON.parse(raw); } catch { /* ignore */ }
  if (!db) { db = buildSeed() as unknown as DB; save(); }
  for (const t of ALL) db[t] ??= [];
  return db;
}
function save() { try { localStorage.setItem(KEY, JSON.stringify(db)); } catch (e) { console.error("demo store save failed", e); } }
export function resetDemo() { localStorage.removeItem(KEY); db = null; load(); ALL.forEach(emitChange); }

const uid = () => (crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now().toString(36));
const now = () => new Date().toISOString();

function adjustExecuted(boqId: unknown, delta: number) {
  const item = load().boq_items.find((r) => r.id === boqId);
  if (item) item.executed_qty = (Number(item.executed_qty) || 0) + delta;
}

function deleteRow(table: TableName, id: string) {
  const d = load();
  const row = d[table].find((r) => r.id === id);
  if (!row) return;
  if (table === "progress_entries") adjustExecuted(row.boq_item_id, -Number(row.quantity));
  d[table] = d[table].filter((r) => r.id !== id);
  const cascade = CASCADE[table] ?? [];
  for (const col of FK[table] ?? []) {
    for (const t of ALL) {
      for (const r of [...d[t]]) {
        if (r[col] !== id) continue;
        if (cascade.includes(t) || (col === "company_id" && t !== "companies")) deleteRow(t, r.id as string);
        else r[col] = null;
      }
    }
  }
}

const listeners = new Set<(u: AppUser | null) => void>();

export function localStore(): DataStore {
  return {
    mode: "demo",
    async list(table, q) {
      let rows = [...load()[table]];
      for (const [k, v] of Object.entries(q?.eq ?? {})) if (v !== undefined && v !== "") rows = rows.filter((r) => (r[k] ?? null) === v);
      const col = q?.order?.col ?? "created_at", dir = q?.order?.asc === false ? -1 : 1;
      rows.sort((a, b) => String(a[col] ?? "").localeCompare(String(b[col] ?? ""), undefined, { numeric: true }) * dir);
      return structuredClone(rows) as never[];
    },
    async insert(table, rows) {
      const d = load();
      const arr = (Array.isArray(rows) ? rows : [rows]).map((r) => {
        const row: Record<string, unknown> = { id: uid(), created_at: now(), ...clean(r as Record<string, unknown>) };
        if (PROJECT_CHILD_TABLES.includes(table)) {
          const p = d.projects.find((x) => x.id === row.project_id);
          if (!p) throw new Error("Project not found");
          row.company_id = p.company_id;
        }
        if (table === "progress_entries") adjustExecuted(row.boq_item_id, Number(row.quantity));
        d[table].push(row);
        return row;
      });
      save(); emitChange(table); if (table === "progress_entries") emitChange("boq_items");
      return structuredClone(arr) as never[];
    },
    async update(table, id, patch) {
      const d = load();
      const row = d[table].find((r) => r.id === id);
      if (!row) throw new Error("Not found");
      const p = clean(patch as Record<string, unknown>);
      if (table === "progress_entries") {
        adjustExecuted(row.boq_item_id, -Number(row.quantity));
        adjustExecuted(p.boq_item_id ?? row.boq_item_id, Number(p.quantity ?? row.quantity));
      }
      Object.assign(row, p, { id });
      save(); emitChange(table); if (table === "progress_entries") emitChange("boq_items");
      return structuredClone(row) as never;
    },
    async remove(table, id) { deleteRow(table, id); save(); ALL.forEach(emitChange); },
    async upload(path, file) {
      const dataUrl = await new Promise<string>((res, rej) => { const fr = new FileReader(); fr.onload = () => res(fr.result as string); fr.onerror = rej; fr.readAsDataURL(file); });
      try { localStorage.setItem("buildmaster:file:" + path, dataUrl); }
      catch { throw new Error("File too large for demo mode storage (connect Supabase for real uploads)"); }
      return path;
    },
    async fileUrl(path) { return localStorage.getItem("buildmaster:file:" + path) ?? "#"; },
    async removeFile(path) { localStorage.removeItem("buildmaster:file:" + path); },
    async getUser() { try { const u = localStorage.getItem(USER_KEY); return u ? JSON.parse(u) : null; } catch { return null; } },
    async signIn(email, password) {
      if (!email || !password) throw new Error("Email and password are required");
      const u = { id: "demo-user", email };
      localStorage.setItem(USER_KEY, JSON.stringify(u)); listeners.forEach((l) => l(u));
    },
    async signUp(email, password) { return this.signIn(email, password); },
    async signOut() { localStorage.removeItem(USER_KEY); listeners.forEach((l) => l(null)); },
    onAuth(cb) { listeners.add(cb); return () => { listeners.delete(cb); }; },
  };
}
