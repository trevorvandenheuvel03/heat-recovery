// node analysis/report_data.js > analysis/report_data.json
// Every number quoted in the interim report, taken from the same model the app runs.
global.CapstoneEngine = require("../src/engine.js");
global.OperateModel = require("../src/operate.js");
const E = global.CapstoneEngine, OM = global.OperateModel, SF = require("../src/simple.js"), CAD = require("../src/cad.js");

const m = SF.compute({});
const m100 = SF.compute({ inletPct: 100 });
const o = m.S2, n = o.n, L = o.loop, A = OM.analyse(m, SF);
const by = new Map(m.streams.map(s => [s.id, s]));
const r1 = (v, d = 1) => (Number.isFinite(v) ? +v.toFixed(d) : v);

const streams = m.streams.map(s => ({ id: s.id, name: s.name, type: s.type, ts: s.ts, tt: s.tt, cp: s.cp, duty: s.cp * Math.abs(s.ts - s.tt), h: s.h,
  rf: OM.foulR(s.id), p: OM.PRESSURE[s.id], soft: !!s.soft, extra: s.dtc || 0 }));

const pt = t => ({ qhMin: t.qhMin, qcMin: t.qcMin, pinchShifted: t.pinchShifted, pinchHot: t.pinchHot, pinchCold: t.pinchCold, bounds: t.bounds,
  intervals: t.intervals.map(iv => ({ k: iv.k, hi: iv.hi, lo: iv.lo, hot: iv.hot, cold: iv.cold, cpHot: iv.cpHot, cpCold: iv.cpCold, netCp: iv.netCp, dH: iv.deltaH, cIn: iv.feasibleIn, cOut: iv.feasibleOut })) });

// the stream pairs each option is built from, with the intervals they work in and what sets each duty
const pairsOf = (net, ss) => OM.matchTable(net, ss).map(p => ({ hot: p.hot, cold: p.cold, oil: p.oil, most: p.most, q: p.q, unit: p.unit, why: p.why, note: p.note, hotInts: p.hotInts, coldInts: p.coldInts, lowest: p.lowest }));

const unit = (x, st) => { const d = x.design || {}; return {
  id: x.id, hot: x.hot, cold: x.cold, duty: x.duty, hi: x.hotIn, ho: x.hotOut, ci: x.coldIn, co: x.coldOut, boiling: !!x.boiling, viaLoop: !!x.viaLoop,
  d1: d.d1, d2: d.d2, req: x.approachReq, ok: x.approachOk, status: st[x.id] || x.statusD,
  u: d.u, rf: d.rf, ud: d.ud, lm: d.lm, F: d.F, nSeries: d.nSeries, aReq: d.aReq, shells: d.shells, shellIn: d.shellIn, tubes: d.tubes, aInst: d.aInst, excess: d.excess,
  fP: d.fP, fBM: d.fBM, oil: x.viaLoop ? { tin: L.supply, tout: L.ret } : null, pHot: x.viaLoop ? OM.PRESSURE.OIL : OM.PRESSURE[x.hot], pCold: OM.PRESSURE[x.cold], cost: x.viaLoop ? d.cost : (x.costNew || 0),
  tubeFluid: d.rate ? d.rate.tubeFluid : "", t: d.rate ? d.rate.t : null, s: d.rate ? d.rate.s : null, uRated: d.rate ? d.rate.uRated : null, aRated: d.rate ? d.rate.aRated : null }; };
const units = id => m[id].n.exchangers.filter(x => x.type === "recovery").map(x => unit(x, m[id].status));
const utils = id => m[id].n.exchangers.filter(x => x.type !== "recovery" && x.duty >= 1).map(x => ({ id: x.id, type: x.type, stream: x.type === "heater" ? x.cold : x.hot, duty: x.duty,
  tin: x.type === "heater" ? x.coldIn : x.hotIn, tout: x.type === "heater" ? x.coldOut : x.hotOut }));

const opt = (mm, id) => { const p = mm[id]; return { id, qh: p.qh, qc: p.qc, capex: p.capex, capexHx: p.capexHx, capexLoop: p.capexLoop, units: p.units, npv: p.econ.npv, irr: p.econ.irr, payback: p.econ.payback,
  co2: p.econ.co2Year1, sav1: p.econ.savingsYear1, score: p.score, rank: p.rank, low: p.low.npv, noCarbon: p.noCarbon.npv, cap2: p.capex2NoCarbon.npv, dQh: p.dQh, dQc: p.dQc, q5: p.q5rec }; };
const options = mm => ["A", "S4", "S1", "S2"].map(id => opt(mm, id));
const ann = o.econ.annual ? o.econ.annual[0] : null;
// 2,000 Monte Carlo runs with the ranges of the application
const mc = (() => {
  let a = 482; const r = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const tri = (lo, ml, hi) => { const u = r(), f = (ml - lo) / (hi - lo); return u < f ? lo + Math.sqrt(u * (hi - lo) * (ml - lo)) : hi - Math.sqrt((1 - u) * (hi - lo) * (hi - ml)); };
  const life = m.utilization.length, base = { deltaQh: o.dQh, deltaQc: o.dQc, econ: m.econIn, extraPowerKw: (o.pumpKw || 0) + (o.dpKw || 0) }, runs = [];
  for (let i = 0; i < 2000; i++) { const gas = tri(0.6, 1, 1.6), carbon = tri(0.2, 0.8, 1), capex = tri(0.7, 1, 1.5), util = tri(0.75, 0.9, 0.95); runs.push({ npv: E.optionEconomics({ ...base, capex: o.capex * capex, utilization: Array(life).fill(util), priceFactor: gas, carbonFactor: carbon }).npv }); }
  const v = runs.map(x => x.npv).sort((x, y) => x - y), q = p => v[Math.round(p * (v.length - 1))]; return { runs, p10: q(.1), p50: q(.5), p90: q(.9), mean: v.reduce((x, y) => x + y, 0) / v.length, loss: v.filter(x => x < 0).length / v.length };
})();
const cad = CAD.drawings(o, m.streams).map(d => ({ id: d.id, no: d.name.replace(".dxf", ""), title: d.title, ...(d.id === "WHRU" ? { passes: d.mech.passes, circuits: d.mech.circuits, v: d.mech.v, dp: d.mech.dp, hi: d.mech.hi, kg: d.mech.kg, hdr: d.mech.hdr.nps, oilM3: d.mech.oilM3 }
  : { type: d.mech.type, ID: d.mech.ID, pS: d.mech.pS, pT: d.mech.pT, tD: d.mech.tD, shell: d.mech.shell, channel: d.mech.channel, tMin: d.mech.tMin, sheet: { calc: d.mech.sheet.calc, t: d.mech.sheet.t }, nB: d.mech.nB, spacing: d.mech.spacing, len: d.mech.len, dry: d.mech.dry, full: d.mech.full, bundle: d.mech.bundle, noz: d.mech.noz.map(n => ({ tag: n.tag, nps: n.nps, cls: n.cls, rv2: n.rv2, limit: n.limit })) }) }));

const rg = A.range.S2, ctrl = A.control.S2;
const exergy = ["A", "S4", "S1", "S2"].map(id => { const x = OM.exergy(m, id); return { id, fuel: x.fuel, out: x.out, lost: x.lost, psi: x.psi, parts: x.parts, tStack: x.tStack }; });

const WHY_CASES = [["Kick-off", {}], ["Small sour plant", { capacity: 40, acidGasPct: 6, utilPct: 85 }], ["Large lean plant", { capacity: 250, acidGasPct: 0.5, utilPct: 95 }], ["No winter heater", { inletHeater: false }],
  ["Gas $1.50/GJ", { gasPrice: 1.5 }], ["Gas $3.50/GJ", { gasPrice: 3.5 }], ["Gas $5.00/GJ", { gasPrice: 5 }], ["Carbon at 50 %", { carbonPct: 50 }], ["Carbon at 150 %", { carbonPct: 150 }],
  ["No carbon value", { carbonPct: 0 }], ["Capital +50 %", { capexFactor: 1.5 }], ["Gas $1.50 and carbon 50 %", { gasPrice: 1.5, carbonPct: 50 }]];
const robust = WHY_CASES.map(([lab, ch]) => { const mm = SF.compute(ch); const top = ["S4", "S1", "S2"].reduce((a, k) => mm[k].econ.npv > mm[a].econ.npv ? k : a, "S2");
  return { lab, top, s2: mm.S2.econ.npv, s4: mm.S4.econ.npv, s1: mm.S1.econ.npv, rec: mm.recommended.id }; });
// ---------------------------------------------------------------- numbers behind the charts of the report
const opts4 = ["A", "S4", "S1", "S2"], sum = a => a.reduce((x, y) => x + y, 0), W = SF.WEIGHTS;
const need = sum(m.streams.filter(s => s.type === "cold").map(s => s.cp * Math.abs(s.ts - s.tt)));
const rec = (id, f) => sum(m[id].n.exchangers.filter(x => x.type === "recovery" && f(x)).map(x => x.duty));
const old = m.base.recovered, mix = {                                             // how the heating demand of today's plant is met, kW
  A: { fired: m.base.qh, old, fresh: 0, exhaust: 0, avoided: 0 },
  S4: { fired: m.S4.qh, old, fresh: 0, exhaust: 0, avoided: need - old - m.S4.qh },
  S1: { fired: m.S1.qh, old, fresh: rec("S1", () => true) - old, exhaust: 0, avoided: 0 },
  S2: { fired: o.qh, old, fresh: rec("S2", x => !x.viaLoop) - old, exhaust: rec("S2", x => x.viaLoop), avoided: 0 } };
Object.values(mix).forEach(v => { if (Math.abs(sum(Object.values(v)) - need) > 1) throw new Error("heat demand does not add up"); });
const scores = m.matrix.map(r => ({ id: r.option.id, total: r.total, parts: Object.fromEntries(Object.keys(W).map(k => [k, r.scores[k] * W[k] / 100])) }));
const disc = (fl, r) => { let c = 0; return fl.map((v, t) => (c += v / Math.pow(1 + r, t))); };
const cash = Object.fromEntries(["S4", "S1", "S2"].map(id => [id, { plain: disc(m[id].econ.flows, 0), disc: disc(m[id].econ.flows, m.econIn.discountRate) }]));
const e = o.econ, npvParts = { fuel: e.pvFuel, carbon: e.pvCarbon, power: e.pvPower, om: e.pvOm, tax: e.pvTax, capital: -o.capex, npv: e.npv };
if (Math.abs(sum(Object.values(npvParts)) - 2 * e.npv) > 1) throw new Error("NPV parts do not add up");
const npvAt = ch => SF.compute(ch).S2.econ.npv, D0 = m.inp;
const tornado = [["Realized carbon value", { carbonPct: 20 }, { carbonPct: 100 }, "20 %", "100 %"], ["Gas price", { gasPrice: D0.gasPrice * 0.6 }, { gasPrice: D0.gasPrice * 1.6 }, "$1.64/GJ", "$4.37/GJ"],
  ["Discount rate", { discountPct: 12 }, { discountPct: 8 }, "12 %", "8 %"], ["Capital cost", { capexFactor: 1.5 }, { capexFactor: 0.7 }, "+50 %", "−30 %"],
  ["Utilization", { utilPct: 75 }, { utilPct: 95 }, "75 %", "95 %"], ["Project life", { life: 15 }, { life: 25 }, "15 years", "25 years"]]
  .map(([lab, lo, hi, a, b]) => ({ lab, lo: npvAt(lo), hi: npvAt(hi), loLab: a, hiLab: b }));
const carbonLines = [1.5, D0.gasPrice, 4.5].map(g => ({ gas: g, npv: [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100].map(c => [c, npvAt({ gasPrice: g, carbonPct: c })]) }));
const sizes = [20, 40, 60, 80, 100, 125, 150, 175, 200, 225, 250].map(c => { const x = SF.compute({ capacity: c }); return { size: c, S2: x.S2.econ.npv, S4: x.S4.econ.npv, S1: x.S1.econ.npv, capex: x.S2.capex, cut: 1 - x.S2.qh / x.base.qh }; });
const hxNew = sum(n.exchangers.filter(x => x.type === "recovery" && !x.viaLoop).map(x => x.costNew || 0)), equip = hxNew + L.costs.whru + sum(L.costs.users) + L.costs.pump + L.costs.allowance;
const capital = { whru: L.costs.whru, reboiler: sum(L.costs.users), pump: L.costs.pump, allowance: L.costs.allowance, e03: hxNew, install: equip * 0.3, contingency: equip * 1.3 * 0.2, total: o.capex };
if (Math.abs(sum(Object.values(capital)) - 2 * o.capex) > 1) throw new Error("capital parts do not add up");
// operating cost of the heating and cooling system in the first year, plant today against the plant with S2
const q5 = o.q5rec, off = 1 - m.inp.inletPct / 100, y1 = e.annual[0], EC = m.econIn;
const yearCost = (qh, qc, kw, om) => { const gj = qh / EC.heaterEfficiency * EC.hours * 0.0036 * y1.u; return { mw: qh / 1000, gj, co2: gj * EC.emissionFactor, fuel: gj * y1.gasPrice, carbon: gj * EC.emissionFactor * y1.carbon, power: (qc * EC.fanFactor + kw) * EC.hours / 1000 * y1.u * EC.powerPrice, om }; };
const opex = { today: yearCost(m.base.qh - off * q5, m.base.qc, 0, 0), s2: yearCost(o.qh, m.base.qc - o.dQc, (o.pumpKw || 0) + (o.dpKw || 0), y1.om) };
{ const t = v => v.fuel + v.carbon + v.power + v.om, saved = y1.fuelSaving + y1.carbonSaving + y1.powerSaving - y1.om; if (Math.abs(t(opex.today) - t(opex.s2) - saved) > 1) throw new Error("operating costs do not match the cash flow"); }
// thermal resistances behind each design coefficient, m2.K/kW
const oilH = 1 / (1 / U0("E-01").u - 1 / by.get("C2").h), resist = [["E-01", oilH, OM.foulR("OIL"), OM.foulR("C2"), by.get("C2").h, U0("E-01").ud], ...["E-02", "E-03", "E-04"].map(id => { const x = U0(id); return [id, by.get(x.hot).h, OM.foulR(x.hot), OM.foulR(x.cold), by.get(x.cold).h, x.ud]; }),
  ["WHRU", 1 / (1 / L.uW - 1 / oilH), OM.foulR("H6"), OM.foulR("OIL"), oilH, L.uWf]].map(([id, hh, rh, rc, hc, ud]) => { const r = { id, hot: 1 / hh, foulHot: rh, foulCold: rc, cold: 1 / hc, ud }; if (Math.abs((r.hot + r.foulHot + r.foulCold + r.cold) * ud - 1) > 2e-3) throw new Error("resistances of " + id); return r; });
function U0(id) { return units("S2").find(x => x.id === id); }
const flux = [140, 145, 150, 155, 160, 165, 170, 175, 180, 185, 190, 195, 200].map(t => [t, L.users[0].u * (t - 121)]);
const bypassCases = rg.cases.filter(c => c.season === "winter").map(c => ({ f: c.f, clean: c.clean, ...Object.fromEntries(c.rows.map(r => [r.id, Math.max(0, r.bypass)])), "E-01": Math.max(0, c.loop.users[0].bypass), damper: Math.max(0, c.loop.whru.divert), flux: c.loop.maxFlux, fired: c.fired }));
// S2 on a plant that already runs with the steam trim of S4: same method, 15 % less reboiler steam, S4 capital added.
// The plant generator is wrapped for this one run so that the network, the loop and the coil are all sized again.
const combo = (() => {
  const gen = E.generateGasPlantStreams, cut = 1 - m.inp.s4CutPct / 100;
  E.generateGasPlantStreams = b => gen({ ...b, steamRatio: b.steamRatio * cut });
  let t; try { t = SF.compute({}); } finally { E.generateGasPlantStreams = gen; }
  if (Math.abs(t.base.qh - m.S4.qh) > 1e-6) throw new Error("the trimmed plant is not the plant of S4");
  const x = t.S2, winter = m.inp.inletPct / 100, dQh = m.base.qh - x.qh - (1 - winter) * x.q5rec, dQc = m.base.qc - x.qc - (1 - winter) * x.q5rec, capex = x.capex + m.S4.capex;
  const d = { deltaQh: dQh, deltaQc: dQc, capex, utilization: m.utilization, econ: m.econIn, extraPowerKw: (x.pumpKw || 0) + (x.dpKw || 0) }, ec = E.optionEconomics(d);
  return { qh: x.qh, qc: x.qc, capex, npv: ec.npv, irr: ec.irr, payback: ec.payback, co2: ec.co2Year1, low: E.optionEconomics({ ...d, priceFactor: 0.5, carbonFactor: 0.5 }).npv, noCarbon: E.optionEconomics({ ...d, carbonFactor: 0 }).npv,
    Q: x.loop.Q, m3h: x.loop.m3h, exhaustOut: x.loop.exhaustOut, coilArea: x.coil.area, coilRows: x.coil.rows, ok: x.loop.ok && x.n.exchangers.every(u => u.type !== "recovery" || u.approachOk !== false) };
})();
// energy targets of three published problems, calculated with the same function as the plant
const published = [...E.VERIFICATION_CASES.map(c => ({ id: c.id, units: c.units, dTmin: c.dTmin, streams: c.streams, expected: c.expected })),
  { id: "tc3", units: "kW", dTmin: 20, streams: [["1", "hot", 150, 60, 2], ["2", "hot", 90, 60, 8], ["3", "cold", 20, 125, 2.5], ["4", "cold", 25, 100, 3]].map(([id, type, ts, tt, cp]) => ({ id, name: id, type, ts, tt, cp, h: 1 })), expected: { qhMin: 107.5, qcMin: 40, pinchHot: 90, pinchCold: 70 } }]
  .map(c => { const t = E.problemTable(c.streams, c.dTmin), got = { qhMin: t.qhMin, qcMin: t.qcMin, pinchHot: t.pinchHot, pinchCold: t.pinchCold };
    return { id: c.id, units: c.units, dTmin: c.dTmin, expected: c.expected, got, pass: Object.keys(got).every(k => Math.abs(got[k] - c.expected[k]) <= 1e-6 * Math.max(1, Math.abs(c.expected[k]))) }; });
if (!published.every(c => c.pass)) throw new Error("a published target is not reproduced");
const charts = { need, mix, scores, weights: W, cash, npvParts, tornado, carbonLines, sizes, capital, opex, resist, flux, bypassCases };

const out = { robust, combo, published,
  version: require("../desktop/package.json").version, base: { qh: m.base.qh, qc: m.base.qc, recovered: m.base.recovered }, inp: m.inp, inletPct: m.inp.inletPct,
  streams, procTargets: pt(m.targetsProc), allTargets: pt(m.targetsAll), s2Targets: pt(n.targets),
  pairs: pairsOf(n, m.streams), pairsS1: pairsOf(m.S1.n, m.proc), minDuty: SF.MIN_DUTY, limits: { dp: OM.DP_MAX, v: OM.V_MAX }, dpKw: o.dpKw, cad,
  s2: { units: units("S2"), utils: utils("S2"), vented: (n.vented || []).reduce((a, v) => a + v.q, 0), qh: o.qh, qhNetwork: o.qhNetwork, qc: o.qc },
  s1: { units: units("S1"), utils: utils("S1"), qh: m.S1.qh, qc: m.S1.qc },
  loop: { supply: L.supply, ret: L.ret, Q: L.Q, Qnet: L.Qnet, deficit: L.deficit, exhaustIn: L.exhaustIn, exhaustOut: L.exhaustOut, dW1: L.dW1, dW2: L.dW2, lmW: L.lmW, uW: L.uW, uWf: L.uWf, aW: L.aW,
    filmT: L.filmT, mOil: L.mOil, m3h: L.m3h, pumpKw: L.pumpKw, costs: { whru: L.costs.whru, users: L.costs.users, pump: L.costs.pump, allowance: L.costs.allowance }, equip: L.equip, total: L.total, ok: L.ok,
    checks: L.checks.map(c => ({ label: c.label, pass: c.pass, value: c.value, unit: c.unit })),
    users: L.users.map(r => ({ id: r.id, cold: r.cold, duty: r.duty, coldIn: r.coldIn, coldOut: r.coldOut, u: r.u, uf: r.uf, rf: r.rf, lm: r.lm, d1: r.design.d1, d2: r.design.d2, aReq: r.design.aReq,
      shells: r.design.shells, shellIn: r.design.shellIn, tubes: r.design.tubes, aInst: r.design.aInst, excess: r.design.excess, fP: r.design.fP, fBM: r.design.fBM, cost: r.design.cost, flux: r.flux, wall: r.wall })) },
  coil: o.coil ? { G: o.coil.G, ho: o.coil.ho, etaF: o.coil.etaF, uO: o.coil.uO, aReq: o.coil.aReq, nT: o.coil.nT, L: o.coil.L, rows: o.coil.rows, area: o.coil.area, dp: o.coil.dp, dpTotal: o.coil.dpTotal,
    face: o.coil.face, table: (o.coil.table || []).map(t => ({ G: t.G, rows: t.rows, area: t.area, dp: t.dp, dpTotal: t.dpTotal })) } : null,
  options: options(m), options100: options(m100),
  year1: ann ? { fuel: ann.fuelSaving, carbon: ann.carbonSaving, power: ann.powerSaving } : null,
  mc: { p10: mc.p10, p50: mc.p50, p90: mc.p90, loss: mc.loss, mean: mc.mean, n: mc.runs.length },
  range: rg ? { fired: [Math.min(...rg.cases.map(c => c.fired)), Math.max(...rg.cases.map(c => c.fired))], met: rg.cases.every(c => c.met), n: rg.cases.length,
    bypass: Object.entries(rg.bypass), divert: Math.max(...rg.cases.map(c => (c.loop ? c.loop.whru.divert : 0) || 0)), flux: Math.max(...rg.cases.map(c => (c.loop ? c.loop.maxFlux : 0) || 0)),
    cases: rg.cases.map(c => ({ season: c.season, f: c.f, clean: c.clean, fired: c.fired, cooler: c.cooler, bypass: c.maxBypass, met: c.met })) } : null,
  control: ctrl ? { n: ctrl.rows.length, rows: ctrl.rows.map(x => ({ cv: x.cv, mv: x.mv, kind: x.kind })) } : null,
  rupture: (A.rupture.S2 || []).map(x => ({ unit: x.unit, hp: x.hp, lp: x.lp, hpSide: x.hpSide, lpSide: x.lpSide, credible: x.credible, need: x.need, note: x.note })),
  trip: Object.values(A.trip).filter(Boolean).map(t => ({ mode: t.mode, label: t.label, minPct: t.minPct, underM3: t.underM3, underMin: t.underMin, standbyCost: t.standbyCost,
    series: t.series.map(p => [p.t, p.pct]) })),
  mcNpv: mc.runs.map(r => r.npv), composite: { hot: m.composite.hot, cold: m.composite.cold },
  tac: A.tac ? { best: A.tac.best, pts: A.tac.pts.map(p => ({ dt: p.dt, tac: p.tac, area: p.area, units: p.units })) } : null,
  exergy, charts,
};
process.stdout.write(JSON.stringify(out, (k, v) => (typeof v === "number" ? +v.toPrecision(10) : v), 1));
