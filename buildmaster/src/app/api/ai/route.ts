import { NextResponse } from "next/server";

export const runtime = "nodejs";

const SYSTEM = `You are BuildMaster AI, an expert construction project manager, quantity surveyor and planning engineer.
You answer questions about the user's construction projects using ONLY the JSON project snapshot provided.
Be concise and practical: use bullet points and tables, quote figures with units/currency, flag risks (delays, cost overruns,
low stock, unpaid balances, retention) and give concrete recommendations. If the data is insufficient, say what is missing.
Reply in the same language as the user's question (English, Kurdish Sorani or Arabic).`;

interface Msg { role: "user" | "assistant"; content: string }

export async function POST(req: Request) {
  const key = process.env.OPENAI_API_KEY;
  if (!key) return NextResponse.json({ error: "not_configured" }, { status: 503 });
  let body: { messages?: Msg[]; context?: unknown };
  try { body = await req.json(); } catch { return NextResponse.json({ error: "bad_request" }, { status: 400 }); }
  const messages = (body.messages ?? []).filter((m) => (m.role === "user" || m.role === "assistant") && typeof m.content === "string").slice(-12)
    .map((m) => ({ role: m.role, content: m.content.slice(0, 4000) }));
  if (!messages.length) return NextResponse.json({ error: "bad_request" }, { status: 400 });
  const context = JSON.stringify(body.context ?? {}).slice(0, 60_000);

  const r = await fetch("https://api.openai.com/v1/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${key}` },
    body: JSON.stringify({
      model: process.env.OPENAI_MODEL || "gpt-4o-mini",
      temperature: 0.2,
      messages: [{ role: "system", content: SYSTEM }, { role: "system", content: `Project snapshot (JSON):\n${context}` }, ...messages],
    }),
  });
  if (!r.ok) return NextResponse.json({ error: `OpenAI error ${r.status}: ${(await r.text()).slice(0, 300)}` }, { status: 502 });
  const data = await r.json();
  return NextResponse.json({ reply: data.choices?.[0]?.message?.content ?? "" });
}
