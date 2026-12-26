const RULES = [
  { id: "acid", keys: ["acidGasPct"], label: "Acid gas of at least 0.5 %", why: "Below 0.5 % the feed is effectively sweet: the amine unit and its reboiler would not be needed, so the retrofit options do not apply.", test: i => i.acidGasPct >= 0.5, fix: { acidGasPct: 0.5 } },
  { id: "stack", keys: ["stackT"], label: "Exhaust stack limit of at least 120 °C", why: "Cooling turbine exhaust below about 120 °C risks water and acid condensing in the stack and ducting.", test: i => i.stackT >= 120, fix: { stackT: 120 } },
  { id: "oilflux", keys: ["oilSupply"], label: "Hot-oil supply of 165 °C or less", why: "Hotter oil pushes the amine reboiler's peak heat flux past 8,000 Btu/h·ft² (25 kW/m²), where MDEA degrades faster and the tubes risk film boiling.", test: i => i.oilSupply <= window.OperateModel.maxOilSupply(121, 2.0) + 0.01, fix: { oilSupply: 165 } },
  { id: "oildt", keys: ["oilSupply", "dTmin"], label: "Hot-oil loop ΔT of at least 10 °C", why: "The amine boils at about 121 °C, so the oil must return at least ΔTmin + 5 °C above that, and the supply must sit 10 °C above the return. A large ΔTmin leaves no room under the heat-flux limit.", test: i => i.oilSupply - Math.ceil((121 + i.dTmin + 5) / 5) * 5 >= 10, fix: i => Math.ceil((126 + i.dTmin) / 5) * 5 + 10 <= 165 ? { oilSupply: 165 } : { oilSupply: 165, dTmin: 25 } },
  { id: "steam", keys: ["s4CutPct"], label: "S4 cut of 25 % or less", why: "A deeper cut takes the amine steam ratio below 0.09 kg/L (0.75 lb/gal), where the lean amine may not regenerate enough to keep sales gas on spec.", test: i => i.s4CutPct <= 25, fix: { s4CutPct: 25 } },
];
function modelChecks(mm) {
  const out = [], opts = IDS.map(id => id === "A" ? mm.A : mm[id]);
  const finite = opts.every(o => fin(o.qh) && fin(o.qc) && fin(o.capex) && fin(o.econ.npv));
  out.push({ label: "Every result is a real number", pass: finite });
  out.push({ label: "No negative heating or cooling", pass: opts.every(o => o.qh > -1 && o.qc > -1) });
  let gap = 0; try { gap = Math.max(...IDS.map(id => { const d = sankeyData(id, mm); return Math.abs(d.lt - d.rt); })); } catch (e) { gap = Infinity; }
  out.push({ label: "Heat in equals heat out for every option", pass: gap < 1, detail: `largest gap ${fx(gap, 1)} kW` });
  const ex = ["S1", "S2"].flatMap(id => mm[id].n.exchangers.filter(x => x.type === "recovery"));
  const bad = ex.filter(x => !(x.approachOk ?? x.minApproach >= mm.inp.dTmin - 0.5) || x.hotIn < x.coldOut - 0.01 || x.hotOut < x.coldIn - 0.01);
  out.push({ label: `Every exchanger keeps at least ΔTmin (${fx(mm.inp.dTmin, 0)} °C, +20 °C on exhaust) with no temperature cross, boiling taken as isothermal`, pass: !bad.length, detail: bad.length ? bad.map(x => x.id).join(", ") : "" });
  if (OM) {
    const up = ["S1", "S2"].flatMap(id => OM.matchTable(mm[id].n, id === "S2" ? mm.streams : mm.proc).filter(z => z.unit && z.lowest < -0.5));
    out.push({ label: "Heat only moves to the same temperature interval or a cooler one", pass: !up.length, detail: up.map(z => `${z.hot} to ${z.cold}`).join(", ") });
    const hx = ex.filter(x => x.design && x.hot !== "H6" || x.viaLoop), nr = hx.filter(x => !x.design.rate || x.design.aInst < Math.max(x.design.aReq, x.design.rate.aRated) - 0.05);
    out.push({ label: "Every shell-and-tube exchanger is a standard size that covers its area within the velocity and pressure-drop limits", pass: !nr.length, detail: nr.map(x => x.id).join(", ") });
  }
  const t1 = mm.S1.qh >= mm.targetsProc.qhMin - 1, t2 = mm.S2.qh >= mm.targetsAll.qhMin - 1;
  out.push({ label: "No option beats its pinch target", pass: t1 && t2 });
  const lp = mm.S2.loop;
  if (lp) out.push({ label: "Hot-oil loop meets its design checks", pass: lp.ok, detail: lp.ok ? "" : lp.checks.filter(c => !c.pass).map(c => c.label.split(":")[0]).join(", ") });
  return out;
}
const tip = $("tip");
const tipMove = ev => {
  const el = ev.target.closest && ev.target.closest("[data-tip]");
  if (!el) { tip.classList.remove("on"); return; }
  tip.textContent = el.getAttribute("data-tip"); tip.classList.add("on");
  const w = tip.offsetWidth, hh = tip.offsetHeight; let x = ev.clientX + 14, y = ev.clientY + 16;
  if (x + w > innerWidth - 8) x = ev.clientX - w - 10; if (y + hh > innerHeight - 8) y = ev.clientY - hh - 12;
  tip.style.left = x + "px"; tip.style.top = y + "px";
};
document.addEventListener("pointermove", tipMove);
document.addEventListener("pointerdown", ev => { if (ev.pointerType === "mouse") tip.classList.remove("on"); else { tipMove(ev); clearTimeout(tipMove.t); tipMove.t = setTimeout(() => tip.classList.remove("on"), 2200); } });
document.addEventListener("pointerleave", () => tip.classList.remove("on"));
document.addEventListener("scroll", () => tip.classList.remove("on"), true);

function exportFile(kind) {
  if (!m) return;
  let text, name;
  if (kind === "options") { name = "heat-recovery-options.csv"; text = "option,name,fired_heat_kW,air_cooling_kW,capex,npv,irr,payback_yr,co2e_t_per_yr,score,rank\n" + m.options.map(o => [o.id, `"${o.id === "A" ? "Do nothing" : SF.OPTION_INFO[o.id].name}"`, o.qh.toFixed(0), o.qc.toFixed(0), o.capex.toFixed(0), o.econ.npv.toFixed(0), fin(o.econ.irr) ? o.econ.irr.toFixed(4) : "", fin(o.econ.payback) ? o.econ.payback.toFixed(2) : "", (o.econ.co2Year1 || 0).toFixed(0), o.score.toFixed(3), o.rank].join(",")).join("\n"); }
  else if (kind === "streams") { name = "heat-recovery-streams.csv"; text = "id,name,type,supply_C,target_C,cp_kW_per_K,duty_kW\n" + m.streams.map(s => [s.id, `"${s.name}"`, s.type, s.ts, s.tt, s.cp.toFixed(3), duty(s).toFixed(1)].join(",")).join("\n"); }
  else { name = "heat-recovery-case.json"; text = JSON.stringify({ inputs: inp, base: { firedKw: m.base.qh, airKw: m.base.qc }, options: m.options.map(o => ({ id: o.id, firedKw: o.qh, airKw: o.qc, capex: o.capex, npv: o.econ.npv, irr: o.econ.irr, payback: o.econ.payback, co2eYear1: o.econ.co2Year1, score: o.score, rank: o.rank })) }, null, 2); }
  const box = $("exbox"), msg = $("exmsg"), ta = box.querySelector("textarea");
  const say = (t2, withText) => { box.hidden = false; msg.textContent = t2; ta.hidden = !withText; ta.value = withText ? text : ""; };
  const copy = pre => { try { navigator.clipboard.writeText(text).then(() => say(`${pre}Copied ${name} to the clipboard.`, false), () => say(`${pre}Select the text below and copy it.`, true)); } catch (e) { say(`${pre}Select the text below and copy it.`, true); } };
  window.nativeApp.saveFile(name, text).then(r => { if (r && r.saved) say(`Saved to ${r.path}`, false); else box.hidden = true; }, () => copy("Saving failed. "));
}


/* ---------------- exchanger network: grid diagram and datasheets ---------------- */
let netSel = null;
const UNAME = { recovery: "Heat recovery exchanger", heater: "Fired heat (hot oil from a fired heater)", cooler: "Air cooler" };
const isOld = u => /^Existing/.test(u.status || "");
const trunc = (t, n) => { t = String(t || ""); return t.length > n ? t.slice(0, n - 1) + "…" : t; };
function netData(id) {
  if (id === "S1" || id === "S2") {
    const o = opt(id), n = o.n, ss = id === "S2" ? m.streams : m.proc;
    const units = n.exchangers.filter(x => x.duty >= 1).map(x => {
      const u = { id: x.id, type: x.type, hot: x.hot, cold: x.cold, region: x.region, duty: x.duty, area: x.area, u: x.u, hi: x.hotIn, ho: x.hotOut, ci: x.coldIn, co: x.coldOut, hs: nm(x.hot), cs: nm(x.cold), status: x.type === "recovery" ? (o.status[x.id] || "New") : "",
        hx: x.hotOut, dz: x.design || null, costNew: x.costNew || 0, areaNew: x.areaNew || 0, approachReq: x.approachReq, viaLoop: !!x.viaLoop, boiling: !!x.boiling };
      if (x.viaLoop && o.loop) { u.hs = "Hot oil from the WHRU"; u.hi = o.loop.supply; u.ho = o.loop.ret; const lr = o.loop.users.find(z => z.ids.includes(x.id)); if (lr) u.sent = lr.duty; if (u.dz && OM && lr && Math.abs(lr.coldIn - lr.coldOut) < 0.01) { u.ci = lr.coldIn; u.co = lr.coldOut; u.boiling = true; } }
      if (x.type === "heater") { u.hi = n.hotUtility.supply; u.ho = n.hotUtility.return; u.hs = "Hot oil from fired heater"; }
      if (x.type === "cooler") { u.ci = n.coldUtility.supply; u.co = n.coldUtility.return; u.cs = "Air"; }
      return u;
    });
    return { id, streams: ss, units, pinch: fin(n.targets.pinchHot) ? { hot: n.targets.pinchHot, cold: n.targets.pinchCold } : null, vent: (n.vented || []).reduce((a, v) => a + v.q, 0), minUnits: n.minUnitsTarget };
  }
  const b = id === "A" ? m.base : m.S4.base, ss = id === "A" ? m.streams : m.S4.streams, by = Object.fromEntries(ss.map(x => [x.id, x]));
  const units = []; let k = 0;
  b.matches.filter(x => x.q > 0).forEach(x => { k++; const h = by[x.hot], c = by[x.cold], L = E.lmtd(h.ts - x.coldOut, x.hotOut - c.ts);
    units.push({ id: "X-0" + k, type: "recovery", hot: x.hot, cold: x.cold, region: "single", duty: x.q, area: x.area, u: x.area > 0 ? x.q / (x.area * L) : null, hi: h.ts, ho: x.hotOut, ci: c.ts, co: x.coldOut, hs: nm(x.hot), cs: nm(x.cold), status: "Existing" }); });
  const rin = sid => units.filter(u => u.cold === sid).reduce((a, u) => a + u.duty, 0), rout = sid => units.filter(u => u.hot === sid).reduce((a, u) => a + u.duty, 0);
  let nh = 0, nc = 0, vent = 0;
  ss.filter(x => x.type === "cold").forEach(x => { const q = duty(x) - rin(x.id); if (q > 1) { nh++; const r = units.find(u => u.cold === x.id); units.push({ id: "F-0" + nh, type: "heater", hot: "HU", cold: x.id, region: "single", duty: q, area: null, u: null, hi: null, ho: null, ci: r ? r.co : x.ts, co: x.tt, hs: "Fired heater", cs: nm(x.id), status: "" }); } });
  ss.filter(x => x.type === "hot").forEach(x => { const q = duty(x) - rout(x.id); if (q <= 1) return; if (x.soft) { vent += q; return; } nc++; const r = units.find(u => u.hot === x.id); units.push({ id: "AC-0" + nc, type: "cooler", hot: x.id, cold: "CU", region: "single", duty: q, area: null, u: null, hi: r ? r.ho : x.ts, ho: x.tt, ci: null, co: null, hs: nm(x.id), cs: "Air", status: "" }); });
  return { id, streams: ss, units, pinch: null, vent, minUnits: null };
}
// Drawn the way the pinch textbooks do it: hot streams left to right, cold streams right to left, one column of heaters,
// one column per recovery exchanger, one column of coolers, and the temperature after each unit written on the stream.
function gridSvg(d, selId, width) {
  const w0 = width || 1160, sm = w0 < 640, R = sm ? 8 : 9, FS = sm ? 11.5 : 13;
  const hot = d.streams.filter(x => x.type === "hot").sort((a, b) => b.ts - a.ts), cold = d.streams.filter(x => x.type === "cold").sort((a, b) => b.tt - a.tt), rows = [...hot, ...cold];
  const RH = sm ? 47 : 43, SPLIT = 20, LG = sm ? 92 : 196, RG = sm ? 12 : 206, PAD = sm ? 16 : 34, TOP = d.pinch ? 44 : 30;
  const heat = u => u.type === "heater" ? u.co : u.hi, own = u => u.type === "heater" ? u.cold : u.hot, cols = [];
  (d.pinch ? [d.units.filter(u => u.region !== "below"), d.units.filter(u => u.region === "below")] : [d.units]).forEach((side, i) => {
    if (i) cols.push({ pinch: true });
    ["heater", "recovery", "cooler"].forEach(type => {
      const list = side.filter(u => u.type === type).sort((a, b) => (heat(b) || 0) - (heat(a) || 0));
      if (type === "recovery") { list.forEach(u => cols.push({ units: [u] })); return; }
      const packs = []; list.forEach(u => { let c = packs.find(z => !z.some(v => own(v) === own(u))); if (!c) packs.push(c = []); c.push(u); });
      packs.forEach(units => cols.push({ units }));
    });
  });
  const W = Math.max(w0, LG + RG + 2 * PAD + cols.length * (sm ? 29 : 62)), cw = (W - LG - RG - 2 * PAD) / Math.max(1, cols.length), x0 = LG, x1 = W - RG;
  cols.forEach((c, i) => { c.x = x0 + PAD + cw * (i + .5); });
  const H = TOP + rows.length * RH + SPLIT + 6, yAt = i => TOP + i * RH + RH / 2 + (i >= hot.length ? SPLIT : 0), yOf = sid => { const i = rows.findIndex(r => r.id === sid); return i < 0 ? null : yAt(i); };
  const T = (x, y, t, o = "") => `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="${FS}" ${o}>${t}</text>`, end = 'text-anchor="end"', mid = 'text-anchor="middle"';
  let g = sm ? "" : T(0, 14, "Stream", 'class="m"') + T(x0 - 10, 14, "°C", end + ' class="m"') + T(x1 + 18, 14, "°C", 'class="m"') + T(W - 62, 14, "CP, kW/K", end + ' class="m"') + T(W - 1, 14, "MW", end + ' class="m"');
  rows.forEach((r, i) => {
    const y = yAt(i), isHot = r.type === "hot", col = isHot ? "var(--flame)" : "var(--steel)", last = r.soft ? r.tt + d.vent / r.cp : isHot ? r.tt : r.ts;
    g += sm ? T(0, y - 1, esc(r.id), 'font-weight="600"') + `<text x="0" y="${y + 12}" font-size="11" class="m">${esc(trunc(nm(r.id, true), 17))}</text>` + T(x0 + 1, y - 5, fx(isHot ? r.ts : r.tt, 0), 'class="m"') + T(x1 + 6, y - 5, fx(last, 0), end + ' class="m"')
      : T(0, y + 4.5, esc(r.id), 'font-weight="600"') + T(28, y + 4.5, esc(nm(r.id, true))) + T(x0 - 10, y + 4.5, fx(isHot ? r.ts : r.tt, 0), end) + T(x1 + 18, y + 4.5, fx(last, 0) + (r.soft && d.vent > 1 ? " to stack" : "")) + T(W - 62, y + 4.5, fx(r.cp, 1), end) + T(W - 1, y + 4.5, mw(duty(r)), end);
    g += `<path d="M${x0} ${y}H${x1}" stroke="${col}" stroke-width="2"/>` + (isHot ? `<path d="M${x1 - 1} ${y - 4.5}l9 4.5l-9 4.5z" fill="${col}"/>` : `<path d="M${x0 + 1} ${y - 4.5}l-9 4.5l9 4.5z" fill="${col}"/>`);
  });
  // temperature after each unit, where another unit follows on the same stream
  rows.forEach((r, i) => {
    const y = yAt(i), isHot = r.type === "hot", on = [];
    cols.forEach(c => (c.units || []).forEach(u => { if ((isHot ? u.hot : u.cold) === r.id) on.push({ u, x: c.x }); }));
    on.sort((a, b) => isHot ? a.x - b.x : b.x - a.x).slice(0, -1).forEach(({ u, x }) => { const t = isHot ? (fin(u.hx) ? u.hx : u.ho) : u.co; if (fin(t) && fx(t, 0) !== fx(r.tt, 0)) g += T(x + (isHot ? R + 4 : -R - 4), isHot ? y + 14 : y - 5, fx(t, 0), (isHot ? "" : end) + ' class="m"'); });
  });
  const wrap = (uid, label, body) => `<g class="hu" data-unit="${esc(uid)}" tabindex="0" role="button" aria-pressed="${uid === selId}" aria-label="${esc(label)}" data-tip="${esc(label)}">${body}</g>`;
  const dot = (x, y, kind, on) => `<circle cx="${x}" cy="${y}" r="20" fill="transparent"/><circle class="xn" cx="${x}" cy="${y}" r="${R}" fill="${on ? "var(--gold)" : kind === "new" ? "var(--ink)" : "var(--panel)"}" stroke="${kind === "H" ? "var(--flame)" : kind === "C" ? "var(--steel)" : "var(--ink)"}" stroke-width="2"/>${kind === "H" || kind === "C" ? `<text class="ns" x="${x}" y="${y + 3.8}" text-anchor="middle" font-size="10.5" font-weight="600"${on ? ' style="fill:#000"' : ""}>${kind}</text>` : ""}`;
  const tag = (x, y, t, on) => T(x, y - R - 5, esc(t), mid + (on ? ' font-weight="700"' : ""));
  cols.forEach(c => {
    if (c.pinch) { g += `<path d="M${c.x} ${TOP - 14}V${H - 4}" stroke="var(--ink)" stroke-dasharray="6 4"/>` + T(c.x, TOP - 20, `Pinch ${fx(d.pinch.hot, 0)} / ${fx(d.pinch.cold, 0)} °C`, mid + ' font-weight="600"'); return; }
    c.units.forEach(u => {
      const x = +c.x.toFixed(1), yh = yOf(u.hot), yc = yOf(u.cold), on = u.id === selId, tip = `${u.id}, ${u.type === "recovery" ? `${nm(u.hot, true)} to ${nm(u.cold, true)}` : u.type === "heater" ? `fired heat for ${nm(u.cold, true)}` : `air cooler on ${nm(u.hot, true)}`}, ${mw(u.duty)} MW`;
      if (u.type === "recovery" && yh !== null && yc !== null) {
        const kind = isOld(u) ? "old" : "new";
        g += `<path d="M${x} ${yh}V${yc}" stroke="var(--ink)" stroke-width="1.5"${u.viaLoop ? ' stroke-dasharray="5 4"' : ""}/>`;
        if (u.viaLoop) g += wrap("WHRU", `WHRU, exhaust to hot oil, ${mw(u.duty)} MW`, dot(x, yh, kind, selId === "WHRU") + tag(x, yh, "WHRU", selId === "WHRU")) + wrap(u.id, tip, dot(x, yc, kind, on) + tag(x, yc, u.id, on) + T(x, yc + R + 13, mw(u.duty), mid));
        else g += wrap(u.id, tip, dot(x, yh, kind, on) + dot(x, yc, kind, on) + tag(x, yh, u.id, on) + T(x, yc + R + 13, mw(u.duty), mid));
      } else { const y = u.type === "heater" ? yc : yh; if (y !== null) g += wrap(u.id, tip, dot(x, y, u.type === "heater" ? "H" : "C", on) + tag(x, y, u.id, on) + (sm ? T(x, y + R + 12, mw(u.duty), mid) : T(x + (u.type === "heater" ? -1 : 1) * (R + 5), y + 14, mw(u.duty), u.type === "heater" ? end : ""))); }
    });
  });
  return { W, H, svg: `<svg viewBox="0 0 ${W.toFixed(0)} ${H}" width="${W.toFixed(0)}" height="${H}" role="img" aria-label="Heat exchanger network grid diagram">${g}</svg>` };
}
function unitCost(u) {
  if (u.type !== "recovery" || !(u.area > 0)) return null;
  if (u.dz) {
    const f = 1.3 * 1.2 * (Number(inp.capexFactor) || 1), d = u.dz;
    if (u.status === "Existing") return { cost: 0, note: "Existing exchanger: it already carries this duty, so no new area." };
    return { cost: (u.viaLoop ? d.cost : u.costNew) * f, shells: d.shells, note: `Priced per shell: F<sub>BM</sub> = 1.63 + 1.66 F<sub>P</sub> = ${fx(d.fBM, 2)}, with pressure factor F<sub>P</sub> = ${fx(d.fP, 3)}; then ×1.3 installation and ×1.2 contingency.` };
  }
  if (u.status === "Existing") return { cost: 0, note: "Existing exchanger, no new cost." };
  const f = 1.3 * 1.2 * (Number(inp.capexFactor) || 1); let area = u.area, note = "";
  if (u.status === "Existing, enlarged") { const b = m.base.matches.find(x => x.hot === u.hot && x.cold === u.cold); if (b) { area = Math.max(0, u.area - b.area); note = `Cost of the ${fx(area, 0)} m² added to the existing ${fx(b.area, 0)} m².`; } }
  const c = E.exchangerInstalledCost(area, SF.COST); return { cost: c.cost * f, shells: c.shells, note };
}
// Specification sheet for one unit, set out like an exchanger data sheet: the two sides next to each other, then
// performance, then construction. Returns [left html, right html].
const inch = v => fx(v, v % 1 ? 2 : 0) + " in.";
function specSheet(u) {
  const two = (head, rows) => `<table class="spec"><thead><tr><th></th>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.filter(r => r && r.slice(1).some(v => v !== "" && v !== null && v !== undefined)).map(r => `<tr><th>${r[0]}</th><td>${r[1] || ""}</td><td>${r[2] || ""}</td></tr>`).join("")}</tbody></table>`;
  const one = (title, rows) => { const k = rows.filter(r => r && r[1] !== "" && r[1] !== null && r[1] !== undefined); return k.length ? `<table class="spec one"><thead><tr><th colspan="2">${title}</th></tr></thead><tbody>${k.map(([a, b]) => `<tr><th>${a}</th><td>${b}</td></tr>`).join("")}</tbody></table>` : ""; };
  const ok4 = [u.hi, u.ho, u.ci, u.co].every(fin), t1 = v => fin(v) ? fx(v, Math.abs(v - Math.round(v)) < .05 ? 0 : 1) : "", cost = unitCost(u);
  const costRow = cost ? ["Installed cost", cost.cost > 0 ? `${money(cost.cost, 2)} <span class="src">Class 5, −30 % / +50 %</span>` : "None, already in the plant"] : null;
  if (u.type === "coil") {
    const c = u.coil, k = (cadList().find(x => x.id === "WHRU") || {}).mech, L = m.S2.loop, f = 1.3 * 1.2 * (Number(inp.capexFactor) || 1);
    return [two(["Exhaust side", "Oil side"], [["Fluid", "Turbine exhaust (H6)", "Hot oil"], ["Flow, kg/s", fx(c.mGas, 1), fx(L.mOil, 1)], ["Temperature in, °C", t1(u.hi), t1(u.ci)], ["Temperature out, °C", t1(u.ho), t1(u.co)], ["Velocity, m/s", `${fx(c.vMax, 1)} between tubes`, k ? fx(k.v, 1) : ""], ["Pressure drop, kPa", fx(c.dp, 2), k ? fx(k.dp, 0) : ""], ["Film coefficient, W/m²·K", fx(c.ho, 0), fx(OM.OPS.oilH * 1000, 0)], ["Fouling resistance, m²·K/kW", foul("H6"), foul("OIL")]]) +
      one("Performance", [["Duty", `${fx(u.duty, 0)} kW`], ["LMTD", `${fx(c.lm, 1)} °C`], ["U on the finned surface", `${fx(c.uO, 1)} W/m²·K`], ["Finned surface, needed / installed", `${fx(c.aReq, 0)} / ${fx(c.area, 0)} m²`], ["Oil film at the hottest tube", `${fx(c.filmT, 0)} °C, limit ${fx(OM.OPS.oilFilmMax, 0)} °C`]]),
      one("Construction", [["Tubes", `${c.rows} rows of ${c.nT}, 2 in. OD, ${fx(c.L, 2)} m long`], ["Fins", "4 per inch, 0.75 in. high, solid"], k ? ["Oil circuits", `${k.circuits}, ${k.passes} passes each`] : null, k ? ["Oil side design", `${fx(k.p, 0)} kPag, ${fx(k.tD, 0)} °C`] : null, ["Installed cost", `${money(L.costs.whru * f, 2)} <span class="src">Class 5, −30 % / +50 %</span>`]])];
  }
  if (u.type === "heater") { const f = firedCost(u.duty); return [one("Fired heat", [["Stream heated", `${esc(nm(u.cold))} (${u.cold})`], ["Duty", `${fx(u.duty, 0)} kW`], ["Stream in / out", fin(u.ci) ? `${t1(u.ci)} / ${t1(u.co)} °C` : ""], ["Hot oil in / out", fin(u.hi) ? `${t1(u.hi)} / ${t1(u.ho)} °C` : ""], ["Fuel burned", `${fx(f.gj, 0)} GJ/yr`], ["CO₂e", `${fx(f.co2, 0)} t/yr`], ["Fuel and carbon cost", `${money(f.fuel + f.carbon, 2)}/yr`]]), ""]; }
  if (u.type === "cooler") return [one("Air cooler", [["Stream cooled", `${esc(nm(u.hot))} (${u.hot})`], ["Duty", `${fx(u.duty, 0)} kW`], ["Stream in / out", `${t1(u.hi)} / ${t1(u.ho)} °C`], ["Air in / out", fin(u.ci) ? `${t1(u.ci)} / ${t1(u.co)} °C` : ""], ["LMTD", ok4 ? `${fx(E.lmtd(u.hi - u.co, u.ho - u.ci), 1)} °C` : ""], ["Fan power", `${fx(u.duty * SF.ECON.fanFactor, 0)} kW`]]), ""];
  const need = fin(u.approachReq) ? u.approachReq : inp.dTmin, d = u.dz, a1 = u.hi - u.co, a2 = u.ho - u.ci, okA = Math.min(a1, a2) >= need - .05;
  const appr = ["Approach, hot / cold end", `${fx(a1, 1)} / ${fx(a2, 1)} °C, ${okA ? `minimum ${fx(need, 0)}` : `<span class="bad">below the minimum of ${fx(need, 0)}</span>`}`];
  const hot = `${esc(u.viaLoop ? "Hot oil" : nm(u.hot, true) + ` (${u.hot})`)}`, cold = `${esc(nm(u.cold, true))} (${u.cold})`, hid = u.viaLoop ? "OIL" : u.hot;
  if (!d || !OM) return [two(["Hot side", "Cold side"], [["Stream", hot, cold], ["Temperature in, °C", t1(u.hi), t1(u.ci)], ["Temperature out, °C", t1(u.ho), t1(u.co)]]) + one("Performance", [["Duty", `${fx(u.duty, 0)} kW`], ok4 ? appr : null, ["LMTD", ok4 ? `${fx(E.lmtd(a1, a2), 1)} °C` : ""], ["U", u.area > 0 && ok4 ? `${fx((fin(u.u) && u.u > 0 ? u.u : u.duty / (u.area * E.lmtd(a1, a2))) * 1000, 0)} W/m²·K` : ""], ["Area", u.area > 0 ? `${fx(u.area, 0)} m²` : ""], costRow]), ""];
  const r = d.rate, hotT = r ? r.tubeFluid === "hot" : false, x = opt(sel).n.exchangers.find(z => z.id === u.id); let k = null; try { k = CadModel.mechanical(x, sel === "S2" ? m.streams : m.proc, opt(sel).loop); } catch (e) { k = null; }
  const side = (h, sh, tb) => [h, sh, tb], pick = (h, c) => hotT ? [c, h] : [h, c], lim = id => OM.DP_MAX[OM.SERVICE[id] === "gas" ? "gas" : "liquid"], [sid, tid] = pick(hid, u.cold), old = u.status === "Existing";
  const flow = z => z && z.m > 0 ? fx(z.m * d.nParallel, z.m * d.nParallel < 10 ? 2 : 1) : "", boil = u.boiling;
  const left = two(r ? ["Shell side", "Tube side"] : ["Hot side", "Cold side"], [
    side("Fluid", ...(k ? [k.S, k.T].map(z => `${esc(z.name)}${z.id === "OIL" ? "" : ` (${z.id})`}`) : pick(hot, cold))), k ? side("Flow, kg/s", flow(k.S), flow(k.T)) : null,
    side("Temperature in, °C", ...pick(t1(u.hi), t1(u.ci))), side("Temperature out, °C", ...pick(t1(u.ho), boil ? `${t1(u.co)}, boiling` : t1(u.co))),
    side("Highest operating pressure, kPag", fx(OM.PRESSURE[sid], 0), fx(OM.PRESSURE[tid], 0)),
    r ? side("Velocity, m/s", r.s.v ? fx(r.s.v, 2) : "", r.t.v ? fx(r.t.v, 2) : "") : null,
    r ? side("Pressure drop / allowed, kPa", r.s.v ? `${fx(r.s.dp, 0)} / ${lim(sid)}` : "", r.t.v ? `${fx(r.t.dp, 0)} / ${lim(tid)}` : "") : null,
    r ? side("Film coefficient, W/m²·K", fx(r.s.h * 1000, 0), fx(r.t.h * 1000, 0)) : null, side("Fouling resistance, m²·K/kW", foul(sid), foul(tid))]) +
    one("Performance", [["Duty", `${fx(u.duty, 0)} kW`], appr, ["LMTD, F factor", `${fx(d.lm, 1)} °C, ${fx(d.F, 3)}`], ["U clean / with fouling", `${fx(d.u * 1000, 0)} / ${fx(d.ud * 1000, 0)} W/m²·K`], r ? ["U from the coefficients above", `${fx(r.uRated * 1000, 0)} W/m²·K`] : null, ["Area, needed / installed", `${fx(Math.max(d.aReq, r ? r.aRated : 0), 0)} / ${fx(d.aInst, 0)} m²`]]);
  const how = d.nSeries > 1 && d.nParallel > 1 ? `, ${d.nParallel} trains of ${d.nSeries} in series` : d.nSeries > 1 ? " in series" : d.nParallel > 1 ? " in parallel" : "";
  const right = one(old ? "Construction (estimated from today's duty)" : "Construction", [["Type", k ? `TEMA ${k.type}` : ""], ["Shells", `${d.shells} × ${inch(d.shellIn)}${how}`], ["Tubes per shell", `${d.tubes}, 3/4 in. OD, 20 ft, 2 passes`], ["Tube pitch", "1 in. triangular"],
    k && !old ? ["Design pressure, shell / tubes", `${fx(k.pS, 0)} / ${fx(k.pT, 0)} kPag at ${fx(k.tD, 0)} °C`] : null, k && !old ? ["Shell / tubesheet thickness", `${fx(k.shell.t, 1)} / ${fx(k.sheet.t, 0)} mm`] : null, k && !old ? ["Weight, each shell", `${fx(k.dry / 1000, 1)} t`] : null, costRow]);
  return [left, right];
}
const foul = id => inp.fouling === false ? "0" : fx(OM.FOUL[OM.SERVICE[id]], 3);
/* ---------------- network synthesis: temperature intervals, stream pairs, exchanger design steps ---------------- */
const span = a => { const o = []; let s0 = a[0], p = a[0]; for (const v of a.slice(1).concat([null])) { if (v === p + 1) { p = v; continue; } o.push(s0 === p ? `${s0}` : `${s0}–${p}`); s0 = p = v; } return a.length ? o.join(", ") : ""; };
function ivData(id) {
  if ((id !== "S1" && id !== "S2") || !OM) return null;
  const o = opt(id), ss = id === "S2" ? m.streams : m.proc, t = o.n.targets, on = ss.filter(s => s.cp > 0 && s.ts !== s.tt);
  return { id, o, t, iv: t.intervals, pairs: OM.matchTable(o.n, ss), hot: on.filter(s => s.type === "hot").sort((a, b) => b.ts - a.ts), cold: on.filter(s => s.type === "cold").sort((a, b) => b.tt - a.tt) };
}
function ivSvg(d, unit, width) {
  const sm = width < 640, RH = sm ? 25 : 24, TOP = 58, LX = sm ? 78 : 96, GAP = 22, RW = sm ? 214 : 262, n = d.hot.length + d.cold.length;
  const CW = sm ? 54 : Math.max(54, Math.min(92, (width - LX - GAP - 12 - RW) / n));
  const cols = [...d.hot.map(s => ({ s, hot: true })), ...d.cold.map(s => ({ s, hot: false }))];
  cols.forEach((c, i) => { c.x = LX + i * CW + CW / 2 + (c.hot ? 0 : GAP); });
  const xr = LX + n * CW + GAP + 12, W = xr + RW, H = TOP + d.iv.length * RH + 26, yk = k => TOP + k * RH, c1 = xr + (sm ? 54 : 70), c2 = c1 + (sm ? 64 : 80), c3 = c2 + 16;
  const p = unit ? d.pairs.find(z => z.unit === unit || (unit === "WHRU" && z.oil && z.unit)) : null, use = new Set();
  if (p) { p.hotInts.forEach(k => use.add(p.hot + k)); p.coldInts.forEach(k => use.add(p.cold + k)); }
  const t = (x, y, v, o = "") => `<text x="${x}" y="${y}" font-size="12.5" ${o}>${v}</text>`, end = 'text-anchor="end"', mid = 'text-anchor="middle"';
  let g = t(0, TOP - 8, "No.", 'class="m"') + t(LX - 10, TOP - 8, "°C", end + ' class="m"') + t(c1, TOP - 24, "Net,", end + ' class="m"') + t(c1, TOP - 8, "kW", end + ' class="m"') + t(c2, TOP - 24, "Cascade,", end + ' class="m"') + t(c2, TOP - 8, "kW", end + ' class="m"') + t(c3, TOP - 8, "Units", 'class="m"');
  cols.forEach(({ s, hot, x }) => d.iv.forEach((v, k) => { if (use.has(s.id + (k + 1)) && (hot ? v.hot : v.cold).includes(s.id)) g += `<rect x="${x - CW / 2 + 2}" y="${yk(k)}" width="${CW - 4}" height="${RH}" fill="var(--gold)"/>`; }));
  d.iv.forEach((v, k) => {
    const y = yk(k), act = d.pairs.filter(z => z.unit && (z.hotInts.includes(k + 1) || z.coldInts.includes(k + 1))).map(z => z.unit);
    g += `<path d="M${LX - 4} ${y}H${W}" stroke="var(--line)"/>` + t(LX - 10, y + 4, fx(v.hi, v.hi % 1 ? 1 : 0), end + ' class="m"') + t(0, y + RH / 2 + 4, k + 1) + t(c1, y + RH / 2 + 4, fx(v.deltaH, 0), end) + t(c2, y + RH / 2 + 4, fx(v.feasibleOut, 0), end) + t(c3, y + RH / 2 + 4, esc([...new Set(act)].join(", ")));
  });
  const yEnd = yk(d.iv.length), last = d.iv[d.iv.length - 1];
  g += `<path d="M${LX - 4} ${yEnd}H${W}" stroke="var(--line)"/>` + t(LX - 10, yEnd + 4, fx(last.lo, last.lo % 1 ? 1 : 0), end + ' class="m"');
  cols.forEach(({ s, hot, x }) => {
    const ks = d.iv.filter(v => (hot ? v.hot : v.cold).includes(s.id)).map(v => v.k); if (!ks.length) return;
    const a = yk(ks[0]), b = yk(ks[ks.length - 1] + 1), c = hot ? "var(--flame)" : "var(--steel)", lx = x - CW / 2 + 9;
    g += t(x, TOP - 24, esc(s.id), mid + ' font-weight="600"') + t(x, TOP - 8, `${fx(s.ts, 0)}–${fx(s.tt, 0)}`, mid + ' class="m"');
    g += hot ? `<path d="M${lx} ${a + 1}V${b - 7}" stroke="${c}" stroke-width="2"/><path d="M${lx - 4} ${b - 8}h8l-4 7z" fill="${c}"/>` : `<path d="M${lx} ${b - 1}V${a + 7}" stroke="${c}" stroke-width="2"/><path d="M${lx - 4} ${a + 8}h8l-4 -7z" fill="${c}"/>`;
    ks.forEach(k => { const v = d.iv[k], on = use.has(s.id + (k + 1)); g += t(x + CW / 2 - 7, yk(k) + RH / 2 + 4, fx(s.cp * (v.hi - v.lo), 0), end + (on ? ' class="ns" style="fill:#000"' : "")); });
  });
  const kp = fin(d.t.pinchShifted) ? d.iv.findIndex(v => Math.abs(v.lo - d.t.pinchShifted) < 1e-3) : -1;
  if (kp >= 0) g += `<path d="M${LX - 4} ${yk(kp + 1)}H${W}" stroke="var(--ink)" stroke-width="1.5" stroke-dasharray="6 4"/>` + t(sm ? 11 : 24, yk(kp + 1) + 4, "Pinch", 'font-weight="600"');
  return `<svg viewBox="0 0 ${W.toFixed(0)} ${H}" width="${W.toFixed(0)}" height="${H}" role="img" aria-label="Streams in each temperature interval">${g}</svg>`;
}
function pairText(p) {
  return `${esc(p.unit)}: ${p.hot} gives up heat in interval${p.hotInts.length > 1 ? "s" : ""} ${span(p.hotInts)}, ${p.cold} takes it in ${span(p.coldInts)}.`;
}
function pairTable(d, sm) {
  const on = p => p.unit && (p.unit === netSel || (netSel === "WHRU" && p.oil));
  if (sm) return `<tbody class="stk">${d.pairs.map(p => `<tr${p.unit ? ` data-unit="${esc(p.unit)}" tabindex="0"` : ""}${on(p) ? ' class="on"' : ""}><td><b>${esc(p.unit || "Not built")}</b><b>${fx(p.unit ? p.q : p.most, 0)} kW</b></td><td>${p.hot} ${esc(nm(p.hot, true))} to ${p.cold} ${esc(nm(p.cold, true).toLowerCase())}${p.oil ? ", by hot oil" : ""}</td><td>Intervals ${span(p.hotInts)} to ${span(p.coldInts)}. ${esc(p.why)}.</td><td class="why">${esc(p.note)}.</td></tr>`).join("")}</tbody>`;
  return `<thead><tr><th>Hot stream</th><th>Cold stream</th><th>Route</th><th class="n">Hot intervals</th><th class="n">Cold intervals</th><th class="n">kW</th><th>Unit</th><th>Limited by</th><th>Reason for the pair</th></tr></thead><tbody>` +
    d.pairs.map(p => `<tr${p.unit ? ` data-unit="${esc(p.unit)}" tabindex="0"` : ""}${on(p) ? ' class="on"' : ""}><td>${p.hot} ${esc(nm(p.hot, true))}</td><td>${p.cold} ${esc(nm(p.cold, true))}</td><td>${p.oil ? "Hot oil" : "Direct"}</td><td class="n">${span(p.hotInts)}</td><td class="n">${span(p.coldInts)}</td><td class="n">${fx(p.unit ? p.q : p.most, 0)}</td><td class="t">${p.unit ? esc(p.unit) : "Not built"}</td><td>${esc(p.why)}</td><td class="why">${esc(p.note)}</td></tr>`).join("") + "</tbody>";
}
// Temperature against heat exchanged for one unit; the closest approach is marked.
function tqSvg(u, W, H) {
  if (!u || (u.type !== "recovery" && u.type !== "coil") || ![u.hi, u.ho, u.ci, u.co].every(fin)) return "";
  const L = 42, R = 14, T = 20, B = 36, hi = Math.max(u.hi, u.co), lo = Math.min(u.ho, u.ci), stp = hi - lo > 160 ? 50 : hi - lo > 70 ? 25 : 10, y0 = Math.floor(lo / stp) * stp, y1 = Math.ceil((hi + stp * .15) / stp) * stp;
  const X = f => L + f * (W - L - R), Y = t => T + (1 - (t - y0) / (y1 - y0)) * (H - T - B), Q = u.sent || u.duty;
  let g = "";
  for (let y = y0; y <= y1 + 1e-9; y += stp) g += `<line x1="${L}" x2="${W - R}" y1="${Y(y).toFixed(1)}" y2="${Y(y).toFixed(1)}" stroke="var(--line)"/><text class="m" x="${L - 6}" y="${(Y(y) + 4).toFixed(1)}" text-anchor="end" font-size="13">${y}</text>`;
  g += `<text class="m" x="${L}" y="${H - 8}" font-size="13">0</text><text class="m" x="${W - R}" y="${H - 8}" text-anchor="end" font-size="13">${fx(Q, 0)} kW</text><text class="m" x="${L + 4}" y="${T - 6}" font-size="13">°C</text>`;
  g += `<line x1="${X(1)}" x2="${X(0)}" y1="${Y(u.hi).toFixed(1)}" y2="${Y(u.ho).toFixed(1)}" stroke="var(--flame)" stroke-width="2"/><line x1="${X(0)}" x2="${X(1)}" y1="${Y(u.ci).toFixed(1)}" y2="${Y(u.co).toFixed(1)}" stroke="var(--steel)" stroke-width="2"/>`;
  const d1 = u.hi - u.co, d2 = u.ho - u.ci, gap = (x, a, b, t, an) => `<line x1="${x}" x2="${x}" y1="${Y(a).toFixed(1)}" y2="${Y(b).toFixed(1)}" stroke="var(--ink)" stroke-dasharray="3 3"/><text x="${x + (an === "end" ? -6 : 6)}" y="${((Y(a) + Y(b)) / 2 + 4).toFixed(1)}" text-anchor="${an}" font-size="13">${fx(t, 1)} °C</text>`;
  g += gap(X(0) + 5, u.ho, u.ci, d2, "start") + gap(X(1) - 5, u.hi, u.co, d1, "end");
  const hn = u.viaLoop ? "Hot oil" : nm(u.hot, true), cn = u.type === "coil" ? "Hot oil" : nm(u.cold, true) + (u.boiling && Math.abs(u.ci - u.co) < .01 ? ", boiling" : "");
  g += `<text x="${X(.5)}" y="${(Y((u.hi + u.ho) / 2) - 10).toFixed(1)}" text-anchor="middle" font-size="13">${esc(hn)}</text><text x="${X(.5)}" y="${(Y((u.ci + u.co) / 2) + 19).toFixed(1)}" text-anchor="middle" font-size="13">${esc(cn)}</text>`;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Temperature against heat exchanged, ${esc(u.id)}">${g}</svg>`;
}
function netUnits(id) {
  const d = netData(id), o = id === "S2" ? m.S2 : null, L = o && o.loop, i = d.units.findIndex(u => u.viaLoop);
  const all = d.units.slice(); if (L && o.coil && i >= 0) all.splice(i, 0, { id: "WHRU", type: "coil", hot: "H6", cold: "OIL", duty: L.Q, hi: L.exhaustIn, ho: L.exhaustOut, ci: L.ret, co: L.supply, hs: "Turbine exhaust", cs: "Hot oil", status: "New", coil: o.coil });
  return { d, all };
}
function drawTq() { const b = $("tq"); if (!b || !m || b.offsetParent === null) return; const u = netUnits(sel).all.find(x => x.id === netSel), W = b.clientWidth, H = b.clientHeight; if (W && H) b.innerHTML = tqSvg(u, W, H); }
// The design calculation for one exchanger with its own numbers: [step, working, result, source].
function workRows(u) {
  const d = u.dz, by = Object.fromEntries((sel === "S2" ? m.streams : m.proc).map(s => [s.id, s])), h = by[u.hot], c = by[u.cold], r = d.rate, out = [], n0 = (v, k) => fx(v, k), hc = c.h;
  const add = (a, b, res, src) => out.push([a, b, res, src]), Q = d.aReq * d.ud * d.F * d.lm, wm = v => fx(v * 1000, 0), hh = u.viaLoop ? OM.OPS.oilH : h.h, U_ = "W/m²·K";
  if (u.viaLoop) { const cpo = OM.PROPS.oil.cp, mo = Q / (cpo * (u.hi - u.ho)); add("Duty", `Hot oil: ${n0(mo, 1)} kg/s × ${n0(cpo, 2)} kJ/kg·K × (${n0(u.hi, 0)} − ${n0(u.ho, 0)}) °C`, `${n0(Q, 0)} kW`, "Energy balance"); }
  else add("Duty", `${u.hot}: ${n0(h.cp, 2)} kW/K × (${n0(u.hi, 1)} − ${n0(u.ho, 1)}) °C${u.boiling ? "" : `; ${u.cold}: ${n0(c.cp, 2)} × (${n0(u.co, 1)} − ${n0(u.ci, 1)}) = ${n0(c.cp * (u.co - u.ci), 0)} kW`}`, `${n0(h.cp * (u.hi - u.ho), 0)} kW`, "Energy balance");
  const need = fin(u.approachReq) ? u.approachReq : inp.dTmin, okA = Math.min(d.d1, d.d2) >= need - 0.05;
  add("Approach", `Hot end ${n0(u.hi, 1)} − ${n0(u.co, 1)} = ${n0(d.d1, 1)} °C; cold end ${n0(u.ho, 1)} − ${n0(u.ci, 1)} = ${n0(d.d2, 1)} °C; minimum ${n0(need, 0)} °C`, okA ? "Met" : '<span class="bad">Not met</span>', "ΔTmin, Inputs");
  add("LMTD", Math.abs(d.d1 - d.d2) < 1e-6 ? "Both ends are equal" : `(${n0(d.d1, 1)} − ${n0(d.d2, 1)}) / ln(${n0(d.d1, 1)} / ${n0(d.d2, 1)})`, `${n0(d.lm, 1)} °C`, "Counter-current flow");
  if (u.boiling) add("F factor", `${u.cold} boils at one temperature`, "1.000", "Kern (1950)");
  else { const R = (u.hi - u.ho) / (u.co - u.ci), P = (u.co - u.ci) / (u.hi - u.ci); add("F factor", `R = ${n0(R, 2)}, P = ${n0(P, 2)}, ${d.nSeries} shell${d.nSeries > 1 ? "s in series" : ""}, two tube passes`, n0(d.F, 3), "Bowman, Mueller and Nagle (1940)"); }
  add("Design U", `1 / (1/${wm(hh)} + 1/${wm(hc)} + ${n0(d.rf / 1000, 6)})`, `${wm(d.ud)} ${U_}`, "Turton Table 11.11; TEMA RGP-T-2.4");
  add("Area at the design U", `${n0(Q, 0)} / (${n0(d.ud, 4)} × ${n0(d.F, 3)} × ${n0(d.lm, 1)})`, `${n0(d.aReq, 0)} m²`, "Q / (U F LMTD)");
  add("Shells", `${d.shells} of ${inch(d.shellIn)}, ${d.tubes} tubes each: ${d.shells} × ${d.tubes} × π × 0.01905 × 6.096`, `${n0(d.aInst, 0)} m²`, "Kern Table 9");
  if (r) {
    const tH = r.tubeFluid === "hot", nameT = tH ? (u.viaLoop ? "Hot oil" : nm(u.hot, true)) : nm(u.cold, true), nameS = tH ? nm(u.cold, true) : (u.viaLoop ? "Hot oil" : nm(u.hot, true));
    add("Tube side h", r.t.v ? `${esc(nameT)}: ${n0(r.t.v, 2)} m/s, Re ${n0(r.t.Re, 0)}` : `${esc(nameT)}: phase change, design value`, `${wm(r.t.h)} ${U_}`, r.t.v ? (r.t.Re >= 2300 ? "Gnielinski (1976)" : "Sieder and Tate (1936)") : "Turton Table 11.11");
    add("Shell side h", r.s.v ? `${esc(nameS)}: baffles every ${n0(r.s.B, 2)} m, ${n0(r.s.v, 2)} m/s, Re ${n0(r.s.Re, 0)}` : `${esc(nameS)}: phase change, design value`, `${wm(r.s.h)} ${U_}`, r.s.v ? "Kern (1950)" : "Turton Table 11.11");
    add("Area at the calculated U", `U = ${wm(r.uRated)} ${U_}; ${n0(d.aInst, 0)} m² installed`, `${n0(r.aRated, 0)} m²`, "Q / (U F LMTD)");
  } else add("Rating", "Finned coil in the exhaust duct, rated under Operability", "", "Briggs and Young (1963)");
  if (u.status === "Existing") add("Cost", "Already in the plant", "None", "");
  else { const k = u.viaLoop ? d.cost : u.costNew; add("Cost", `F_P ${n0(d.fP, 3)}, F_BM ${n0(d.fBM, 2)}: ${money(k, 2)} × 1.3 retrofit × 1.2 contingency`.replace("F_P", "F<sub>P</sub>").replace("F_BM", "F<sub>BM</sub>"), money(k * 1.56 * (Number(inp.capexFactor) || 1), 2), "Turton et al., 4th ed., Appendix A"); }
  return out;
}
// AutoCAD drawings of the new equipment in the option on screen.
function cadList() { if (!window.CadModel || !m || (sel !== "S1" && sel !== "S2")) return []; const d = new Date(), info = { date: `${d.getDate()} ${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][d.getMonth()]} ${d.getFullYear()}` }; try { return CadModel.drawings(opt(sel), sel === "S2" ? m.streams : m.proc, info); } catch (e) { return []; } }
function drawCad() {
  const d = cadList().find(x => x.id === netSel); if (!d || netBot !== "dwg") return; const M = d.mech;
  $("cad-sub").textContent = `${d.name.replace(".dxf", "")}, ${d.title.toLowerCase()}`;
  $("cad-v").innerHTML = d.draw().svg(); $("cad-all").hidden = cadList().length < 2;
}
document.addEventListener("click", ev => {
  const nt = ev.target.closest("[data-nettop]"), nb = ev.target.closest("[data-netbot]");
  if (nt) { netTop = nt.dataset.nettop; network(); return; }
  if (nb) { netBot = nb.dataset.netbot; network(); return; }
  if (ev.target.id === "cad-zoom") { const on = $("cad-v").classList.toggle("big"); ev.target.textContent = on ? "Zoom out" : "Zoom in"; return; }
  if (ev.target.id === "cad-one") { const d = cadList().find(x => x.id === netSel); if (d) saveOut(d.name, d.draw().text12(), $("cad-msg")); return; }
  if (ev.target.id === "cad-all" && window.JSZip) { const z = new JSZip(); cadList().forEach(d => z.file(d.name, d.draw().text12())); z.generateAsync({ type: "blob", compression: "DEFLATE" }).then(bl => saveOut(`Heat Recovery drawings ${sel}.zip`, bl, $("cad-msg"))); }
});
const METHODS = [["Fired-heat and cooling targets", "Problem table on shifted temperatures", "Linnhoff and Flower, AIChE J. 24, 633 (1978); Kemp, Pinch Analysis and Process Integration, 2nd ed. (2007); Smith, Chemical Process Design and Integration, 2nd ed. (2016)"],
  ["Matching streams", "Pairs read off the interval table. Working down the list, each exchanger takes the most heat that its two streams and the minimum approach allow; new exchangers under 250 kW are left out", "Linnhoff and Hindmarsh, Chem. Eng. Sci. 38, 745 (1983)"],
  ["F correction and shells in series", "1 shell pass, 2 tube passes; F at least 0.8", "Bowman, Mueller and Nagle, Trans. ASME 62, 283 (1940)"],
  ["Standard shells and shell side", "Tube counts, equivalent diameter, film coefficient, pressure drop", "Kern, Process Heat Transfer (1950)"],
  ["Tube side", "Turbulent and laminar film coefficients", "Gnielinski, Int. Chem. Eng. 16, 359 (1976); Sieder and Tate, Ind. Eng. Chem. 28, 1429 (1936)"],
  ["Fouling", "Design fouling resistances by service", "TEMA Standards, RGP-T-2.4"],
  ["Finned exhaust coil", "Gas-side heat transfer and pressure drop", "Briggs and Young, Chem. Eng. Prog. Symp. Ser. 59(41), 1 (1963); Robinson and Briggs (1966)"],
  ["Thickness, tubesheets and nozzles", "Shell and head thickness, bending of the tubesheet, momentum limit at each nozzle", "ASME BPVC Section VIII Div. 1, UG-27 and UG-32; TEMA Standards, class R; ASME B16.5"],
  ["Equipment cost", "Floating-head and pump correlations with pressure factors", "Turton, Bailie, Whiting and Shaeiwitz, 4th ed., Appendix A"]];

let netTop = "grid", netBot = "data";
const STAT = u => u.status === "Existing, enlarged" ? "Enlarged" : /^New/.test(u.status || "") ? "New" : u.status || "";
function unitTable(all, sm) {
  const kind = { heater: "Fired heater", cooler: "Air cooler" }, n = (v, k = 0) => fin(v) ? fx(v, k) : "";
  const svc = u => u.type === "heater" ? `Fired heat to ${nm(u.cold, true).toLowerCase()}` : u.type === "cooler" ? `Air cooler, ${nm(u.hot, true).toLowerCase()}` : u.type === "coil" ? "Exhaust to hot oil" : `${u.viaLoop ? "Hot oil" : nm(u.hot, true)} to ${nm(u.cold, true).toLowerCase()}`;
  const tr = (u, cells) => `<tr data-unit="${esc(u.id)}" tabindex="0"${u.id === netSel ? ' class="on"' : ""}>${cells}</tr>`;
  if (sm) return `<thead><tr><th>Tag</th><th>Service</th><th class="n">MW</th><th></th></tr></thead><tbody>${all.map(u => tr(u, `<td class="t">${esc(u.id)}</td><td>${esc(svc(u))}</td><td class="n">${mw(u.duty)}</td><td>${STAT(u)}</td>`)).join("")}</tbody>`;
  return `<thead><tr><th rowspan="2">Tag</th><th rowspan="2">Hot stream</th><th rowspan="2">Cold stream</th><th rowspan="2" class="n">Duty, MW</th><th colspan="2" class="g">Hot side, °C</th><th colspan="2" class="g">Cold side, °C</th><th rowspan="2" class="n">LMTD, °C</th><th rowspan="2" class="n">U, W/m²·K</th><th rowspan="2" class="n">Area, m²</th><th rowspan="2">Status</th></tr><tr><th class="n">In</th><th class="n">Out</th><th class="n">In</th><th class="n">Out</th></tr></thead><tbody>` +
    all.map(u => {
      const ok = [u.hi, u.ho, u.ci, u.co].every(fin), L = ok ? E.lmtd(u.hi - u.co, u.ho - u.ci) : null, U = u.coil ? u.coil.uO / 1000 : u.dz ? u.dz.ud : u.area > 0 && L ? (fin(u.u) && u.u > 0 ? u.u : u.duty / (u.area * L)) : null, A_ = u.coil ? u.coil.area : u.dz ? u.dz.aInst : u.area;
      const hs = u.type === "heater" ? kind.heater : u.viaLoop ? "Hot oil" : nm(u.hot), cs = u.type === "cooler" ? kind.cooler : u.type === "coil" ? "Hot oil" : nm(u.cold);
      return tr(u, `<td class="t">${esc(u.id)}</td><td>${esc(hs)}</td><td>${esc(cs)}</td><td class="n">${mw(u.duty)}</td><td class="n">${n(u.hi)}</td><td class="n">${n(u.ho)}</td><td class="n">${n(u.ci)}</td><td class="n">${n(u.co)}</td><td class="n">${n(L, 1)}</td><td class="n">${U ? n(U * 1000) : ""}</td><td class="n">${A_ > 0 ? n(A_) : ""}</td><td>${STAT(u)}</td>`);
    }).join("") + `</tbody>`;
}
function network() {
  if (!m || !(vis("net") || vis("hx"))) return; const id = sel, { d, all } = netUnits(id);
  if (!all.some(u => u.id === netSel)) netSel = (d.units.find(u => u.type === "recovery" && !isOld(u)) || d.units.find(u => u.type === "recovery") || all[0] || {}).id || null;
  const rec = d.units.filter(u => u.type === "recovery"), sum = t => d.units.filter(u => u.type === t).reduce((a, u) => a + u.duty, 0), fired = sum("heater"), W = Math.max(300, $("hen").clientWidth || $("ivl").clientWidth || $("nt-grid").closest(".doc").clientWidth - 46), sm = W < 640;
  $("net-h").textContent = `${id === "A" ? "Today's plant" : id}: ${rec.length} recovery exchangers, fired heat ${mw(fired)} MW`;
  const v = ivData(id), u = all.find(x => x.id === netSel); if (!v) netTop = "grid";
  const minApp = Math.min(...rec.filter(x => [x.hi, x.ho, x.ci, x.co].every(fin)).map(x => Math.min(x.hi - x.co, x.ho - x.ci)), Infinity);
  $("net-figs").innerHTML = [["Heat recovered", mw(sum("recovery")) + " MW"], ["Fired heat", mw(fired) + " MW"], ["Air cooling", mw(sum("cooler")) + " MW"], ["Exhaust to stack", mw(id === "S1" ? duty(m.streams.find(x => x.id === "H6")) : d.vent) + " MW"], ["Recovery area", fx(rec.reduce((t, x) => t + ((x.dz ? x.dz.aInst : x.area) || 0), 0), 0) + " m²"], ["Closest approach", fin(minApp) ? fx(minApp, 1) + " °C" : "–"], ["Pinch, hot / cold", d.pinch ? `${fx(d.pinch.hot, 0)} / ${fx(d.pinch.cold, 0)} °C` : id === "S2" ? "None" : ""]].filter(r => r[1]).map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join("");
  const tabs = (attr, cur) => document.querySelectorAll(`[data-${attr}]`).forEach(b => { const on = b.dataset[attr] === cur; b.setAttribute("aria-selected", String(on)); });
  document.querySelector('[data-nettop="ivl"]').hidden = !v; tabs("nettop", netTop);
  $("nt-grid").hidden = netTop !== "grid"; $("nt-ivl").hidden = netTop !== "ivl";
  $("hen").innerHTML = gridSvg(d, netSel, W).svg;
  const old = rec.some(isOld), nw = rec.some(x => !isOld(x)), dot = (fill, stroke, t) => `<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.2" fill="${fill}" stroke="${stroke}" stroke-width="1.8"/>${t ? `<text class="ns" x="8" y="11" text-anchor="middle" font-size="8.5" font-weight="600">${t}</text>` : ""}</svg>`;
  $("hen-key").innerHTML = [nw ? dot("var(--ink)", "var(--ink)") + "New exchanger" : "", old ? dot("var(--panel)", "var(--ink)") + "Existing exchanger" : "", dot("var(--panel)", "var(--flame)", "H") + "Fired heater", dot("var(--panel)", "var(--steel)", "C") + "Air cooler", dot("var(--gold)", "var(--ink)") + "Selected", rec.some(x => x.viaLoop) ? '<svg width="24" height="16" viewBox="0 0 24 16" aria-hidden="true"><path d="M1 8H23" stroke="var(--ink)" stroke-width="1.5" stroke-dasharray="5 4"/></svg>Through the hot-oil loop' : ""].filter(Boolean).map(x => `<span>${x}</span>`).join("") + '<button type="button" class="linkbtn" data-nomen>Tags and terms</button>';
  if (v) {
    const pr = v.pairs.find(z => z.unit && (z.unit === netSel || (netSel === "WHRU" && z.oil)));
    $("ivl").innerHTML = ivSvg(v, netSel, W); $("pairs").innerHTML = pairTable(v, sm);
    $("ivl-note").textContent = `kW given up or taken in by each stream. Hot streams are ${fx(inp.dTmin / 2, 1)} °C above the scale and cold streams ${fx(inp.dTmin / 2, 1)} °C below it. ${pr ? pairText(pr) : ""}${fin(v.t.pinchShifted) ? "" : " No pinch: the exhaust can cover every cold stream."}`;
  }
  $("units").innerHTML = unitTable(all, sm);
  const wk = u && u.type === "recovery" && u.dz && OM ? workRows(u) : null, dwg = !!u && cadList().some(x => x.id === u.id), bot = (netBot === "calc" && !wk) || (netBot === "dwg" && !dwg) ? "data" : netBot;
  document.querySelector('[data-netbot="calc"]').hidden = !wk; document.querySelector('[data-netbot="dwg"]').hidden = !dwg; tabs("netbot", bot);
  $("nb-data").hidden = bot !== "data"; $("nb-calc").hidden = bot !== "calc"; $("nb-dwg").hidden = bot !== "dwg";
  if (u) {
    $("ds-h").textContent = `${u.id}, ${u.type === "coil" ? "turbine exhaust to hot oil" : u.type === "heater" ? `fired heat to ${nm(u.cold, true).toLowerCase()}` : u.type === "cooler" ? `air cooler on ${nm(u.hot, true).toLowerCase()}` : `${nm(u.hot, true).toLowerCase()} to ${nm(u.cold, true).toLowerCase()}${u.viaLoop ? " by hot oil" : ""}`}`;
    const [a, b] = specSheet(u); $("ds").innerHTML = a; $("ds2").innerHTML = b;
    $("tq-box").hidden = !((u.type === "recovery" || u.type === "coil") && [u.hi, u.ho, u.ci, u.co].every(fin));
  }
  if (wk) $("work").innerHTML = `<thead><tr><th>Step</th><th>Working</th><th class="n">Result</th><th>Source</th></tr></thead><tbody>${wk.map(([a, b, r, c]) => `<tr><td>${a}</td><td>${b}</td><td class="n">${r}</td><td class="src">${esc(c)}</td></tr>`).join("")}</tbody>`;
  $("methods").innerHTML = `<thead><tr><th>Step</th><th>Method</th><th>Source</th></tr></thead><tbody>${METHODS.map(([a, b, c]) => `<tr><td>${a}</td><td>${b}</td><td class="src">${esc(c)}</td></tr>`).join("")}</tbody>`;
  drawTq(); if (bot === "dwg") drawCad();
}
const pickUnit = (id, from) => { netSel = id; pick({ k: "unit", id }, "net"); network(); const el = from === "row" ? document.querySelector(`#units tr[data-unit="${CSS.escape(id)}"]`) : from === "pair" ? document.querySelector(`#pairs tr[data-unit="${CSS.escape(id)}"]`) : document.querySelector(`.hu[data-unit="${CSS.escape(id)}"]`); if (el) el.focus({ preventScroll: true }); };
const unitFrom = el => el.closest("#units") ? "row" : el.closest("#pairs") ? "pair" : "dot";
document.addEventListener("click", ev => { const hu = ev.target.closest("[data-unit]"); if (hu) pickUnit(hu.dataset.unit, unitFrom(hu)); });
document.addEventListener("keydown", ev => { if ((ev.key === "Enter" || ev.key === " ") && ev.target.matches && ev.target.matches("[data-unit]")) { ev.preventDefault(); pickUnit(ev.target.dataset.unit, unitFrom(ev.target)); } });
