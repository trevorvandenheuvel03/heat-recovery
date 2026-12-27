
/* ---------------- pinch: grand composite curve, problem table, validation, assumptions ---------------- */
function gccSvg(W, H) {
  const t = m.targetsProc, pts = E.grandComposite(t).filter(p => fin(p.x) && fin(p.y)); if (pts.length < 2) return "";
  const xmax = Math.max(...pts.map(p => p.x)) / 1000 * 1.12 || 1, ylo = Math.floor(Math.min(...pts.map(p => p.y)) / 25) * 25, yhi = Math.ceil(Math.max(...pts.map(p => p.y)) / 25) * 25;
  const L = 44, R = 16, T = 14, B = 34, X = x => L + x / 1000 / xmax * (W - L - R), Y = y => T + (1 - (y - ylo) / (yhi - ylo)) * (H - T - B);
  const step = xmax > 20 ? 5 : xmax > 8 ? 2 : 1;
  let g = "";
  for (let y = ylo; y <= yhi + 1e-9; y += 25) g += `<line x1="${L}" x2="${W - R}" y1="${Y(y).toFixed(1)}" y2="${Y(y).toFixed(1)}" stroke="var(--line)"/><text class="m" x="${L - 6}" y="${(Y(y) + 4).toFixed(1)}" text-anchor="end" font-size="13">${y}</text>`;
  for (let x = 0; x <= xmax + 1e-9; x += step) if (X(x * 1000) < W - R - 30) g += `<text class="m" x="${X(x * 1000).toFixed(1)}" y="${H - B + 17}" text-anchor="middle" font-size="13">${x}</text>`;
  g += `<text class="m" x="${W - R}" y="${H - B + 17}" text-anchor="end" font-size="13">MW</text><text class="m" x="${L + 4}" y="${T + 10}" font-size="13">°C, shifted</text>`;
  const d = pts.map((p, i) => `${i ? "L" : "M"}${X(p.x).toFixed(1)} ${Y(p.y).toFixed(1)}`).join(" ");
  g += `<path d="${d}L${X(0).toFixed(1)} ${Y(pts[pts.length - 1].y).toFixed(1)}L${X(0).toFixed(1)} ${Y(pts[0].y).toFixed(1)}z" fill="var(--rec)" opacity=".18"/><path d="${d}" fill="none" stroke="var(--ink)" stroke-width="2.5"/>`;
  const top = pts[0], bot = pts[pts.length - 1];
  g += `<circle cx="${X(top.x).toFixed(1)}" cy="${Y(top.y).toFixed(1)}" r="4.5" fill="var(--flame)"/><text x="${(X(top.x) + 8).toFixed(1)}" y="${(Y(top.y) + 4).toFixed(1)}" font-size="13">fired heat target ${mw(t.qhMin)} MW</text>`;
  const bl = X(bot.x) > W - 190; g += `<circle cx="${X(bot.x).toFixed(1)}" cy="${Y(bot.y).toFixed(1)}" r="4.5" fill="var(--steel)"/><text x="${(X(bot.x) + (bl ? -8 : 8)).toFixed(1)}" y="${(Y(bot.y) + (bl ? -8 : 4)).toFixed(1)}" text-anchor="${bl ? "end" : "start"}" font-size="13">cooling target ${mw(t.qcMin)} MW</text>`;
  if (fin(t.pinchShifted)) g += `<circle cx="${X(0).toFixed(1)}" cy="${Y(t.pinchShifted).toFixed(1)}" r="5" fill="var(--gold)" stroke="#000"/><text x="${(X(0) + 9).toFixed(1)}" y="${(Y(t.pinchShifted) - 7).toFixed(1)}" font-size="13">pinch, ${fx(t.pinchShifted, 0)} °C shifted (${fx(t.pinchHot, 0)} hot / ${fx(t.pinchCold, 0)} cold)</text>`;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Grand composite curve">${g}</svg>`;
}
function drawGcc() { const box = $("gcc"), W = box.clientWidth, H = box.clientHeight; if (!W || !H || !m) return; box.innerHTML = gccSvg(W, H); }
function ptableRows() {
  const t = m.targetsProc, out = [["Hot utility in", "", "", "", t.qhMin, false]];
  t.intervals.forEach(iv => out.push([String(iv.k + 1), `${fx(iv.hi, 1)} to ${fx(iv.lo, 1)}`, iv.netCp, iv.deltaH, iv.feasibleOut, Math.abs(iv.feasibleOut) < 0.5 && iv.k < t.intervals.length - 1]));
  out.push(["Cold utility out", "", "", "", t.qcMin, false]);
  return out;
}
function ptable() {
  $("ptab-sub").textContent = `process streams, ΔTmin ${fx(inp.dTmin, 0)} °C`;
  $("ptab").innerHTML = `<thead><tr><th>Interval</th><th>Shifted T, °C</th><th class="n">ΣCP hot − ΣCP cold, kW/K</th><th class="n">Surplus (+) or deficit (−), kW</th><th class="n">Heat cascaded, kW</th></tr></thead><tbody>` +
    ptableRows().map(([a, b, c, d, e, pin]) => `<tr${pin ? ' class="pin"' : ""}><td>${a}${pin ? " (pinch)" : ""}</td><td>${b}</td><td class="n">${fin(c) ? fx(c, 1) : ""}</td><td class="n">${fin(d) ? fx(d, 0) : ""}</td><td class="n">${fx(e, 0)}</td></tr>`).join("") + `</tbody>`;
}
function validationHtml() {
  let list = []; try { list = E.runVerification(); } catch (e) { list = []; }
  if (!list.length) return `<p class="hint">The validation cases could not run.</p>`;
  const all = list.every(c => c.pass);
  const fmt = (v, c, label) => !fin(v) ? "–" : /°C/.test(label) ? fx(v, 1) + " °C" : /Energy balance/.test(label) ? fx(v, 3) + " " + c.units : fx(v, 2) + " " + c.units;
  return `<p>${all ? "The problem table and network code that runs the plant model reproduces every published target below exactly." : "<span class=\"bad\">At least one published target is not reproduced. Check the rows marked Off.</span>"}</p>` + list.map(c => `<div class="vcase"><h3>${esc(c.title)}, ΔT<sub>min</sub> ${fx(c.dTmin, 0)} °C</h3><div class="scroll"><table class="dt"><thead><tr><th>Check</th><th class="n">Published or required</th><th class="n">This app</th><th class="n">Difference</th><th>Result</th></tr></thead><tbody>` +
    c.checks.map(k => { const diff = fin(k.actual) && fin(k.expected) ? k.actual - k.expected : null, pct = diff !== null && Math.abs(k.expected) > 1e-9 ? Math.abs(diff / k.expected) * 100 : null;
      return `<tr><td>${esc(k.label)}</td><td class="n">${fmt(k.expected, c, k.label)}</td><td class="n">${fmt(k.actual, c, k.label)}</td><td class="n">${diff === null ? "–" : pct !== null ? fx(pct, 2) + " %" : fx(Math.abs(diff), 3)}</td><td>${k.pass ? '<span class="ok">Match</span>' : '<span class="bad">Off</span>'}</td></tr>`; }).join("") +
    `</tbody></table></div><details><summary>Stream data</summary><div class="scroll"><table class="dt"><thead><tr><th>Stream</th><th>Type</th><th class="n">Supply, °C</th><th class="n">Target, °C</th><th class="n">CP, ${c.units}/K</th></tr></thead><tbody>${c.streams.map(x => `<tr><td>${esc(x.name)}</td><td>${x.type}</td><td class="n">${x.ts}</td><td class="n">${x.tt}</td><td class="n">${x.cp}</td></tr>`).join("")}</tbody></table></div></details></div>`).join("");
}
function validation() { $("valid").innerHTML = validationHtml(); }
function assumeRows() {
  const B = SF.BASIS, C = SF.ECON, K = SF.COST, U = SF.UTIL, TI = SF.TIER;
  return [
    ["Plant capacity", `${volBoth(inp.capacity)}, ${fx(inp.acidGasPct, 1)} % acid gas`, "Inputs; representative Montney sour-gas plant (project basis)"],
    ["Operating time and utilization", `${fx(C.hours, 0)} h/yr, ${fx(inp.utilPct, 0)} % utilization`, "Project basis"],
    ["Fired heater efficiency", `${fx(C.heaterEfficiency * 100, 0)} %`, "Project basis"],
    ["CO₂e emission factor, natural gas", `${fx(C.emissionFactor, 3)} t/GJ`, "About 50 kg CO₂/GJ for natural gas combustion; Environment and Climate Change Canada, National Inventory Report, Annex 6"],
    ["Gas price, AECO", `$${fx(inp.gasPrice, 2)}/GJ (kick-off $2.73/GJ for 2026)`, "Alberta Energy Regulator, Alberta Energy Outlook (ST98), 2026"],
    ["Carbon price, TIER", Object.entries(TI).map(([y, v]) => `${y}: $${v}/t`).join(", "), "Canada–Alberta implementation agreement, May 2026 ($95 in 2026, $100 in 2027, $130 by 2035, $140 by 2040); other years are model assumptions"],
    ["Carbon value realized", `${fx(inp.carbonPct, 0)} % of the TIER price`, "Inputs; TIER credits have traded as low as about $20/t (Blake, Cassels & Graydon, 2026)"],
    ["Discount rate", `${fx(inp.discountPct, 1)} %`, "Project specification (kick-off)"],
    ["Income tax", `${fx(C.taxRate * 100, 0)} %`, "Federal 15 % plus Alberta 8 % general corporate rates"],
    ["Depreciation; O&M", `${fx(C.depreciationYears, 0)}-year straight line; ${fx(C.omPct * 100, 0)} % of capital per year`, "Model assumptions"],
    ["Fan power and electricity", `${fx(C.fanFactor * 100, 0)} % of air-cooler duty at $${fx(C.powerPrice, 0)}/MWh`, "Model assumptions"],
    ["Exchanger cost", `Turton floating-head correlation (K₁ ${K.k1}, K₂ ${K.k2}, K₃ ${K.k3}), F_BM ${K.fbm}, CEPCI ${K.cepciBase} to ${K.cepciNow}, ${K.fx} CAD/USD, ×1.3 installation, ×1.2 contingency`, "Turton et al., Analysis, Synthesis, and Design of Chemical Processes, Appendix A; CEPCI from Chemical Engineering magazine"],
    ["Cost accuracy", "AACE Class 5, −30 %/+50 %", "AACE International Recommended Practice 18R-97"],
    ["Amine reboiler steam ratio", `${fx(B.steamRatio, 2)} kg steam/L lean amine`, "Addington and Ness, rules of thumb for amine units (Bryan Research & Engineering)"],
    ["Amine temperatures", `rich amine to regenerator ${fx(B.richToStripperT, 0)} °C, lean amine ${fx(B.leanAmineT, 0)} °C`, "Design basis (kick-off constraints C3)"],
    ["TEG reboiler", `${fx(B.tegReboilerT, 0)} °C maximum`, "Glycol degradation limit (kick-off constraint C2; GPSA Engineering Data Book)"],
    ["Turbine exhaust", `${fx(B.exhaustT, 0)} °C, leaves the WHRU at ${fx(inp.stackT, 0)} °C or hotter`, "Project basis; stack limit from Inputs (kick-off constraint C4)"],
    ["Minimum approach", `ΔTmin ${fx(inp.dTmin, 0)} °C; +${fx(B.exhaustExtraDt, 0)} °C on exhaust matches`, "Kick-off constraint C1"],
    ["Utilities", `hot oil ${U.hot.supply} to ${U.hot.return} °C; air ${U.cold.supply} to ${U.cold.return} °C`, "Model basis"],
    ["Stream data", "screening estimates from rules of thumb", "Confirm the selected option with a process simulation"],
  ];
}
function assumptions() { $("assume").innerHTML = `<thead><tr><th>Item</th><th>Value used</th><th>Source</th></tr></thead><tbody>${assumeRows().map(([a, b, c]) => `<tr><td>${a}</td><td>${b}</td><td class="src">${esc(c)}</td></tr>`).join("")}</tbody>`; }

/* ---------------- value: NPV range from repeated runs (Monte Carlo) ---------------- */
const MC_N = 2000;
let mcCache = null;
function rng(seed) { let a = seed >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const tri = (r, a, c, b) => { const u = r(), f = (c - a) / (b - a); return u < f ? a + Math.sqrt(u * (b - a) * (c - a)) : b - Math.sqrt((1 - u) * (b - a) * (b - c)); };
function mcSpec() { const u = inp.utilPct / 100; return [
  { k: "gas", label: "Gas price", lo: 0.6, ml: 1, hi: 1.6, show: v => `$${fx(v * inp.gasPrice, 2)}/GJ`, basis: "Range around the AER ST98 forecast; assumption" },
  { k: "carbon", label: "Carbon value realized", lo: 0.2, ml: 0.8, hi: 1, show: v => `${fx(v * inp.carbonPct, 0)} % of TIER`, basis: "Credits have traded as low as about $20/t against a $95/t headline (Blakes, 2026)" },
  { k: "capex", label: "Capital cost", lo: 0.7, ml: 1, hi: 1.5, show: v => `${v < 1 ? "−" : "+"}${fx(Math.abs(v - 1) * 100, 0)} %`.replace("+0 %", "base"), basis: "AACE Class 5 range, −30 %/+50 %" },
  { k: "util", label: "Utilization", lo: Math.max(0.4, u - 0.15), ml: u, hi: Math.min(1, u + 0.05), show: v => `${fx(v * 100, 0)} %`, basis: "Plant throughput decline or outages; assumption" },
]; }
function runMc(id) {
  const key = JSON.stringify([id, inp]); if (mcCache && mcCache.key === key) return mcCache;
  const o = opt(id); if (!o || id === "A") return (mcCache = { key, none: true });
  const r = rng(482), spec = mcSpec(), life = m.utilization.length, base = { deltaQh: o.dQh ?? m.base.qh - o.qh, deltaQc: o.dQc ?? m.base.qc - o.qc, econ: m.econIn, extraPowerKw: (o.pumpKw || 0) + (o.dpKw || 0) };
  const npvs = new Float64Array(MC_N);
  for (let i = 0; i < MC_N; i++) {
    const v = Object.fromEntries(spec.map(x => [x.k, tri(r, x.lo, x.ml, x.hi)]));
    npvs[i] = E.optionEconomics({ ...base, capex: o.capex * v.capex, utilization: Array(life).fill(v.util), priceFactor: v.gas, carbonFactor: v.carbon }).npv;
  }
  const s = Array.from(npvs).sort((a, b) => a - b), q = p => s[Math.min(s.length - 1, Math.max(0, Math.round(p * (s.length - 1))))];
  return (mcCache = { key, id, s, p10: q(0.1), p50: q(0.5), p90: q(0.9), mean: s.reduce((a, b) => a + b, 0) / s.length, loss: s.filter(v => v < 0).length / s.length, base: o.econ.npv });
}
function mcSvg(W, H, r) {
  if (!r || r.none) return "";
  const lo = Math.min(r.s[0], 0), hi = r.s[r.s.length - 1], nb = Math.max(12, Math.min(36, Math.floor(W / 22))), bw = (hi - lo) / nb || 1;
  const bins = Array(nb).fill(0); r.s.forEach(v => { bins[Math.min(nb - 1, Math.floor((v - lo) / bw))]++; });
  const L = 14, R = 14, T = 26, B = 34, X = v => L + (v - lo) / (hi - lo || 1) * (W - L - R), ymax = Math.max(...bins), Y = c => T + (1 - c / ymax) * (H - T - B);
  let g = "";
  bins.forEach((c, i) => { const a = lo + i * bw, x0 = X(a), x1 = X(a + bw); g += `<rect x="${(x0 + 0.5).toFixed(1)}" y="${Y(c).toFixed(1)}" width="${Math.max(0.5, x1 - x0 - 1).toFixed(1)}" height="${(H - B - Y(c)).toFixed(1)}" fill="${a + bw / 2 < 0 ? "var(--flame)" : "var(--rec)"}"/>`; });
  g += `<line x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}" stroke="var(--ink)"/>`;
  const tick = (v, label, bold) => `<line x1="${X(v).toFixed(1)}" x2="${X(v).toFixed(1)}" y1="${T - 8}" y2="${H - B}" stroke="var(--ink)" stroke-width="${bold ? 2 : 1}" stroke-dasharray="${bold ? "" : "4 3"}"/><text x="${X(v).toFixed(1)}" y="${T - 12}" text-anchor="middle" font-size="12">${label}</text>`;
  g += tick(r.p10, "P10", false) + tick(r.p50, "P50", true) + tick(r.p90, "P90", false);
  if (lo < 0) g += `<text x="${X(0).toFixed(1)}" y="${H - B + 30}" text-anchor="middle" font-size="12" class="m">0</text>`;
  [lo, hi].forEach((v, i) => { g += `<text x="${X(v).toFixed(1)}" y="${H - B + 17}" text-anchor="${i ? "end" : "start"}" font-size="13" class="m">${money(v, 1)}</text>`; });
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Distribution of NPV over ${MC_N} runs">${g}</svg>`;
}
function drawMc() { if (!vis("econ") || !m) return; mcPanel(); const box = $("mc"), W = box.clientWidth, H = box.clientHeight; if (!W || !H) return; box.innerHTML = mcSvg(W, H, runMc(focusId())); }
function mcPanel() {
  const id = focusId(), r = runMc(id);
  $("mc-sub").textContent = r.none ? "" : `${id}, ${MC_N.toLocaleString("en-CA")} runs, after tax`;
  $("mc-stat").innerHTML = r.none ? "" : [["P10 (low)", money(r.p10)], ["P50 (median)", money(r.p50)], ["P90 (high)", money(r.p90)], ["Chance NPV < 0", fx(r.loss * 100, 1) + " %"]].map(([l, v]) => `<div class="tile"><small>${l}</small><b>${v}</b></div>`).join("");
  $("mc-in").innerHTML = `<table class="ds"><tbody>${mcSpec().map(x => `<tr><th>${x.label}<br><span class="src">${esc(x.basis)}</span></th><td>${x.show(x.lo)} to ${x.show(x.hi)}<br><span class="src">most likely ${x.show(x.ml)}</span></td></tr>`).join("")}</tbody></table><p class="hint" style="margin-top:8px">Each run draws all four from triangular distributions and recomputes the after-tax cash flow. The random seed is fixed, so the same inputs always give the same range.</p>`;
}


