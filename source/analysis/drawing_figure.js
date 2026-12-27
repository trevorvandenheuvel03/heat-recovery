// Elevation of E-01 with larger text for the report.  node analysis/drawing_figure.js out.svg
global.CapstoneEngine = require("../src/engine.js"); global.OperateModel = require("../src/operate.js");
const SF = require("../src/simple.js"), CAD = require("../src/cad.js"), m = SF.compute({}), d = CAD.drawings(m.S2, m.streams, { date: "", tf: 2 }).find(x => x.id === "E-01"), D = d.draw(), S = D.S;
const svg = D.svg().replace(/viewBox="[^"]*"/, `viewBox="${22 * S} ${33 * S} ${532 * S} ${179 * S}"`).replace("<svg ", '<svg width="2128" height="716" ');
require("fs").writeFileSync(process.argv[2], svg);
