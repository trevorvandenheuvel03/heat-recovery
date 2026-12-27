"use strict";
const { app, BrowserWindow, ipcMain, dialog, Menu, shell, safeStorage, net } = require("electron");
const path = require("path");
const fs = require("fs");

const STATE = () => path.join(app.getPath("userData"), "window.json");
function loadBounds() { try { return JSON.parse(fs.readFileSync(STATE(), "utf8")); } catch (e) { return null; } }
function saveBounds(win) { try { const b = win.getNormalBounds(); fs.writeFileSync(STATE(), JSON.stringify({ ...b, max: win.isMaximized() })); } catch (e) { } }

let win = null;
function create() {
  const b = loadBounds() || { width: 1440, height: 900 };
  win = new BrowserWindow({
    width: b.width, height: b.height, x: b.x, y: b.y, minWidth: 380, minHeight: 560,
    title: "Heat Recovery", backgroundColor: "#dfe2e6", show: false, autoHideMenuBar: true,
    icon: path.join(__dirname, "build", "icon.png"),
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, nodeIntegration: false, sandbox: true, spellcheck: false },
  });
  if (b.max) win.maximize();
  win.once("ready-to-show", () => win.show());
  win.on("close", () => saveBounds(win));
  win.webContents.setWindowOpenHandler(({ url }) => { if (/^https:\/\//.test(url)) shell.openExternal(url); return { action: "deny" }; });
  win.webContents.on("will-navigate", (e, url) => { if (!url.startsWith("file://")) e.preventDefault(); });
  win.loadFile(path.join(__dirname, "app", "index.html"));
}

// ---- project files: open dialog, and a .hrproj file double-clicked in Explorer
const PROJ = /\.(hrproj|json)$/i;
const argFile = argv => (argv || []).slice(1).find(a => PROJ.test(a) && fs.existsSync(a)) || null;
let pending = argFile(process.argv);
function readProject(p) {
  try { const st = fs.statSync(p); if (st.size > 20e6) return { error: "That file is too large to be a project." }; return { name: path.basename(p), text: fs.readFileSync(p, "utf8"), path: p }; }
  catch (e) { return { error: "Could not read that file." }; }
}
ipcMain.handle("open-file", async () => {
  const r = await dialog.showOpenDialog(win, { properties: ["openFile"], defaultPath: app.getPath("documents"), filters: [{ name: "Heat Recovery project", extensions: ["hrproj", "json"] }, { name: "All files", extensions: ["*"] }] });
  if (r.canceled || !r.filePaths || !r.filePaths[0]) return null;
  return readProject(r.filePaths[0]);
});
ipcMain.handle("pending-file", () => { const p = pending; pending = null; return p ? readProject(p) : null; });
const send = (kind, payload) => { if (win && !win.isDestroyed()) win.webContents.send("app-menu", kind, payload); };

// remember the last folder used for saving, so exports do not always land in (OneDrive) Documents
const prefsPath = () => path.join(app.getPath("userData"), "prefs.json");
function lastDir() { try { const d = JSON.parse(fs.readFileSync(prefsPath(), "utf8")).lastDir; if (d && fs.existsSync(d)) return d; } catch (e) { } return app.getPath("documents"); }
function rememberDir(file) { try { fs.writeFileSync(prefsPath(), JSON.stringify({ lastDir: path.dirname(file) })); } catch (e) { } }

ipcMain.handle("print-pdf", async (_e, o) => {
  const safe = String((o && o.filename) || "Heat Recovery report.pdf").replace(/[\\/:*?"<>|]/g, "_").slice(0, 120);
  const r = await dialog.showSaveDialog(win, { defaultPath: path.join(lastDir(), safe), filters: [{ name: "PDF", extensions: ["pdf"] }] });
  if (r.canceled || !r.filePath) return { saved: false };
  rememberDir(r.filePath);
  const bg = win.getBackgroundColor(); let data;
  win.setBackgroundColor("#ffffff");   // the window colour is also the paper colour of the PDF
  try { data = await win.webContents.printToPDF({ pageSize: "Letter", printBackground: true, preferCSSPageSize: true }); }
  finally { win.setBackgroundColor(bg); }
  fs.writeFileSync(r.filePath, data);
  shell.openPath(r.filePath);
  return { saved: true, path: r.filePath };
});

ipcMain.handle("save-file", async (_e, { filename, data, encoding }) => {
  if (typeof filename !== "string" || typeof data !== "string") return { saved: false };
  const safe = filename.replace(/[\\/:*?"<>|]/g, "_").slice(0, 120);
  const ext = path.extname(safe).slice(1).toLowerCase();
  const r = await dialog.showSaveDialog(win, { defaultPath: path.join(lastDir(), safe), filters: ext ? [{ name: ext.toUpperCase(), extensions: [ext] }] : [] });
  if (r.canceled || !r.filePath) return { saved: false };
  rememberDir(r.filePath);
  fs.writeFileSync(r.filePath, encoding === "base64" ? Buffer.from(data, "base64") : data, encoding === "base64" ? undefined : "utf8");
  return { saved: true, path: r.filePath };
});


// ---- App help through the Anthropic API. The key never leaves the main process after it is saved.
const AIF = () => path.join(app.getPath("userData"), "ai.json");
const MODELS = ["claude-sonnet-5-6", "claude-haiku-5-5", "claude-opus-5-6"];
function readAi() {
  try {
    const j = JSON.parse(fs.readFileSync(AIF(), "utf8"));
    const key = j.enc && safeStorage.isEncryptionAvailable() ? safeStorage.decryptString(Buffer.from(j.enc, "base64")) : null;
    return { key, model: MODELS.includes(j.model) ? j.model : MODELS[0] };
  } catch (e) { return { key: null, model: MODELS[0] }; }
}
ipcMain.handle("ai-status", () => { const a = readAi(); return { hasKey: !!a.key, model: a.model }; });
ipcMain.handle("ai-set", (_e, o) => {
  const cur = readAi(), key = o && typeof o.key === "string" ? o.key.trim() : "", model = o && MODELS.includes(o.model) ? o.model : cur.model;
  if (!safeStorage.isEncryptionAvailable()) return { ok: false, error: "Windows could not encrypt the key on this account." };
  const use = key || cur.key;
  if (!use) return { ok: false, error: "Paste a key first." };
  if (use.length < 20 || /\s/.test(use)) return { ok: false, error: "That does not look like an API key." };
  fs.writeFileSync(AIF(), JSON.stringify({ enc: safeStorage.encryptString(use).toString("base64"), model }));
  return { ok: true };
});
ipcMain.handle("ai-clear", () => { try { fs.unlinkSync(AIF()); } catch (e) { } return { ok: true }; });
ipcMain.handle("ai-ask", async (_e, o) => {
  const a = readAi();
  if (!a.key) return { error: "no_key" };
  const system = String((o && o.system) || "").slice(0, 60000);
  const messages = (Array.isArray(o && o.messages) ? o.messages : []).slice(-12).map(m => ({ role: m && m.role === "assistant" ? "assistant" : "user", content: String((m && m.content) || "").slice(0, 8000) })).filter(m => m.content);
  if (!messages.length || messages[messages.length - 1].role !== "user") return { error: "Ask a question first." };
  try {
    const res = await net.fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: { "x-api-key": a.key, "anthropic-version": "2026-10-21", "content-type": "application/json" },
      body: JSON.stringify({ model: a.model, max_tokens: Math.min(8000, Math.max(200, Number(o && o.maxTokens) || 800)), system, messages }),
    });
    const j = await res.json().catch(() => ({}));
    if (!res.ok) return { error: (j && j.error && j.error.message) || `The API returned ${res.status}.` };
    const text = (j.content || []).filter(c => c.type === "text").map(c => c.text).join("\n").trim();
    return text ? { text } : { error: "The answer came back empty." };
  } catch (e) { return { error: "Could not reach the Anthropic API. Check the internet connection." }; }
});

const menu = Menu.buildFromTemplate([
  { label: "File", submenu: [
    { label: "New Project", accelerator: "CmdOrCtrl+N", click: () => send("new") },
    { label: "Open Project…", accelerator: "CmdOrCtrl+O", click: () => send("open") },
    { label: "Save Project…", accelerator: "CmdOrCtrl+S", click: () => send("save") },
    { label: "Save Report as PDF…", accelerator: "CmdOrCtrl+P", click: () => send("report") },
    { label: "Export Excel Model…", accelerator: "CmdOrCtrl+E", click: () => send("excel") },
    { type: "separator" }, { role: "quit", label: "Exit" }] },
  { label: "View", submenu: [{ role: "reload" }, { type: "separator" }, { role: "resetZoom" }, { role: "zoomIn" }, { role: "zoomOut" }, { type: "separator" }, { role: "togglefullscreen" }] },
  { label: "Help", submenu: [{ label: "About Heat Recovery", click: () => send("about") }] },
]);

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on("second-instance", (_e, argv) => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); const f = argFile(argv); if (f) send("file", readProject(f)); } });
  app.whenReady().then(() => { Menu.setApplicationMenu(menu); create(); });
  app.on("window-all-closed", () => app.quit());
}
