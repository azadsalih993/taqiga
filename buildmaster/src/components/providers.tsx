"use client";
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { I18nProvider } from "@/lib/i18n";
import { getStore, type AppUser } from "@/lib/db";
import { ToastProvider } from "./ui/toast";

interface AuthCtx { user: AppUser | null; ready: boolean }
const Auth = createContext<AuthCtx>({ user: null, ready: false });
export const useAuth = () => useContext(Auth);

function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AppUser | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const s = getStore();
    s.getUser().then((u) => { setUser(u); setReady(true); });
    return s.onAuth((u) => setUser(u));
  }, []);
  return <Auth.Provider value={{ user, ready }}>{children}</Auth.Provider>;
}

/** Global scope selection (company / project / tower) shared by all modules. */
interface Scope { companyId: string; projectId: string; towerId: string; set: (p: Partial<Omit<Scope, "set">>) => void }
const ScopeCtx = createContext<Scope | null>(null);
export function useScope() { const c = useContext(ScopeCtx); if (!c) throw new Error("ScopeProvider missing"); return c; }

function ScopeProvider({ children }: { children: ReactNode }) {
  const [s, setS] = useState({ companyId: "", projectId: "", towerId: "" });
  useEffect(() => { try { const v = localStorage.getItem("buildmaster:scope"); if (v) setS(JSON.parse(v)); } catch { /* ignore */ } }, []);
  const value = useMemo<Scope>(() => ({
    ...s,
    set: (p) => setS((prev) => {
      const next = { ...prev, ...p };
      if (p.companyId !== undefined && p.companyId !== prev.companyId && p.projectId === undefined) { next.projectId = ""; next.towerId = ""; }
      if (p.projectId !== undefined && p.projectId !== prev.projectId && p.towerId === undefined) next.towerId = "";
      try { localStorage.setItem("buildmaster:scope", JSON.stringify(next)); } catch { /* ignore */ }
      return next;
    }),
  }), [s]);
  return <ScopeCtx.Provider value={value}>{children}</ScopeCtx.Provider>;
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <I18nProvider>
      <ToastProvider>
        <AuthProvider><ScopeProvider>{children}</ScopeProvider></AuthProvider>
      </ToastProvider>
    </I18nProvider>
  );
}
