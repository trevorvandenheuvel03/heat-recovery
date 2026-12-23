// Writes the AutoCAD drawings of an option.  node cad/make_dxf.js '{"capacity":100}' S2 outdir "27 Nov 2026"
const fs = require("fs"), path = require("path"), src = path.join(__dirname, "..", "src");
global.CapstoneEngine = require(path.join(src, "engine.js")); global.OperateModel = require(path.join(src, "operate.js"));
const SF = require(path.join(src, "simple.js")), CAD = require(path.join(src, "cad.js"));
const [inp = "{}", opt = "S2", out = __dirname, date = ""] = process.argv.slice(2), m = SF.compute(JSON.parse(inp));
fs.mkdirSync(out, { recursive: true });
CAD.drawings(m[opt], opt === "S2" ? m.streams : m.proc, { date }).forEach(d => { fs.writeFileSync(path.join(out, d.name), d.draw().text12(), "latin1"); console.log(d.name, d.title); });
