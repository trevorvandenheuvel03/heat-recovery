// The drawings as SVG sheets, for printing to PDF.  node cad/make_pdf.js outdir "23 Dec 2026"
const fs = require("fs"), path = require("path"), src = path.join(__dirname, "..", "src");
global.CapstoneEngine = require(path.join(src, "engine.js")); global.OperateModel = require(path.join(src, "operate.js"));
const SF = require(path.join(src, "simple.js")), CAD = require(path.join(src, "cad.js")), m = SF.compute({}), out = process.argv[2] || ".";
const svg = CAD.drawings(m.S2, m.streams, { date: process.argv[3] || "" }).map(d => d.draw().svg());
fs.writeFileSync(path.join(out, "drawings.html"), `<!doctype html><meta charset="utf-8"><style>@page{size:841mm 594mm;margin:0}body{margin:0}svg{display:block;width:841mm;height:593.5mm;page-break-after:always}</style>${svg.join("")}`);
