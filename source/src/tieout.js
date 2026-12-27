/* ==========================================================================
   EXCEL TIE-OUT (CHE 482)
   Works out in the app every value that excel/tie_values.py read from the
   workbook, under the same keys, so the two can be compared cell by cell.
   The workbook has its own formulas; this file only collects the app's results.
   ========================================================================== */
(function (root) {
  "use strict";
  function values(m, OM, SF, CAD, PM, LAY) {
    const o = {}, A = OM.analyse(m, SF), opts = { A: m.A, S4: m.S4, S1: m.S1, S2: m.S2 }, L = m.S2.loop, F = 1.3 * 1.2, K = m.econIn;
    m.streams.forEach(s => { o[`s.${s.id}.ts`] = s.ts; o[`s.${s.id}.tt`] = s.tt; o[`s.${s.id}.cp`] = s.cp; o[`s.${s.id}.q`] = s.cp * Math.abs(s.ts - s.tt); });
    [["p", m.targetsProc], ["a", m.targetsAll]].forEach(([k, t]) => { o[`t.${k}.qh`] = t.qhMin; o[`t.${k}.qc`] = t.qcMin; o[`t.${k}.ph`] = t.pinchHot; o[`t.${k}.pc`] = t.pinchCold; });
    const row = Object.fromEntries(m.matrix.map(r => [r.option.id, r]));
    Object.entries(opts).forEach(([id, x]) => {
      const e = x.econ, p = `o.${id}.`; o[p + "fh"] = x.qh / 1000; o[p + "co2"] = (e.co2Year1 || 0) / 1000; o[p + "capex"] = x.capex; o[p + "sav"] = e.savingsYear1; o[p + "npv"] = e.npv; o[p + "irr"] = e.irr; o[p + "pb"] = id === "A" ? null : e.payback; o[p + "low"] = x.low.npv; o[p + "units"] = x.units;
      ["npv", "co2", "capex", "payback", "units", "robust"].forEach(k => { o[`m.${id}.${k}`] = row[id].scores[k]; }); o[`m.${id}.total`] = row[id].total;
      const z = OM.exergy(m, id); ["fired", "stack", "air", "rec", "loop"].forEach(k => { o[`x.${id}.${k}`] = z.parts[k]; }); o[`x.${id}.lost`] = z.lost; o[`x.${id}.fuel`] = z.fuel; o[`x.${id}.psi`] = z.psi;
    });
    // capital: equipment, then 30 % installation and 20 % contingency
    [["S1", 0], ["S2", m.S2.capexLoop || 0]].forEach(([id]) => { const x = opts[id], q = x.capex / F; o[`c.${id}.equip`] = q; o[`c.${id}.inst`] = q * .3; o[`c.${id}.cont`] = q * 1.3 * .2; o[`c.${id}.cap`] = x.capex; }); o["c.S4.equip"] = o["c.S4.inst"] = o["c.S4.cont"] = 0; o["c.S4.cap"] = m.S4.capex;
    if (L) {
      const c = m.S2.coil, u2 = L.users.find(u => u.cold === "C2") || L.users[0];
      Object.assign(o, { "c.S2.users": L.costs.users.reduce((a, v) => a + v, 0), "c.S2.pump": L.costs.pump, "c.S2.allow": L.costs.allowance, "l.ret": L.ret, "l.Q": L.Q, "l.exOut": L.exhaustOut, "l.uW": L.uWf, "l.lmW": L.lmW, "l.aW": L.aW, "l.film": L.filmT, "l.mOil": L.mOil, "l.m3h": L.m3h, "l.pump": L.pumpKw, "l.cW": L.costs.whru, "l.equip": L.equip, "l.flux": u2.flux, "l.wall": u2.wall,
        "l.Re": c.Re, "l.ho": c.ho, "l.etaF": c.etaF, "l.uO": c.uO, "l.aReq": c.aReq, "l.nT": c.nT, "l.L": c.L, "l.rows": c.rows, "l.area": c.area, "l.dpCoil": c.dpCoil, "l.dp": c.dp });
      const P = PM && LAY ? PM.run(m, OM, CAD, LAY, A, { sizes: "drawn" }) : null;
      if (P && P.on) {
        P.items.forEach((x, i) => { o[`p.i${i}`] = x[1]; }); P.profile.forEach((x, i) => { o[`p.p${i}`] = x[1]; });
        Object.assign(o, { "p.total": P.total, "p.head": P.pump.head, "p.shaft": P.pump.shaft, "p.suct": P.pump.suct, "p.npsha": P.pump.npsha, "p.vPipe": P.tank.vPipe, "p.vCoil": P.tank.vCoil, "p.vE1": P.tank.vE1, "p.dV": P.tank.dV, "p.need": P.tank.need, "p.vol": P.tank.vol, "p.tNeed": P.tank.tNeed, "p.metal": P.metal.x, "p.stress": P.span.stress, "p.sag": P.span.sag, "p.drive": P.therm && P.therm.drive, "p.loss": P.therm && P.therm.loss, "p.duct": P.duct.net, "p.byp": P.tv103 && P.tv103.share, "p.kv103": P.tv103 && P.tv103.kv, "p.auth": P.authority });
        P.lines.forEach(l => { const p = `n.${l.no}.`; o[p + "v"] = l.v; o[p + "dp"] = l.dp; o[p + "rv2"] = l.rv2; o[p + "tMin"] = l.tMin; o[p + "qLoss"] = l.qLoss; });
      }
    }
    const e = m.S2.econ, sum = f => e.annual.reduce((a, y) => a + f(y), 0); Object.assign(o, { "d.fuel": sum(y => y.fuelSaving), "d.carb": sum(y => y.carbonSaving), "d.pow": sum(y => y.powerSaving), "d.om": -sum(y => y.om), "d.tax": -sum(y => y.tax), "d.fcf": e.flows.reduce((a, v) => a + v, 0), "d.pvFuel": e.pvFuel, "d.pvCarbon": e.pvCarbon, "d.pvPower": e.pvPower }); e.flows.forEach((v, i) => { o[`d.y${i}`] = v; });
    const tp = A.trip.pilot; if (tp) Object.assign(o, { "r.min": tp.minPct, "r.t95": tp.below95, "r.under": tp.underM3, "r.cost": tp.standbyCost });
    m.S2.n.exchangers.filter(x => x.type === "recovery" && x.duty > 1).forEach(x => {
      const p = `e.${x.hot}${x.cold}.`, d = x.design, v = x.viaLoop && L; if (!d) return; const r = d.rate, us = v ? L.users.find(u => u.ids.includes(x.id)) : null, boil = us && Math.abs(us.coldIn - us.coldOut) < .01;
      Object.assign(o, { [p + "q"]: x.duty, [p + "hi"]: v ? L.supply : x.hotIn, [p + "ho"]: v ? L.ret : x.hotOut, [p + "ci"]: us ? us.coldIn : x.coldIn, [p + "co"]: us ? us.coldOut : x.coldOut, [p + "lm"]: d.lm, [p + "F"]: d.F, [p + "ud"]: d.ud * 1000, [p + "aReq"]: d.aReq, [p + "sid"]: d.shellIn, [p + "nt"]: d.tubes, [p + "aInst"]: d.aInst, [p + "cost"]: d.cost });
      if (r) Object.assign(o, { [p + "vt"]: r.t.v, [p + "ret"]: r.t.Re, [p + "ht"]: r.t.h * 1000, [p + "dpt"]: r.t.dp, [p + "vs"]: boil ? null : r.s.v, [p + "hs"]: r.s.h * 1000, [p + "dps"]: r.s.dp || 0, [p + "aRated"]: r.aRated });
      const k = CAD && CAD.mechanical(x, m.streams, L); if (k) { const nz = t => { const z = k.noz.find(q => q.tag === t); return z ? z.nps : null; }; Object.assign(o, { [p + "pT"]: k.pT, [p + "pS"]: k.pS, [p + "tD"]: k.tD, [p + "shell"]: k.shell.t, [p + "chan"]: k.channel.t, [p + "sheet"]: k.sheet.t, [p + "nB"]: k.nB, [p + "nS1"]: nz("S1"), [p + "nS2"]: nz("S2"), [p + "nT1"]: nz("T1"), [p + "nT2"]: nz("T2"), [p + "len"]: k.len }); }
    });
    void K; return o;
  }
  // Rows of one plant: value of the workbook, value of the app, relative difference, and whether they agree within 0.01 %.
  function compare(tie, c, app, tol = 1e-4) {
    return tie.items.map((it, i) => { const x = tie.vals[c][i], y = app[it[0]]; if (x === null || x === undefined) return null; const a = typeof y === "number" && isFinite(y) ? y : null, d = a === null ? null : Math.abs(a - x) / Math.max(1e-6, Math.abs(x)) , zero = a !== null && Math.abs(a - x) < 1e-6; return { key: it[0], grp: it[1], lab: it[2], unit: it[3], ref: (tie.refs[c] || {})[i] || it[4], dp: it[5], x, y: a, d: zero ? 0 : d, ok: zero || (d !== null && d <= tol) }; }).filter(Boolean);
  }
  const api = { values, compare }; if (typeof module === "object" && module.exports) module.exports = api; root.TieOut = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
