import type { DataStore } from "./store";
import { supabaseStore } from "./supabase";
import { localStore } from "./local";

let store: DataStore | null = null;
export function getStore(): DataStore {
  if (store) return store;
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL, key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  store = url && key ? supabaseStore(url, key) : localStore();
  return store;
}
export * from "./store";
