"use client";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import en, { type DictKey } from "./en";
import ckb from "./ckb";
import ar from "./ar";

export type Lang = "en" | "ckb" | "ar";
export const LANGS: { code: Lang; label: string; dir: "ltr" | "rtl" }[] = [
  { code: "en", label: "English", dir: "ltr" },
  { code: "ckb", label: "کوردی", dir: "rtl" },
  { code: "ar", label: "العربية", dir: "rtl" },
];
const DICTS = { en, ckb, ar };
// numbers are always shown with Latin digits (engineering convention, matches Excel exports)
const LOCALE: Record<Lang, string> = { en: "en-US", ckb: "en-US", ar: "en-US" };

interface I18n {
  lang: Lang; dir: "ltr" | "rtl"; setLang: (l: Lang) => void;
  t: (k: DictKey, vars?: Record<string, string | number>) => string;
  num: (v: number, d?: number) => string; money: (v: number, currency?: string) => string;
  pct: (v: number) => string; date: (d?: string | null) => string;
}
const Ctx = createContext<I18n | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");
  useEffect(() => {
    try { const l = localStorage.getItem("buildmaster:lang") as Lang | null; if (l && l in DICTS) setLangState(l); } catch { /* ignore */ }
  }, []);
  const dir = LANGS.find((l) => l.code === lang)!.dir;
  useEffect(() => { document.documentElement.lang = lang; document.documentElement.dir = dir; }, [lang, dir]);
  const setLang = useCallback((l: Lang) => { setLangState(l); try { localStorage.setItem("buildmaster:lang", l); } catch { /* ignore */ } }, []);
  const t = useCallback((k: DictKey, vars?: Record<string, string | number>) => {
    let s = (DICTS[lang] as Partial<typeof en>)[k] ?? en[k] ?? String(k);
    if (vars) for (const [vk, vv] of Object.entries(vars)) s = s.replace(`{${vk}}`, String(vv));
    return s;
  }, [lang]);
  const loc = LOCALE[lang];
  const num = useCallback((v: number, d = 2) => new Intl.NumberFormat(loc, { maximumFractionDigits: d }).format(Number(v) || 0), [loc]);
  const money = useCallback((v: number, currency = "USD") => {
    const a = Math.abs(Number(v) || 0);
    const compact = a >= 1e6 ? `${(v / 1e6).toFixed(2)}M` : a >= 1e4 ? `${(v / 1e3).toFixed(1)}K` : new Intl.NumberFormat(loc, { maximumFractionDigits: 0 }).format(v || 0);
    return `${currency === "USD" ? "$" : currency + " "}${compact}`;
  }, [loc]);
  const pct = useCallback((v: number) => `${(Number(v) || 0).toFixed(1)}%`, []);
  const date = useCallback((d?: string | null) => (d ? d.slice(0, 10) : "—"), []);
  return <Ctx.Provider value={{ lang, dir, setLang, t, num, money, pct, date }}>{children}</Ctx.Provider>;
}

export function useI18n() { const c = useContext(Ctx); if (!c) throw new Error("I18nProvider missing"); return c; }
export type { DictKey };
