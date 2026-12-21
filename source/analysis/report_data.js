// node analysis/report_data.js > analysis/report_data.json
// Every number quoted in the interim report, taken from the same model the app runs.
global.CapstoneEngine = require("../src/engine.js");
global.OperateModel = require("../src/operate.js");
const E = global.CapstoneEngine, OM = global.OperateModel, SF = require("../src/simple.js"), X = require("../src/xlexport.js");

const m = SF.compute({});
const m100 = SF.compute({ inletPct: 100 });
const o = m.S2, n = o.n, L = o.loop, A = OM.analyse(m, SF);
const by = new Map(m.streams.map(s => [s.id, s]));
const r1 = (v, d = 1) => (Number.isFinite(v) ? +v.toFixed(d) : v);

const streams = m.streams.map(s => ({ id: s.id, name: s.name, type: s.type, ts: s.ts, tt: s.tt, cp: s.cp, duty: s.cp * Math.abs(s.ts - s.tt), h: s.h,
  rf: OM.foulR(s.id), p: OM.PRESSURE[s.id], soft: !!s.soft, extra: s.dtc || 0 }));

const pt = t => ({ qhMin: t.qhMin, qcMin: t.qcMin, pinchShifted: t.pinchShifted, pinchHot: t.pinchHot, pinchCold: t.pinchCold, bounds: t.bounds,
  intervals: t.intervals.map(iv => ({ k: iv.k, hi: iv.hi, lo: iv.lo, hot: iv.hot, cold: iv.cold, cpHot: iv.cpHot, cpCold: iv.cpCold, netCp: iv.netCp, dH: iv.deltaH, cIn: iv.feasibleIn, cOut: iv.feasibleOut })) });

// interval allocations from the synthesis step, then what became of each pair
const allocs = n.allocations.filter(a => a.cold !== "CU" && a.hot !== "HU").map(a => ({ ...a }));
const pairs = {};
allocs.forEach(a => { const k = `${a.hot}>${a.cold}`; (pairs[k] = pairs[k] || { hot: a.hot, cold: a.cold, q: 0, cells: [] }).q += a.q; pairs[k].cells.push([a.hotInterval, a.coldInterval, a.q]); });
const relaxed = (n.relaxedUnits || []).map(u => ({ hot: u.hot, cold: u.cold, q: u.duty }));
const moved = (n.moved || []).map(x => ({ hot: x.hot, cold: x.cold, q: x.duty }));
const trimmed = (n.trimmed || []).map(x => ({ hot: x.hot, cold: x.cold, from: x.from, to: x.to }));

const unit = (x, st) => { const d = x.design || {}; return {
  id: x.id, hot: x.hot, cold: x.cold, duty: x.duty, hi: x.hotIn, ho: x.hotOut, ci: x.coldIn, co: x.coldOut, boiling: !!x.boiling, viaLoop: !!x.viaLoop,
  d1: d.d1, d2: d.d2, req: x.approachReq, ok: x.approachOk, status: st[x.id] || x.statusD,
  u: d.u, rf: d.rf, ud: d.ud, lm: d.lm, F: d.F, nSeries: d.nSeries, aReq: d.aReq, shells: d.shells, shellIn: d.shellIn, tubes: d.tubes, aInst: d.aInst, excess: d.excess,
  fP: d.fP, fBM: d.fBM, pHot: OM.PRESSURE[x.hot], pCold: OM.PRESSURE[x.cold], cost: x.viaLoop ? d.cost : (x.costNew || 0) }; };
const units = id => m[id].n.exchangers.filter(x => x.type === "recovery").map(x => unit(x, m[id].status));
const utils = id => m[id].n.exchangers.filter(x => x.type !== "recovery" && x.duty >= 1).map(x => ({ id: x.id, type: x.type, stream: x.type === "heater" ? x.cold : x.hot, duty: x.duty,
  tin: x.type === "heater" ? x.coldIn : x.hotIn, tout: x.type === "heater" ? x.coldOut : x.hotOut }));

const opt = (mm, id) => { const p = mm[id]; return { id, qh: p.qh, qc: p.qc, capex: p.capex, capexHx: p.capexHx, capexLoop: p.capexLoop, units: p.units, npv: p.econ.npv, irr: p.econ.irr, payback: p.econ.payback,
  co2: p.econ.co2Year1, sav1: p.econ.savingsYear1, score: p.score, rank: p.rank, low: p.low.npv, noCarbon: p.noCarbon.npv, cap2: p.capex2NoCarbon.npv, dQh: p.dQh, dQc: p.dQc, q5: p.q5rec }; };
const options = mm => ["A", "S4", "S1", "S2"].map(id => opt(mm, id));
const ann = o.econ.annual ? o.econ.annual[0] : null;
const mc = X.mcRuns(m, "S2", E);

const rg = A.range.S2, ctrl = A.control.S2;
const exergy = ["A", "S4", "S1", "S2"].map(id => { const x = OM.exergy(m, id); return { id, fuel: x.fuel, out: x.out, lost: x.lost, psi: x.psi, parts: x.parts, tStack: x.tStack }; });

const WHY_CASES = [["Kick-off", {}], ["Small sour plant", { capacity: 40, acidGasPct: 6, utilPct: 85 }], ["Large lean plant", { capacity: 250, acidGasPct: 0.5, utilPct: 95 }], ["No winter heater", { inletHeater: false }],
  ["Gas $1.50/GJ", { gasPrice: 1.5 }], ["Gas $3.50/GJ", { gasPrice: 3.5 }], ["Gas $5.00/GJ", { gasPrice: 5 }], ["Carbon at 50 %", { carbonPct: 50 }], ["Carbon at 150 %", { carbonPct: 150 }],
  ["No carbon value", { carbonPct: 0 }], ["Capital +50 %", { capexFactor: 1.5 }], ["Gas $1.50 and carbon 50 %", { gasPrice: 1.5, carbonPct: 50 }]];
const robust = WHY_CASES.map(([lab, ch]) => { const mm = SF.compute(ch); const top = ["S4", "S1", "S2"].reduce((a, k) => mm[k].econ.npv > mm[a].econ.npv ? k : a, "S2");
  return { lab, top, s2: mm.S2.econ.npv, s4: mm.S4.econ.npv, s1: mm.S1.econ.npv, rec: mm.recommended.id }; });
const out = { robust,
  version: "1.11.0", base: { qh: m.base.qh, qc: m.base.qc, recovered: m.base.recovered }, inp: m.inp, inletPct: m.inp.inletPct,
  streams, procTargets: pt(m.targetsProc), allTargets: pt(m.targetsAll), s2Targets: pt(n.targets),
  synthesis: { pairs: Object.values(pairs), relaxed, moved, trimmed, minRecoveryDuty: n.minRecoveryDuty },
  s2: { units: units("S2"), utils: utils("S2"), vented: (n.vented || []).reduce((a, v) => a + v.q, 0), qh: o.qh, qhNetwork: o.qhNetwork, qc: o.qc },
  s1: { units: units("S1"), utils: utils("S1"), trimmed: (m.S1.n.trimmed || []).map(x => ({ hot: x.hot, cold: x.cold, from: x.from, to: x.to })), qh: m.S1.qh, qc: m.S1.qc },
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
  exergy,
};
process.stdout.write(JSON.stringify(out, (k, v) => (typeof v === "number" ? +v.toPrecision(10) : v), 1));
