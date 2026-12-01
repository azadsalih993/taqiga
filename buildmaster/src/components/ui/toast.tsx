"use client";
import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { CheckCircle2, AlertTriangle } from "lucide-react";

type Toast = { id: number; msg: string; kind: "ok" | "error" };
const Ctx = createContext<(msg: string, kind?: Toast["kind"]) => void>(() => {});
export const useToast = () => useContext(Ctx);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const push = useCallback((msg: string, kind: Toast["kind"] = "ok") => {
    const id = Date.now() + Math.random();
    setItems((x) => [...x, { id, msg, kind }]);
    setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), kind === "error" ? 6000 : 2500);
  }, []);
  return (
    <Ctx.Provider value={push}>
      {children}
      <div className="fixed bottom-4 end-4 z-[100] flex flex-col gap-2">
        {items.map((i) => (
          <div key={i.id} role="status" className={`flex items-center gap-2 rounded-lg px-4 py-3 text-sm text-white shadow-lg ${i.kind === "ok" ? "bg-emerald-600" : "bg-red-600"}`}>
            {i.kind === "ok" ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}{i.msg}
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}
