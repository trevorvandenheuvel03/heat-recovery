/* ==========================================================================
   PIPING AND LAYOUT (CHE 482)
   Line sizes, loop pressure drop, pump, expansion tank, thermal expansion,
   reboiler circulation and exhaust ducts of S2, for the live case.
   Lengths, fittings and levels are measured on the 3D model and come from
   cad/system/layout.json, the same file the Piping tab of the workbook reads.
   Methods: Darcy-Weisbach with the Swamee-Jain friction factor, Crane TP-410
   fittings, ASME B31.3 wall, guided cantilever for expansion, ISO 5167 orifice.
   Nothing here feeds the results of the options; those stay in simple.js.
   ========================================================================== */
(function (root) {
  "use strict";
  const G = 9.80665, PI = Math.PI;
  // ASME B36.10M: NPS -> OD, standard wall, schedule 80 wall (mm)
  const PIPE = { 2: [60.3, 3.91, 5.54], 3: [88.9, 5.49, 7.62], 4: [114.3, 6.02, 8.56], 6: [168.3, 7.11, 10.97], 8: [219.1, 8.18, 12.7], 10: [273, 9.27, 15.09], 12: [323.8, 9.53, 17.48], 14: [355.6, 9.53, 19.05], 16: [406.4, 9.53, 21.44], 18: [457, 9.53, 23.83], 20: [508, 9.53, 26.19], 24: [609.6, 9.53, 30.96] };
  const NPS = Object.keys(PIPE).map(Number), FT = { 2: .019, 3: .018, 4: .017, 6: .015, 8: .014, 10: .014, 12: .013, 14: .013, 16: .013, 18: .012, 20: .012, 24: .012 };
  const FITS = ["elbow", "gate", "check", "globe", "run", "branch"], LD = [14, 8, 100, 340, 20, 60];
  const KV = [[2, 40], [3, 100], [4, 160], [6, 400], [8, 630], [10, 1000], [12, 1600]], MOTOR = [7.5, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90, 110, 132, 160, 200, 250], TANKS = [900, 1050, 1200, 1350, 1500, 1650, 1800, 2000, 2200, 2400, 2700, 3000];
  // limits on rho v2, kg/(m s2): TEMA RCB-4.6 at the nozzles, 3 m/s on the oil bypass
  const LIMIT = no => no === "HO-108" ? 8100 : /^AM-10[12]$/.test(no) ? 744 : /^NG/.test(no) ? 5950 : 2230;
  const od = n => PIPE[n][0], wall = (n, sch) => PIPE[n][sch === "80" ? 2 : 1], bore = (n, sch) => od(n) - 2 * wall(n, sch);
  const friction = (re, d) => re <= 0 ? 0 : re < 2300 ? 64 / Math.max(re, 1) : 0.25 / Math.log10(0.0457 / (3.7 * d) + 5.74 / Math.pow(re, 0.9)) ** 2;
  const smallest = (sch, m, rho, lim) => { const need = Math.sqrt(4 * m / (PI * Math.sqrt(lim * rho))) * 1000; return NPS.find(n => bore(n, sch) >= need) || 24; };

  function segment(nps, sch, m, rho, mu, L, k) {
    const d = bore(nps, sch), v = m / rho / (PI / 4 * (d / 1000) ** 2), re = rho * v * d / 1000 / mu, f = friction(re, d), rv2 = rho * v * v;
    return { nps, sch, d, m, rho, mu, L, v, re, f, k, rv2, dpPipe: f * L / (d / 1000) * rv2 / 2000, dpFit: k * rv2 / 2000, dp: (f * L / (d / 1000) + k) * rv2 / 2000 };
  }
  const kFit = (fit, nps, legs) => FITS.reduce((a, _, i) => a + LD[i] * (fit[i] || 0), 0) * FT[nps] / (legs || 1);
  // Crane TP-410 for a 30 degree cone, on the smaller bore
  const kIn = (a, b) => { const r = (bore(a, "STD") / bore(b, "STD")) ** 2; return 0.25 * (1 - r); }, kOut = (a, b) => { const r = (bore(a, "STD") / bore(b, "STD")) ** 2; return 0.5 * (1 - r) ** 2; };

  /* m: result of SimpleFacility.compute, A: OperateModel.analyse(m), LAY: layout.json, o.sizes: "drawn" or "auto" */
  function run(m, OM, CAD, LAY, A, o = {}) {
    const auto = o.sizes === "auto", S2 = m.S2, L = S2.loop, OPS = OM.OPS, PR = OM.PROPS, rec = S2.n.exchangers.filter(x => x.type === "recovery");
    const x1 = rec.find(x => x.viaLoop && x.cold === "C2"), x3 = rec.find(x => x.cold === "C5" && !x.viaLoop), mech = x => x ? CAD.mechanical(x, m.streams, L) : null;
    const M1 = mech(x1), M3 = mech(x3), W = L && S2.coil ? CAD.coilMech(S2.coil, L) : null, on = !!(L && M1), st = Object.fromEntries(m.streams.map(s => [s.id, s]));
    const oil = PR.oil, mo = on ? L.mOil : 0, q = on ? L.m3h : 0, nPar = M1 ? M1.parallel : 1, ma = M1 ? M1.cold.m * nPar : 0, mg = M3 ? M3.hot.m * M3.parallel : 0, mgc = M3 ? M3.cold.m * M3.parallel : 0;
    const rhoG = (p, t1, t2) => (p + 101.3) * PR.gas.mw / (PR.gas.z * 8.314 * ((t1 + t2) / 2 + 273.15));
    const rLo = x3 ? rhoG(OM.PRESSURE.C5, x3.coldIn, x3.coldOut) : 1, rHi = x3 ? rhoG(OM.PRESSURE.H1, x3.hotIn, x3.hotOut) : 1, rv = 1 / (0.2 / 1.13 + 0.8 / PR.amine.rho);
    const byp = x3 ? (A.range.S2.bypass[x3.id] || 0) + OPS.bypassMargin : 0.25;
    // flow, density, viscosity, temperature and design pressure of each line
    const T1 = L ? L.supply : 165, T2 = L ? L.ret : 140, pO = OM.PRESSURE.OIL, svc = no => {
      const k = no.replace(/[AB]$/, "");
      if (k === "HO-101") return [mo, oil.rho, oil.mu, T1, pO]; if (k === "HO-102") return [mo / nPar, oil.rho, oil.mu, T1, pO]; if (k === "HO-103") return [mo / nPar, oil.rho, oil.mu, T2, pO];
      if (k === "HO-108") return [0.65 * mo, oil.rho, oil.mu, T1, pO]; if (k === "HO-109") return [0, oil.rho, oil.mu, 60, pO]; if (/^HO/.test(k)) return [mo, oil.rho, oil.mu, T2, pO];
      if (k === "AM-101") return [ma, PR.amine.rho, PR.amine.mu, 121, M1 ? M1.pS : 0]; if (k === "AM-102") return [ma / nPar, PR.amine.rho, PR.amine.mu, 121, M1 ? M1.pS : 0];
      const run_ = /^AM-104/.test(k) && nPar < 2 ? 0 : ma / nPar;   // AM-104 belongs to the second shell
      if (/^AM-10[34]$/.test(k)) return [run_, rv, 1.3e-5, 121, M1 ? M1.pS : 0]; if (/^AM/.test(k)) return [run_ / 2, rv, 1.3e-5, 121, M1 ? M1.pS : 0];
      if (k === "NG-101") return [mgc, rLo, PR.gas.mu, x3 ? x3.coldIn : 0, M3 ? M3.pS : 0]; if (k === "NG-102") return [mgc, rLo, PR.gas.mu, x3 ? x3.coldOut : 0, M3 ? M3.pS : 0];
      if (k === "NG-103") return [mg, rHi, PR.gas.mu, x3 ? x3.hotIn : 0, M3 ? M3.pT : 0]; if (k === "NG-104") return [mg, rHi, PR.gas.mu, x3 ? x3.hotOut : 0, M3 ? M3.pT : 0];
      return [byp * mg, rHi, PR.gas.mu, x3 ? x3.hotIn : 0, M3 ? M3.pT : 0]; };
    const lines = LAY.lines.map(r => {
      const [fl, rho, mu, T, pd] = svc(r.no), lim = LIMIT(r.no), nps = auto && fl > 0 ? smallest(r.sch, fl, rho, lim) : r.nps, s = segment(nps, r.sch, fl, rho, mu, r.L / r.legs, kFit(r.fit, nps, r.legs));
      const w = wall(nps, r.sch), P = pd / 1000, tMin = (P * od(nps) / (2 * (138 + 0.4 * P)) + 3) / 0.875;
      return { ...s, no: r.no, service: r.service, frm: r.frm, to: r.to, cls: r.cls, L: r.L, legs: r.legs, fit: r.fit, insul: r.insul, drawn: r.nps, limit: lim, ok: s.rv2 <= lim * 1.01, T, pd, wall: w, tMin, wallOk: w >= tMin,
        vol: PI / 4 * (s.d / 1000) ** 2 * r.L, kg: PI * (od(nps) - w) * w * r.L * 7850 / 1e6, qLoss: r.insul && fl > 0 ? 2 * PI * 0.045 * (T + 20) / Math.log((od(nps) / 2 + r.insul) / (od(nps) / 2)) * r.L / 1000 : 0 };
    });
    const by = Object.fromEntries(lines.map(l => [l.no, l])), ho = lines.filter(l => /^HO/.test(l.no));

    /* ------------------------------------------------ hot-oil circuit, the longer path, one pump running */
    const down = (n, k) => NPS[Math.max(0, NPS.indexOf(n) - k)], tvN = auto ? (KV.find(k => k[1] >= q * Math.sqrt(oil.rho / 1000 * 100 / 40)) || KV[6])[0] : 8, kv = KV.find(k => k[0] === tvN)[1];
    const src = { "HO-106": by["HO-106"], "HO-101": by["HO-101"], "HO-102": by["HO-102"], "HO-103": by["HO-103"], "HO-104": by["HO-104"], "HO-105": by["HO-105B"] };
    const circuit = LAY.circuit.map(c => {
      let nps, len = 0, other = 0, fl = mo;
      if (/^P-01/.test(c.line)) { nps = auto ? down(by["HO-106"].nps, 2) : 8; other = kOut(nps, by["HO-106"].nps); }
      else if (/^TV/.test(c.line)) { nps = tvN; other = nps === by["HO-101"].nps ? 0 : kIn(nps, by["HO-101"].nps) + kOut(nps, by["HO-101"].nps); }
      else { const l = src[c.line]; nps = l.nps; len = l.L / l.legs; fl = l.m; if (c.line === "HO-105") { const s = down(nps, 1); other = kIn(s, nps) / (bore(s, "STD") / bore(nps, "STD")) ** 4; } }
      return { line: c.line, what: c.what, ...segment(nps, "STD", fl, oil.rho, oil.mu, len, kFit(c.fit, nps, 1) + other), fit: c.fit };
    });
    const cir = k => circuit.find(c => c.line.startsWith(k)).dp, pipes = circuit.reduce((a, c) => a + c.dp, 0), d1 = bore(by["HO-106"].nps, "STD") / 1000, dpO = 25;
    const cb = q / 3600 / (0.61 * Math.sqrt(2 * dpO * 1000 / oil.rho) * PI / 4 * d1 * d1), beta = Math.pow(cb * cb / (1 + cb * cb), 0.25);
    const coilDp = on && W ? W.dp : 0, e01Dp = on ? x1.design.rate.t.dp : 0, tvDp = (q / kv) ** 2 * oil.rho / 1000 * 100, feDp = on ? dpO * (1 - Math.pow(beta, 1.9)) : 0, strainer = 10;
    const items = [["WHRU coil, inside the tubes", coilDp], ["E-01, inside the tubes", e01Dp], ["TV-102 three-way valve", tvDp], ["FE-101 flow orifice, permanent loss", feDp], ["Suction strainer, part blocked", strainer], ["Piping and fittings", pipes]];
    const total = items.reduce((a, i) => a + i[1], 0), rated = OPS.loopDp;

    /* ------------------------------------------------ pressure around the loop, kPag, with the levels of the layout */
    const h = (a, b) => oil.rho * G * (a - b) / 1000, V = LAY.levels, zTank = V.tank, zP = V.pump, zC = V.coil, zIn = V.e01 + 0.735, zOut = V.e01 - 0.735, n2 = 100, patm = 92, pv = 2;
    const p0 = n2 + h(zTank, zP), p1 = p0 - cir("HO-105") - strainer, p2 = p1 + rated, p3 = p2 - (rated - total) - cir("P-01") - cir("HO-106") - feDp + h(zP, zC), p4 = p3 - coilDp, p5 = p4 - cir("HO-101") - tvDp - cir("TV") - cir("HO-102") + h(zC, zIn), p6 = p5 - e01Dp + h(zIn, zOut), p7 = p6 - cir("HO-103") - cir("HO-104") + h(zOut, zP);
    const profile = [["Return header, set by TK-01", p0], ["Pump suction", p1], ["Pump discharge, rated", p2], ["WHRU inlet", p3], ["WHRU outlet", p4], ["E-01 inlet", p5], ["E-01 outlet", p6], ["Back at the return header", p7]];

    /* ------------------------------------------------ pump */
    const shaft = q / 3600 * rated / OPS.pumpEff, suct = cir("HO-105") + strainer + segment(by["HO-104"].nps, "STD", mo, oil.rho, oil.mu, 1, 20 * FT[by["HO-104"].nps]).dp, head = rated * 1000 / oil.rho / G;
    const npsha = (patm + n2 - pv - suct) * 1000 / oil.rho / G + zTank - zP, motor = auto ? MOTOR.find(k => k >= 1.15 * shaft) || 250 : LAY.motor;
    // system curve: everything follows the flow squared (piping friction nearly so); the pump curve is a typical shape through the rated point
    const curve = [...Array(14)].map((_, i) => { const r = i / 10; return { q: r * q, sys: total * r * r, pump: rated * (1.18 - 0.18 * r * r) }; });
    const br = e01Dp + cir("HO-102") + cir("HO-103"), authority = on ? tvDp / (tvDp + br) : 1;

    /* ------------------------------------------------ oil volume, expansion tank, heated metal */
    const c = S2.coil, vPipe = on ? ho.reduce((a, l) => a + l.vol, 0) : 0, b1 = bore(by["HO-101"].nps, "STD") / 1000;
    const vCoil = on && W ? W.oilM3 + 2 * PI / 4 * b1 * b1 * (W.W / 1000 + 0.12) : 0, ti = 0.01905 - 2 * 0.00211, vE1 = M1 ? M1.shells * (M1.tubes * PI / 4 * ti * ti * M1.L / 1000 + PI / 4 * (M1.ID / 1000) ** 2 * (M1.chL + 0.22 * M1.ID) / 1000 + PI / 4 * ((M1.field ? M1.field.otl : 0) / 1000) ** 2 * 0.17) : 0;
    const vol = vPipe + vCoil + vE1, tCold = -40, dV = vol * 8e-4 * (T1 - tCold), need = dV / 0.5, tv = d => PI / 4 * (d / 1000) ** 2 * 2 * d / 1000 + 2 * 0.1309 * (d / 1000) ** 3, ID = auto ? TANKS.find(d => tv(d) >= need) || 3000 : LAY.tank.ID;
    const tNeed = 0.35 * ID / 2 / (138 * 0.85 - 0.6 * 0.35) + 3, kgPipe = on ? ho.reduce((a, l) => a + l.kg, 0) : 0, kgCoil = on && W ? W.kg : 0, kgE1 = M1 ? M1.shells * (M1.kg.tubes + M1.kg.channel + M1.kg.sheets) : 0;
    const metalX = vol > 0 ? 1 + (kgPipe + kgCoil + kgE1) * 0.5 / (vol * oil.rho * OPS.oilCp) : 1;

    /* ------------------------------------------------ expansion of the mains, supports */
    const flex = [["HO-101, south end", LAY.runs.a101, "HO-101"], ["HO-106, south end", LAY.runs.a106, "HO-106"], ["Both mains, WHRU end", LAY.runs.n, "HO-101"]].map(([what, r, l]) => { const run_ = +r.run.toFixed(1), have = +r.have.toFixed(1), growth = 1.2e-5 * (T1 - tCold) * run_ * 1000, needL = Math.sqrt(3 * 195000 * od(by[l].nps) * growth / 207) / 1000; return { what, run: run_, growth, need: needL, have, ok: have >= needL }; });
    const D0 = od(by["HO-101"].nps) / 1000, D1 = b1, kgm = PI / 4 * ((D0 * D0 - D1 * D1) * 7850 + D1 * D1 * oil.rho + ((D0 + 0.15) ** 2 - D0 * D0) * 130), I = PI / 64 * (D0 ** 4 - D1 ** 4), sp = LAY.runs.span;
    const span = { L: sp, kgm, stress: kgm * G * sp * sp / 10 / (I / (D0 / 2)) / 1e6, sag: kgm * G * sp ** 4 / (185 * 200e9 * I) * 1000 };

    /* ------------------------------------------------ natural circulation through the reboiler */
    let therm = null;
    if (M1) { const R = M1.ID / 2000, a = (k, no, fit, other) => { const l = by[no]; return segment(l.nps, "STD", l.m || ma / nPar, l.rho, l.mu, l.L / l.legs, kFit(fit, l.nps, 1) + other).dp; };
      const loss = a(0, "AM-101", [3, 0, 0, 0, 0, 1], 0.5) + a(0, "AM-102", [1, 0, 0, 0, 0, 0], 1) + a(0, "AM-103a", [0, 0, 0, 0, 0, 1], 0.5) + a(0, "AM-104", [2, 0, 0, 0, 1, 0], 1) + 2;
      therm = { drive: PR.amine.rho * G * (V.sump - (V.e01 - R)) / 1000 - 0.3 * PR.amine.rho * G * 2 * R / 1000 - rv * G * (V.back - V.e01 - R) / 1000, loss, m: ma }; }

    /* ------------------------------------------------ exhaust ducts and stack */
    const me = m.derived.exhaustKgS, rhoE = t => 101300 * 0.95 / (287 * (t + 273.15)), tH = L ? L.exhaustIn : 480, tC = L ? L.exhaustOut : 480;
    const ducts = LAY.ductGeom.map(g => { const a = +g.area.toFixed(2), A1 = auto ? a * me / 26.25 : a, t = g.hot ? tH : tC, v = me * g.share / rhoE(t) / A1; return { name: g.name, area: A1, T: t, v, dp: rhoE(t) * v * v / 2 * (0.016 * g.L / (g.dh * Math.sqrt(A1 / a)) + g.k) }; });
    const draft = (101300 * 0.95 / (287 * 288.15) - rhoE(tC)) * G * (V.stack - V.coil), dLoss = Math.max(ducts[0].dp, ducts[1].dp) + ducts.slice(2).reduce((a, d) => a + d.dp, 0), duct = { rows: ducts, draft, loss: dLoss, net: dLoss - draft, allowed: OM.COIL.ductKpa * 1000 };

    /* ------------------------------------------------ hot-gas bypass of E-03, TV-103 */
    let tv103 = null;
    if (x3) { const dp = Math.max(0, x3.design.rate.t.dp * (1 - byp) ** 2 - by["NG-105"].dp); tv103 = { share: byp, m: byp * mg, dp, kv: dp > 0 ? byp * mg * 3600 / (31.6 * Math.sqrt(dp / 100 * rHi)) : 0 }; }

    const chk = (id, what, value, limit, rule, unit, d, obj) => ({ id, what, value, limit, rule, unit, d, obj, ok: rule === "max" ? value <= limit * 1.0000001 : value >= limit * 0.9999999 });
    const checks = [
      chk("dp", "Loop pressure drop against the pump rating", total, rated, "max", "kPa", 0, "P-01A/B"), chk("v", "Oil velocity in any line", Math.max(...ho.map(l => l.v)), 3, "max", "m/s", 2, "HO-108"),
      chk("npsh", "NPSH available at P-01", npsha, 6, "min", "m", 1, "P-01A/B"), chk("motor", "Shaft power with 15 % margin against the motor", 1.15 * shaft, motor, "max", "kW", 1, "P-01A/B"),
      chk("auth", "TV-102 authority", authority, 0.5, "min", "", 2, "HO-101"), chk("tank", "TK-01 volume against the oil expansion", tv(ID), need, "min", "m³", 2, "TK-01"), chk("tankw", "TK-01 wall", LAY.tank.t, tNeed, "min", "mm", 1, "TK-01"),
      ...flex.map((f, i) => chk("flex" + i, "Expansion leg: " + f.what, f.have, f.need, "min", "m", 1, i === 1 ? "HO-106" : "HO-101")), chk("span", "Bending stress at the longest span", span.stress, 15.9, "max", "MPa", 1, "HO-101"),
      chk("wall", "Least spare wall in any line", Math.min(...lines.map(l => l.wall - l.tMin)), 0, "min", "mm", 1, ""), chk("rv2", "Lines over their ρv² limit", lines.filter(l => !l.ok).length, 0, "max", "", 0, ""),
      chk("duct", "Duct loss less stack draught", duct.net, duct.allowed, "max", "Pa", 0, "WHRU"), ...(therm ? [chk("circ", "Reboiler circulation: driving head against losses", therm.drive, therm.loss, "min", "kPa", 1, "E-01")] : [])];
    return { on, auto, lines, by, circuit, items, total, rated, kv, tvNps: tvN, beta, profile, pump: { q, head, dp: rated, shaft, motor, eff: OPS.pumpEff, npsha, suct, curve }, authority, tank: { ID, TT: 2 * ID, t: LAY.tank.t, tNeed, vol: tv(ID), need, dV, tCold, vPipe, vCoil, vE1, loop: vol }, metal: { pipe: kgPipe, coil: kgCoil, e01: kgE1, x: metalX }, flex, span, therm, duct, tv103, checks, heatLoss: ho.reduce((a, l) => a + l.qLoss, 0), passes: W ? W.passes : 0, circuits: W ? W.circuits : 0, coilV: W ? W.v : 0, mech: { e01: M1, e03: M3, coil: W } };
  }
  const api = { run, segment, bore, od, wall, PIPE, NPS };
  if (typeof module === "object" && module.exports) module.exports = api;
  root.PipingModel = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
