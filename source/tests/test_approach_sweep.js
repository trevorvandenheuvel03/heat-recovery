// The approach at both ends of every exchanger over a grid of plants, worked out again from the stream data.  node tests/test_approach_sweep.js
const path = require("path"), src = path.join(__dirname, "..", "src");
global.CapstoneEngine = require(path.join(src, "engine.js")); global.OperateModel = require(path.join(src, "operate.js")); const SF = require(path.join(src, "simple.js"));
const bad = {}; let plants = 0, units = 0, tight = Infinity; const chk = (ok, what, at) => { if (!ok) (bad[what] = bad[what] || []).push(at); };
for (const capacity of [20, 60, 100, 200, 300]) for (const acidGasPct of [0.5, 2, 5, 8]) for (const dTmin of [5, 10, 20, 25]) for (const stackT of [120, 150, 200]) for (const inletHeater of [true, false]) for (const fouling of [true, false]) {
  const inp = { capacity, acidGasPct, dTmin, stackT, inletHeater, fouling }, m = SF.compute(inp), by = new Map(m.streams.map(s => [s.id, s])); plants++;
  for (const id of ["S1", "S2"]) {
    const L = m[id].loop, ends = [];
    for (const x of m[id].n.exchangers.filter(x => x.type === "recovery" && x.duty > 0.5)) {
      const h = by.get(x.hot), c = by.get(x.cold), at = `${JSON.stringify(inp)} ${id} ${x.id}`, boils = !!x.boiling;
      if (x.viaLoop) { ends.push([at + " reboiler", L.supply, L.ret, c.tt, boils ? c.tt : x.coldIn, dTmin]); continue; }
      // outlets again from the duty and the heat capacity flow
      const ho = x.hotIn - x.duty / h.cp, co = boils ? c.tt : x.coldIn + x.duty / c.cp;
      chk(Math.abs(ho - x.hotOut) < 1e-6 && (boils || Math.abs(co - x.coldOut) < 1e-6), "outlet temperature does not match the duty", at);
      ends.push([at, x.hotIn, ho, co, boils ? c.tt : x.coldIn, dTmin + (h.dtc || 0)]);
    }
    if (L) ends.push([`${JSON.stringify(inp)} ${id} WHRU`, L.exhaustIn, L.exhaustOut, L.supply, L.ret, dTmin + (by.get("H6").dtc || 0)]);
    for (const [at, hi, ho, co, ci, need] of ends) {
      units++; tight = Math.min(tight, hi - co - need, ho - ci - need);
      chk(hi - co >= need - 1e-6, "hot end below its approach", at); chk(ho - ci >= need - 1e-6, "cold end below its approach", at);
      // on the shifted scale both ends level or downhill: no heat goes to a hotter interval
      chk(hi - need / 2 >= co + need / 2 - 1e-6 && ho - need / 2 >= ci + need / 2 - 1e-6, "heat to a hotter interval", at);
    }
  }
}
console.log(`${plants} plants, ${units} exchangers, smallest margin over the approach ${tight.toFixed(2)} °C`); Object.entries(bad).forEach(([k, v]) => console.log("FAIL", k, v.length, v.slice(0, 2))); process.exit(Object.keys(bad).length ? 1 : 0);
