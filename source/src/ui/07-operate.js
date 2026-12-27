/* ---------------- operability: hot-oil loop, operating range, turbine trip, control, tube rupture, fouling ---------------- */
const OM = window.OperateModel;
let opCache = null, simDuty = {};
try { simDuty = JSON.parse(localStorage.getItem(KEY + "-sim") || "{}") || {}; } catch (e) { simDuty = {}; }
const saveSim = () => { try { localStorage.setItem(KEY + "-sim", JSON.stringify(simDuty)); } catch (e) { } };
function opData() { const key = JSON.stringify(inp); if (!opCache || opCache.key !== key || opCache.m !== m) opCache = { key, m, a: OM.analyse(m, SF) }; return opCache.a; }
const pc = (v, d = 0) => fin(v) ? fx(v * 100, d) + " %" : "–";
const pf = ok => ok ? '<span class="ok">Pass</span>' : '<span class="bad">Fail</span>';
const opOption = () => sel === "S1" || sel === "S2" ? sel : "S2";
const kpa = v => fx(v, 0).replace(/,/g, " ");
function loopRows(L) {
  const u = L.users, c2 = u.find(r => r.cold === "C2") || u[0];
  return [["Loop duty", `${mw(L.Q)} MW` + (L.deficit > 1 ? ` (${mw(L.deficit)} MW of the network's exhaust duty stays fired: WHRU cold-end limit)` : "")],
    ["Exhaust", `${fx(L.exhaustIn, 0)} to ${fx(L.exhaustOut, 0)} °C`], ["Oil supply / return", `${fx(L.supply, 0)} / ${fx(L.ret, 0)} °C`],
    ["Oil circulation", `${fx(L.m3h, 0)} m³/h, pump ${fx(L.pumpKw, 0)} kW`], ["WHRU area, design / clean", `${fx(L.aW, 0)} / ${fx(L.aWclean, 0)} m²` + (L.whruShells > 1 ? `, ${L.whruShells} shells` : "")],
    ...u.map(r => [`${r.id} to ${r.cold} (${esc(nm(r.cold))})`, `${mw(r.duty)} MW, ${fx(r.area, 0)} m², U ${fx(r.uf * 1000, 0)} W/m²K`]),
    ["Peak reboiler heat flux", c2 ? `${fx(c2.flux, 1)} kW/m² of ${fx(OM.OPS.heatFluxMax, 1)} allowed (${fx(c2.flux / OM.OPS.heatFluxMax * 100, 0)} %)` : "–"],
    ["Amine-side wall", c2 ? `${fx(c2.wall, 0)} °C (limit ${OM.OPS.amineSkinMax} °C)` : "–"], ["Oil film in the WHRU", `${fx(L.filmT, 0)} °C (limit ${OM.OPS.oilFilmMax} °C)`],
    ["Loop capital", `${money(L.total * 1.3 * 1.2 * (inp.capexFactor || 1))} incl. installation and contingency`]];
}
function coilInfo() {
  const o = m.S2, cl = o && o.coil; if (!cl) return null;
  return { cl, sub: `${fx(cl.rows, 0)} rows, ${fx(cl.area, 0)} m² finned surface, ${fx(cl.dp, 2)} kPa gas-side drop`,
    rows: [["Coil", `${cl.rows} rows × ${cl.nT} tubes, ${fx(cl.L, 2)} m long; face ${fx(cl.width, 2)} × ${fx(cl.L, 2)} m`],
      ["Tubes and fins", `2.0 in OD, 4 fins/in, 0.75 in high; ${fx(cl.tubeM, 0)} m of tube`],
      ["Finned surface", `${fx(cl.area, 0)} m² (${fx(cl.aReq, 0)} m² needed)`],
      ["Gas mass velocity", `${fx(cl.G, 1)} kg/m²·s; ${fx(cl.vFace, 1)} m/s face, ${fx(cl.vMax, 1)} m/s between tubes`],
      ["Gas side", `Re ${fx(cl.Re, 0)}, h ${fx(cl.ho, 0)} W/m²K, fin efficiency ${pc(cl.etaF)}`],
      ["Overall U", `${fx(cl.uO, 1)} W/m²K on the finned surface, LMTD ${fx(cl.lm, 0)} °C`],
      ["Pressure drop", `coil ${fx(cl.dpCoil, 2)} kPa + ducts and diverter ${fx(cl.basis.ductKpa, 2)} kPa = ${fx(cl.dp, 2)} kPa (${fx(cl.inH2O, 1)} in. H₂O); confirm against the turbine maker's exhaust limit`]],
    head: ["G, kg/m²·s", "Rows", "Face, m²", "Surface, m²", "ΔP, kPa", "ΔP, in. H₂O"],
    table: cl.table.map(t => ({ on: t.G === cl.G, cells: [fx(t.G, 0), t.rows, fx(t.aFace, 1), fx(t.area, 0), fx(t.dp, 2), fx(t.inH2O, 1)] })),
    note: `A faster gas velocity shrinks the coil but raises the pressure drop; ${fx(cl.G, 0)} kg/m²·s is the design point. The model's WHRU area (${fx(cl.modelArea, 0)} m²) is a bare-tube equivalent; the finned coil needs ${fx(cl.area, 0)} m² of extended surface on ${fx(cl.tubeM, 0)} m of tube. Correlations: Briggs and Young (heat transfer), Robinson and Briggs (pressure drop), Schmidt (fin efficiency).` };
}
function operate() {
  if (!m || !OM) return;
  const id = opOption(), A = opData(), o = m[id], L = id === "S2" ? o.loop : null, r = A.range[id], c = A.control[id], tr = A.rupture[id];
  const miss = r ? r.cases.filter(x => !x.met).length : 0;
  $("op-h").textContent = !r ? `${id} has no new exchangers to rate` : miss ? `${id} falls short in ${miss} of 12 operating cases` : `${id} meets every duty from 50 to 100 % throughput, winter and summer`;
  $("op-pick").hidden = sel === id;
  $("op-pick").innerHTML = sel === id ? "" : `<p>${sel === "A" ? "Today's plant" : "S4"} adds no heat exchangers, so there is nothing new to rate. Showing ${id}.</p><div class="row"><button type="button" class="btn" data-sel="S2">Show S2</button><button type="button" class="btn" data-sel="S1">Show S1</button></div>`;
  $("loop-sub").textContent = L ? (L.ok ? "every design check passes" : "a design check fails") : id === "S1" ? "S1 uses no exhaust heat" : "no exhaust match in this case";
  $("loop").innerHTML = L ? `<table class="ds"><tbody>${loopRows(L).map(([a, b]) => `<tr><th>${a}</th><td>${b}</td></tr>`).join("")}</tbody></table><table class="gt" style="margin-top:8px"><tbody>${L.checks.map(k => `<tr><td class="l">${statusIco(k.pass ? "ok" : "bad")}${esc(k.label)}</td><td class="n">${fx(k.value, 1)} ${esc(k.unit)}</td></tr>`).join("")}</tbody></table>`
    : `<p class="hint">${id === "S1" ? "S1 only re-pipes process streams. Pick S2 to see the hot-oil loop." : "The network sends no exhaust heat to a stream the oil can serve."}</p>`;
  $("flux-note").textContent = `The flux limit sets the oil supply: about ${fx(OM.maxOilSupply(121, (m.streams.find(s => s.id === "C2") || { h: 2 }).h), 0)} °C is the hottest supply that keeps the amine reboiler under 8,000 Btu/h·ft².`;
  // WHRU finned coil
  const ci = id === "S2" ? coilInfo() : null;
  $("coil-card").hidden = !ci;
  if (ci) { $("coil-sub").textContent = ci.sub; $("coil").innerHTML = `<table class="ds"><tbody>${ci.rows.map(([a, b]) => `<tr><th>${a}</th><td>${b}</td></tr>`).join("")}</tbody></table>`;
    $("coil-t").innerHTML = `<thead><tr>${ci.head.map((h, i) => `<th class="n">${h}</th>`).join("")}</tr></thead><tbody>${ci.table.map(t => `<tr${t.on ? ' class="on"' : ""}>${t.cells.map(c => `<td class="n">${c}</td>`).join("")}</tr>`).join("")}</tbody>`;
    $("coil-note").textContent = ci.note; }
  // operating range
  if (r) {
    const rows = [];
    ["winter", "summer"].forEach(s => [1, 0.75, 0.5].forEach(f => {
      const fo = r.cases.find(x => x.season === s && x.f === f && !x.clean), cl = r.cases.find(x => x.season === s && x.f === f && x.clean);
      rows.push(`<tr><td>${s === "winter" ? "Winter" : "Summer"}</td><td class="n">${fx(f * 100, 0)} %</td><td class="n">${mw(fo.fired)}</td><td class="n">${mw(fo.cooler)}</td><td class="n">${pc(cl.maxBypass)}</td><td class="n">${cl.loop ? pc(cl.loop.whru.divert) : "–"}</td><td class="n">${cl.loop ? fx(cl.loop.maxFlux, 1) : "–"}</td><td>${fo.met && cl.met ? pf(true) : pf(false)}</td></tr>`);
    }));
    $("range").innerHTML = `<thead><tr><th>Season</th><th class="n">Throughput</th><th class="n">Fired heat, MW</th><th class="n">Air cooling, MW</th><th class="n">Largest bypass</th><th class="n">WHRU diversion</th><th class="n">Peak flux, kW/m²</th><th>Duty met</th></tr></thead><tbody>${rows.join("")}</tbody>`;
    const bp = Object.entries(r.bypass).filter(([, v]) => v > 0.005).sort((a, b) => b[1] - a[1]);
    $("range-note").textContent = `Fired heat and cooling are at end of run (fouled); bypass, diversion and flux are for clean exchangers, the worst case for control. ` +
      (bp.length ? `Largest bypass: ${bp.slice(0, 3).map(([k, v]) => `${k} ${pc(v)}`).join(", ")}. ` : "") +
      (r.coolerSummer > r.coolerDesign + 1 ? `In summer the inlet heater is off, so the air coolers take ${mw(r.coolerSummer - r.coolerDesign)} MW more; size them for summer.` : "");
  } else { $("range").innerHTML = ""; $("range-note").textContent = ""; }
  // trip
  const tp = A.trip.pilot;
  $("trip-t").innerHTML = tp ? `<thead><tr><th>Standby</th><th class="n">Lowest duty</th><th class="n">Below 95 %</th><th class="n">Amine under-stripped</th><th class="n">Standby cost</th></tr></thead><tbody>${Object.values(A.trip).filter(Boolean).map(t => `<tr><td>${esc(t.label)}</td><td class="n">${pc(t.minPct)}</td><td class="n">${t.below95 ? fx(t.below95 / 60, 1) + " min" : "none"}</td><td class="n">${fx(t.underM3, 1)} m³</td><td class="n">${t.standbyCost > 1 ? money(t.standbyCost) + "/yr" : "–"}</td></tr>`).join("")}</tbody>` : "";
  $("trip-note").textContent = tp ? `The oil and metal in the loop hold about ${fx(tp.tau / 60, 0)} minutes of heat (time constant), so a turbine trip does not drop the reboiler at once. With the backup burner pilot lit, duty dips to ${pc(tp.minPct)} and ${fx(tp.underM3, 1)} m³ of amine (${fx(tp.underMin, 1)} min of circulation) leaves under-stripped; holding minimum fire avoids the dip but costs ${money(A.trip.minfire.standbyCost)} a year.` : "S2 is not in this case, so there is no loop to trip.";
  // control
  $("ctl-sub").textContent = c ? `${c.cvs} controlled variables, ${c.mvs} independent handles` : "";
  $("ctl").innerHTML = c ? `<thead><tr><th>Controlled variable</th><th>Handle</th><th class="n">Bypass size</th></tr></thead><tbody>${c.rows.map(x => `<tr><td>${esc(x.cv)}</td><td>${esc(x.mv)}</td><td class="n">${fin(x.size) ? pc(x.size) : "–"}</td></tr>`).join("")}</tbody>` : "";
  // tube rupture
  const cred = (tr || []).filter(x => x.credible);
  $("tr").innerHTML = tr && tr.length ? `<thead><tr><th>Unit</th><th>High-pressure side</th><th>Low-pressure side</th><th class="n">kPag</th><th>Credible</th></tr></thead><tbody>${tr.map(x => `<tr><td><b>${esc(x.unit)}</b></td><td>${esc(trunc(x.hpSide, 26))}</td><td>${esc(trunc(x.lpSide, 26))}</td><td class="n">${kpa(x.hp)} / ${kpa(x.lp)}</td><td>${x.credible ? '<span class="bad">Yes</span>' : "No"}</td></tr>`).join("")}</tbody>` : "";
  $("tr-note").textContent = cred.length ? `${cred.length} credible case${cred.length > 1 ? "s" : ""}: the low-pressure side's design pressure is below 10/13 of the high-pressure side. Each needs a relief path sized for tube rupture or a higher shell design pressure. ${cred.some(x => /^H2|Sales/.test(x.hpSide) && /C2|reboiler/i.test(x.lpSide)) ? "Sales gas against the amine reboiler is the one to design out: heat it through the oil loop instead." : ""}` : "No credible tube-rupture case.";
  // fouling
  const fr = o.n.exchangers.filter(x => x.type === "recovery" && x.duty > 1).map(x => {
    const ul = L && L.users.find(u => u.ids.includes(x.id));
    if (ul) return null;
    const R = OM.foulR(x.hot) + OM.foulR(x.cold), Ud = 1 / (1 / x.u + R);
    return `<tr><td><b>${esc(x.id)}</b></td><td>${esc(x.hot)} to ${esc(x.cold)}</td><td class="n">${fx(R, 3)}</td><td class="n">${fx(x.u * 1000, 0)}</td><td class="n">${fx(Ud * 1000, 0)}</td><td class="n">${fx(x.area, 0)}</td><td class="n">${fx(x.areaDesign || x.area, 0)}</td><td class="n">${pc((x.areaDesign || x.area) / x.area - 1)}</td></tr>`;
  }).filter(Boolean);
  if (L) {
    fr.push(`<tr><td><b>WHRU</b></td><td>H6 to oil</td><td class="n">${fx(OM.FOUL.flue + OM.FOUL.oil, 3)}</td><td class="n">${fx(L.uW * 1000, 0)}</td><td class="n">${fx(L.uWf * 1000, 0)}</td><td class="n">${fx(L.aWclean, 0)}</td><td class="n">${fx(L.aW, 0)}</td><td class="n">${pc(L.aW / L.aWclean - 1)}</td></tr>`);
    L.users.forEach(u => fr.push(`<tr><td><b>${esc(u.id)}</b></td><td>Oil to ${esc(u.cold)}</td><td class="n">${fx(u.rf, 3)}</td><td class="n">${fx(u.u * 1000, 0)}</td><td class="n">${fx(u.uf * 1000, 0)}</td><td class="n">${fx(u.areaClean, 0)}</td><td class="n">${fx(u.area, 0)}</td><td class="n">${pc(u.area / u.areaClean - 1)}</td></tr>`));
  }
  $("foul").innerHTML = `<thead><tr><th>Unit</th><th>Service</th><th class="n">R_f, m²K/kW</th><th class="n">U clean, W/m²K</th><th class="n">U design</th><th class="n">Area clean, m²</th><th class="n">Area design</th><th class="n">Extra</th></tr></thead><tbody>${fr.join("")}</tbody>`;
  $("foul-sub").textContent = inp.fouling === false ? "allowance off: areas are clean, so end-of-run cases fall short" : "TEMA design resistances, included in capital";
}
function drawFlux() { const box = $("flux"); if (!box || !m || !OM) return; const W = box.clientWidth, H = box.clientHeight; if (!W || !H) return; box.innerHTML = fluxSvg(W, H); }
function fluxSvg(W, H) {
  const c2 = m.streams.find(s => s.id === "C2"); if (!c2) return "";
  const u = 1 / (1 / OM.OPS.oilH + 1 / c2.h), lim = OM.OPS.heatFluxMax, smax = OM.maxOilSupply(c2.tt, c2.h);
  const L = 40, R = 30, T = 14, B = 30, x0 = 140, x1 = 200, ymax = 50;
  const X = t => L + (t - x0) / (x1 - x0) * (W - L - R), Y = q => T + (1 - q / ymax) * (H - T - B);
  let g = `<rect x="${L}" y="${T}" width="${Math.max(0, X(Math.min(x1, smax)) - L).toFixed(1)}" height="${H - T - B}" fill="var(--rec)" opacity=".12"/>`;
  for (let y = 0; y <= ymax; y += 10) g += `<line x1="${L}" x2="${W - R}" y1="${Y(y).toFixed(1)}" y2="${Y(y).toFixed(1)}" stroke="var(--line)"/><text class="m" x="${L - 6}" y="${(Y(y) + 4).toFixed(1)}" text-anchor="end" font-size="13">${y}</text>`;
  for (let t = x0; t <= x1; t += 10) g += `<text class="m" x="${X(t).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="13">${t}${t === x1 ? " °C" : ""}</text>`;
  g += `<line x1="${L}" x2="${W - R}" y1="${Y(lim).toFixed(1)}" y2="${Y(lim).toFixed(1)}" stroke="var(--flame)" stroke-dasharray="5 4"/><text x="${W - R}" y="${(Y(lim) + 17).toFixed(1)}" text-anchor="end" font-size="13" fill="var(--flame)">limit 25.2 kW/m²</text>`;
  g += `<line x1="${X(x0)}" x2="${X(x1)}" y1="${Y(u * (x0 - c2.tt)).toFixed(1)}" y2="${Y(u * (x1 - c2.tt)).toFixed(1)}" stroke="var(--ink)" stroke-width="3"/>`;
  const s = inp.oilSupply, q = u * (s - c2.tt);
  if (s >= x0 && s <= x1) g += `<circle cx="${X(s).toFixed(1)}" cy="${Y(q).toFixed(1)}" r="5.5" fill="var(--gold)" stroke="#000"/><text x="${(X(s) - 10).toFixed(1)}" y="${(Y(q) - 12).toFixed(1)}" text-anchor="end" font-size="13">${fx(s, 0)} °C, ${fx(q, 1)} kW/m²</text>`;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Amine reboiler heat flux against hot-oil supply temperature">${g}</svg>`;
}
function drawTrip() { const box = $("trip"); if (!box || !m || !OM) return; const W = box.clientWidth, H = box.clientHeight; if (!W || !H) return; box.innerHTML = tripSvg(W, H); }
function tripSvg(W, H) {
  const A = opData(), modes = Object.values(A.trip).filter(Boolean); if (!modes.length) return `<p class="hint">No hot-oil loop in this case.</p>`;
  const L = 44, R = 40, T = 14, B = 52, X = t => L + t / 1800 * (W - L - R), Y = p => T + (1 - p) * (H - T - B);
  const col = { pilot: "var(--ink)", minfire: "var(--rec)", cold: "var(--flame)" };
  let g = "";
  for (let p = 0; p <= 1.0001; p += 0.25) g += `<line x1="${L}" x2="${W - R}" y1="${Y(p).toFixed(1)}" y2="${Y(p).toFixed(1)}" stroke="var(--line)"/><text class="m" x="${L - 6}" y="${(Y(p) + 4).toFixed(1)}" text-anchor="end" font-size="13">${fx(p * 100, 0)}%</text>`;
  for (let t = 0; t <= 1800; t += 300) g += `<text class="m" x="${X(t).toFixed(1)}" y="${H - B + 18}" text-anchor="middle" font-size="13">${t / 60}${t === 1800 ? " min" : ""}</text>`;
  modes.forEach((t, i) => {
    g += `<polyline fill="none" stroke="${col[t.mode]}" stroke-width="2.5" points="${t.series.map(p => `${X(p.t).toFixed(1)},${Y(p.pct).toFixed(1)}`).join(" ")}"/>`;
    const lx = L + i * Math.max(120, (W - L - R) / 3);
    g += `<line x1="${lx}" x2="${lx + 18}" y1="${H - 12}" y2="${H - 12}" stroke="${col[t.mode]}" stroke-width="3"/><text x="${lx + 24}" y="${H - 7}" font-size="13">${esc(t.label)}</text>`;
  });
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Amine reboiler duty after a turbine trip for three backup standby modes">${g}</svg>`;
}
/* ---------------- pinch extras: total annualised cost, simulator cross-check ---------------- */
function tacInfo() { const A = opData(), t = A.tac, cur = t.pts.reduce((a, p) => Math.abs(p.dt - inp.dTmin) < Math.abs(a.dt - inp.dTmin) ? p : a, t.pts[0]); return { t, cur }; }
/* ---------------- exergy (second law) ---------------- */
const X0 = 288.15, XPHI = 1.04;   // dead state 15 °C, 101.3 kPa; chemical exergy of natural gas / LHV (Szargut; Kotas)
const xK = t => t + 273.15;
const xTm = (a, b) => { const A = xK(a), B = xK(b); return Math.abs(A - B) < 1e-6 ? A : (A - B) / Math.log(A / B); };
const xQ = (q, a, b) => q * (1 - X0 / xTm(a, b));
const xFlow = (cp, t) => { const T = xK(t); return T <= X0 ? 0 : cp * ((T - X0) - X0 * Math.log(T / X0)); };
const XPLACE = [["fired", "Fired heaters", "var(--flame)"], ["stack", "Exhaust to stack", "var(--stack)"], ["air", "Air coolers and fans", "var(--steel)"], ["rec", "Recovery exchangers", "var(--rec)"], ["loop", "Hot-oil loop", "#c8741c"]];
let xCache = null;
const XNAME = { fired: "fired", air: "air", rec: "rec", loop: "loop", stack: "stack" };
function exergy(id) {
  const key = JSON.stringify([id, inp]); if (xCache && xCache[key] && xCache.m === m) return xCache[key];
  if (!xCache || xCache.m !== m) xCache = { m };
  const r = OM.exergy(m, id), lab = { "H6>oil": "Exhaust to hot oil", pump: "Oil pump power" };
  r.units = r.rows.map(([place, unit, kind, q, hi, ho, ci, co, cp, loss, tag]) => ({ id: unit, place, q: kind === "power" || kind === "fuel" ? 0 : q, loss,
    what: place === "fired" ? `Fuel to ${nm(tag)}` : place === "air" ? `${nm(tag)} to air` : place === "stack" ? `Exhaust leaves at ${fx(hi, 0)} °C` : lab[tag] || (String(tag).startsWith("oil>") ? `Hot oil to ${nm(tag.slice(4)).toLowerCase()}` : String(tag).split(">").map((x, i) => i ? nm(x).toLowerCase() : nm(x)).join(" to ")) })).sort((a, b) => b.loss - a.loss);
  xCache[key] = r; return r;
}
function exergySvg(W) {
  const ids = ["A", "S4", "S1", "S2"], rows = ids.map(exergy), max = Math.max(...rows.map(r => r.lost)) / 1000;
  const sm = W < 520, L = sm ? 50 : 74, R = sm ? 62 : 112, T = 8, RH = 44, H = T + rows.length * RH + 46, X = v => L + v / 1000 / max * (W - L - R);
  let g = "";
  rows.forEach((r, i) => {
    const y = T + i * RH + 8; let x = L;
    g += `<text x="${L - 10}" y="${y + 19}" text-anchor="end" font-size="14" font-weight="600">${r.id === "A" ? "Today" : r.id}</text>`;
    XPLACE.forEach(([k, lab, c]) => { const v = r.parts[k]; if (v < 1) return; const w = X(v) - L; g += `<rect x="${x.toFixed(1)}" y="${y}" width="${Math.max(0.5, w).toFixed(1)}" height="26" fill="${c}" data-tip="${lab}: ${mw(v)} MW"/>`; x += w; });
    g += `<text x="${(x + 8).toFixed(1)}" y="${y + 18}" font-size="13">${mw(r.lost)} MW${sm ? "" : `, ψ ${fx(r.psi * 100, 0)} %`}</text>`;
  });
  let ly = T + rows.length * RH + 14, lx = 0;
  XPLACE.filter(([k]) => rows.some(r => r.parts[k] >= 1)).forEach(([k, lab, c]) => { const w = 30 + lab.length * 6.6; if (lx + w > W && lx > 0) { lx = 0; ly += 22; }
    g += `<rect x="${lx}" y="${ly}" width="12" height="12" fill="${c}"/><text class="m" x="${lx + 17}" y="${ly + 11}" font-size="12">${lab}</text>`; lx += w; });
  return { H: ly + 26, svg: `<svg viewBox="0 0 ${W} ${ly + 26}" role="img" aria-label="Exergy lost by option and place">${g}</svg>` };
}
function drawExergy() { const box = $("exg"); if (!box || !m) return; const W = box.clientWidth; if (!W) return; box.innerHTML = exergySvg(Math.max(W, 330)).svg; }
function exergyText() {
  const a = exergy("A"), b = exergy(focusId() === "A" ? "S2" : focusId()), f = b.id;
  const big = XPLACE.map(([k, lab]) => [lab, a.parts[k]]).sort((p, q) => q[1] - p[1])[0];
  return `Today the heating and cooling system turns ${fx(a.psi * 100, 0)} % of the exergy it is given into heat the process can use; the largest loss is ${big[0].toLowerCase()} (${mw(big[1])} MW). ${f} raises that to ${fx(b.psi * 100, 0)} % and cuts fuel exergy from ${mw(a.fuel)} to ${mw(b.fuel)} MW. Losses are measured against a 15 °C dead state; fuel exergy is 1.04 × LHV. The balance closes within ${fx(Math.max(...["A", "S4", "S1", "S2"].map(i => { const x = exergy(i); return Math.abs(x.residual) / x.input * 100; })), 1)} % of the input; the gap is stream splitting in the S1 and S2 networks.`;
}
function pinchExtras() {
  if (!m || !OM) return;
  { const ids = ["A", "S4", "S1", "S2"], xs = ids.map(exergy), f = exergy(focusId() === "A" ? "S2" : focusId());
    $("exg-t").innerHTML = `<thead><tr><th></th>${ids.map(i => `<th class="n">${i === "A" ? "Today" : i}</th>`).join("")}</tr></thead><tbody>${[
      ["Fuel exergy burned, MW", x => mw(x.fuel)], ["Exergy given to the process, MW", x => mw(x.out)], ["Exergy lost, MW", x => mw(x.lost)], ["Second-law efficiency ψ", x => fx(x.psi * 100, 1) + " %"], ["Exhaust leaves at, °C", x => fx(x.tStack, 0)]
    ].map(([lab, fn]) => `<tr><th>${lab}</th>${xs.map(x => `<td class="n">${fn(x)}</td>`).join("")}</tr>`).join("")}</tbody>`;
    $("exg-note").textContent = exergyText();
    $("exg-u-h").textContent = `Largest losses in ${f.id}`;
    $("exg-u").innerHTML = `<thead><tr><th>Unit</th><th>Where</th><th class="n">Heat, MW</th><th class="n">Exergy lost, MW</th></tr></thead><tbody>${f.units.slice(0, 8).map(u => `<tr><td><b>${esc(u.id)}</b></td><td>${esc(u.what)}</td><td class="n">${u.q ? mw(u.q) : "–"}</td><td class="n">${mw(u.loss)}</td></tr>`).join("")}</tbody>`; }
  const { t, cur } = tacInfo(), b = t.best, near = t.pts.filter(p => p.tac <= b.tac * 1.05);
  $("tac-dt").textContent = `${fx(inp.dTmin, 0)} °C`;
  $("tac-t").innerHTML = `<table class="ds"><tbody><tr><th>Total at ${fx(cur.dt, 0)} °C</th><td>${money(cur.tac)}/yr (${money(cur.annCap)} capital, ${money(cur.energy)} energy)</td></tr>
    <tr><th>Lowest total</th><td>${money(b.tac)}/yr at ${fx(b.dt, 0)} °C</td></tr><tr><th>Within 5 % of the lowest</th><td>${near.length ? `${fx(Math.min(...near.map(p => p.dt)), 0)} to ${fx(Math.max(...near.map(p => p.dt)), 0)} °C` : "–"}</td></tr>
    <tr><th>Basis</th><td>Bath-formula area targets, Turton costs, capital over ${m.utilization.length} years at ${fx(inp.discountPct, 1)} % (CRF ${fx(t.crf, 3)}), fired heat at ${"$" + fx(t.heatPrice, 2)}/GJ incl. carbon</td></tr></tbody></table>
    <p class="hint">${cur.tac <= b.tac * 1.05 ? `The chosen ΔTmin sits within 5 % of the lowest total annualised cost.` : `The chosen ΔTmin costs ${fx((cur.tac / b.tac - 1) * 100, 0)} % more per year than the lowest point.`} Below 10 °C, shell-and-tube units get long and multi-shell, and the bypass and fouling margins that keep the network controllable shrink.</p>`;
  const rows = m.streams.map(s => { const d = s.cp * Math.abs(s.ts - s.tt), v = simDuty[s.id], diff = fin(v) && d > 0 ? v / d - 1 : null;
    return `<tr><td><b>${s.id}</b></td><td>${esc(nm(s.id))}</td><td class="n">${fx(d, 0)}</td><td class="n"><input type="number" inputmode="decimal" step="any" data-sim="${s.id}" value="${fin(v) ? v : ""}" aria-label="Simulator duty for ${s.id}, kW"></td><td class="n">${diff === null ? "–" : fx(diff * 100, 1) + " %"}</td><td>${diff === null ? "" : Math.abs(diff) <= 0.05 ? pf(true) : pf(false)}</td></tr>`; });
  $("simx").innerHTML = `<thead><tr><th>ID</th><th>Stream</th><th class="n">App duty, kW</th><th class="n">Simulator, kW</th><th class="n">Difference</th><th>Within 5 %</th></tr></thead><tbody>${rows.join("")}</tbody>`;
}
document.addEventListener("change", ev => { const i = ev.target.closest && ev.target.closest("[data-sim]"); if (!i) return; const v = parseFloat(i.value); if (fin(v) && v > 0) simDuty[i.dataset.sim] = v; else delete simDuty[i.dataset.sim]; saveSim(); pinchExtras(); });
function drawTac() { const box = $("tac"); if (!box || !m || !OM) return; const W = box.clientWidth, H = box.clientHeight; if (!W || !H) return; box.innerHTML = tacSvg(W, H); }
function tacSvg(W, H) {
  const { t, cur } = tacInfo(), pts = t.pts, ymax = Math.ceil(Math.max(...pts.map(p => p.tac)) / 1e6 * 1.1 * 2) / 2;
  const L = 44, R = 34, T = 14, B = 52, X = d => L + (d - 4) / 36 * (W - L - R), Y = v => T + (1 - v / 1e6 / ymax) * (H - T - B);
  let g = "";
  for (let y = 0; y <= ymax + 1e-9; y += ymax > 2 ? 1 : 0.5) g += `<line x1="${L}" x2="${W - R}" y1="${Y(y * 1e6).toFixed(1)}" y2="${Y(y * 1e6).toFixed(1)}" stroke="var(--line)"/><text class="m" x="${L - 6}" y="${(Y(y * 1e6) + 4).toFixed(1)}" text-anchor="end" font-size="13">${fx(y, 1)}</text>`;
  for (let d = 5; d <= 40; d += 5) g += `<text class="m" x="${X(d).toFixed(1)}" y="${H - B + 18}" text-anchor="middle" font-size="13">${d}${d === 40 ? " °C" : ""}</text>`;
  const ser = [["annCap", "Capital, annualised", "var(--gold)"], ["energy", "Fired heat and fans", "var(--steel)"], ["tac", "Total", "var(--ink)"]];
  ser.forEach(([k, lab, c], i) => {
    g += `<polyline fill="none" stroke="${c}" stroke-width="${k === "tac" ? 3 : 2}" points="${pts.map(p => `${X(p.dt).toFixed(1)},${Y(p[k]).toFixed(1)}`).join(" ")}"/>`;
    const lx = L + i * Math.max(150, (W - L - R) / 3); g += `<line x1="${lx}" x2="${lx + 18}" y1="${H - 12}" y2="${H - 12}" stroke="${c}" stroke-width="3"/><text x="${lx + 24}" y="${H - 7}" font-size="13">${lab}</text>`;
  });
  g += `<circle cx="${X(cur.dt).toFixed(1)}" cy="${Y(cur.tac).toFixed(1)}" r="5.5" fill="var(--gold)" stroke="#000"/><text x="${(X(cur.dt) + 9).toFixed(1)}" y="${(Y(cur.tac) - 9).toFixed(1)}" font-size="13">ΔTmin ${fx(cur.dt, 0)} °C</text>`;
  g += `<text class="m" x="${L + 4}" y="${T + 10}" font-size="13">$M/yr</text>`;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Total annualised cost against minimum approach temperature">${g}</svg>`;
}
function operateReport() {
  if (!m || !OM) return "";
  const A = opData(), id = opOption(), L = id === "S2" ? m.S2.loop : null, r = A.range[id], c = A.control[id], tr = A.rupture[id] || [];
  const T = (cap, head, rows, num = []) => rTable(cap, head, rows, num, "sm");
  let h = `<h2 class="pb">Operability, ${id}</h2>`;
  if (L) h += `${rFig(fluxSvg(720, 240), "Peak heat flux in the amine reboiler against the oil supply temperature.")}${T("Design checks of the oil loop", ["Design check", "Value", "Result"], L.checks.map(k => [esc(k.label), `${fx(k.value, 1)} ${esc(k.unit)}`, k.pass ? "Pass" : "Fail"]), [1])}`;
  const ci = L ? coilInfo() : null;
  if (ci) h += `${T("Finned coil against gas mass velocity", ci.head, ci.table.map(t => t.cells), [0, 1, 2, 3, 4, 5])}<p class="meta">${esc(ci.note)}</p>`;
  if (r) {
    const rows = [];
    ["winter", "summer"].forEach(s => [1, 0.75, 0.5].forEach(f => { const fo = r.cases.find(x => x.season === s && x.f === f && !x.clean), cl = r.cases.find(x => x.season === s && x.f === f && x.clean);
      rows.push([s === "winter" ? "Winter" : "Summer", fx(f * 100, 0) + " %", mw(fo.fired), mw(fo.cooler), pc(cl.maxBypass), cl.loop ? pc(cl.loop.whru.divert) : "–", fo.met && cl.met ? "Pass" : "Fail"]); }));
    h += `${T("Operating range, each exchanger rated off design", ["Season", "Throughput", "Fired, MW", "Cooling, MW", "Bypass (clean)", "WHRU diversion", "Duty met"], rows, [1, 2, 3, 4, 5])}`;
  }
  const trips = Object.values(A.trip).filter(Boolean);
  if (trips.length) h += `${rFig(tripSvg(720, 260), "Reboiler duty after a turbine trip, for three ways to keep the backup burner ready.")}${T("Turbine trip", ["Standby", "Lowest duty", "Below 95 %", "Under-stripped amine", "Standby cost"], trips.map(t => [esc(t.label), pc(t.minPct), t.below95 ? fx(t.below95 / 60, 1) + " min" : "none", fx(t.underM3, 1) + " m³", t.standbyCost > 1 ? money(t.standbyCost) + "/yr" : "–"]), [1, 2, 3, 4])}`;
  if (c) h += `${T(`Control structure, ${c.cvs} controlled variables and ${c.mvs} handles`, ["Controlled variable", "Handle", "Bypass size"], c.rows.map(x => [esc(x.cv), esc(x.mv), fin(x.size) ? pc(x.size) : "–"]), [2])}`;
  if (tr.length) h += `${T("Tube-rupture screen, API 521 10/13 rule", ["Unit", "High-pressure side", "Low-pressure side", "Design, kPag", "Credible"], tr.map(x => [esc(x.unit), esc(x.hpSide), esc(x.lpSide), `${kpa(x.hp)} / ${kpa(x.lp)}`, x.credible ? "Yes" : "No"]), [3])}`;
  const { t, cur } = tacInfo();
  h += `<h3>Total annualised cost against ΔTmin</h3><p>At ${fx(cur.dt, 0)} °C the total is ${money(cur.tac)}/yr; the lowest is ${money(t.best.tac)}/yr at ${fx(t.best.dt, 0)} °C.</p>${rFig(tacSvg(720, 300), "Total annualised cost against ΔTmin.")}`;
  const sims = m.streams.filter(s => fin(simDuty[s.id]));
  if (sims.length) h += `${T("Simulator cross-check", ["Stream", "App, kW", "Simulator, kW", "Difference"], sims.map(s => { const d = s.cp * Math.abs(s.ts - s.tt); return [s.id + " " + esc(nm(s.id)), fx(d, 0), fx(simDuty[s.id], 0), fx((simDuty[s.id] / d - 1) * 100, 1) + " %"]; }), [1, 2, 3])}`;
  return h;
}
