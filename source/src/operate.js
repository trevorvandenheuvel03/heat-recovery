/* ==========================================================================
   OPERABILITY MODEL (CHE 482/483)
   Checks that a heat-integrated design keeps working, not only that it saves
   energy at one design point:
     1. Hot-oil loop between the turbine-exhaust WHRU and the amine reboiler,
        sized against the amine heat-flux limit.
     2. Fouling allowance (TEMA design resistances) for every exchanger.
     3. Off-design rating of the network (required areas, e-NTU) at
        50, 75 and 100 % throughput, winter and summer, with bypass control.
     4. Turbine-trip response of the hot-oil loop and the fired backup.
     5. Control structure: one manipulated variable per controlled variable,
        with bypass sizes from the rating cases.
     6. Tube-rupture screening (API 521 10/13 rule).
     7. Total annualized cost vs dTmin (area and unit targets).
   ========================================================================== */
(function (root) {
  "use strict";

  const engine = () => root.CapstoneEngine || (typeof require === "function" ? require("./engine.js") : null);
  const finite = v => typeof v === "number" && Number.isFinite(v);
  const sum = a => a.reduce((t, v) => t + v, 0);

  // Design fouling resistances, m2.K/kW (TEMA RGP-T-2.4 typical values, converted from h.ft2.F/Btu)
  const FOUL = { gas: 0.176, amine: 0.352, glycol: 0.352, acidgas: 0.352, flue: 0.881, oil: 0.176, air: 0.176 };
  const SERVICE = { H1: "gas", H2: "gas", H3: "amine", H4: "acidgas", H5: "glycol", H6: "flue", C1: "amine", C2: "amine", C3: "glycol", C4: "glycol", C5: "gas", HU: "oil", CU: "air", OIL: "oil" };
  const SERVICE_NAME = { gas: "Natural gas", amine: "Amine solution", glycol: "TEG solution", acidgas: "Acid gas and steam", flue: "Natural gas flue gas", oil: "Hot oil (organic heat transfer fluid)", air: "Air" };
  // Screening pressures, kPa(g). Representative values; confirm against the plant P&IDs. The gas values are operating
  // pressures and set the gas density in the rating. Gas equipment is designed for 10 % more, so that a relief valve does
  // not simmer; the liquid values are design pressures already. The inlet gas (C5) is upstream of the inlet
  // compressor: 7,000 kPag at 130 °C from a 30 °C suction at 75 % efficiency and Cp 40 kJ/kmol.K is a ratio of 2.9, so 2,400 kPag.
  const PRESSURE = { H1: 7000, H2: 9500, H3: 1000, H4: 350, H5: 350, H6: 10, C1: 1000, C2: 350, C3: 700, C4: 350, C5: 2400, OIL: 1000 };
  const GAS_MARGIN = 0.10;     // design pressure of gas equipment above its operating pressure
  const designP = (svc, p) => svc === "gas" ? Math.round(p * (1 + GAS_MARGIN) * 1000) / 1000 : p;
  const OPS = {
    heatFluxMax: 25.2,      // kW/m2 = 8,000 Btu/h.ft2, conservative amine reboiler limit
    amineSkinMax: 149,      // C (300 F) conservative amine-side tube wall limit
    oilCp: 2.3,             // kJ/kg.K, organic heat transfer fluid near 150 C
    oilRho: 900,            // kg/m3
    oilH: 0.8,              // kW/m2.K film coefficient
    oilFilmMax: 340,        // C, check against the chosen fluid's data sheet
    loopDp: 250,            // kPa across the pump: 186 kPa calculated on the 3D layout for S2, plus about a third for fouling and cold oil
    pumpEff: 0.70,
    loopAllowance: 0.25,    // piping, expansion tank, oil inventory, controls as a fraction of loop equipment
    oilInventory: 15,       // m3 circulating, measured on the 3D layout (pipe 10.9, exchanger tubes and channels 2.4, coil and headers 1.6)
    metalFactor: 1.45,      // loop heat capacity multiplier: 27.7 t of pipe, coil and tubes against 13.4 t of oil
    whruExtraDt: 20,        // C added to dTmin on exhaust matches (kick-off constraint C1)
    reboilerT: 120,         // C, mean amine boiling temperature in the reboiler
    exponent: 0.8,          // film coefficient scales with flow^0.8
    bypassMargin: 0.10,     // control margin added to the largest bypass found in the rating cases
    returnMargin: 5,        // C above (process inlet + dTmin) for the oil return
    rateTol: 0.01,          // a rated duty within 1 % of the requirement counts as met (interval-area rounding)
  };
  const PUMP = { k1: 3.3892, k2: 0.0536, k3: 0.1538, fbm: 3.98 };  // Turton, centrifugal pump, shaft power 1 to 300 kW
  const TRIP_MODES = {
    pilot: { label: "Pilot lit", delay: 60, ramp: 0.15, standby: 0.005, note: "Burner pilot stays lit; main burner lights on demand" },
    minfire: { label: "Minimum fire", delay: 10, ramp: 0.25, standby: 0.10, note: "Burner held at 10 % fire; fastest response, costs fuel" },
    cold: { label: "Cold standby", delay: 300, ramp: 0.10, standby: 0, note: "Purge and light-off before firing (about 5 minutes)" },
  };

  const BOILING = new Set(["C2", "C4"]), AMINE = new Set(["C1", "C2"]);
  // Temperature profiles: the amine reboiler boils at one temperature (the 119 to 121 °C stream is a linearisation);
  // the TEG reboiler keeps its glide, because the glycol heats from about 150 to 204 °C as the water boils off.
  const ISO = new Set(["C2"]);
  const foulR = id => FOUL[SERVICE[id]] !== undefined ? FOUL[SERVICE[id]] : FOUL.gas;
  const fouledU = (u, hot, cold) => 1 / (1 / u + foulR(hot) + foulR(cold));

  function pumpCost(kw, cost) {
    const w = Math.min(300, Math.max(1, kw)), lg = Math.log10(w);
    return Math.pow(10, PUMP.k1 + PUMP.k2 * lg + PUMP.k3 * lg * lg) * PUMP.fbm * (cost.cepciNow / cost.cepciBase) * cost.fx;
  }

  /* ---------------------------------------------------------------- 1. hot-oil loop */
  function maxOilSupply(coldOut, hCold) {
    const u = 1 / (1 / OPS.oilH + 1 / hCold);
    return coldOut + OPS.heatFluxMax / u;
  }
  // Exhaust matches from the network are carried by a hot-oil loop: exhaust -> WHRU -> oil -> process.
  // A match whose process outlet is too hot for the oil supply stays as a direct exhaust coil.
  function hotOilLoop({ exchangers, streams, dTmin, supply, ret: retIn, cost, fouling }) {
    const E = engine(), by = new Map(streams.map(s => [s.id, s]));
    const exh = exchangers.filter(x => x.type === "recovery" && x.duty > 1e-6 && by.get(x.hot) && by.get(x.hot).soft);
    const serve = exh.filter(x => x.coldOut + dTmin <= supply + 1e-9), direct = exh.filter(x => !serve.includes(x));
    if (!serve.length) return null;
    // Return temperature: dTmin above the coldest process inlet on the loop plus a 5 °C margin, rounded up to 5 °C.
    const ret = finite(retIn) ? retIn : Math.ceil((Math.max(...serve.map(x => x.coldIn)) + dTmin + OPS.returnMargin) / 5) * 5;
    const ex = by.get(serve[0].hot), checks = [], tIn = ex.ts - sum(direct.map(x => x.duty)) / ex.cp;     // a direct coil sits first in the duct
    // The WHRU cold end must stay dTmin + 20 °C above the oil return; heat the network wanted below that is
    // not available through the loop and returns to the fired heaters (deficit).
    const Qnet = sum(serve.map(x => x.duty)), Qmax = Math.max(0, ex.cp * (tIn - (ret + dTmin + OPS.whruExtraDt)));
    const scale = Qnet > Qmax ? Qmax / Qnet : 1, Q = Qnet * scale, deficit = Qnet - Q;
    if (scale < 1) serve.forEach(x => { x.loopDuty = x.duty * scale; });
    const tOut = tIn - Q / ex.cp, rfW = fouling ? FOUL.flue + FOUL.oil : 0;
    const uW = 1 / (1 / ex.h + 1 / OPS.oilH), uWf = 1 / (1 / uW + rfW);
    const dW1 = tIn - supply, dW2 = tOut - ret, lmW = E.lmtd(dW1, dW2), aW = Q / (uWf * lmW), aWclean = Q / (uW * lmW);
    const filmT = supply + uW * dW1 / OPS.oilH;
    // One loop exchanger per process stream: network matches on the same cold stream are merged.
    const groups = new Map();
    serve.forEach(x0 => { const g = groups.get(x0.cold); const d = x0.loopDuty || x0.duty;
      if (!g) groups.set(x0.cold, { id: x0.id, ids: [x0.id], cold: x0.cold, duty: d, coldIn: x0.coldIn, coldOut: x0.coldOut });
      else { g.ids.push(x0.id); g.id = g.ids.join("/"); g.duty += d; g.coldIn = Math.min(g.coldIn, x0.coldIn); g.coldOut = Math.max(g.coldOut, x0.coldOut); } });
    const users = [...groups.values()].map(x => {
      const c = by.get(x.cold), u = 1 / (1 / OPS.oilH + 1 / c.h), rf = fouling ? FOUL.oil + foulR(x.cold) : 0, uf = 1 / (1 / u + rf);
      const d1 = supply - x.coldOut, d2 = ret - x.coldIn, lm = E.lmtd(d1, d2), flux = u * d1;
      return { id: x.id, ids: x.ids, cold: x.cold, duty: x.duty, coldIn: x.coldIn, coldOut: x.coldOut, hc: c.h, u, uf, rf, rfFull: FOUL.oil + foulR(x.cold), d1, d2, lm, area: x.duty / (uf * lm), areaClean: x.duty / (u * lm),
        flux, wall: x.coldOut + flux / c.h, maxSupply: maxOilSupply(x.coldOut, c.h) };
    });
    checks.push({ key: "whru", label: `WHRU: exhaust at least ${dTmin + OPS.whruExtraDt} °C above the oil at both ends`, pass: Math.min(dW1, dW2) >= dTmin + OPS.whruExtraDt - 0.5, value: Math.min(dW1, dW2), unit: "°C" });
    checks.push({ key: "film", label: `WHRU: oil film temperature at or below ${OPS.oilFilmMax} °C`, pass: filmT <= OPS.oilFilmMax, value: filmT, unit: "°C" });
    checks.push({ key: "dt", label: "Loop: supply at least 10 °C above return", pass: supply - ret >= 10 - 1e-9, value: supply - ret, unit: "°C" });
    users.forEach(r => {
      if (AMINE.has(r.cold)) checks.push({ key: "skin-" + r.id, label: `${r.id}: amine-side wall temperature at or below ${OPS.amineSkinMax} °C (300 °F)`, pass: r.wall <= OPS.amineSkinMax + 0.05, value: r.wall, unit: "°C" });
      checks.push({ key: "app-" + r.id, label: `${r.id}: oil at least ΔTmin (${dTmin} °C) above the process side at both ends`, pass: Math.min(r.d1, r.d2) >= dTmin - 0.5, value: Math.min(r.d1, r.d2), unit: "°C" });
      if (BOILING.has(r.cold)) checks.push({ key: "flux-" + r.id, label: `${r.id}: peak heat flux at or below ${OPS.heatFluxMax} kW/m² (8,000 Btu/h·ft²)`, pass: r.flux <= OPS.heatFluxMax + 0.05, value: r.flux, unit: "kW/m²" });
    });
    const mOil = Q / (OPS.oilCp * Math.max(supply - ret, 1e-6)), vOil = mOil / OPS.oilRho, pumpKw = vOil * OPS.loopDp / OPS.pumpEff;
    const cW = E.exchangerInstalledCost(aW, cost), cU = users.map(r => E.exchangerInstalledCost(r.area, cost)), cP = pumpCost(pumpKw, cost);
    const equip = cW.cost + sum(cU.map(c => c.cost)) + cP;
    return {
      Q, Qnet, deficit, exhaustIn: tIn, exhaustOut: tOut, exhaustCp: ex.cp, exhaustH: ex.h, rfW, supply, ret, uW, uWf, dW1, dW2, lmW, aW, aWclean, whruShells: cW.shells, filmT, users,
      direct: direct.map(x => x.id), mOil, vOil, m3h: vOil * 3600, pumpKw,
      costs: { whru: cW.cost, users: cU.map(c => c.cost), pump: cP, allowance: equip * OPS.loopAllowance }, equip, total: equip * (1 + OPS.loopAllowance),
      checks, ok: checks.every(c => c.pass), maxSupply: Math.min(...users.map(r => r.maxSupply)),
    };
  }

  /* ---------------------------------------------------------------- exchanger-by-exchanger design */
  // Each recovery match is one counter-current exchanger. Its temperatures come from energy balances along each
  // stream: on a hot stream the recovery units come first (hottest first), then the cooler; on a cold stream the
  // recovery units come first (coldest first), then the heater. Boiling streams (BOILING) are isothermal at their
  // target temperature, which is the conservative case for the approach. Shell-and-tube units use 3/4 in. OD tubes
  // on a 1 in. triangular pitch, 20 ft long, two tube passes; standard tube counts from Kern (1950), Table 9.
  const TUBE = { od: 0.01905, len: 6.096 }, A_TUBE = Math.PI * TUBE.od * TUBE.len;
  const KERN9 = [[8, 30], [10, 52], [12, 82], [13.25, 106], [15.25, 138], [17.25, 196], [19.25, 250], [21.25, 302], [23.25, 376],
    [25, 452], [27, 534], [29, 604], [31, 728], [33, 830], [35, 938], [37, 1044], [39, 1176]];
  const F_MIN = 0.8;
  // F for n shell passes and 2n tube passes (Bowman, Mueller and Nagle 1940).
  function fCorr(thi, tho, tci, tco, n) {
    const R = (thi - tho) / (tco - tci), P = (tco - tci) / (thi - tci);
    if (!(P > 0 && P < 1)) return NaN;
    if (Math.abs(R - 1) < 1e-6) {
      const p1 = P / (n - (n - 1) * P); if (!(p1 < 1)) return NaN;
      const den = Math.log((2 - p1 * (2 - Math.SQRT2)) / (2 - p1 * (2 + Math.SQRT2)));
      return den > 0 ? (p1 * Math.SQRT2 / (1 - p1)) / den : NaN;
    }
    if (1 - P * R <= 0) return NaN;
    const x = Math.pow((1 - P * R) / (1 - P), 1 / n), p1 = (x - 1) / (x - R), sq = Math.sqrt(R * R + 1);
    const a = 2 - p1 * (R + 1 - sq), b = 2 - p1 * (R + 1 + sq), c = (1 - p1) / (1 - R * p1);
    if (!(b > 0 && a / b > 0 && c > 0)) return NaN;
    return sq * Math.log(c) / ((R - 1) * Math.log(a / b));
  }
  // Turton et al. (2018) Table A.2 pressure factor for shell-and-tube units; the high-pressure fluid goes in the tubes.
  function fPress(pA, pB) {
    const hi = Math.max(pA, pB) / 100, lo = Math.min(pA, pB) / 100, lg = Math.log10;
    if (lo > 5) return Math.pow(10, 0.03881 - 0.11272 * lg(hi) + 0.08183 * lg(hi) * lg(hi));
    if (hi > 5) return Math.pow(10, -0.00164 - 0.00627 * lg(hi) + 0.0123 * lg(hi) * lg(hi));
    return 1;
  }
  function shellCost(area, shells, fP, cost) {      // installed (bare module), CAD
    if (!(area > 0) || !(shells > 0)) return 0;
    const a = Math.min(cost.aMax, Math.max(cost.aMin, area / shells)), lg = Math.log10(a);
    return Math.pow(10, cost.k1 + cost.k2 * lg + cost.k3 * lg * lg) * (1.63 + 1.66 * fP) * (cost.cepciNow / cost.cepciBase) * cost.fx * shells;
  }
  /* Thermal and hydraulic rating of a candidate bundle.
     Tube side: Gnielinski (Re >= 2300) or Sieder-Tate laminar; pressure drop with the Petukhov friction factor and four
     velocity heads per pass for the returns. Shell side: Kern's method, 25 % cut segmental baffles.
     Physical properties are typical mean values; they are inputs to confirm in the process simulation. */
  const TUBE_ID = 0.01483, TUBE_K = 45;                       // m (3/4 in. OD, 14 BWG), W/m.K carbon steel
  const PITCH = { pt: 0.0254, gap: 0.00635, de: 0.0185 };      // m; De = 0.73 in. for 3/4 in. tubes on 1 in. triangular pitch (Kern)
  const BAFFLES = [0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0];         // baffle spacing as a fraction of the shell ID (TEMA: 1/5 to 1)
  const DP_MAX = { gas: 50, liquid: 70 };                      // kPa allowable per side
  const V_MAX = { gas: 20, liquid: 3 };                        // m/s in the tubes
  const PROPS = {                                              // cp kJ/kg.K, rho kg/m3, mu Pa.s, k W/m.K
    gas: { cp: 40 / 18, mw: 18, z: 0.90, mu: 1.5e-5, k: 0.042, kind: "gas" },
    amine: { cp: 3.6, rho: 1000, mu: 1.4e-3, k: 0.42, kind: "liquid" },
    glycol: { cp: 2.3, rho: 1050, mu: 3.5e-3, k: 0.19, kind: "liquid" },
    oil: { cp: 2.3, rho: 900, mu: 1.6e-3, k: 0.115, kind: "liquid" },
  };
  const GAS_EFF = 0.75;                                        // compressor efficiency used to price gas-side pressure drop
  function fluid(svc, pKpag, tMean) {
    const p = PROPS[svc]; if (!p) return null;
    const rho = p.kind === "gas" ? (pKpag + 101.3) * p.mw / (p.z * 8.314 * (tMean + 273.15)) : p.rho;
    return { ...p, rho, pr: p.cp * 1000 * p.mu / p.k };
  }
  function tubeSide(m, f, tubes, nSer) {                       // m = kg/s per parallel path
    const at = tubes / 2 * Math.PI / 4 * TUBE_ID * TUBE_ID, v = m / (f.rho * at), Re = f.rho * v * TUBE_ID / f.mu, L = TUBE.len * 2;
    let Nu, fd;
    if (Re >= 2300) { fd = Math.pow(0.79 * Math.log(Re) - 1.64, -2); Nu = (fd / 8) * (Re - 1000) * f.pr / (1 + 12.7 * Math.sqrt(fd / 8) * (Math.pow(f.pr, 2 / 3) - 1)); }
    else { fd = 64 / Re; Nu = Math.max(3.66, 1.86 * Math.pow(Re * f.pr * TUBE_ID / TUBE.len, 1 / 3)); }
    const dp = (fd * L / TUBE_ID + 4 * 2) * f.rho * v * v / 2 / 1000 * nSer;
    return { v, Re, Nu, hi: Nu * f.k / TUBE_ID / 1000, h: Nu * f.k / TUBE_ID / 1000 * TUBE_ID / TUBE.od, dp };      // kW/m2.K; h on the outside area
  }
  function shellSide(m, f, shellIn, spacing, nSer) {
    const Ds = shellIn * 0.0254, B = spacing * Ds, as = Ds * PITCH.gap * B / PITCH.pt, G = m / as, v = G / f.rho, Re = G * PITCH.de / f.mu;
    const h = 0.36 * Math.pow(Re, 0.55) * Math.pow(f.pr, 1 / 3) * f.k / PITCH.de / 1000, ff = Math.exp(0.576 - 0.19 * Math.log(Re));
    const cross = Math.max(1, Math.round(TUBE.len / B)), dp = ff * G * G * cross * Ds / (2 * f.rho * PITCH.de) / 1000 * nSer;
    return { v, Re, h, dp, B, spacing, cross };
  }
  // side = { svc, m, p, t, h }: service, total mass flow, pressure, mean temperature, design film coefficient.
  function rateBundle(row, nSer, par, sT, sS, rf, need) {
    const wall = TUBE.od * Math.log(TUBE.od / TUBE_ID) / (2 * TUBE_K) * 1000, A = nSer * par * row[1] * A_TUBE;
    const ft = sT.phase ? null : fluid(sT.svc, sT.p, sT.t), fs = sS.phase ? null : fluid(sS.svc, sS.p, sS.t);
    const t = ft ? tubeSide(sT.m / par, ft, row[1], nSer) : { h: sT.h, dp: 0, v: null, Re: null };
    const tOk = !ft || (t.dp <= DP_MAX[ft.kind] && t.v <= V_MAX[ft.kind]);
    let best = null;
    (fs ? BAFFLES : [null]).forEach(b => {
      const s = fs ? shellSide(sS.m / par, fs, row[0], b, nSer) : { h: sS.h, dp: 0, v: null, Re: null, spacing: null };
      const uc = 1 / (1 / t.h + 1 / s.h + wall), ur = 1 / (1 / uc + rf), aRated = need.q / (ur * need.F * need.lm);
      const ok = tOk && (!fs || s.dp <= DP_MAX[fs.kind]) && A >= aRated && A >= need.aReq;
      const c = { t, s, uCalc: uc, uRated: ur, aRated, ok, A };
      if (!best || (ok && !best.ok) || (ok === best.ok && ok && uc > best.uCalc) || (!ok && !best.ok && s.dp < best.s.dp)) best = c;
    });
    return best;
  }
  function sizeExchanger({ q, thi, tho, tci, tco, hh, hc, rf, iso, pHot, pCold, cost, hot, cold }) {
    const E = engine(), d1 = thi - tco, d2 = tho - tci, lm = E.lmtd(d1, d2), u = 1 / (1 / hh + 1 / hc), ud = 1 / (1 / u + rf);
    let n = 1, F = iso ? 1 : fCorr(thi, tho, tci, tco, 1);
    while (!iso && !(F >= F_MIN) && n < 8) { n++; F = fCorr(thi, tho, tci, tco, n); }
    if (!(F > 0)) F = 1;     // no correction available (temperature cross): treated as true counter-current
    let aReq = q / (ud * F * lm); const fP = fPress(designP(hot && hot.svc, pHot), designP(cold && cold.svc, pCold));
    let par = 1, pick = null, rate = null, hydraulic = !!(hot && cold && (hot.m > 0 || hot.phase) && (cold.m > 0 || cold.phase || iso) && hot.svc !== "flue");
    if (hydraulic) {
      // the higher-pressure fluid goes in the tubes (cold side on a tie); cheapest standard bundle that passes every check
      const hotTube = pHot > pCold, sH = { ...hot, h: hh, p: pHot, t: (thi + tho) / 2 }, sC = { ...cold, h: hc, p: pCold, t: (tci + tco) / 2, phase: cold.phase || iso };
      const sT = hotTube ? sH : sC, sS = hotTube ? sC : sH;
      let best = null;
      // n shells in series is the fewest that keeps F at 0.8; more in series raises velocity, so up to three more are tried
      for (let ns = n; ns <= n + 3; ns++) {
        const Fn = iso ? 1 : ns === n ? F : fCorr(thi, tho, tci, tco, ns); if (!(Fn > 0)) continue;
        const need = { q, F: Fn, lm, aReq: q / (ud * Fn * lm) };
        for (let p = 1; p <= 12; p++) {
          const floor = shellCost(Math.max(need.aReq, 10 * ns * p), ns * p, fP, cost); if (best && floor > best.c) break;
          for (const row of KERN9) { if (ns * p * row[1] * A_TUBE < need.aReq) continue; const c = rateBundle(row, ns, p, sT, sS, rf, need); if (!c.ok) continue;
            const k = shellCost(c.A, ns * p, fP, cost); if (!best || k < best.c - 1e-6) best = { c: k, row, p, ns, F: Fn, aReq: need.aReq, r: c }; break; }
        }
      }
      if (best) { pick = best.row; par = best.p; n = best.ns; F = best.F; aReq = best.aReq; rate = { ...best.r, tubeFluid: hotTube ? "hot" : "cold", ok: true }; }
      else hydraulic = false;
    }
    if (!pick) {
      for (par = 1; par < 20 && !pick; par++) { const need = Math.ceil(aReq / (n * par) / A_TUBE); pick = KERN9.find(r => r[1] >= need) || null; if (pick) break; }
      if (!pick) pick = KERN9[KERN9.length - 1];
    }
    const shells = n * par, aInst = shells * pick[1] * A_TUBE;
    return { d1, d2, lm, u, ud, rf, F, nSeries: n, nParallel: par, shells, aReq, shellIn: pick[0], tubes: pick[1], aInst, excess: aInst / aReq - 1, fP, fBM: 1.63 + 1.66 * fP,
      cost: shellCost(aInst, shells, fP, cost), rate, hydraulic };
  }
  // Mass flow and phase of a stream for the rating. Boiling and condensing sides keep their design coefficient.
  const side = s => ({ svc: SERVICE[s.id], m: PROPS[SERVICE[s.id]] ? s.cp / PROPS[SERVICE[s.id]].cp : 0, phase: BOILING.has(s.id) || s.id === "H4" });
  // Shaft power needed to push the gas through the pressure drop the new exchangers add, kW.
  function gasDpPower(x, streams) {
    const d = x.design, r = d && d.rate; if (!r || x.existing) return 0;
    const by = new Map(streams.map(s => [s.id, s])), T = r.tubeFluid === "hot" ? x.hot : x.cold, S = r.tubeFluid === "hot" ? x.cold : x.hot;
    const one = (id, dp, t) => { const sd = side(by.get(id)); if (sd.svc !== "gas") return 0; return sd.m / fluid("gas", PRESSURE[id], t).rho * dp / GAS_EFF; };
    const tm = id => id === x.hot ? (x.hotIn + x.hotOut) / 2 : (x.coldIn + x.coldOut) / 2;
    return one(T, r.t.dp, tm(T)) + one(S, r.s.dp, tm(S));
  }
  // Process-gas heat into a boiling stream that the hot-oil loop already serves moves onto the loop: one reboiler
  // bundle instead of two, and no high-pressure gas inside a low-pressure reboiler (tube-rupture case).
  // Series order along a stream. On a hot stream the match serving the hottest cold target takes the hot end; on a
  // cold stream the coolest hot source preheats first. Ties (two matches on one pair) keep the synthesis interval order.
  function seriesOrder(by) {
    const tt = id => (by.get(id) || {}).tt ?? -1e9, ts = id => (by.get(id) || {}).ts ?? 1e9;
    return {
      hot: (a, b) => tt(b.cold) - tt(a.cold) || (b.hotIn ?? -1e9) - (a.hotIn ?? -1e9),
      cold: (a, b) => ts(a.hot) - ts(b.hot) || (a.coldIn ?? 1e9) - (b.coldIn ?? 1e9),
    };
  }
  // Temperatures by energy balance along each stream, matches in series in the order above, utilities at the end.
  function seriesTemps(network, streams) {
    const by = new Map(streams.map(s => [s.id, s])), X = network.exchangers, ord = seriesOrder(by);
    streams.forEach(s => {
      if (s.type === "hot") {
        let t = s.ts;
        [...X.filter(x => x.type === "recovery" && x.hot === s.id).sort(ord.hot), ...X.filter(x => x.type === "cooler" && x.hot === s.id)]
          .forEach(x => { x.hotIn = t; t -= x.duty / s.cp; x.hotOut = t; });
      } else {
        const iso = ISO.has(s.id); let t = s.ts;
        [...X.filter(x => x.type === "recovery" && x.cold === s.id).sort(ord.cold), ...X.filter(x => x.type === "heater" && x.cold === s.id)]
          .forEach(x => { x.coldIn = iso ? s.tt : t; t += x.duty / s.cp; x.coldOut = iso ? s.tt : t; x.boiling = iso; });
      }
    });
  }
  // The network, built from a short list of stream pairs read off the interval table (SF.MATCHES). Working down the list,
  // each exchanger takes the most heat its two streams, the approach at both ends and (through the oil) the exhaust allow.
  // A pair that cannot reach the smallest duty worth an exchanger is left out, unless the plant already has it.
  const LIMITS = { cold: "The cold stream is finished", hot: "The hot stream is used up", hotEnd: "Approach at the hot end", coldEnd: "Approach at the cold end", exhaust: "Oil return temperature limits the exhaust" };
  function matchNetwork({ streams, targets, dTmin, list, minDuty, existing, oilSupply, hotUtility, coldUtility }) {
    const by = new Map(streams.map(s => [s.id, s])), duty = s => s.cp * Math.abs(s.ts - s.tt), usedH = {}, usedC = {}, X = [], pairs = [], keep = new Set((existing || []).map(p => p.join("|")));
    const tag = (pre, n) => `${pre}-${String(n).padStart(2, "0")}`, pinch = targets.pinchShifted;
    list.forEach(([hid, cid, oil, note]) => {
      const h = by.get(hid), c = by.get(cid); if (!h || !c || !(h.cp > 0) || !(c.cp > 0) || !(duty(c) > 0)) return;
      const iso = ISO.has(cid), thi = h.ts - (usedH[hid] || 0) / h.cp, before = (usedC[cid] || 0) / c.cp, tci = iso ? c.tt : c.ts + before, need = dTmin + (h.soft ? OPS.whruExtraDt : 0);
      const lim = { cold: Math.max(0, duty(c) - (usedC[cid] || 0)), hot: Math.max(0, h.cp * (thi - h.tt)),
        hotEnd: oil ? (oilSupply - dTmin >= c.tt ? Infinity : c.cp * Math.max(0, oilSupply - dTmin - tci)) : iso ? (thi - tci >= need ? Infinity : 0) : c.cp * Math.max(0, thi - need - tci),
        coldEnd: oil ? Infinity : h.cp * Math.max(0, thi - tci - need),
        exhaust: oil ? h.cp * Math.max(0, thi - (Math.ceil((tci + dTmin + OPS.returnMargin) / 5 - 1e-9) * 5 + need)) : Infinity };
      const most = Math.min(...Object.values(lim)), set = Object.keys(lim).find(k => lim[k] <= most + 0.01), has = keep.has(`${hid}|${cid}`), q = most < 1 || (most < minDuty && !has) ? 0 : most;
      const pair = { hot: hid, cold: cid, oil: !!oil, note: note || "", most, set, q, unit: "", thi, tcLin: c.ts + before };
      pairs.push(pair); if (!q) return;
      usedH[hid] = (usedH[hid] || 0) + q; usedC[cid] = (usedC[cid] || 0) + q;
      pair.unit = tag("E", X.length + 1);
      const mid = c.ts + before + q / c.cp / 2 + dTmin / 2 + (c.dtc || 0);
      X.push({ key: `${hid}|${cid}`, id: pair.unit, type: "recovery", hot: hid, cold: cid, duty: q, region: !finite(pinch) ? "single" : mid >= pinch ? "above" : "below", hotIn: thi, hotOut: thi - q / h.cp, coldIn: tci, coldOut: iso ? tci : tci + q / c.cp, boiling: iso });
    });
    let nf = 0, nc = 0; const vented = [];
    streams.filter(s => s.type === "cold").forEach(s => { const q = duty(s) - (usedC[s.id] || 0); if (q < 0.5) return; const c0 = s.ts + (usedC[s.id] || 0) / s.cp; X.push({ key: `HU|${s.id}`, id: tag("F", ++nf), type: "heater", hot: "HU", cold: s.id, duty: q, area: 0, u: 0, region: !finite(pinch) ? "single" : (c0 + s.tt) / 2 + dTmin / 2 >= pinch ? "above" : "below" }); });
    streams.filter(s => s.type === "hot").forEach(s => { const q = duty(s) - (usedH[s.id] || 0); if (q < 0.5) return; if (s.soft) { vented.push({ hot: s.id, q }); return; } const h0 = s.ts - (usedH[s.id] || 0) / s.cp; X.push({ key: `${s.id}|CU`, id: tag("AC", ++nc), type: "cooler", hot: s.id, cold: "CU", duty: q, area: 0, u: 0, region: !finite(pinch) ? "single" : (h0 + s.tt) / 2 - dTmin / 2 >= pinch ? "above" : "below" }); });
    // fewest units for this problem: streams plus utilities less one, on each side of the pinch
    const on = streams.filter(s => s.cp > 0 && duty(s) > 0), rng = s => { const k = dTmin / 2 + (s.dtc || 0); return s.type === "hot" ? [s.tt - k, s.ts - k] : [s.ts + k, s.tt + k]; };
    const count = f => on.filter(f).length, min1 = finite(pinch) ? Math.max(0, count(s => rng(s)[1] > pinch + 1e-7) + (targets.qhMin > 1 ? 1 : 0) - 1) + Math.max(0, count(s => rng(s)[0] < pinch - 1e-7) + (targets.qcMin > 1 ? 1 : 0) - 1) : Math.max(0, on.length + (targets.qhMin > 1 ? 1 : 0) + (targets.qcMin > 1 ? 1 : 0) - 1);
    return { dTmin, targets, exchangers: X, pairs, vented, qh: sum(X.filter(x => x.type === "heater").map(x => x.duty)), qc: sum(X.filter(x => x.type === "cooler").map(x => x.duty)), recovery: sum(X.filter(x => x.type === "recovery").map(x => x.duty)), minUnitsTarget: min1, minDuty, hotUtility, coldUtility };
  }
  function designNetwork({ network, streams, base, dTmin, fouling, cost }) {
    const by = new Map(streams.map(s => [s.id, s])), X = network.exchangers, rfOn = fouling !== false;
    seriesTemps(network, streams);
    const baseDesign = new Map();
    (base.matches || []).filter(m => m.q > 0).forEach(m => { const h = by.get(m.hot), c = by.get(m.cold);
      baseDesign.set(`${m.hot}|${m.cold}`, sizeExchanger({ q: m.q, thi: h.ts, tho: m.hotOut, tci: c.ts, tco: m.coldOut, hh: h.h, hc: c.h,
        rf: rfOn ? foulR(m.hot) + foulR(m.cold) : 0, pHot: PRESSURE[m.hot] || 0, pCold: PRESSURE[m.cold] || 0, cost, hot: side(h), cold: side(c) })); });
    const credit = new Map([...baseDesign].map(([k, v]) => [k, v.aInst]));
    X.filter(x => x.type === "recovery").forEach(x => {
      const h = by.get(x.hot), c = by.get(x.cold), soft = h && h.soft;
      x.approachReq = dTmin + (soft ? OPS.whruExtraDt : 0);
      const d = sizeExchanger({ q: x.duty, thi: x.hotIn, tho: x.hotOut, tci: x.coldIn, tco: x.coldOut, hh: h.h, hc: c.h, iso: x.boiling,
        rf: rfOn ? foulR(x.hot) + foulR(x.cold) : 0, pHot: PRESSURE[x.hot] || 0, pCold: PRESSURE[x.cold] || 0, cost, hot: side(h), cold: side(c) });
      Object.assign(x, { design: d, minApproach: Math.min(d.d1, d.d2), approachOk: Math.min(d.d1, d.d2) >= x.approachReq - 0.05 });
      const k = `${x.hot}|${x.cold}`, have = credit.get(k) || 0;
      if (have > 0) {
        const need = Math.max(d.aReq, d.rate ? d.rate.aRated : 0), used = Math.min(have, need); credit.set(k, have - used);
        const extra = need - used;
        if (extra > Math.max(1, 0.05 * need)) {
          const add = sizeExchanger({ q: x.duty * extra / need, thi: x.hotIn, tho: x.hotOut, tci: x.coldIn, tco: x.coldOut, hh: h.h, hc: c.h, iso: x.boiling,
            rf: d.rf, pHot: PRESSURE[x.hot] || 0, pCold: PRESSURE[x.cold] || 0, cost,
            hot: { ...side(h), m: side(h).m * extra / need }, cold: { ...side(c), m: side(c).m * extra / need } });
          Object.assign(x, { existing: true, statusD: "Existing, enlarged", areaNew: add.aInst, costNew: add.cost, shellsNew: add.shells, areaDesign: have + add.aInst });
        } else Object.assign(x, { existing: true, statusD: "Existing", areaNew: 0, costNew: 0, shellsNew: 0, areaDesign: have });
      } else Object.assign(x, { existing: false, statusD: "New", areaNew: d.aInst, costNew: d.cost, shellsNew: d.shells, areaDesign: d.aInst });
      x.area = x.duty / (d.u * d.F * d.lm);      // clean area with the F correction
      x.u = d.u;
    });
    network.baseDesign = Object.fromEntries([...baseDesign].map(([k, v]) => [k, v.aInst]));
    return { baseDesign };
  }
  // Rigorous sizing of the loop's oil-heated users (horizontal thermosyphon, oil in the tubes, isothermal boiling)
  // replaces the loop's screening area. A thermosyphon uses the floating-head cost correlation; a kettle would cost more.
  function designLoopUsers(loop, streams, fouling, cost) {
    if (!loop) return loop;
    const by = new Map(streams.map(s => [s.id, s]));
    loop.users.forEach((r, i) => { const c = by.get(r.cold), iso = ISO.has(r.cold), tc = iso ? c.tt : null;
      const d = sizeExchanger({ q: r.duty, thi: loop.supply, tho: loop.ret, tci: iso ? tc : r.coldIn, tco: iso ? tc : r.coldOut, hh: OPS.oilH, hc: c.h, iso,
        rf: fouling !== false ? FOUL.oil + foulR(r.cold) : 0, pHot: PRESSURE.OIL, pCold: PRESSURE[r.cold] || 0, cost,
        hot: { svc: "oil", m: r.duty / (PROPS.oil.cp * Math.max(1, loop.supply - loop.ret)), phase: false }, cold: side(c) });
      Object.assign(r, { design: d, area: d.aReq, areaInst: d.aInst, d2: d.d2, lm: d.lm });
      if (iso) { r.coldIn = tc; r.coldOut = tc; }
      loop.costs.users[i] = d.cost; });
    loop.equip = loop.costs.whru + sum(loop.costs.users) + loop.costs.pump;
    loop.costs.allowance = loop.equip * OPS.loopAllowance; loop.total = loop.equip * (1 + OPS.loopAllowance);
    return loop;
  }

  // Heat a stream pair exchanges in each temperature interval: given by the hot side, taken by the cold side, and passed down.
  function pairIntervals(p, network, streams, q = p.q || p.most) {
    const by = new Map(streams.map(s => [s.id, s])), h = by.get(p.hot), c = by.get(p.cold), dT = network.dTmin;
    const part = (s, hi, lo, sg) => { const k = dT / 2 + (s.dtc || 0), H = hi - sg * k, L = lo - sg * k; return network.targets.intervals.map(v => Math.max(0, Math.min(H, v.hi) - Math.max(L, v.lo)) * s.cp); };
    const hot = part(h, p.thi, p.thi - q / h.cp, 1), cold = part(c, p.tcLin + q / c.cp, p.tcLin, -1); let run = 0;
    const down = hot.map((x, i) => (run += x - cold[i]));
    return { hotQ: hot, coldQ: cold, down, lowest: Math.min(...down), hotInts: hot.map((x, i) => x > 0.5 ? i + 1 : 0).filter(Boolean), coldInts: cold.map((x, i) => x > 0.5 ? i + 1 : 0).filter(Boolean) };
  }
  const matchTable = (network, streams) => (network.pairs || []).map(p => ({ ...p, why: p.q ? LIMITS[p.set] : p.most < 1 ? "No heat to exchange at this approach" : `Under ${network.minDuty} kW, not worth a new exchanger`, ...pairIntervals(p, network, streams) }));

  /* ---------------------------------------------------------------- WHRU finned coil */
  // Finned-tube coil in the turbine exhaust, hot oil inside the tubes, staggered equilateral pitch.
  // Gas side: Briggs and Young (1963) for heat transfer, Robinson and Briggs (1966) for pressure drop,
  // Schmidt approximation for annular fin efficiency. The pressure drop is reported as a design check
  // against the turbine maker's exhaust back-pressure limit.
  const COIL = {
    dOut: 0.0508, dIn: 0.0447,   // m, 2.0 in OD tube, 0.12 in wall
    finH: 0.0191, finT: 0.00127, // m, 0.75 in high, 0.05 in thick solid helical fins
    finN: 157.5,                  // fins per m (4 fins per inch; low density suits the low oil-side coefficient)
    pitch: 0.1016,                // m, 4.0 in equilateral triangular pitch
    kFin: 40, kWall: 45,          // W/m.K, carbon steel near 400 C
    gDesign: 8,                   // kg/m2.s gas mass velocity in the minimum free area (design choice)
    ductKpa: 0.5,                 // kPa allowance for diverter damper, transitions and added duct
    pAtm: 101.3, R: 287,
    gList: [4, 6, 8, 10, 12, 14],
  };
  function gasProps(tC) {
    const T = tC + 273.15;
    const mu = 1.716e-5 * Math.pow(T / 273.15, 1.5) * (273.15 + 110.4) / (T + 110.4);   // Sutherland, air
    const k = 0.0241 * Math.pow(T / 273.15, 0.81);                                         // W/m.K, air fit
    return { T, mu, k, pr: 0.70, rho: COIL.pAtm * 1000 / (COIL.R * T) };
  }
  function coilAt(loop, mGas, G) {
    const c = COIL, d = c.dOut, l = c.finH, t = c.finT, n = c.finN;
    const tm = (loop.exhaustIn + loop.exhaustOut) / 2, gp = gasProps(tm);
    const Re = G * d / gp.mu, s = 1 / n - t;
    const Nu = 0.134 * Math.pow(Re, 0.681) * Math.pow(gp.pr, 1 / 3) * Math.pow(s / l, 0.2) * Math.pow(s / t, 0.1134);
    const ho = Nu * gp.k / d;                                                               // W/m2.K
    const aFin = 2 * n * Math.PI / 4 * (Math.pow(d + 2 * l, 2) - d * d) + n * Math.PI * (d + 2 * l) * t;
    const aBare = Math.PI * d * (1 - n * t), aO = aFin + aBare, aI = Math.PI * c.dIn;    // m2 per m of tube
    const lc = l + t / 2, mF = Math.sqrt(2 * ho / (c.kFin * t)), ro = d / 2, re = ro + lc;
    const phi = (re / ro - 1) * (1 + 0.35 * Math.log(re / ro)), x = mF * ro * phi, etaF = Math.tanh(x) / x;
    const etaO = 1 - aFin / aO * (1 - etaF);
    const hi = OPS.oilH * 1000, rfo = FOUL.flue / 1000, rfi = FOUL.oil / 1000;
    const rWall = aO * Math.log(d / c.dIn) / (2 * Math.PI * c.kWall);
    const uO = 1 / (1 / (etaO * ho) + rfo + aO / aI * (1 / hi + rfi) + rWall);             // W/m2.K on outside area
    const lm = loop.lmW, aReq = loop.Q * 1000 / (uO * lm);
    const free = c.pitch - d - 2 * l * t * n, sigma = free / c.pitch;
    const aMin = mGas / G, aFace = aMin / sigma, side = Math.sqrt(aFace);
    const nT = Math.max(2, Math.round(side / c.pitch)), L = aMin / (nT * free);
    const perRow = nT * L * aO, rows = Math.max(2, Math.ceil(aReq / perRow - 1e-9));
    const vMax = G / gp.rho, f = 18.93 * Math.pow(Re, -0.316) * Math.pow(c.pitch / d, -0.927);
    const dpCoil = f * rows * G * G / gp.rho / 1000;                                          // kPa
    return { G, tm, rho: gp.rho, mu: gp.mu, kGas: gp.k, Re, Nu, ho, etaF, etaO, uO, lm, aReq, aPerM: aO, aI, nT, L, width: nT * c.pitch, rows,
      tubeM: rows * nT * L, area: rows * perRow, aFace: nT * c.pitch * L, vFace: mGas / gp.rho / (nT * c.pitch * L), vMax, f, dpCoil, dp: dpCoil + c.ductKpa };
  }
  function whruCoil(loop, derived) {
    if (!loop || !(loop.Q > 0)) return null;
    const mGas = derived && derived.exhaustKgS ? derived.exhaustKgS : loop.exhaustCp / 1.1;
    const wg = r => Object.assign(r, { inH2O: r.dp / 0.24909 });
    const design = wg(coilAt(loop, mGas, COIL.gDesign));
    const table = COIL.gList.map(G => wg(coilAt(loop, mGas, G)));
    // Oil film at the hottest tube: flux on the finned surface carried to the inside of the tube, at the design oil coefficient.
    design.filmT = loop.supply + design.uO * (loop.exhaustIn - loop.supply) * design.aPerM / design.aI / (OPS.oilH * 1000);
    loop.filmT = design.filmT; const ck = loop.checks.find(c => c.key === "film"); ck.value = design.filmT; ck.pass = design.filmT <= OPS.oilFilmMax; loop.ok = loop.checks.every(c => c.pass);
    return Object.assign(design, { mGas, table, modelArea: loop.aW, basis: COIL });
  }

  /* ---------------------------------------------------------------- exergy (second law) */
  // Dead state 15 °C. Fuel exergy = 1.04 x LHV (Szargut; Kotas). Losses by place: fired heaters (combustion and
  // heat transfer), recovery exchangers and the hot-oil loop (T0 x entropy generated), air coolers (heat rejected
  // to ambient plus fan power), and exhaust leaving the stack.
  const XD = { t0: 15, phi: 1.04 };
  const xK = t => t + 273.15, X0 = () => xK(XD.t0);
  const xTm = (a, b) => { const A = xK(a), B = xK(b); return Math.abs(A - B) < 1e-6 ? A : (A - B) / Math.log(A / B); };
  const xQ = (q, a, b) => q * (1 - X0() / xTm(a, b));
  const xFlow = (cp, t) => { const T = xK(t), T0 = X0(); return T <= T0 ? 0 : cp * ((T - T0) - T0 * Math.log(T / T0)); };
  function heatUnits(m, id) {
    const E = engine(), duty = x => x.cp * Math.abs(x.ts - x.tt);
    if (id === "S1" || id === "S2") {
      const o = m[id];
      return { streams: id === "S2" ? m.streams : m.proc, units: o.n.exchangers.filter(x => x.duty >= 1).map(x => ({ id: x.id, type: x.type, hot: x.hot, cold: x.cold, duty: x.duty, hi: x.hotIn, ho: x.hotOut, ci: x.coldIn, co: x.coldOut })) };
    }
    const b = id === "A" ? m.base : m.S4.base, ss = id === "A" ? m.streams : m.S4.streams, by = new Map(ss.map(x => [x.id, x])), units = [];
    let k = 0, nh = 0, nc = 0;
    b.matches.filter(x => x.q > 0).forEach(x => { k++; const h = by.get(x.hot), c = by.get(x.cold); units.push({ id: "X-0" + k, type: "recovery", hot: x.hot, cold: x.cold, duty: x.q, hi: h.ts, ho: x.hotOut, ci: c.ts, co: x.coldOut }); });
    const rin = sid => units.filter(u => u.cold === sid).reduce((a, u) => a + u.duty, 0), rout = sid => units.filter(u => u.hot === sid).reduce((a, u) => a + u.duty, 0);
    ss.filter(x => x.type === "cold").forEach(x => { const q = duty(x) - rin(x.id); if (q > 1) { nh++; const r = units.find(u => u.cold === x.id); units.push({ id: "F-0" + nh, type: "heater", hot: "HU", cold: x.id, duty: q, ci: r ? r.co : x.ts, co: x.tt }); } });
    ss.filter(x => x.type === "hot").forEach(x => { const q = duty(x) - rout(x.id); if (q <= 1 || x.soft) return; nc++; const r = units.find(u => u.hot === x.id); units.push({ id: "AC-0" + nc, type: "cooler", hot: x.hot || x.id, cold: "CU", duty: q, hi: r ? r.ho : x.ts, ho: x.tt }); });
    return { streams: ss, units };
  }
  function exergy(m, id) {
    const o = id === "A" ? m.A : m[id], hu = heatUnits(m, id), eta = m.econIn.heaterEfficiency, fanF = m.econIn.fanFactor, T0 = X0();
    const L = id === "S2" && o.loop ? o.loop : null, served = new Set(L ? L.users.flatMap(r => r.ids) : []), ex = m.exhaust;
    const parts = { fired: 0, stack: 0, air: 0, rec: 0, loop: 0 }, rows = [];
    let fuel = 0, elec = 0, exhDuty = 0;
    // A stream that boils at one temperature is taken at that temperature everywhere, so the balance closes exactly.
    hu.streams = hu.streams.map(s => ISO.has(s.id) ? { ...s, iso: s.tt } : s); const isoT = new Map(hu.streams.filter(s => s.iso !== undefined).map(s => [s.id, s.iso]));
    hu.units = hu.units.map(u => isoT.has(u.cold) ? { ...u, ci: isoT.get(u.cold), co: isoT.get(u.cold) } : u);
    // rows: [place, unit, kind, Q kW, hot in, hot out, cold in, cold out, CP, loss]
    hu.units.forEach(u => {
      if (!(u.duty >= 1)) return;
      if (u.type === "heater") { const f = u.duty / eta * XD.phi, l = f - xQ(u.duty, u.ci, u.co); fuel += f; parts.fired += l; rows.push(["fired", u.id, "heater", u.duty, "", "", u.ci, u.co, "", l, u.cold]); return; }
      if (u.type === "cooler") { const fan = u.duty * fanF, l = xQ(u.duty, u.hi, u.ho) + fan; elec += fan; parts.air += l; rows.push(["air", u.id, "cooler", u.duty, u.hi, u.ho, "", "", "", l, u.hot]); return; }
      if (served.has(u.id)) return;
      if (ex && u.hot === ex.id) exhDuty += u.duty;
      const l = T0 * u.duty * (1 / xTm(u.ci, u.co) - 1 / xTm(u.hi, u.ho)); parts.rec += l; rows.push(["rec", u.id, "exchange", u.duty, u.hi, u.ho, u.ci, u.co, "", l, u.hot + ">" + u.cold]);
    });
    if (L) {
      const w = T0 * L.Q * (1 / xTm(L.ret, L.supply) - 1 / xTm(L.exhaustIn, L.exhaustOut)); parts.loop += w; rows.push(["loop", "WHRU", "exchange", L.Q, L.exhaustIn, L.exhaustOut, L.ret, L.supply, "", w, "H6>oil"]);
      L.users.forEach(r => { const l = T0 * r.duty * (1 / xTm(r.coldIn, r.coldOut) - 1 / xTm(L.ret, L.supply)); parts.loop += l; rows.push(["loop", r.id, "exchange", r.duty, L.supply, L.ret, r.coldIn, r.coldOut, "", l, "oil>" + r.cold]); });
      elec += L.pumpKw; parts.loop += L.pumpKw; rows.push(["loop", "P-01", "power", L.pumpKw, "", "", "", "", "", L.pumpKw, "pump"]);
      exhDuty += L.Q;
    }
    { const dp = (id === "S1" || id === "S2") ? o.n.exchangers.reduce((t, x) => t + (x.dpKw || 0), 0) : 0;
      if (dp > 0) { elec += dp; parts.rec += dp; rows.push(["rec", "Gas ΔP", "power", dp, "", "", "", "", "", dp, "compression"]); } }
    const tStack = ex ? ex.ts - exhDuty / ex.cp : null;
    if (ex) { parts.stack = xFlow(ex.cp, tStack); rows.push(["stack", "Stack", "stack", ex.cp * (tStack - XD.t0), tStack, XD.t0, "", "", ex.cp, parts.stack, ex.id]); }
    const procHot = hu.streams.filter(x => x.type === "hot" && !x.soft), cold = hu.streams.filter(x => x.type === "cold");
    const hotIn = procHot.reduce((a, x) => a + xQ(x.cp * (x.ts - x.tt), x.ts, x.tt), 0), exhIn = ex ? xFlow(ex.cp, ex.ts) : 0;
    const out = cold.reduce((a, x) => a + xQ(x.cp * (x.tt - x.ts), x.iso ?? x.ts, x.iso ?? x.tt), 0);
    const lost = Object.values(parts).reduce((a, v) => a + v, 0), input = fuel + elec + hotIn + exhIn;
    return { id, parts, rows, fuel, elec, hotIn, exhIn, out, lost, input, psi: input > 0 ? out / input : 0, residual: input - out - lost, tStack };
  }

  /* ---------------------------------------------------------------- as-built units */
  // Every new recovery exchanger of S1 or S2 with the data needed to rate it off-design.
  function unitsFor(m, id) {
    const o = m[id]; if (!o || !o.n) return { units: [], loop: null };
    const by = new Map(m.streams.map(s => [s.id, s])), loop = o.loop || null, served = new Set(loop ? loop.users.flatMap(r => r.ids) : []);
    const units = o.n.exchangers.filter(x => x.type === "recovery" && x.duty > 1 && !served.has(x.id)).map(x => {
      const h = by.get(x.hot), c = by.get(x.cold), uc = 1 / (1 / h.h + 1 / c.h), rf = o.fouling ? foulR(x.hot) + foulR(x.cold) : 0;
      return { id: x.id, hot: x.hot, cold: x.cold, Q: x.duty, thi: x.hotIn, tho: x.hotOut, tci: x.coldIn, tco: x.coldOut, hh: h.h, hc: c.h, uc, rf,
        // Rated on the required area (F folded in, installed margin not credited, so off-design capability is conservative).
        rfFull: foulR(x.hot) + foulR(x.cold), area: x.design ? x.duty / (x.design.ud * x.design.lm) : (x.areaDesign || x.area),
        areaClean: x.design ? x.duty / (x.design.u * x.design.lm) : x.area, lm: x.design ? x.design.lm : x.duty / (uc * x.area), direct: !!h.soft };
    });
    return { units, loop };
  }

  /* ---------------------------------------------------------------- 3. off-design rating */
  function epsCounter(ntu, cr) {
    if (!(ntu > 0)) return 0;
    if (cr < 1e-9) return 1 - Math.exp(-ntu);
    if (Math.abs(1 - cr) < 1e-6) return ntu / (1 + ntu);
    const e = Math.exp(-ntu * (1 - cr));
    return (1 - e) / (1 - cr * e);
  }
  // One exchanger at throughput f, rated relative to its design point: UA = UA_design x U(f, condition) / U_design,
  // with UA_design = Q / LMTD of the unit's terminal temperatures, so the design case reproduces the design duty.
  // Inlet temperatures are held at design; both film coefficients scale with f^0.8; "fouled" means the full TEMA resistance.
  function rateUnit(u, f, clean, need) {
    const ch = f * u.Q / Math.max(u.thi - u.tho, 1e-6), cc = f * u.Q / Math.max(u.tco - u.tci, 1e-6);
    const d1 = u.thi - u.tco, d2 = u.tho - u.tci, lm = d1 > 0.01 && d2 > 0.01 ? engine().lmtd(d1, d2) : u.lm;
    const film = 1 / u.hh + 1 / u.hc, U = 1 / (film * Math.pow(f, -OPS.exponent) + (clean ? 0 : u.rfFull)), Ud = 1 / (film + u.rf);
    const UA = u.Q / lm * U / Ud, cmin = Math.min(ch, cc), cmax = Math.max(ch, cc), ntu = UA / cmin, eps = epsCounter(ntu, cmin / cmax);
    const cap = eps * cmin * (u.thi - u.tci), req = need === undefined ? f * u.Q : need;
    return { id: u.id, hot: u.hot, cold: u.cold, f, clean, ch, cc, U, UA, ntu, cr: cmin / cmax, eps, cap, req, margin: req > 1 ? cap / req - 1 : null,
      bypass: req > 1 && cap > 0 ? Math.max(0, 1 - req / cap) : (req <= 1 ? 1 : 0), short: req - cap > OPS.rateTol * req ? req - cap : 0 };
  }
  // Hot-oil loop at throughput f: oil pump at constant speed, supply temperature held at set point by the WHRU diverter.
  function rateLoop(loop, f, clean) {
    if (!loop) return null;
    const cOil = loop.mOil * OPS.oilCp, S = loop.supply;
    const rUser = loop.users.map(r => {
      const share = r.duty / loop.Q, ch = cOil * share, cc = f * r.duty / Math.max(r.coldOut - r.coldIn, 1e-6);
      const U = 1 / (1 / OPS.oilH + Math.pow(f, -OPS.exponent) / r.hc + (clean ? 0 : r.rfFull)), Ud = 1 / (1 / OPS.oilH + 1 / r.hc + r.rf);
      const UA = r.duty / r.lm * U / Ud, cmin = Math.min(ch, cc), cmax = Math.max(ch, cc), eps = epsCounter(UA / cmin, cmin / cmax);
      const cap = eps * cmin * (S - r.coldIn), req = f * r.duty;
      return { id: r.id, U, UA, eps, cap, req, bypass: cap > 0 ? Math.max(0, 1 - req / cap) : 0, short: req - cap > OPS.rateTol * req ? req - cap : 0, flux: U * (S - r.coldOut) };
    });
    const req = sum(rUser.map(r => Math.min(r.req, r.cap))), ret = S - req / cOil;
    const ch = f * loop.exhaustCp, Uw = 1 / (Math.pow(f, -OPS.exponent) / loop.exhaustH + 1 / OPS.oilH + (clean ? 0 : FOUL.flue + FOUL.oil)), Uwd = 1 / (1 / loop.exhaustH + 1 / OPS.oilH + loop.rfW);
    const UAw = loop.Q / loop.lmW * Uw / Uwd, cmin = Math.min(ch, cOil), cmax = Math.max(ch, cOil), eps = epsCounter(UAw / cmin, cmin / cmax), cap = eps * cmin * (loop.exhaustIn - ret);
    const reqW = req;
    return { users: rUser, ret, whru: { U: Uw, UA: UAw, eps, cap, req: reqW, divert: cap > 0 ? Math.max(0, 1 - reqW / cap) : 0, short: reqW - cap > OPS.rateTol * reqW ? reqW - cap : 0 },
      stack: loop.exhaustIn - Math.min(reqW, cap) / ch, maxFlux: Math.max(...rUser.map(r => r.flux)) };
  }
  function rate(m, id, f, season, clean) {
    const o = m[id], { units, loop } = unitsFor(m, id), summer = season === "summer";
    const rows = units.map(u => rateUnit(u, f, clean, summer && u.cold === "C5" ? 0 : undefined));
    const lp = rateLoop(loop, f, clean);
    const heaters = o.n.exchangers.filter(x => x.type === "heater"), coolers = o.n.exchangers.filter(x => x.type === "cooler");
    const firedDesign = sum(heaters.filter(x => !(summer && x.cold === "C5")).map(x => x.duty)) * f;
    const short = sum(rows.map(r => r.short)) + (lp ? sum(lp.users.map(r => r.short)) + lp.whru.short : 0);
    const c5Idle = summer ? sum(units.filter(u => u.cold === "C5").map(u => u.Q)) * f : 0;
    const deficit = loop ? loop.deficit * f : 0;
    return { f, season, clean, rows, loop: lp, fired: firedDesign + deficit + short, firedDesign: firedDesign + deficit, short, cooler: sum(coolers.map(x => x.duty)) * f + c5Idle, coolerExtra: c5Idle,
      maxBypass: Math.max(0, ...rows.filter(r => r.req > 1).map(r => r.bypass)), met: short < 1 };
  }
  function operatingRange(m, id) {
    if (!m[id] || !m[id].n) return null;
    const cases = [];
    ["winter", "summer"].forEach(season => [1, 0.75, 0.5].forEach(f => [false, true].forEach(clean => cases.push(rate(m, id, f, season, clean)))));
    const bypass = {}, divert = { max: 0 }, coolerDesign = sum(m[id].n.exchangers.filter(x => x.type === "cooler").map(x => x.duty));
    cases.forEach(c => {
      c.rows.forEach(r => { if (r.req > 1) bypass[r.id] = Math.max(bypass[r.id] || 0, r.bypass); });
      if (c.loop) { divert.max = Math.max(divert.max, c.loop.whru.divert); c.loop.users.forEach(r => { bypass[r.id] = Math.max(bypass[r.id] || 0, r.bypass); }); }
    });
    const summerFull = cases.find(c => c.season === "summer" && c.f === 1 && !c.clean);
    return { cases, bypass, divert: divert.max, met: cases.every(c => c.met), coolerDesign, coolerSummer: summerFull ? summerFull.cooler : coolerDesign,
      maxFlux: Math.max(0, ...cases.filter(c => c.loop).map(c => c.loop.maxFlux)) };
  }

  /* ---------------------------------------------------------------- 4. turbine trip */
  function trip(m, mode, opts = {}) {
    const o = m.S2, loop = o && o.loop; if (!loop) return null;
    const md = TRIP_MODES[mode] || TRIP_MODES.pilot;
    const c2 = m.streams.find(s => s.id === "C2"), Qdem = c2.cp * (c2.tt - c2.ts);
    const onC2 = o.n.exchangers.filter(x => x.cold === "C2" && x.duty > 1);
    const loopQ = sum(loop.users.filter(r => r.cold === "C2").map(r => r.duty));
    const compQ = sum(onC2.filter(x => x.type === "recovery" && (x.hot === "H1" || x.hot === "H2")).map(x => x.duty));
    const otherQ = Math.max(0, Qdem - loopQ - compQ - sum(onC2.filter(x => x.type === "heater").map(x => x.duty)));
    const firedQ = sum(onC2.filter(x => x.type === "heater").map(x => x.duty));
    const Tm0 = (loop.supply + loop.ret) / 2, UA = loopQ / Math.max(Tm0 - OPS.reboilerT, 1), C = OPS.oilInventory * OPS.oilRho * OPS.oilCp * OPS.metalFactor;
    const dt = 1, horizon = opts.horizon || 1800, lost = opts.lostCompression !== false;
    let T = Tm0, qb = Math.max(firedQ, md.standby * Qdem), shortGJ = 0, below95 = 0, minPct = 1, recover = null;
    const series = [];
    for (let t = 0; t <= horizon; t += dt) {
      const qLoop = Math.max(0, UA * (T - OPS.reboilerT)), qComp = lost ? 0 : compQ;
      const need = Math.max(0, Qdem - qLoop - qComp - otherQ);
      if (t >= md.delay) { const step = md.ramp * Qdem / 60 * dt; qb = qb < need ? Math.min(need, qb + step) : Math.max(need, qb - step); }
      qb = Math.min(Qdem, qb);
      const del = qLoop + qComp + otherQ + qb, pct = Math.min(1, del / Qdem);
      if (t % 10 === 0) series.push({ t, qLoop, qBackup: qb, delivered: del, pct, T });
      minPct = Math.min(minPct, pct); if (pct < 0.95) below95 += dt;
      if (recover === null && t > 0 && pct >= 0.99 && minPct < 0.99) recover = t;
      shortGJ += Math.max(0, Qdem - del) * dt / 1e6;
      T -= qLoop * dt / C;
    }
    const kjPerL = m.basis.steamRatio * m.basis.steamLatent, underM3 = shortGJ * 1e6 / kjPerL / 1000, amineM3H = m.derived.amineM3H;
    const standby = md.standby * Qdem, standbyGJ = standby * m.econIn.hours * 0.0036 / m.econIn.heaterEfficiency;
    const carbon = engine().carbonPriceForYear(m.econIn.startYear, m.econIn.carbonSchedule) * m.econIn.carbonRealization;
    return { mode, label: md.label, note: md.note, delay: md.delay, ramp: md.ramp, Qdem, loopQ, compQ, firedQ, otherQ, tau: C / UA, inventoryKjK: C, UA, series, minPct, below95, shortGJ, recover,
      underM3, underMin: amineM3H > 0 ? underM3 / amineM3H * 60 : null, standbyKw: standby, standbyGJ, standbyCost: standbyGJ * (m.econIn.gasPrice + m.econIn.emissionFactor * carbon) };
  }

  /* ---------------------------------------------------------------- 5. control structure */
  function controlStructure(m, id, range) {
    const o = m[id]; if (!o || !o.n) return null;
    const { units, loop } = unitsFor(m, id), rows = [], bp = range ? range.bypass : {};
    const size = uid => Math.min(1, Math.ceil(((bp[uid] || 0) + OPS.bypassMargin) * 20) / 20);
    const heatU = new Map(o.n.exchangers.filter(x => x.type === "heater" && x.duty > 1).map(x => [x.cold, x.id]));
    const coolU = new Map(o.n.exchangers.filter(x => x.type === "cooler" && x.duty > 1).map(x => [x.hot, x.id]));
    const heat = { has: k => heatU.has(k) }, cool = { has: k => coolU.has(k) };
    const lastOn = (sid, side) => units.filter(u => u[side] === sid).sort((a, b) => side === "cold" ? b.tco - a.tco : a.tho - b.tho)[0];
    if (loop) {
      rows.push({ cv: "Hot-oil supply temperature", stream: "Loop", mv: "WHRU exhaust diverter damper", kind: "Damper", size: Math.min(1, Math.ceil(((range ? range.divert : 0) + OPS.bypassMargin) * 20) / 20), why: "Keeps the oil below the heat-flux limit at every load" });
      rows.push({ cv: "Hot-oil loop pressure", stream: "Loop", mv: "Expansion tank nitrogen blanket", kind: "Pressure", size: null, why: "Holds the loop above the oil's vapour pressure" });
    }
    m.streams.forEach(s => {
      if (s.soft || s.cp <= 0) return;
      if (s.type === "cold") {
        const servedByLoop = loop && loop.users.some(r => r.cold === s.id);
        if (s.id === "C2" && servedByLoop) rows.push({ cv: "Regenerator overhead temperature", stream: s.id, mv: heat.has(s.id) ? `${heatU.get(s.id)} fired reboiler firing (trim)` : "Hot-oil 3-way valve at the reboiler", kind: heat.has(s.id) ? "Utility" : "3-way valve", size: heat.has(s.id) ? null : size(loop.users.find(r => r.cold === s.id).id), why: "Follows the stripping steam from the reboiler; the bottoms temperature is fixed by the column pressure" });
        else if (heat.has(s.id)) rows.push({ cv: `${s.id} outlet temperature`, stream: s.id, mv: `${heatU.get(s.id)} fuel valve`, kind: "Utility", size: null, why: "Utility exchanger is last on the stream and absorbs disturbances" });
        else { const u = lastOn(s.id, "cold"); if (u) rows.push({ cv: `${s.id} outlet temperature`, stream: s.id, mv: `Bypass around ${u.id}`, kind: "Bypass", size: size(u.id), unit: u.id, why: "No utility on this stream, so a bypass is the only handle" }); }
      } else {
        if (cool.has(s.id)) rows.push({ cv: `${s.id} outlet temperature`, stream: s.id, mv: `${coolU.get(s.id)} fan speed or louvres`, kind: "Utility", size: null, why: "Utility exchanger is last on the stream" });
        else { const u = lastOn(s.id, "hot"); if (u) rows.push({ cv: `${s.id} outlet temperature`, stream: s.id, mv: `Bypass around ${u.id}`, kind: "Bypass", size: size(u.id), unit: u.id, why: "No cooler on this stream, so a bypass is the only handle" }); }
      }
    });
    const cvs = rows.length, mvs = new Set(rows.map(r => r.mv)).size;
    return { rows, cvs, mvs, ok: mvs >= cvs };
  }

  /* ---------------------------------------------------------------- 6. tube rupture */
  function tubeRupture(m, id) {
    const { units, loop } = unitsFor(m, id), out = [];
    const nm = sid => { const st = m.streams.find(x => x.id === sid); return st ? `${sid} ${st.name.replace(/ \(via WHRU \/ hot-oil loop\)/, "")}` : sid; };
    const row = (unit, a, aName, b, bName, note) => {
      const pa = designP(SERVICE[a], PRESSURE[a]), pb = designP(SERVICE[b], PRESSURE[b]); if (!finite(pa) || !finite(pb)) return;
      const hp = Math.max(pa, pb), lp = Math.min(pa, pb), ratio = lp / hp, credible = ratio < 10 / 13 - 1e-9;
      out.push({ unit, hpSide: pa >= pb ? aName : bName, lpSide: pa >= pb ? bName : aName, hp, lp, ratio, credible, need: Math.ceil(hp * 10 / 13 / 10) * 10, note });
    };
    if (loop) {
      row("WHRU", "H6", nm("H6"), "OIL", "Hot-oil loop", "Oil leaks into hot exhaust: fire case, not a pressure case. Needs leak detection, WHRU isolation and a fire-rated duct.");
      loop.users.forEach(r => row(r.id + " (reboiler)", "OIL", "Hot-oil loop", r.cold, nm(r.cold), ""));
    }
    units.forEach(u => row(u.id, u.hot, nm(u.hot), u.cold, nm(u.cold), ""));
    out.forEach(r => { if (r.credible && !r.note) r.note = `Low-pressure side needs a relief path for tube rupture, or a design pressure of ${r.need.toLocaleString("en-CA")} kPag. An indirect (hot-oil) match removes the case.`; });
    return out;
  }

  /* ---------------------------------------------------------------- 7. total annualized cost vs dTmin */
  function bathArea(proc, t, util) {
    const E = engine();
    const hot = proc.filter(s => s.type === "hot" && s.cp > 0).map(s => ({ ...s }));
    const cold = proc.filter(s => s.type === "cold" && s.cp > 0).map(s => ({ ...s }));
    if (t.qhMin > 1) hot.push({ id: "HU", type: "hot", ts: util.hot.supply, tt: util.hot.return, cp: t.qhMin / (util.hot.supply - util.hot.return), h: util.hot.h });
    if (t.qcMin > 1) cold.push({ id: "CU", type: "cold", ts: util.cold.supply, tt: util.cold.return, cp: t.qcMin / (util.cold.return - util.cold.supply), h: util.cold.h });
    const curve = list => {
      const T = [...new Set(list.flatMap(s => [s.ts, s.tt]))].sort((a, b) => a - b), pts = [{ T: T[0], H: 0 }];
      for (let i = 0; i < T.length - 1; i++) { const cp = sum(list.filter(s => Math.min(s.ts, s.tt) <= T[i] + 1e-9 && Math.max(s.ts, s.tt) >= T[i + 1] - 1e-9).map(s => s.cp)); pts.push({ T: T[i + 1], H: pts[pts.length - 1].H + cp * (T[i + 1] - T[i]) }); }
      return pts;
    };
    const hc = curve(hot), cc = curve(cold);
    const tAt = (pts, H) => { for (let i = 1; i < pts.length; i++) if (H <= pts[i].H + 1e-9) { const a = pts[i - 1], b = pts[i]; return b.H - a.H < 1e-12 ? b.T : a.T + (H - a.H) / (b.H - a.H) * (b.T - a.T); } return pts[pts.length - 1].T; };
    const Htot = Math.min(hc[hc.length - 1].H, cc[cc.length - 1].H);
    const Hs = [...new Set([...hc.map(p => p.H), ...cc.map(p => p.H)].filter(h => h <= Htot + 1e-6).map(h => Math.round(h * 1e6) / 1e6))].sort((a, b) => a - b);
    let area = 0, ok = true;
    for (let i = 0; i < Hs.length - 1; i++) {
      const Ha = Hs[i], Hb = Hs[i + 1]; if (Hb - Ha < 1e-6) continue;
      const tha = tAt(hc, Ha), thb = tAt(hc, Hb), tca = tAt(cc, Ha), tcb = tAt(cc, Hb), d1 = tha - tca, d2 = thb - tcb;
      if (!(d1 > 0.01 && d2 > 0.01)) { ok = false; continue; }
      const lm = E.lmtd(d1, d2);
      const sumH = sum(hot.map(s => { const lo = Math.max(tha, s.tt), hi = Math.min(thb, s.ts); return hi > lo ? s.cp * (hi - lo) / s.h : 0; }));
      const sumC = sum(cold.map(s => { const lo = Math.max(tca, s.ts), hi = Math.min(tcb, s.tt); return hi > lo ? s.cp * (hi - lo) / s.h : 0; }));
      area += (sumH + sumC) / lm;
    }
    // minimum units: N - 1 on each side of the pinch, counting utilities
    let units;
    if (finite(t.pinchShifted)) {
      const half = t.dTmin / 2, above = [...hot, ...cold].filter(s => s.type === "hot" ? s.ts - half > t.pinchShifted + 1e-6 : s.tt + half > t.pinchShifted + 1e-6).length;
      const below = [...hot, ...cold].filter(s => s.type === "hot" ? s.tt - half < t.pinchShifted - 1e-6 : s.ts + half < t.pinchShifted - 1e-6).length;
      units = Math.max(0, above - 1) + Math.max(0, below - 1);
    } else units = hot.length + cold.length - 1;
    return { area, units, ok };
  }
  function tacCurve(m, SF) {
    const E = engine(), econ = m.econIn, inp = m.inp, life = m.utilization.length, i = econ.discountRate, u = m.utilization[0];
    const crf = i * Math.pow(1 + i, life) / (Math.pow(1 + i, life) - 1);
    let pv = 0, w = 0; for (let t = 1; t <= life; t++) { const d = Math.pow(1 + i, -t); pv += E.carbonPriceForYear(econ.startYear + t - 1, econ.carbonSchedule) * d; w += d; }
    const carbonLev = pv / w * econ.carbonRealization;
    const gjPerKwYr = econ.hours * 0.0036 / econ.heaterEfficiency * u, heatPrice = econ.gasPrice + econ.emissionFactor * carbonLev;
    const util = SF.UTIL, cost = SF.COST, cf = Math.min(3, Math.max(0.3, Number(inp.capexFactor) || 1)), pts = [];
    for (let dt = 4; dt <= 40; dt += 2) {
      const t = E.problemTable(m.proc, dt), b = bathArea(m.proc, { ...t, dTmin: dt }, util), n = Math.max(1, b.units);
      const capital = n * E.exchangerInstalledCost(b.area / n, cost).cost * 1.3 * 1.2 * cf, annCap = capital * crf;
      const energy = t.qhMin * gjPerKwYr * heatPrice + t.qcMin * econ.fanFactor * econ.hours / 1000 * u * econ.powerPrice;
      pts.push({ dt, qh: t.qhMin, qc: t.qcMin, area: b.area, units: b.units, capital, annCap, energy, tac: annCap + energy, ok: b.ok });
    }
    const best = pts.reduce((a, p) => p.tac < a.tac ? p : a, pts[0]);
    return { pts, best, crf, carbonLev, heatPrice };
  }

  /* ---------------------------------------------------------------- everything for one case */
  function analyse(m, SF) {
    const out = { range: {}, control: {}, rupture: {}, trip: {} };
    ["S1", "S2"].forEach(id => { const r = operatingRange(m, id); out.range[id] = r; out.control[id] = r && controlStructure(m, id, r); out.rupture[id] = tubeRupture(m, id); });
    Object.keys(TRIP_MODES).forEach(k => { out.trip[k] = trip(m, k); });
    out.tac = tacCurve(m, SF);
    return out;
  }

  const api = { analyse, TUBE, A_TUBE, TUBE_ID, TUBE_K, PITCH, BAFFLES, DP_MAX, V_MAX, PROPS, GAS_EFF, SERVICE, fluid, tubeSide, shellSide, rateBundle, side, gasDpPower, matchTable, pairIntervals, KERN9, fCorr, fPress, shellCost, sizeExchanger, matchNetwork, LIMITS, seriesTemps, designNetwork, designLoopUsers, XD, exergy, heatUnits, COIL, whruCoil, coilAt, gasProps, OPS, BOILING, AMINE, FOUL, SERVICE, SERVICE_NAME, PRESSURE, GAS_MARGIN, designP, TRIP_MODES, PUMP, foulR, fouledU, pumpCost, maxOilSupply, hotOilLoop, unitsFor, epsCounter, rateUnit, rateLoop, rate, operatingRange, trip, controlStructure, tubeRupture, bathArea, tacCurve };
  if (typeof module === "object" && module.exports) module.exports = api;
  root.OperateModel = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
