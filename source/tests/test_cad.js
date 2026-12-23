// Mechanical sizing and drawings over many plants.  node tests/test_cad.js [folder for sample DXF files]
const fs = require("fs"), path = require("path"), src = path.join(__dirname, "..", "src");
global.CapstoneEngine = require(path.join(src, "engine.js")); const OM = global.OperateModel = require(path.join(src, "operate.js"));
const SF = require(path.join(src, "simple.js")), CAD = require(path.join(src, "cad.js"));
let seed = 482; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647, U = (a, b) => a + rnd() * (b - a), bad = {}, out = process.argv[2]; let n = 0;
const chk = (ok, what, at) => { if (!ok) (bad[what] = bad[what] || []).push(at); };
if (out) fs.mkdirSync(out, { recursive: true });
for (let i = 0; i < 400; i++) {
  const inp = i ? { capacity: Math.round(U(20, 300)), acidGasPct: +U(0.5, 8).toFixed(1), dTmin: Math.round(U(5, 25)), inletPct: Math.round(U(0, 100)), fouling: rnd() > 0.2 } : {}, m = SF.compute(inp);
  for (const opt of ["S1", "S2"]) CAD.drawings(m[opt], opt === "S2" ? m.streams : m.proc, { date: "1 Jan 2027" }).forEach(d => {
    const M = d.mech, at = JSON.stringify(inp) + opt + d.id; n++; const D = d.draw(), t = D.text12(), s = D.svg();
    chk(!/NaN|Infinity|undefined/.test(t + s), "NaN or undefined in the file", at); chk(/^[\x00-\x7f]*$/.test(t), "non-ASCII character", at);
    if (d.id !== "WHRU") {
      const S = OM.OPS && CAD.MECH; chk(M.field.otl <= M.ID - 12, "tube bundle does not fit the shell", at + ` ${M.ID / 25.4} ${M.field.otl.toFixed(0)}`);
      const need = p => p / 1000 * (M.ID / 2 + S.CA) / (S.S - 0.6 * p / 1000) + S.CA; chk(M.shell.t >= need(M.pS) - 1e-6 && M.channel.t >= need(M.pT) - 1e-6 && M.shell.t >= M.tMin, "shell or channel too thin", at);
      chk(M.pS >= M.pT * 10 / 13 - 1e-6 && M.pT >= M.pS * 10 / 13 - 1e-6, "10/13 rule", at); chk(M.noz.every(z => z.rv2 <= z.limit * 1.001), "nozzle over its limit", at + M.noz.filter(z => z.rv2 > z.limit * 1.001).map(z => z.tag + z.nps)); chk(M.noz.every(z => z.od < M.OD * 0.75), "nozzle too big for the shell", at + " " + (M.ID / 25.4) + ":" + M.noz.map(z => z.nps));
      chk(M.spacing <= S.unsupported, "tube span too long", at + M.spacing); chk(Math.abs(M.endGap * 2 + (M.nB - 1) * M.spacing + 2 * M.sheet.t - M.L) < 1e-6 && M.endGap > 0, "baffles do not add up to the tube length", at);
      const q = (h, c) => h.svc && OM.PROPS[h.svc] ? h.m * M.parallel * OM.PROPS[h.svc].cp * Math.abs(h.tin - h.tout) : null, e = q(M.hot); chk(e === null || Math.abs(e - M.duty) < 1, "flow does not carry the duty", at + e);
    } else { chk(M.hi >= OM.OPS.oilH * 1000, "oil film coefficient below the design value", at + M.hi); chk(M.wall >= M.tReq && M.v < 4 && M.dp < 300, "coil tube wall, velocity or pressure drop", at + ` ${M.v.toFixed(2)} ${M.dp.toFixed(0)}`); }
    if (out && (i < 4 || i % 100 === 0)) fs.writeFileSync(path.join(out, `${i}-${opt}-${d.name}`), t, "latin1");
  });
}
console.log(n, "drawings"); Object.entries(bad).forEach(([k, v]) => console.log("FAIL", k, v.length, v.slice(0, 3))); process.exit(Object.keys(bad).length ? 1 : 0);
