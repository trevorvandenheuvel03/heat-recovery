/* ---------------- workspace: explorer, documents, properties, messages, status bar, menus ---------------- */
const P_ = d => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`;
const ICO = { flow: "M3 8h5v8H3zM16 4h5v6h-5zM16 14h5v6h-5zM8 12h4M12 7v10M12 7h4M12 17h4", model: "M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5", book: "M4 5h16v14H4zM4 10h16M4 14.5h16M10 5v14", chart: "M4 4v16h16M7 15l4-5 3 3 5-7", net: "M3 7h18M3 17h18M9 7v10M15 7v10", hx: "M12 4a8 8 0 1 0 .01 0M4 12h4l2-3 3 6 2-3h5", hyd: "M4 18a8 8 0 1 1 16 0M12 18l4-6", opts: "M5 20V9M12 20V4M19 20v-7", tie: "M5 12l4 4L19 6", dwg: "M4 4h16v16H4zM13 15h7M13 15v5", eq: "M8 3h8v18H8zM8 8h8M8 12h8M8 16h8", stream: "M3 12h15M14 8l4 4-4 4", line: "M3 16h8V8h10", in: "M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M16 4v4M10 10v4M18 16v4", des: "M4 20l4-1L19 8l-3-3L5 16zM14 7l3 3" };
const DOCS = { sum: ["Summary", "opts"], flow: ["Flowsheet", "flow"], model: ["3D model", "model"], book: ["Workbook", "book"], heat: ["Heat balance", "chart"], targets: ["Energy targets", "chart"], net: ["Exchanger network", "net"], hx: ["Exchanger design", "hx"], hyd: ["Hydraulics", "hyd"], oper: ["Operability", "hyd"], exergy: ["Exergy", "chart"], opts: ["Option comparison", "opts"], econ: ["Economics", "chart"], study: ["Case study", "chart"], tie: ["Excel tie-out", "tie"], check: ["Checks and validation", "tie"], dwg: ["Drawings", "dwg"], basis: ["Basis and sources", "book"], des: ["Flowsheet designer", "des"] };
const DRAW = { sum: drawSummary, flow: drawFlow, model: () => drawModel(), book: drawBook, heat: drawHeat, targets: drawTargets, net: () => network(), hx: () => { network(); hxPick(); }, hyd: drawHyd, oper: () => { operate(); drawFlux(); drawTrip(); }, exergy: () => { pinchExtras(); drawExergy(); }, opts: drawOptions, econ: drawEcon, study: drawStudy, tie: () => { drawTie(); runTie(true); }, check: drawChecks, dwg: () => drawSheets(), basis: drawBasis, des: () => { drawDesigner(); drawProps(); } };

/* ---- documents ---- */
function tabs() {
  $("tabl").innerHTML = ui.docs.map(k => `<div class="dtab${ui.cur === k ? " on" : ui.split && ui.two === k ? " two" : ""}"><button type="button" role="tab" aria-selected="${ui.cur === k}" data-doc-tab="${k}">${DOCS[k][0]}</button><button type="button" class="x" data-doc-x="${k}" aria-label="Close ${DOCS[k][0]}">×</button></div>`).join("");
  $("tab-split").setAttribute("aria-pressed", String(!!ui.split)); const on = $("tabl").querySelector(".on"); if (on) on.scrollIntoView({ block: "nearest", inline: "nearest" });
}
function showDocs(redraw = true) {
  document.querySelectorAll(".doc").forEach(d => { d.classList.toggle("on", d.dataset.doc === ui.cur); d.classList.toggle("on2", ui.split && d.dataset.doc === ui.two && ui.two !== ui.cur); }); $("main").classList.toggle("split", !!ui.split && !isPhone());
  document.querySelectorAll(".doc.on,.doc.on2").forEach(d => d.classList.toggle("nar", d.clientWidth > 0 && d.clientWidth < 720)); tabs(); mobileNav();
  try { history.replaceState(null, "", "#" + ui.cur); } catch (e) { }
  if (m && redraw) drawDocs(); if (!vis("model")) p3Draw();
}
// While an input is refused, everything on screen still belongs to the last case that ran.
const shown = f => { if (!blocked) return f(); const mine = inp; inp = lastGood; try { return f(); } finally { inp = mine; } };
const drawDocs = () => shown(() => { const on = [ui.cur, ui.split && !isPhone() ? ui.two : ""].filter(Boolean); on.forEach(k => { try { DRAW[k](); } catch (e) { console.error(k, e); } }); });
function openDoc(k) {
  if (!DOCS[k]) return; if (!ui.docs.includes(k)) { const i = ui.docs.indexOf(ui.cur); ui.docs.splice(i + 1, 0, k); } if (ui.split && ui.two === k && ui.cur !== k) { save(); showDocs(); return; }
  ui.cur = k; save(); showDocs(); explorer(); closePanes();
}
function closeDoc(k) { const i = ui.docs.indexOf(k); if (i < 0) return; ui.docs.splice(i, 1); if (!ui.docs.length) ui.docs = ["flow"]; if (ui.cur === k) ui.cur = ui.docs[Math.max(0, i - 1)]; if (ui.two === k || ui.two === ui.cur) { ui.two = ui.docs.find(z => z !== ui.cur) || null; if (!ui.two) ui.split = false; } save(); showDocs(); explorer(); }
function openHx(id) { netSel = id; openDoc("hx"); }
function hxPick() { const u = allUnits(sel).filter(x => x.type === "recovery" || x.type === "coil"), s = $("hx-pick"); s.innerHTML = u.map(x => `<option value="${esc(x.id)}">${esc(x.id)}</option>`).join(""); s.value = netSel; $("hx-3d").hidden = !(sel === "S1" || sel === "S2"); }

/* ---- selection ---- */
function pick(o, from) {
  if (o && !objExists(o)) o = null; obj = o; if (o && o.k === "unit") { const u = unitOf(o.id); if (u) netSel = u.id; } if (o) { ui.ptab = "obj"; }
  props(); explorer(); if (vis("flow")) drawFlow(); if (vis("book")) drawBook(); if ((vis("net") || vis("hx")) && from !== "net") { network(); if (vis("hx")) hxPick(); } if (vis("model") && C3 && ui.mview === "cad") { paintCad(); cadTags(); } if (vis("hyd")) markRows();
  if (o && from === "tree") { if (vis("flow")) fsShow(o); if (vis("model") && ui.mview === "cad" && C3) cadFit(o); }
  if (o && isPhone() && from !== "keep") pane("pr", true); status();
}
const markRows = () => document.querySelectorAll("#hyd tr[data-obj]").forEach(r => r.classList.toggle("on", !!obj && r.dataset.obj === objKey(obj)));

/* ---- explorer ---- */
function explorer() {
  if (!m) return; const q = ($("ex-q").value || "").trim().toLowerCase(), F = findings(), bad = {}; F.forEach(f => { if (f[0] !== "ok" && f[4] && f[4].k && f[4].o === sel) bad[objKey(f[4])] = f[0] === "bad" ? "b" : bad[objKey(f[4])] || "w"; });
  const docI = (k, d) => ({ h: `<button type="button" class="ti${vis(k) ? " cur" : ""}" data-doc-open="${k}">${P_(ICO[DOCS[k][1]])}<span>${DOCS[k][0]}</span>${d ? `<i class="dot ${d}"></i>` : ""}</button>`, s: DOCS[k][0] }), ob = (o, tag, name, d) => { const key = objKey(o); return { h: `<button type="button" class="ti${sameObj(o, obj) ? " on" : ""}" data-obj="${esc(key)}" data-from="tree">${tag ? `<b class="tag">${esc(tag)}</b>` : ""}<span>${tag ? `<em>${esc(name)}</em>` : esc(name)}</span>${bad[key] ? `<i class="dot ${bad[key]}"></i>` : ""}</button>`, s: `${tag} ${name}` }; };
  const U = allUnits(sel), nw = plantItems(sel).filter(p => p.grp === "new"), old = plantItems(sel).filter(p => p.grp === "old"), P = sel === "S2" ? pipe() : null, svc = u => unitName(u).replace("Oil-heated amine", "Amine").replace(/ exchanger$/, "").replace("Air cooler", "Cooler");
  const isN = u => u.type === "coil" || (u.type === "recovery" && !isOld(u)), nBad = F.filter(f => f[0] === "bad").length, tie = tieSum();
  const inpB = (g, l) => ({ h: `<button type="button" class="ti" data-inp="${g}">${P_(ICO.in)}<span>${l}</span></button>`, s: l });
  const tree = [["case", "Case", [docI("sum"), inpB("plant", "Plant and gas"), inpB("price", "Prices and finance"), inpB("design", "Design settings"), docI("basis")]], ["docs", "Flowsheet and 3D", [docI("flow"), docI("model"), docI("dwg"), docI("des")]],
    ["str", "Streams", [["str1", "Numbered streams", streamList(sel).map(s => ob({ k: "st", id: s.no }, String(s.no), s.name))], ["str2", "Pinch streams", m.streams.map(s => ob({ k: "ps", id: s.id }, s.id, nm(s.id, true)))]]],
    ["eq", "Equipment", [["eq1", sel === "A" || sel === "S4" ? "Heat recovery" : "New equipment", [...U.filter(u => sel === "A" || sel === "S4" ? u.type === "recovery" : isN(u)).map(u => ob({ k: "unit", id: u.id }, u.id, svc(u))), ...nw.map(p => ob({ k: "eq", id: p.id }, p.id.replace("STACK-B", "").replace("STACK-M", ""), p.name))]], ["eq2", "Existing equipment", [...(sel === "A" || sel === "S4" ? [] : U.filter(u => u.type === "recovery" && isOld(u)).map(u => ob({ k: "unit", id: u.id }, u.id, svc(u)))), ...U.filter(u => u.type === "heater" || u.type === "cooler").map(u => ob({ k: "unit", id: u.id }, u.id, svc(u))), ...old.map(p => ob({ k: "eq", id: p.id }, "", p.name))]]]],
    P ? ["pipe", "Piping", [["pi1", "Hot oil", P.lines.filter(l => /^HO/.test(l.no)).map(l => ob({ k: "line", id: l.no }, l.no, `NPS ${l.nps}, ${l.service}`))], ["pi2", "Amine", P.lines.filter(l => /^AM/.test(l.no)).map(l => ob({ k: "line", id: l.no }, l.no, `NPS ${l.nps}, ${l.service}`))], ["pi3", "Gas", P.lines.filter(l => /^NG/.test(l.no)).map(l => ob({ k: "line", id: l.no }, l.no, `NPS ${l.nps}, ${l.service}`))]]] : null,
    ["an", "Analysis", [docI("book"), docI("heat"), docI("targets"), docI("net"), docI("hx"), docI("hyd", P && P.checks.some(c => !c.ok) ? "b" : ""), docI("oper"), docI("exergy")]], ["ev", "Evaluation", [docI("opts"), docI("econ"), docI("study")]], ["ch", "Checks", [docI("check", nBad ? "b" : "g"), docI("tie", tie.plants ? tie.bad ? "b" : "g" : "")]]].filter(Boolean);
  const dflt = { case: 1, docs: 1, eq: 1, eq1: 1, an: 1, ev: 1, ch: 1 }, open = k => q ? true : k in ui.open ? ui.open[k] : !!dflt[k];
  const items = a => a.filter(i => !q || i.s.toLowerCase().includes(q)).map(i => i.h).join(""), grp = ([k, l, a]) => { const inner = a.length && Array.isArray(a[0]) ? a.map(grp).join("") : items(a); return q && !inner ? "" : `<details data-tk="${k}"${open(k) ? " open" : ""}><summary>${l}</summary>${inner}</details>`; };
  const y = $("ex-t").scrollTop; $("ex-t").innerHTML = tree.map(grp).join("") || '<p class="po">Nothing found.</p>'; $("ex-t").scrollTop = y;
}
$("ex-t").addEventListener("toggle", ev => { const d = ev.target; if (d.dataset && d.dataset.tk && !$("ex-q").value) { ui.open[d.dataset.tk] = d.open; save(); } }, true);
$("ex-q").addEventListener("input", () => explorer());

/* ---- properties and inputs ---- */
function props() {
  document.querySelectorAll("[data-ptab]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.ptab === ui.ptab))); $("pr-obj").hidden = ui.ptab !== "obj"; $("pr-inp").hidden = ui.ptab !== "inp"; if (!m) return;
  if (obj && !objExists(obj)) obj = null; const p = obj ? objProps(obj) : caseProps();
  $("pr-obj").innerHTML = `<div class="po"><b>${esc(p.t)}</b>${p.s ? `<span>${esc(p.s)}</span>` : ""}<div class="row">${p.acts.filter(Boolean).join("")}</div></div>${p.h}`;
}
const INPUTS = [["plant", "Plant and gas", [["capacity", "Plant size", "MMscf/d", 5, 20, 300], ["acidGasPct", "Acid gas, H₂S + CO₂", "%", .5, 0, 8], ["utilPct", "Utilisation", "%", 5, 50, 100], ["inletHeater", "Winter inlet heater", "", "b"], ["inletPct", "Heating season", "% of hours", 1, 20, 100]], "plant"],
  ["price", "Prices and finance", [["gasPrice", "Gas price, AECO", "$/GJ", .05, 1, 6], ["carbonPct", "Carbon, share of TIER", "%", 10, 0, 150], ["discountPct", "Discount rate", "%", .5, 6, 15], ["life", "Project life", "yr", 1, 10, 30], ["capexFactor", "Capital, × estimate", "", .05, .5, 2]], "gas", "carbon"],
  ["design", "Design settings", [["dTmin", "ΔTmin", "°C", 1, 5, 30], ["stackT", "Exhaust stack limit", "°C", 5, 110, 200], ["oilSupply", "Hot-oil supply", "°C", 5, 140, 200], ["fouling", "Fouling allowance, TEMA", "", "b"], ["s4CutPct", "S4 steam cut", "%", 1, 5, 30]]]];
const TIPS = { inletPct: "58 % is October to April in the Montney.", stackT: "Lowest temperature the exhaust may be cooled to.", oilSupply: "Above 165 °C the reboiler passes its heat-flux limit.", capexFactor: "Class 5 range is 0.7 to 1.5.", acidGasPct: "At least 0.5 %, or the amine unit is not needed." };
function inputsPanel() {
  const bad = k => blocked && blocked.kind === "input" && blocked.list.some(r => r.keys.includes(k)), hit = set => Object.keys(set).find(k => Object.entries(set[k][1]).every(([a, b]) => typeof b === "number" ? Math.abs(inp[a] - b) < 1e-6 : inp[a] === b));
  $("pr-inp").innerHTML = `<table class="pg in"><colgroup><col class="a"><col></colgroup><tbody>${INPUTS.map(([g, t, rows, ...pre]) => `<tr class="g" id="ing-${g}"><th colspan="2">${t}</th></tr>${pre.map(p => { const h = hit(PRE[p]); return `<tr><th>${{ plant: "Typical plants", gas: "Gas scenario", carbon: "Carbon scenario" }[p]}</th><td><div><select data-pre="${p}" aria-label="Preset">${Object.entries(PRE[p]).map(([k, v]) => `<option value="${k}"${h === k ? " selected" : ""}>${esc(v[0])}</option>`).join("")}${h ? "" : '<option value="" selected disabled>Custom</option>'}</select></div></td></tr>`; }).join("")}${rows.map(([k, l, u, s, a, b]) => { const chg = typeof inp[k] === "number" ? Math.abs(inp[k] - SF.DEFAULTS[k]) > 1e-6 : inp[k] !== SF.DEFAULTS[k];
    return `<tr class="${chg ? "chg" : ""}${bad(k) ? " bad" : ""}"${TIPS[k] ? ` data-tip="${esc(TIPS[k])}"` : ""}><th><label for="in-${k}">${l}</label></th><td><div>${s === "b" ? `<input type="checkbox" id="in-${k}" data-k="${k}"${inp[k] ? " checked" : ""}>` : `<input type="number" inputmode="decimal" id="in-${k}" data-k="${k}" min="${a}" max="${b}" step="${s}" value="${+(+inp[k]).toFixed(3)}">`}<span class="u">${u}</span></div></td></tr>`; }).join("")}`).join("")}
    <tr class="g"><th colspan="2">Saved cases</th></tr>${saved.map((c, i) => `<tr><th><button type="button" class="linkbtn" data-case="${i}">${esc(c.name)}</button></th><td><div><button type="button" class="linkbtn" data-del="${i}" aria-label="Delete ${esc(c.name)}">Delete</button></div></td></tr>`).join("")}<tr><th colspan="2"><div class="row" style="flex-wrap:nowrap"><input type="text" class="fi" id="case-name" maxlength="40" placeholder="Name this case" aria-label="Case name"><button type="button" class="btn" id="save-case">Save</button></div></th></tr></tbody></table><div class="po"><div class="row"><button type="button" class="btn" data-preset="base">Reset to kick-off</button><button type="button" class="btn" data-act="doc:study">Sweep an input</button></div></div>`;
}
document.addEventListener("change", ev => {
  const e = ev.target.closest && ev.target.closest("[data-k]"); if (e) { const k = e.dataset.k; if (e.type === "checkbox") inp[k] = e.checked; else { const v = parseFloat(e.value); if (!fin(v)) { inputsPanel(); return; } inp[k] = Math.min(+e.max, Math.max(+e.min, v)); } save(); recompute(); return; }
  const p = ev.target.closest && ev.target.closest("select[data-pre]"); if (p && p.value) { Object.assign(inp, PRE[p.dataset.pre][p.value][1]); save(); recompute(); }
  if (ev.target.id === "tb-case") { const v = ev.target.value; if (v.startsWith("q:")) inp = { ...SF.DEFAULTS, ...PRESETS[v.slice(2)], units: inp.units }; else if (v.startsWith("s:")) { const c = saved[+v.slice(2)]; if (c) inp = { ...SF.DEFAULTS, ...c.inp, units: inp.units }; } else return; save(); recompute(); }
  if (ev.target.id === "tb-units") { inp.units = ev.target.value; save(); recompute(); } if (ev.target.id === "hx-pick") { netSel = ev.target.value; pick({ k: "unit", id: netSel }, "keep"); }
});

/* ---- toolbar, status, messages ---- */
function toolbar() {
  const best = m.recommended.id; $("seg").innerHTML = IDS.map(id => `<button type="button" data-sel="${id}" aria-pressed="${id === sel}" data-tip="${esc(id === "A" ? "Today's plant, no change" : info(id))}${id === best ? "\nHighest score in the decision matrix" : ""}">${SHORT[id][0]}<span> ${SHORT[id][1]}</span></button>`).join("");
  const q = QUICK.findIndex(([k]) => sameCase({ ...SF.DEFAULTS, ...PRESETS[k] }, inp)), s = saved.findIndex(c => sameCase(c.inp, inp)); $("tb-case").innerHTML = `${q < 0 && s < 0 ? '<option value="" selected>Unsaved case</option>' : ""}${QUICK.map(([k, l], i) => `<option value="q:${k}"${q === i ? " selected" : ""}>${l}</option>`).join("")}${saved.map((c, i) => `<option value="s:${i}"${q < 0 && s === i ? " selected" : ""}>${esc(c.name)}</option>`).join("")}`; $("tb-units").value = inp.units || "mscf";
  const o = opt(sel), e = o.econ, r = sel === "A" ? [["Fired heat", mw(o.qh) + " MW"], ["Air cooling", mw(o.qc) + " MW"], ["Fuel and carbon", (f => money(f.fuel + f.carbon) + "/yr")(firedCost(o.qh))]] : [["Fired heat", mw(o.qh) + " MW"], ["Cut", fx((1 - o.qh / m.base.qh) * 100, 0) + " %"], ["Capital", money(o.capex)], ["NPV", money(e.npv)], ["IRR", fin(e.irr) ? fx(e.irr * 100, 0) + " %" : "–"], ["Payback", fin(e.payback) ? fx(e.payback, 1) + " yr" : "none"], ["CO₂e", fx((e.co2Year1 || 0) / 1000, 1) + " kt/yr"]];
  $("tb-r").innerHTML = r.map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join(""); $("mb-proj").textContent = `${(projName || "").replace(/-/g, " ")}  /  ${caseName()}`;
}
let solveMs = 0;
function status() {
  if (!m) return; const F = findings(), bad = F.filter(f => f[0] === "bad").length, w = F.filter(f => f[0] === "warn").length, gap = Math.max(...IDS.map(i => { const d = sankeyData(i); return Math.abs(d.lt - d.rt); })), t = tieSum();
  $("sb").innerHTML = `<button type="button" data-act="ms">${statusIco(blocked ? "bad" : "ok")}${blocked ? "Not solved" : `Solved in ${fx(solveMs, 0)} ms`}</button><button type="button" data-act="doc:heat">Heat balance closes within ${fx(gap, 1)} kW</button><button type="button" data-act="doc:check">${statusIco(bad ? "bad" : "ok")}${bad ? `${bad} check${bad > 1 ? "s" : ""} not met` : "All checks pass"}${w ? `, ${w} warning${w > 1 ? "s" : ""}` : ""}</button>${tieReady() ? `<button type="button" data-act="doc:tie">${t.plants ? statusIco(t.bad ? "bad" : "ok") : ""}Excel tie-out: ${t.plants ? `${t.bad ? `${t.bad} different` : `${fx(t.n, 0)} values agree`}` : "waiting"}</button>` : ""}<span class="x"></span><span>${volFmt(inp.capacity)}, ${fx(inp.acidGasPct, 1)} % acid gas</span><span>ΔTmin ${fx(inp.dTmin, 0)} °C</span><span>Version ${APP_VERSION}</span>`;
}
let msF = "all", msLog = [];
function messages() {
  if (!m) return; const F = findings(), t = tieSum(), S2 = m.S2, P = pipe(), n = k => F.filter(f => f[0] === k).length, o = opt(sel), run = [
    ["ok", "Stream data", `${m.streams.length} streams from the plant basis, ${volFmt(inp.capacity)} at ${fx(inp.acidGasPct, 1)} % acid gas`, "", { go: "book:pinch" }], ["ok", "Targets", `Minimum fired heat ${mw(m.targetsProc.qhMin)} MW on process streams, ${mw(m.targetsAll.qhMin)} MW with the exhaust`, fin(m.targetsProc.pinchHot) ? `Pinch ${fx(m.targetsProc.pinchHot, 0)} / ${fx(m.targetsProc.pinchCold, 0)} °C` : "No pinch", { go: "targets" }],
    ["ok", "Network", `${sel === "A" ? "Today's plant" : sel}: ${netData(sel).units.filter(u => u.type === "recovery").length} recovery exchangers, fired heat ${mw(o.qh)} MW`, "", { go: "net" }], S2.loop ? ["ok", "Oil loop", `S2: ${fx(S2.loop.m3h, 0)} m³/h at ${fx(S2.loop.supply, 0)} / ${fx(S2.loop.ret, 0)} °C, exhaust to ${fx(S2.loop.exhaustOut, 0)} °C`, P ? `Loop ${fx(P.total, 0)} kPa` : "", { go: "hyd" }] : null,
    ["ok", "Economics", IDS.slice(1).map(i => `${i} ${money(opt(i).econ.npv)}`).join(", ") + " NPV", `${m.recommended.id === "A" ? "Today" : m.recommended.id} scores highest`, { go: "opts" }]].filter(Boolean);
  if (t.plants) run.push([t.bad ? "bad" : "ok", "Excel tie-out", `${fx(t.n, 0)} values on ${t.plants} plant${t.plants > 1 ? "s" : ""} against the workbook: ${t.bad ? `${t.bad} different` : "all agree"}`, t.bad ? "" : `largest difference ${t.worst < 1e-9 ? "0" : fx(t.worst * 100, 6)} %`, { go: "tie" }]);
  const list = msF === "warn" ? F.filter(f => f[0] !== "ok") : msF === "check" ? F : [...F.filter(f => f[0] !== "ok"), ...run]; msLog = list;
  $("ms-t").innerHTML = [["all", "Messages"], ["warn", `Warnings ${n("warn") + n("bad")}`], ["check", `Checks ${F.length}`]].map(([k, l]) => `<button type="button" data-ms="${k}" aria-pressed="${msF === k}">${l}</button>`).join("");
  $("ms-l").innerHTML = list.length ? list.map((f, i) => `<button type="button" class="lg ${f[0] === "warn" ? "w" : f[0] === "bad" ? "b" : ""}" data-msi="${i}">${statusIco(f[0])}<span class="s">${esc(f[4] && f[4].o && f[4].o !== sel ? `${f[4].o}, ${f[1]}` : f[1])}</span><span>${esc(f[2])}</span><span class="r">${esc(f[3] || "")}</span></button>`).join("") : '<p class="po" style="border:0">No warnings.</p>';
}
function goTo(g) { if (g.k) { if (g.o && sel !== g.o) { sel = g.o; save(); render(); } pick({ k: g.k, id: g.id }, "tree"); } else if (g.go) { const [d, s] = g.go.split(":"); if (s && d === "book") ui.book = s; openDoc(d); } }

/* ---- solve and draw ---- */
let blocked = null, lastGood = { ...SF.DEFAULTS };
function showBlock() {
  const el = $("block"); document.body.classList.toggle("blocked", !!blocked); el.hidden = !blocked; if (!blocked) { el.innerHTML = ""; return; }
  el.innerHTML = `<b>${blocked.kind === "input" ? "This case breaks a design rule, so it was not run." : "The model rejected this case, so it was not run."}</b> <span class="un">The results are those of the last case that ran.</span><ul>${blocked.list.map((r, i) => `<li><span>${esc(r.label)}${r.detail ? ` (${esc(r.detail)})` : ""}. ${esc(r.why || "Change the last input back.")}</span>${r.fix ? `<button type="button" class="btn" data-fixrule="${i}">Fix</button>` : ""}</li>`).join("")}</ul><button type="button" class="btn" id="go-back">Back to the last working case</button>`;
}
function recompute() {
  const bad = RULES.filter(r => !r.test(inp)), t0 = performance.now(); let mm = null, fails = [];
  if (!bad.length) { try { mm = SF.compute(inp); } catch (e) { mm = null; } fails = mm ? modelChecks(mm).filter(c => !c.pass) : [{ label: "The model could not solve these inputs", why: "Change the last input back." }]; }
  if (bad.length || fails.length) { blocked = bad.length ? { kind: "input", list: bad } : { kind: "model", list: fails }; if (!m) { try { m = SF.compute(lastGood); cache = {}; } catch (e) { m = null; } if (m && !IDS.includes(sel)) sel = m.recommended.id; } showBlock(); inputsPanel(); if (m) render(); return; }
  m = mm; solveMs = performance.now() - t0; cache = {}; blocked = null; lastGood = { ...inp }; if (!IDS.includes(sel)) sel = m.recommended.id; showBlock(); inputsPanel(); render();
}
function render() { if (!m) return; if (obj && !objExists(obj)) obj = null; shown(() => { toolbar(); explorer(); props(); messages(); status(); }); drawDocs(); }
const drawAll = () => drawDocs();
function show(k) { openDoc(k === "overview" || k === "pfd" ? "flow" : DOCS[k] ? k : "flow"); }

/* ---- panes ---- */
let paneAt = 0;
function pane(k, on) {
  if (isPhone()) { paneAt = performance.now(); document.body.classList.toggle("m-ex", k === "ex" && on); document.body.classList.toggle("m-pr", k === "pr" && on); mobileNav(); return; }
  ui[k] = on === undefined ? !ui[k] : on; panes(); save();
}
function closePanes() { document.body.classList.remove("m-ex", "m-pr"); mobileNav(); }
function panes() { ["ex", "pr", "ms"].forEach(k => document.body.classList.toggle("no-" + k, !ui[k])); const w = ui.w || {}, r = document.documentElement.style; [["ex", "--ex-w"], ["pr", "--pr-w"], ["ms", "--ms-h"]].forEach(([k, v]) => { if (w[k] && !isPhone()) r.setProperty(v, w[k] + "px"); else r.removeProperty(v); }); }
[["ex", "gripx"], ["pr", "gripx"], ["ms", "gripy"]].forEach(([k, c]) => { const g = document.createElement("div"); g.className = c; $(k).appendChild(g); let a = null; g.addEventListener("pointerdown", ev => { a = [ev.clientX, ev.clientY, $(k).offsetWidth, $(k).offsetHeight]; g.setPointerCapture(ev.pointerId); ev.preventDefault(); }); g.addEventListener("pointermove", ev => { if (!a) return; ui.w = ui.w || {}; ui.w[k] = Math.round(k === "ex" ? Math.min(460, Math.max(150, a[2] + ev.clientX - a[0])) : k === "pr" ? Math.min(560, Math.max(220, a[2] - ev.clientX + a[0])) : Math.min(520, Math.max(64, a[3] - ev.clientY + a[1]))); panes(); }); const up = () => { if (a) { a = null; save(); } }; g.addEventListener("pointerup", up); g.addEventListener("pointercancel", up); g.addEventListener("dblclick", () => { if (ui.w) delete ui.w[k]; panes(); save(); }); });
function mobileNav() {
  const b = document.body.classList, a = b.contains("m-ex") ? "ex" : b.contains("m-pr") && ui.ptab === "inp" ? "inp" : ui.cur, N = [["ex", "Model", "M4 5h7M4 12h7M4 19h7M15 5h5M15 12h5M15 19h5"], ["flow", "Flowsheet", ICO.flow], ["model", "3D", ICO.model], ["sum", "Summary", ICO.opts], ["inp", "Inputs", ICO.in]];
  $("mn").innerHTML = N.map(([k, l, d]) => `<button type="button" data-mn="${k}"${a === k ? ' aria-current="page"' : ""}>${P_(d)}${l}</button>`).join("");
}
$("hscrim").addEventListener("click", () => { if (performance.now() - paneAt > 400) closePanes(); });   // the tap that opened the sheet also lands here

/* ---- actions ---- */
function doAct(a) {
  const i = a.indexOf(":"), k = i < 0 ? a : a.slice(0, i), v = i < 0 ? "" : a.slice(i + 1);
  if (k === "doc") openDoc(v); else if (k === "book") { ui.book = v; openDoc("book"); } else if (k === "hx") openHx(v); else if (k === "net") { netSel = v; netTop = "grid"; openDoc("net"); } else if (k === "3d") { const o = parseObj(v); show3d(o); props(); } else if (k === "flow") { const o = parseObj(v); openDoc("flow"); drawFlow(); fsShow(o); } else if (k === "ms") pane("ms");
  else if (k === "tod") { loadDesign(plantDesign(sel), `Copied ${sel === "A" ? "today's plant" : sel}. Undo brings back the previous design.`); openDoc("des"); }
  else if (k === "fssvg") { const css = getComputedStyle(document.documentElement), s = flowsheetSvg(sel, { sel: null }).replace("<svg ", `<svg xmlns="http://www.w3.org/2000/svg" width="${fsW(sel)}" height="${FS.H}" `).replace(/(<svg[^>]*>)/, `$1<style>text{font-family:Barlow,Arial,sans-serif;fill:#14171a}.e{fill:#fff;stroke:#14171a;stroke-width:1.7;stroke-linejoin:round}.old .e{stroke:#8b939b;stroke-width:1.1}.e.d{fill:none!important;stroke-width:1}.old text{fill:#626b74}.ln{fill:none}.hit{display:none}.no{fill:#fff;stroke:#14171a;stroke-width:1.1}.cal rect{fill:#fff;stroke:#a7aeb6;stroke-width:.8}.tb-l{stroke:#d5d9de;stroke-width:.8}.m{fill:#5a626b}</style><rect width="${fsW(sel)}" height="${FS.H}" fill="#fff"/>`).replace(/var\((--[\w-]+)\)/g, (_, n) => css.getPropertyValue(n).trim()); saveOut(`flowsheet-${sel}.svg`, s, null); }
  else if (k === "inputs") { ui.ptab = "inp"; props(); pane("pr", true); }
}
document.addEventListener("click", ev => {
  const t = ev.target, g = s => t.closest(s); let e;
  if ((e = g("[data-act]"))) { doAct(e.dataset.act); return; } if ((e = g("[data-doc-open]"))) { openDoc(e.dataset.docOpen); return; } if ((e = g("[data-doc-x]"))) { closeDoc(e.dataset.docX); return; } if ((e = g("[data-doc-tab]"))) { openDoc(e.dataset.docTab); return; }
  if ((e = g("[data-obj]")) && !$("fs").contains(e)) { pick(parseObj(e.dataset.obj), e.dataset.from || "table"); return; }
  if ((e = g("[data-sel]"))) { sel = e.dataset.sel; save(); render(); return; } if ((e = g("[data-ptab]"))) { ui.ptab = e.dataset.ptab; save(); props(); mobileNav(); return; } if ((e = g("[data-pane]"))) { if (isPhone()) closePanes(); else pane(e.dataset.pane, false); return; }
  if ((e = g("[data-inp]"))) { ui.ptab = "inp"; props(); pane("pr", true); const r = $("ing-" + e.dataset.inp); if (r) r.scrollIntoView({ block: "start" }); return; } if ((e = g("[data-ms]"))) { msF = e.dataset.ms; messages(); return; } if ((e = g("[data-msi]"))) { goTo(msLog[+e.dataset.msi][4] || {}); return; }
  if ((e = g("[data-mn]"))) { const k = e.dataset.mn; if (k === "ex") pane("ex", !document.body.classList.contains("m-ex")); else if (k === "inp") { const on = document.body.classList.contains("m-pr") && ui.ptab === "inp"; ui.ptab = "inp"; props(); pane("pr", !on); } else { closePanes(); openDoc(k); } return; }
  if ((e = g("[data-fscol]"))) { ui.fscol = e.dataset.fscol; save(); drawFlow(); return; } if (g("[data-fsnum]")) { ui.fsnum = !ui.fsnum; save(); drawFlow(); return; } if (g("#hx-3d")) { HX.id = netSel; HX.pull = 0; modelView("hx"); openDoc("model"); return; }
  if (g("#tab-split")) { ui.split = !ui.split; if (ui.split && (!ui.two || ui.two === ui.cur || !ui.docs.includes(ui.two))) { ui.two = ui.docs.find(k => k !== ui.cur) || "book"; if (!ui.docs.includes(ui.two)) ui.docs.push(ui.two); } save(); showDocs(); return; }
  if ((e = g("[data-preset]"))) { inp = { ...SF.DEFAULTS, ...PRESETS[e.dataset.preset], units: inp.units }; save(); recompute(); return; } if ((e = g("[data-fixrule]")) && blocked) { const r = blocked.list[+e.dataset.fixrule]; if (r && r.fix) { Object.assign(inp, typeof r.fix === "function" ? r.fix(inp) : r.fix); save(); recompute(); } return; } if (g("#go-back")) { inp = { ...lastGood }; save(); recompute(); return; }
  if ((e = g("[data-case]"))) { const c = saved[+e.dataset.case]; if (c) { inp = { ...SF.DEFAULTS, ...c.inp, units: inp.units }; save(); recompute(); } return; } if ((e = g("[data-del]"))) { saved.splice(+e.dataset.del, 1); saveCases(); inputsPanel(); toolbar(); return; }
  if (g("#save-case")) { if (blocked) { toast("Fix the broken design rule first."); return; } const v = ($("case-name").value || "").trim() || `Case ${saved.length + 1}`; saved = saved.filter(c => c.name !== v); saved.push({ name: v, inp: { ...inp } }); if (saved.length > 12) saved.shift(); saveCases(); inputsPanel(); toolbar(); messages(); if (vis("study")) drawStudy(); toast(`Saved ${v}.`); return; }
  if ((e = g("[data-export]"))) exportFile(e.dataset.export);
});
document.addEventListener("keydown", ev => {
  const t = ev.target; if (t.id === "case-name" && ev.key === "Enter") { $("save-case").click(); return; } if ((ev.key === "Enter" || ev.key === " ") && t.matches && t.matches("tr[data-obj],tr[data-sel]")) { ev.preventDefault(); t.click(); return; }
  if (ev.key === "Escape") { if (document.body.classList.contains("m-ex") || document.body.classList.contains("m-pr")) { closePanes(); return; } if (V && V.meas) { clearMeas(false); cadBar(); return; } if (obj && !/INPUT|SELECT|TEXTAREA/.test(t.tagName)) pick(null, "keep"); }
  if (/INPUT|SELECT|TEXTAREA/.test(t.tagName) || ev.altKey) return; const mod = ev.ctrlKey || ev.metaKey; if (mod && ev.key >= "1" && ev.key <= "9" && ui.docs[+ev.key - 1]) { ev.preventDefault(); openDoc(ui.docs[+ev.key - 1]); } if (mod && ev.key.toLowerCase() === "f") { ev.preventDefault(); if (!ui.ex) pane("ex", true); $("ex-q").focus(); $("ex-q").select(); }
});

/* ---- start ---- */
let rsT = null; const ro = new ResizeObserver(() => { clearTimeout(rsT); rsT = setTimeout(() => { panes(); document.querySelectorAll(".doc.on,.doc.on2").forEach(d => d.classList.toggle("nar", d.clientWidth > 0 && d.clientWidth < 720)); if (m) { ["sum", "flow", "net", "hx", "heat", "targets", "hyd", "oper", "exergy", "econ", "dwg", "study"].filter(vis).forEach(k => { if (k === "dwg") sheetFit(); else if (k === "study") sweepOut(); else if (k === "hyd") drawHydCharts(); else DRAW[k](); }); } }, 60); }); ro.observe($("main"));
panes(); recompute(); showDocs(false); drawDocs(); props(); mobileNav();
try { document.fonts && document.fonts.ready.then(() => { if (m) drawDocs(); }); } catch (e) { }
setTimeout(() => runTie(!isPhone()), 900);
