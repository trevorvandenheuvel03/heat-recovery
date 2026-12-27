/* ---------------- heat-flow data ---------------- */
function sankeyData(id, mm) {
  mm = mm || m; const useCache = mm === m;
  if (useCache && cache[id]) return cache[id];
  let streams = mm.streams, rec = [];
  if (id === "A") rec = mm.base.matches.filter(x => x.q > 0).map(x => ({ h: x.hot, c: x.cold, q: x.q, x: "" }));
  else if (id === "S4") { streams = mm.S4.streams; rec = mm.S4.base.matches.filter(x => x.q > 0).map(x => ({ h: x.hot, c: x.cold, q: x.q, x: "" })); }
  else rec = mm[id].n.exchangers.filter(x => x.type === "recovery" && x.duty > 0).map(x => ({ h: x.hot, c: x.cold, q: x.duty, x: x.id }));
  const agg = {};
  rec.forEach(r => { const k = r.h + ">" + r.c; if (!agg[k]) agg[k] = { s: r.h, t: r.c, kw: 0, kind: "rec", ids: [] }; agg[k].kw += r.q; if (r.x) agg[k].ids.push(r.x); });
  const links = Object.values(agg);
  const recIn = i => links.filter(l => l.t === i).reduce((a, l) => a + l.kw, 0), recOut = i => links.filter(l => l.s === i).reduce((a, l) => a + l.kw, 0);
  const hot = streams.filter(s => s.type === "hot" && !s.soft).sort((a, b) => duty(b) - duty(a)), exh = streams.filter(s => s.type === "hot" && s.soft);
  const cold = streams.filter(s => s.type === "cold").sort((a, b) => duty(b) - duty(a));
  let fired = 0, air = 0, stack = 0;
  cold.forEach(s => { const f = duty(s) - recIn(s.id); if (f > 1) { links.push({ s: "FUEL", t: s.id, kw: f, kind: "fuel" }); fired += f; } });
  hot.forEach(s => { const a = duty(s) - recOut(s.id); if (a > 1) { links.push({ s: s.id, t: "AIR", kw: a, kind: "air" }); air += a; } });
  exh.forEach(s => { const a = duty(s) - recOut(s.id); if (a > 1) { links.push({ s: s.id, t: "STACK", kw: a, kind: "stack" }); stack += a; } });
  const src = [{ id: "FUEL", kw: fired }, ...hot.map(s => ({ id: s.id, kw: duty(s) })), ...exh.map(s => ({ id: s.id, kw: duty(s) }))].filter(n => n.kw > 1);
  const snk = [...cold.map(s => ({ id: s.id, kw: duty(s) })), { id: "AIR", kw: air }, { id: "STACK", kw: stack }].filter(n => n.kw > 1);
  const recovered = links.filter(l => l.kind === "rec").reduce((a, l) => a + l.kw, 0);
  const out = { src, snk, links, fired, air, stack, recovered, lt: src.reduce((a, n) => a + n.kw, 0), rt: snk.reduce((a, n) => a + n.kw, 0), nrec: rec.length };
  if (useCache) cache[id] = out;
  return out;
}

let mctx = null;
function textW(t, size) { try { if (!mctx) mctx = document.createElement("canvas").getContext("2d"); mctx.font = `500 ${size}px Barlow, "Segoe UI", sans-serif`; return mctx.measureText(t).width; } catch (e) { return t.length * size * 0.55; } }
function spread(items, lo, hi, gap) {
  items.forEach((it, i) => { if (i && it.ly < items[i - 1].ly + gap) it.ly = items[i - 1].ly + gap; });
  for (let i = items.length - 1; i >= 0; i--) { const lim = i === items.length - 1 ? hi : items[i + 1].ly - gap; if (items[i].ly > lim) items[i].ly = lim; }
  if (items.length && items[0].ly < lo) { const d = lo - items[0].ly; items.forEach(it => { it.ly += d; }); }
}

function drawSankey(boxId) {
  const box = $(boxId); box.style.height = ""; const W = box.clientWidth; let H = box.clientHeight;
  if (!W || !H || !m) return;
  const all = IDS.map(id => sankeyData(id)), src0 = sankeyData(sel);
  const d = { src: src0.src.map(n => ({ ...n })), snk: src0.snk.map(n => ({ ...n })), links: src0.links.map(l => ({ ...l })) };
  const fs = W < 600 ? 13 : 14;
  const meas = (nodes, short) => Math.max(...nodes.map(n => textW(nm(n.id, short), fs)), textW("00.00", 13));
  const narrow = meas(d.src, false) + 16 > W * 0.3 || meas(d.snk, false) + 16 > W * 0.3;
  const lwL = Math.min(Math.round(meas(d.src, narrow) + 14), Math.round(W * 0.4)), lwR = Math.min(Math.round(meas(d.snk, narrow) + 14), Math.round(W * 0.4));
  const nw = W < 600 ? 8 : 11, gap = W < 600 ? 9 : 11, padT = 8, padB = 8;
  const nMax = Math.max(...all.map(x => Math.max(x.src.length, x.snk.length))), maxTot = Math.max(...all.map(x => Math.max(x.lt, x.rt)));
  const k = (H - padT - padB - gap * (nMax - 1)) / maxTot;
  const place = (nodes, x) => { let y = padT; nodes.forEach(n => { n.h = Math.max(2, n.kw * k); n.y = y; n.x = x; n.o = 0; y += n.h + gap; }); };
  place(d.src, lwL); place(d.snk, W - lwR - nw);
  const si = Object.fromEntries(d.src.map((n, i) => [n.id, i])), ti = Object.fromEntries(d.snk.map((n, i) => [n.id, i]));
  const S = Object.fromEntries(d.src.map(n => [n.id, n])), T = Object.fromEntries(d.snk.map(n => [n.id, n]));
  const links = d.links.filter(l => S[l.s] && T[l.t]);
  d.src.forEach(n => links.filter(l => l.s === n.id).sort((a, b) => ti[a.t] - ti[b.t]).forEach(l => { l.w = l.kw * k; l.y0 = n.y + n.o; n.o += l.w; }));
  d.snk.forEach(n => links.filter(l => l.t === n.id).sort((a, b) => si[a.s] - si[b.s]).forEach(l => { l.y1 = n.y + n.o; n.o += l.w; }));
  // Same scale for all options, so the bands can be compared; the box ends below the last block of this one.
  H = Math.ceil(Math.min(H, Math.max(...[...d.src, ...d.snk].map(n => n.y + n.h)) + 30)); box.style.height = H + "px";
  const x0 = lwL + nw, x1 = W - lwR - nw, xm = (x0 + x1) / 2;
  const path = l => { const a = l.y0, b = l.y1, w = Math.max(1, l.w); return `M${x0} ${a.toFixed(1)}C${xm} ${a.toFixed(1)} ${xm} ${b.toFixed(1)} ${x1} ${b.toFixed(1)}L${x1} ${(b + w).toFixed(1)}C${xm} ${(b + w).toFixed(1)} ${xm} ${(a + w).toFixed(1)} ${x0} ${(a + w).toFixed(1)}Z`; };
  const word = { fuel: "fuel burned", rec: "recovered", air: "rejected to air", stack: "to stack" };
  const lab = (nodes, side) => {
    const items = nodes.map(n => ({ n, ly: n.y + n.h / 2 }));
    spread(items, padT + 8, H - padB - 20, W < 600 ? 33 : 35);
    return items.map(({ n, ly }) => {
      const tx = side === "L" ? n.x - 8 : n.x + nw + 8, anc = side === "L" ? "end" : "start", cy = n.y + n.h / 2;
      const lead = Math.abs(ly - 6 - cy) > 6 ? `<line class="leader" x1="${side === "L" ? n.x - 2 : n.x + nw + 2}" y1="${cy.toFixed(1)}" x2="${side === "L" ? n.x - 6 : n.x + nw + 6}" y2="${(ly - 6).toFixed(1)}"/>` : "";
      return `${lead}<text x="${tx}" y="${(ly - 2).toFixed(1)}" text-anchor="${anc}" font-size="${fs}" font-weight="500">${esc(nm(n.id, narrow))}</text><text class="m" x="${tx}" y="${(ly + fs).toFixed(1)}" text-anchor="${anc}" font-size="13">${mw(n.kw)}</text>`;
    }).join("");
  };
  const cls = n => n.id === "FUEL" ? "nd fuel" : n.id === "AIR" ? "nd air" : n.id === "STACK" ? "nd stack" : "nd";
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Heat flows through the plant">
    ${links.map(l => `<path class="lk ${l.kind}" d="${path(l)}" data-tip="${esc(nm(l.s))} to ${esc(nm(l.t))}: ${mw(l.kw)} MW ${word[l.kind]}${l.ids && l.ids.length ? " (" + l.ids.join(", ") + ")" : ""}"/>`).join("")}
    ${[...d.src, ...d.snk].map(n => `<rect class="${cls(n)}" x="${n.x}" y="${n.y.toFixed(1)}" width="${nw}" height="${n.h.toFixed(1)}" data-tip="${esc(nm(n.id))}: ${mw(n.kw)} MW"/>`).join("")}
    ${lab(d.src, "L")}${lab(d.snk, "R")}</svg>`;
}

/* ---------------- economics charts ---------------- */
function niceStep(range, target) { const raw = range / target, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p; return (f < 1.5 ? 1 : f < 3.5 ? 2 : f < 7.5 ? 5 : 10) * p; }
function drawCash(box = $("cash")) {
  const W = box.clientWidth, H = box.clientHeight; if (!W || !H || !m) return;
  const focus = focusId(), narrow = W < 520;
  const series = ["S4", "S1", "S2"].map(id => { let c = 0; return { id, pts: opt(id).econ.flows.map(v => (c += v) / 1e6) }; });
  const all = series.flatMap(s => s.pts), ymin = Math.min(0, ...all), ymax = Math.max(1, ...all), n = series[0].pts.length - 1;
  const L = 44, R = 36, T = 10, B = 28, X = t => L + t / n * (W - L - R), Y = v => T + (1 - (v - ymin) / (ymax - ymin)) * (H - T - B);
  const st = niceStep(ymax - ymin, 5); let g = "";
  for (let v = Math.ceil(ymin / st) * st; v <= ymax + 1e-9; v += st) g += `<line x1="${L}" x2="${W - R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" stroke="var(--line)"/><text class="m" x="${L - 7}" y="${(Y(v) + 4).toFixed(1)}" text-anchor="end" font-size="13">${fx(v, 0)}</text>`;
  g += `<line x1="${L}" x2="${W - R}" y1="${Y(0).toFixed(1)}" y2="${Y(0).toFixed(1)}" stroke="var(--ink)"/>`;
  for (let t = 0; t <= n; t += narrow ? 10 : 5) g += `<text class="m" x="${X(t).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="13">${t === 0 ? "yr 0" : t}</text>`;
  const ends = series.map(s => ({ s, y: Y(s.pts[n]) })).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y < ends[i - 1].y + 17) ends[i].y = ends[i - 1].y + 17;
  const fills = series.filter(s => s.id === focus).map(s => `<polygon fill="${SCOL[s.id][0]}" opacity=".12" points="${X(0)},${Y(0)} ${s.pts.map((v, t) => `${X(t).toFixed(1)},${Y(v).toFixed(1)}`).join(" ")} ${X(n)},${Y(0)}"/>`).join("");
  const lines = series.map(s => { const on = s.id === focus; return `<polyline fill="none" stroke="${SCOL[s.id][0]}"${SCOL[s.id][1] ? ` stroke-dasharray="${SCOL[s.id][1]}"` : ""} stroke-width="${on ? 3 : 1.8}" points="${s.pts.map((v, t) => `${X(t).toFixed(1)},${Y(v).toFixed(1)}`).join(" ")}" data-tip="${s.id}: ${money(s.pts[n] * 1e6)} cumulative after 20 years"/>`; }).join("");
  const labels = ends.map(({ s, y }) => `<text x="${W - R + 5}" y="${(y + 4).toFixed(1)}" font-size="14" font-weight="${s.id === focus ? 600 : 400}"${s.id === focus ? "" : ' class="m"'}>${s.id}</text>`).join("");
  const pb = opt(focus).econ.payback; let mark = "";
  if (fin(pb) && pb <= n) { const px = X(pb), py = Y(0); mark = `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="6" fill="var(--gold)" stroke="#000" stroke-width="1.5" data-tip="Payback ${fx(pb, 1)} years"/><text x="${(px + 9).toFixed(1)}" y="${(py + 18).toFixed(1)}" font-size="13">payback ${fx(pb, 1)} yr</text>`; }
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Cumulative after-tax cash">${g}${fills}${lines}${labels}${mark}</svg>`;
}
function drawWaterfall(box = $("wf")) {
  const W = box.clientWidth, H = box.clientHeight; if (!W || !H || !m) return;
  const o = opt(focusId()), e = o.econ;
  const steps = [["Fuel", e.pvFuel], ["Carbon", e.pvCarbon], ["Fans", e.pvPower], ["O&M", e.pvOm], ["Tax", e.pvTax], ["Capital", -o.capex]];
  let run = 0; const bars = steps.map(([l, v]) => { const a = run; run += v; return { l, v, a, b: run }; });
  bars.push({ l: "NPV", v: e.npv, a: 0, b: e.npv, tot: true });
  const lo = Math.min(0, ...bars.map(b => Math.min(b.a, b.b))), hi = Math.max(...bars.map(b => Math.max(b.a, b.b)));
  const dp = Math.max(...bars.map(b => Math.abs(b.v))) < 3e6 ? 2 : 1;
  const L = 6, R = 6, T = 22, B = 26, n = bars.length, bw = (W - L - R) / n, Y = v => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const g = bars.map((b, i) => { const x = L + i * bw + bw * 0.16, w = bw * 0.68, y1 = Y(Math.max(b.a, b.b)), y2 = Y(Math.min(b.a, b.b)); const col = b.tot ? "var(--rec)" : b.v >= 0 ? "var(--ink)" : "var(--steel)";
    return `<rect x="${x.toFixed(1)}" y="${y1.toFixed(1)}" width="${w.toFixed(1)}" height="${Math.max(1.5, y2 - y1).toFixed(1)}" fill="${col}" ${b.tot ? 'stroke="#000"' : ""} data-tip="${b.l}: ${money(b.v)}"/>${i < n - 1 && !b.tot && !bars[i + 1].tot ? `<line x1="${(x + w).toFixed(1)}" x2="${(x + bw).toFixed(1)}" y1="${Y(b.b).toFixed(1)}" y2="${Y(b.b).toFixed(1)}" stroke="var(--mute)" stroke-dasharray="2 2"/>` : ""}<text x="${(x + w / 2).toFixed(1)}" y="${(y1 - 6).toFixed(1)}" text-anchor="middle" font-size="13"${b.tot ? ' font-weight="600"' : ""}>${(b.v < 0 && Math.abs(b.v) >= 5 * Math.pow(10, 3 - dp) ? "−" : "") + fx(Math.abs(b.v) / 1e6, dp)}</text><text class="m" x="${(x + w / 2).toFixed(1)}" y="${H - 7}" text-anchor="middle" font-size="13">${b.l}</text>`; }).join("");
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="NPV build-up"><line x1="${L}" x2="${W - R}" y1="${Y(0).toFixed(1)}" y2="${Y(0).toFixed(1)}" stroke="var(--line)"/>${g}</svg>`;
}
function tornado() {
  const id = focusId(), o = opt(id), base = { ...m.econIn };
  const d = { deltaQh: o.dQh ?? m.base.qh - o.qh, deltaQc: o.dQc ?? m.base.qc - o.qc, extraPowerKw: (o.pumpKw || 0) + (o.dpKw || 0) };
  const npv = (econ, capex, util) => E.optionEconomics({ ...d, capex, utilization: util || m.utilization, econ }).npv;
  const u = v => Array(m.utilization.length).fill(v);
  const cases = [
    ["Gas price", npv({ ...base, gasPrice: base.gasPrice * 0.5 }, o.capex), npv({ ...base, gasPrice: base.gasPrice * 1.5 }, o.capex), "$" + fx(base.gasPrice * 0.5, 2), "$" + fx(base.gasPrice * 1.5, 2)],
    ["Carbon price", npv({ ...base, carbonRealization: 0 }, o.capex), npv({ ...base, carbonRealization: 1.5 }, o.capex), "0 %", "150 %"],
    ["Capital", npv(base, o.capex * 1.5), npv(base, o.capex * 0.7), "+50 %", "−30 %"],
    ["Utilisation", npv(base, o.capex, u(0.7)), npv(base, o.capex, u(1)), "70 %", "100 %"],
    ["Discount rate", npv({ ...base, discountRate: base.discountRate + 0.02 }, o.capex), npv({ ...base, discountRate: Math.max(0.01, base.discountRate - 0.02) }, o.capex), fx((base.discountRate + 0.02) * 100, 0) + " %", fx((base.discountRate - 0.02) * 100, 0) + " %"],
  ].map(c => ({ l: c[0], lo: Math.min(c[1], c[2]), hi: Math.max(c[1], c[2]), loL: c[1] <= c[2] ? c[3] : c[4], hiL: c[1] <= c[2] ? c[4] : c[3] })).sort((a, b) => (b.hi - b.lo) - (a.hi - a.lo));
  const b0 = o.econ.npv, lo = Math.min(...cases.map(c => c.lo), b0), hi = Math.max(...cases.map(c => c.hi), b0), pad = (hi - lo) * 0.22;
  const X = v => ((v - (lo - pad)) / (hi - lo + 2 * pad) * 100).toFixed(2);
  $("tn-sub").textContent = `${id}, base ${money(b0)}`;
  $("torn").innerHTML = cases.map(c => `<div class="tn"><span>${c.l}</span><div class="t" data-tip="${c.l}: ${money(c.lo)} at ${c.loL}, ${money(c.hi)} at ${c.hiL}"><i class="lo" style="left:${X(c.lo)}%;width:${(X(b0) - X(c.lo)).toFixed(2)}%"></i><i class="hi" style="left:${X(b0)}%;width:${(X(c.hi) - X(b0)).toFixed(2)}%"></i><span class="base" style="left:${X(b0)}%"></span><span style="right:${(100 - X(c.lo) + 1.5).toFixed(2)}%">${c.loL}</span><span style="left:${(+X(c.hi) + 1.5).toFixed(2)}%">${c.hiL}</span></div></div>`).join("");
  $("stress").innerHTML = [["Prices halved", o.low.npv], ["No carbon price", o.noCarbon.npv], ["2× capital, no carbon", o.capex2NoCarbon.npv], ["IRR", fin(o.econ.irr) ? fx(o.econ.irr * 100, 0) + " %" : "–"]].map(([l, v]) => `<div class="tile"><small>${l}</small><b style="${typeof v === "number" && v < 0 ? "color:var(--flame)" : ""}">${typeof v === "number" ? money(v) : v}</b></div>`).join("");
}
const mixCol = (c, p) => `color-mix(in srgb, ${c} ${p}%, var(--panel))`, WCOL = { S2: mixCol("var(--sv-oil)", 58), S1: mixCol("var(--sv-am)", 45), S4: mixCol("var(--steel)", 38), A: "var(--soft)" };   // the same colour for an option in every chart
function winnerAt(g, c) {
  const best = { id: "A", npv: 0 };
  ["S1", "S2", "S4"].forEach(id => { const o = opt(id); if (!o) return;
    const v = E.optionEconomics({ deltaQh: o.dQh ?? m.base.qh - o.qh, deltaQc: o.dQc ?? m.base.qc - o.qc, extraPowerKw: (o.pumpKw || 0) + (o.dpKw || 0), capex: o.capex, utilization: m.utilization, econ: { ...m.econIn, gasPrice: g, carbonRealization: c } }).npv;
    if (v > best.npv) { best.id = id; best.npv = v; } });
  return best;
}
function wmapHtml() {
  const gas = [1.5, 2, 2.5, 3, 3.5, 4, 4.5], carb = [0, 0.25, 0.5, 0.75, 1, 1.25], g0 = m.econIn.gasPrice, c0 = m.econIn.carbonRealization;
  const gi = gas.reduce((b, g, i) => Math.abs(g - g0) < Math.abs(gas[b] - g0) ? i : b, 0), ci = carb.reduce((b, c, i) => Math.abs(c - c0) < Math.abs(carb[b] - c0) ? i : b, 0);
  let h = `<div class="wmap" style="grid-template-columns:72px repeat(${carb.length},1fr)"><div class="ax">Gas $/GJ</div>${carb.map(c => `<div class="ax">${fx(c * 100, 0)} %</div>`).join("")}`;
  gas.slice().reverse().forEach((g, ri) => { const i = gas.length - 1 - ri;
    h += `<div class="ax">$${fx(g, 2)}</div>` + carb.map((c, j) => { const w = winnerAt(g, c); return `<div class="${i === gi && j === ci ? "cur" : ""}" style="background:${WCOL[w.id]}" data-tip="Gas $${fx(g, 2)}/GJ, carbon ${fx(c * 100, 0)} % of TIER: ${w.id === "A" ? "no option pays back" : `${w.id} wins with ${money(w.npv)}`}">${w.id === "A" ? "–" : w.id}</div>`; }).join(""); });
  h += `</div><p class="hint" style="margin:8px 0 0">Columns: carbon credit value as a share of the TIER price. Outlined cell: closest to the current inputs.</p>`; return h;
}
function winnerMap() {
  const g0 = m.econIn.gasPrice, c0 = m.econIn.carbonRealization; $("wmap").innerHTML = wmapHtml();
  let cross = null; for (let c = 0; c <= 1.5001; c += 0.01) { if (winnerAt(g0, c).id === "S2") { cross = c; break; } }
  const now = winnerAt(g0, c0).id, lowC = winnerAt(g0, 0).id;
  $("wmap-note").textContent = cross === null ? `At $${fx(g0, 2)}/GJ gas, S2 never has the highest NPV for carbon values up to 150 % of TIER.` :
    `At today's gas price ($${fx(g0, 2)}/GJ), S2 has the highest NPV once carbon credits are worth at least ${fx(cross * 100, 0)} % of the TIER price. Below that, ${lowC === "A" ? "no option pays back" : lowC + " is the better choice"}. At the current inputs the winner is ${now === "A" ? "no change" : now}. The recommendation therefore rests on how much of the carbon value the plant can actually realise.`;
  $("wmap-key").innerHTML = ["S2", "S1", "S4", "A"].map(k => `<span><i style="background:${WCOL[k]};outline:1px solid var(--line)"></i>${k === "A" ? "No option pays back" : `${k} ${info(k)}`}</span>`).join("");
}
function unitEcon() {
  const boe = isBoe(), u = boe ? "boe" : "Mscf", day = inp.capacity * 1000 / (boe ? BOE : 1), util = m.utilization[0], yr = day * 365 * util, eta = m.econIn.heaterEfficiency;
  const d = (v, dp) => fin(v) ? (v < 0 ? "−$" : "$") + fx(Math.abs(v), dp) : "–";
  const rows = [
    ["Throughput", `${u}/d`, () => fx(day, 0)],
    ["Fuel burned for process heat", `GJ per ${u}`, o => fx(o.qh / eta * 0.0036 * 24 / day, boe ? 3 : 4)],
    ["Savings, year 1", `$ per ${u}`, o => o.id === "A" ? "–" : d(o.econ.savingsYear1 / yr, boe ? 2 : 3)],
    ["CO₂e avoided, year 1", `kg per ${u}`, o => o.id === "A" ? "–" : fx(o.econ.co2Year1 * 1000 / yr, 2)],
    ["Capital per flowing unit", `$ per ${u}/d`, o => o.id === "A" ? "–" : d(o.capex / day, 0)],
    ["After-tax NPV per flowing unit", `$ per ${u}/d`, o => o.id === "A" ? "–" : d(o.econ.npv / day, 0)],
  ];
  return { u, day, yr, rows, head: ["", "Unit", "Today", "S4", "S1", "S2"], body: rows.map(([l, un, f]) => [l, un, ...["A", "S4", "S1", "S2"].map(id => f(opt(id)))]),
    note: `${boe ? `Barrels of oil equivalent at ${BOE} Mscf per boe, the 6:1 energy-equivalence convention used in Canadian reserves reporting (NI 51-101). ` : ""}Per-unit figures use ${fx(util * 100, 0)} % utilization; flowing units are the plant's design rate, the basis A&D deals price on.` };
}
function value() {
  { const ue = unitEcon(); $("ue-sub").textContent = `per ${ue.u} of plant throughput`;
    $("ue").innerHTML = `<thead><tr>${ue.head.map((h, i) => `<th${i > 1 ? ' class="n"' : ""}>${h}</th>`).join("")}</tr></thead><tbody>${ue.body.map(r => `<tr>${r.map((c, i) => i === 0 ? `<th>${c}</th>` : `<td${i > 1 ? ' class="n"' : ""}>${c}</td>`).join("")}</tr>`).join("")}</tbody>`;
    $("ue-note").textContent = ue.note; }
  const id = focusId(), o = opt(id), e = o.econ;
  $("val-h").textContent = sel === "A" ? `Best option ${id}: ${money(e.npv)} NPV, payback ${fin(e.payback) ? fx(e.payback, 1) + " yr" : "none"}` : `${id} returns ${money(e.npv)} after tax`;
  $("wf-sub").textContent = `${id}, present value, $M`;
  tornado();
  if (vis("econ")) winnerMap();
}

/* ---------------- targets ---------------- */
function drawComp(box = $("comp")) {
  const W = box.clientWidth, H = box.clientHeight; if (!W || !H || !m) return;
  const hot = m.composite.hot, cold = m.composite.cold, t = m.targetsProc, narrow = W < 520;
  const xmax = Math.max(...hot.map(p => p.x), ...cold.map(p => p.x)) / 1000, ymax = Math.ceil(Math.max(...hot.map(p => p.y), ...cold.map(p => p.y)) / 25) * 25 + 25;
  const L = 40, R = 12, T = 10, B = 56, X = x => L + x / 1000 / xmax * (W - L - R), Y = y => T + (1 - y / ymax) * (H - T - B);
  const pth = pts => pts.map((p, i) => `${i ? "L" : "M"}${X(p.x).toFixed(1)} ${Y(p.y).toFixed(1)}`).join(" ");
  let g = "";
  for (let y = 0; y <= ymax; y += 50) g += `<line x1="${L}" x2="${W - R}" y1="${Y(y).toFixed(1)}" y2="${Y(y).toFixed(1)}" stroke="var(--line)"/><text class="m" x="${L - 6}" y="${(Y(y) + 4).toFixed(1)}" text-anchor="end" font-size="13">${y}</text>`;
  for (let x = 0; x <= xmax + 1e-9; x += narrow ? 10 : 5) g += `<text class="m" x="${X(x * 1000).toFixed(1)}" y="${H - B + 17}" text-anchor="middle" font-size="13">${x}</text>`;
  g += `<text class="m" x="${W - R}" y="${H - B + 17}" text-anchor="end" font-size="13">MW</text><text class="m" x="${L + 4}" y="${T + 10}" font-size="13">°C</text>`;
  const he = hot[hot.length - 1], ce = cold[cold.length - 1], cs = cold[0], yTop = Y(Math.max(he.y, ce.y)) - 8;
  const brk = (xa, xb, y, label, below) => `<path d="M${X(xa).toFixed(1)} ${(y - 5).toFixed(1)}V${(y + 5).toFixed(1)}M${X(xa).toFixed(1)} ${y.toFixed(1)}H${X(xb).toFixed(1)}M${X(xb).toFixed(1)} ${(y - 5).toFixed(1)}V${(y + 5).toFixed(1)}" stroke="var(--ink)" stroke-width="1.5" fill="none"/><text x="${((X(xa) + X(xb)) / 2).toFixed(1)}" y="${(below ? y + 18 : y - 7).toFixed(1)}" text-anchor="middle" font-size="13">${label}</text>`;
  let pinch = "";
  if (fin(t.pinchHot)) { let px = null; for (let i = 1; i < hot.length; i++) { const a = hot[i - 1], b = hot[i]; if ((a.y - t.pinchHot) * (b.y - t.pinchHot) <= 0 && a.y !== b.y) { px = a.x + (t.pinchHot - a.y) / (b.y - a.y) * (b.x - a.x); break; } }
    if (px !== null) pinch = `<line x1="${X(px).toFixed(1)}" x2="${X(px).toFixed(1)}" y1="${Y(t.pinchHot).toFixed(1)}" y2="${Y(t.pinchCold).toFixed(1)}" stroke="var(--ink)" stroke-width="3"/><circle cx="${X(px).toFixed(1)}" cy="${Y(t.pinchHot).toFixed(1)}" r="5" fill="var(--gold)" stroke="#000" data-tip="Pinch ${fx(t.pinchHot, 0)} °C hot / ${fx(t.pinchCold, 0)} °C cold"/><text x="${(X(px) - 9).toFixed(1)}" y="${(Y(t.pinchHot) - 9).toFixed(1)}" text-anchor="end" font-size="13">pinch ${fx(t.pinchHot, 0)}/${fx(t.pinchCold, 0)} °C</text>`; }
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Composite curves">${g}<path d="${pth(hot)}" fill="none" stroke="var(--flame)" stroke-width="3" data-tip="Hot composite: streams that give heat"/><path d="${pth(cold)}" fill="none" stroke="var(--steel)" stroke-width="3" data-tip="Cold composite: streams that need heat"/>${brk(he.x, ce.x, yTop, `fired ${mw(t.qhMin)}`, false)}${brk(0, cs.x, H - B + 30, `cooling ${mw(t.qcMin)}`, true)}${pinch}<text x="${X(0) + 6}" y="${(Y(hot[0].y) - 10).toFixed(1)}" font-size="13" fill="var(--flame)">hot</text><text x="${(X(cs.x) + 10).toFixed(1)}" y="${(Y(cs.y) - 4).toFixed(1)}" font-size="13">cold</text></svg>`;
}
let sweepCache = null;
function drawSweep() {
  const box = $("sweep"), W = box.clientWidth, H = box.clientHeight; if (!W || !H || !m) return;
  const key = JSON.stringify([inp.capacity, inp.acidGasPct, inp.inletHeater]);
  if (!sweepCache || sweepCache.key !== key) { const pts = []; for (let dt = 5; dt <= 30; dt += 1) { try { pts.push({ dt, q: E.problemTable(m.proc, dt).qhMin }); } catch (e) { } } sweepCache = { key, pts }; }
  const pts = sweepCache.pts; if (!pts.length) return;
  const L = 40, R = 14, T = 14, B = 30, ymax = Math.ceil(Math.max(m.base.qh, ...pts.map(p => p.q)) / 1000 / 2) * 2 + 0.0001;
  const X = dt => L + (dt - 5) / 25 * (W - L - R), Y = q => T + (1 - q / 1000 / ymax) * (H - T - B);
  let g = "";
  for (let y = 0; y <= ymax; y += 2) g += `<line x1="${L}" x2="${W - R}" y1="${Y(y * 1000).toFixed(1)}" y2="${Y(y * 1000).toFixed(1)}" stroke="var(--line)"/><text class="m" x="${L - 6}" y="${(Y(y * 1000) + 4).toFixed(1)}" text-anchor="end" font-size="13">${y}</text>`;
  for (let dt = 5; dt <= 30; dt += 5) g += `<text class="m" x="${X(dt).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="13">${dt}${dt === 30 ? " °C" : ""}</text>`;
  const cur = pts.find(p => p.dt === inp.dTmin) || pts[0];
  const today = `<line x1="${L}" x2="${W - R}" y1="${Y(m.base.qh).toFixed(1)}" y2="${Y(m.base.qh).toFixed(1)}" stroke="var(--flame)" stroke-dasharray="5 4"/><text x="${W - R}" y="${(Y(m.base.qh) - 7).toFixed(1)}" text-anchor="end" font-size="13" fill="var(--flame)">today ${mw(m.base.qh)}</text>`;
  const s2 = `<line x1="${L}" x2="${W - R}" y1="${Y(m.S2.qh).toFixed(1)}" y2="${Y(m.S2.qh).toFixed(1)}" stroke="var(--rec)" stroke-width="2"/><text x="${W - R}" y="${(Y(m.S2.qh) - 7).toFixed(1)}" text-anchor="end" font-size="13">S2 with exhaust ${mw(m.S2.qh)}</text>`;
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Minimum fired heat against minimum approach temperature">${g}${today}${s2}<polyline fill="none" stroke="var(--ink)" stroke-width="3" points="${pts.map(p => `${X(p.dt).toFixed(1)},${Y(p.q).toFixed(1)}`).join(" ")}"/><circle cx="${X(cur.dt).toFixed(1)}" cy="${Y(cur.q).toFixed(1)}" r="6" fill="var(--gold)" stroke="#000" data-tip="ΔTmin ${cur.dt} °C: ${mw(cur.q)} MW minimum, process streams only"/><text x="${(X(cur.dt) + 10).toFixed(1)}" y="${(Y(cur.q) + 18).toFixed(1)}" font-size="13">process only ${mw(cur.q)}</text></svg>`;
}
