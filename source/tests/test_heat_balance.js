// Exhaust, loop, fired-heat and exergy balances over a grid of plants.  node tests/test_heat_balance.js
const path = require("path"), src = path.join(__dirname, "..", "src");
global.CapstoneEngine = require(path.join(src, "engine.js")); const OM = global.OperateModel = require(path.join(src, "operate.js")), SF = require(path.join(src, "simple.js"));
const bad = {}; let n = 0, coils = 0; const chk = (ok, what, at) => { if (!ok) (bad[what] = bad[what] || []).push(at); };
for (const capacity of [20, 60, 100, 200, 300]) for (const acidGasPct of [0.5, 2, 5, 8]) for (const dTmin of [5, 10, 20, 25]) for (const stackT of [120, 150, 200]) for (const inletHeater of [true, false]) {
  const at = JSON.stringify({ capacity, acidGasPct, dTmin, stackT, inletHeater }), m = SF.compute({ capacity, acidGasPct, dTmin, stackT, inletHeater }), o = m.S2, L = o.loop, h6 = m.streams.find(s => s.id === "H6"); n++;
  for (const id of ["S1", "S2"]) { const f = m[id].n.exchangers.filter(x => x.type === "heater").reduce((a, x) => a + x.duty, 0); chk(Math.abs(f - m[id].qh) < 0.01, "fired heat is not the sum of the heaters", at + id); }
  for (const id of ["A", "S4", "S1", "S2"]) chk(Math.abs(OM.exergy(m, id).residual) < 0.001, "exergy balance does not close", at + id + " " + OM.exergy(m, id).residual.toFixed(3));
  if (!L) continue;
  const direct = o.n.exchangers.filter(x => x.type === "recovery" && x.hot === "H6" && !x.viaLoop).reduce((a, x) => a + x.duty, 0), out = h6.ts - (direct + L.Q) / h6.cp; if (direct > 1) coils++;
  chk(Math.abs(L.exhaustIn - (h6.ts - direct / h6.cp)) < 1e-6, "the WHRU does not start where the direct coil ends", at); chk(Math.abs(L.exhaustOut - out) < 1e-6, "exhaust outlet does not match the heat taken", at);
  chk(out - L.ret >= dTmin + 20 - 1e-6, "WHRU cold end under its approach", at); chk(out >= stackT - 1e-6, "exhaust below the stack floor", at);
  chk(L.deficit < 0.01, "network heat the loop cannot deliver", at);
}
console.log(`${n} plants, ${coils} with a direct exhaust coil`); Object.entries(bad).forEach(([k, v]) => console.log("FAIL", k, v.length, v.slice(0, 2))); process.exit(Object.keys(bad).length ? 1 : 0);
