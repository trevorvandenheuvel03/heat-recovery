// Writes the S2 design case the CAD set is drawn from.  node dump_basis.js '{}' > basis.json
const path = require("path"), src = path.join(__dirname, "..", "..", "src");
global.CapstoneEngine = require(path.join(src, "engine.js")); const OM = global.OperateModel = require(path.join(src, "operate.js"));
const SF = require(path.join(src, "simple.js")), CAD = global.CadModel = require(path.join(src, "cad.js"));
const m = SF.compute(JSON.parse(process.argv[2] || "{}")), o = m.S2, L = o.loop, an = OM.analyse(m, SF), dr = CAD.drawings(o, m.streams, { date: "" });
const iv = OM.matchTable(o.n, m.streams).map(p => ({ unit: p.unit, hot: p.hot, cold: p.cold, oil: p.oil, q: p.q, why: p.why, note: p.note, hotInts: p.hotInts, coldInts: p.coldInts }));
const strip = q => { const { field, coil, loop, design, ...M } = q.mech; return { ...M, field: field ? field.pts.map(p => [p[0], p[1]]) : null, otl: field ? field.otl : null, design: design ? { ...design, rate: design.rate } : null }; };
const units = o.n.exchangers.filter(x => x.duty >= 1).map(x => ({ id: x.id, type: x.type, hot: x.hot, cold: x.cold, duty: x.duty, hi: x.hotIn, ho: x.hotOut, ci: x.coldIn, co: x.coldOut, viaLoop: !!x.viaLoop, status: x.statusD || "", shells: x.design ? x.design.shells : 0, shellIn: x.design ? x.design.shellIn : 0, tubes: x.design ? x.design.tubes : 0, area: x.design ? x.design.aInst : 0, lm: x.design ? x.design.lm : 0, ud: x.design ? x.design.ud : 0 }));
const { table, basis, ...coil } = o.coil;
process.stdout.write(JSON.stringify({ inp: m.inp, derived: m.derived, streams: m.streams, units, pairs: iv, intervals: o.n.targets.intervals.map(v => ({ hi: v.hi, lo: v.lo })), loop: { Q: L.Q, exhaustIn: L.exhaustIn, exhaustOut: L.exhaustOut, supply: L.supply, ret: L.ret, mOil: L.mOil, vOil: L.vOil, m3h: L.m3h, pumpKw: L.pumpKw, filmT: L.filmT, costs: L.costs, checks: L.checks },
  coil, coilBasis: OM.COIL, mech: Object.fromEntries(dr.map(q => [q.id, strip(q)])), control: an.control.S2.rows, range: { divert: an.range.S2.divert, bypass: an.range.S2.bypass }, rupture: an.rupture.S2, pressure: OM.PRESSURE, ops: OM.OPS, props: OM.PROPS, foul: OM.FOUL,
  econ: { capex: o.capex, npv: o.econ.npv, irr: o.econ.irr, payback: o.econ.payback } }));
