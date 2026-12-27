/* ---------------- workbook: every stream, exchanger, item and line as a table that can be sorted, picked from and saved ---------------- */
const BOOK = { streams: "Streams", pinch: "Pinch streams", hx: "Heat exchangers", units: "Heaters and coolers", equip: "New equipment", lines: "Line list", bal: "Heat balance" };
let bookSort = {};
// Columns: [heading, unit, decimals or "" for text]. Rows: { o: object key, c: raw values, g: group row }.
function bookData(k) {
  const id = sel, f = 1.3 * 1.2 * (Number(inp.capexFactor) || 1), L = id === "S2" ? m.S2.loop : null, P = id === "S2" ? pipe() : null;
  if (k === "streams") return { cols: [["No.", "", 0], ["Description", "", ""], ["Service", "", ""], ["Phase", "", ""], ["Mass flow", "kg/s", 2], ["Temperature", "°C", 0], ["Pressure", "kPag", 0], ["Density", "kg/m³", 1], ["Volume flow", "m³/h", 0], ["Line", "", ""]],
    rows: streamList(id).map(s => ({ o: "st:" + s.no, c: [s.no, s.name, SVCS[s.svc][0], s.phase, s.m, s.T, s.P, s.rho, s.vol, s.line || ""], d: { 6: fin(s.P) && s.P < 5 ? 1 : 0, 7: s.rho < 10 ? 2 : s.rho < 100 ? 1 : 0, 4: s.m > 100 ? 1 : 2 } })),
    note: id === "S2" ? "Streams 1 to 14 carry the numbers of drawing HR-PFD-01. A blank pressure is not modelled." : "Stream numbers are the same in every option. A blank pressure is not modelled." };
  if (k === "pinch") return { cols: [["ID", "", ""], ["Stream", "", ""], ["Type", "", ""], ["Supply", "°C", 0], ["Target", "°C", 0], ["Shifted supply", "°C", 1], ["Shifted target", "°C", 1], ["CP", "kW/K", 2], ["Heat load", "kW", 0], ["Film coefficient", "W/m²·K", 0], ["Fouling", "m²·K/kW", 3]],
    rows: (id === "S4" ? m.S4.streams : m.streams).map(s => { const d = (s.type === "hot" ? -1 : 1) * inp.dTmin / 2; return { o: "ps:" + s.id, c: [s.id, nm(s.id), s.type === "hot" ? "Hot" : "Cold", s.ts, s.tt, s.ts + d, s.tt + d, s.cp, duty(s), s.h * 1000, inp.fouling === false ? 0 : OM.FOUL[OM.SERVICE[s.id]]] }; }), note: `Shifted by half of ΔTmin, ${fx(inp.dTmin / 2, 1)} °C. The exhaust H6 needs ${fx(SF.BASIS.exhaustExtraDt, 0)} °C more.` };
  if (k === "hx") return { cols: [["Tag", "", ""], ["Hot side", "", ""], ["Cold side", "", ""], ["Status", "", ""], ["Duty", "kW", 0], ["Hot in", "°C", 0], ["Hot out", "°C", 0], ["Cold in", "°C", 0], ["Cold out", "°C", 0], ["LMTD", "°C", 1], ["F", "", 3], ["U design", "W/m²·K", 0], ["Area needed", "m²", 0], ["Area installed", "m²", 0], ["Shells", "", 0], ["Shell", "in.", 2], ["Tubes per shell", "", 0], ["Shell side drop", "kPa", 1], ["Tube side drop", "kPa", 1], ["Installed cost", "$M", 2]],
    rows: allUnits(id).filter(u => u.type === "recovery" || u.type === "coil").map(u => { const d = u.dz, c = u.coil, r = d && d.rate, ok = [u.hi, u.ho, u.ci, u.co].every(fin), lm = c ? c.lm : d ? d.lm : ok ? E.lmtd(u.hi - u.co, u.ho - u.ci) : null, q = c ? { cost: L.costs.whru * f } : unitCost(u);
      return { o: "unit:" + u.id, c: [u.id, u.viaLoop ? "Hot oil" : nm(u.hot, true), c ? "Hot oil" : nm(u.cold, true), STAT(u), u.duty, u.hi, u.ho, u.ci, u.co, lm, d ? d.F : c ? 1 : null, c ? c.uO : d ? d.ud * 1000 : u.area > 0 && lm ? u.duty / u.area / lm * 1000 : null, c ? c.aReq : d ? Math.max(d.aReq, r ? r.aRated : 0) : u.area, c ? c.area : d ? d.aInst : u.area, d ? d.shells : c ? 1 : null, d ? d.shellIn : null, d ? d.tubes : c ? c.rows * c.nT : null, r && r.s.dp ? r.s.dp : c ? c.dp : null, r && r.t.dp ? r.t.dp : null, q && q.cost > 0 ? q.cost / 1e6 : null], d: { 11: c ? 1 : 0, 15: d && d.shellIn % 1 ? 2 : 0 } }; }), note: "Area installed is that of the standard shells picked. Costs are Class 5, −30 % to +50 %." };
  if (k === "units") return { cols: [["Tag", "", ""], ["Service", "", ""], ["Duty", "kW", 0], ["Stream in", "°C", 0], ["Stream out", "°C", 0], ["Fuel burned", "GJ/yr", 0], ["CO₂e", "t/yr", 0], ["Fan power", "kW", 0]],
    rows: allUnits(id).filter(u => u.type === "heater" || u.type === "cooler").map(u => { const h = u.type === "heater", q = h ? firedCost(u.duty) : null; return { o: "unit:" + u.id, c: [u.id, h ? `Fired heat, ${nm(u.cold, true).toLowerCase()}` : `Air cooler, ${nm(u.hot, true).toLowerCase()}`, u.duty, h ? u.ci : u.hi, h ? u.co : u.ho, q ? q.gj : null, q ? q.co2 : null, h ? null : u.duty * SF.ECON.fanFactor] }; }) };
  if (k === "equip") {
    if (!L) { const x = allUnits(id).filter(u => u.type === "recovery" && !isOld(u)); return { cols: [["Tag", "", ""], ["Item", "", ""], ["Size", "", ""], ["Installed cost", "$M", 2]], rows: x.map(u => ({ o: "unit:" + u.id, c: [u.id, unitName(u), u.dz ? `${u.dz.shells} × ${inch(u.dz.shellIn)}, ${fx(u.dz.aInst, 0)} m²` : `${fx(u.area, 0)} m²`, unitCost(u).cost / 1e6] })), empty: id === "A" ? "Today's plant has no new equipment." : `${id} needs no new equipment.` }; }
    const c = m.S2.coil, W = c && window.CadModel ? CadModel.coilMech(c, L) : null, by = Object.fromEntries(allUnits(id).map(u => [u.id, u])), mech = u => { try { return CadModel.mechanical(opt(id).n.exchangers.find(z => z.id === u.id), m.streams, L); } catch (e) { return null; } };
    const rows = [{ o: "unit:WHRU", c: ["WHRU", "Finned coil in the turbine exhaust", c ? `${c.rows} rows of ${c.nT} tubes, ${fx(c.L, 2)} m, ${fx(c.area, 0)} m² of fins` : "", L.Q, W ? W.p : null, W ? W.kg / 1000 : null, L.costs.whru * f / 1e6] }];
    Object.values(by).filter(u => u.type === "recovery" && !isOld(u)).forEach(u => { const k_ = mech(u), i = L.users.findIndex(x => x.ids.includes(u.id)); rows.push({ o: "unit:" + u.id, c: [shellName(u), unitName(u), u.dz ? `${u.dz.shells} × ${inch(u.dz.shellIn)}, ${fx(u.dz.tubes, 0)} tubes, ${fx(u.dz.aInst, 0)} m²` : "", u.duty, k_ ? Math.max(k_.pS, k_.pT) : null, k_ ? k_.dry * k_.shells / 1000 : null, (i >= 0 ? L.costs.users[i] : u.costNew) * f / 1e6] }); });
    rows.push({ o: "eq:P-01A/B", c: ["P-01A/B", "Hot-oil pumps, one spare", P ? `${fx(P.pump.q, 0)} m³/h, ${fx(P.pump.head, 0)} m, ${fx(P.pump.motor, 0)} kW motor` : `${fx(L.m3h, 0)} m³/h`, null, null, null, L.costs.pump * f / 1e6] },
      { o: "eq:TK-01", c: ["TK-01", "Expansion tank", P ? `${fx(P.tank.ID, 0)} × ${fx(P.tank.TT, 0)} mm, ${fx(P.tank.vol, 2)} m³` : "", null, 350, null, null] }, { o: "eq:DM-01", c: ["DM-01", "Diverter damper, ducts and stacks", P ? `${P.duct.rows.map(d => fx(d.area, 1)).filter((v, i, a) => a.indexOf(v) === i).join(", ")} m² ducts` : "", null, null, null, null] },
      { c: ["", "Piping, tank, oil fill and controls, 25 % allowance", "", null, null, null, L.costs.allowance * f / 1e6] });
    const sum = rows.reduce((a, r) => a + (r.c[6] || 0), 0); rows.push({ t: 1, c: ["", "Capital, Class 5", "", null, null, null, sum] });
    return { cols: [["Tag", "", ""], ["Item", "", ""], ["Size", "", ""], ["Duty", "kW", 0], ["Design pressure", "kPag", 0], ["Dry weight", "t", 1], ["Installed cost", "$M", 2]], rows, note: "Costs include ×1.3 for the retrofit and ×1.2 contingency. Ducts are part of the WHRU cost." };
  }
  if (k === "lines") { if (!P) return { cols: [["Line", "", ""]], rows: [], empty: id === "S2" ? "The oil loop does not exist in this case." : `${id === "A" ? "Today's plant" : id} has no new piping model. Pick S2.` };
    return { cols: [["Line", "", ""], ["Service", "", ""], ["From", "", ""], ["To", "", ""], ["NPS", "in.", 0], ["Schedule", "", ""], ["Class", "", 0], ["Length", "m", 1], ["Insulation", "mm", 0], ["Flow", "kg/s", 2], ["Temperature", "°C", 0], ["Velocity", "m/s", 2], ["Pressure drop", "kPa", 2], ["ρv²", "kg/m·s²", 0], ["Limit", "kg/m·s²", 0], ["Wall needed", "mm", 2], ["Wall", "mm", 2], ["Heat loss", "kW", 1]],
      rows: P.lines.map(l => ({ o: "line:" + l.no, bad: { 13: !l.ok, 15: !l.wallOk }, c: [l.no, l.service, l.frm, l.to, l.nps, l.sch === "80" ? "80" : "Std", l.cls, l.L, l.insul || null, l.m, l.T, l.v, l.dp, l.rv2, l.limit, l.tMin, l.wall, l.qLoss || null] })), note: `Lengths and fittings are measured on the 3D model. ${ui.psize === "auto" ? "Sizes are picked again for this case." : "Sizes are those on the drawings."}` }; }
  const ds = IDS.map(i => sankeyData(i)), eta = m.econIn.heaterEfficiency, r = (n_, g) => ({ c: [n_, ...ds.map(g)] });
  return { cols: [["kW", "", ""], ...IDS.map(i => [i === "A" ? "Today" : i, "", 0])], rows: [{ g: 1, c: ["Heat in"] }, r("Fired heaters", d => d.fired), r("Process streams and exhaust", d => d.lt - d.fired), { ...r("Total in", d => d.lt), t: 1 }, { g: 1, c: ["Heat out"] }, r("Process streams heated", d => d.rt - d.air - d.stack), r("Air coolers", d => d.air), r("Exhaust above the stack limit", d => d.stack), { ...r("Total out", d => d.rt), t: 1 }, { ...r("In less out", d => d.lt - d.rt), s: 1 }, { g: 1, c: ["Of which"] }, r("Recovered in exchangers", d => d.recovered), r("Fuel burned for the fired heat, LHV", d => d.fired / eta)], note: `Exhaust is counted above ${fx(inp.stackT, 0)} °C, the lowest temperature it may be cooled to.` };
}
const bookCell = (D, r, c) => { const v = r.c[c], d = r.d && c in r.d ? r.d[c] : D.cols[c][2]; return typeof v === "number" ? (fin(v) ? fx(v, d === "" ? 0 : d) : "") : v === null || v === undefined ? "" : esc(v); };
function gridHtml(k, D) {
  if (!D.rows.length) return `<p class="po">${esc(D.empty || "Nothing to show.")}</p>`;
  const s = bookSort[k]; let rows = D.rows; if (s && !rows.some(r => r.g || r.t)) rows = rows.slice().sort((a, b) => { const x = a.c[s.c], y = b.c[s.c]; return (x === y ? 0 : x === null || x === "" || x === undefined ? 1 : y === null || y === "" || y === undefined ? -1 : typeof x === "number" ? x - y : String(x).localeCompare(String(y))) * (s.d && x !== null && y !== null ? -1 : 1); });
  return `<table class="gt"><thead><tr>${D.cols.map((c, i) => `<th class="${c[2] === "" ? "" : "n"}${i === 0 ? " st" : ""}" data-bs="${k}:${i}"${s && s.c === i ? ` aria-sort="${s.d ? "descending" : "ascending"}"` : ""}>${c[0]}<small>${c[1] || "&nbsp;"}</small></th>`).join("")}</tr></thead><tbody>${rows.map(r => r.g ? `<tr class="g"><td class="st" colspan="${D.cols.length}">${esc(r.c[0])}</td></tr>` :
    `<tr class="${r.t ? "t" : ""}${r.s ? "sub" : ""}${r.o && sameObj(obj, parseObj(r.o)) ? " on" : ""}"${r.o ? ` data-obj="${esc(r.o)}" tabindex="0"` : ""}>${D.cols.map((c, i) => `<td class="${c[2] === "" ? "" : "n"}${i === 0 ? " st" : ""}${r.bad && r.bad[i] ? " lo" : ""}">${bookCell(D, r, i)}</td>`).join("")}</tr>`).join("")}</tbody></table>${D.note ? `<p class="hint" style="padding:0 10px 10px">${D.note}</p>` : ""}`;
}
function drawBook() {
  if (!m || !vis("book")) return; if (!BOOK[ui.book]) ui.book = "streams";
  $("book-t").innerHTML = Object.entries(BOOK).map(([k, l]) => `<button type="button" data-book="${k}" aria-pressed="${ui.book === k}">${l}</button>`).join("");
  const y = $("book").scrollTop, x = $("book").scrollLeft; $("book").innerHTML = gridHtml(ui.book, bookData(ui.book)); $("book").scrollTop = y; $("book").scrollLeft = x;
}
const csvOf = D => [D.cols.map(c => c[0] + (c[1] ? ` (${c[1]})` : "")), ...D.rows.filter(r => !r.g).map(r => D.cols.map((_, i) => { const v = r.c[i]; return typeof v === "number" ? (fin(v) ? Number(v.toPrecision(7)) : "") : v ?? ""; }))].map(r => r.map(v => /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v).join(",")).join("\n");
document.addEventListener("click", ev => {
  const t = ev.target, b = t.closest("[data-book]"), s = t.closest("[data-bs]");
  if (b) { ui.book = b.dataset.book; save(); drawBook(); $("book").scrollTop = 0; $("book").scrollLeft = 0; return; }
  if (s) { const [k, c] = s.dataset.bs.split(":"), cur = bookSort[k]; bookSort[k] = cur && cur.c === +c ? (cur.d ? null : { c: +c, d: true }) : { c: +c, d: false }; drawBook(); return; }
  if (t.closest("#book-csv")) saveOut(`heat-recovery-${ui.book}-${sel}.csv`, "\ufeff" + csvOf(bookData(ui.book)), null);
});

/* ---------------- heat balance ---------------- */
function drawHeat() {
  if (!m || !vis("heat")) return; const id = sel, a = sankeyData("A"), b = sankeyData(id), gap = Math.max(...IDS.map(i => { const d = sankeyData(i); return Math.abs(d.lt - d.rt); }));
  $("heat-n").textContent = `${id === "A" ? "Today's plant" : id}. Heat in equals heat out within ${fx(gap, 1)} kW in every option.`;
  const rows = [["Fired heaters", a.fired, b.fired], ["Recovered in exchangers", a.recovered, b.recovered], ["Air coolers", a.air, b.air], ["Exhaust to stack, above the limit", a.stack, b.stack]];
  $("hb-h").textContent = id === "A" ? "Today" : `Today against ${id}, MW`;
  $("hb-t").innerHTML = `<thead><tr><th></th><th class="n">Today</th>${id === "A" ? "" : `<th class="n">${id}</th><th class="n">Change</th>`}</tr></thead><tbody>${rows.map(([l, x, y]) => `<tr><td>${l}</td><td class="n">${mw(x)}</td>${id === "A" ? "" : `<td class="n">${mw(y)}</td><td class="n">${y - x > 0 ? "+" : ""}${mw(y - x)}</td>`}</tr>`).join("")}</tbody>`;
  const rec = b.links.filter(l => l.kind === "rec").sort((p, q) => q.kw - p.kw);
  $("hb-r").innerHTML = `<thead><tr><th>Unit</th><th>From</th><th>To</th><th class="n">MW</th></tr></thead><tbody>${rec.map(l => { const u = (l.ids || [])[0]; return `<tr${u ? ` data-obj="unit:${esc(u)}" tabindex="0"` : ""}><td>${esc((l.ids || []).join(", "))}</td><td>${esc(nm(l.s, true))}</td><td>${esc(nm(l.t, true))}</td><td class="n">${mw(l.kw)}</td></tr>`; }).join("")}</tbody>`;
  drawSankey("sk-full");
}

/* ---------------- targets, options, economics, checks ---------------- */
function drawTargets() {
  if (!m || !vis("targets")) return; const t = m.targetsProc, a = m.targetsAll;
  $("tg-n").textContent = `ΔTmin ${fx(inp.dTmin, 0)} °C. ${fin(t.pinchHot) ? `Pinch at ${fx(t.pinchHot, 0)} °C hot, ${fx(t.pinchCold, 0)} °C cold.` : "No pinch."}`;
  const R = (l, x, y) => `<tr><td>${l}</td><td class="n">${x}</td><td class="n">${y}</td></tr>`;
  $("targets").innerHTML = `<thead><tr><th>MW</th><th class="n">Process only</th><th class="n">With exhaust</th></tr></thead><tbody>${R("Minimum fired heat", mw(t.qhMin), mw(a.qhMin))}${R("Minimum air cooling", mw(t.qcMin), mw(a.qcMin))}${R("Pinch, hot / cold, °C", fin(t.pinchHot) ? `${fx(t.pinchHot, 0)} / ${fx(t.pinchCold, 0)}` : "none", fin(a.pinchHot) ? `${fx(a.pinchHot, 0)} / ${fx(a.pinchCold, 0)}` : "none")}<tr class="g"><td colspan="3">Fired heat reached</td></tr>${IDS.map(i => `<tr${i === sel ? ' class="on"' : ""}><td>${i === "A" ? "Today's plant" : `${i}, ${info(i).toLowerCase()}`}</td><td class="n" colspan="2">${mw(opt(i).qh)}</td></tr>`).join("")}</tbody>`;
  drawComp(); drawSweep(); drawGcc(); ptable(); pinchExtras(); drawTac();
}
// The eight constraints of the interim report, worked out for every option.
const narrowDoc = k => { const d = document.querySelector(`.doc[data-doc="${k}"]`); return !!d && d.clientWidth > 0 && d.clientWidth < 620; };
function constraints() {
  const S = Object.fromEntries(m.streams.map(s => [s.id, s])), A_ = opData(), L = m.S2.loop, ends = (hi, ho, ci, co) => Math.min(hi - co, ho - ci), min = a => a.length ? Math.min(...a) : null;
  const appr = id => { if (id === "A" || id === "S4") { const b = id === "A" ? m.base : m.S4.base; return min(b.matches.filter(x => x.q > 0).map(x => ends(S[x.hot].ts, x.hotOut, S[x.cold].ts, x.coldOut))); }
    const n = m[id].n.exchangers.filter(x => x.type === "recovery"), l = m[id].loop; return min([...n.filter(x => !x.viaLoop && x.hot !== "H6").map(x => ends(x.hotIn, x.hotOut, x.coldIn, x.coldOut)), ...n.filter(x => x.viaLoop && l).map(x => ends(l.supply, l.ret, x.coldIn, x.coldOut))]); };
  const c5 = S.C5 ? S.C5.cp * (S.C5.tt - S.C5.ts) : 0, today = (su, f) => (m.base.qh - (su ? c5 : 0)) * f, cut = id => { const r = A_.range[id] ? A_.range[id].cases.map(c => 1 - c.fired / today(c.season === "summer", c.f)) : [false, true].flatMap(su => [1, .75, .5].map(f => 1 - (opt(id).qh - (su ? c5 : 0)) * f / today(su, f))); return Math.min(...r); };
  const flux = L ? Math.max(...L.users.map(u => u.flux), A_.range.S2 ? A_.range.S2.maxFlux || 0 : 0) : null, wall = L ? Math.max(...L.users.map(u => u.wall)) : null, ex = L ? Math.min(L.exhaustIn - L.supply, L.exhaustOut - L.ret) : null, only = v => ({ S2: v });
  const row = (n_, t, lim, f, d, ok) => ({ n: n_, t, lim, v: Object.fromEntries(IDS.map(i => { const v = f(i); return [i, v === null || v === undefined ? null : { s: typeof v === "string" ? v : fx(v, d), ok: ok(v, i) }]; })) });
  return [row(1, "Smallest approach in the exchangers, °C", `${fx(inp.dTmin, 0)} or more`, appr, 1, v => v >= inp.dTmin - .05), row("", "Smallest approach on the exhaust coil, °C", `${fx(inp.dTmin + SF.BASIS.exhaustExtraDt, 0)} or more`, i => only(ex)[i], 0, v => v >= inp.dTmin + SF.BASIS.exhaustExtraDt - .05),
    row(2, "Glycol reboiler temperature, °C", "204 or less", () => S.C4 ? S.C4.tt : null, 0, v => v <= 204.01), row(3, "Lean amine to the contactor / rich amine, °C", "45 / 99 or less", () => `${fx(S.H3.tt, 0)} / ${fx(S.C1.tt, 0)}`, 0, () => S.H3.tt <= 45.01 && S.C1.tt <= 99.01),
    row(4, "Exhaust after the WHRU, °C", `${fx(inp.stackT, 0)} or more`, i => only(L ? L.exhaustOut : null)[i], 0, v => v >= inp.stackT - .05), row(5, "Least cut in fired heat, 50 to 100 % load, %", "no increase", i => cut(i) * 100, 0, v => v >= -.01),
    row(6, "New equipment to ASME VIII-1, TEMA and ABSA", "designed to code", i => opt(i).units ? `${opt(i).units} unit${opt(i).units > 1 ? "s" : ""}` : "none", 0, () => true), row(7, "Peak heat flux in the amine reboiler, kW/m²", `${fx(OM.OPS.heatFluxMax, 1)} or less`, i => only(flux)[i], 1, v => v <= OM.OPS.heatFluxMax + .05),
    row(8, "Tube wall on the amine side, °C", `${fx(OM.OPS.amineSkinMax, 0)} or less`, i => only(wall)[i], 0, v => v <= OM.OPS.amineSkinMax + .05)];
}
function drawOptions() {
  if (!m || !vis("opts")) return; const best = m.recommended, C = constraints(), hd = i => i === "A" ? "Today" : i;
  $("opt-h").textContent = `${best.id === "A" ? "Today's plant" : best.id} scores highest, ${fx(best.score, 2)} of 5`;
  const c50 = i => 1 - opt(i).qh / m.base.qh;
  const sm = narrowDoc("opts"), nc = sm ? 1 : 3, blank = "<td></td>".repeat(nc - 1 ? 1 : 0);
  $("opt-c").innerHTML = `<thead><tr>${sm ? '<th class="l">Constraint</th>' : '<th class="n">No.</th><th class="l">Constraint</th><th>Limit</th>'}${IDS.map(i => `<th class="n">${hd(i)}</th>`).join("")}</tr></thead><tbody>${C.map(r => `<tr>${sm ? `<td class="l">${r.t}<small class="un">${r.lim}</small></td>` : `<td class="n">${r.n}</td><td class="l">${r.t}</td><td>${r.lim}</td>`}${IDS.map(i => r.v[i] ? `<td class="n${r.v[i].ok ? "" : " lo"}">${r.v[i].s}</td>` : '<td class="n un">–</td>').join("")}</tr>`).join("")}
    <tr class="t">${blank}<td class="l">Meets the constraints</td>${blank}${IDS.map(i => { const ok = C.every(r => !r.v[i] || r.v[i].ok); return `<td class="n${ok ? "" : " lo"}">${ok ? "Yes" : "No"}</td>`; }).join("")}</tr>
    <tr class="t">${blank}<td class="l">Cut in fired heat, %${sm ? '<small class="un">50 or more, target</small>' : ""}</td>${sm ? "" : "<td>50 or more, target</td>"}${IDS.map(i => `<td class="n">${fx(c50(i) * 100, 0)}</td>`).join("")}</tr></tbody>`;
  const K = [["npv", "After-tax NPV", o => money(o.econ.npv, 2)], ["co2", "CO₂e avoided", o => fx((o.econ.co2Year1 || 0) / 1000, 1) + " kt/yr"], ["capex", "Capital", o => money(o.capex, 2)], ["units", "New units", o => String(o.units)], ["payback", "Payback", o => o.id === "A" ? "–" : fin(o.econ.payback) ? fx(o.econ.payback, 1) + " yr" : "none"], ["robust", "NPV with prices halved", o => money(o.low.npv, 2)]];
  const row = Object.fromEntries(m.matrix.map(r => [r.option.id, r])), W = SF.WEIGHTS;
  $("mx").innerHTML = `<thead><tr><th class="l">Criterion</th><th class="n">Weight</th>${IDS.map(i => `<th class="n"${sm ? "" : ' colspan="2"'}><button type="button" class="linkbtn" data-sel="${i}">${hd(i)}</button><small>${sm ? "score" : "value, score of 5"}</small></th>`).join("")}</tr></thead><tbody>${K.map(([k, l, f]) => { const top = Math.max(...IDS.map(i => row[i].scores[k])); return `<tr><td class="l">${l}</td><td class="n">${W[k]} %</td>${IDS.map(i => sm ? `<td class="n${row[i].scores[k] === top ? " win" : ""}">${fx(row[i].scores[k], 2)}<small class="un">${f(row[i].option)}</small></td>` : `<td class="n">${f(row[i].option)}</td><td class="n${row[i].scores[k] === top ? " win" : ""}">${fx(row[i].scores[k], 2)}</td>`).join("")}</tr>`; }).join("")}
    <tr class="t"><td class="l">Weighted score</td><td class="n">100 %</td>${IDS.map(i => `${sm ? "" : "<td></td>"}<td class="n${i === best.id ? " win" : ""}">${fx(row[i].total, 2)}</td>`).join("")}</tr><tr class="t"><td class="l">Rank</td><td></td>${IDS.map(i => `${sm ? "" : "<td></td>"}<td class="n">${row[i].rank}</td>`).join("")}</tr></tbody>`;
  $("mx-n").textContent = "Scores run from 1 for the worst option to 5 for the best, in proportion to the value. S3, power from the exhaust, was screened out because it does not cut fired heat.";
  const bars = (b, f, fmt) => { const v = IDS.map(i => f(opt(i))), hi = Math.max(1e-9, ...v.map(Math.abs)); $(b).innerHTML = IDS.map((i, j) => `<div class="bar${i === sel ? " on" : ""}"><span>${hd(i)}</span><div class="t"><i style="width:${Math.max(.6, Math.abs(v[j]) / hi * 100).toFixed(1)}%;background:${i === best.id ? "var(--rec)" : "var(--steel)"}"></i></div><span class="v">${fmt(v[j])}</span></div>`).join(""); };
  bars("npvbars", o => o.econ.npv / 1e6, v => fx(v, 2)); bars("co2bars", o => (o.econ.co2Year1 || 0) / 1000, v => fx(v, 1));
}
function drawEcon() {
  if (!m || !vis("econ")) return; const id = focusId(), o = opt(id), a = o.econ.annual, M = v => { const x = v / 1e6; return Math.abs(x) < .0005 ? "–" : x < 0 ? `(${fx(-x, 2)})` : fx(x, 2); };
  value(); $("val-h").textContent = `${id}${sel === "A" ? ", the best option" : ""}: NPV ${money(o.econ.npv)}, IRR ${fin(o.econ.irr) ? fx(o.econ.irr * 100, 0) + " %" : "none"}, payback ${fin(o.econ.payback) ? fx(o.econ.payback, 1) + " yr" : "none"}`;
  $("ec-h").innerHTML = `After-tax cash flow of ${id}, $M <small>incremental to today's plant</small>`;
  let cum = -o.capex; const r = inp.discountPct / 100, L = (l, f, c = "", z = "") => `<tr class="${c}"><td class="st">${l}</td><td class="n">${z}</td>${a.map(y => `<td class="n">${f(y)}</td>`).join("")}</tr>`;
  const cums = a.map(y => (cum += y.cash));
  $("ec-t").innerHTML = `<thead><tr><th class="st">Year</th><th class="n">0</th>${a.map(y => `<th class="n">${y.year}</th>`).join("")}</tr></thead><tbody>${L("Utilisation, %", y => fx(y.u * 100, 0), "sub")}${L("Gas price, $/GJ", y => fx(y.gasPrice, 2), "sub")}${L("Carbon price realised, $/t", y => fx(y.carbon, 0), "sub")}${L("Fuel saved", y => M(y.fuelSaving))}${L("Carbon cost avoided", y => M(y.carbonSaving))}${L("Fan and pump power", y => M(y.powerSaving))}${L("Operating and maintenance", y => M(-y.om))}${L("Cash flow before tax", y => M(y.fuelSaving + y.carbonSaving + y.powerSaving - y.om), "t")}${L("Income tax", y => M(-y.tax))}${L("Capital", () => "", "", M(-o.capex))}${L("Cash flow after tax", y => M(y.cash), "t", M(-o.capex))}${L(`Present value at ${fx(inp.discountPct, 1)} %`, y => M(y.cash / Math.pow(1 + r, y.t)), "", M(-o.capex))}${L("Cumulative cash", y => M(cums[y.t - 1]), "sub", M(-o.capex))}</tbody>`;
  drawCash(); drawWaterfall(); drawMc();
}
function drawChecks() {
  if (!m || !vis("check")) return; let list = []; try { list = E.runVerification(); } catch (e) { list = []; }
  const F = findings(), bad = F.filter(f => f[0] === "bad").length, rows = [["g", "Design rules on the inputs"], ...RULES.map(r => [r.test(inp) ? "ok" : "bad", r.label, ""]), ["g", "Checks on this case"], ...F.map(f => [f[0], `${f[1]}: ${f[2]}`, f[3] || ""]), ["g", "Textbook problems"], ...list.map(c => [c.pass ? "ok" : "bad", c.title, ""])];
  $("ck-n").textContent = bad ? `${bad} check${bad > 1 ? "s" : ""} not met` : "Every check passes";
  $("checks").innerHTML = `<tbody>${rows.map(r => r[0] === "g" ? `<tr class="g"><td colspan="2">${r[1]}</td></tr>` : `<tr><td class="l" style="white-space:normal">${statusIco(r[0])}${esc(r[1])}</td><td class="n">${esc(r[2])}</td></tr>`).join("")}</tbody>`;
  validation(); pinchExtras();
}
function drawBasis() { if (m && vis("basis")) assumptions(); }
