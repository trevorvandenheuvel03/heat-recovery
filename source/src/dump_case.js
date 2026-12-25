// node dump_case.js '{"capacity":100}' > case.json   (inputs and constants for the workbook, plus the app's results for the side check)
global.CapstoneEngine = require("./engine.js"); global.OperateModel = require("./operate.js"); global.CadModel = require("./cad.js");
const S = require("./simple.js"), X = require("./xlexport.js"), OM = global.OperateModel;
const inp = JSON.parse(process.argv[2] || "{}"), m = S.compute(inp);
const data = X.caseData(m, S, OM, { selected: process.argv[3] || "S2", appVersion: process.argv[4] || "", exported: process.argv[5] || "" });
process.stdout.write(JSON.stringify({ data, constants: { BASIS: S.BASIS, ECON: S.ECON, TIER: S.TIER, COST: S.COST, UTIL: S.UTIL, WEIGHTS: S.WEIGHTS, MATCHES: S.MATCHES, BASE_MATCHES: S.BASE_MATCHES, MIN_DUTY: S.MIN_DUTY, OPS: OM.OPS, FOUL: OM.FOUL, SERVICE: OM.SERVICE, SERVICE_NAME: OM.SERVICE_NAME, PRESSURE: OM.PRESSURE, GAS_MARGIN: OM.GAS_MARGIN, TRIP_MODES: OM.TRIP_MODES, PUMP: OM.PUMP,
  COIL: OM.COIL, XD: OM.XD, PROPS: OM.PROPS, TUBE_ID: OM.TUBE_ID, TUBE_K: OM.TUBE_K, PITCH: OM.PITCH, DP_MAX: OM.DP_MAX, V_MAX: OM.V_MAX, GAS_EFF: OM.GAS_EFF, KERN9: OM.KERN9, MECH: CadModel.MECH, PLATE: CadModel.PLATE, PIPE: CadModel.PIPE, FLANGE: CadModel.FLANGE, RATING: CadModel.RATING, RATING_T: CadModel.RATING_T } }));
