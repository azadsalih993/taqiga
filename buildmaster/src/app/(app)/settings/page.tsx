"use client";
import { Database, RotateCcw } from "lucide-react";
import { getStore } from "@/lib/db";
import { resetDemo } from "@/lib/db/local";
import { useI18n, LANGS } from "@/lib/i18n";
import { Button, Card, PageHeader, cn } from "@/components/ui";
import { useScope } from "@/components/providers";

export default function SettingsPage() {
  const { t, lang, setLang } = useI18n();
  const scope = useScope();
  const demo = getStore().mode === "demo";
  return (
    <div className="max-w-3xl space-y-4">
      <PageHeader title={t("nav_settings")} />
      <Card title={t("language")}>
        <div className="flex flex-wrap gap-2">
          {LANGS.map((l) => (
            <button key={l.code} onClick={() => setLang(l.code)} className={cn("rounded-lg border px-4 py-2 text-sm", lang === l.code ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-200 hover:bg-slate-50")}>
              {l.label} <span className="text-xs text-slate-400">{l.dir.toUpperCase()}</span>
            </button>
          ))}
        </div>
      </Card>
      <Card title={t("dataSource")}>
        <div className="flex items-start gap-3 text-sm text-slate-700">
          <Database className="mt-0.5 text-brand-600" size={18} />
          <div className="flex-1">
            {demo ? <><b>{t("demoMode")}</b><p className="mt-1 text-slate-500">{t("demoHint")}</p></> : <b>{t("supabaseConnected")}</b>}
          </div>
          {demo && (
            <Button variant="secondary" onClick={() => { if (confirm(t("resetDemoConfirm"))) { scope.set({ companyId: "", projectId: "", towerId: "" }); resetDemo(); } }}>
              <RotateCcw size={15} />{t("resetDemo")}
            </Button>
          )}
        </div>
      </Card>
    </div>
  );
}
