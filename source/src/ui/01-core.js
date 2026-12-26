const APP_VERSION = "%VERSION%";
const XL_TEMPLATE = "%XL_TEMPLATE%";
const XL_MAP = /*XL_MAP*/null;
/* ---------------- standalone bridge: saving, opening and Ask in a browser or installed web app ---------------- */
const pickFile = () => {
  return new Promise(res => {
    const i = document.createElement("input"); i.type = "file"; i.style.display = "none"; document.body.appendChild(i);
    const done = v => { i.remove(); res(v); };
    i.addEventListener("change", () => { const f = i.files && i.files[0]; if (!f) return done(null); if (f.size > 20e6) return done({ error: "That file is too large to be a project." }); f.text().then(text => done({ name: f.name, text }), () => done({ error: "Could not read that file." })); });
    i.addEventListener("cancel", () => done(null));
    i.click();
  });
};
if (!window.nativeApp && !(window.claude && typeof window.claude.use === "function")) window.nativeApp = (() => {
  const AIK = "uw-hr-ai", MODELS = ["claude-sonnet-5-6", "claude-haiku-5-5", "claude-opus-5-6"];
  const readAi = () => { try { const j = JSON.parse(localStorage.getItem(AIK) || "{}"); return { key: typeof j.key === "string" ? j.key : null, model: MODELS.includes(j.model) ? j.model : MODELS[0] }; } catch (e) { return { key: null, model: MODELS[0] }; } };
  const typeOf = n => /\.xlsm$/i.test(n) ? "application/vnd.ms-excel.sheet.macroEnabled.12" : /\.png$/i.test(n) ? "image/png" : /\.svg$/i.test(n) ? "image/svg+xml" : /\.csv$/i.test(n) ? "text/csv" : /\.dxf$/i.test(n) ? "image/vnd.dxf" : /\.zip$/i.test(n) ? "application/zip" : "application/json";
  return {
    platform: "web",
    async saveFile(filename, data, encoding) {
      const type = typeOf(filename);
      const blob = encoding === "base64" ? new Blob([Uint8Array.from(atob(data), c => c.charCodeAt(0))], { type }) : new Blob([data], { type });
      if (matchMedia("(pointer:coarse)").matches && navigator.canShare) {
        try { const f = new File([blob], filename, { type }); if (navigator.canShare({ files: [f] })) { await navigator.share({ files: [f], title: filename }); return { saved: true, path: "the place you picked" }; } }
        catch (e) { if (e && e.name === "AbortError") return { saved: false }; }
      }
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = filename; a.rel = "noopener"; document.body.appendChild(a); a.click();
      setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
      return { saved: true, path: "your Downloads folder" };
    },
    openFile: () => pickFile(),
    ai: {
      async status() { const a = readAi(); return { hasKey: !!a.key, model: a.model }; },
      async set(o) {
        const cur = readAi(), key = o && typeof o.key === "string" ? o.key.trim() : "", model = o && MODELS.includes(o.model) ? o.model : cur.model, use = key || cur.key;
        if (!use) return { ok: false, error: "Paste a key first." };
        if (use.length < 20 || /\s/.test(use)) return { ok: false, error: "That does not look like an API key." };
        try { localStorage.setItem(AIK, JSON.stringify({ key: use, model })); } catch (e) { return { ok: false, error: "This browser would not save the key." }; }
        return { ok: true };
      },
      async clear() { try { localStorage.removeItem(AIK); } catch (e) { } return { ok: true }; },
      async ask(o) {
        const a = readAi(); if (!a.key) return { error: "no_key" };
        const system = String((o && o.system) || "").slice(0, 60000);
        const messages = (Array.isArray(o && o.messages) ? o.messages : []).slice(-12).map(m => ({ role: m && m.role === "assistant" ? "assistant" : "user", content: String((m && m.content) || "").slice(0, 8000) })).filter(m => m.content);
        if (!messages.length || messages[messages.length - 1].role !== "user") return { error: "Ask a question first." };
        try {
          const res = await fetch("https://api.anthropic.com/v1/messages", { method: "POST", headers: { "x-api-key": a.key, "anthropic-version": "2026-10-21", "content-type": "application/json", "anthropic-dangerous-direct-browser-access": "true" }, body: JSON.stringify({ model: a.model, max_tokens: Math.min(8000, Math.max(200, Number(o && o.maxTokens) || 800)), system, messages }) });
          const j = await res.json().catch(() => ({}));
          if (!res.ok) return { error: (j && j.error && j.error.message) || `The API returned ${res.status}.` };
          const text = (j.content || []).filter(c => c.type === "text").map(c => c.text).join("\n").trim();
          return text ? { text } : { error: "The answer came back empty." };
        } catch (e) { return { error: "Could not reach the Anthropic API. Check the internet connection." }; }
      },
    },
  };
})();
/* Inside a page viewer that blocks printing and direct downloads, files go through its own save prompt. It takes a fixed list of file types: a project is saved as JSON there, and anything else is put in a zip. */
if (!window.nativeApp) window.nativeApp = {
  platform: "viewer",
  async saveFile(filename, data, encoding) {
    const dl = await window.claude.use("downloads"); if (!dl) throw new Error("saving is not available");
    let body = new Blob([encoding === "base64" ? Uint8Array.from(atob(data), c => c.charCodeAt(0)) : data]), where = "the place you picked";
    if (/\.hrproj$/i.test(filename)) filename = filename.replace(/hrproj$/i, "json");
    else if (!/\.(png|jpe?g|webp|mp4|webm|txt|json|csv|html|svg|pdf|zip)$/i.test(filename)) { const z = new JSZip(); z.file(filename, body); body = await z.generateAsync({ type: "blob", compression: "DEFLATE" }); filename = filename.replace(/\.\w+$/, "") + ".zip"; where += ", in a zip file"; }
    try { await dl.save({ filename, data: body }); return { saved: true, path: where }; } catch (e) { if (e && e.code === "declined") return { saved: false }; throw e; }
  },
  openFile: () => pickFile(),
};
const SF = window.SimpleFacility, E = window.CapstoneEngine;
const KEY = "uw-hr-app-v3";
const IDS = ["A", "S4", "S1", "S2"];
const SHORT = { A: ["Today", "no change"], S4: ["S4", "steam trim"], S1: ["S1", "process recovery"], S2: ["S2", "exhaust heat"] };
const PRESETS = { base: {}, low: { gasPrice: 1.5, carbonPct: 50 }, large: { capacity: 200 } };
const QUICK = [["base", "Kick-off"], ["low", "Low prices"], ["large", "Large plant"]];
const PRE = {
  plant: { base: ["Kick-off (100 MMscf/d, 2 %)", { capacity: 100, acidGasPct: 2, utilPct: 90, inletHeater: true }], small: ["Small sour (40 MMscf/d, 6 %)", { capacity: 40, acidGasPct: 6, utilPct: 85, inletHeater: true }], large: ["Large lean (250 MMscf/d, 0.5 %)", { capacity: 250, acidGasPct: 0.5, utilPct: 95, inletHeater: true }], summer: ["Kick-off, no winter heater", { capacity: 100, acidGasPct: 2, utilPct: 90, inletHeater: false }] },
  gas: { base: ["Kick-off: $2.73/GJ", { gasPrice: 2.73 }], low: ["Low: $1.50/GJ", { gasPrice: 1.5 }], mid: ["Mid: $3.50/GJ", { gasPrice: 3.5 }], high: ["High: $5.00/GJ", { gasPrice: 5 }] },
  carbon: { full: ["Full TIER path (100 %)", { carbonPct: 100 }], half: ["Credits at half price (50 %)", { carbonPct: 50 }], none: ["No carbon price (0 %)", { carbonPct: 0 }], high: ["Higher path (150 %)", { carbonPct: 150 }] },
};
let saved = [];
try { saved = JSON.parse(localStorage.getItem(KEY + "-cases") || "[]"); if (!Array.isArray(saved)) saved = []; } catch (e) { saved = []; }
const saveCases = () => { try { localStorage.setItem(KEY + "-cases", JSON.stringify(saved)); } catch (e) { } };
const NAMES = { H1: ["Inlet compressor discharge", "Inlet compressor"], H2: ["Sales compressor discharge", "Sales compressor"], H3: ["Lean amine", "Lean amine"], H4: ["Regenerator overhead", "Regen. overhead"], H5: ["Lean glycol (TEG)", "Lean glycol"], H6: ["Turbine exhaust", "Turbine exhaust"], C1: ["Rich amine preheat", "Rich amine"], C2: ["Amine reboiler", "Amine reboiler"], C3: ["Rich glycol preheat", "Rich glycol"], C4: ["Glycol reboiler", "Glycol reboiler"], C5: ["Inlet gas heater", "Inlet heater"], FUEL: ["Fired heaters (fuel gas)", "Fired heaters"], AIR: ["Air coolers", "Air coolers"], STACK: ["Exhaust stack", "Stack"] };
const BOE = 6;   // Mscf per barrel of oil equivalent (6:1 energy equivalence, NI 51-101)
const isBoe = () => inp.units === "boe";
const volFmt = mmscfd => isBoe() ? `${fx(mmscfd * 1000 / BOE / 1000, 1)} Mboe/d` : `${fx(mmscfd, 0)} MMscf/d`;
const volBoth = mmscfd => isBoe() ? `${volFmt(mmscfd)} (${fx(mmscfd, 0)} MMscf/d)` : `${volFmt(mmscfd)} (${fx(mmscfd * 1000 / BOE / 1000, 1)} Mboe/d)`;
const UNITS = { inletPct: v => fx(v, 0) + " % of hours", capacity: v => volFmt(v), acidGasPct: v => fx(v, 1) + " %", utilPct: v => fx(v, 0) + " %", dTmin: v => fx(v, 0) + " °C", gasPrice: v => "$" + fx(v, 2) + "/GJ", carbonPct: v => fx(v, 0) + " %", discountPct: v => fx(v, 1) + " %", stackT: v => fx(v, 0) + " °C", s4CutPct: v => fx(v, 0) + " %", capexFactor: v => Math.abs(v - 1) < 0.001 ? "base" : (v > 1 ? "+" : "−") + fx(Math.abs(v - 1) * 100, 0) + " %", life: v => fx(v, 0) + " yr", oilSupply: v => fx(v, 0) + " °C" };
const $ = id => document.getElementById(id);
const fin = v => typeof v === "number" && isFinite(v);
const fx = (v, d = 2) => fin(v) ? (Math.abs(v) < 0.5 * Math.pow(10, -d) ? 0 : v).toLocaleString("en-CA", { minimumFractionDigits: d, maximumFractionDigits: d }) : "–";
const mw = kw => fx(kw / 1000, 2);
const money = (v, d = 2) => fin(v) ? (v < 0 ? "−" : "") + "$" + fx(Math.abs(v) / 1e6, d) + "M" : "–";
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nm = (id, short) => (NAMES[id] || [id, id])[short ? 1 : 0];
const duty = s => s.cp * Math.abs(s.ts - s.tt);
const info = id => id === "A" ? "No change" : id === "S4" ? `Amine steam-ratio trim (${fx(inp.s4CutPct, 0)} %)` : SF.OPTION_INFO[id].name;
let inp = { ...SF.DEFAULTS }, sel = null, m = null, timer = null, cache = {}, obj = null;
// The workspace: documents that are open, the one in front, the one beside it, which panes show, and view settings.
const DOCKEYS = ["sum", "flow", "model", "book", "heat", "targets", "net", "hx", "hyd", "oper", "exergy", "opts", "econ", "study", "tie", "check", "dwg", "basis", "des"];
let ui = { docs: ["flow", "sum", "model", "book", "net", "econ"], cur: "flow", two: "book", split: false, ex: true, pr: true, ms: true, ptab: "obj", mview: "cad", fscol: "new", fsnum: true, book: "streams", psize: "drawn", open: {}, w: {} };
try { const s = JSON.parse(localStorage.getItem(KEY) || "{}"); Object.assign(inp, s.inp || {}); sel = s.sel || null; if (s.ui && Array.isArray(s.ui.docs)) { ui = Object.assign(ui, s.ui); ui.docs = ui.docs.filter(k => DOCKEYS.includes(k)); if (!ui.docs.length) ui.docs = ["flow"]; if (!ui.docs.includes(ui.cur)) ui.cur = ui.docs[0]; } } catch (e) { }
{ const h = (location.hash || "").slice(1); if (DOCKEYS.includes(h)) { ui.cur = h; if (!ui.docs.includes(h)) ui.docs.push(h); } }
const isPhone = () => matchMedia("(max-width:760px)").matches;
const vis = k => ui.cur === k || (ui.split && ui.two === k && !isPhone());
const save = () => { try { localStorage.setItem(KEY, JSON.stringify({ inp, sel, ui })); } catch (e) { } };
const opt = id => id === "A" ? m.A : m[id];
const focusId = () => sel === "A" ? m.recommended.id : sel;

function firedCost(kw) { const gj = kw * 8400 * 0.0036 / 0.85 * (inp.utilPct / 100); return { gj, fuel: gj * inp.gasPrice, carbon: gj * 0.051 * 100 * inp.carbonPct / 100, co2: gj * 0.051 }; }
