/* ==========================================================================
   SIMPLE FACILITY VIEW (CHE 482)
   A four-step front end on top of CapstoneEngine: Plant, Heat targets,
   Options, Value (+ Details). Used on its own (standalone app) and as the
   default view of the Facility Design tab in the Land/Well tool.
   ========================================================================== */
(function (root) {
  "use strict";

  const engine = () => root.CapstoneEngine || (typeof require === "function" ? require("./engine.js") : null);
  const operate = () => root.OperateModel || (typeof require === "function" ? require("./operate.js") : null);

  // Design basis and economics: same defaults as the kick-off deck and the detailed module.
  const BASIS = { capacity: 100, gasCpMolar: 40, acidGasPct: 2, amineWtPct: 45, amineDensity: 1040, amineCp: 3.6, acidPickup: 0.30,
    steamRatio: 0.12, steamLatent: 2100, condenserFraction: 0.40, leanAmineT: 121, absorberLeanT: 45, richAmineT: 55, richToStripperT: 99,
    waterRemoved: 50, tegRatio: 3, tegCp: 2.3, tegReboilerT: 204, tegFeedT: 150, tegReflux: 0.25, compressionKwPerMmscfd: 75,
    exhaustKgPerSPerMw: 3.5, exhaustCp: 1.1, exhaustT: 480, stackT: 150, exhaustExtraDt: 20, includeInletCompression: true,
    includeTurbineExhaust: true, includeInletHeater: true, compDischargeT: 130, gasCoolT: 45, winterInletT: 5, inletHeatToT: 30 };
  const TIER = { 2026: 95, 2027: 100, 2029: 100, 2030: 115, 2035: 130, 2040: 140 };
  const ECON = { startYear: 2027, gasPrice: 2.73, gasEscalation: 0, heaterEfficiency: 0.85, hours: 8400, emissionFactor: 0.051,
    carbonRealization: 1, carbonSchedule: TIER, powerPrice: 80, fanFactor: 0.02, discountRate: 0.10, taxRate: 0.23,
    depreciationYears: 10, omPct: 0.03 };
  const COST = { k1: 4.8306, k2: -0.8509, k3: 0.3187, aMin: 10, aMax: 1000, cepciBase: 397, cepciNow: 800, fx: 1.37, fbm: 3.29 };
  const UTIL = { hot: { supply: 300, return: 250, h: 0.8 }, cold: { supply: 30, return: 40, h: 0.45 } };
  const BASE_MATCHES = [["H3", "C1"], ["H5", "C3"]];
  // Stream pairs each option is built from, read off the interval table: hot stream, cold stream, through the hot oil, reason.
  // Order matters: the match that needs the hottest part of a hot stream comes first.
  const MATCHES = {
    S1: [["H5", "C3", false, "Already in the plant"], ["H3", "C1", false, "Already in the plant"],
      ["H2", "C2", false, "The only process gas hot enough for the 121 °C reboiler plus the approach"],
      ["H2", "C5", false, "The hottest gas gives the smallest exchanger, and only one compressor line is tied in"]],
    S2: [["H6", "C4", false, "Only the exhaust is hot enough for the 204 °C glycol reboiler; the oil is not"],
      ["H6", "C2", true, "Largest duty. The exhaust is the only hot stream that can cover it, and the oil keeps amine out of the exhaust duct"],
      ["H3", "C1", false, "Already in the plant"],
      ["H1", "C5", false, "Same raw gas at the same pressure on both sides, so a tube leak does not reach the sales gas"],
      ["H5", "C3", false, "Already in the plant"]] }, MIN_DUTY = 250;
  const WEIGHTS = { npv: 30, co2: 20, capex: 15, payback: 10, units: 15, robust: 10 };
  const DEFAULTS = { capacity: 100, acidGasPct: 2, utilPct: 90, inletHeater: true, dTmin: 10, gasPrice: 2.73, carbonPct: 100, discountPct: 10, s4CutPct: 15, stackT: 150, capexFactor: 1, life: 20, fouling: true, inletPct: 58, oilSupply: 165, units: "mscf" };
  const OPTION_INFO = {
    A: { name: "Do nothing", what: "Keep today's plant: 2 existing exchangers, fired heaters as they are." },
    S1: { name: "Process heat recovery", what: "Re-pipe process streams to each other (pinch network), no exhaust heat." },
    S2: { name: "Exhaust heat + hot-oil loop", what: "WHRU on the turbine exhaust and a hot-oil loop to the amine reboiler, plus compressor heat reuse." },
    S3: { name: "Exhaust heat to power (ORC)", what: "Screened out: makes electricity but does not cut fired heat." },
    S4: { name: "Amine steam-ratio trim", what: "Lower the reboiler steam ratio by 15 %; small, cheap add-on." },
  };

  const finite = v => typeof v === "number" && Number.isFinite(v);
  const MW = kw => kw / 1000;

  /* ------------------------------------------------------------------ model */
  function compute(input) {
    const E = engine();
    const inp = { ...DEFAULTS, ...input };
    const basis = { ...BASIS, capacity: inp.capacity, acidGasPct: inp.acidGasPct, includeInletHeater: !!inp.inletHeater, stackT: Math.min(220, Math.max(100, Number(inp.stackT) || 150)) };
    const cf = Math.min(3, Math.max(0.3, Number(inp.capexFactor) || 1));
    const life = Math.round(Math.min(40, Math.max(5, Number(inp.life) || 20)));
    const gen = E.generateGasPlantStreams(basis);
    const streams = gen.streams.map(s => ({ ...s }));
    const proc = streams.filter(s => !s.soft);
    const base = E.baseCase(streams, BASE_MATCHES, 10);
    const econ = { ...ECON, gasPrice: inp.gasPrice, carbonRealization: inp.carbonPct / 100, discountRate: inp.discountPct / 100 };
    const utilization = Array(life).fill(Math.max(0.05, Math.min(1, inp.utilPct / 100)));
    const dT = inp.dTmin;

    const fouling = inp.fouling !== false;
    const inletShare = Math.min(1, Math.max(0, (finite(Number(inp.inletPct)) ? Number(inp.inletPct) : 58) / 100));
    const oilSupply = Math.min(230, Math.max(130, Number(inp.oilSupply) || 165));
    const OM = operate();
    // Capital from the exchanger-by-exchanger design (operate.designNetwork): standard shells, fouled U, F-corrected
    // LMTD, Turton cost with the pressure factor. An existing exchanger is credited with its installed area.
    const capexFor = (network, skip) => {
      let eq = 0, units = 0;
      const status = {};
      network.exchangers.filter(x => x.type === "recovery").forEach(x => {
        if (skip && skip.has(x.id)) { status[x.id] = "New (hot-oil loop)"; return; }
        status[x.id] = x.statusD;
        if (x.costNew > 0) { eq += x.costNew; units++; }
      });
      return { capex: eq * 1.3 * 1.2, units, status, equipment: eq };
    };
    const network = (id, ss) => {
      const t = E.problemTable(ss, dT);
      const n = OM.matchNetwork({ streams: ss, targets: t, dTmin: dT, list: MATCHES[id], minDuty: MIN_DUTY, existing: BASE_MATCHES, oilSupply, hotUtility: UTIL.hot, coldUtility: UTIL.cold });
      OM.designNetwork({ network: n, streams: ss, base, dTmin: dT, fouling, cost: COST });
      const loop = id === "S2" ? OM.hotOilLoop({ exchangers: n.exchangers, streams: ss, dTmin: dT, supply: oilSupply, cost: COST, fouling }) : null;
      if (loop) {
        OM.designLoopUsers(loop, ss, fouling, COST);
        loop.users.forEach(r => r.ids.forEach(xid => { const x = n.exchangers.find(k => k.id === xid); if (x) Object.assign(x, { viaLoop: true, design: r.design, areaDesign: r.areaInst, areaNew: r.areaInst, minApproach: Math.min(r.design.d1, r.design.d2), approachOk: Math.min(r.design.d1, r.design.d2) >= dT - 0.05, approachReq: dT }); }));
      }
      const c = capexFor(n, loop ? new Set(loop.users.flatMap(r => r.ids)) : null);
      const loopCapex = loop ? loop.total * 1.3 * 1.2 : 0;
      const coil = loop ? OM.whruCoil(loop, gen.derived) : null;
      return { id, t, n, qh: n.qh + (loop ? loop.deficit : 0), qhNetwork: n.qh, qc: n.qc, capex: (c.capex + loopCapex) * cf, capexHx: c.capex * cf, capexLoop: loopCapex * cf, units: c.units + (loop ? 1 + loop.users.length : 0),
        status: c.status, loop, coil, fouling, pumpKw: loop ? loop.pumpKw : 0,
        dpKw: n.exchangers.filter(x => x.type === "recovery" && !x.viaLoop).reduce((a, x) => a + (x.dpKw = OM.gasDpPower(x, ss)) * (x.cold === "C5" ? inletShare : 1), 0) };
    };
    const S1 = network("S1", proc);
    const S2 = network("S2", streams);
    const s4Cut = Math.min(0.4, Math.max(0, (Number(inp.s4CutPct) || 15) / 100));
    const gen4 = E.generateGasPlantStreams({ ...basis, steamRatio: basis.steamRatio * (1 - s4Cut) });
    const b4 = E.baseCase(gen4.streams, BASE_MATCHES, 10);
    const S4 = { id: "S4", qh: b4.qh, qc: b4.qc, capex: 0.25e6 * Math.pow(inp.capacity / 100, 0.6) * cf, units: 0, base: b4, streams: gen4.streams };

    const evalOption = o => {
      // The inlet heater only runs in the heating season: heat recovered into C5 earns savings for that share of the hours
      // and goes back to the air coolers for the rest.
      o.q5rec = o.n ? o.n.exchangers.filter(x => x.type === "recovery" && x.cold === "C5").reduce((a, x) => a + x.duty, 0) : 0;
      o.dQh = base.qh - o.qh - (1 - inletShare) * o.q5rec; o.dQc = base.qc - o.qc - (1 - inletShare) * o.q5rec;
      const d = { deltaQh: o.dQh, deltaQc: o.dQc, utilization, econ, extraPowerKw: (o.pumpKw || 0) + (o.dpKw || 0) };
      o.econ = E.optionEconomics({ ...d, capex: o.capex });
      o.low = E.optionEconomics({ ...d, capex: o.capex, priceFactor: 0.5, carbonFactor: 0.5 });
      o.noCarbon = E.optionEconomics({ ...d, capex: o.capex, carbonFactor: 0 });
      o.capex2NoCarbon = E.optionEconomics({ ...d, capex: o.capex * 2, carbonFactor: 0 });
      return o;
    };
    [S1, S2, S4].forEach(evalOption);
    const A = { id: "A", qh: base.qh, qc: base.qc, capex: 0, units: 0, dQh: 0, dQc: 0, q5rec: 0,
      econ: { npv: 0, irr: null, payback: null, co2Year1: 0, savingsYear1: 0, fuelYear1: 0 }, low: { npv: 0 }, noCarbon: { npv: 0 }, capex2NoCarbon: { npv: 0 } };
    const crit = [
      { key: "npv", weight: WEIGHTS.npv, higherIsBetter: true, value: o => o.econ.npv },
      { key: "co2", weight: WEIGHTS.co2, higherIsBetter: true, value: o => o.econ.co2Year1 },
      { key: "capex", weight: WEIGHTS.capex, higherIsBetter: false, value: o => o.capex },
      { key: "payback", weight: WEIGHTS.payback, higherIsBetter: false, value: o => o.econ.payback },
      { key: "units", weight: WEIGHTS.units, higherIsBetter: false, value: o => o.units },
      { key: "robust", weight: WEIGHTS.robust, higherIsBetter: true, value: o => o.low.npv },
    ];
    const options = [A, S4, S1, S2];
    const matrix = E.decisionMatrix(options, crit);
    matrix.forEach(r => { r.option.score = r.total; r.option.rank = r.rank; });
    const recommended = matrix.find(r => r.rank === 1)?.option || S2;

    // where the heat goes today
    const duty = s => s.cp * Math.abs(s.ts - s.tt);
    const recoveredBy = (id, side) => base.matches.filter(m => m[side] === id).reduce((t, m) => t + (m.q || 0), 0);
    const fired = streams.filter(s => s.type === "cold").map(s => ({ id: s.id, name: s.name, kw: duty(s) - recoveredBy(s.id, "cold") })).filter(x => x.kw > 1);
    const air = proc.filter(s => s.type === "hot").map(s => ({ id: s.id, name: s.name, kw: duty(s) - recoveredBy(s.id, "hot") })).filter(x => x.kw > 1);
    const exhaust = streams.find(s => s.soft);
    const composite = E.compositeCurves(proc, S1.t);

    return { inp, basis, econIn: econ, utilization, derived: gen.derived, streams, proc, base, S1, S2, S4, A, options, matrix, recommended,
      fired, air, exhaustKw: exhaust ? duty(exhaust) : 0, exhaust, composite, targetsAll: S2.t, targetsProc: S1.t };
  }

  /* --------------------------------------------------------------- formats */
  const f = (v, d = 2) => finite(v) ? v.toLocaleString("en-CA", { minimumFractionDigits: d, maximumFractionDigits: d }) : "–";
  const money = v => finite(v) ? `${v < 0 ? "−" : ""}$${f(Math.abs(v) / 1e6, 2)}M` : "–";
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const nm = name => String(name).replace(/\bTEG\b/, (t, off) => off === 0 ? "Glycol (TEG)" : "glycol (TEG)");
  const streamName = (m, id) => nm((m.streams.find(s => s.id === id)?.name || id).replace(/ \(via WHRU \/ hot-oil loop\)/, ""));

  /* ---------------------------------------------------------------- charts */
  function compositeSvg(m) {
    const W = 520, H = 330, L = 48, R = 12, T = 14, B = 42;
    const hot = m.composite.hot, cold = m.composite.cold;
    const xmax = Math.max(...hot.map(p => p.x), ...cold.map(p => p.x)) / 1000;
    const ymax = Math.ceil(Math.max(...hot.map(p => p.y), ...cold.map(p => p.y)) / 25) * 25;
    const X = x => L + (x / 1000) / xmax * (W - L - R);
    const Y = y => T + (1 - y / ymax) * (H - T - B);
    const path = pts => pts.map((p, i) => `${i ? "L" : "M"}${X(p.x).toFixed(1)} ${Y(p.y).toFixed(1)}`).join(" ");
    let grid = "";
    for (let y = 0; y <= ymax; y += 50) grid += `<line x1="${L}" x2="${W - R}" y1="${Y(y)}" y2="${Y(y)}" class="sf-grid"/><text x="${L - 8}" y="${Y(y) + 4}" text-anchor="end" class="sf-tick">${y}</text>`;
    const step = xmax > 20 ? 5 : xmax > 8 ? 2 : 1;
    for (let x = 0; x <= xmax + 1e-9; x += step) grid += `<text x="${X(x * 1000)}" y="${H - B + 18}" text-anchor="middle" class="sf-tick">${x}</text>`;
    const t = m.targetsProc;
    return `<svg viewBox="0 0 ${W} ${H}" class="sf-svg" role="img" aria-label="Hot and cold composite curves for the process streams">
      ${grid}
      <path d="${path(hot)}" class="sf-hot"/><path d="${path(cold)}" class="sf-cold"/>
      <text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle" class="sf-axis">Heat flow, MW</text>
      <text x="14" y="${(T + H - B) / 2}" text-anchor="middle" class="sf-axis" transform="rotate(-90 14 ${(T + H - B) / 2})">Temperature, °C</text>
      <g class="sf-legend"><rect x="${L + 10}" y="${T + 4}" width="14" height="4" class="sf-hotfill"/><text x="${L + 30}" y="${T + 11}">Hot streams (give heat)</text>
      <rect x="${L + 10}" y="${T + 24}" width="14" height="4" class="sf-coldfill"/><text x="${L + 30}" y="${T + 31}">Cold streams (need heat)</text></g>
      ${finite(t.pinchHot) ? `<text x="${W - R - 4}" y="${T + 12}" text-anchor="end" class="sf-tick">Pinch ${f(t.pinchHot, 0)} / ${f(t.pinchCold, 0)} °C</text>` : ""}
    </svg>`;
  }

  function npvSvg(m) {
    const rows = m.options.map(o => ({ id: o.id, v: o.econ.npv / 1e6, rec: o === m.recommended }));
    const W = 1100, rowH = 36, H = rows.length * rowH + 20, L = 260, R = 80;
    const vmax = Math.max(1, ...rows.map(r => r.v)), vmin = Math.min(0, ...rows.map(r => r.v));
    const X = v => L + (v - vmin) / (vmax - vmin) * (W - L - R);
    return `<svg viewBox="0 0 ${W} ${H}" class="sf-svg" role="img" aria-label="After-tax NPV by option">
      <line x1="${X(0)}" x2="${X(0)}" y1="4" y2="${H - 8}" class="sf-grid"/>
      ${rows.map((r, i) => { const y = 10 + i * rowH; const x0 = X(Math.min(0, r.v)), x1 = X(Math.max(0, r.v));
        return `<text x="${L - 10}" y="${y + 19}" text-anchor="end" class="sf-barlabel">${r.id} · ${esc(OPTION_INFO[r.id].name)}</text>
        <rect x="${x0}" y="${y + 4}" width="${Math.max(2, x1 - x0)}" height="22" class="${r.rec ? "sf-barrec" : "sf-bar"}"/>
        <text x="${x1 + 6}" y="${y + 19}" class="sf-barval">$${f(r.v, 1)}M</text>`; }).join("")}
    </svg>`;
  }

  /* -------------------------------------------------------------------- UI */
  const STEPS = [["plant", "1", "Plant"], ["heat", "2", "Heat targets"], ["options", "3", "Options"], ["value", "4", "Value"], ["details", "", "Details"]];

  function mount(rootEl, opts = {}) {
    const store = opts.storageKey || "sf-inputs-v1";
    let inp = { ...DEFAULTS };
    try { Object.assign(inp, JSON.parse(localStorage.getItem(store) || "{}")); } catch (e) { /* storage unavailable */ }
    let step = "plant";
    let picked = null; // option id shown in Value
    let m = null;
    let timer = null;

    rootEl.classList.add("sf");
    rootEl.innerHTML = `
      <div class="sf-head">
        ${opts.showTitle === false ? "<div></div>" : `<div><h2 class="sf-title">${esc(opts.title || "Gas Plant Heat Recovery")}</h2>
        <p class="sf-sub">${esc(opts.subtitle || "How much fuel a sour-gas plant could stop burning by reusing its own waste heat, and whether it pays.")}</p></div>`}
        <div class="sf-headbtns">${opts.onDetailed ? `<button type="button" class="sf-link" data-sf-detailed>Detailed engineering view</button>` : ""}
        <button type="button" class="sf-link" data-sf-reset>Reset inputs</button></div>
      </div>
      <div class="sf-summary" data-sf-summary></div>
      <nav class="sf-steps" aria-label="Steps">${STEPS.map(([k, n, l]) => `<button type="button" data-sf-step="${k}" class="sf-step">${n ? `<b>${n}</b>` : ""}<span>${l}</span></button>`).join("")}</nav>
      <div class="sf-body" data-sf-body></div>`;

    const $ = sel => rootEl.querySelector(sel);
    rootEl.addEventListener("click", e => {
      const s = e.target.closest("[data-sf-step]"); if (s) { step = s.dataset.sfStep; draw(); return; }
      const nx = e.target.closest("[data-sf-go]"); if (nx) { step = nx.dataset.sfGo; draw(); rootEl.scrollIntoView({ block: "start", behavior: "smooth" }); return; }
      const pk = e.target.closest("[data-sf-pick]"); if (pk) { picked = pk.dataset.sfPick; step = "value"; draw(); return; }
      if (e.target.closest("[data-sf-reset]")) { inp = { ...DEFAULTS }; picked = null; save(); recompute(); return; }
      if (e.target.closest("[data-sf-detailed]")) { opts.onDetailed(); return; }
      if (e.target.closest("[data-sf-map]")) {
        const cap = opts.mapCapacity ? opts.mapCapacity() : null;
        const note = $("[data-sf-mapnote]");
        if (finite(cap) && cap > 1000) { if (note) note.textContent = `Your selection sizes to ${f(cap, 0)} MMscf/d, more than one plant. Filter the Map to one play, operator or drawn area, then try again.`; }
        else if (finite(cap) && cap > 0) { inp.capacity = Math.max(5, Math.round(cap * 10) / 10); save(); recompute(); }
        else if (note) note.textContent = "No usable selection yet. Pick wells on the Map tab, then try again.";
        return;
      }
      const ex = e.target.closest("[data-sf-export]"); if (ex) { exportFile(ex.dataset.sfExport); }
    });
    rootEl.addEventListener("input", e => {
      const el = e.target.closest("[data-sf-in]"); if (!el) return;
      const k = el.dataset.sfIn;
      inp[k] = el.type === "checkbox" ? el.checked : Number(el.value);
      const out = rootEl.querySelector(`[data-sf-out="${k}"]`); if (out) out.textContent = el.value;
      save();
      clearTimeout(timer); timer = setTimeout(recompute, 150);
    });

    function save() { try { localStorage.setItem(store, JSON.stringify(inp)); } catch (e) { /* storage unavailable */ } }

    function recompute() {
      const clean = { ...inp };
      const lim = { capacity: [5, 1000], acidGasPct: [0, 30], utilPct: [5, 100], dTmin: [2, 40], gasPrice: [0, 50], carbonPct: [0, 200], discountPct: [0, 30] };
      Object.entries(lim).forEach(([k, [lo, hi]]) => { if (!finite(clean[k])) clean[k] = DEFAULTS[k]; clean[k] = Math.min(hi, Math.max(lo, clean[k])); });
      try { m = compute(clean); } catch (err) { m = null; $("[data-sf-body]").innerHTML = `<p class="sf-error">Could not compute: ${esc(err.message)}</p>`; return; }
      draw();
    }

    function num(key, label, unit, step, min, max) {
      return `<label class="sf-field"><span>${label}${unit ? ` <em>${unit}</em>` : ""}</span>
        <input type="number" data-sf-in="${key}" value="${inp[key]}" step="${step}" min="${min}" max="${max}"></label>`;
    }

    function summary() {
      const r = m.recommended;
      return `<div class="sf-kpi"><span>Fired heat today</span><b>${f(MW(m.base.qh))} MW</b></div>
        <div class="sf-kpi"><span>With ${r.id} (${esc(OPTION_INFO[r.id].name)})</span><b>${f(MW(r.qh))} MW</b></div>
        <div class="sf-kpi"><span>After-tax NPV at ${f(m.inp.discountPct, 0)} %</span><b>${money(r.econ.npv)}</b></div>
        <div class="sf-kpi"><span>CO₂e avoided</span><b>${f(r.econ.co2Year1 / 1000, 1)} kt/yr</b></div>
        <div class="sf-kpi"><span>Capital cost (Class 5)</span><b>${money(r.capex)}</b></div>`;
    }

    function plant() {
      const firedRows = m.fired.map(x => `<tr><td>${esc(nm(x.name))}</td><td class="sf-r">${f(MW(x.kw))}</td></tr>`).join("");
      const airRows = m.air.map(x => `<tr><td>${esc(nm(x.name))}</td><td class="sf-r">${f(MW(x.kw))}</td></tr>`).join("");
      const above = m.exhaust ? m.exhaust.cp * (m.exhaust.ts - m.exhaust.tt) : 0;
      return `<p class="sf-lead">Start with the plant. Change its size or feed and every later step updates.</p>
      <div class="sf-cols">
        <div class="sf-card"><h3>Plant inputs</h3>
          ${num("capacity", "Plant capacity", "MMscf/d", 5, 5, 1000)}
          ${opts.mapCapacity ? `<div class="sf-map"><button type="button" class="sf-btn2" data-sf-map>Use my map selection</button><small data-sf-mapnote>Sizes the plant to the wells selected on the Map tab.</small></div>` : ""}
          ${num("acidGasPct", "Acid gas in feed (H₂S + CO₂)", "%", 0.5, 0, 30)}
          ${num("utilPct", "Average utilisation", "%", 5, 5, 100)}
          <label class="sf-check"><input type="checkbox" data-sf-in="inletHeater" ${inp.inletHeater ? "checked" : ""}> Include the winter inlet heater</label>
        </div>
        <div class="sf-card"><h3>Where the heat goes today</h3>
          <div class="sf-mini">
            <div><span>Fired heaters</span><b>${f(MW(m.base.qh))} MW</b></div>
            <div><span>Air coolers</span><b>${f(MW(m.base.qc))} MW</b></div>
            <div><span>Recovered</span><b>${f(MW(m.base.recovered))} MW</b></div>
            <div><span>Turbine exhaust</span><b>${f(MW(above), 1)} MW</b></div>
          </div>
          <table class="sf-table"><tr><th>Fired heat goes to</th><th class="sf-r">MW</th></tr>${firedRows}</table>
          <table class="sf-table"><tr><th>Heat thrown away in air coolers</th><th class="sf-r">MW</th></tr>${airRows}</table>
          <p class="sf-note">Turbine exhaust leaves at ${f(m.exhaust?.ts, 0)} °C; the figure above is the heat available down to a ${f(m.exhaust?.tt, 0)} °C stack.</p>
        </div>
      </div>
      <div class="sf-nav"><span></span><button type="button" class="sf-btn" data-sf-go="heat">Next: heat targets</button></div>`;
    }

    function heat() {
      const tp = m.targetsProc, ta = m.targetsAll;
      return `<p class="sf-lead">Pinch analysis shows the least heating and cooling the plant could need if its streams swapped heat perfectly.</p>
      <div class="sf-cols">
        <div class="sf-card sf-wide"><h3>Composite curves (process streams)</h3>${compositeSvg(m)}
          <label class="sf-field sf-slider"><span>Minimum approach temperature ΔT<sub>min</sub> <em><b data-sf-out="dTmin">${inp.dTmin}</b> °C</em></span>
          <input type="range" min="4" max="30" step="1" data-sf-in="dTmin" value="${inp.dTmin}"></label>
          <p class="sf-note">A smaller ΔT<sub>min</sub> recovers more heat but needs bigger exchangers. 10 °C is the design value.</p>
        </div>
        <div class="sf-card"><h3>Targets at ΔT<sub>min</sub> = ${f(inp.dTmin, 0)} °C</h3>
          <div class="sf-mini sf-mini1">
            <div><span>Fired heat today</span><b>${f(MW(m.base.qh))} MW</b></div>
            <div><span>Least heating, process streams only</span><b>${f(MW(tp.qhMin))} MW</b></div>
            <div><span>Least heating, using turbine exhaust</span><b>${f(MW(ta.qhMin))} MW</b></div>
            <div><span>Least cooling, process streams only</span><b>${f(MW(tp.qcMin))} MW</b></div>
          </div>
          <p class="sf-note">${ta.qhMin < 1 ? "With the exhaust included the plant needs almost no fired heat on paper (a threshold problem). The question becomes how to move that heat, which is what the options compare." : "Using the exhaust lowers the heating target, but some fired heat is still needed."}</p>
        </div>
      </div>
      <div class="sf-nav"><button type="button" class="sf-btn2" data-sf-go="plant">Back</button><button type="button" class="sf-btn" data-sf-go="options">Next: compare options</button></div>`;
    }

    function options() {
      const order = ["A", "S1", "S2", "S3", "S4"];
      const byId = Object.fromEntries(m.options.map(o => [o.id, o]));
      const rows = order.map(id => {
        const o = byId[id]; const info = OPTION_INFO[id];
        if (!o) return `<tr class="sf-out"><td><b>${id}</b></td><td>${esc(info.name)}<small>${esc(info.what)}</small></td><td colspan="5" class="sf-r">Screened out</td><td></td></tr>`;
        const rec = o === m.recommended;
        return `<tr class="${rec ? "sf-rec" : ""}"><td><b>${id}</b></td><td>${esc(info.name)}${rec ? ` <span class="sf-tag">Recommended</span>` : ""}<small>${esc(info.what)}</small></td>
          <td class="sf-r">${f(MW(o.qh))}</td><td class="sf-r">${o.units}</td><td class="sf-r">${money(o.capex)}</td><td class="sf-r">${money(o.econ.npv)}</td><td class="sf-r">${f(o.score, 2)}</td>
          <td>${id === "A" ? "" : `<button type="button" class="sf-btn2 sf-small" data-sf-pick="${id}">Value</button>`}</td></tr>`;
      }).join("");
      const n = m.S2.n;
      const exRows = n.exchangers.filter(x => x.type === "recovery").map(x => `<tr><td>${x.id}</td><td>${esc(streamName(m, x.hot))}</td><td>${esc(streamName(m, x.cold))}</td>
        <td class="sf-r">${f(MW(x.duty))}</td><td class="sf-r">${f(x.area, 0)}</td><td>${m.S2.status[x.id] || ""}</td></tr>`).join("");
      return `<p class="sf-lead">Four ways to cut fired heat, scored on NPV, emissions, capital, payback, number of new units and robustness.</p>
      <div class="sf-card"><h3>Retrofit options</h3>
        <table class="sf-table sf-opt"><tr><th></th><th>Option</th><th class="sf-r">Fired heat, MW</th><th class="sf-r">New units</th><th class="sf-r">Capex</th><th class="sf-r">NPV</th><th class="sf-r">Score (1–5)</th><th></th></tr>${rows}</table>
        <p class="sf-note">Weights: NPV 30 %, CO₂e 20 %, capex 15 %, new units 15 %, payback 10 %, NPV with gas and carbon prices halved 10 %. Target: fired heat at or below ${f(MW(m.base.qh) / 2)} MW (half of today).</p>
      </div>
      <div class="sf-card"><h3>Exchangers in S2 at ΔT<sub>min</sub> = ${f(inp.dTmin, 0)} °C</h3>
        <table class="sf-table"><tr><th>ID</th><th>Heat from</th><th>Heat to</th><th class="sf-r">MW</th><th class="sf-r">Area, m²</th><th>Status</th></tr>${exRows}</table>
        <p class="sf-note">E-01 is the exhaust heat recovery unit; its heat reaches the reboiler through the hot-oil loop. Remaining fired trim: ${f(MW(m.S2.qh))} MW.</p>
      </div>
      <div class="sf-nav"><button type="button" class="sf-btn2" data-sf-go="heat">Back</button><button type="button" class="sf-btn" data-sf-go="value">Next: value</button></div>`;
    }

    function value() {
      const byId = Object.fromEntries(m.options.map(o => [o.id, o]));
      const o = byId[picked] && picked !== "A" ? byId[picked] : m.recommended;
      const e = o.econ;
      return `<p class="sf-lead">What the retrofit is worth after tax, and whether it still pays if prices move against it.</p>
      <div class="sf-cols">
        <div class="sf-card"><h3>Prices</h3>
          ${num("gasPrice", "Gas price (AECO)", "$/GJ", 0.1, 0, 50)}
          ${num("carbonPct", "Carbon price received", "% of TIER", 10, 0, 200)}
          ${num("discountPct", "Discount rate", "%", 1, 0, 30)}
          <p class="sf-note">TIER rises from $100/t in 2027 to $140/t by 2040. Credits have traded well below that, so try 25 to 50 %.</p>
        </div>
        <div class="sf-card"><h3>${o.id} · ${esc(OPTION_INFO[o.id].name)}</h3>
          <div class="sf-mini">
            <div><span>After-tax NPV</span><b>${money(e.npv)}</b></div>
            <div><span>IRR</span><b>${finite(e.irr) ? f(e.irr * 100, 0) + " %" : "–"}</b></div>
            <div><span>Payback</span><b>${finite(e.payback) ? f(e.payback, 1) + " yr" : "–"}</b></div>
            <div><span>Year-1 savings</span><b>${money(e.savingsYear1)}</b></div>
          </div>
          <table class="sf-table"><tr><th>If prices move against it</th><th class="sf-r">NPV</th></tr>
            <tr><td>As entered</td><td class="sf-r">${money(e.npv)}</td></tr>
            <tr><td>Gas and carbon prices halved</td><td class="sf-r">${money(o.low.npv)}</td></tr>
            <tr><td>No carbon value at all</td><td class="sf-r">${money(o.noCarbon.npv)}</td></tr>
            <tr><td>Capex doubled, no carbon value</td><td class="sf-r">${money(o.capex2NoCarbon.npv)}</td></tr></table>
          <p class="sf-note">Pick another option on the Options step to see its numbers here.</p>
        </div>
      </div>
      <div class="sf-card"><h3>NPV by option</h3>${npvSvg(m)}</div>
      <div class="sf-nav"><button type="button" class="sf-btn2" data-sf-go="options">Back</button><button type="button" class="sf-btn2" data-sf-go="details">Details</button></div>`;
    }

    function details() {
      const verb = typeof opts.save === "function" ? "Download" : "Copy";
      const st = m.streams.map(s => `<tr><td>${s.id}</td><td>${esc(nm(s.name))}</td><td>${s.type}</td><td class="sf-r">${f(s.ts, 0)}</td><td class="sf-r">${f(s.tt, 0)}</td><td class="sf-r">${f(s.cp, 1)}</td><td class="sf-r">${f(MW(s.cp * Math.abs(s.ts - s.tt)))}</td></tr>`).join("");
      let checks = [];
      try { checks = engine().runVerification(); } catch (e) { checks = []; }
      const ck = checks.map(c => `<li class="${c.pass ? "sf-pass" : "sf-fail"}">${c.pass ? "Pass" : "Fail"}: ${esc(c.title)}</li>`).join("");
      return `<p class="sf-lead">The numbers behind the steps, for checking and for the report.</p>
      <div class="sf-card"><h3>Stream table</h3>
        <table class="sf-table"><tr><th>ID</th><th>Stream</th><th>Type</th><th class="sf-r">From, °C</th><th class="sf-r">To, °C</th><th class="sf-r">CP, kW/K</th><th class="sf-r">Duty, MW</th></tr>${st}</table>
        <p class="sf-note">Generated from rules of thumb scaled to plant size (screening estimates, to be checked against a process simulation).</p>
      </div>
      <div class="sf-cols">
        <div class="sf-card"><h3>Main assumptions</h3><ul class="sf-list">
          <li>MDEA 45 wt %, reboiler at 0.12 kg steam per litre of lean amine; TEG reboiler 204 °C</li>
          <li>Gas turbines 75 kW per MMscf/d; exhaust 480 °C, 150 °C stack limit</li>
          <li>Existing exchangers: lean/rich amine and glycol/glycol at 10 °C approach</li>
          <li>Heaters 85 % efficient, 8,400 h/yr, 0.051 t CO₂e/GJ</li>
          <li>Exchanger cost: Turton correlation, CEPCI 800, ×1.3 install, ×1.2 contingency (Class 5)</li>
          <li>23 % tax, 10-year depreciation, 20-year life, 3 % O&amp;M</li>
          <li>S4 capital $0.25M at 100 MMscf/d, scaled by the six-tenths rule</li></ul></div>
        <div class="sf-card"><h3>Engine checks</h3><ul class="sf-list">${ck || "<li>Checks not available.</li>"}</ul>
          <p class="sf-note">The pinch engine is checked against published textbook problems every time this page loads.</p>
          <div class="sf-exports"><button type="button" class="sf-btn2" data-sf-export="streams">${verb} streams (CSV)</button>
          <button type="button" class="sf-btn2" data-sf-export="options">${verb} options (CSV)</button>
          <button type="button" class="sf-btn2" data-sf-export="case">${verb} case (JSON)</button></div>
          <div class="sf-exportbox" data-sf-exportbox hidden><p class="sf-note"></p><textarea readonly rows="6"></textarea></div></div>
      </div>
      <div class="sf-nav"><button type="button" class="sf-btn2" data-sf-go="value">Back</button><span></span></div>`;
    }

    function exportFile(kind) {
      if (!m) return;
      let text = "", name = "", type = "text/csv";
      if (kind === "streams") {
        text = "id,name,type,supply_C,target_C,cp_kW_per_K,duty_kW\n" + m.streams.map(s => [s.id, `"${s.name}"`, s.type, s.ts, s.tt, s.cp.toFixed(3), (s.cp * Math.abs(s.ts - s.tt)).toFixed(1)].join(",")).join("\n");
        name = "streams.csv";
      } else if (kind === "options") {
        text = "option,name,fired_heat_kW,air_cooling_kW,capex,npv,irr,payback_yr,co2_t_per_yr,score,rank\n" + m.options.map(o => [o.id, `"${OPTION_INFO[o.id].name}"`, o.qh.toFixed(0), o.qc.toFixed(0), o.capex.toFixed(0), o.econ.npv.toFixed(0), finite(o.econ.irr) ? o.econ.irr.toFixed(4) : "", finite(o.econ.payback) ? o.econ.payback.toFixed(2) : "", (o.econ.co2Year1 || 0).toFixed(0), (o.score || 0).toFixed(3), o.rank].join(",")).join("\n");
        name = "options.csv";
      } else {
        text = JSON.stringify({ inputs: m.inp, basis: m.basis, base: { qh: m.base.qh, qc: m.base.qc, recovered: m.base.recovered },
          options: m.options.map(o => ({ id: o.id, qh: o.qh, qc: o.qc, capex: o.capex, npv: o.econ.npv, irr: o.econ.irr, payback: o.econ.payback, co2Year1: o.econ.co2Year1, score: o.score, rank: o.rank })) }, null, 2);
        name = "design-case.json"; type = "application/json";
      }
      const box = rootEl.querySelector("[data-sf-exportbox]");
      const show = (msg, withText) => { if (!box) return; box.hidden = false; box.querySelector("p").textContent = msg;
        const ta = box.querySelector("textarea"); ta.hidden = !withText; ta.value = withText ? text : ""; };
      const copy = lead => {
        try {
          navigator.clipboard.writeText(text).then(() => show(`${lead}Copied ${name} to the clipboard. Paste it into Excel or a text file.`, false),
            () => show(`${lead}Select the text below and copy it (${name}).`, true));
        } catch (e) { show(`${lead}Select the text below and copy it (${name}).`, true); }
      };
      if (typeof opts.save === "function") {
        Promise.resolve().then(() => opts.save({ filename: name, data: text, type })).then(
          () => show(`Saved ${name}.`, false),
          err => { if (err && err.code === "declined") { if (box) box.hidden = true; return; }
            if (err && err.code === "rate_limited") { show("A save prompt is already open. Try again in a moment.", false); return; }
            copy("Saving a file is not available here. "); });
        return;
      }
      copy("");
    }

    function draw() {
      if (!m) return;
      $("[data-sf-summary]").innerHTML = summary();
      rootEl.querySelectorAll("[data-sf-step]").forEach(b => b.classList.toggle("sf-on", b.dataset.sfStep === step));
      const view = { plant, heat, options, value, details }[step] || plant;
      const active = document.activeElement;
      const key = active && active.dataset ? active.dataset.sfIn : null;
      const pos = key && active.type !== "range" && active.selectionStart != null ? active.selectionStart : null;
      $("[data-sf-body]").innerHTML = view();
      if (key) { const el = rootEl.querySelector(`[data-sf-in="${key}"]`); if (el) { el.focus(); try { if (pos != null) el.setSelectionRange(pos, pos); } catch (e) { /* number inputs */ } } }
    }

    recompute();
    return { refresh: recompute, compute: () => m };
  }

  const api = { compute, mount, DEFAULTS, OPTION_INFO, BASIS, ECON, TIER, COST, UTIL, WEIGHTS, BASE_MATCHES, MATCHES, MIN_DUTY };
  if (typeof module === "object" && module.exports) module.exports = api;
  root.SimpleFacility = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
