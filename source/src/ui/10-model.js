/* ---------------- the model as objects: numbered streams, equipment, piping lines and their properties ---------------- */
const LAYOUT = /*LAYOUT*/null;
const SVCS = { gas: ["Process gas", "--sv-gas"], exh: ["Turbine exhaust", "--sv-exh"], oil: ["Hot-oil supply", "--sv-oil"], ret: ["Hot-oil return", "--sv-ret"], am: ["Amine", "--sv-am"], gly: ["Glycol", "--sv-gly"], acid: ["Acid gas", "--sv-acid"], n2: ["Nitrogen", "--sv-n2"] };
let pipeCache = null;
// Live hydraulics of the S2 loop. Pipe sizes are those on the drawings, or sized again for this case.
function pipe(sizes) {
  if (!m || !window.PipingModel || !LAYOUT || !OM) return null;
  const z = sizes || ui.psize || "drawn", key = z + JSON.stringify(inp);
  if (!pipeCache || pipeCache.m !== m) pipeCache = { m, r: {} };
  if (!(key in pipeCache.r)) { try { pipeCache.r[key] = PipingModel.run(m, OM, CadModel, LAYOUT, opData(), { sizes: z }); } catch (e) { pipeCache.r[key] = null; } }
  const r = pipeCache.r[key]; return r && r.on ? r : null;
}
const atKickoff = () => Object.keys(SF.DEFAULTS).filter(k => !["units", "gasPrice", "carbonPct", "discountPct", "utilPct", "capexFactor", "life", "s4CutPct", "inletPct"].includes(k)).every(k => inp[k] === SF.DEFAULTS[k]);
const gasRho = (p, t) => (p + 101.3) * OM.PROPS.gas.mw / (OM.PROPS.gas.z * 8.314 * (t + 273.15)), exhRho = t => 101300 * 0.95 / (287 * (t + 273.15));

// Numbered streams. 1 to 14 carry the numbers of drawing HR-PFD-01; 15 and up are the rest of the plant.
let strCache = {};
function streamList(id) {
  if (strCache.m !== m) strCache = { m }; if (strCache[id]) return strCache[id];
  const by = Object.fromEntries(m.streams.map(s => [s.id, s])), nd = netData(id), out = [], P = OM.PRESSURE, s2 = id === "S2" && m.S2.loop, L = s2 ? m.S2.loop : null, pp = s2 ? pipe("drawn") : null;
  const flow = (sid, cp) => by[sid] ? by[sid].cp / cp : null, after = sid => { const u = nd.units.filter(x => x.type === "recovery" && (x.hot === sid || x.cold === sid) && !(x.viaLoop && x.hot === sid)); if (!u.length) return null; const z = u[u.length - 1]; return { u: z, t: z.hot === sid ? (fin(z.hx) ? z.hx : z.ho) : z.co }; };
  const add = (no, name, svc, sid, m_, T, p, rho, o) => { if (fin(T)) out.push(Object.assign({ no, name, svc, sid, m: m_, T, P: p, rho, vol: fin(m_) && rho ? m_ / rho * 3600 : null, phase: svc === "gas" || svc === "exh" || svc === "acid" ? "Gas" : "Liquid" }, o || {})); };
  const cpG = OM.PROPS.gas.cp, cpA = OM.PROPS.amine.cp, cpT = OM.PROPS.glycol.cp, dps = (u, side) => u && u.dz && u.dz.rate ? (u.dz.rate.tubeFluid === side ? u.dz.rate.t.dp : u.dz.rate.s.dp) || 0 : 0;
  const c5 = after("C5"), h1 = after("H1"), h2 = after("H2"), mg = flow("H1", cpG), mg5 = by.C5 ? flow("C5", cpG) : mg, ln = no => s2 ? no : "";
  if (by.C5) {
    const p2 = P.C5 - (c5 ? dps(c5.u, "cold") : 0);
    add(1, c5 ? `Raw gas to ${c5.u.id}` : "Raw gas to the inlet gas heater", "gas", "C5", mg5, by.C5.ts, P.C5, gasRho(P.C5, by.C5.ts), { line: ln("NG-101") });
    add(2, c5 ? `Raw gas from ${c5.u.id}` : "Raw gas to the inlet compressor", "gas", "C5", mg5, by.C5.tt, c5 ? p2 : P.C5, gasRho(c5 ? p2 : P.C5, by.C5.tt), { line: ln("NG-102") });
  }
  add(3, "Inlet compressor discharge", "gas", "H1", mg, by.H1.ts, P.H1, gasRho(P.H1, by.H1.ts), { line: h1 ? ln("NG-103") : "" });
  if (h1) { const p = P.H1 - dps(h1.u, "hot"); add(4, `Gas from ${h1.u.id} to AC-01`, "gas", "H1", mg, h1.t, p, gasRho(p, h1.t), { line: ln("NG-104") }); }
  const me = m.derived.exhaustKgS, te = by.H6 ? by.H6.ts : m.basis.exhaustT;
  const D = pp && pp.duct, back = D ? (D.net + (m.S2.coil ? m.S2.coil.dpCoil * 1000 : 0)) / 1000 : null;
  add(5, "Exhaust, inlet compressor turbine", "exh", "H6", me / 2 * (1 - 1e-12), te, back, exhRho(te), { line: ln("EX-101") });
  add(6, "Exhaust, sales compressor turbine", "exh", "H6", me / 2 * (1 - 1e-12), te, back, exhRho(te), { line: ln("EX-102") });
  if (L) {
    const pf_ = k => pp ? (pp.profile.find(x => x[0].startsWith(k)) || [])[1] : null, cp = OM.PROPS.oil, mo = L.mOil;
    add(7, "Exhaust to the WHRU coil", "exh", "H6", me, L.exhaustIn, back === null ? null : back - 0.13, exhRho(L.exhaustIn), { line: "EX-103" });
    add(8, "Exhaust to the main stack", "exh", "H6", me, L.exhaustOut, null, exhRho(L.exhaustOut), {});
    add(9, "Hot oil from the WHRU", "oil", "OIL", mo, L.supply, pf_("WHRU outlet"), cp.rho, { line: "HO-101" });
    add(10, "Hot oil from E-01", "ret", "OIL", mo, L.ret, pf_("E-01 outlet"), cp.rho, { line: "HO-103" });
    add(11, "Oil to the pumps", "ret", "OIL", mo, L.ret, pf_("Pump suction"), cp.rho, { line: "HO-105A/B" });
    add(12, "Oil from the pumps", "ret", "OIL", mo, L.ret, pf_("Pump discharge"), cp.rho, { line: "HO-106" });
    if (pp && pp.by["AM-101"] && by.C2) { const l = pp.by["AM-101"], v = pp.by["AM-103"], t = L.users.find(u => u.cold === "C2"); const Tb = t ? t.coldOut : by.C2.tt;
      add(13, "Amine to E-01", "am", "C2", l.m, Tb, 125, l.rho, { line: "AM-101" }); add(14, "Amine from E-01", "am", "C2", l.m, Tb, 105, v.rho, { line: "AM-103/104", phase: "20 % vapour" }); }
  }
  add(15, "Cooled gas to the amine contactor", "gas", "H1", mg, by.H1.tt, null, null);
  add(16, "Sales compressor discharge", "gas", "H2", flow("H2", cpG), by.H2.ts, P.H2, gasRho(P.H2, by.H2.ts));
  if (h2) { const p = P.H2 - dps(h2.u, "hot"); add(17, `Sales gas from ${h2.u.id} to AC-02`, "gas", "H2", flow("H2", cpG), h2.t, p, gasRho(p, h2.t)); }
  add(18, "Sales gas", "gas", "H2", flow("H2", cpG), by.H2.tt, null, null);
  const c1 = after("C1"), h3 = after("H3"), c3 = after("C3"), h5 = after("H5"), ra = OM.PROPS.amine.rho, rg = OM.PROPS.glycol.rho;
  add(19, "Rich amine from the contactor", "am", "C1", flow("C1", cpA), by.C1.ts, null, ra); if (c1) add(20, "Rich amine to the regenerator", "am", "C1", flow("C1", cpA), c1.t, null, ra);
  add(21, "Lean amine from the regenerator", "am", "H3", flow("H3", cpA), by.H3.ts, null, ra); if (h3) add(22, "Lean amine to AC-03", "am", "H3", flow("H3", cpA), h3.t, null, ra); add(23, "Lean amine to the contactor", "am", "H3", flow("H3", cpA), by.H3.tt, null, ra);
  add(24, "Regenerator overhead", "acid", "H4", null, by.H4.ts, null, null); add(25, "Overhead after AC-04", "acid", "H4", null, by.H4.tt, null, null, { phase: "Gas and reflux" });
  if (by.C3 && by.H5) { add(26, "Rich glycol from the contactor", "gly", "C3", flow("C3", cpT), by.C3.ts, null, rg); if (c3) add(27, "Rich glycol to the still", "gly", "C3", flow("C3", cpT), c3.t, null, rg);
    add(28, "Lean glycol from the reboiler", "gly", "H5", flow("H5", cpT), by.H5.ts, null, rg); if (h5) add(29, "Lean glycol to AC-05", "gly", "H5", flow("H5", cpT), h5.t, null, rg); add(30, "Lean glycol to the contactor", "gly", "H5", flow("H5", cpT), by.H5.tt, null, rg); }
  return strCache[id] = out.sort((a, b) => a.no - b.no);
}
const streamNo = (id, no) => streamList(id).find(s => s.no === no) || null;

/* Equipment outside the heat exchanger network. t: parts of the 3D model that belong to it. */
const PLANT = [
  { id: "SEP", name: "Inlet separator", t: ["Inlet separator"], grp: "old", note: "Removes free liquids from the raw gas." },
  { id: "KI", name: "Inlet compressor", t: ["Inlet compressor"], grp: "old", note: "Raises the raw gas to contactor pressure. Driven by a gas turbine." },
  { id: "GTI", name: "Turbine of the inlet compressor", t: ["Turbine exhaust, inlet"], grp: "old", note: "Its exhaust is one half of stream H6." },
  { id: "CON", name: "Amine contactor", t: ["Amine contactor"], grp: "old", note: "Lean amine takes H₂S and CO₂ out of the gas." },
  { id: "DEH", name: "Glycol contactor", t: [], grp: "old", note: "Lean glycol takes water out of the sweet gas." },
  { id: "KS", name: "Sales compressor", t: ["Sales compressor"], grp: "old", note: "Raises the dry gas to pipeline pressure. Driven by a gas turbine." },
  { id: "GTS", name: "Turbine of the sales compressor", t: ["Turbine exhaust, sales"], grp: "old", note: "Its exhaust is the other half of stream H6." },
  { id: "REG", name: "Amine regenerator", t: ["Amine regenerator"], grp: "old", note: "Strips the acid gas out of the rich amine with reboiler steam." },
  { id: "DRM", name: "Reflux drum", t: [], grp: "old", note: "Separates acid gas from condensed reflux." },
  { id: "STL", name: "Glycol still", t: [], grp: "old", note: "Boils the water out of the rich glycol." },
  { id: "FRB", name: "Fired amine reboiler", t: ["Existing amine reboiler"], grp: "old", only: ["S2"], note: "On standby in S2: it carries the duty if a turbine trips." },
  { id: "FIH", name: "Fired inlet gas heater", t: ["Inlet gas heater"], grp: "old", only: ["S1", "S2"], note: "On standby once E-03 preheats the gas." },
  { id: "DM-01", name: "Diverter damper", t: ["DM-01"], grp: "new", only: ["S2"], note: "Sends exhaust to the coil or straight up the bypass stack. It is how the oil supply temperature is held at part load." },
  { id: "STACK-B", name: "Bypass stack", t: ["STACK-B"], grp: "new", only: ["S2"], note: "Lets the turbines run with the coil out of service." },
  { id: "STACK-M", name: "Main stack", t: ["STACK-M"], grp: "new", only: ["S2"], note: "Takes the cooled exhaust from the coil." },
  { id: "TV-102", name: "Three-way valve", t: ["HO-101", "HO-108"], grp: "new", only: ["S2"], note: "Bypasses oil around E-01 to hold the reboiler duty." },
  { id: "P-01A/B", name: "Hot-oil pumps", t: ["P-01A", "P-01B"], grp: "new", only: ["S2"], note: "One pump runs, the other stands by." },
  { id: "TK-01", name: "Expansion tank", t: ["TK-01"], grp: "new", only: ["S2"], note: "Takes the growth of the oil from −40 °C to supply temperature, under nitrogen." },
  { id: "FE-101", name: "Flow orifice", t: ["HO-106"], grp: "new", only: ["S2"], note: "Measures the oil circulation." },
];
const plantItems = id => PLANT.filter(p => !p.only || p.only.includes(id)).filter(p => id === "S2" && !m.S2.loop ? p.grp !== "new" : true);
const allUnits = id => netUnits(id).all;
const unitOf = uid => allUnits(sel).find(u => u.id === uid) || null;
const shellTags = uid => { const p = sel === "S2" && m.S2.loop && uid === "E-01" ? ["E-01A", "E-01B"] : [uid]; return p; };
// What a unit is, in words.
const PAIRN = { "H3>C1": "Lean / rich amine exchanger", "H5>C3": "Lean / rich glycol exchanger" };
const unitName = u => u.type === "coil" ? "Exhaust coil" : u.type === "heater" ? `Fired heat, ${nm(u.cold, true).toLowerCase()}` : u.type === "cooler" ? `Air cooler, ${nm(u.hot, true).toLowerCase()}` : u.viaLoop ? (u.cold === "C2" ? "Oil-heated amine reboiler" : `Oil-heated ${nm(u.cold, true).toLowerCase()}`) : PAIRN[`${u.hot}>${u.cold}`] || (u.cold === "C5" ? "Inlet gas preheater" : `${nm(u.hot, true)} to ${nm(u.cold, true).toLowerCase()}`);
// Tag of an exchanger with its shells: E-01 for one shell, E-01A/B for two, E-01A to D for four.
const shellName = u => { const n = u && u.viaLoop && u.dz ? u.dz.shells : 1; return !u ? "" : n > 2 ? `${u.id}A to ${String.fromCharCode(64 + n)}` : n > 1 ? `${u.id}A/B` : u.id; };

/* What is selected. k: unit, eq, st (numbered stream), ps (process stream of the pinch table), line. */
const sameObj = (a, b) => !!a && !!b && a.k === b.k && String(a.id) === String(b.id);
const objKey = o => o ? `${o.k}:${o.id}` : "";
const parseObj = s => { const i = String(s).indexOf(":"); return { k: s.slice(0, i), id: s.slice(0, i) === "st" ? Number(s.slice(i + 1)) : s.slice(i + 1) }; };
function objExists(o) {
  if (!o || !m) return false;
  if (o.k === "unit") return !!unitOf(o.id); if (o.k === "eq") return plantItems(sel).some(p => p.id === o.id); if (o.k === "st") return !!streamNo(sel, o.id);
  if (o.k === "ps") return m.streams.some(s => s.id === o.id); if (o.k === "line") { const p = sel === "S2" ? pipe() : null; return !!(p && p.by[o.id]); }
  return false;
}
// Tags in the 3D model for an object.
function objTags(o) {
  if (!o) return [];
  if (o.k === "unit") return shellTags(o.id); if (o.k === "line") return [o.id];
  if (o.k === "eq") { const p = PLANT.find(x => x.id === o.id); return p ? p.t : []; }
  if (o.k === "st") { const s = streamNo(sel, o.id); if (!s || !s.line) return []; const l = s.line; return /A\/B$/.test(l) ? [l.replace("A/B", "A"), l.replace("A/B", "B")] : l === "AM-103/104" ? ["AM-103", "AM-104"] : [l]; }
  return [];
}
const statusIco = k => `<span class="ck${k === "ok" ? "" : k === "warn" ? " w" : " b"}" aria-label="${k === "ok" ? "Pass" : k === "warn" ? "Near a limit" : "Fail"}"><svg viewBox="0 0 12 12">${k === "ok" ? '<path d="M1.5 6.5l3 3 6-7"/>' : k === "warn" ? '<path d="M6 1.5v5.5M6 9.6v.9"/>' : '<path d="M2 2l8 8M10 2l-8 8"/>'}</svg></span>`;

/* Findings on the case: [status, where, text, right-hand value, object]. Warnings are results close to a limit or worth a second look. */
function findings() {
  const out = [], L = m.S2.loop, P = pipe();
  modelChecks(m).forEach(c => out.push([c.pass ? "ok" : "bad", "Model", c.label + (c.detail && !c.pass ? `: ${c.detail}` : ""), c.pass ? c.detail || "" : "", { go: "check" }]));
  if (L) L.checks.forEach(c => { const lim = /flux/.test(c.key) ? OM.OPS.heatFluxMax : null, near = c.pass && lim && c.value / lim > 0.97;
    out.push([!c.pass ? "bad" : near ? "warn" : "ok", /WHRU/.test(c.label) ? "WHRU" : /^E-/.test(c.label) ? c.label.split(":")[0] : "Hot-oil loop", near ? `Peak heat flux is at ${fx(c.value / lim * 100, 1)} % of the limit of ${fx(lim, 1)} kW/m². Hotter oil would break it.` : c.label.replace(/^[^:]+: /, "").replace(/^./, x => x.toUpperCase()), `${fx(c.value, 1)} ${c.unit}`, { k: "unit", id: /WHRU|^Loop/.test(c.label) ? "WHRU" : c.label.split(":")[0], o: "S2" }]); });
  if (P) P.checks.forEach(c => out.push([c.ok ? "ok" : "bad", c.obj || "Piping", c.what + (c.ok ? "" : ui.psize === "drawn" ? ", with the pipe sizes on the drawings" : ""), `${fx(c.value, c.d)}${c.rule === "max" ? " ≤ " : " ≥ "}${fx(c.limit, c.d)} ${c.unit}`, c.obj && /^(HO|AM|NG)/.test(c.obj) ? { k: "line", id: c.obj, o: "S2" } : c.obj === "TK-01" || /^P-01/.test(c.obj) ? { k: "eq", id: c.obj, o: "S2" } : c.obj ? { k: "unit", id: c.obj, o: "S2" } : { go: "hyd" }]));
  const by = Object.fromEntries(m.streams.map(s => [s.id, s])), work = by.H1 && by.H2 ? by.H1.cp * (by.H1.ts - (by.C5 ? by.C5.tt : m.basis.inletHeatToT)) + by.H2.cp * (by.H2.ts - by.H1.tt) : 0;
  if (work > m.derived.compKw * 1.05) out.push(["warn", "Basis", `The compressors do not balance: heating the gas to the discharge temperatures takes ${fx(work / 1000, 1)} MW, but the basis gives them ${fx(m.derived.compKw / 1000, 1)} MW of power. Confirm the stream data with a process simulation.`, "", { go: "basis" }]);
  const nc = m.S2.noCarbon; if (nc && nc.npv < 0) out.push(["warn", "Economics", "S2 does not pay back without a carbon price", `NPV ${money(nc.npv)}`, { go: "econ" }]);
  if (m.recommended.id !== "S2") out.push(["warn", "Options", `${m.recommended.id} scores highest in this case, not S2`, fx(m.recommended.score, 2), { go: "opts" }]);
  if (P && !atKickoff() && ui.psize === "drawn") out.push(["warn", "3D model", "Drawings and the 3D model show the kick-off plant. This case differs, so sizes on them do not apply.", "", { go: "model" }]);
  return out;
}

/* ---------------- property sheets ---------------- */
const pgRow = (a, b, u) => b === "" || b === null || b === undefined ? "" : `<tr><th>${a}</th><td>${b}${u ? ` <small>${u}</small>` : ""}</td></tr>`;
const pgGrp = (t, rows) => { const r = rows.filter(Boolean).join(""); return r ? `<tr class="g"><th colspan="2">${t}</th></tr>${r}` : ""; };
const pgTable = g => `<table class="pg"><colgroup><col class="a"><col></colgroup><tbody>${g.filter(Boolean).join("")}</tbody></table>`;
const limBar = (v, lim, near = .97) => { const f = v / lim; return `<div class="lim${f > 1.0001 ? " b" : f > near ? " w" : ""}"><i style="width:${Math.min(100, f * 100).toFixed(1)}%"></i></div>`; };
const act = (label, a) => `<button type="button" class="btn" data-act="${a}">${label}</button>`;
function objProps(o) {
  const n = (v, d = 0) => fin(v) ? fx(v, d) : "", T = v => fin(v) ? fx(v, Math.abs(v - Math.round(v)) < .05 ? 0 : 1) : "", key = objKey(o);
  const has3 = sel === "S2" && !!m.S2.loop && objTags(o).length > 0, b3 = has3 ? act("Show in 3D", "3d:" + key) : "", bF = vis("flow") && !isPhone() ? "" : act("Show on flowsheet", "flow:" + key);
  if (o.k === "st") {
    const s = streamNo(sel, o.id), ps = m.streams.find(x => x.id === s.sid), kg = s.m;
    return { t: `Stream ${s.no}`, s: s.name, acts: [bF, b3, act("Stream table", "book:streams")],
      h: pgTable([pgGrp("Conditions", [pgRow("Service", SVCS[s.svc][0]), pgRow("Phase", s.phase), pgRow("Temperature", T(s.T), "°C"), pgRow("Pressure", fin(s.P) ? n(s.P, s.P < 5 ? 1 : 0) : "not modelled", fin(s.P) ? "kPag" : ""), pgRow("Mass flow", n(kg, kg > 100 ? 1 : 2), "kg/s"), pgRow("Density", s.rho ? n(s.rho, s.rho < 10 ? 2 : s.rho < 100 ? 1 : 0) : "", "kg/m³"), pgRow("Volume flow", n(s.vol), "m³/h")]),
        pgGrp("In the pinch analysis", ps ? [pgRow("Process stream", `${ps.id}, ${nm(ps.id, true).toLowerCase()}`), pgRow("Heat capacity flow", n(ps.cp, 2), "kW/K")] : s.sid === "OIL" ? [pgRow("Process stream", "Hot-oil loop, not a process stream")] : []),
        pgGrp("Piping", [pgRow("Line", s.line ? /[AB]\/|\//.test(s.line) || !(pipe() && pipe().by[s.line]) ? s.line : `<button type="button" class="linkbtn" data-obj="line:${s.line}">${s.line}</button>` : "")])]) };
  }
  if (o.k === "ps") {
    const s = m.streams.find(x => x.id === o.id), us = allUnits(sel).filter(u => u.hot === s.id || u.cold === s.id);
    return { t: `${s.id}  ${nm(s.id)}`, s: s.type === "hot" ? "Hot stream, gives heat" : "Cold stream, takes heat", acts: [act("Composite curves", "doc:targets"), act("Grid diagram", "doc:net")],
      h: pgTable([pgGrp("Stream data", [pgRow("Supply temperature", T(s.ts), "°C"), pgRow("Target temperature", (s.soft ? "down to " : "") + T(s.tt), "°C"), pgRow("Heat capacity flow", n(s.cp, 2), "kW/K"), pgRow("Heat load", n(duty(s)), "kW"), pgRow("Film coefficient", n(OM.PROPS[OM.SERVICE[s.id]] || s.h ? s.h * 1000 : null), "W/m²·K"), pgRow("Fouling resistance", foul(s.id), "m²·K/kW")]),
        pgGrp(`Where the heat goes in ${sel === "A" ? "today's plant" : sel}`, us.map(u => pgRow(`<button type="button" class="linkbtn" data-obj="unit:${esc(u.id)}">${esc(u.id)}</button> ${esc(u.type === "heater" ? "fired heat" : u.type === "cooler" ? "air cooler" : u.type === "coil" ? "WHRU coil" : `${nm(u.hot === s.id ? u.cold : u.hot, true).toLowerCase()}`)}`, n(u.duty), "kW")))]) };
  }
  if (o.k === "line") {
    const l = pipe().by[o.id];
    return { t: l.no, s: l.service, acts: [b3, act("Line list", "book:lines"), act("Hydraulics", "doc:hyd")],
      h: pgTable([pgGrp("Line", [pgRow("From", esc(l.frm)), pgRow("To", esc(l.to)), pgRow("Size", `NPS ${l.nps}, ${l.sch === "80" ? "Sch 80" : "Std"}`), l.nps !== l.drawn ? pgRow("Size on the drawings", `NPS ${l.drawn}`) : "", pgRow("Inside diameter", n(l.d, 1), "mm"), pgRow("Flange class", l.cls), pgRow("Length", n(l.L, 1), "m"), pgRow("Insulation", l.insul ? n(l.insul) : "none", l.insul ? "mm" : "")]),
        pgGrp("Flow", [pgRow("Mass flow", n(l.m, 2), "kg/s"), pgRow("Temperature", T(l.T), "°C"), pgRow("Density", n(l.rho, l.rho < 100 ? 2 : 0), "kg/m³"), pgRow("Velocity", n(l.v, 2), "m/s"), pgRow("Reynolds number", l.re ? n(l.re) : ""), pgRow("Friction factor", l.f ? n(l.f, 4) : ""), pgRow("Pressure drop", n(l.dp, 2), "kPa")]),
        pgGrp("Limits", [`<tr><th>ρv² against limit</th><td>${n(l.rv2)} / ${n(l.limit)} <small>kg/m·s²</small>${limBar(l.rv2, l.limit)}</td></tr>`, `<tr><th>Wall needed / nominal</th><td>${n(l.tMin, 2)} / ${n(l.wall, 2)} <small>mm</small>${limBar(l.tMin, l.wall)}</td></tr>`, pgRow("Design pressure", n(l.pd), "kPag"), pgRow("Heat loss", l.qLoss ? n(l.qLoss, 1) : "", "kW")])]) };
  }
  if (o.k === "eq") {
    const p = PLANT.find(x => x.id === o.id), P = pipe(), L = m.S2.loop, g = [], by = Object.fromEntries(m.streams.map(s => [s.id, s]));
    if (/^K[IS]$/.test(o.id)) { const h = by[o.id === "KI" ? "H1" : "H2"]; g.push(pgGrp("Operation", [pgRow("Discharge temperature", T(h.ts), "°C"), pgRow("Discharge pressure", n(OM.PRESSURE[h.id]), "kPag"), pgRow("Gas flow", n(h.cp / OM.PROPS.gas.cp, 2), "kg/s"), pgRow("Power, both compressors", n(m.derived.compKw), "kW")])); }
    if (/^GT/.test(o.id)) g.push(pgGrp("Exhaust", [pgRow("Temperature", T(m.basis.exhaustT), "°C"), pgRow("Flow, each turbine", n(m.derived.exhaustKgS / 2, 2), "kg/s"), pgRow("Flow, both turbines", n(m.derived.exhaustKgS, 2), "kg/s"), pgRow("Heat above the stack limit", n(m.exhaustKw), "kW")]));
    if (o.id === "CON" || o.id === "REG") g.push(pgGrp("Amine", [pgRow("Circulation", n(m.derived.amineM3H, 1), "m³/h"), pgRow("Strength", n(m.basis.amineWtPct), "wt % MDEA"), pgRow("Acid gas removed", n(m.derived.acidKmolH, 1), "kmol/h"), o.id === "REG" ? pgRow("Reboiler duty", n(m.derived.reboilerKw), "kW") : pgRow("Lean amine", T(m.basis.absorberLeanT), "°C"), o.id === "REG" ? pgRow("Condenser duty", n(m.derived.condenserKw), "kW") : pgRow("Rich amine", T(m.basis.richAmineT), "°C")]));
    if (o.id === "DEH" || o.id === "STL") g.push(pgGrp("Glycol", [pgRow("Circulation", n(m.derived.tegKgS, 3), "kg/s"), pgRow("Water removed", n(m.derived.waterKgS * 3600, 0), "kg/h"), o.id === "STL" ? pgRow("Reboiler duty", n(m.derived.tegReboilerKw), "kW") : "", o.id === "STL" ? pgRow("Reboiler temperature", T(m.basis.tegReboilerT), "°C") : ""]));
    if (P && L) {
      if (/^P-01/.test(o.id)) g.push(pgGrp("Rated point", [pgRow("Flow", n(P.pump.q), "m³/h"), pgRow("Head", n(P.pump.head, 1), "m"), pgRow("Differential pressure", n(P.pump.dp), "kPa"), pgRow("Loop needs", n(P.total), "kPa"), pgRow("Efficiency", n(P.pump.eff * 100), "%"), pgRow("Shaft power", n(P.pump.shaft, 1), "kW"), pgRow("Motor", n(P.pump.motor), "kW")]), pgGrp("Suction", [pgRow("NPSH available", n(P.pump.npsha, 1), "m"), pgRow("NPSH needed, limit used", "6", "m")]));
      if (o.id === "TK-01") g.push(pgGrp("Size", [pgRow("Inside diameter × length", `${n(P.tank.ID)} × ${n(P.tank.TT)}`, "mm"), pgRow("Volume", n(P.tank.vol, 2), "m³"), `<tr><th>Volume needed</th><td>${n(P.tank.need, 2)} <small>m³</small>${limBar(P.tank.need, P.tank.vol, 2)}</td></tr>`, pgRow("Oil in the loop", n(P.tank.loop, 2), "m³"), pgRow("Oil expansion", n(P.tank.dV, 2), "m³"), pgRow("Wall", n(P.tank.t, 1), "mm")]));
      if (o.id === "TV-102") g.push(pgGrp("Valve", [pgRow("Size", `NPS ${P.tvNps}`), pgRow("Kv", n(P.kv), "m³/h"), pgRow("Pressure drop", n((P.items.find(x => /^TV-102/.test(x[0])) || [])[1], 1), "kPa"), pgRow("Authority", n(P.authority, 2)), pgRow("Bypass size", n(65), "% of flow")]));
      if (o.id === "FE-101") g.push(pgGrp("Orifice", [pgRow("Beta ratio", n(P.beta, 3)), pgRow("Reading at design flow", "25", "kPa"), pgRow("Permanent loss", n((P.items.find(x => /^FE-101/.test(x[0])) || [])[1], 1), "kPa")]));
      if (/^STACK|^DM/.test(o.id)) g.push(pgGrp("Exhaust side", [pgRow("Exhaust flow", n(m.derived.exhaustKgS, 2), "kg/s"), pgRow("To the coil", T(L.exhaustIn), "°C"), pgRow("To the main stack", T(L.exhaustOut), "°C"), pgRow("Duct loss less draught", n(P.duct.net), "Pa"), pgRow("Allowed", n(P.duct.allowed), "Pa")]));
    }
    return { t: p.name, s: p.id.includes("-") ? p.id : p.grp === "old" ? "Existing equipment" : "", acts: [bF, b3], h: `<p class="po" style="border-top:0">${esc(p.note)}</p>` + pgTable(g) };
  }
  const u = unitOf(o.id), d = u.dz, L = m.S2.loop, ok = [u.hi, u.ho, u.ci, u.co].every(fin), r = d && d.rate, cost = unitCost(u), c = u.coil;
  const lm = c ? c.lm : d ? d.lm : ok ? E.lmtd(u.hi - u.co, u.ho - u.ci) : null, isX = u.type === "recovery" || u.type === "coil", hn = u.type === "heater" ? "Fired heat" : u.viaLoop ? "Hot oil" : nm(u.hot, true), cn = u.type === "cooler" ? "Air" : u.type === "coil" ? "Hot oil" : nm(u.cold, true);
  const dp = (v, svc) => fin(v) && v > 0 ? `<tr><th>${svc === "gas" ? "Gas" : "Liquid"} side drop / allowed</th><td>${n(v, 1)} / ${OM.DP_MAX[svc === "gas" ? "gas" : "liquid"]} <small>kPa</small>${limBar(v, OM.DP_MAX[svc === "gas" ? "gas" : "liquid"])}</td></tr>` : "", hs = u.viaLoop ? "OIL" : u.hot;
  const eu = u.viaLoop && L ? L.users.find(x => x.ids.includes(u.id)) : null, xu = isX ? exUnit(u.id) : null;
  return { t: `${shellName(u)}  ${unitName(u)}`, s: isX ? `${hn} to ${cn.toLowerCase()}. ${STAT(u)}` : u.type === "heater" ? "Fuel burned for this duty" : "Heat rejected to air",
    acts: [isX ? act("Data sheet", "hx:" + u.id) : "", bF, b3, act("Grid diagram", "net:" + u.id)],
    h: pgTable([pgGrp("Duty", [pgRow("Duty", n(u.duty), "kW"), pgRow(`${esc(hn)} in / out`, fin(u.hi) ? `${T(u.hi)} / ${T(u.ho)}` : "", "°C"), pgRow(`${esc(cn)} in / out`, fin(u.ci) ? `${T(u.ci)} / ${T(u.co)}` : "", "°C"), pgRow("LMTD", n(lm, 1), "°C"), pgRow("Closest approach", ok && isX ? n(Math.min(u.hi - u.co, u.ho - u.ci), 1) : "", "°C")]),
      isX ? pgGrp("Rating", [pgRow("U with fouling", n((c ? c.uO : d ? d.ud * 1000 : u.area > 0 && lm ? u.duty / (u.area * lm) * 1000 : null), c ? 1 : 0), "W/m²·K"), c ? `<tr><th>Area needed / installed</th><td>${n(c.aReq)} / ${n(c.area)} <small>m²</small>${limBar(c.aReq, c.area, 2)}</td></tr>` : d ? `<tr><th>Area needed / installed</th><td>${n(Math.max(d.aReq, r ? r.aRated : 0))} / ${n(d.aInst)} <small>m²</small>${limBar(Math.max(d.aReq, r ? r.aRated : 0), d.aInst, 2)}</td></tr>` : pgRow("Area", n(u.area), "m²"),
        r ? dp(r.tubeFluid === "hot" ? r.t.dp : r.s.dp, OM.SERVICE[hs]) : "", r ? dp(r.tubeFluid === "hot" ? r.s.dp : r.t.dp, OM.SERVICE[u.cold]) : "", c ? pgRow("Exhaust side drop", n(c.dp, 2), "kPa") : "", eu ? `<tr><th>Peak heat flux / limit</th><td>${n(eu.flux, 2)} / ${n(OM.OPS.heatFluxMax, 1)} <small>kW/m²</small>${limBar(eu.flux, OM.OPS.heatFluxMax)}</td></tr>` : "", eu ? pgRow("Amine-side wall", n(eu.wall, 1), "°C") : "", c ? pgRow("Oil film, hottest tube", n(c.filmT), "°C") : ""]) : "",
      isX ? pgGrp("Construction", c ? [pgRow("Tubes", `${c.rows} rows of ${c.nT}`), pgRow("Tube length", n(c.L, 2), "m"), pgRow("Gas mass velocity", n(c.G, 0), "kg/m²·s")] : d ? [pgRow("Shells", `${d.shells} × ${inch(d.shellIn)}`), pgRow("Tubes per shell", n(d.tubes)), pgRow("Arrangement", d.nSeries > 1 ? `${d.nSeries} in series` : d.nParallel > 1 ? `${d.nParallel} in parallel` : "single")] : [pgRow("Status", STAT(u))]) : "",
      isX && c && L ? pgGrp("Cost", [pgRow("Installed, Class 5", money(L.costs.whru * 1.56 * (Number(inp.capexFactor) || 1), 2))]) : isX && cost ? pgGrp("Cost", [pgRow("Installed, Class 5", cost.cost > 0 ? money(cost.cost, 2) : "none, already in the plant")]) : "",
      fin(xu) ? pgGrp("Second law", [pgRow("Exergy lost", n(xu), "kW")]) : "",
      u.type === "heater" ? (f => pgGrp("Fuel", [pgRow("Fuel burned", n(f.gj), "GJ/yr"), pgRow("CO₂e", n(f.co2), "t/yr"), pgRow("Fuel and carbon cost", money(f.fuel + f.carbon, 2), "per year")]))(firedCost(u.duty)) : u.type === "cooler" ? pgGrp("Fan", [pgRow("Fan power", n(u.duty * SF.ECON.fanFactor), "kW")]) : ""]) };
}
// Exergy lost in one unit, from the exergy table of the option.
function exUnit(uid) { try { const r = exergy(sel).units.find(z => z.id === uid); return r ? r.loss : null; } catch (e) { return null; } }

// Shown when nothing is selected: results of the option for this case.
function caseProps() {
  const o = opt(sel), e = o.econ, fc = firedCost(m.base.qh), P = sel === "S2" ? pipe() : null, r = sel === "A" ? null : o;
  return { t: `${sel === "A" ? "Today's plant" : `${sel}  ${info(sel)}`}`, s: caseName(), acts: [act("Compare options", "doc:opts"), act("Economics", "doc:econ")],
    h: pgTable([pgGrp("Heat", [pgRow("Fired heat, today", mw(m.base.qh), "MW"), r ? `<tr class="f"><th>Fired heat, ${sel}</th><td>${mw(o.qh)} <small>MW</small></td></tr>` : "", r ? pgRow("Reduction", fx((1 - o.qh / m.base.qh) * 100, 0), "%") : "", pgRow("Air cooling", mw(o.qc), "MW"), sel === "S2" && o.loop ? pgRow("Exhaust to stack", fx(o.loop.exhaustOut, 0), "°C") : ""]),
      pgGrp("Targets", [pgRow("Minimum fired heat, process", mw(m.targetsProc.qhMin), "MW"), pgRow("With exhaust heat", mw(m.targetsAll.qhMin), "MW"), pgRow("Pinch, hot / cold", fin(m.targetsProc.pinchHot) ? `${fx(m.targetsProc.pinchHot, 0)} / ${fx(m.targetsProc.pinchCold, 0)}` : "none", "°C")]),
      r ? pgGrp("Economics", [pgRow("Capital, Class 5", money(o.capex)), pgRow(`NPV at ${fx(inp.discountPct, 1)} %`, money(e.npv)), pgRow("IRR", fin(e.irr) ? fx(e.irr * 100, 0) + " %" : "none"), pgRow("Payback", fin(e.payback) ? fx(e.payback, 1) : "none", fin(e.payback) ? "yr" : ""), pgRow("CO₂e avoided", fx((e.co2Year1 || 0) / 1000, 1), "kt/yr"), pgRow("NPV, prices halved", money(o.low.npv)), pgRow("NPV, no carbon price", money(o.noCarbon.npv))]) : pgGrp("Cost of fired heat", [pgRow("Fuel", money(fc.fuel), "per year"), pgRow("Carbon", money(fc.carbon), "per year"), pgRow("CO₂e", fx(fc.co2 / 1000, 1), "kt/yr")]),
      pgGrp("Decision matrix", [pgRow("Score", fx(o.score, 2), "of 5"), pgRow("Rank", `${o.rank} of 4`)]),
      P ? pgGrp("Hot-oil loop", [pgRow("Circulation", fx(P.pump.q, 0), "m³/h"), pgRow("Loop pressure drop", fx(P.total, 0), "kPa"), pgRow("Oil supply / return", `${fx(o.loop.supply, 0)} / ${fx(o.loop.ret, 0)}`, "°C")]) : ""]) };
}
const sameCase = (a, b) => Object.keys(SF.DEFAULTS).filter(k => k !== "units").every(k => { const x = a[k] ?? SF.DEFAULTS[k], y = b[k]; return typeof x === "number" ? Math.abs(x - y) < 1e-6 : x === y; });
function caseName() {
  const q = QUICK.find(([k]) => sameCase({ ...SF.DEFAULTS, ...PRESETS[k] }, inp)); if (q) return `${q[1]} case`;
  const s = saved.find(c => sameCase(c.inp, inp)); return s ? s.name : "Unsaved case";
}
