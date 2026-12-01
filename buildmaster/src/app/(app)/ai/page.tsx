"use client";
import { useEffect, useRef, useState } from "react";
import { Bot, Send, Sparkles, User } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { useLookups, useScoped } from "@/lib/scope-data";
import { buildAiContext } from "@/lib/ai-context";
import { Button, Card, PageHeader, inputCls } from "@/components/ui";

type Msg = { role: "user" | "assistant"; content: string };

export default function AiPage() {
  const { t, dir } = useI18n();
  const L = useLookups();
  const { rows: projects } = useScoped("projects");
  const { rows: towers } = useScoped("towers");
  const { rows: boq } = useScoped("boq_items");
  const { rows: acts } = useScoped("activities");
  const { rows: contracts } = useScoped("contracts");
  const { rows: variations } = useScoped("contract_variations");
  const { rows: payments } = useScoped("payments");
  const { rows: materials } = useScoped("materials");
  const { rows: mtx } = useScoped("material_transactions");
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  const ask = async (q: string) => {
    if (!q.trim() || busy) return;
    const next: Msg[] = [...msgs, { role: "user", content: q.trim() }];
    setMsgs(next); setInput(""); setBusy(true); setError(null);
    try {
      const context = buildAiContext({ projects, towers, boq, acts, contracts, variations, payments, contractors: L.contractors, materials, mtx });
      const r = await fetch("/api/ai", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ messages: next, context }) });
      const data = await r.json().catch(() => ({}));
      if (r.status === 503) throw new Error(t("aiNotConfigured"));
      if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
      setMsgs([...next, { role: "assistant", content: data.reply }]);
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };

  return (
    <div className="flex h-[calc(100vh-8rem)] flex-col">
      <PageHeader title={<span className="flex items-center gap-2"><Sparkles className="text-brand-600" size={22} />{t("aiTitle")}</span>} subtitle={t("aiHint")} />
      <Card className="flex min-h-0 flex-1 flex-col" bodyClass="flex min-h-0 flex-1 flex-col p-0">
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {!msgs.length && (
            <div className="grid gap-2 sm:grid-cols-3">
              {(["aiSuggest1", "aiSuggest2", "aiSuggest3"] as const).map((k) => (
                <button key={k} onClick={() => ask(t(k))} className="rounded-lg border border-slate-200 p-3 text-start text-sm text-slate-700 hover:border-brand-500 hover:bg-brand-50">{t(k)}</button>
              ))}
            </div>
          )}
          {msgs.map((m, i) => (
            <div key={i} className={`flex gap-3 ${m.role === "user" ? "flex-row-reverse" : ""}`}>
              <div className={`h-8 w-8 shrink-0 rounded-full p-1.5 ${m.role === "user" ? "bg-slate-200 text-slate-700" : "bg-brand-600 text-white"}`}>{m.role === "user" ? <User size={20} /> : <Bot size={20} />}</div>
              <div dir="auto" className={`max-w-[85%] whitespace-pre-wrap rounded-xl px-4 py-2.5 text-sm ${m.role === "user" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-800"}`}>{m.content}</div>
            </div>
          ))}
          {busy && <div className="text-sm text-slate-500">{t("loading")}</div>}
          {error && <div className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</div>}
          <div ref={endRef} />
        </div>
        <form onSubmit={(e) => { e.preventDefault(); ask(input); }} className="flex gap-2 border-t p-3">
          <input dir={dir} value={input} onChange={(e) => setInput(e.target.value)} placeholder={t("aiPlaceholder")} className={inputCls} />
          <Button type="submit" disabled={busy || !input.trim()}><Send size={16} className="rtl:-scale-x-100" />{t("send")}</Button>
        </form>
      </Card>
    </div>
  );
}
