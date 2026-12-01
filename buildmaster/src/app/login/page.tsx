"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Building2 } from "lucide-react";
import { getStore } from "@/lib/db";
import { useI18n, LANGS } from "@/lib/i18n";
import { useAuth } from "@/components/providers";
import { Button, inputCls } from "@/components/ui";

export default function LoginPage() {
  const { t, lang, setLang } = useI18n();
  const { user, ready } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<"in" | "up">("in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [msg, setMsg] = useState<{ text: string; ok?: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const demo = getStore().mode === "demo";

  useEffect(() => { if (ready && user) router.replace("/dashboard"); }, [ready, user, router]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setMsg(null);
    try {
      if (mode === "in") { await getStore().signIn(email, password); router.replace("/dashboard"); }
      else { await getStore().signUp(email, password); if (!demo) { setMsg({ text: t("checkEmail"), ok: true }); setMode("in"); } else router.replace("/dashboard"); }
    } catch (err) { setMsg({ text: (err as Error).message }); }
    finally { setBusy(false); }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-navy-950 via-navy-900 to-navy-700 p-4">
      <div className="w-full max-w-md">
        <div className="mb-6 flex items-center justify-center gap-3 text-white">
          <div className="rounded-xl bg-brand-600 p-2.5"><Building2 size={28} /></div>
          <div><div className="text-2xl font-bold">{t("appName")}</div><div className="text-sm text-blue-200">{t("tagline")}</div></div>
        </div>
        <form onSubmit={submit} className="space-y-4 rounded-2xl bg-white p-6 shadow-2xl">
          <h1 className="text-lg font-semibold text-slate-800">{mode === "in" ? t("signIn") : t("signUp")}</h1>
          {demo && <p className="rounded-lg bg-amber-50 p-3 text-xs text-amber-800"><b>{t("demoMode")}:</b> {t("demoHint")}</p>}
          <div>
            <label htmlFor="email" className="mb-1 block text-xs font-medium text-slate-600">{t("email")}</label>
            <input id="email" type="email" dir="ltr" required value={email} onChange={(e) => setEmail(e.target.value)} className={inputCls} autoComplete="email" />
          </div>
          <div>
            <label htmlFor="password" className="mb-1 block text-xs font-medium text-slate-600">{t("password")}</label>
            <input id="password" type="password" dir="ltr" required minLength={6} value={password} onChange={(e) => setPassword(e.target.value)} className={inputCls} autoComplete={mode === "in" ? "current-password" : "new-password"} />
          </div>
          {msg && <p className={`text-sm ${msg.ok ? "text-emerald-700" : "text-red-600"}`}>{msg.text}</p>}
          <Button type="submit" disabled={busy} className="w-full">{mode === "in" ? t("signIn") : t("signUp")}</Button>
          <p className="text-center text-sm text-slate-500">
            {mode === "in" ? t("noAccount") : t("haveAccount")}{" "}
            <button type="button" className="font-medium text-brand-600 hover:underline" onClick={() => setMode(mode === "in" ? "up" : "in")}>{mode === "in" ? t("signUp") : t("signIn")}</button>
          </p>
        </form>
        <div className="mt-4 flex justify-center gap-2">
          {LANGS.map((l) => (
            <button key={l.code} onClick={() => setLang(l.code)} className={`rounded-full px-3 py-1 text-xs ${lang === l.code ? "bg-white text-navy-900" : "text-blue-100 hover:bg-white/10"}`}>{l.label}</button>
          ))}
        </div>
      </div>
    </div>
  );
}
