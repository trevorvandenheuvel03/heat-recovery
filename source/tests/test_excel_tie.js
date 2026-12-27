// The app against the calculated cells of the Excel model on nine plants (src/assets/excel_tie.json, read by excel/tie_values.py).
// node tests/test_excel_tie.js
const path = require("path"), src = f => require(path.join(__dirname, "..", "src", f));
global.CapstoneEngine = src("engine.js"); const OM = global.OperateModel = src("operate.js"), SF = src("simple.js"), CAD = global.CadModel = src("cad.js"), PM = src("piping.js"), T = src("tieout.js"), LAY = require("../cad/system/layout.json"), TIE = src("assets/excel_tie.json");
let n = 0, bad = 0, worst = 0; const miss = new Map();
TIE.cases.forEach(([capacity, acidGasPct], c) => {
  const m = SF.compute({ capacity, acidGasPct }), rows = T.compare(TIE, c, T.values(m, OM, SF, CAD, PM, LAY)), b = rows.filter(r => !r.ok);
  n += rows.length; bad += b.length; rows.forEach(r => { if (r.ok) worst = Math.max(worst, r.d || 0); }); b.forEach(r => { const k = r.key; if (!miss.has(k)) miss.set(k, []); miss.get(k).push(`${capacity}: Excel ${r.x} app ${r.y} (${r.ref})`); });
  console.log(`${b.length ? "FAIL" : "PASS"}  ${capacity} MMscf/d, ${acidGasPct} % acid gas: ${rows.length} values, ${b.length} different`);
});
[...miss].slice(0, 60).forEach(([k, v]) => console.log("  ", k, "|", v.slice(0, 3).join(" | ")));
console.log(`${n} values compared, ${bad} different, largest difference ${(worst * 100).toExponential(1)} %`); process.exit(bad ? 1 : 0);
