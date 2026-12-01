import type { TableName, Tables } from "../types";

export type Row<T extends TableName> = Tables[T];
export interface ListQuery { eq?: Record<string, string | number | boolean | null | undefined>; order?: { col: string; asc?: boolean } }
export interface AppUser { id: string; email: string }

export interface DataStore {
  mode: "supabase" | "demo";
  list<T extends TableName>(table: T, q?: ListQuery): Promise<Row<T>[]>;
  insert<T extends TableName>(table: T, rows: Partial<Row<T>> | Partial<Row<T>>[]): Promise<Row<T>[]>;
  update<T extends TableName>(table: T, id: string, patch: Partial<Row<T>>): Promise<Row<T>>;
  remove(table: TableName, id: string): Promise<void>;
  upload(path: string, file: File): Promise<string>;
  fileUrl(path: string): Promise<string>;
  removeFile(path: string): Promise<void>;
  getUser(): Promise<AppUser | null>;
  signIn(email: string, password: string): Promise<void>;
  signUp(email: string, password: string): Promise<void>;
  signOut(): Promise<void>;
  onAuth(cb: (u: AppUser | null) => void): () => void;
}

// change notifications so every open view refreshes after a mutation
type Listener = (table: TableName) => void;
const listeners = new Set<Listener>();
export const onChange = (l: Listener) => { listeners.add(l); return () => { listeners.delete(l); }; };
export const emitChange = (t: TableName) => listeners.forEach((l) => l(t));

/** remove undefined values and empty strings for optional FK/date fields */
export function clean<T extends object>(row: T): T {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(row)) {
    if (v === undefined) continue;
    out[k] = v === "" && (k.endsWith("_id") || k.endsWith("_date") || k.startsWith("planned_") || k.startsWith("actual_") || k === "date") ? null : v;
  }
  return out as T;
}
