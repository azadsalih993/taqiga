// BuildMaster AI — Windows desktop shell.
// Serves the static export (out/) over a private app:// origin so browser storage persists between launches,
// and implements /api/ai in the main process (the OpenAI key never reaches the page).
const { app, BrowserWindow, protocol, shell, Menu, dialog } = require("electron");
const path = require("node:path");
const fs = require("node:fs");

const SCHEME = "app";
const HOST = "buildmaster";
protocol.registerSchemesAsPrivileged([{ scheme: SCHEME, privileges: { standard: true, secure: true, supportFetchAPI: true, corsEnabled: true, stream: true } }]);

const ROOT = path.join(__dirname, "..", "out");
const MIME = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".txt": "text/plain; charset=utf-8",
  ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2", ".woff": "font/woff", ".map": "application/json" };

function resolveFile(urlPath) {
  const clean = path.normalize(decodeURIComponent(urlPath)).replace(/^([/\\])+/, "");
  const full = path.join(ROOT, clean);
  if (!full.startsWith(ROOT)) return null; // path traversal guard
  const candidates = [full, path.join(full, "index.html"), full + ".html"];
  return candidates.find((p) => fs.existsSync(p) && fs.statSync(p).isFile()) ?? null;
}

// ── settings (OpenAI key) ───────────────────────────────────────────────
const configPath = () => path.join(app.getPath("userData"), "config.json");
function readConfig() {
  try { return JSON.parse(fs.readFileSync(configPath(), "utf8")); } catch { return {}; }
}
function ensureConfigFile() {
  if (!fs.existsSync(configPath())) fs.writeFileSync(configPath(), JSON.stringify({ openaiApiKey: "", openaiModel: "gpt-4o-mini" }, null, 2));
}

const SYSTEM = `You are BuildMaster AI, an expert construction project manager, quantity surveyor and planning engineer.
You answer questions about the user's construction projects using ONLY the JSON project snapshot provided.
Be concise and practical: use bullet points and tables, quote figures with units/currency, flag risks (delays, cost overruns,
low stock, unpaid balances, retention) and give concrete recommendations. If the data is insufficient, say what is missing.
Reply in the same language as the user's question (English, Kurdish Sorani or Arabic).`;

async function handleAi(request) {
  const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json" } });
  const cfg = readConfig();
  const key = process.env.OPENAI_API_KEY || cfg.openaiApiKey;
  if (!key) return json({ error: "not_configured" }, 503);
  let body;
  try { body = await request.json(); } catch { return json({ error: "bad_request" }, 400); }
  const messages = (body.messages || []).filter((m) => (m.role === "user" || m.role === "assistant") && typeof m.content === "string")
    .slice(-12).map((m) => ({ role: m.role, content: m.content.slice(0, 4000) }));
  if (!messages.length) return json({ error: "bad_request" }, 400);
  const r = await fetch("https://api.openai.com/v1/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${key}` },
    body: JSON.stringify({
      model: process.env.OPENAI_MODEL || cfg.openaiModel || "gpt-4o-mini", temperature: 0.2,
      messages: [{ role: "system", content: SYSTEM }, { role: "system", content: "Project snapshot (JSON):\n" + JSON.stringify(body.context || {}).slice(0, 60000) }, ...messages],
    }),
  }).catch((e) => ({ ok: false, status: 0, text: async () => String(e) }));
  if (!r.ok) return json({ error: `OpenAI error ${r.status}: ${(await r.text()).slice(0, 300)}` }, 502);
  const data = await r.json();
  return json({ reply: data.choices?.[0]?.message?.content ?? "" });
}

function registerProtocol() {
  protocol.handle(SCHEME, async (request) => {
    const url = new URL(request.url);
    if (url.pathname === "/api/ai" && request.method === "POST") return handleAi(request);
    const file = resolveFile(url.pathname) ?? resolveFile("/404.html");
    const data = await fs.promises.readFile(file);
    return new Response(data, { status: file.endsWith("404.html") && !url.pathname.startsWith("/404") ? 404 : 200, headers: { "Content-Type": MIME[path.extname(file)] ?? "application/octet-stream" } });
  });
}

function createWindow() {
  const win = new BrowserWindow({
    width: 1440, height: 900, minWidth: 360, minHeight: 600, show: false, backgroundColor: "#0f1d3a",
    title: "BuildMaster AI", icon: path.join(__dirname, "icon.png"),
    webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false },
  });
  win.once("ready-to-show", () => { win.maximize(); win.show(); });
  // external links open in the default browser; app pages stay in the window
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith(`${SCHEME}://`)) return { action: "allow" };
    if (/^https?:/.test(url)) shell.openExternal(url);
    return url.startsWith("data:") || url.startsWith("blob:") ? { action: "allow" } : { action: "deny" };
  });
  win.loadURL(`${SCHEME}://${HOST}/login/`);
}

const menu = () => Menu.buildFromTemplate([
  { label: "File", submenu: [
    { label: "AI settings (OpenAI key)…", click: () => { ensureConfigFile(); shell.openPath(configPath()); } },
    { label: "Open data folder", click: () => shell.openPath(app.getPath("userData")) },
    { type: "separator" }, { role: "quit" },
  ] },
  { label: "View", submenu: [{ role: "reload" }, { role: "forceReload" }, { role: "toggleDevTools" }, { type: "separator" }, { role: "resetZoom" }, { role: "zoomIn" }, { role: "zoomOut" }, { type: "separator" }, { role: "togglefullscreen" }] },
  { label: "Help", submenu: [{ label: "About BuildMaster AI", click: () => dialog.showMessageBox({ title: "BuildMaster AI", message: `BuildMaster AI ${app.getVersion()}`, detail: "Construction project management.\nData is stored locally on this computer (demo mode)." }) }] },
]);

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on("second-instance", () => { const w = BrowserWindow.getAllWindows()[0]; if (w) { if (w.isMinimized()) w.restore(); w.focus(); } });
  app.whenReady().then(() => { registerProtocol(); Menu.setApplicationMenu(menu()); createWindow(); });
  app.on("window-all-closed", () => app.quit());
}
