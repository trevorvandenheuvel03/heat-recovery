// Economics for the rigorous design cases, using the model's own loop, coil and cash-flow functions.
global.CapstoneEngine = require("../src/engine.js"); const OM = require("../src/operate.js"); global.OperateModel = OM;
const SF = require("../src/simple.js"); const E = global.CapstoneEngine; const fs = require("fs");
const R = JSON.parse(fs.readFileSync(__dirname + "/hen_design.json"));
const m = SF.compute({}), S2 = m.S2, base = m.base;
const run = (lab, qh, capex, pumpKw) => { const d = { deltaQh: base.qh - qh, deltaQc: base.qc - S2.qc, utilization: m.utilization, econ: m.econIn, extraPowerKw: pumpKw };
  const e = E.optionEconomics({ ...d, capex }), lo = E.optionEconomics({ ...d, capex, priceFactor: 0.5, carbonFactor: 0.5 }), nc = E.optionEconomics({ ...d, capex, carbonFactor: 0 });
  return { lab, qh, capex, pumpKw, npv: e.npv, irr: e.irr, payback: e.payback, co2: e.co2Year1, low: lo.npv, noCarbon: nc.npv }; };
const F = 1.3 * 1.2, by = Object.fromEntries(R.units.map(u => [u.id, u]));
// Case B: E-04 removed, its 332 kW carried by the oil loop (E-01 5,841 kW); everything else as designed.
const ex = S2.n.exchangers.map(x => ({ ...x })); const e04 = ex.find(x => x.id === "E-04"), e01 = ex.find(x => x.id === "E-01");
e01.duty += e04.duty; ex.splice(ex.indexOf(e04), 1);
const loopB = OM.hotOilLoop({ exchangers: ex, streams: m.streams, dTmin: 10, supply: 165, cost: SF.COST, fouling: true });
const coilB = OM.whruCoil(loopB, m.derived);
// Rigorous E-01 for case B: kettle, isothermal 121 C, same U as the case-A design
const uD = by["E-01"].uDesign, lm = (44 - 14) / Math.log(44 / 14), aReqB = loopB.Q / (uD * lm), aTube = R.aTube;
const KERN2 = [[31, 728], [33, 830], [35, 938], [37, 1044], [39, 1176]];
let pick = null; for (const [d, n] of KERN2) if (2 * n * aTube >= aReqB) { pick = [d, n]; break; }
const aInstB = 2 * pick[1] * aTube, lg = Math.log10(aInstB / 2), c = SF.COST;
const fP = by["E-01"].fP, cpB = Math.pow(10, c.k1 + c.k2 * lg + c.k3 * lg * lg) * (1.63 + 1.66 * fP) * c.cepciNow / c.cepciBase * c.fx * 2;
const loopEquipB = loopB.costs.whru + cpB + loopB.costs.pump;
const itemsB = { "E-03 (new)": by["E-03"].costInstalled, "WHRU": loopB.costs.whru * F, "E-01 oil reboiler": cpB * F, "P-01 pump": loopB.costs.pump * F,
  "Loop piping, tank, oil, controls (25 %)": 0.25 * loopEquipB * F, "E-02 (existing, no change)": 0, "E-05 (existing, no change)": 0 };
const capexB = Object.values(itemsB).reduce((a, b) => a + b, 0);
const cases = [
  run("Model today (v1.10.1)", S2.qh, S2.capex, S2.pumpKw),
  run("A: rigorous, E-04 capped at 221 kW", R.qhRig, R.capexRig, S2.pumpKw),
  run("B: rigorous, E-04 removed, oil loop carries the reboiler", S2.qh, capexB, loopB.pumpKw),
];
const out = { cases, itemsA: R.capexItems, itemsB, loopB: { Q: loopB.Q, exhaustOut: loopB.exhaustOut, aW: loopB.aW, m3h: loopB.m3h, pumpKw: loopB.pumpKw, users: loopB.users.map(u => ({ id: u.id, duty: u.duty, flux: u.flux })) },
  coilB: coilB && { rows: coilB.rows, nT: coilB.nT, L: coilB.L, area: coilB.area, aReq: coilB.aReq, dp: coilB.dp, inH2O: coilB.inH2O }, e01B: { aReq: aReqB, shellIn: pick[0], tubes: pick[1], aInst: aInstB, costInstalled: cpB * F } };
fs.writeFileSync(__dirname + "/econ_cases.json", JSON.stringify(out, null, 1));
cases.forEach(k => console.log(k.lab.padEnd(58), "fired", (k.qh / 1000).toFixed(3), "MW  capex", (k.capex / 1e6).toFixed(3), "  NPV", (k.npv / 1e6).toFixed(3), "  IRR", (k.irr * 100).toFixed(1), "%  payback", k.payback.toFixed(2), "  CO2", Math.round(k.co2), "  half prices", (k.low / 1e6).toFixed(2), "  no carbon", (k.noCarbon / 1e6).toFixed(2)));
console.log("B items:", Object.fromEntries(Object.entries(itemsB).map(([k, v]) => [k, Math.round(v)])));
console.log("B loop:", JSON.stringify(out.loopB), "coil:", JSON.stringify(out.coilB), "E-01:", JSON.stringify(out.e01B));
