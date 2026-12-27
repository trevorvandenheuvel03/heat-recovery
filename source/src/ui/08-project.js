/* ---------------- Excel model export ---------------- */
function b64ToBytes(s) { const bin = atob(s), out = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i); return out; }
function bytesToB64(u8) { let s = ""; for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000)); return btoa(s); }
let xlBusy = false;
async function exportExcel() {
  if (!m || xlBusy) return;
  if (!window.XLExport || !window.JSZip || typeof XL_TEMPLATE !== "string" || XL_TEMPLATE.length < 100) { toast("The Excel model is not included in this build."); return; }
  if (blocked) { toast("Fix the broken design rule first; the Excel model uses the last case that ran."); }
  toast("Building the Excel model…");
  xlBusy = true;
  try {
    const data = XLExport.caseData(m, SF, OM, { selected: sel, appVersion: APP_VERSION, exported: (d => `${d.getDate()} ${["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][d.getMonth()]} ${d.getFullYear()} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`)(new Date()), sim: simDuty });
    const bytes = await XLExport.patchWorkbook(JSZip, b64ToBytes(XL_TEMPLATE), XL_MAP, data);
    const name = `Heat Recovery model - ${(projName || "case").replace(/[\\/:*?"<>|]/g, "_")} - ${new Date().toISOString().slice(0, 10)}.xlsm`;
    const r = await window.nativeApp.saveFile(name, bytesToB64(bytes), "base64");
    if (r && r.saved) toast(`Excel model ${APP_VERSION} saved to ${r.path}. Open it in Excel and click Enable Content for the buttons.`);
  } catch (e) { toast("The Excel model could not be built: " + (e && e.message ? e.message : e)); }
  finally { xlBusy = false; }
}

/* ---------------- File menu: projects, install, about ---------------- */
const PROJ_EXT = ".hrproj";
const toast = (text, action) => {
  const el = $("toast"), b = $("toast-b"); $("toast-t").textContent = text;
  b.hidden = !action; if (action) { b.textContent = action.label; b.onclick = () => { el.classList.remove("on"); action.run(); }; }
  el.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove("on"), action ? 12000 : 4000);
};
function projectData() {
  return { app: "Heat Recovery", kind: "project", version: 1, appVersion: APP_VERSION, savedAt: new Date().toISOString(), inputs: { ...inp }, selected: sel, cases: saved, pfd: { current: des, designs: savedDes }, sim: simDuty };
}
function cleanInputs(x) {
  const out = { ...SF.DEFAULTS };
  if (x && typeof x === "object") Object.keys(SF.DEFAULTS).forEach(k => { const v = x[k], d = SF.DEFAULTS[k]; if (typeof d === "number" && fin(v)) out[k] = v; else if (typeof d === "boolean" && typeof v === "boolean") out[k] = v; });
  return out;
}
function applyProject(p, fileName) {
  if (!p || p.app !== "Heat Recovery" || p.kind !== "project") {
    if (p && p.kind === "process-flow" && p.design && Array.isArray(p.design.blocks)) return "That is a flowsheet design file. Open it in the flowsheet designer, with Open design file.";
    return "That file is not a Heat Recovery project.";
  }
  inp = cleanInputs(p.inputs);
  saved = Array.isArray(p.cases) ? p.cases.filter(c => c && typeof c.name === "string").slice(-12).map(c => ({ name: c.name.slice(0, 60), inp: cleanInputs(c.inp) })) : [];
  const pf = p.pfd || {};
  des = pf.current && Array.isArray(pf.current.blocks) && Array.isArray(pf.current.edges) ? pf.current : { blocks: [], edges: [] };
  savedDes = Array.isArray(pf.designs) ? pf.designs.filter(d => d && typeof d.name === "string" && d.design && Array.isArray(d.design.blocks)).slice(-20) : [];
  sel = typeof p.selected === "string" ? p.selected : null;
  simDuty = {}; if (p.sim && typeof p.sim === "object") Object.keys(p.sim).forEach(k => { if (/^[HC]\d$/.test(k) && fin(p.sim[k])) simDuty[k] = p.sim[k]; }); saveSim();
  dsel = null; connectFrom = null; undoStack = [];
  saveCases(); savePfd(); save(); recompute(); drawDesigner(); drawProps();
  projName = String(fileName || "").replace(/\.(hrproj|json)$/i, "") || projName;
  return "";
}
let projName = "heat-recovery-project";
function saveProject() {
  const name = (projName || "heat-recovery-project").replace(/[^\w\- ]+/g, "").trim().replace(/\s+/g, "-") || "heat-recovery-project";
  const text = JSON.stringify(projectData(), null, 2);
  window.nativeApp.saveFile(name + PROJ_EXT, text, "utf8").then(r => { if (r && r.saved) { if (r.path && /[\\/]/.test(r.path)) projName = r.path.split(/[\\/]/).pop().replace(/\.(hrproj|json)$/i, ""); toast(`Project saved to ${r.path}.`); } }, () => toast("Saving failed."));
}
function openProject() {
  window.nativeApp.openFile().then(f => {
    openFromFile(f);
  }, () => toast("Could not open that file."));
}
function newProject() {
  inp = { ...SF.DEFAULTS }; sel = null; saved = []; des = { blocks: [], edges: [] }; savedDes = []; dsel = null; connectFrom = null; undoStack = []; desSeen = false;
  projName = "heat-recovery-project"; saveCases(); savePfd(); save(); recompute(); drawDesigner(); drawProps(); openDoc("flow"); toast("Started a new project.");
}
let installEvt = null;
const standaloneMode = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
const isIOS = () => /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
/* Menus. Each entry: [label, action, shortcut, checked]; "-" is a rule, a plain string a heading. */
const THEMEK = KEY + "-theme";
const setTheme = t => { if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme; try { if (t) localStorage.setItem(THEMEK, t); else localStorage.removeItem(THEMEK); } catch (e) { } if (m) render(); };
{ let t = null; try { t = localStorage.getItem(THEMEK); } catch (e) { } if (t === "dark" || t === "light") document.documentElement.dataset.theme = t; }
function menuItems(k) {
  const web = window.nativeApp.platform === "web", th = document.documentElement.dataset.theme || "", docs = ks => ks.map(d => [DOCS[d][0], "doc:" + d, "", vis(d)]);
  const file = [["New project", "new", "Ctrl+N"], ["Open project…", "open", "Ctrl+O"], ["Save project…", "save", "Ctrl+S"], "-", [window.nativeApp.printPdf ? "Save report as PDF…" : web ? "Print or save report…" : "Save report…", "report", "Ctrl+P"], ["Export Excel model…", "excel", "Ctrl+E"], web && installEvt && !standaloneMode() && "-", web && installEvt && !standaloneMode() && ["Install on this device", "install"], web && isIOS() && !standaloneMode() && /^https:$/.test(location.protocol) && { tip: "To install on iPhone or iPad: tap Share in Safari, then Add to Home Screen." }];
  const view = [["Model explorer", "pane:ex", "", ui.ex], ["Properties", "pane:pr", "", ui.pr], ["Messages", "pane:ms", "", ui.ms], ["Two documents side by side", "split", "", !!ui.split], "-", "Documents", ...docs(["sum", "flow", "model", "book", "heat", "targets", "net", "hx", "hyd", "oper", "exergy", "opts", "econ", "study", "check", "tie", "dwg", "basis"]), "-", ["Light", "theme:light", "", th === "light"], ["Dark", "theme:dark", "", th === "dark"], ["As the device", "theme:", "", !th]];
  const run = [["Solve again", "solve"], ["Sweep one input", "sweep"], ["Compare saved cases", "cases"], ["Compare with the Excel model", "doc:tie"], "-", "Cases", ...QUICK.map(([q, l]) => [l, "case:" + q, "", sameCase({ ...SF.DEFAULTS, ...PRESETS[q] }, inp)])];
  const tools = [["Flowsheet designer", "doc:des"], ["Edit a copy of this flowsheet", "tod"], ["Drawings", "doc:dwg"], ["Simulator cross-check", "doc:check"], "-", ["Turbine trip and operating range in 3D", "live"], ["Inside the exchangers", "inside"]];
  const help = [["Guide and questions", "help"], ["Nomenclature", "nomen"], ["About Heat Recovery", "about"]];
  return ({ file, view, run, tools, help, all: [...file, "-", "Documents", ...docs(["sum", "flow", "model", "book", "heat", "targets", "net", "hx", "hyd", "oper", "exergy", "opts", "econ", "study", "check", "tie", "dwg", "basis", "des"]), "-", ["Units: gas in MMscf/d", "units:mscf", "", !isBoe()], ["Units: gas in Mboe/d", "units:boe", "", isBoe()], "-", ["Light", "theme:light", "", th === "light"], ["Dark", "theme:dark", "", th === "dark"], "-", ...help] })[k].filter(Boolean);
}
let menuOn = null;
function openMenu(k) {
  const b = document.querySelector(`[data-menu="${k}"]`), e = $("filemenu"), touch = matchMedia("(pointer:coarse)").matches; menuOn = k; document.querySelectorAll("[data-menu]").forEach(x => x.setAttribute("aria-expanded", String(x === b)));
  e.innerHTML = menuItems(k).map(i => i === "-" ? "<hr>" : typeof i === "string" ? `<div class="fm-h">${i}</div>` : i.tip ? `<p class="fm-tip">${i.tip}</p>` : `<button type="button" role="menuitem" data-mi="${esc(i[1])}"${i[3] ? ' class="on"' : ""}>${esc(i[0])}${i[2] && !touch ? `<kbd>${i[2]}</kbd>` : ""}</button>`).join("");
  e.hidden = false; const r = b.getBoundingClientRect(); e.style.top = r.bottom + "px"; e.style.left = Math.max(4, Math.min(innerWidth - e.offsetWidth - 4, r.left)) + "px"; const f = e.querySelector("button"); if (f) f.focus({ preventScroll: true });
}
function closeMenu() { if (!menuOn) return; menuOn = null; $("filemenu").hidden = true; document.querySelectorAll("[data-menu]").forEach(x => x.setAttribute("aria-expanded", "false")); }
const askNew = () => { try { $("confirm").showModal(); } catch (e) { newProject(); } };
$("confirm").addEventListener("close", () => { if ($("confirm").returnValue === "yes") newProject(); $("confirm").returnValue = ""; });
function menuDo(a) {
  const i = a.indexOf(":"), k = i < 0 ? a : a.slice(0, i), v = i < 0 ? "" : a.slice(i + 1);
  if (k === "new") askNew(); else if (k === "open") openProject(); else if (k === "save") saveProject(); else if (k === "report") saveReport(); else if (k === "excel") exportExcel();
  else if (k === "about") { $("about-ver").textContent = `Version ${APP_VERSION}` + ({ web: standaloneMode() ? ", installed web app" : ", web", viewer: "" }[window.nativeApp.platform] ?? ", desktop"); try { $("about").showModal(); } catch (e) { $("about").setAttribute("open", ""); } }
  else if (k === "install" && installEvt) { installEvt.prompt(); installEvt.userChoice.then(c => { if (c && c.outcome === "accepted") toast("Installing Heat Recovery."); installEvt = null; }, () => { installEvt = null; }); }
  else if (k === "pane") pane(v); else if (k === "split") $("tab-split").click(); else if (k === "doc") openDoc(v); else if (k === "theme") setTheme(v); else if (k === "units") { inp.units = v; save(); recompute(); }
  else if (k === "solve") { recompute(); toast(`Solved in ${fx(solveMs, 0)} ms.`); } else if (k === "sweep") { ui.sview = "sweep"; $("study").innerHTML = ""; openDoc("study"); } else if (k === "cases") { ui.sview = "cases"; $("study").innerHTML = ""; openDoc("study"); } else if (k === "case") { inp = { ...SF.DEFAULTS, ...PRESETS[v], units: inp.units }; save(); recompute(); }
  else if (k === "tod") doAct("tod"); else if (k === "live") { modelView("live"); openDoc("model"); } else if (k === "inside") { modelView("hx"); openDoc("model"); } else if (k === "help") setHelp(true); else if (k === "nomen") openNomen("");
}
document.addEventListener("click", ev => {
  const t = ev.target, b = t.closest("[data-menu]"), i = t.closest("[data-mi]"), f = t.closest("[data-file]");
  if (b) { const k = b.dataset.menu; if (menuOn === k) closeMenu(); else openMenu(k); return; } if (i) { const a = i.dataset.mi; closeMenu(); menuDo(a); return; } if (f) { menuDo(f.dataset.file); return; }
  if (menuOn && !t.closest("#filemenu")) closeMenu(); if (t.closest("#tab-add")) { const e = $("filemenu"), r = $("tab-add").getBoundingClientRect(); menuOn = "add"; e.innerHTML = Object.entries(DOCS).filter(([k]) => !ui.docs.includes(k)).map(([k, d]) => `<button type="button" role="menuitem" data-mi="doc:${k}">${d[0]}</button>`).join("") || '<p class="fm-tip">Every document is open.</p>'; e.hidden = false; e.style.top = r.bottom + "px"; e.style.left = Math.max(4, Math.min(innerWidth - e.offsetWidth - 4, r.left)) + "px"; }
});
$("menubar").addEventListener("pointerover", ev => { const b = ev.target.closest("[data-menu]"); if (b && menuOn && menuOn !== b.dataset.menu && menuOn !== "all" && ev.pointerType === "mouse") openMenu(b.dataset.menu); });
document.addEventListener("keydown", ev => {
  if (menuOn) { const L = [...$("filemenu").querySelectorAll("button")], i = L.indexOf(document.activeElement), o = ["file", "view", "run", "tools", "help"], j = o.indexOf(menuOn); if (ev.key === "Escape") { const b = document.querySelector(`[data-menu="${menuOn}"]`); closeMenu(); if (b) b.focus(); return; } if (ev.key === "ArrowDown" || ev.key === "ArrowUp") { ev.preventDefault(); const n = L[(i + (ev.key === "ArrowDown" ? 1 : -1) + L.length) % L.length]; if (n) n.focus(); return; } if (j >= 0 && (ev.key === "ArrowRight" || ev.key === "ArrowLeft")) { ev.preventDefault(); openMenu(o[(j + (ev.key === "ArrowRight" ? 1 : 4)) % 5]); return; } }
  const mod = ev.ctrlKey || ev.metaKey; if (!mod || ev.altKey || window.nativeApp.onMenu) return;
  const k = { s: "save", o: "open", p: "report", e: "excel", n: "new" }[ev.key.toLowerCase()]; if (k && !ev.shiftKey) { ev.preventDefault(); menuDo(k); }
});
window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); installEvt = e; });
window.addEventListener("appinstalled", () => { installEvt = null; toast("Heat Recovery is installed. Open it from your home screen or apps list."); });
function openFromFile(f) { if (!f) return; if (f.error) { toast(f.error); return; } let p = null; try { p = JSON.parse(f.text); } catch (e) { } const err = p ? applyProject(p, f.name) : "That file is not a Heat Recovery project."; toast(err || `Opened ${f.name}.`); }
if (window.nativeApp && typeof window.nativeApp.onMenu === "function") window.nativeApp.onMenu((k, f) => { if (k === "file") openFromFile(f); else menuDo(k); });
if (window.nativeApp && typeof window.nativeApp.pendingFile === "function") window.nativeApp.pendingFile().then(openFromFile, () => { });
if ("serviceWorker" in navigator && /^https?:$/.test(location.protocol) && document.querySelector('link[rel="manifest"]') && window.nativeApp && window.nativeApp.platform === "web") {
  const hadController = !!navigator.serviceWorker.controller;
  navigator.serviceWorker.register("sw.js").then(reg => {
    const ask = w => { if (!w) return; w.addEventListener("statechange", () => { if (w.state === "installed" && navigator.serviceWorker.controller) toast("A new version of Heat Recovery is ready.", { label: "Update", run: () => w.postMessage("skip") }); }); };
    if (reg.waiting && navigator.serviceWorker.controller) toast("A new version of Heat Recovery is ready.", { label: "Update", run: () => reg.waiting.postMessage("skip") });
    reg.addEventListener("updatefound", () => ask(reg.installing));
  }, () => { });
  let reloaded = false; navigator.serviceWorker.addEventListener("controllerchange", () => { if (hadController && !reloaded) { reloaded = true; location.reload(); } });
}
