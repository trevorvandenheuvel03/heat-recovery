/* ---------------- in-app help: offline guide plus Ask (Claude) ---------------- */
const GUIDE = [
  ["Getting started", "Pick the case and the option in the toolbar: Today, S4, S1 or S2. Every document follows. Change the plant, prices and design settings under Inputs, on the right. Click any item in the explorer, on the flowsheet, in the 3D model or in a table, and its properties show on the right."],
  ["What the options are", "S4 trims the amine reboiler steam ratio with no new exchangers. S1 adds process-to-process exchangers. S2 also recovers turbine exhaust heat through a hot-oil loop and scores highest in the kick-off case. S3, power from exhaust heat, was screened out because it does not cut fired heat."],
  ["The workspace", "The explorer on the left lists the inputs, streams, equipment, piping lines and documents of the model. Documents open in tabs, and the button at the right end of the tabs shows two side by side. Messages, below, lists the last run, its warnings and every check; click a line to go to the item. The status bar shows whether the case solved, how well the heat balance closes and whether the app agrees with the Excel model. Panes can be dragged wider, or hidden under View."],
  ["Summary", "The four options side by side, where the process gets its heat, the cash flow, how much of each design limit the selected option uses, and how the result moves with prices and plant size. Click an option, a bar or a limit to select it; the links lead to the detail."],
  ["Flowsheet", "Numbered streams carry the numbers of drawing HR-PFD-01. Scroll to zoom, drag to pan and double-click an exchanger for its data sheet. Colour the lines by service or by temperature. A triangle marks an item that is near a limit or over it."],
  ["3D model", "Piping model shows the layout of the CAD package for S2: pick parts, isolate or hide them, cut a section, measure between two points, and colour the lines by service, temperature or loading. Equipment builds the inside of each exchanger from its mechanical design and can pull the bundle out. Plant tour walks the gas from the Montney wells to the customer, compares S2 with today, builds S2 item by item and plays the operating range and a turbine trip."],
  ["Workbook and case study", "Workbook holds every stream, exchanger, item and line as a table that sorts by any column and saves as CSV. Case study sweeps one input across a range for all options, or sets your saved cases side by side."],
  ["Why inputs get blocked", "Some combinations are not allowed to run: acid gas below 0.5 %, an exhaust stack limit below 120 °C, hot oil above 165 °C or an S4 cut above 25 %. The model also refuses any result that breaks the energy balance, crosses temperatures in an exchanger or beats the pinch target. Use Fix, or go back to the last working case."],
  ["Excel tie-out", "The Excel model has its own formulas. About 500 of its calculated cells were read for each of nine plants, and the app compares itself with them every time it starts. Export Excel model writes your case into the workbook, where the Checks tab compares the results again."],
  ["Report and files", "Report in the toolbar writes the case as a design report: flowsheet, stream table, targets, network, data sheets, line list, operability, economics, checks and sources. Tables save as CSV, exchanger drawings as DXF for AutoCAD, and File, Save project keeps your inputs, saved cases and designs in one file."],
  ["Tags", "E-01, E-02 and so on are heat recovery exchangers, F-01 the fired heat still needed and AC-01 the air coolers. H1 to H6 are hot streams and C1 to C5 cold streams. HO, AM, NG and EX lines carry hot oil, amine, gas and exhaust. Nomenclature lists every tag and term."],
  ["Hydraulics", "The oil loop is worked out for your case with the lengths and fittings of the 3D model: pressure around the loop, pump and loop curves, suction, valve authority, expansion tank, pipe expansion and reboiler circulation. Sizes as drawn keeps the pipe sizes of the drawings; Sized for this case picks them again."],
  ["Drawing your own flowsheet", "Open the flowsheet designer under Tools. Add units, drag them into place, press Connect and tap two units to join them. Feeds cannot receive streams, products cannot send them, and recovered heat must pass between two process units. View in 3D turns the drawing into a plant."],
  ["How far to trust the numbers", "This is a screening model. Stream data come from rules of thumb and exchanger costs from the Turton correlation with a Class 5 range of −30 % to +50 %. Use it to rank options, then confirm the chosen one with a process simulation."],
];
const SUGGEST = ["Why does the top option win?", "What does the pinch tell me here?", "Why won't my inputs run?", "How do I sweep an input?"];
let aiKind = null, sampleFn = null, askCtl = null, turns = [], aiStatus = null;
function appContext() {
  if (!m) return "{}";
  const st = { openDocument: DOCS[ui.cur][0], selectedItem: obj ? objKey(obj) : null, selectedOption: sel, inputs: inp, blockedBy: blocked ? blocked.list.map(r => r.label) : [],
    options: m.options.map(o => ({ id: o.id, name: o.id === "A" ? "Today, no change" : SF.OPTION_INFO[o.id].name, firedMW: +(o.qh / 1000).toFixed(2), airCoolingMW: +(o.qc / 1000).toFixed(2), capitalM: +(o.capex / 1e6).toFixed(2), npvM: +(o.econ.npv / 1e6).toFixed(2), irrPct: fin(o.econ.irr) ? +(o.econ.irr * 100).toFixed(1) : null, paybackYr: fin(o.econ.payback) ? +o.econ.payback.toFixed(2) : null, co2eAvoidedKtPerYr: +((o.econ.co2Year1 || 0) / 1000).toFixed(2), score: +o.score.toFixed(2), rank: o.rank })),
    targets: { minFiredProcessOnlyMW: +(m.targetsProc.qhMin / 1000).toFixed(2), minCoolingProcessOnlyMW: +(m.targetsProc.qcMin / 1000).toFixed(2), pinchHotC: m.targetsProc.pinchHot, pinchColdC: m.targetsProc.pinchCold, minFiredWithExhaustMW: +(m.targetsAll.qhMin / 1000).toFixed(2), exhaustAvailableMW: +(m.exhaustKw / 1000).toFixed(2) },
    rules: RULES.map(r => ({ rule: r.label, ok: r.test(inp) })), processFlowDesigner: { units: des.blocks.length, streams: des.edges.length, issues: designIssues() } };
  return JSON.stringify(st);
}
function instructions(withCtx) {
  return "You are the built-in help for Heat Recovery, a screening tool that Trevor van den Heuvel built for his CHE 482 capstone at the University of Waterloo. It models heat-integration retrofits (S4, S1, S2) for a representative sour-gas plant in Western Canada.\n" +
    "Answer questions about using the app and reading its results. Keep answers under 150 words, in plain text without headings; a short list is fine. Name the document or control to use: Summary, Flowsheet, 3D model, Workbook, Heat balance, Energy targets, Exchanger network, Exchanger design, Hydraulics, Operability, Exergy, Option comparison, Economics, Case study, Excel tie-out, Checks and validation, Drawings, Basis and sources, Flowsheet designer, the explorer, Inputs, Messages. Use only numbers given below and never invent results. If something is outside the app or the project, say so in one sentence.\n\nGUIDE\n" +
    GUIDE.map(g => g[0] + ": " + g[1]).join("\n") + "\nModel basis: 8,400 h/yr, fired heater efficiency 85 %, 0.051 t CO2e/GJ fuel, AECO gas price, Alberta TIER carbon path, after-tax unlevered cash flow with 23 % tax and 10-year depreciation, O&M 3 % of capital, minimum approach ΔTmin set in Inputs." +
    (withCtx ? "\n\nCURRENT STATE (JSON)\n" + appContext() : "");
}
function drawChat() {
  const out = $("ask-out");
  out.innerHTML = turns.map((t, i) => `<div class="msg ${t.role === "user" ? "q" : "a"}" data-turn="${i}"></div>`).join("");
  out.querySelectorAll("[data-turn]").forEach(el => { el.textContent = turns[Number(el.dataset.turn)].content; });
  out.scrollTop = out.scrollHeight;
}
async function renderAsk() {
  const note = $("ask-note"), setup = $("ask-setup"), box = $("ask-box");
  $("ask-sug").innerHTML = SUGGEST.map(q => `<button type="button" class="chip" data-sug="${esc(q)}">${esc(q)}</button>`).join("");
  if (aiKind === "native") {
    try { aiStatus = await window.nativeApp.ai.status(); } catch (e) { aiStatus = { hasKey: false }; }
    setup.hidden = !!aiStatus.hasKey; box.hidden = !aiStatus.hasKey;
    if (aiStatus.model) $("ai-model").value = aiStatus.model;
    $("ai-keynote").textContent = window.nativeApp.platform === "web" ? "The key is saved only in this app on this device." : "The key is encrypted by Windows and stays on this computer.";
    note.textContent = aiStatus.hasKey ? `Answers come from ${($("ai-model").selectedOptions[0] ? $("ai-model").selectedOptions[0].text : aiStatus.model).replace(/ \(.*\)$/, "")} through your API key.` : "";
    $("ai-change").hidden = !aiStatus.hasKey;
  } else if (aiKind === "sample") { setup.hidden = true; box.hidden = false; $("ai-change").hidden = true; note.textContent = "Answers come from Claude on your Claude account. Claude asks once before the first answer."; }
  else if (aiKind === "none") { setup.hidden = true; box.hidden = true; $("ai-change").hidden = true; note.textContent = "Ask needs the installed Windows app with an API key, or the web version opened in Claude. The guide works anywhere."; }
  else { setup.hidden = true; box.hidden = true; note.textContent = "Checking whether Ask is available…"; }
  if (typeof renderBuilder === "function") renderBuilder();
}
async function ask(q) {
  q = String(q || "").trim(); if (!q || askCtl) return;
  turns.push({ role: "user", content: q }); turns.push({ role: "assistant", content: "Thinking…" }); drawChat();
  $("ask-q").value = ""; $("ask-go").disabled = true; $("ask-stop").hidden = false;
  const withCtx = $("ask-ctx").checked, hist = turns.slice(0, -1).slice(-10), set = t => { turns[turns.length - 1].content = t; drawChat(); };
  askCtl = new AbortController();
  try {
    if (aiKind === "native") {
      const r = await window.nativeApp.ai.ask({ system: instructions(withCtx), messages: hist });
      if (askCtl.signal.aborted) set("Stopped.");
      else set(r && r.text ? r.text : r && r.error === "no_key" ? "Add your API key first." : "Ask failed: " + ((r && r.error) || "unknown error"));
    } else if (aiKind === "sample") {
      const r = await sampleFn([{ role: "user", content: instructions(withCtx) }, ...hist], { cache: false, signal: askCtl.signal, onText: ({ text }) => set(text) });
      set(r.text + (r.truncated ? "\n\n(Answer cut short. Ask for less at a time.)" : ""));
    }
  } catch (e) {
    const code = e && e.code;
    set(code === "cancelled" ? (e.text || "Stopped.") : code === "not_granted" || code === "sampling_disabled" ? "Ask is turned off for this view." : code === "rate_limited" ? "Too many questions at once. Try again shortly." : (e && e.text) || "Ask failed. Try again.");
    if (code === "not_granted" || code === "sampling_disabled") { aiKind = "none"; renderAsk(); }
  }
  askCtl = null; $("ask-go").disabled = false; $("ask-stop").hidden = true;
}
const NOMEN = /*NOMEN*/null;
function nomenSections() {
  const st = m ? m.streams.map(x => [x.id, nm(x.id), `${x.type === "hot" ? "Hot, cooled" : "Cold, heated"} from ${fx(x.ts, 0)} to ${fx(x.tt, 0)} °C, ${mw(duty(x))} MW.`]) : [];
  return [["Equipment tags", ["Tag", "Meaning", "What it is"], NOMEN.tags], ["Process streams", ["ID", "Stream", "Details"], st, NOMEN.streams_note],
    ["Options", ["Code", "Name", "What it does"], NOMEN.options], ["Process and design terms", ["Term", "Name", "Meaning"], NOMEN.terms], ["Economic terms", ["Term", "Name", "Meaning"], NOMEN.money]];
}
function nomenHtml(q) {
  q = String(q || "").trim().toLowerCase(); let n = 0;
  const out = nomenSections().map(([title, , rows, note]) => { const r = rows.filter(x => !q || x.join(" ").toLowerCase().includes(q)); n += r.length; if (!r.length) return "";
    return `<h4>${esc(title)}</h4>${note && !q ? `<p class="hint" style="margin:0 0 4px">${esc(note)}</p>` : ""}<table><tbody>${r.map(x => `<tr><td>${esc(x[0])}</td><td>${esc(x[1])}</td><td>${esc(x[2])}</td></tr>`).join("")}</tbody></table>`; }).join("");
  return n ? out : `<p class="none">Nothing matches "${esc(q)}".</p>`;
}
function openNomen(q) {
  closeMenu(); if ($("helpp").classList.contains("open")) setHelp(false);
  $("nomen-q").value = q || ""; $("nomen-body").innerHTML = nomenHtml(q);
  const d = $("nomen"); if (typeof d.showModal === "function") d.showModal(); else d.setAttribute("open", "");
}
$("nomen-q").addEventListener("input", () => { $("nomen-body").innerHTML = nomenHtml($("nomen-q").value); });
document.addEventListener("click", ev => { const b = ev.target.closest && ev.target.closest("[data-nomen]"); if (b) { ev.preventDefault(); openNomen(b.dataset.nomen || ""); } });
function setHelp(open) {
  $("helpp").classList.toggle("open", open); $("hscrim").classList.toggle("on", open);
  if (open) { closePanes(); $("hscrim").classList.add("on"); renderAsk(); }
}
$("guide").innerHTML = GUIDE.map((g, i) => `<details${i === 0 ? " open" : ""}><summary>${esc(g[0])}</summary><p>${esc(g[1])}</p></details>`).join("");
document.addEventListener("click", ev => {
  const t = ev.target;
  if (t.closest("#close-help") || t.closest("#hscrim")) { setHelp(false); return; }
  if (t.closest("#ask-go")) { ask($("ask-q").value); return; }
  if (t.closest("#ask-stop")) { if (askCtl) askCtl.abort(); return; }
  if (t.closest("#ask-clear")) { turns = []; drawChat(); return; }
  const sg = t.closest("[data-sug]"); if (sg) { ask(sg.dataset.sug); return; }
  if (t.closest("#ai-save")) { const key = $("ai-key").value.trim(); window.nativeApp.ai.set({ key, model: $("ai-model").value }).then(async r => { $("ai-key").value = ""; await renderAsk(); if (!(r && r.ok)) { $("ask-note").textContent = (r && r.error) || "Could not save the key."; $("ask-setup").hidden = false; } }); return; }
  if (t.closest("#ai-remove")) { window.nativeApp.ai.clear().then(() => renderAsk()); return; }
  if (t.closest("#ai-change")) { $("ask-setup").hidden = !$("ask-setup").hidden; return; }
});
document.addEventListener("keydown", ev => {
  if (ev.target && ev.target.id === "ask-q" && ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); ask($("ask-q").value); }
  if (ev.key === "Escape" && $("helpp").classList.contains("open")) setHelp(false);
});
if (window.nativeApp && window.nativeApp.ai) aiKind = "native";
else if (window.claude && typeof window.claude.use === "function") { try { window.claude.use("sample").then(fn => { sampleFn = fn; aiKind = typeof fn === "function" ? "sample" : "none"; renderAsk(); }, () => { aiKind = "none"; renderAsk(); }); } catch (e) { aiKind = "none"; } }
else aiKind = "none";

/* ---------------- Build with Claude: Claude drafts or changes a process flow design ---------------- */
const AI_SUGGEST = ["Add a hot-oil loop that also heats the glycol reboiler", "Sweet gas plant: inlet separator, TEG dehydration, two-stage compression", "Add an ORC power unit on the turbine exhaust (option S3)", "Show S2 with every exchanger as its own unit"];
let aiMode = "new", buildCtl = null;
function plantData() {
  const id = sel, o = opt(id);
  const ex = id === "A" || id === "S4" ? (id === "A" ? m.base : m.S4.base).matches.filter(x => x.q > 0).map((x, i) => ({ id: "X-0" + (i + 1), from: nm(x.hot), to: nm(x.cold), dutyMW: +(x.q / 1000).toFixed(2), status: "Existing" }))
    : o.n.exchangers.filter(x => x.type === "recovery").map(x => ({ id: x.id, from: nm(x.hot), to: nm(x.cold), dutyMW: +(x.duty / 1000).toFixed(2), status: o.status[x.id] || "" }));
  const streams = (id === "S4" ? m.S4.streams : m.streams).map(s => ({ id: s.id, name: nm(s.id), type: s.type, supplyC: +s.ts.toFixed(0), targetC: +s.tt.toFixed(0), dutyMW: +(duty(s) / 1000).toFixed(2) }));
  return JSON.stringify({ plant: { capacityMMscfd: inp.capacity, acidGasPct: inp.acidGasPct, winterInletHeater: !!inp.inletHeater, dTminC: inp.dTmin }, selectedOption: id === "A" ? "Today" : id + " " + info(id), firedHeatMW: +(o.qh / 1000).toFixed(2), airCoolingMW: +(o.qc / 1000).toFixed(2), recoveryExchangers: ex, streams });
}
function builderInstructions(withPlant, change) {
  return "You draw process flow diagrams for the PFD designer in Heat Recovery, a CHE 482 capstone app about heat integration in a Western Canadian sour-gas plant.\n" +
    "Reply with only one JSON object, no prose: {\"summary\": string of at most 40 words, \"blocks\": [...], \"edges\": [...]}.\n" +
    "Block: {\"id\": short unique string, \"type\": one of feed, product, compressor, turbine, column, exchanger, heater, reboiler, cooler, separator, pump, stack, note; \"label\": at most 28 characters; \"note\": optional, at most 3 short lines joined by \\n (duty, temperatures, equipment tag); \"x\": number; \"y\": number; \"w\": 150 to 200}.\n" +
    "Edge: {\"from\": block id, \"to\": block id, \"kind\": gas, liquid, heat, utility or fuel; \"label\": optional, at most 18 characters}. Use heat for recovered heat between two process units, fuel for fuel gas to a fired unit, utility for drives, exhaust and hot-oil supply.\n" +
    "Rules (the app drops any stream that breaks one): no stream into a feed; no stream out of a product; notes are never connected; no unit connects to itself; heat streams only join two process units (never a feed, product or stack); fuel only goes into a heater, reboiler or turbine; no two streams of the same kind between the same two units in the same direction.\n" +
    "Layout: canvas about 1400 by 800. Put the main gas path left to right on the top row (y about 40) with columns about 190 apart; put regeneration and utility units on rows at y about 290 and 500 under the unit they serve; keep blocks at least 30 px apart; feeds at the left, products at the right or under their unit. Use at most 30 blocks.\n" +
    "Use standard gas-processing names. Only use duties and temperatures from PLANT DATA, in MW with 2 decimals; if a number is not given, leave it out rather than inventing one." +
    (change ? "\nThis is a change to CURRENT DESIGN: return the complete updated design with every block and edge, keeping the ids of units you keep." : "\nThis is a new design: draw it from scratch.") +
    (withPlant && m ? "\n\nPLANT DATA (JSON)\n" + plantData() : "") +
    (change ? "\n\nCURRENT DESIGN (JSON)\n" + JSON.stringify({ blocks: des.blocks.map(b => ({ id: b.id, type: b.type, label: b.label, note: b.note || "", x: b.x, y: b.y, w: b.w })), edges: des.edges.map(e => ({ from: e.from, to: e.to, kind: e.kind, label: e.label || "" })) }) : "");
}
function parseJsonLoose(t) {
  if (t && typeof t === "object") return t;
  t = String(t || "");
  try { return JSON.parse(t); } catch (e) { }
  const f = t.match(/```(?:json)?\s*([\s\S]*?)```/); if (f) { try { return JSON.parse(f[1]); } catch (e) { } }
  const a = t.indexOf("{"), b = t.lastIndexOf("}"); if (a >= 0 && b > a) { try { return JSON.parse(t.slice(a, b + 1)); } catch (e) { } }
  return null;
}
function overlaps(a, b, pad) { const ga = geom(a), gb = geom(b); return ga.bx < gb.bx + gb.bw + pad && gb.bx < ga.bx + ga.bw + pad && ga.by < gb.by + gb.bh + pad && gb.by < ga.by + ga.bh + pad; }
function autoArrange(d) {
  const proc = d.edges.filter(e => e.kind === "gas" || e.kind === "liquid");
  const ids = d.blocks.map(b => b.id), rank = Object.fromEntries(ids.map(i => [i, 0])), state = {}, back = new Set();
  const visit = id => { state[id] = 1; proc.filter(e => e.from === id).forEach(e => { if (state[e.to] === 1) back.add(e); else if (!state[e.to]) visit(e.to); }); state[id] = 2; };
  d.blocks.filter(b => b.type === "feed").concat(d.blocks).forEach(b => { if (!state[b.id]) visit(b.id); });
  const fwd = proc.filter(e => !back.has(e));
  for (let k = 0; k < ids.length; k++) fwd.forEach(e => { if (rank[e.to] < rank[e.from] + 1) rank[e.to] = rank[e.from] + 1; });
  const cols = {}; d.blocks.forEach(b => { const r = b.type === "note" ? Math.max(0, ...Object.values(rank)) + 1 : rank[b.id]; (cols[r] = cols[r] || []).push(b); });
  // Each column starts clear of the text of the one before it.
  let edge = 20; Object.keys(cols).map(Number).sort((a, b) => a - b).forEach(r => {
    cols[r].forEach(b => { b.x = 0; b.y = 0; b.w = Math.min(b.w || 160, 170); }); const x = edge - Math.min(...cols[r].map(b => geom(b).bx)); let y = 40, right = 0;
    cols[r].forEach(b => { b.x = Math.round(x / 5) * 5; b.y = y; const g = geom(b); y += Math.max(CY, g.by + g.bh - b.y) + 40; right = Math.max(right, g.bx + g.bw); }); edge = right + 46;
  });
  return d;
}
function sanitizeDesign(raw) {
  if (!raw || !Array.isArray(raw.blocks) || !Array.isArray(raw.edges)) return null;
  const types = TYPES.map(t => t[0]), seen = new Set(), map = {};
  const blocks = raw.blocks.slice(0, 60).map((b, i) => {
    let id = String(b && b.id != null ? b.id : "u" + i).slice(0, 40) || "u" + i; while (seen.has(id)) id += "_"; seen.add(id); if (b && b.id != null) map[String(b.id)] = id;
    return { id, type: types.includes(b && b.type) ? b.type : "note", label: String((b && b.label) || "Unit").slice(0, 60), note: String((b && b.note) || "").replace(/\\n/g, "\n").slice(0, 300), x: Number(b && b.x), y: Number(b && b.y), w: Math.min(300, Math.max(110, Number(b && b.w) || 170)) };
  });
  const d = { blocks, edges: [] };
  let dropped = 0;
  raw.edges.slice(0, 150).forEach(e => {
    const from = map[String(e && e.from)], to = map[String(e && e.to)], kind = KINDS[e && e.kind] ? e.kind : "gas";
    if (!from || !to) { dropped++; return; }
    if (connRule(from, to, kind, null, d)) { dropped++; return; }
    d.edges.push({ id: uid("e"), from, to, kind, label: String((e && e.label) || "").slice(0, 40), off: 0 });
  });
  d.edges.forEach(e => { if (d.edges.some(f => f.from === e.to && f.to === e.from)) e.off = e.from < e.to ? -22 : 22; });
  const noPos = blocks.some(b => !fin(b.x) || !fin(b.y));
  let clash = 0; for (let i = 0; i < blocks.length && !noPos; i++) for (let j = i + 1; j < blocks.length; j++) if (overlaps(blocks[i], blocks[j], 8)) clash++;
  if (noPos || clash) autoArrange(d);
  d.blocks.forEach(b => { b.x = Math.max(0, Math.round(b.x / 5) * 5); b.y = Math.max(0, Math.round(b.y / 5) * 5); });
  return { d, dropped, arranged: noPos || clash > 0 };
}
async function aiNativeReady() { try { const s = await window.nativeApp.ai.status(); return !!s.hasKey; } catch (e) { return false; } }
async function renderBuilder() {
  const ok = aiKind === "sample" || (aiKind === "native" && await aiNativeReady());
  $("ai-build-box").hidden = !ok;
  $("ai-sug").innerHTML = AI_SUGGEST.map(q => `<button type="button" class="chip" data-aisug="${esc(q)}">${esc(q)}</button>`).join("");
  $("ai-off").textContent = ok ? "" : aiKind === "native" ? "Add your Anthropic API key under Help, AI settings, to let Claude build designs." : aiKind === null ? "Checking whether Claude is available…" : "Building with Claude needs the installed app with an API key, or the web version opened in Claude.";
  document.querySelectorAll("[data-aimode]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.aimode === aiMode)));
}
async function buildWithClaude(req) {
  req = String(req || "").trim(); if (!req || buildCtl) return;
  const msg = $("ai-msg"), change = aiMode === "change" && des.blocks.length > 0, withPlant = $("ai-plant").checked;
  if (aiMode === "change" && !des.blocks.length) { msg.textContent = "There is no design to change yet, so Claude will draw a new one."; }
  buildCtl = new AbortController(); $("ai-build").disabled = true; $("ai-stop").hidden = false; msg.textContent = "Claude is drawing the design…";
  let raw = null, err = "";
  try {
    if (aiKind === "native") {
      const r = await window.nativeApp.ai.ask({ system: builderInstructions(withPlant, change), messages: [{ role: "user", content: req }], maxTokens: 6000 });
      if (r && r.text) raw = parseJsonLoose(r.text); else err = r && r.error === "no_key" ? "Add your API key under Help first." : "Claude could not build it: " + ((r && r.error) || "unknown error");
      if (r && r.text && !raw) err = "Claude's answer was not a design. Try again or describe it differently.";
    } else if (aiKind === "sample") {
      raw = await sampleFn.json(builderInstructions(withPlant, change) + "\n\nREQUEST\n" + req, { signal: buildCtl.signal, cache: false });
    } else err = "Building with Claude is not available here.";
  } catch (e) {
    const code = e && e.code;
    err = code === "cancelled" ? "Stopped." : code === "invalid_json" ? "Claude's answer was not a design. Try again or describe it differently." : code === "not_granted" || code === "sampling_disabled" ? "Claude is turned off for this view." : code === "rate_limited" ? "Too many requests at once. Try again shortly." : "Claude could not build it. Try again.";
  }
  buildCtl = null; $("ai-build").disabled = false; $("ai-stop").hidden = true;
  if (!raw) { msg.textContent = err || "Claude could not build it. Try again."; return; }
  const s = sanitizeDesign(raw);
  if (!s || !s.d.blocks.length) { msg.textContent = "Claude's answer had no units in it. Try describing the plant in more detail."; return; }
  loadDesign(s.d, "");
  if ($("d-name").value.trim() === "" || aiMode === "new") $("d-name").value = req.slice(0, 40);
  msg.textContent = `${raw.summary ? String(raw.summary).slice(0, 300) + " " : ""}Claude drew ${s.d.blocks.length} units and ${s.d.edges.length} streams.${s.dropped ? ` ${s.dropped} stream${s.dropped > 1 ? "s" : ""} broke the connection rules and ${s.dropped > 1 ? "were" : "was"} left out.` : ""}${s.arranged ? " The layout was tidied so nothing overlaps." : ""} Undo brings back your previous design.`;
}
document.addEventListener("click", ev => {
  const t = ev.target;
  const md = t.closest("[data-aimode]"); if (md) { aiMode = md.dataset.aimode; renderBuilder(); return; }
  const sg = t.closest("[data-aisug]"); if (sg) { $("ai-req").value = sg.dataset.aisug; buildWithClaude(sg.dataset.aisug); return; }
  if (t.closest("#ai-build")) { buildWithClaude($("ai-req").value); return; }
  if (t.closest("#ai-stop")) { if (buildCtl) buildCtl.abort(); return; }
  if (t.closest("#d-arrange")) { if (!des.blocks.length) return; pushUndo(); autoArrange(des); dsel = null; changed(); drawProps(); $("d-msg").textContent = "Arranged by flow order. Undo restores your layout."; return; }
});
document.addEventListener("keydown", ev => { if (ev.target && ev.target.id === "ai-req" && ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); buildWithClaude($("ai-req").value); } });
renderBuilder();

