"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import {
  Bot, Building2, CalendarRange, ChevronsLeft, FileSpreadsheet, FileText, FolderKanban, HardHat, LayoutDashboard,
  LogOut, Menu, Package, Settings, ScrollText,
} from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n, LANGS, type DictKey } from "@/lib/i18n";
import { useRows } from "@/lib/hooks";
import { useAuth, useScope } from "./providers";
import { cn, Select } from "./ui";

const NAV: { href: string; key: DictKey; icon: typeof Bot }[] = [
  { href: "/dashboard", key: "nav_dashboard", icon: LayoutDashboard },
  { href: "/companies", key: "nav_companies", icon: Building2 },
  { href: "/projects", key: "nav_projects", icon: FolderKanban },
  { href: "/boq", key: "nav_boq", icon: FileSpreadsheet },
  { href: "/contracts", key: "nav_contracts", icon: ScrollText },
  { href: "/schedule", key: "nav_schedule", icon: CalendarRange },
  { href: "/materials", key: "nav_materials", icon: Package },
  { href: "/documents", key: "nav_documents", icon: FileText },
  { href: "/ai", key: "nav_ai", icon: Bot },
  { href: "/settings", key: "nav_settings", icon: Settings },
];

export function ScopeBar({ showTower = true }: { showTower?: boolean }) {
  const { t } = useI18n();
  const scope = useScope();
  const { rows: companies } = useRows("companies");
  const { rows: projects } = useRows("projects", { eq: { company_id: scope.companyId || undefined } });
  const { rows: towers } = useRows("towers", { eq: { project_id: scope.projectId } }, !!scope.projectId);
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Select label={t("company")} className="w-40 sm:w-44" value={scope.companyId} onChange={(v) => scope.set({ companyId: v })} placeholder={t("allCompanies")} options={companies.map((c) => ({ value: c.id, label: c.name }))} />
      <Select label={t("project")} className="w-40 sm:w-52" value={scope.projectId} onChange={(v) => scope.set({ projectId: v })} placeholder={t("allProjects")} options={projects.map((p) => ({ value: p.id, label: p.name }))} />
      {showTower && scope.projectId && (
        <Select label={t("tower")} className="w-36" value={scope.towerId} onChange={(v) => scope.set({ towerId: v })} placeholder={t("allTowers")} options={towers.map((x) => ({ value: x.id, label: x.name }))} />
      )}
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const { t, lang, setLang } = useI18n();
  const { user, ready } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => { if (ready && !user) router.replace("/login"); }, [ready, user, router]);
  useEffect(() => { setMobileOpen(false); }, [pathname]);
  useEffect(() => { try { setCollapsed(localStorage.getItem("buildmaster:sidebar") === "1"); } catch { /* ignore */ } }, []);
  const toggle = () => setCollapsed((c) => { try { localStorage.setItem("buildmaster:sidebar", c ? "0" : "1"); } catch { /* ignore */ } return !c; });

  if (!ready || !user) return <div className="flex min-h-screen items-center justify-center text-slate-500">{t("loading")}</div>;

  const sidebar = (
    <nav className="flex h-full flex-col bg-navy-900 text-slate-300">
      <div className="flex h-16 items-center gap-2.5 border-b border-white/10 px-4">
        <div className="rounded-lg bg-brand-600 p-1.5 text-white"><HardHat size={20} /></div>
        {!collapsed && <div className="min-w-0"><div className="truncate font-bold text-white">{t("appName")}</div><div className="truncate text-[11px] text-slate-400">{t("tagline")}</div></div>}
      </div>
      <ul className="flex-1 space-y-0.5 overflow-y-auto p-2">
        {NAV.map(({ href, key, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(href + "/");
          return (
            <li key={href}>
              <Link href={href} title={t(key)}
                className={cn("flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition", active ? "bg-brand-600 text-white shadow" : "hover:bg-white/5 hover:text-white", collapsed && "justify-center px-2")}>
                <Icon size={18} className="shrink-0" />{!collapsed && <span className="truncate">{t(key)}</span>}
              </Link>
            </li>
          );
        })}
      </ul>
      <button onClick={toggle} className="hidden items-center gap-2 border-t border-white/10 px-4 py-3 text-xs text-slate-400 hover:text-white lg:flex">
        <ChevronsLeft size={16} className={cn("transition", collapsed && "rotate-180", "rtl:-scale-x-100")} />{!collapsed && t("collapse")}
      </button>
    </nav>
  );

  return (
    <div className="flex min-h-screen">
      <aside className={cn("sticky top-0 hidden h-screen shrink-0 transition-all lg:block", collapsed ? "w-[68px]" : "w-64")}>{sidebar}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" onClick={() => setMobileOpen(false)}>
          <div className="absolute inset-0 bg-black/40" />
          <aside className="absolute inset-y-0 start-0 w-64" onClick={(e) => e.stopPropagation()}>{sidebar}</aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="app-topbar sticky top-0 z-30 flex min-h-16 flex-wrap items-center gap-3 border-b border-slate-200 bg-white/95 px-4 py-2 backdrop-blur">
          <button className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden" onClick={() => setMobileOpen(true)} aria-label="menu"><Menu size={20} /></button>
          <ScopeBar />
          <div className="ms-auto flex items-center gap-2">
            {getStore().mode === "demo" && <span className="hidden rounded-full bg-amber-100 px-2.5 py-1 text-xs font-medium text-amber-800 sm:inline">{t("demoMode")}</span>}
            <Select label={t("language")} className="w-28" value={lang} onChange={(v) => setLang(v as typeof lang)} options={LANGS.map((l) => ({ value: l.code, label: l.label }))} />
            <span className="hidden max-w-40 truncate text-sm text-slate-600 md:inline" dir="ltr">{user.email}</span>
            <button onClick={() => getStore().signOut()} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" title={t("signOut")} aria-label={t("signOut")}><LogOut size={18} className="rtl:-scale-x-100" /></button>
          </div>
        </header>
        <main className="min-w-0 flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
