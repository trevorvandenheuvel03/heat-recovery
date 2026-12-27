// node analysis/option_check.js > analysis/option_check.json
// The design constraints of the interim report checked for every option, with the same model that the app runs.
// report_data.json holds the results and is not changed by this script.
global.CapstoneEngine = require("../src/engine.js");
global.OperateModel = require("../src/operate.js");
const OM = global.OperateModel, SF = require("../src/simple.js");
const m = SF.compute({}), A = OM.analyse(m, SF), S = Object.fromEntries(m.streams.map(s => [s.id, s]));

// smallest temperature difference of the exchangers between process streams (the exhaust is listed on its own)
const ends = (hi, ho, ci, co) => Math.min(hi - co, ho - ci);
const old = list => Math.min(...list.map(x => ends(S[x.hot].ts, x.hotOut, S[x.cold].ts, x.coldOut)));
const network = id => { const n = m[id].n.exchangers.filter(x => x.type === "recovery"), L = m[id].loop;
  return Math.min(...n.filter(x => !x.viaLoop).map(x => ends(x.hotIn, x.hotOut, x.coldIn, x.coldOut)), ...n.filter(x => x.viaLoop).map(x => ends(L.supply, L.ret, x.coldIn, x.coldOut))); };

// fired duty against the plant today at the same load and season; without a new network every duty follows the load
const c5 = S.C5.cp * (S.C5.tt - S.C5.ts), today = (summer, f) => (m.base.qh - (summer ? c5 : 0)) * f;
const range = id => A.range[id] ? A.range[id].cases.map(c => 1 - c.fired / today(c.season === "summer", c.f))
  : [false, true].flatMap(summer => [1, 0.75, 0.5].map(f => 1 - (m[id].qh - (summer ? c5 : 0)) * f / today(summer, f)));
const cut = id => { const r = range(id); return [Math.min(...r), Math.max(...r)].map(x => Math.abs(x) < 1e-9 ? 0 : x); };

const L = m.S2.loop, wall = L.checks.find(c => /wall temperature/.test(c.label)), flux = L.checks.find(c => /heat flux/.test(c.label));
const same = { glycol: S.C4.tt, lean: S.H3.tt, rich: S.C1.tt };
const out = {
  A: { approach: old(m.base.matches), ...same, cut: cut("A"), units: 0, qh: m.A.qh },
  S1: { approach: network("S1"), ...same, cut: cut("S1"), met: A.range.S1.met, units: m.S1.units, qh: m.S1.qh },
  S2: { approach: network("S2"), exhaust: Math.min(L.exhaustIn - L.supply, L.exhaustOut - L.ret), ...same, stack: L.exhaustOut, cut: cut("S2"), met: A.range.S2.met, units: m.S2.units, flux: Math.max(flux.value, A.range.S2.maxFlux), wall: wall.value, qh: m.S2.qh },
  S4: { approach: old(m.S4.base.matches), ...same, cut: cut("S4"), units: m.S4.units, qh: m.S4.qh },
};
console.log(JSON.stringify(out, null, 1));
