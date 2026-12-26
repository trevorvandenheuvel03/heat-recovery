// The results are locked for the interim report (Dec 26, 2026).
// Runs the model again and stops if any value in analysis/report_data.json has moved.   node tests/test_locked_results.js [stored.json]
const { execFileSync } = require("child_process"), fs = require("fs"), path = require("path");
const root = path.join(__dirname, ".."), stored = JSON.parse(fs.readFileSync(process.argv[2] || path.join(root, "analysis", "report_data.json"), "utf8"));
const now = JSON.parse(execFileSync(process.execPath, [path.join(root, "analysis", "report_data.js")], { maxBuffer: 1 << 28 }));

let n = 0; const moved = [];
(function walk(a, b, at) {
  if (typeof a === "number" && typeof b === "number") { n++; if (Math.abs(a - b) > 1e-9 * Math.max(1, Math.abs(a))) moved.push(`${at}: ${a} -> ${b}`); return; }
  if (a && b && typeof a === "object" && typeof b === "object") { for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) if (k !== "version") walk(a[k], b[k], at ? at + "." + k : k); return; }
  if (a !== b) moved.push(`${at}: ${JSON.stringify(a)} -> ${JSON.stringify(b)}`);
})(stored, now, "");

const s = now.options.find(o => o.id === "S2"), f = (x, d) => x.toFixed(d);
console.log(`S2: fired heat ${f(now.base.qh / 1000, 2)} -> ${f(s.qh / 1000, 2)} MW, capital $${f(s.capex / 1e6, 2)}M, NPV $${f(s.npv / 1e6, 2)}M, IRR ${f(s.irr * 100, 0)} %, payback ${f(s.payback, 1)} yr, ${f(s.co2 / 1000, 1)} kt CO2e/yr`);
console.log(`${n} values compared, ${moved.length} moved`);
moved.slice(0, 20).forEach(m => console.log("  " + m));
if (moved.length) { console.log("The results are locked. Undo the change, or ask Trevor before the stored results are replaced."); process.exit(1); }
