// Writes the workbook the app would export for nine plants, and the app's own mechanical sizing of every exchanger.
// node tests/compare_plants.js outdir     (used by compare_plants.py)
const fs = require("fs"), path = require("path"), R = path.join(__dirname, ".."), src = f => require(path.join(R, "src", f)), out = process.argv[2];
global.CapstoneEngine = src("engine.js"); const OM = global.OperateModel = src("operate.js"), SF = src("simple.js"), CAD = global.CadModel = src("cad.js"), XE = src("xlexport.js"), JSZip = require(path.join(R, "vendor", "jszip.min.js"));
const book = path.join(R, "excel", "out", "Heat-Recovery-Model.xlsm"), map = JSON.parse(fs.readFileSync(book + ".map.json")), bytes = fs.readFileSync(book), res = {};
const PLANTS = [[100, 2], [20, 2], [40, 6], [60, 2], [80, 3], [150, 1], [200, 2], [250, 0.5], [300, 2]];
(async () => {
  for (const [capacity, acidGasPct] of PLANTS) {
    const m = SF.compute({ capacity, acidGasPct }), rows = {};
    m.S2.n.exchangers.filter(x => x.type === "recovery").forEach(x => { const k = CAD.mechanical(x, m.streams, m.S2.loop); if (!k) return;
      rows[x.id] = { ID: k.ID, tubes: k.tubes, pT: k.pT, pS: k.pS, tD: k.tD, shell: k.shell.t, channel: k.channel.t, head: k.headT.t, cover: k.coverT.t, sheet: k.sheet.t, baffles: k.nB, spacing: k.spacing, gap: k.endGap, baffleT: k.bT, channelL: k.chL, coverID: k.covID, otl: k.field.otl,
        ...Object.fromEntries(k.noz.flatMap(n => [[n.tag + " Flow", n.m], [n.tag + " Density", n.rho], [n.tag + " Nominal pipe size", n.nps], [n.tag + " Velocity", n.v]])) }; });
    const d = XE.caseData(m, SF, OM, { appVersion: "test", exported: "" }), f = path.join(out, `p${capacity}.xlsm`);
    fs.writeFileSync(f, Buffer.from(await XE.patchWorkbook(JSZip, bytes, map, d)));
    res[capacity] = { file: f, npv: m.S2.econ.npv, rows };
  }
  fs.writeFileSync(path.join(out, "app.json"), JSON.stringify(res));
})();
