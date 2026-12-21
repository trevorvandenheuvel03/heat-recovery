// node dump_case.js '{"capacity":100}' > case.json
global.CapstoneEngine = require("./engine.js"); global.OperateModel = require("./operate.js");
const S = require("./simple.js"), X = require("./xlexport.js");
const inp = JSON.parse(process.argv[2] || "{}"), m = S.compute(inp), sel = process.argv[3] || "S2";
const mc = X.mcRuns(m, sel, global.CapstoneEngine);
const data = X.caseData(m, S, global.OperateModel, { selected: sel, appVersion: process.argv[4] || "1.6.0", exported: process.argv[5] || "", mc, sim: JSON.parse(process.argv[6] || "{}") });
const OM = global.OperateModel;
process.stdout.write(JSON.stringify({ data, constants: { BASIS: S.BASIS, ECON: S.ECON, TIER: S.TIER, COST: S.COST, UTIL: S.UTIL, WEIGHTS: S.WEIGHTS, BASE_MATCHES: S.BASE_MATCHES, OPS: OM.OPS, FOUL: OM.FOUL, SERVICE: OM.SERVICE, SERVICE_NAME: OM.SERVICE_NAME, PRESSURE: OM.PRESSURE, TRIP_MODES: OM.TRIP_MODES, PUMP: OM.PUMP, COIL: OM.COIL, XD: OM.XD }, check: { npv: { S1: m.S1.econ.npv, S2: m.S2.econ.npv, S4: m.S4.econ.npv } } }));
