/* ==========================================================================
   MECHANICAL SIZING AND CAD DRAWINGS (CHE 482)
   1. mechanical() turns the thermal design of a shell-and-tube exchanger into
      metal: design conditions, shell, head and tubesheet thickness, nozzles,
      flange class, baffles, tie rods and weight.
   2. exchangerDrawing() and coilDrawing() draw it full size in millimetres on an A1
      sheet. text12() gives an AutoCAD DXF file (R12, opens in every AutoCAD
      version, real dimension objects); svg() gives the preview in the app.
   Preliminary sizing for a general arrangement: flange design, nozzle
   reinforcement, external pressure and vibration are left to the fabricator.
   ========================================================================== */
(function (root) {
  "use strict";
  const engineOM = () => root.OperateModel || (typeof require === "function" ? require("./operate.js") : null);
  const fin = v => typeof v === "number" && Number.isFinite(v), sum = a => a.reduce((t, v) => t + v, 0);

  /* ---------------------------------------------------------------- design basis */
  const MECH = {
    S: 138,            // MPa, SA-516 Gr. 70N up to 260 °C, ASME II-D Table 1A (20 ksi)
    E: 1.0,            // joint efficiency, full radiography (sour service)
    CA: 3.2,           // mm, corrosion allowance, TEMA class R (1/8 in.)
    dTdesign: 28,      // °C added to the hottest operating temperature (50 °F)
    mdmt: -45,         // °C, minimum design metal temperature, northern Alberta and BC winter
    rho: 7850,         // kg/m3 steel
    rupture: 10 / 13,  // low-pressure side at least 10/13 of the high-pressure side (API 521)
    tubeWall: 2.11,    // mm, 14 BWG
    rv2Liquid: 2230,   // kg/m.s2, single-phase liquids, no impingement plate needed (TEMA RCB-4.61)
    rv2Boiling: 744,   // kg/m.s2, liquid at its boiling point (TEMA RCB-4.61)
    rv2Gas: 5950,      // kg/m.s2, entrance limit with an impingement plate (TEMA RCB-4.62)
    rv2Return: 2230,   // kg/m.s2, vapour-liquid return, kept low so the thermosyphon circulates
    vapFrac: 0.2,      // vapour leaving a thermosyphon reboiler, mass fraction (design choice)
    latent: 2200,      // kJ/kg, water at about 120 °C
    unsupported: 1524, // mm, longest unsupported span for 3/4 in. steel tubes (TEMA R-4.52)
  };
  const PLATE = [6.4, 7.9, 9.5, 11.1, 12.7, 14.3, 15.9, 19.1, 22.2, 25.4, 28.6, 31.8, 34.9, 38.1, 44.5, 50.8, 57.2, 63.5, 69.9, 76.2];   // mm, standard plate
  // NPS, outside diameter, standard wall, extra-heavy (Sch. 80) wall, mm (ASME B36.10M)
  const PIPE = [[2, 60.3, 3.91, 5.54], [3, 88.9, 5.49, 7.62], [4, 114.3, 6.02, 8.56], [6, 168.3, 7.11, 10.97], [8, 219.1, 8.18, 12.7], [10, 273.0, 9.27, 15.09], [12, 323.8, 9.53, 17.48],
    [14, 355.6, 9.53, 19.05], [16, 406.4, 9.53, 21.44], [18, 457, 9.53, 23.83], [20, 508, 9.53, 26.19], [24, 609.6, 9.53, 30.96]];
  // Weld-neck flange outside diameter and thickness, mm, by class and NPS (ASME B16.5)
  const FLANGE = {
    150: { 2: [152.4, 19.1], 3: [190.5, 23.9], 4: [228.6, 23.9], 6: [279.4, 25.4], 8: [342.9, 28.4], 10: [406.4, 30.2], 12: [482.6, 31.8], 14: [533.4, 35.1], 16: [596.9, 36.6], 18: [635, 39.6], 20: [698.5, 42.9], 24: [812.8, 47.8] },
    300: { 2: [165.1, 22.4], 3: [209.6, 28.4], 4: [254, 31.8], 6: [317.5, 36.6], 8: [381, 41.1], 10: [444.5, 47.8], 12: [520.7, 50.8], 14: [584.2, 53.8], 16: [647.7, 57.2], 18: [711.2, 60.5], 20: [774.7, 63.5], 24: [914.4, 69.9] },
    600: { 2: [165.1, 25.4], 3: [209.6, 31.8], 4: [273.1, 38.1], 6: [355.6, 47.8], 8: [419.1, 55.6], 10: [508, 63.5], 12: [558.8, 66.5], 14: [603.3, 69.9], 16: [685.8, 76.2], 18: [743, 82.6], 20: [812.8, 88.9], 24: [939.8, 101.6] },
    900: { 2: [215.9, 38.1], 3: [241.3, 38.1], 4: [292.1, 44.5], 6: [381, 55.6], 8: [469.9, 63.5], 10: [546.1, 69.9], 12: [609.6, 79.2], 14: [641.4, 85.9], 16: [704.9, 88.9], 18: [787.4, 101.6], 20: [857.3, 108], 24: [1041.4, 139.7] },
    1500: { 2: [215.9, 38.1], 3: [266.7, 47.8], 4: [311.2, 53.8], 6: [393.7, 82.6], 8: [482.6, 91.9], 10: [584.2, 108], 12: [673.1, 124], 14: [749.3, 133.4], 16: [825.5, 146.1], 18: [914.4, 162.1], 20: [984.3, 177.8], 24: [1168.4, 203.2] },
  };
  const up = (v, k) => Math.ceil(v / k - 1e-9) * k;
  // Body-flange studs: size, diameter mm, root area mm2 (UNC to 1 in., 8UN above). 1.25 x pressure end load at 172 MPa (SA-193 B7), 2.4 to 5 diameters apart
  const STUDS = [["3/4", 19.05, 195], ["7/8", 22.2, 270], ["1", 25.4, 355], ["1-1/8", 28.6, 470], ["1-1/4", 31.8, 599], ["1-3/8", 34.9, 745], ["1-1/2", 38.1, 906], ["1-5/8", 41.3, 1084], ["1-3/4", 44.5, 1277], ["1-7/8", 47.6, 1486], ["2", 50.8, 1711]];
  function studsFor(p, G, bc) {
    const need = 1.25 * p / 1000 * Math.PI / 4 * G * G / 172, arc = 2 * Math.PI * bc;
    for (const [nm, d, a] of STUDS) { const n = Math.max(16, up(Math.max(need / a, arc / (5 * d)), 4)); if (arc / n >= 2.4 * d && n <= 36) return { n, nm, d }; }
    const [nm, d, a] = STUDS[STUDS.length - 1]; return { n: Math.max(16, up(need / a, 4)), nm, d };
  }
  const flangeSize = n => (FLANGE[n.cls] || FLANGE[1500])[n.nps] || [up(n.od * 1.7, 5), up(20 + n.od * 0.06 * Math.sqrt(n.cls / 150), 1)];
  // ASME B16.5 Group 1.1 (SA-105, SA-350 LF2) working pressure, bar, against temperature, °C
  const RATING_T = [38, 50, 100, 150, 200, 250, 300];
  const RATING = { 150: [19.6, 19.2, 17.7, 15.8, 13.8, 12.1, 10.2], 300: [51.1, 50.1, 46.6, 45.1, 43.8, 41.9, 39.8], 600: [102.1, 100.2, 93.2, 90.2, 87.6, 83.9, 79.6], 900: [153.2, 150.4, 139.8, 135.2, 131.4, 125.8, 119.5], 1500: [255.3, 250.6, 233.0, 225.4, 219.0, 209.7, 199.1] };
  const rated = (cls, T) => { const a = RATING[cls]; if (T <= RATING_T[0]) return a[0]; for (let i = 1; i < RATING_T.length; i++) if (T <= RATING_T[i]) return a[i - 1] + (a[i] - a[i - 1]) * (T - RATING_T[i - 1]) / (RATING_T[i] - RATING_T[i - 1]); return 0; };
  const flangeClass = (kPag, T) => Object.keys(RATING).map(Number).sort((a, b) => a - b).find(c => rated(c, T) * 100 >= kPag) || 2500;
  const FLUID = { H1: "Raw gas, compressor discharge", H2: "Sales gas, compressor discharge", H3: "Lean amine", H4: "Regenerator overhead", H5: "Lean glycol", H6: "Turbine exhaust", C1: "Rich amine", C2: "Boiling amine", C3: "Rich glycol", C4: "Boiling glycol", C5: "Cold raw gas" };
  const TITLE = { C1: "Rich amine preheater", C2: "Amine reboiler", C3: "Rich glycol preheater", C4: "Glycol reboiler", C5: "Inlet gas preheater" };
  const plate = t => PLATE.find(p => p >= t - 1e-9) || Math.ceil(t / 5) * 5;
  const temaShell = din => din < 13 ? (din <= 10 ? 7.8 : 8.4) : din < 30 ? 9.5 : din < 40 ? 11.1 : 12.7;   // TEMA Table R-3.13, carbon steel
  const tieRods = din => din <= 15.25 ? [4, 9.5] : din < 28 ? [6, 9.5] : din < 34 ? [6, 12.7] : [8, 12.7];   // TEMA Table R-4.71
  const baffleT = (din, span) => { const i = span <= 610 ? 0 : span <= 914 ? 1 : 2; return din < 15 ? [4.8, 6.4, 9.5][i] : din < 29 ? [6.4, 9.5, 9.5][i] : [7.9, 9.5, 12.7][i]; };   // close to TEMA Table R-4.41

  // Smallest standard nozzle that keeps rho.v2 under its limit.
  function nozzle(tag, service, m, rho, limit, kPag, T, extra) {
    const heavy = kPag > 2000, need = Math.sqrt(4 * m / (Math.PI * Math.sqrt(limit * rho))) * 1000;
    const p = PIPE.find(r => r[1] - 2 * r[heavy ? 3 : 2] >= need) || PIPE[PIPE.length - 1], id = p[1] - 2 * p[heavy ? 3 : 2], v = m / (rho * Math.PI / 4 * (id / 1000) ** 2);
    return { tag, service, m, rho, limit, need, nps: p[0], od: p[1], wall: p[heavy ? 3 : 2], sch: heavy ? "80" : "STD", id, v, rv2: rho * v * v, cls: flangeClass(kPag, T), ...extra };
  }
  // Tube centres on a 60° pitch with a lane for the pass partition: the count tables fill the bundle outwards.
  function tubeField(n, od, pitch, lane) {
    const pts = [], h = pitch * Math.sqrt(3) / 2;
    for (let half = 0; half < 2; half++) for (let j = 0; j < 60; j++) { const y = lane / 2 + j * h; for (let i = -60; i <= 60; i++) { const x = (i + (j % 2 ? 0.5 : 0)) * pitch; pts.push([x, half ? -y : y, Math.hypot(x, y)]); } }
    pts.sort((a, b) => a[2] - b[2] || a[1] - b[1] || a[0] - b[0]);
    const use = pts.slice(0, n); return { pts: use, otl: 2 * use[use.length - 1][2] + od };
  }

  /* ---------------------------------------------------------------- shell-and-tube exchanger */
  function mechanical(x, streams, loop) {
    const OM = engineOM(), by = new Map(streams.map(s => [s.id, s]));
    const user = x.viaLoop && loop ? loop.users.find(z => z.ids.includes(x.id)) : null, d = user ? user.design : x.design; if (!d || !d.tubes || (!user && OM.SERVICE[x.hot] === "flue")) return null;   // a direct exhaust coil is not a shell-and-tube unit
    const h = by.get(x.hot), c = by.get(x.cold), oil = !!user, boil = oil ? Math.abs(user.coldIn - user.coldOut) < 0.01 : !!x.boiling, P = OM.PRESSURE;
    const hotT = d.rate ? d.rate.tubeFluid === "hot" : false, q = oil ? user.duty : x.duty;
    const hot = { name: oil ? "Hot oil" : FLUID[h.id] || h.name, id: oil ? "OIL" : h.id, svc: oil ? "oil" : OM.SERVICE[h.id], tin: oil ? loop.supply : x.hotIn, tout: oil ? loop.ret : x.hotOut, p: oil ? P.OIL : P[h.id], pd: oil ? P.OIL : OM.designP(OM.SERVICE[h.id], P[h.id]) };
    const cold = { name: FLUID[c.id] || c.name, id: c.id, svc: OM.SERVICE[c.id], tin: oil ? user.coldIn : x.coldIn, tout: oil ? user.coldOut : x.coldOut, p: P[c.id], pd: OM.designP(OM.SERVICE[c.id], P[c.id]), boil };
    const flow = s => s.boil ? q / MECH.latent / MECH.vapFrac : OM.PROPS[s.svc] ? q / (OM.PROPS[s.svc].cp * Math.abs(s.tin - s.tout)) : 0;
    [hot, cold].forEach(s => { s.m = flow(s) / d.nParallel; s.rho = t => OM.fluid(s.svc, s.p, t).rho; });
    const T = hotT ? hot : cold, S = hotT ? cold : hot, pMax = Math.max(T.pd, S.pd);
    const pT = up(Math.max(T.pd, MECH.rupture * pMax), 10), pS = up(Math.max(S.pd, MECH.rupture * pMax), 10), tD = up(Math.max(hot.tin, hot.tout, cold.tin, cold.tout) + MECH.dTdesign, 5);
    const ID = d.shellIn * 25.4, CA = MECH.CA, SE = MECH.S * MECH.E;
    const cyl = p => p / 1000 * (ID / 2 + CA) / (SE - 0.6 * p / 1000), head = p => p / 1000 * (ID + 2 * CA) / (2 * SE - 0.2 * p / 1000);
    const tMin = temaShell(d.shellIn), wall = (t) => plate(Math.max(t + CA, tMin));
    const shell = { calc: cyl(pS), t: wall(cyl(pS)) }, channel = { calc: cyl(pT), t: wall(cyl(pT)) }, headT = { calc: head(pT), t: wall(head(pT)) }, coverT = { calc: head(pS), t: wall(head(pS)) };
    const od = OM.TUBE.od * 1000, pitch = OM.PITCH.pt * 1000, L = OM.TUBE.len * 1000;
    const eta = 1 - 0.907 / (pitch / od) ** 2, G = ID + 25, sheet = { eta, G, calc: G / 3 * Math.sqrt(pMax * Math.max(1, 0) / 1000 / (eta * MECH.S)) };
    sheet.P = Math.max(pT, pS); sheet.calc = G / 3 * Math.sqrt(sheet.P / 1000 / (eta * MECH.S)); sheet.t = up(Math.max(sheet.calc, od) + 2 * CA, 5);
    const spacing0 = d.rate && d.rate.s && d.rate.s.B ? d.rate.s.B * 1000 : Math.min(ID, MECH.unsupported / 2), nB = Math.max(1, Math.round(L / spacing0) - 1), clear = L - 2 * sheet.t;
    const spacing = Math.min(spacing0, clear / (nB + 1) * 1.0 + 1e9), endGap = (clear - (nB - 1) * spacing) / 2, bT = baffleT(d.shellIn, spacing), rods = tieRods(d.shellIn);
    const field = tubeField(d.tubes, od, pitch, od + 16), odd = (nB + 1) % 2 === 1;
    const lim = s => s.svc === "gas" ? MECH.rv2Gas : MECH.rv2Liquid, N = [];
    const nz = (tag, sv, m, rho, limit, p, ex) => N.push(nozzle(tag, sv, m, rho, limit, p, tD, ex));
    if (S.boil) {
      const rhoL = OM.PROPS.amine.rho * 0.94, rhoV = 1.13, mix = 1 / (MECH.vapFrac / rhoV + (1 - MECH.vapFrac) / rhoL);
      nz("S1", `${S.name}, liquid in`, S.m, rhoL, MECH.rv2Boiling, pS, { side: "shell", at: "mid", top: false });
      nz("S2", `${S.name}, vapour + liquid out`, S.m / 2, mix, MECH.rv2Return, pS, { side: "shell", at: "front", top: true, twoPhase: true });
      nz("S3", `${S.name}, vapour + liquid out`, S.m / 2, mix, MECH.rv2Return, pS, { side: "shell", at: "rear", top: true, twoPhase: true });
    } else {
      nz("S1", `${S.name} in`, S.m, S.rho(S.tin), lim(S), pS, { side: "shell", at: "rear", top: true });
      nz("S2", `${S.name} out`, S.m, S.rho(S.tout), lim(S), pS, { side: "shell", at: "front", top: !odd });
    }
    nz("T1", `${T.name} in`, T.m, T.rho(T.tin), lim(T), pT, { side: "tube", top: T === hot });
    nz("T2", `${T.name} out`, T.m, T.rho(T.tout), lim(T), pT, { side: "tube", top: T !== hot });
    const sIn = N.find(n => n.tag === "S1"); sIn.plate = !S.boil && sIn.rv2 > MECH.rv2Liquid;
    // outline: girth flanges and floating-head cover are drawn from proportions, not designed
    const flg = p => ({ t: up(Math.max(45, 0.8 * ID * Math.sqrt(p / 1000 / MECH.S)), 5), w: up(55 + 0.035 * ID + 6 * Math.sqrt(p / 1000) * 3, 5) }), fS = flg(pS), fT = flg(pT);
    const tN = N.filter(n => n.side === "tube"), chL = up(Math.max(...tN.map(n => n.od)) + 2 * 110 + fT.t, 10), depth = ID / 4 + 38;
    const revL = up(0.45 * ID + 60, 10), covID = ID + 2 * fS.w * 0.55;
    const xR = L + 40, x0 = -chL - depth - headT.t, x1 = xR + revL + covID / 4 + coverT.t;
    const studs = { channel: studsFor(pT, sheet.G, ID / 2 + channel.t + fT.w * 0.6), cover: studsFor(pS, ID + 2 * shell.t, ID / 2 + shell.t + fS.w * 0.75) };
    const steel = MECH.rho / 1e9, tubeKg = d.tubes * Math.PI * (od - MECH.tubeWall) * MECH.tubeWall * L * steel, por = d.tubes * od * od / (field.otl * field.otl);
    const kg = { tubes: tubeKg, shell: Math.PI * (ID + shell.t) * shell.t * xR * steel, channel: (Math.PI * (ID + channel.t) * channel.t * chL + 1.084 * ID * ID * headT.t) * steel, cover: (Math.PI * (covID + coverT.t) * coverT.t * revL + 1.084 * covID * covID * coverT.t) * steel,
      sheets: 2 * Math.PI / 4 * (ID + 60) ** 2 * sheet.t * (1 - por * 0.9) * steel, baffles: nB * Math.PI / 4 * ID * ID * 0.75 * bT * (1 - por) * steel,
      flanges: (2 * (Math.PI / 4 * ((ID + 2 * shell.t + 2 * fS.w) ** 2 - ID ** 2) * fS.t) + 2 * (Math.PI / 4 * ((ID + 2 * channel.t + 2 * fT.w) ** 2 - ID ** 2) * fT.t)) * steel };
    kg.other = 0.12 * sum(Object.values(kg)); const dry = sum(Object.values(kg));
    const vol = (Math.PI / 4 * ID * ID * (xR + chL) + Math.PI / 4 * covID * covID * revL + 0.1309 * (ID ** 3 + covID ** 3)) / 1e9 - (tubeKg + kg.sheets + kg.baffles) / MECH.rho;
    const proj = up(Math.max(...N.map(n => n.od)) * 0.35 + 230, 10), saddle = { a: up(0.2 * L, 50), b: L - up(0.2 * L, 50), w: 200, len: up(0.87 * (ID + 2 * shell.t), 10), h: up((ID + 2 * shell.t) / 2 + proj + 75, 25) };
    return { tag: x.id, title: (oil ? "Oil-heated " : "") + (oil ? (TITLE[c.id] || c.name).toLowerCase() : TITLE[c.id] || c.name), oil, boil, type: S.boil ? "BJS" : "BES", duty: q, hot, cold, T, S, hotInTubes: hotT, series: d.nSeries, parallel: d.nParallel, shells: d.shells, ID, OD: ID + 2 * shell.t, pT, pS, tD, mdmt: MECH.mdmt, shell, channel, headT, coverT, tMin, sheet,
      tubes: d.tubes, tubeOd: od, tubeWall: MECH.tubeWall, pitch, L, field, nB, spacing, endGap, bT, rods, cut: S.boil ? "vertical" : 0.25, noz: N, proj, fS, fT, studs, chL, depth, revL, covID, xR, x0, x1, len: x1 - x0, saddle, kg, dry, full: dry + vol * 1000, bundle: kg.tubes + kg.sheets + kg.baffles, design: d, status: x.statusD || "New" };
  }

  // Exhaust coil: oil circuits, tube and header sizes from the coil that the thermal design picked.
  function coilMech(coil, loop) {
    const OM = engineOM(), c = OM.COIL, tD = up(loop.filmT + 50, 5), p = OM.PRESSURE.OIL, dOut = c.dOut * 1000, dIn = c.dIn * 1000, a = Math.PI / 4 * c.dIn ** 2, O = OM.PROPS.oil;
    // oil circuits: the fewest that keep the oil under 3 m/s and 200 kPa, so the film coefficient stays high
    let passes, circuits, v, Re, f, dp;
    for (const e of [1 / 3, 1 / 2, 1, 2, 3, 4, 5, 6, 8, 10, 12]) { passes = Math.ceil(coil.rows / e); circuits = Math.ceil(coil.nT * e); v = loop.vOil / (circuits * a); Re = O.rho * v * c.dIn / O.mu; f = 1 / (0.79 * Math.log(Re) - 1.64) ** 2; dp = (f * passes * coil.L / c.dIn + 1.5 * passes) * O.rho * v * v / 2 / 1000; if (v <= 3 && dp <= 200) break; }
    const Pr = O.cp * 1000 * O.mu / O.k, hi = f / 8 * (Re - 1000) * Pr / (1 + 12.7 * Math.sqrt(f / 8) * (Pr ** (2 / 3) - 1)) * O.k / c.dIn, tReq = p / 1000 * dOut / 2 / (118 + 0.4 * p / 1000) + MECH.CA / 2;
    const hdr = nozzle("H", "Header", loop.mOil, OM.PROPS.oil.rho, MECH.rv2Liquid, p, up(loop.supply + MECH.dTdesign, 5), {});
    const hOut = c.finH * 1000, pitch = c.pitch * 1000, rowP = pitch * Math.sqrt(3) / 2;
    const finKg = c.finN * Math.PI / 4 * ((dOut + 2 * hOut) ** 2 - dOut ** 2) * c.finT * 1000 / 1e9 * MECH.rho, barKg = Math.PI / 4 * (dOut ** 2 - dIn ** 2) / 1e6 * MECH.rho;
    return { tag: "WHRU", nT: coil.nT, rows: coil.rows, L: coil.L * 1000, dOut, dIn, wall: (dOut - dIn) / 2, tReq, finH: hOut, finT: c.finT * 1000, finN: c.finN, finOd: dOut + 2 * hOut, pitch, rowP, W: coil.nT * pitch, depth: (coil.rows - 1) * rowP + pitch, tubes: coil.nT * coil.rows, passes, circuits, v, Re, dp, hi, hdr, tD, p,
      coil, loop, kg: coil.tubeM * (finKg + barKg), oilM3: coil.tubeM * a };
  }

  /* ---------------------------------------------------------------- DXF writer (AutoCAD R12, ASCII) */
  const LAYERS = [["BORDER", 7, "CONTINUOUS"], ["OUTLINE", 7, "CONTINUOUS"], ["METAL", 9, "CONTINUOUS"], ["TUBES", 5, "CONTINUOUS"], ["BAFFLES", 30, "CONTINUOUS"], ["NOZZLES", 7, "CONTINUOUS"], ["SUPPORTS", 8, "CONTINUOUS"], ["CENTRE", 1, "CENTER"], ["HIDDEN", 8, "HIDDEN"], ["DIMENSIONS", 3, "CONTINUOUS"], ["TEXT", 7, "CONTINUOUS"], ["TABLES", 8, "CONTINUOUS"]];
  const clean = s => String(s).replace(/°/g, "%%d").replace(/[⌀Ø]/g, "%%c").replace(/±/g, "%%p").replace(/²/g, "2").replace(/³/g, "3").replace(/[–—−]/g, "-").replace(/×/g, "x").replace(/·/g, ".").replace(/Δ/g, "Delta ").replace(/ρ/g, "rho ").replace(/[₂]/g, "2").replace(/[’‘]/g, "'").replace(/≤/g, "<=").replace(/≥/g, ">=").replace(/[^\x20-\x7e]/g, "?");
  function Dxf(scale, tf = 1) {      // tf enlarges the text, for figures printed much smaller than A1
    const ent = [], blocks = [], prim = []; let nd = 0, buf = ent; const f = v => (Math.round(v * 1e4) / 1e4).toString();
    const g = (...a) => { for (let i = 0; i < a.length; i += 2) buf.push(String(a[i]), typeof a[i + 1] === "number" ? f(a[i + 1]) : a[i + 1]); };
    const D = {
      S: scale,
      line(l, x1, y1, x2, y2, lt) { prim.push(["l", l, x1, y1, x2, y2]); g(0, "LINE", 8, l); if (lt) g(6, lt); g(10, x1, 20, y1, 30, 0, 11, x2, 21, y2, 31, 0); },
      circle(l, x, y, r) { prim.push(["c", l, x, y, r]); g(0, "CIRCLE", 8, l, 10, x, 20, y, 30, 0, 40, r); },
      arc(l, x, y, r, a, b) { g(0, "ARC", 8, l, 10, x, 20, y, 30, 0, 40, r, 50, a, 51, b); },
      solid(l, a, b, c, d, col) { prim.push(["s", l, [a, b, c, d], col]); g(0, "SOLID", 8, l); if (col) g(62, String(col)); g(10, a[0], 20, a[1], 30, 0, 11, b[0], 21, b[1], 31, 0, 12, d[0], 22, d[1], 32, 0, 13, c[0], 23, c[1], 33, 0); },
      fillRect(x1, y1, x2, y2, col = 9) { D.solid("METAL", [x1, y1], [x2, y1], [x2, y2], [x1, y2], col); },
      poly(l, pts, closed, w = 0) { prim.push(["p", l, pts, closed, w]); g(0, "POLYLINE", 8, l, 66, "1", 10, 0, 20, 0, 30, 0, 70, closed ? "1" : "0", 40, w, 41, w); pts.forEach(p => g(0, "VERTEX", 8, l, 10, p[0], 20, p[1], 30, 0)); g(0, "SEQEND", 8, l); },
      rect(l, x1, y1, x2, y2, w) { D.poly(l, [[x1, y1], [x2, y1], [x2, y2], [x1, y2]], true, w); },
      // al: 0 left, 1 centre, 2 right; h is paper millimetres
      text(l, x, y, h, s, al = 0, rot = 0) { h *= tf; prim.push(["t", l, x, y, h * scale, clean(s), al, rot]); g(0, "TEXT", 8, l, 10, x, 20, y, 30, 0, 40, h * scale, 1, clean(s), 50, rot, 7, "HR"); if (al) g(72, String(al), 11, x, 21, y, 31, 0); },
      // Linear dimension between two points; at = position of the dimension line; k = view enlargement
      dim(p1, p2, at, vert, k = 1, label, h = 2.5) {
        const name = `*D${++nd}`, ang = vert ? 90 : 0, val = Math.abs(vert ? p2[1] - p1[1] : p2[0] - p1[0]) / k, s = label ? label.replace("<>", Math.round(val).toString()) : Math.round(val).toString(), S = scale;
        const a = vert ? [at, p1[1]] : [p1[0], at], b = vert ? [at, p2[1]] : [p2[0], at], mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], len = Math.hypot(b[0] - a[0], b[1] - a[1]), tw = clean(s).length * h * tf * 0.95 * S;
        const small = len < tw + 5.4 * S, tx = small ? (vert ? [mid[0] - 1.2 * S, Math.max(a[1], b[1]) + tw / 2 + 4 * S] : [Math.max(a[0], b[0]) + tw / 2 + 4 * S, mid[1] + 1.2 * S]) : vert ? [mid[0] - 1.2 * S, mid[1]] : [mid[0], mid[1] + 1.2 * S];
        const keep = buf; buf = blocks; g(0, "BLOCK", 8, "0", 2, name, 70, "1", 10, 0, 20, 0, 30, 0, 3, name, 1, "");
        const L = "DIMENSIONS", u = len ? [(b[0] - a[0]) / len, (b[1] - a[1]) / len] : [1, 0], ex = (p, q) => { const dx = q[0] - p[0], dy = q[1] - p[1], n = Math.hypot(dx, dy) || 1; D.line(L, p[0] + dx / n * 1.2 * S, p[1] + dy / n * 1.2 * S, q[0] + dx / n * 1.5 * S, q[1] + dy / n * 1.5 * S); };
        ex(p1, a); ex(p2, b);
        const arrow = (p, sgn) => { const ax = 2.6 * S, w = 0.45 * S, bx = p[0] + sgn * u[0] * ax, by = p[1] + sgn * u[1] * ax; D.solid(L, p, [bx - u[1] * w, by + u[0] * w], [bx + u[1] * w, by - u[0] * w], [bx + u[1] * w, by - u[0] * w]); };
        if (small) { D.line(L, a[0] - u[0] * 5 * S, a[1] - u[1] * 5 * S, a[0], a[1]); D.line(L, b[0], b[1], vert ? b[0] : tx[0] + tw / 2, vert ? tx[1] + tw / 2 : b[1]); arrow(a, -1); arrow(b, 1); D.line(L, a[0], a[1], b[0], b[1]); }
        else { D.line(L, a[0], a[1], b[0], b[1]); arrow(a, 1); arrow(b, -1); }
        D.text(L, tx[0], tx[1], h, s, 1, ang); g(0, "ENDBLK", 8, "0"); buf = keep;
        g(0, "DIMENSION", 8, L, 2, name, 10, b[0], 20, b[1], 30, 0, 11, tx[0], 21, tx[1], 31, 0, 70, "0", 1, k === 1 && !label ? "" : clean(s), 3, k === 1 ? "HR" : "HR-DETAIL", 13, p1[0], 23, p1[1], 33, 0, 14, p2[0], 24, p2[1], 34, 0, 50, ang);
      },
      // Pointer from a label to a place on the part
      leader(x, y, tx, ty, s, h = 2.5) { const S = scale, r = tx >= x; D.line("DIMENSIONS", x, y, tx, ty); D.line("DIMENSIONS", tx, ty, tx + (r ? 3 : -3) * S, ty); D.circle("DIMENSIONS", x, y, 0.5 * S); [].concat(s).forEach((t, i) => D.text("TEXT", tx + (r ? 4 : -4) * S, ty - h * 0.45 * S - i * h * 1.7 * S, h, t, r ? 0 : 2)); },
      // x, y: top-left corner in sheet mm. rows: arrays of text; the first row is the heading.
      table(x, y, cols, rows, title, mid = [], rh = 8.4, h = 3) {
        const S = scale, W = sum(cols); let yy = y;
        if (title) { D.text("TEXT", x * S, (yy + 2.5) * S, 3.8, title); }
        rows.forEach((r, i) => { const yb = yy - rh; let xx = x; r.forEach((t, j) => { if (t !== "" && t != null) { const c = mid.includes(j); D.text("TEXT", (c ? xx + cols[j] / 2 : xx + 2) * S, (yb + (rh - h) / 2) * S, h, t, c ? 1 : 0); } xx += cols[j]; }); yy = yb; });
        for (let i = 0; i <= rows.length; i++) i < 2 ? D.poly("TABLES", [[x * S, (y - i * rh) * S], [(x + W) * S, (y - i * rh) * S]], false, 0.35 * S) : D.line("TABLES", x * S, (y - i * rh) * S, (x + W) * S, (y - i * rh) * S);
        let xx = x; [0, ...cols].forEach(w => { xx += w; D.line("TABLES", xx * S, y * S, xx * S, yy * S); }); return yy;
      },
      notes(x, y, title, list, h = 2.8) { const S = scale; D.text("TEXT", x * S, y * S, 3.8, title); list.forEach((t, i) => D.text("TEXT", x * S, (y - 7 - i * h * 1.9) * S, h, t)); },
      sheet(info) {
        const S = scale, W = 841, H = 594, m = 10;
        D.rect("BORDER", 0, 0, W * S, H * S); D.rect("BORDER", 20 * S, m * S, (W - m) * S, (H - m) * S, 0.7 * S);
        const x0 = W - m - 190, y0 = m, w = 190, hh = 62; D.rect("BORDER", x0 * S, y0 * S, (x0 + w) * S, (y0 + hh) * S, 0.5 * S);
        const ln = (a, b, c, d) => D.line("BORDER", (x0 + a) * S, (y0 + b) * S, (x0 + c) * S, (y0 + d) * S), t = (a, b, h, s, al) => D.text("TEXT", (x0 + a) * S, (y0 + b) * S, h, s, al);
        [[0, 48, w, 48], [0, 26, w, 26], [0, 13, w, 13], [60, 0, 60, 26], [110, 0, 110, 26], [150, 0, 150, 26]].forEach(a => ln(...a));
        t(3, 54, 4, "UNIVERSITY OF WATERLOO"); t(w - 3, 54.3, 2.5, "CHE 482 Individual Project", 2); t(3, 41, 2.2, "Heat Recovery Retrofit, Sour-Gas Plant"); t(3, 32.5, 4.5, info.title); t(3, 28, 2.5, info.sub);
        [[2, 21.5, "Drawn by"], [62, 21.5, "Date"], [112, 21.5, "Scale at A1"], [152, 21.5, "Revision"], [2, 8.5, "Drawing number"], [62, 8.5, "Units"], [112, 8.5, "Projection"], [152, 8.5, "Sheet"]].forEach(a => t(a[0], a[1], 1.9, a[2]));
        [[2, 15.5, info.by || "T. van den Heuvel"], [62, 15.5, info.date], [112, 15.5, `1:${S}`], [152, 15.5, info.rev || "A"], [2, 2.5, info.no], [62, 2.5, "mm, unless noted"], [112, 2.5, "Third angle"], [152, 2.5, info.sheet || "1 of 1"]].forEach(a => t(a[0], a[1], 3, a[2]));
        D.text("TEXT", (x0 + w) * S, (y0 + hh + 3) * S, 3.5, "PRELIMINARY. NOT FOR FABRICATION.", 2);
      },
      // The same geometry as SVG, for the preview in the app
      svg() {
        const S = scale, H = 594 * S, f1 = v => (Math.round(v * 10) / 10), e = t => t.replace(/%%c/g, "⌀").replace(/%%d/g, "°").replace(/%%p/g, "±").replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
        const col = { DIMENSIONS: "#1b7f3b", CENTRE: "#c0392b", TUBES: "#2456b8", BAFFLES: "#c26a1a", HIDDEN: "#777", SUPPORTS: "#555", TABLES: "#777" }, dash = { CENTRE: `${6 * S} ${1.5 * S} ${1.5 * S} ${1.5 * S}`, HIDDEN: `${2 * S} ${1 * S}` };
        const st = (l, w) => `stroke="${col[l] || "#111"}" stroke-width="${f1(w || 0.18 * S)}" fill="none"${dash[l] ? ` stroke-dasharray="${dash[l]}"` : ""}`, grey = c => c === 254 ? "#e3e3e3" : c === 8 ? "#8a8a8a" : c === 9 ? "#c4c4c4" : null;
        const body = prim.map(a => a[0] === "l" ? `<path d="M${f1(a[2])} ${f1(H - a[3])}L${f1(a[4])} ${f1(H - a[5])}" ${st(a[1])}/>` : a[0] === "c" ? `<circle cx="${f1(a[2])}" cy="${f1(H - a[3])}" r="${f1(a[4])}" ${st(a[1])}/>`
          : a[0] === "s" ? `<path d="M${a[2].map(q => `${f1(q[0])} ${f1(H - q[1])}`).join("L")}z" fill="${grey(a[3]) || col[a[1]] || "#111"}"/>` : a[0] === "p" ? `<path d="M${a[2].map(q => `${f1(q[0])} ${f1(H - q[1])}`).join("L")}${a[3] ? "z" : ""}" ${st(a[1], a[4])}/>`
            : `<text x="${f1(a[2])}" y="${f1(H - a[3])}" font-size="${f1(a[4] * 1.38)}" text-anchor="${["start", "middle", "end"][a[6]]}" fill="${col[a[1]] || "#111"}"${a[7] ? ` transform="rotate(${-a[7]} ${f1(a[2])} ${f1(H - a[3])})"` : ""}>${e(a[5])}</text>`).join("");
        return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${841 * S} ${H}" font-family="Arial, Helvetica, sans-serif" role="img" aria-label="General arrangement drawing"><rect width="${841 * S}" height="${H}" fill="#fff"/>${body}</svg>`;
      },
      text12() {
        const o = [], p = (...a) => { for (let i = 0; i < a.length; i += 2) o.push(String(a[i]), typeof a[i + 1] === "number" ? f(a[i + 1]) : a[i + 1]); };
        p(0, "SECTION", 2, "HEADER", 9, "$ACADVER", 1, "AC1009", 9, "$INSBASE", 10, 0, 20, 0, 30, 0, 9, "$EXTMIN", 10, 0, 20, 0, 30, 0, 9, "$EXTMAX", 10, 841 * scale, 20, 594 * scale, 30, 0, 9, "$LIMMIN", 10, 0, 20, 0, 9, "$LIMMAX", 10, 841 * scale, 20, 594 * scale, 9, "$LTSCALE", 40, scale * 0.5, 9, "$DIMSTYLE", 2, "HR", 9, "$DIMSCALE", 40, scale, 9, "$TEXTSTYLE", 7, "HR", 9, "$LUNITS", 70, "2", 9, "$LUPREC", 70, "1", 0, "ENDSEC");
        p(0, "SECTION", 2, "TABLES", 0, "TABLE", 2, "VPORT", 70, "1", 0, "VPORT", 2, "*ACTIVE", 70, "0", 10, 0, 20, 0, 11, 1, 21, 1, 12, 420.5 * scale, 22, 297 * scale, 13, 0, 23, 0, 14, 10, 24, 10, 15, 10, 25, 10, 16, 0, 26, 0, 36, 1, 17, 0, 27, 0, 37, 0, 40, 620 * scale, 41, 1.6, 42, 50, 43, 0, 44, 0, 50, 0, 51, 0, 71, "0", 72, "100", 73, "1", 74, "1", 75, "0", 76, "0", 77, "0", 78, "0", 0, "ENDTAB");
        p(0, "TABLE", 2, "LTYPE", 70, "3", 0, "LTYPE", 2, "CONTINUOUS", 70, "0", 3, "Solid line", 72, "65", 73, "0", 40, 0);
        p(0, "LTYPE", 2, "CENTER", 70, "0", 3, "Center ____ _ ____", 72, "65", 73, "4", 40, 40, 49, 25, 49, -5, 49, 5, 49, -5, 0, "LTYPE", 2, "HIDDEN", 70, "0", 3, "Hidden __ __ __", 72, "65", 73, "2", 40, 9, 49, 6, 49, -3, 0, "ENDTAB");
        p(0, "TABLE", 2, "LAYER", 70, String(LAYERS.length + 1), 0, "LAYER", 2, "0", 70, "0", 62, "7", 6, "CONTINUOUS"); LAYERS.forEach(l => p(0, "LAYER", 2, l[0], 70, "0", 62, String(l[1]), 6, l[2])); p(0, "ENDTAB");
        p(0, "TABLE", 2, "STYLE", 70, "2", 0, "STYLE", 2, "STANDARD", 70, "0", 40, 0, 41, 1, 50, 0, 71, "0", 42, 2.5, 3, "txt", 4, "", 0, "STYLE", 2, "HR", 70, "0", 40, 0, 41, 1, 50, 0, 71, "0", 42, 2.5 * scale, 3, "arial.ttf", 4, "", 0, "ENDTAB");
        const ds = (n, lf) => p(0, "DIMSTYLE", 2, n, 70, "0", 3, "", 4, "", 5, "", 6, "", 7, "", 40, scale, 41, 2.6, 42, 1.2, 43, 7, 44, 1.5, 45, 1, 46, 0, 47, 0, 48, 0, 140, 2.5, 141, 0, 142, 0, 143, 25.4, 144, lf, 145, 0, 146, 1, 147, 1, 71, "0", 72, "0", 73, "0", 74, "0", 75, "0", 76, "0", 77, "1", 78, "0", 170, "0", 171, "2", 172, "0", 173, "0", 174, "0", 175, "0", 176, "0", 177, "0", 178, "0");
        p(0, "TABLE", 2, "DIMSTYLE", 70, "2"); ds("HR", 1); ds("HR-DETAIL", D.detail ? 1 / D.detail : 1); p(0, "ENDTAB", 0, "ENDSEC");
        p(0, "SECTION", 2, "BLOCKS"); const body = o.concat(blocks, ["0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"], ent, ["0", "ENDSEC", "0", "EOF"]); return body.join("\r\n") + "\r\n";
      },
    };
    return D;
  }

  /* ---------------------------------------------------------------- general arrangement: exchanger */
  const n0 = (v, k = 0) => !fin(v) ? "-" : v.toLocaleString("en-CA", { minimumFractionDigits: k, maximumFractionDigits: k }).replace(/\u00a0/g, " ");
  // 2:1 ellipsoidal end, points from the top round to the bottom; dir -1 bulges left
  const ell = (x, r, dir) => Array.from({ length: 25 }, (_, i) => { const a = Math.PI / 2 - Math.PI * i / 24; return [x + dir * r / 2 * Math.cos(a), r * Math.sin(a)]; });
  function exchangerDrawing(M, info = {}) {
    const S = [10, 12.5, 15, 20, 25, 30].find(s => M.len / s <= 508) || 40, k = [5, 4, 3, 2.5, 2, 1.5, 1].find(z => M.OD * z / S <= 170) || 1, D = Dxf(S, info.tf); D.detail = k;
    const nTop = M.OD / 2 + M.proj + 90 + 9 * S, oy = 540 * S - nTop, ox = 28 * S - M.x0, X = v => ox + v, Y = v => oy + v, R = M.ID / 2, ts = M.shell.t, tc = M.channel.t, Rs = R + ts, Rc = R + tc, w = 0.35 * S, sh = M.sheet.t, tail = M.tag.replace(/[^A-Z0-9]/gi, "");
    D.sheet({ title: `${M.tag}  ${M.title}`, sub: `General arrangement, TEMA ${+(M.ID / 25.4).toFixed(2)}-240 type ${M.type}, class R`, no: `HR-${tail}-GA`, date: info.date || "", rev: info.rev });
    const mir = fn => { fn(1); fn(-1); }, xF = -M.fT.t, xSf = sh + M.fS.t, xR = M.xR, Rv = M.covID / 2, tv = M.coverT.t;
    // cut metal
    mir(s => { const r = (x1, a, x2, b) => D.fillRect(X(x1), Y(s * a), X(x2), Y(s * b));
      r(xSf, R, xR - M.fS.t, Rs); r(-M.chL, R, xF, Rc); r(xF, R, 0, Rc + M.fT.w); r(sh, R, xSf, Rs + M.fS.w); r(xR - M.fS.t, R, xR, Rs + M.fS.w); r(xR, Rv, xR + M.fS.t, Math.max(Rs + M.fS.w, Rv + tv + 40)); r(xR + M.fS.t, Rv, xR + M.revL, Rv + tv); });
    D.fillRect(X(0), Y(-Rs - M.fS.w * 0.55), X(sh), Y(Rs + M.fS.w * 0.55)); const rf = M.field.otl / 2 + 12; D.fillRect(X(M.L - sh), Y(-rf), X(M.L), Y(rf));
    const shellHead = (x, ri, t, dir) => { const a = ell(x, ri, dir), b = ell(x, ri + t, dir); for (let i = 0; i < a.length - 1; i++) D.solid("METAL", [X(a[i][0]), Y(a[i][1])], [X(b[i][0]), Y(b[i][1])], [X(b[i + 1][0]), Y(b[i + 1][1])], [X(a[i + 1][0]), Y(a[i + 1][1])], 9); D.poly("OUTLINE", a.map(p => [X(p[0]), Y(p[1])]), false, w); D.poly("OUTLINE", b.map(p => [X(p[0]), Y(p[1])]), false, w); };
    shellHead(-M.chL, R, M.headT.t, -1); shellHead(xR + M.revL, Rv, tv, 1);
    // outlines
    mir(s => { const ln = (x1, a, x2, b) => D.poly("OUTLINE", [[X(x1), Y(s * a)], [X(x2), Y(s * b)]], false, w);
      ln(xSf, Rs, xR - M.fS.t, Rs); ln(sh, R, xR, R); ln(-M.chL, Rc, xF, Rc); ln(-M.chL, R, 0, R); ln(xR + M.fS.t, Rv + tv, xR + M.revL, Rv + tv); ln(xR, Rv, xR + M.revL, Rv);
      const fl = (x1, a, x2, b) => D.rect("OUTLINE", X(x1), Y(s * a), X(x2), Y(s * b), w);
      fl(xF, R, 0, Rc + M.fT.w); fl(sh, R, xSf, Rs + M.fS.w); fl(xR - M.fS.t, R, xR, Rs + M.fS.w); fl(xR, Rv, xR + M.fS.t, Math.max(Rs + M.fS.w, Rv + tv + 40));
      D.line("CENTRE", X(xF - 40), Y(s * (Rc + M.fT.w * 0.6)), X(xSf + 40), Y(s * (Rc + M.fT.w * 0.6))); D.line("CENTRE", X(xR - M.fS.t - 40), Y(s * (Rs + M.fS.w * 0.75)), X(xR + M.fS.t + 40), Y(s * (Rs + M.fS.w * 0.75))); });
    D.rect("OUTLINE", X(0), Y(-Rs - M.fS.w * 0.55), X(sh), Y(Rs + M.fS.w * 0.55), w); D.rect("OUTLINE", X(M.L - sh), Y(-rf), X(M.L), Y(rf), w);
    D.poly("OUTLINE", ell(M.L + 30, rf, 1).map(p => [X(p[0]), Y(p[1])]), false, w); mir(s => D.rect("OUTLINE", X(M.L), Y(s * (rf - 28)), X(M.L + 30), Y(s * rf), w));
    D.poly("OUTLINE", [[X(-M.chL - R / 2 + 4), Y(0)], [X(0), Y(0)]], false, 12);                       // pass partition
    // tubes: a few rows each side of the centre and at the edge, as centre lines
    const rowsY = [...new Set(M.field.pts.map(p => Math.round(p[1] * 10) / 10))].sort((a, b) => a - b), show = rowsY.filter((_, i) => i < 2 || i >= rowsY.length - 2 || Math.abs(i - (rowsY.length - 1) / 2) < 2);
    show.forEach(y => mir(s => D.line("TUBES", X(sh), Y(y + s * M.tubeOd / 2), X(M.L - sh), Y(y + s * M.tubeOd / 2))));
    // baffles or support plates
    const bx = []; for (let i = 0; i < M.nB; i++) { const x = sh + M.endGap + i * M.spacing; bx.push(x); const a = M.cut === "vertical" ? [-R + 3, R - 3] : i % 2 ? [-R + 0.25 * M.ID, R - 3] : [-R + 3, R - 0.25 * M.ID]; D.rect("BAFFLES", X(x - M.bT / 2), Y(a[0]), X(x + M.bT / 2), Y(a[1]), 0.18 * S); }
    // nozzles
    const N = M.noz, proj = M.proj, place = {}, nx = n => n.side === "tube" ? -M.chL + (M.chL - M.fT.t) / 2 : n.at === "mid" ? sh + (M.L - 2 * sh) / 2 + (M.nB % 2 ? M.spacing / 2 : 0) : n.at === "front" ? xSf + n.od / 2 + 90 : M.L - sh - n.od / 2 - (M.boil ? 0.18 * M.L : 60);
    if (M.boil) N.filter(n => n.at === "front").forEach(n => { n.x0 = 0.18 * M.L; });
    N.forEach(n => { const x = n.x0 || nx(n), s = n.top ? 1 : -1, r0 = n.side === "tube" ? Rc : Rs, r1 = Rs + proj, [fo, ft] = flangeSize(n), fw = (fo - n.od) / 2; place[n.tag] = { x, s, r1, r0, fw, ft };
      D.fillRect(X(x - n.od / 2), Y(s * r0), X(x - n.id / 2), Y(s * (r1 - ft))); D.fillRect(X(x + n.id / 2), Y(s * r0), X(x + n.od / 2), Y(s * (r1 - ft)));
      D.rect("NOZZLES", X(x - n.od / 2 - fw), Y(s * (r1 - ft)), X(x + n.od / 2 + fw), Y(s * r1), w); [-1, 1].forEach(e => { D.poly("NOZZLES", [[X(x + e * n.od / 2), Y(s * r0)], [X(x + e * n.od / 2), Y(s * (r1 - ft))]], false, w); D.line("NOZZLES", X(x + e * n.id / 2), Y(s * (r0 - (n.side === "tube" ? tc : ts))), X(x + e * n.id / 2), Y(s * r1)); });
      D.line("CENTRE", X(x), Y(s * (R - 60)), X(x), Y(s * (r1 + 90))); D.circle("TEXT", X(x), Y(s * (r1 + 90 + 4.2 * S)), 4.2 * S); D.text("TEXT", X(x), Y(s * (r1 + 90 + 4.2 * S)) - 1.3 * S * Math.min(1.5, info.tf || 1), info.tf ? 4 / info.tf : 2.6, n.tag, 1);
      if (n.plate) D.rect("BAFFLES", X(x - n.od * 0.6), Y(s * (R - 16)), X(x + n.od * 0.6), Y(s * (R - 6)), 0.18 * S); });
    // saddles
    const sd = M.saddle, base = -sd.h; [sd.a, sd.b].forEach((x, i) => { D.rect("SUPPORTS", X(x - sd.w / 2), Y(base + 20), X(x + sd.w / 2), Y(-Rs), w); D.rect("SUPPORTS", X(x - sd.w / 2 - 30), Y(base), X(x + sd.w / 2 + 30), Y(base + 20), w); D.text("TEXT", X(x), Y(base) - 5 * S, 2.2, i ? "SLIDING" : "FIXED", 1); });
    D.line("CENTRE", X(M.x0 - 5 * S), Y(0), X(M.x1 + 7 * S), Y(0)); D.line("CENTRE", X(sd.a), Y(base - 60), X(sd.a), Y(R * 0.2)); D.line("CENTRE", X(sd.b), Y(base - 60), X(sd.b), Y(R * 0.2));
    // dimensions
    const topY = Math.max(...Object.values(place).map(p => p.r1)) + 90 + 9 * S, d1 = Y(topY + 5 * S), d2 = Y(topY + 13 * S), low = Math.min(Y(base - 13 * S), Y(-(topY - 9 * S + 9 * S) - 5 * S)), low2 = low - 8 * S, tops = Object.values(place).filter(p => p.s > 0).sort((a, b) => a.x - b.x), bots = Object.values(place).filter(p => p.s < 0).sort((a, b) => a.x - b.x);
    D.dim([X(M.x0), Y(0)], [X(M.x1), Y(0)], d2, false);
    // nozzles in a chain from the tubesheet, so that every figure is the distance between the two arrows it sits on
    const chain = (list, from, at) => { let a = from; list.filter(p => p.x < 0).forEach(p => D.dim(from, [X(p.x), Y(p.s * p.r1)], at, false)); list.filter(p => p.x >= 0).forEach(p => { const b = [X(p.x), Y(p.s * p.r1)]; D.dim(a, b, p.s > 0 ? at : at - 8 * S, false); a = b; }); };
    chain(tops, [X(0), Y(Rs + M.fS.w)], d1);
    D.dim([X(sd.a), Y(base)], [X(sd.b), Y(base)], low, false); D.dim([X(0), Y(-Rs - M.fS.w)], [X(sd.a), Y(base)], low, false); D.dim([X(0), Y(-Rs)], [X(M.L), Y(-rf)], low2, false, 1, "<> TUBE LENGTH");
    chain(bots, [X(0), Y(-Rs)], low2);
    D.dim([X(sd.b + sd.w / 2 + 30), Y(base)], [X(M.x1 - 40), Y(0)], X(M.x1) + 9 * S, true); if (tops.length) { const p = tops[tops.length - 1]; D.dim([X(M.x1 - 40), Y(0)], [X(p.x + 60), Y(p.r1)], X(M.x1) + 9 * S, true); }
    if (bx.length > 1) D.dim([X(bx[0]), Y(-R * 0.5)], [X(bx[1]), Y(-R * 0.5)], Y(-R * 0.62), false);
    if (M.cut !== "vertical" && bx.length) D.dim([X(sh), Y(R * 0.5)], [X(bx[0]), Y(R * 0.5)], Y(R * 0.4), false);
    D.text("TEXT", 26 * S, oy + topY + 24 * S, 4, `SECTIONAL ELEVATION   SCALE 1:${S}`);
    const midB = bx[Math.floor(bx.length / 2)] || M.L / 2, cutX = midB - M.spacing * 0.35; [1, -1].forEach(s => { D.line("OUTLINE", X(cutX), Y(s * (Rs + 25)), X(cutX), Y(s * (Rs + 25 + 7 * S))); D.text("TEXT", X(cutX) + 1.5 * S, Y(s * (Rs + 25 + 5 * S)) - 1.5 * S, 3.5, "A"); });

    /* section A-A, enlarged */
    const cx = 118 * S, cy = 56 * S + Rs * k, z = v => v * k; D.circle("OUTLINE", cx, cy, z(Rs)); D.circle("OUTLINE", cx, cy, z(R));
    M.field.pts.forEach(p => D.circle("TUBES", cx + z(p[0]), cy + z(p[1]), z(M.tubeOd / 2)));
    D.circle("HIDDEN", cx, cy, z(M.field.otl / 2)); D.line("CENTRE", cx - z(Rs) - 5 * S, cy, cx + z(Rs) + 5 * S, cy); D.line("CENTRE", cx, cy - z(Rs) - 5 * S, cx, cy + z(Rs) + 5 * S);
    if (M.cut !== "vertical") { const yc = R - 0.25 * M.ID, xc = Math.sqrt(R * R - yc * yc); mir(s => D.line("HIDDEN", cx - z(xc), cy + s * z(yc), cx + z(xc), cy + s * z(yc))); } else { const xv = 0.3 * M.ID, yv = Math.sqrt(R * R - xv * xv); mir(s => D.line("HIDDEN", cx + s * z(xv), cy - z(yv), cx + s * z(xv), cy + z(yv))); }
    const rr = (M.field.otl / 2 + R) / 2; for (let i = 0; i < M.rods[0]; i++) { const a = Math.PI * 2 * (i + 0.5) / M.rods[0]; D.circle("BAFFLES", cx + z(rr * Math.cos(a)), cy + z(rr * Math.sin(a)), z(M.rods[1] / 2)); }
    D.dim([cx - z(R), cy], [cx + z(R), cy], cy + z(Rs) + 10 * S, false, k, "%%c<> INSIDE"); D.dim([cx - z(Rs), cy], [cx + z(Rs), cy], cy + z(Rs) + 18 * S, false, k, "%%c<> OUTSIDE"); D.dim([cx - z(M.field.otl / 2), cy], [cx + z(M.field.otl / 2), cy], cy - z(Rs) - 10 * S, false, k, "%%c<> TUBE LIMIT");
    D.text("TEXT", cx, cy - z(Rs) - 22 * S, 4, `SECTION A-A   SCALE 1:${n0(S / k, S / k % 1 ? 1 : 0)}`, 1); D.text("TEXT", cx, cy - z(Rs) - 28 * S, 2.5, `${M.tubes} tubes, two passes, ${M.cut === "vertical" ? "support plates with side windows" : "baffles cut 25 %"} (hidden lines)`, 1);

    /* tube pitch detail */
    const q = Math.max(1, Math.round(S * 1.0)), px = 445 * S, py = cy - 4 * S, pr = [[0, 0], [M.pitch, 0], [M.pitch / 2, M.pitch * Math.sqrt(3) / 2]], K2 = q; pr.forEach(p => { D.circle("TUBES", px + p[0] * K2, py + p[1] * K2, M.tubeOd / 2 * K2); D.circle("TUBES", px + p[0] * K2, py + p[1] * K2, (M.tubeOd / 2 - M.tubeWall) * K2); }); D.poly("CENTRE", pr.map(p => [px + p[0] * K2, py + p[1] * K2]), true);
    D.dim([px, py], [px + M.pitch * K2, py], py - (M.tubeOd / 2) * K2 - 6 * S, false, K2, n0(M.pitch, 1)); D.leader(px + (M.pitch / 2 + 6) * K2, py + (M.pitch * 0.866 + 7) * K2, px + (M.pitch + 6) * K2, py + (M.pitch * 0.866 + 12) * K2, [`%%c${n0(M.tubeOd, 2)} x ${n0(M.tubeWall, 2)} wall`, "60 deg pitch"]);
    D.text("TEXT", px + M.pitch / 2 * K2, py - M.tubeOd / 2 * K2 - 15 * S, 4, "TUBE PITCH   1:1", 1);

    /* view on the bonnet end, same scale as the elevation */
    const ex = 312 * S, ey = cy, Rf = Rc + M.fT.w, bc = Rc + M.fT.w * 0.6, nb = M.studs.channel.n; D.circle("OUTLINE", ex, ey, Rf); D.circle("OUTLINE", ex, ey, Rc); D.circle("CENTRE", ex, ey, bc); for (let i = 0; i < nb; i++) { const a = Math.PI * 2 * (i + 0.5) / nb; D.circle("OUTLINE", ex + bc * Math.cos(a), ey + bc * Math.sin(a), M.studs.channel.d / 2 + 1.6); }
    N.filter(n => n.side === "tube").forEach(n => { const p = place[n.tag], s = p.s, y0 = Math.sqrt(Rf * Rf - n.od * n.od / 4); D.rect("NOZZLES", ex - n.od / 2 - p.fw, ey + s * (p.r1 - p.ft), ex + n.od / 2 + p.fw, ey + s * p.r1, w); [-1, 1].forEach(e => D.poly("NOZZLES", [[ex + e * n.od / 2, ey + s * y0], [ex + e * n.od / 2, ey + s * (p.r1 - p.ft)]], false, w)); D.text("TEXT", ex + n.od / 2 + p.fw + 2 * S, ey + s * (p.r1 - 22) - 1.5 * S, 3, n.tag); });
    const sl = sd.len / 2, yk = Math.sqrt(Math.max(0, Rf * Rf - sl * sl)); D.poly("SUPPORTS", [[ex - sl, ey - yk], [ex - sl, ey + base + 20]], false, w); D.poly("SUPPORTS", [[ex + sl, ey - yk], [ex + sl, ey + base + 20]], false, w); D.rect("SUPPORTS", ex - sl - 25, ey + base, ex + sl + 25, ey + base + 20, w);
    D.line("CENTRE", ex - Rf - 5 * S, ey, ex + Rf + 5 * S, ey); D.line("CENTRE", ex, ey - Rf - 3 * S, ex, ey + Rf + 3 * S); const eb = Math.min(base, ...bots.filter(p => p.x < 0).map(p => -p.r1 - 7 * S));
    D.dim([ex - sl - 25, ey + base], [ex + sl + 25, ey + base], ey + eb - 6 * S, false); D.dim([ex + sl + 25, ey + base], [ex + Rf, ey], ex + Math.max(Rf, sl) + 9 * S, true); D.dim([ex - Rf, ey], [ex + Rf, ey], ey + Math.max(...tops.map(p => p.r1)) + 10 * S, false, 1, "%%c<> FLANGE");
    D.text("TEXT", ex, ey + eb - 17 * S, 4, `VIEW ON BONNET END   SCALE 1:${S}`, 1);

    /* tables */
    const tx = 560, r = M.design.rate, dpS = r && r.s.dp ? n0(r.s.dp) : "nil", dpT = r ? n0(r.t.dp) : "-";
    let y = 572; y = D.table(tx, y, [96, 85, 85], [["DESIGN DATA", "SHELL SIDE", "TUBE SIDE"], ["Fluid", M.S.name, M.T.name], ["Flow per shell, kg/s", n0(M.S.m, 1), n0(M.T.m, 1)], ["Temperature in / out, °C", `${n0(M.S.tin)} / ${n0(M.S.tout)}${M.S.boil ? " (boiling)" : ""}`, `${n0(M.T.tin)} / ${n0(M.T.tout)}`], ["Design pressure, kPag", n0(M.pS), n0(M.pT)], ["Design temperature, °C", `${n0(M.tD)} / MDMT ${M.mdmt}`, `${n0(M.tD)} / MDMT ${M.mdmt}`], ["Pressure drop, kPa", dpS, dpT], ["Number of passes", M.boil ? "Divided flow" : "1", "2"], ["Corrosion allowance, mm", n0(MECH.CA, 1), n0(MECH.CA, 1)], ["Hydrotest pressure, kPag", n0(up(M.pS * 1.3, 10)), n0(up(M.pT * 1.3, 10))]], "", [1, 2]);
    y = D.table(tx, y - 4, [96, 170], [["PERFORMANCE", ""], ["Duty, all shells", `${n0(M.duty)} kW`], ["Shells", `${M.shells} (${M.parallel} in parallel, ${M.series} in series)`], ["Area needed / installed", `${n0(M.design.aReq, 1)} / ${n0(M.design.aInst, 1)} m2`], ["U design, fouled", `${n0(M.design.ud * 1000)} W/m2.K`], ["Mean temperature difference", `${n0(M.design.lm * M.design.F, 1)} °C (F = ${n0(M.design.F, 3)})`]], "");
    y = D.table(tx, y - 12, [13, 87, 16, 18, 20, 25, 37, 50], [["TAG", "SERVICE", "NPS", "SCH.", "CLASS", "VEL., m/s", "RHO V2", "REMARK"], ...N.map(n => [n.tag, n.service, String(n.nps), n.sch, String(n.cls), n0(n.v, 1), `${n0(n.rv2)} / ${n0(n.limit)}`, n.plate ? "Impingement plate" : n.twoPhase ? "Two-phase return" : ""])], "NOZZLES (rho v2 against its limit, kg/m.s2)", [2, 3, 4, 5, 6]);
    const thk = (a, t) => `${n0(a.calc, 1)} + ${n0(MECH.CA, 1)}`;
    y = D.table(tx, y - 12, [82, 46, 36, 102], [["PART", "CALCULATED, mm", "USED, mm", "RULE AND MATERIAL"], ["Shell", thk(M.shell), n0(M.shell.t, 1), `UG-27, TEMA min. ${n0(M.tMin, 1)}; SA-516-70N`], ["Shell cover", thk(M.coverT), n0(M.coverT.t, 1), "UG-32, 2:1 ellipsoidal; SA-516-70N"], ["Channel", thk(M.channel), n0(M.channel.t, 1), "UG-27; SA-516-70N"], ["Bonnet head", thk(M.headT), n0(M.headT.t, 1), "UG-32, 2:1 ellipsoidal; SA-516-70N"], ["Tubesheets (2)", `${n0(M.sheet.calc, 1)} + ${n0(2 * MECH.CA, 1)}`, n0(M.sheet.t), "TEMA RCB-7.13 bending; SA-350 LF2"], ["Tubes", `${M.tubes} off`, `${n0(M.tubeOd, 2)} OD`, `14 BWG x ${n0(M.L)} long; SA-179`], [M.cut === "vertical" ? "Support plates" : "Baffles, 25 % cut", `${M.nB} at ${n0(M.spacing)}`, n0(M.bT, 1), "TEMA R-4.4; carbon steel"], ["Tie rods", `${M.rods[0]} off`, n0(M.rods[1], 1), "TEMA R-4.7; carbon steel"], ["Body studs, channel / cover", `${M.studs.channel.n} / ${M.studs.cover.n} off`, `${M.studs.channel.nm} / ${M.studs.cover.nm} in.`, "SA-193 B7, 1.25 x pressure load"], ["Weight empty / full of water", "", "", `${n0(up(M.dry, 50))} / ${n0(up(M.full, 50))} kg, bundle ${n0(up(M.bundle, 50))} kg (estimate)`]], "PLATE AND BUNDLE (calculated + corrosion allowance)", [1, 2]);
    D.notes(tx, y - 12, "NOTES", ["1. Pressure parts to ASME BPVC Section VIII Div. 1 with S = 138 MPa and E = 1.0; TEMA class R.", "2. Sour service: NACE MR0175 / ISO 15156, normalised plate, stress relief after welding.", "3. Low-pressure side is designed for at least 10/13 of the high-pressure side (tube rupture).", "4. Nozzle flanges are ASME B16.5 weld neck. Body flanges, floating head, nozzle reinforcement and saddles are outline only.", "5. Vibration, external pressure and nozzle loads are not checked at this stage.", `6. Allow ${n0(up(M.L + 1500, 100))} mm clear at the bonnet end to pull the bundle.`]);
    return D;
  }

  /* ---------------------------------------------------------------- general arrangement: exhaust coil */
  function coilDrawing(C, info = {}) {
    const S = [10, 12.5, 15, 20, 25].find(s => (C.L + C.depth + 1000 + C.hdr.od) / s <= 385 && (C.W + 300) / s <= 235) || 30, D = Dxf(S), kf = S; D.detail = kf;
    const w = 0.35 * S, end = 150, H = C.W, ox = 34 * S + end + 60 + C.hdr.od + 220, oy = 535 * S - C.W - end; D.sheet({ title: "WHRU  Exhaust heat recovery coil", sub: "General arrangement, finned-tube coil in the turbine exhaust duct", no: "HR-WHRU-GA", date: info.date || "", rev: info.rev });
    // view on the face: tubes run across, gas flows into the page
    const X = v => ox + v, Y = v => oy + v, hx = C.hdr.od; D.rect("OUTLINE", X(0), Y(0), X(C.L), Y(H), w); D.rect("SUPPORTS", X(-end), Y(-end), X(C.L + end), Y(H + end), w);
    for (let i = 0; i < C.nT; i++) { const y = (i + 0.5) * C.pitch; D.line("TUBES", X(-end), Y(y - C.dOut / 2), X(C.L + end), Y(y - C.dOut / 2)); D.line("TUBES", X(-end), Y(y + C.dOut / 2), X(C.L + end), Y(y + C.dOut / 2)); D.line("BAFFLES", X(0), Y(y + C.finOd / 2), X(C.L), Y(y + C.finOd / 2)); D.line("BAFFLES", X(0), Y(y - C.finOd / 2), X(C.L), Y(y - C.finOd / 2)); }
    const nSup = Math.max(0, Math.ceil(C.L / 1500) - 1); for (let i = 1; i <= nSup; i++) D.rect("SUPPORTS", X(C.L * i / (nSup + 1) - 6), Y(0), X(C.L * i / (nSup + 1) + 6), Y(H), 0.2 * S);
    D.rect("NOZZLES", X(-end - 60 - hx), Y(-60), X(-end - 60), Y(H + 60), w); D.line("CENTRE", X(-end - 60 - hx / 2), Y(-200), X(-end - 60 - hx / 2), Y(H + 200)); D.rect("NOZZLES", X(-end - 60 - hx - 220), Y(H * 0.5 - hx / 2), X(-end - 60 - hx), Y(H * 0.5 + hx / 2), w);
    D.leader(X(-end - 60 - hx / 2), Y(H * 0.8), X(-end - 60 - hx / 2 + 4 * S), Y(H + end + 17 * S), "");
    D.text("TEXT", X(-end - 60 - hx / 2 + 3 * S), Y(H + end + 19 * S), 2.5, `HEADERS, NPS ${C.hdr.nps}`, 2); D.dim([X(0), Y(H)], [X(C.L), Y(H)], Y(H + end + 10 * S), false, 1, "<> FINNED LENGTH"); D.dim([X(-end), Y(H + end)], [X(C.L + end), Y(H + end)], Y(H + end + 19 * S), false, 1, "<> CASING"); D.dim([X(C.L), Y(0)], [X(C.L), Y(H)], X(C.L + end + 10 * S), true, 1, `<> (${C.nT} x ${n0(C.pitch, 1)})`);
    D.text("TEXT", X(C.L / 2), Y(-end - 12 * S), 4, `VIEW ON THE GAS INLET FACE   SCALE 1:${S}`, 1);
    // side view: gas flows left to right through the rows
    const sx = ox + C.L + end + 58 * S + end, sX = v => sx + v; D.rect("SUPPORTS", sX(-end), Y(-end), sX(C.depth + end), Y(H + end), w);
    for (let j = 0; j < C.rows; j++) for (let i = 0; i < C.nT; i++) { const y = (i + 0.5) * C.pitch + (j % 2 ? C.pitch / 2 : 0) - C.pitch / 4, x = C.pitch / 2 + j * C.rowP; D.circle("TUBES", sX(x), Y(y), C.dOut / 2); D.circle("BAFFLES", sX(x), Y(y), C.finOd / 2); }
    const ar = (x, y) => { D.line("DIMENSIONS", sX(x), Y(y), sX(x + 12 * S), Y(y)); D.solid("DIMENSIONS", [sX(x + 16 * S), Y(y)], [sX(x + 11 * S), Y(y + 1.6 * S)], [sX(x + 11 * S), Y(y - 1.6 * S)], [sX(x + 11 * S), Y(y - 1.6 * S)]); };
    [0.25, 0.5, 0.75].forEach(f => ar(-end - 20 * S, H * f)); D.text("TEXT", sX(-end - 20 * S), Y(H * 0.75 + 4 * S), 2.5, "EXHAUST"); D.text("TEXT", sX(-end - 20 * S), Y(H * 0.75 - 6 * S), 2.5, `${n0(C.loop.exhaustIn)} °C`); D.text("TEXT", sX(C.depth + end + 4 * S), Y(H * 0.5), 2.5, `${n0(C.loop.exhaustOut)} °C`);
    D.dim([sX(0), Y(0)], [sX(C.depth), Y(0)], Y(-end - 8 * S), false, 1, `<> (${C.rows} ROWS)`); D.dim([sX(-end), Y(H + end)], [sX(C.depth + end), Y(H + end)], Y(H + end + 10 * S), false, 1, "<> CASING");
    D.text("TEXT", sX(C.depth / 2), Y(-end - 20 * S), 4, `SIDE VIEW   SCALE 1:${S}`, 1);
    D.text("TEXT", sX(C.depth + end + 4 * S), Y(H - 6 * S), 2.5, "OIL IN"); D.text("TEXT", sX(-end) - 3 * S, Y(H + end - 6 * S), 2.5, "OIL OUT", 2);
    // fin detail, full size on paper
    const fx = 82 * S, fy = 125 * S, Kf = kf, F = v => v * Kf, len = 60; [1, -1].forEach(s => { D.fillRect(fx, fy + s * F(C.dIn / 2), fx + F(len), fy + s * F(C.dOut / 2)); D.poly("OUTLINE", [[fx, fy + s * F(C.dOut / 2)], [fx + F(len), fy + s * F(C.dOut / 2)]], false, w); D.poly("OUTLINE", [[fx, fy + s * F(C.dIn / 2)], [fx + F(len), fy + s * F(C.dIn / 2)]], false, w);
      const fp = 1000 / C.finN; for (let x = fp / 2; x < len; x += fp) D.fillRect(fx + F(x - C.finT / 2), fy + s * F(C.dOut / 2), fx + F(x + C.finT / 2), fy + s * F(C.finOd / 2), 8); });
    D.line("CENTRE", fx - 6 * S, fy, fx + F(len) + 6 * S, fy); D.dim([fx + F(len), fy - F(C.dOut / 2)], [fx + F(len), fy + F(C.dOut / 2)], fx + F(len) + 10 * S, true, Kf, `%%c${n0(C.dOut, 1)}`); D.dim([fx + F(len), fy - F(C.finOd / 2)], [fx + F(len), fy + F(C.finOd / 2)], fx + F(len) + 20 * S, true, Kf, `%%c${n0(C.finOd, 1)}`); D.dim([fx + F(500 / C.finN), fy + F(C.finOd / 2)], [fx + F(1500 / C.finN), fy + F(C.finOd / 2)], fy + F(C.finOd / 2) + 6 * S, false, Kf, n0(1000 / C.finN, 2));
    D.leader(fx + F(500 / C.finN), fy + F(C.dOut / 2 + C.finH * 0.6), fx + 4 * S, fy + F(C.finOd / 2) + 17 * S, `FINS ${n0(C.finT, 2)} THICK, ${n0(C.finH, 1)} HIGH`); D.text("TEXT", fx + F(len / 2), fy - F(C.finOd / 2) - 12 * S, 4, "FINNED TUBE   1:1", 1);
    // pitch detail
    const px = 290 * S, py = 100 * S, K2 = S / 2, pr = [[0, 0], [0, C.pitch], [C.rowP, C.pitch / 2]]; pr.forEach(p => { D.circle("TUBES", px + p[0] * K2, py + p[1] * K2, C.dOut / 2 * K2); D.circle("TUBES", px + p[0] * K2, py + p[1] * K2, C.dIn / 2 * K2); D.circle("BAFFLES", px + p[0] * K2, py + p[1] * K2, C.finOd / 2 * K2); });
    D.dim([px, py], [px, py + C.pitch * K2], px - C.finOd / 2 * K2 - 6 * S, true, K2, n0(C.pitch, 1)); D.dim([px, py + C.pitch * K2], [px + C.rowP * K2, py + C.pitch / 2 * K2], py + (C.pitch + C.finOd / 2) * K2 + 6 * S, false, K2, n0(C.rowP, 1)); D.text("TEXT", px + C.rowP / 2 * K2, py - C.finOd / 2 * K2 - 12 * S, 4, "TUBE PITCH   1:2", 1);
    const tx = 560, L = C.loop, k = C.coil; let y = 572;
    y = D.table(tx, y, [96, 85, 85], [["DESIGN DATA", "GAS SIDE", "TUBE SIDE"], ["Fluid", "Turbine exhaust", "Hot oil"], ["Flow, kg/s", n0(k.mGas, 1), n0(L.mOil, 1)], ["Temperature in / out, °C", `${n0(L.exhaustIn)} / ${n0(L.exhaustOut)}`, `${n0(L.ret)} / ${n0(L.supply)}`], ["Design pressure, kPag", "Duct pressure", n0(C.p)], ["Design temperature, °C", "510", n0(C.tD)], ["Velocity, m/s", `${n0(k.vMax, 1)} between tubes`, n0(C.v, 1)], ["Pressure drop, kPa", `${n0(k.dpCoil, 2)} + ${n0(engineOM().COIL.ductKpa, 1)} duct`, n0(C.dp)]], "", [1, 2]);
    y = D.table(tx, y - 4, [96, 170], [["PERFORMANCE", ""], ["Duty", `${n0(L.Q)} kW`], ["Finned surface needed / installed", `${n0(k.aReq)} / ${n0(k.area)} m2`], ["U on the finned surface", `${n0(k.uO, 1)} W/m2.K`], ["Fin efficiency", `${n0(k.etaF * 100)} %`], ["Oil film coefficient", `${n0(C.hi)} W/m2.K (${n0(engineOM().OPS.oilH * 1000)} used in the design)`], ["Oil film temperature, hottest", `${n0(L.filmT)} °C (limit ${n0(engineOM().OPS.oilFilmMax)} °C)`]], "");
    y = D.table(tx, y - 12, [82, 82, 102], [["PART", "SIZE", "MATERIAL AND RULE"], ["Tubes", `${C.tubes} off, ${n0(C.dOut, 1)} OD x ${n0(C.wall, 2)} wall`, `SA-210 A-1; needs ${n0(C.tReq, 1)} mm (UG-27 with allowance)`], ["Fins", `${n0(1000 / C.finN, 2)} pitch, ${n0(C.finT, 2)} x ${n0(C.finH, 1)}`, "Carbon steel, solid helical, welded"], ["Layout", `${C.nT} per row, ${C.rows} rows`, `${n0(C.pitch, 1)} staggered pitch`], ["Oil circuits", `${C.circuits} circuits, ${C.passes} passes each`, "Counter-flow: oil enters the coldest gas row"], ["Headers (2)", `NPS ${C.hdr.nps} Sch. ${C.hdr.sch}`, `SA-106 B; oil at ${n0(C.hdr.v, 1)} m/s`], ["Tube supports", `${nSup} intermediate`, "Every 1.5 m or less"], ["Oil held in the coil", `${n0(C.oilM3, 2)} m3`, ""], ["Finned tubes, weight", `${n0(up(C.kg, 50))} kg (estimate)`, ""]], "COIL");
    D.notes(tx, y - 12, "NOTES", ["1. Oil runs in counter-flow to the gas, so the coldest oil meets the coldest gas.", "2. An upstream diverter damper sends exhaust past the coil when the reboiler needs less heat.", "3. Isolation valves and leak detection are required: hot oil in the exhaust duct is a fire hazard.", "4. Confirm the exhaust back-pressure with the turbine maker.", "5. Casing, insulation, duct transitions and return bends are outline only, for the supplier to design."]);
    return D;
  }

  // Every drawing for one option: new exchangers first, then the coil.
  function drawings(option, streams, info = {}) {
    const out = [], L = option.loop;
    option.n.exchangers.filter(x => x.type === "recovery").forEach(x => { if (x.status === "Existing" || (option.status && option.status[x.id] === "Existing")) return; const M = mechanical(x, streams, L); if (M) out.push({ id: x.id, name: `HR-${x.id.replace(/[^A-Z0-9]/gi, "")}-GA.dxf`, title: M.title, mech: M, draw: () => exchangerDrawing(M, info) }); });
    if (option.coil && L) { const C = coilMech(option.coil, L); out.push({ id: "WHRU", name: "HR-WHRU-GA.dxf", title: "Exhaust heat recovery coil", mech: C, draw: () => coilDrawing(C, info) }); }
    return out;
  }
  const api = { MECH, PLATE, PIPE, FLANGE, RATING, RATING_T, flangeClass, temaShell, tieRods, baffleT, nozzle, tubeField, mechanical, coilMech, exchangerDrawing, coilDrawing, drawings, Dxf };
  if (typeof module === "object" && module.exports) module.exports = api;
  root.CadModel = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
