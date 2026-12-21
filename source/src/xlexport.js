/* ==========================================================================
   EXCEL MODEL EXPORT (CHE 482)
   1. caseData(): every number the Excel model takes from the app, as fixed-size
      sections. The workbook's AppData tab is laid out from these sections, so a
      section always sits on the same rows whatever the case.
   2. patchWorkbook(): writes a new case into the template workbook (JSZip), forces
      a full recalculation when the file is opened, and returns the file bytes.
   ========================================================================== */
(function (root) {
  "use strict";
  const fin = v => typeof v === "number" && Number.isFinite(v);
  const num = v => fin(v) ? v : "";
  const STREAM_IDS = ["H1", "H2", "H3", "H4", "H5", "H6", "C1", "C2", "C3", "C4", "C5"];
  const SIZES = { exergy: 80, coil: 6, base: 4, net: 24, loopUsers: 3, range: 12, bypass: 24, control: 16, rupture: 16, trip: 3, tac: 19, comp: 30, mc: 2000 };

  function pad(rows, n, width) { const out = rows.slice(0, n); while (out.length < n) out.push(Array(width).fill("")); return out; }

  function caseData(m, SF, OM, extra = {}) {
    const inp = m.inp, A = OM ? OM.analyse(m, SF) : null, S = [];
    const kv = (key, title, list) => S.push({ key, title, kind: "kv", cols: ["Item", "Value", "Unit", "Key"], rows: list.map(([k, label, v, unit]) => [label, v, unit || "", k]) });
    const tab = (key, title, cols, rows, n) => S.push({ key, title, kind: "table", cols, rows: pad(rows, n, cols.length), size: n });

    kv("case", "Case inputs (Inputs panel in the app)", [
      ["capacity", "Plant size", inp.capacity, "MMscf/d"], ["acidGasPct", "Acid gas, H2S + CO2", inp.acidGasPct, "%"], ["utilPct", "Utilisation", inp.utilPct, "%"],
      ["inletHeater", "Winter inlet heater (1 = on)", inp.inletHeater ? 1 : 0, "switch"], ["inletPct", "Heating season, share of operating hours", Number.isFinite(Number(inp.inletPct)) ? Number(inp.inletPct) : 58, "%"], ["dTmin", "ΔTmin", inp.dTmin, "°C"], ["gasPrice", "Gas price, AECO", inp.gasPrice, "$/GJ"],
      ["carbonPct", "Carbon value, share of TIER", inp.carbonPct, "%"], ["discountPct", "Discount rate", inp.discountPct, "%"], ["s4CutPct", "S4 steam-ratio cut", inp.s4CutPct, "%"],
      ["stackT", "Exhaust stack limit", m.basis.stackT, "°C"], ["capexFactor", "Capital estimate factor", inp.capexFactor, "x"], ["life", "Project life", m.utilization.length, "yr"],
      ["fouling", "Fouling allowance (1 = on)", inp.fouling === false ? 0 : 1, "switch"], ["oilSupply", "Hot-oil supply temperature", inp.oilSupply, "°C"], ["units", "Volume units (0 = Mscf, 1 = BOE)", inp.units === "boe" ? 1 : 0, "switch"],
      ["recommended", "Recommended option in the app", m.recommended.id, ""], ["selected", "Option selected in the app", extra.selected || m.recommended.id, ""],
      ["appVersion", "App version", extra.appVersion || "", ""], ["exported", "Exported", extra.exported || "", ""],
    ]);
    const sById = new Map(m.streams.map(s => [s.id, s]));
    tab("streams", "Stream table as used by the app", ["ID", "Name", "Type", "Supply, °C", "Target, °C", "CP, kW/K", "h, kW/m²K", "Extra ΔT, °C", "Exhaust (1/0)", "Present (1/0)"],
      STREAM_IDS.map(id => { const s = sById.get(id); return s ? [id, s.name, s.type, s.ts, s.tt, s.cp, s.h, s.dtc || 0, s.soft ? 1 : 0, 1] : [id, "", id[0] === "H" ? "hot" : "cold", 0, 0, 0, 0, 0, 0, 0]; }), STREAM_IDS.length);
    const d = m.derived;
    kv("derived", "Derived plant quantities (app)", [["gasKmolH", "Gas molar flow", d.gasKmolH, "kmol/h"], ["cpGas", "Gas CP", d.cpGas, "kW/K"], ["acidKmolH", "Acid gas", d.acidKmolH, "kmol/h"],
      ["amineM3H", "Amine circulation", d.amineM3H, "m³/h"], ["cpAmine", "Amine CP", d.cpAmine, "kW/K"], ["reboilerKw", "Amine reboiler duty", d.reboilerKw, "kW"], ["condenserKw", "Regenerator condenser", d.condenserKw, "kW"],
      ["tegKgS", "TEG circulation", d.tegKgS, "kg/s"], ["tegReboilerKw", "TEG reboiler duty", d.tegReboilerKw, "kW"], ["compKw", "Compression power", d.compKw, "kW"], ["exhaustKgS", "Turbine exhaust", d.exhaustKgS, "kg/s"]]);
    const baseInst = (h, c) => { const o = m.S1.n.baseDesign || m.S2.n.baseDesign || {}; return Number.isFinite(o[`${h}|${c}`]) ? o[`${h}|${c}`] : ""; };
    tab("base", "Existing exchangers (option A)", ["Hot", "Cold", "Duty, kW", "Area, m²", "Installed area, standard shells, m²"], m.base.matches.filter(x => x.q > 0).map(x => [x.hot, x.cold, x.q, x.area, baseInst(x.hot, x.cold)]), SIZES.base);
    ["S1", "S2"].forEach(id => {
      const o = m[id], served = new Set(o.loop ? o.loop.users.flatMap(r => r.ids) : []);
      tab("net" + id, `Network ${id} as synthesised and designed by the app`, ["ID", "Type", "Hot", "Cold", "Duty, kW", "Hot in, °C", "Hot out, °C", "Cold in, °C", "Cold out, °C", "Area, clean, m²", "U clean, kW/m²K", "Status", "Hot-oil loop (1/0)", "Area, design, m²", "New area, m²",
        "Boiling (1/0)", "Shells in series", "Shells", "Shell ID, in", "Tubes per shell", "F", "Area required, m²", "Area installed, m²", "Shells, new or added", "Cost before factors, $", "Smallest approach, °C"],
        o.n.exchangers.map(x => { const d = x.type === "recovery" && !served.has(x.id) ? x.design : null;
          return [x.id, x.type, x.hot, x.cold, x.duty, num(x.hotIn), num(x.hotOut), num(x.coldIn), num(x.coldOut), x.area, x.u, o.status[x.id] || "", served.has(x.id) ? 1 : 0, num(x.areaDesign), num(x.areaNew),
            x.type === "recovery" ? (x.boiling ? 1 : 0) : "", d ? d.nSeries : "", d ? d.shells : "", d ? d.shellIn : "", d ? d.tubes : "", d ? d.F : "", d ? d.aReq : "", d ? d.aInst : "",
            d ? (x.shellsNew || 0) : "", d ? (x.costNew || 0) : "", x.type === "recovery" ? num(x.minApproach) : ""]; }), SIZES.net);
    });
    const R = [];
    ["A", "S4", "S1", "S2"].forEach(id => {
      const o = m[id], e = o.econ;
      R.push([`${id}.qh`, `${id} fired heat`, o.qh, "kW"], [`${id}.qc`, `${id} air cooling`, o.qc, "kW"], [`${id}.capex`, `${id} capital`, o.capex, "$"], [`${id}.units`, `${id} new units`, o.units, "count"],
        [`${id}.npv`, `${id} NPV`, e.npv, "$"], [`${id}.irr`, `${id} IRR`, num(e.irr), "fraction"], [`${id}.payback`, `${id} payback`, num(e.payback), "yr"], [`${id}.co2`, `${id} CO2e avoided, year 1`, e.co2Year1, "t/yr"],
        [`${id}.savings`, `${id} savings, year 1`, e.savingsYear1, "$/yr"], [`${id}.low`, `${id} NPV at half gas and carbon price`, o.low.npv, "$"], [`${id}.score`, `${id} decision score`, o.score, "1-5"], [`${id}.rank`, `${id} rank`, o.rank, ""]);
    });
    R.push(["S1.capexHx", "S1 exchanger capital", m.S1.capexHx, "$"], ["S2.capexHx", "S2 exchanger capital", m.S2.capexHx, "$"], ["S2.capexLoop", "S2 hot-oil loop capital", m.S2.capexLoop, "$"], ["S2.pumpKw", "S2 hot-oil pump", m.S2.pumpKw, "kW"],
      ["S1.qhMin", "Process pinch: fired heat target", m.targetsProc.qhMin, "kW"], ["S1.qcMin", "Process pinch: cooling target", m.targetsProc.qcMin, "kW"],
      ["S1.pinchHot", "Pinch, hot side", num(m.targetsProc.pinchHot), "°C"], ["S1.pinchCold", "Pinch, cold side", num(m.targetsProc.pinchCold), "°C"],
      ["S2.qhMin", "With exhaust: fired heat target", m.targetsAll.qhMin, "kW"], ["S2.qcMin", "With exhaust: cooling target", m.targetsAll.qcMin, "kW"]);
    const L = m.S2.loop, g = fn => { try { const v = fn(); return v === undefined || v === null || (typeof v === "number" && !Number.isFinite(v)) ? "" : v; } catch (e) { return ""; } };
    R.push(["loop.supply", "Hot-oil supply", g(() => L.supply), "°C"], ["loop.ret", "Hot-oil return", g(() => L.ret), "°C"], ["loop.Q", "Loop duty", g(() => L.Q), "kW"], ["loop.deficit", "Loop duty returned to fired heat", g(() => L.deficit), "kW"],
      ["loop.exhaustOut", "Exhaust leaving the WHRU", g(() => L.exhaustOut), "°C"], ["loop.aW", "WHRU area, design", g(() => L.aW), "m²"], ["loop.aWclean", "WHRU area, clean", g(() => L.aWclean), "m²"], ["loop.m3h", "Oil circulation", g(() => L.m3h), "m³/h"],
      ["loop.pumpKw", "Oil pump power", g(() => L.pumpKw), "kW"], ["loop.whru", "WHRU installed cost", g(() => L.costs.whru), "$"], ["loop.users", "Loop exchangers installed cost", g(() => L.costs.users.reduce((a, b) => a + b, 0)), "$"],
      ["loop.pump", "Oil pump installed cost", g(() => L.costs.pump), "$"], ["loop.allowance", "Loop allowance", g(() => L.costs.allowance), "$"], ["loop.total", "Loop cost before factors", g(() => L.total), "$"],
      ["loop.filmT", "WHRU oil film temperature", g(() => L.filmT), "°C"], ["loop.maxSupply", "Highest supply within the heat-flux limit", g(() => L.maxSupply), "°C"], ["loop.ok", "Loop design checks pass (1/0)", L ? (L.ok ? 1 : 0) : "", "switch"]);
    const mcx = extra.mc && !extra.mc.none ? extra.mc : null;
    R.push(["mc.id", "Monte Carlo option", g(() => mcx.id), ""], ["mc.p10", "Monte Carlo P10", g(() => mcx.p10), "$"], ["mc.p50", "Monte Carlo P50", g(() => mcx.p50), "$"], ["mc.p90", "Monte Carlo P90", g(() => mcx.p90), "$"], ["mc.loss", "Chance of a loss", g(() => mcx.loss), "fraction"]);
    const t = A && A.trip.pilot;
    R.push(["trip.Qdem", "Amine reboiler demand", g(() => t.Qdem), "kW"], ["trip.loopQ", "Reboiler duty from the loop", g(() => t.loopQ), "kW"], ["trip.compQ", "Reboiler duty from compressor heat", g(() => t.compQ), "kW"],
      ["trip.firedQ", "Reboiler duty fired at design", g(() => t.firedQ), "kW"], ["trip.otherQ", "Other reboiler duty that survives a trip", g(() => t.otherQ), "kW"], ["trip.UA", "Reboiler UA at design", g(() => t.UA), "kW/K"],
      ["trip.C", "Loop heat capacity (oil and metal)", g(() => t.inventoryKjK), "kJ/K"], ["trip.tau", "Loop time constant", g(() => t.tau), "s"]);
    R.push(["tac.best", "ΔTmin with the lowest total annualised cost", g(() => A.tac.best.dt), "°C"], ["tac.crf", "Capital recovery factor", g(() => A.tac.crf), "1/yr"], ["tac.heatPrice", "Levelised fired-heat price", g(() => A.tac.heatPrice), "$/GJ"]);
    ["S1", "S2"].forEach(id => { const r = A && A.range[id]; R.push([`${id}.rangeMet`, `${id} meets duty in all 12 cases (1/0)`, r ? (r.met ? 1 : 0) : "", "switch"], [`${id}.divert`, `${id} largest WHRU diversion`, g(() => r.divert), "fraction"], [`${id}.coolerSummer`, `${id} air cooling, summer`, g(() => r.coolerSummer), "kW"]); });
    R.push(["base.qh", "Today: fired heat", m.base.qh, "kW"], ["base.qc", "Today: air cooling", m.base.qc, "kW"]);
    const cl = m.S2.coil;
    R.push(["coil.G", "WHRU coil gas mass velocity", g(() => cl.G), "kg/m²s"], ["coil.ho", "WHRU gas-side h", g(() => cl.ho), "W/m²K"], ["coil.etaF", "WHRU fin efficiency", g(() => cl.etaF), "fraction"],
      ["coil.uO", "WHRU U on finned surface", g(() => cl.uO), "W/m²K"], ["coil.aReq", "WHRU finned surface needed", g(() => cl.aReq), "m²"], ["coil.nT", "Tubes per row", g(() => cl.nT), "count"],
      ["coil.L", "Tube length", g(() => cl.L), "m"], ["coil.rows", "Tube rows", g(() => cl.rows), "count"], ["coil.area", "Finned surface installed", g(() => cl.area), "m²"],
      ["coil.dpCoil", "Coil gas-side pressure drop", g(() => cl.dpCoil), "kPa"], ["coil.dp", "Gas-side pressure drop, coil plus ducts", g(() => cl.dp), "kPa"]);
    { const day = inp.capacity * 1000, yr = day * 365 * m.utilization[0];
      ["S4", "S1", "S2"].forEach(id => { const o = m[id]; R.push([`U.${id}.sav`, `${id} savings, year 1, per Mscf`, o.econ.savingsYear1 / yr, "$/Mscf"], [`U.${id}.capex`, `${id} capital per flowing Mscf/d`, o.capex / day, "$/(Mscf/d)"], [`U.${id}.co2`, `${id} CO2e avoided per Mscf`, o.econ.co2Year1 * 1000 / yr, "kg/Mscf"]); }); }
    const XS = OM ? ["A", "S4", "S1", "S2"].map(id => OM.exergy(m, id)) : [];
    XS.forEach(x => R.push([`X.${x.id}.fuel`, `${x.id} fuel exergy burned`, x.fuel, "kW"], [`X.${x.id}.elec`, `${x.id} electricity (fans, pump)`, x.elec, "kW"], [`X.${x.id}.hotIn`, `${x.id} exergy released by process hot streams`, x.hotIn, "kW"],
      [`X.${x.id}.exhIn`, `${x.id} exergy of the turbine exhaust`, x.exhIn, "kW"], [`X.${x.id}.out`, `${x.id} exergy taken up by the process`, x.out, "kW"], [`X.${x.id}.lost`, `${x.id} exergy lost`, x.lost, "kW"], [`X.${x.id}.psi`, `${x.id} second-law efficiency`, x.psi, "fraction"]));
    kv("results", "App results used for the reconciliation checks", R);
    tab("exergy", "Exergy by unit, every option (app)", ["Option", "Place", "Unit", "Kind", "Heat or power, kW", "Hot in, °C", "Hot out, °C", "Cold in, °C", "Cold out, °C", "CP, kW/K", "Exergy lost, kW"],
      XS.flatMap(x => x.rows.map(r => [x.id, r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9]])), SIZES.exergy);
    tab("loopUsers", "Hot-oil loop exchangers (app)", ["ID", "Cold stream", "Duty, kW", "Cold in, °C", "Cold out, °C", "U clean, kW/m²K", "U design, kW/m²K", "LMTD, °C", "Area, design, m²", "Area, clean, m²", "Peak flux, kW/m²", "Wall, °C", "Shells", "Shell ID, in", "Tubes per shell", "Area installed, m²", "Cost before factors, $"],
      L ? L.users.map((r, i) => [r.id, r.cold, r.duty, r.coldIn, r.coldOut, r.u, r.uf, r.lm, r.area, r.areaClean, r.flux, r.wall,
        r.design ? r.design.shells : "", r.design ? r.design.shellIn : "", r.design ? r.design.tubes : "", r.design ? r.design.aInst : "", L.costs.users[i]]) : [], SIZES.loopUsers);
    if (A) {
      ["S1", "S2"].forEach(id => {
        const r = A.range[id];
        tab("range" + id, `Operating range ${id} (app rating)`, ["Season", "Throughput", "Condition", "Fired heat, kW", "Air cooling, kW", "Largest bypass", "WHRU diversion", "Peak flux, kW/m²", "Duty met (1/0)"],
          r ? r.cases.map(c => [c.season, c.f, c.clean ? "Clean" : "Fouled", c.fired, c.cooler, c.maxBypass, c.loop ? c.loop.whru.divert : "", c.loop ? c.loop.maxFlux : "", c.met ? 1 : 0]) : [], SIZES.range);
        tab("bypass" + id, `Bypass needed per exchanger ${id} (worst case)`, ["Unit", "Largest bypass"], r ? Object.entries(r.bypass).map(([k, v]) => [k, v]) : [], SIZES.bypass);
        const c = A.control[id];
        tab("control" + id, `Control structure ${id}`, ["Controlled variable", "Handle", "Type", "Bypass size", "Reason"], c ? c.rows.map(x => [x.cv, x.mv, x.kind, num(x.size), x.why]) : [], SIZES.control);
        tab("rupture" + id, `Tube-rupture screen ${id} (API 521 10/13 rule)`, ["Unit", "High-pressure side", "Low-pressure side", "HP design, kPag", "LP design, kPag", "Ratio", "Credible (1/0)", "LP design needed, kPag", "Note"],
          (A.rupture[id] || []).map(x => [x.unit, x.hpSide, x.lpSide, x.hp, x.lp, x.ratio, x.credible ? 1 : 0, x.need, x.note || ""]), SIZES.rupture);
      });
      tab("trip", "Turbine trip, three backup modes (app)", ["Mode", "Label", "Delay, s", "Ramp, %/min", "Standby, kW", "Lowest duty", "Below 95 %, s", "Back to 99 %, s", "Under-stripped, m³", "Under-stripped, min", "Standby cost, $/yr"],
        Object.values(A.trip).filter(Boolean).map(t => [t.mode, t.label, t.delay, t.ramp * 100, t.standbyKw, t.minPct, t.below95, num(t.recover), t.underM3, num(t.underMin), t.standbyCost]), SIZES.trip);
      tab("tac", "Total annualised cost vs ΔTmin (process streams)", ["ΔTmin, °C", "Fired heat, kW", "Cooling, kW", "Area, m²", "Units", "Capital, $", "Annualised capital, $/yr", "Energy, $/yr", "Total, $/yr"],
        A.tac.pts.map(p => [p.dt, p.qh, p.qc, p.area, p.units, p.capital, p.annCap, p.energy, p.tac]), SIZES.tac);
    }
    const curve = pts => { const rows = pts.slice(0, SIZES.comp).map(p => [p.x, p.y]); while (rows.length < SIZES.comp) rows.push(rows.length ? rows[rows.length - 1].slice() : [0, 0]); return rows; };
    tab("compHot", "Hot composite curve (process streams)", ["Heat, kW", "T, °C"], curve(m.composite.hot), SIZES.comp);
    tab("compCold", "Cold composite curve, shifted by the cooling target", ["Heat, kW", "T, °C"], curve(m.composite.cold), SIZES.comp);
    const sim = extra.sim || {};
    tab("sim", "Simulator cross-check (duties entered in the app)", ["ID", "App duty, kW", "Simulator duty, kW"],
      STREAM_IDS.map(id => { const s = sById.get(id); return [id, s ? s.cp * Math.abs(s.ts - s.tt) : 0, fin(sim[id]) ? sim[id] : ""]; }), STREAM_IDS.length);
    const mcRows = extra.mc && !extra.mc.none && extra.mc.runs ? extra.mc.runs.map((r, i) => [i + 1, r.gas, r.carbon, r.capex, r.util, r.npv]) : [];
    return { sections: S, mc: pad(mcRows, SIZES.mc, 6), sizes: SIZES };
  }

  /* ------------------------------------------------------------------ Monte Carlo runs (same draws as the app) */
  function rng(seed) { let a = seed >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const tri = (r, a, c, b) => { const u = r(), f = (c - a) / (b - a); return u < f ? a + Math.sqrt(u * (b - a) * (c - a)) : b - Math.sqrt((1 - u) * (b - a) * (b - c)); };
  function mcSpec(m) { const u = m.inp.utilPct / 100; return [["gas", 0.6, 1, 1.6], ["carbon", 0.2, 0.8, 1], ["capex", 0.7, 1, 1.5], ["util", Math.max(0.4, u - 0.15), u, Math.min(1, u + 0.05)]]; }
  function mcRuns(m, id, E, n = SIZES.mc) {
    const o = m[id]; if (!o || id === "A") return { none: true };
    const r = rng(482), spec = mcSpec(m), life = m.utilization.length, base = { deltaQh: o.dQh ?? m.base.qh - o.qh, deltaQc: o.dQc ?? m.base.qc - o.qc, econ: m.econIn, extraPowerKw: o.pumpKw || 0 };
    const runs = [];
    for (let i = 0; i < n; i++) {
      const v = {}; spec.forEach(([k, lo, ml, hi]) => { v[k] = tri(r, lo, ml, hi); });
      v.npv = E.optionEconomics({ ...base, capex: o.capex * v.capex, utilization: Array(life).fill(v.util), priceFactor: v.gas, carbonFactor: v.carbon }).npv;
      runs.push(v);
    }
    const s = runs.map(x => x.npv).sort((a, b) => a - b), q = p => s[Math.min(s.length - 1, Math.max(0, Math.round(p * (s.length - 1))))];
    return { id, runs, s, p10: q(0.1), p50: q(0.5), p90: q(0.9), mean: s.reduce((a, b) => a + b, 0) / s.length, loss: s.filter(x => x < 0).length / s.length };
  }

  /* ------------------------------------------------------------------ writing into the template */
  const xmlEsc = s => String(s).replace(/[<>&"]/g, c => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;" }[c]));
  function colName(n) { let s = ""; while (n > 0) { const r = (n - 1) % 26; s = String.fromCharCode(65 + r) + s; n = Math.floor((n - 1) / 26); } return s; }
  // Cell values for one sheet: { "C7": 12.5, "D7": "text" }
  function cellsFor(data, map) {
    const app = {}, mc = {};
    data.sections.forEach(sec => {
      const at = map.sections[sec.key]; if (!at) return;
      sec.rows.forEach((row, i) => {
        if (sec.kind === "kv") app[colName(at.col + 1) + (at.row + i)] = row[1];
        else row.forEach((v, j) => { app[colName(at.col + j) + (at.row + i)] = v; });
      });
    });
    data.mc.forEach((row, i) => row.forEach((v, j) => { mc[colName(map.mc.col + j) + (map.mc.row + i)] = v; }));
    return { app, mc };
  }
  function patchSheet(xml, cells) {
    let hit = 0;
    const out = xml.replace(/<c r="([A-Z]+[0-9]+)"([^>]*?)(\/>|>([\s\S]*?)<\/c>)/g, (all, ref, attrs) => {
      if (!(ref in cells)) return all;
      hit++;
      const v = cells[ref], s = (attrs.match(/ s="\d+"/) || [""])[0];
      if (typeof v === "number" && Number.isFinite(v)) return `<c r="${ref}"${s}><v>${v}</v></c>`;
      if (v === "" || v === null || v === undefined) return `<c r="${ref}"${s}/>`;
      return `<c r="${ref}"${s} t="inlineStr"><is><t xml:space="preserve">${xmlEsc(v)}</t></is></c>`;
    });
    return { xml: out, hit };
  }
  // Formula cells keep their old cached result until Excel recalculates; drop it so no viewer shows a stale number.
  const dropCached = xml => xml.replace(/(<c [^>]*?)( t="(?:n|str|b|e)")?>(<f[^>]*?(?:\/>|>[\s\S]*?<\/f>))<v>[\s\S]*?<\/v><\/c>/g, "$1>$3</c>");
  async function patchWorkbook(JSZip, bytes, map, data) {
    const zip = await JSZip.loadAsync(bytes), cells = cellsFor(data, map);
    const parts = [[map.appSheet, cells.app], [map.mcSheet, cells.mc]];
    for (const [path, c] of parts) { const f = zip.file(path); if (!f) throw new Error("Template is missing " + path); zip.file(path, patchSheet(await f.async("string"), c).xml); }
    for (const path of Object.keys(zip.files).filter(p => /^xl\/worksheets\/sheet\d+\.xml$/.test(p))) zip.file(path, dropCached(await zip.file(path).async("string")));
    const wbPath = "xl/workbook.xml", wb = await zip.file(wbPath).async("string");
    zip.file(wbPath, /<calcPr\b/.test(wb) ? wb.replace(/<calcPr\b([^>]*?)\s*\/>/, (a, at) => `<calcPr${at.replace(/\s*fullCalcOnLoad="[^"]*"/, "")} fullCalcOnLoad="1"/>`) : wb.replace("</workbook>", '<calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>'));
    zip.remove("xl/calcChain.xml");
    const ct = await zip.file("[Content_Types].xml").async("string");
    zip.file("[Content_Types].xml", ct.replace(/<Override PartName="\/xl\/calcChain\.xml"[^>]*\/>/, ""));
    const rels = await zip.file("xl/_rels/workbook.xml.rels").async("string");
    zip.file("xl/_rels/workbook.xml.rels", rels.replace(/<Relationship [^>]*Target="\/?(?:xl\/)?calcChain\.xml"[^>]*\/>/, ""));
    return zip.generateAsync({ type: "uint8array", compression: "DEFLATE", mimeType: map.mime });
  }

  const api = { caseData, mcRuns, mcSpec, cellsFor, patchSheet, patchWorkbook, dropCached, colName, SIZES, STREAM_IDS };
  if (typeof module === "object" && module.exports) module.exports = api;
  root.XLExport = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
