/* ==========================================================================
   CAPSTONE FACILITY DESIGN ENGINE (CHE 482)
   Pure calculation layer: type-curve forecast, gas-plant stream generation,
   pinch targeting (problem table algorithm), MER network synthesis by
   temperature-interval transshipment, exchanger costing, retrofit economics
   and weighted option screening. No DOM access; testable in Node.
   ========================================================================== */
(function (root) {
  "use strict";

  const EPS = 1e-9;
  const KMOL_H_PER_MMSCFD = 1e6 / 379.49 * 0.45359237 / 24; // 60 °F, 14.696 psia ideal-gas basis
  const KWH_TO_GJ = 0.0036;

  const finite = value => typeof value === "number" && Number.isFinite(value);
  const clamp = (value, lo, hi) => Math.min(hi, Math.max(lo, value));
  const sum = values => values.reduce((total, value) => total + (finite(value) ? value : 0), 0);
  const median = values => {
    const sorted = values.filter(finite).sort((a, b) => a - b);
    if (!sorted.length) return null;
    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  };

  function lmtd(dt1, dt2) {
    const a = Math.max(dt1, 1e-6);
    const b = Math.max(dt2, 1e-6);
    if (Math.abs(a - b) < 1e-6) return (a + b) / 2;
    return (a - b) / Math.log(a / b);
  }

  function contribution(stream, dTmin) {
    return dTmin / 2 + (finite(stream.dtc) ? stream.dtc : 0);
  }

  function streamDuty(stream) {
    return Math.abs(stream.ts - stream.tt) * stream.cp;
  }

  function validateStreams(streams) {
    const issues = [];
    streams.forEach(stream => {
      if (!finite(stream.ts) || !finite(stream.tt) || !finite(stream.cp)) issues.push(`${stream.id}: supply, target and CP must be numbers.`);
      else if (stream.cp <= 0) issues.push(`${stream.id}: CP must be positive.`);
      else if (stream.type === "hot" && stream.ts <= stream.tt) issues.push(`${stream.id}: a hot stream must cool (supply above target).`);
      else if (stream.type === "cold" && stream.ts >= stream.tt) issues.push(`${stream.id}: a cold stream must heat (target above supply).`);
      if (!finite(stream.h) || stream.h <= 0) issues.push(`${stream.id}: film coefficient h must be positive.`);
    });
    return issues;
  }

  /* ------------------------------------------------------------------------
     1. PROBLEM TABLE ALGORITHM (Linnhoff & Flower; Linnhoff & Hindmarsh)
     ------------------------------------------------------------------------ */
  function shiftedRange(stream, dTmin) {
    const c = contribution(stream, dTmin);
    if (stream.type === "hot") return { hi: stream.ts - c, lo: stream.tt - c };
    return { hi: stream.tt + c, lo: stream.ts + c };
  }

  function problemTable(streams, dTmin) {
    const active = streams.filter(stream => stream.cp > 0 && stream.ts !== stream.tt);
    const bounds = [...new Set(active.flatMap(stream => {
      const range = shiftedRange(stream, dTmin);
      return [round6(range.hi), round6(range.lo)];
    }))].sort((a, b) => b - a);
    const intervals = [];
    for (let k = 0; k < bounds.length - 1; k++) {
      const hi = bounds[k];
      const lo = bounds[k + 1];
      let cpHot = 0;
      let cpCold = 0;
      const hot = [];
      const cold = [];
      active.forEach(stream => {
        const range = shiftedRange(stream, dTmin);
        if (range.lo <= lo + EPS && range.hi >= hi - EPS) {
          if (stream.type === "hot") { cpHot += stream.cp; hot.push(stream.id); }
          else { cpCold += stream.cp; cold.push(stream.id); }
        }
      });
      const deltaH = (cpHot - cpCold) * (hi - lo);
      intervals.push({ k, hi, lo, cpHot, cpCold, netCp: cpHot - cpCold, deltaH, hot, cold });
    }
    let running = 0;
    let minRunning = 0;
    const infeasible = [0];
    intervals.forEach(interval => {
      running += interval.deltaH;
      interval.cascadeOut = running;
      infeasible.push(running);
      minRunning = Math.min(minRunning, running);
    });
    const qhMin = Math.max(0, -minRunning);
    const feasible = infeasible.map(value => value + qhMin);
    intervals.forEach((interval, index) => {
      interval.feasibleIn = feasible[index];
      interval.feasibleOut = feasible[index + 1];
    });
    const qcMin = feasible[feasible.length - 1] ?? 0;
    const tolerance = 1e-7 * Math.max(1, sum(active.map(streamDuty)));
    const pinchIndices = [];
    feasible.forEach((value, index) => {
      if (Math.abs(value) <= tolerance && index > 0 && index < feasible.length - 1) pinchIndices.push(index);
    });
    if (!pinchIndices.length && qhMin > tolerance && qcMin > tolerance) {
      // Numerical guard: choose the minimum interior boundary.
      let best = -1;
      let bestValue = Infinity;
      feasible.forEach((value, index) => {
        if (index > 0 && index < feasible.length - 1 && value < bestValue) { bestValue = value; best = index; }
      });
      if (best >= 0 && bestValue <= tolerance * 1e3) pinchIndices.push(best);
    }
    const pinchShifted = pinchIndices.length ? bounds[pinchIndices[0]] : null;
    const threshold = !pinchIndices.length
      ? (qhMin <= tolerance ? "hot-utility threshold (no hot utility required)" : qcMin <= tolerance ? "cold-utility threshold (no cold utility required)" : "no interior pinch")
      : null;
    return {
      dTmin,
      bounds,
      intervals,
      cascade: feasible.map((value, index) => ({ shiftedT: bounds[index], heat: value })),
      qhMin,
      qcMin,
      pinchShifted,
      pinchHot: pinchShifted === null ? null : pinchShifted + dTmin / 2,
      pinchCold: pinchShifted === null ? null : pinchShifted - dTmin / 2,
      pinchCount: pinchIndices.length,
      threshold,
      totalHot: sum(active.filter(stream => stream.type === "hot").map(streamDuty)),
      totalCold: sum(active.filter(stream => stream.type === "cold").map(streamDuty)),
    };
  }

  function round6(value) {
    return Math.round(value * 1e6) / 1e6;
  }

  /* ------------------------------------------------------------------------
     2. COMPOSITE AND GRAND COMPOSITE CURVES
     ------------------------------------------------------------------------ */
  function compositeCurve(streams, type) {
    const subset = streams.filter(stream => stream.type === type && stream.cp > 0);
    const temps = [...new Set(subset.flatMap(stream => [stream.ts, stream.tt]))].sort((a, b) => a - b);
    const points = [];
    let enthalpy = 0;
    if (!temps.length) return points;
    points.push({ x: 0, y: temps[0] });
    for (let index = 0; index < temps.length - 1; index++) {
      const lo = temps[index];
      const hi = temps[index + 1];
      const cp = sum(subset.filter(stream => Math.min(stream.ts, stream.tt) <= lo + EPS && Math.max(stream.ts, stream.tt) >= hi - EPS).map(stream => stream.cp));
      enthalpy += cp * (hi - lo);
      points.push({ x: enthalpy, y: hi });
    }
    return points;
  }

  function compositeCurves(streams, targets) {
    const hot = compositeCurve(streams, "hot");
    const cold = compositeCurve(streams, "cold").map(point => ({ x: point.x + targets.qcMin, y: point.y }));
    return { hot, cold };
  }

  function grandComposite(targets) {
    return targets.cascade.map(point => ({ x: point.heat, y: point.shiftedT }));
  }

  /* ------------------------------------------------------------------------
     3. MER NETWORK SYNTHESIS — TEMPERATURE-INTERVAL TRANSSHIPMENT
     Heat supplied by hot streams in a shifted-temperature interval may be
     used by cold-stream demand in the same or any lower interval. A top-down
     sweep allocates pooled heat, preferring existing matches (fewer units),
     then non-vented sources, then the largest remaining source. Hot utility
     fills any shortfall, so total hot utility equals the PTA minimum.
     ------------------------------------------------------------------------ */
  function synthesizeNetwork(streams, dTmin, options = {}) {
    const utilities = options.utilities || {};
    const hotUtility = { supply: 300, return: 250, h: 0.8, label: "Hot oil (fired heater)", ...(utilities.hot || {}) };
    const coldUtility = { supply: 30, return: 40, h: 0.45, label: "Air cooler", ...(utilities.cold || {}) };
    const forbidden = new Set((options.forbidden || []).map(pair => `${pair[0]}|${pair[1]}`));
    const targets = options.targets || problemTable(streams, dTmin);
    const byId = new Map(streams.map(stream => [stream.id, stream]));
    const intervals = targets.intervals;
    const pinch = targets.pinchShifted;
    const regionOf = interval => (pinch === null ? "single" : interval.lo >= pinch - 1e-7 ? "above" : "below");
    const contrib = new Map(streams.map(stream => [stream.id, contribution(stream, dTmin)]));
    const supplyIn = (stream, interval) => {
      const range = shiftedRange(stream, dTmin);
      const overlap = Math.max(0, Math.min(range.hi, interval.hi) - Math.max(range.lo, interval.lo));
      return overlap * stream.cp;
    };

    const pool = [];
    const allocations = [];
    const matchKeys = new Set();
    let hotUtilityUsed = 0;

    intervals.forEach(interval => {
      const region = regionOf(interval);
      streams.filter(stream => stream.type === "hot").forEach(stream => {
        const amount = supplyIn(stream, interval);
        if (amount > EPS) pool.push({ hot: stream.id, amount, from: interval.k, soft: Boolean(stream.soft) });
      });
      streams.filter(stream => stream.type === "cold").forEach(cold => {
        let demand = supplyIn(cold, interval);
        if (demand <= EPS) return;
        const remainingByStream = new Map();
        pool.forEach(entry => remainingByStream.set(entry.hot, (remainingByStream.get(entry.hot) || 0) + entry.amount));
        const candidates = pool
          .filter(entry => entry.amount > EPS && !forbidden.has(`${entry.hot}|${cold.id}`))
          .sort((a, b) => {
            const aMatch = matchKeys.has(`${a.hot}|${cold.id}|${region}`) ? 1 : 0;
            const bMatch = matchKeys.has(`${b.hot}|${cold.id}|${region}`) ? 1 : 0;
            if (aMatch !== bMatch) return bMatch - aMatch;
            if (a.soft !== b.soft) return a.soft ? 1 : -1;
            const aRemain = remainingByStream.get(a.hot) || 0;
            const bRemain = remainingByStream.get(b.hot) || 0;
            if (Math.abs(aRemain - bRemain) > EPS) return bRemain - aRemain;
            return a.from - b.from;
          });
        for (const entry of candidates) {
          if (demand <= EPS) break;
          const used = Math.min(entry.amount, demand);
          entry.amount -= used;
          demand -= used;
          allocations.push({ hot: entry.hot, cold: cold.id, q: used, hotInterval: entry.from, coldInterval: interval.k, region });
          matchKeys.add(`${entry.hot}|${cold.id}|${region}`);
        }
        if (demand > EPS) {
          hotUtilityUsed += demand;
          allocations.push({ hot: "HU", cold: cold.id, q: demand, hotInterval: null, coldInterval: interval.k, region });
        }
      });
    });

    const vented = [];
    pool.forEach(entry => {
      if (entry.amount <= EPS) return;
      const interval = intervals[entry.from];
      const region = regionOf(interval);
      if (entry.soft) vented.push({ hot: entry.hot, q: entry.amount, hotInterval: entry.from, region });
      else allocations.push({ hot: entry.hot, cold: "CU", q: entry.amount, hotInterval: entry.from, coldInterval: null, region });
    });

    // Area per allocation from interval temperatures (counter-current within each interval pair).
    const realHot = (id, shifted) => shifted + contrib.get(id);
    const realCold = (id, shifted) => shifted - contrib.get(id);
    const units = new Map();
    allocations.forEach(alloc => {
      const isHeater = alloc.hot === "HU";
      const isCooler = alloc.cold === "CU";
      const hotStream = byId.get(alloc.hot);
      const coldStream = byId.get(alloc.cold);
      let hotTop, hotBottom, coldTop, coldBottom, hHot, hCold;
      if (isHeater) {
        const ci = intervals[alloc.coldInterval];
        coldTop = realCold(alloc.cold, ci.hi);
        coldBottom = realCold(alloc.cold, ci.lo);
        hotTop = hotUtility.supply;
        hotBottom = hotUtility.return;
        hHot = hotUtility.h;
        hCold = coldStream.h;
      } else if (isCooler) {
        const hi = intervals[alloc.hotInterval];
        hotTop = realHot(alloc.hot, hi.hi);
        hotBottom = realHot(alloc.hot, hi.lo);
        coldTop = coldUtility.return;
        coldBottom = coldUtility.supply;
        hHot = hotStream.h;
        hCold = coldUtility.h;
      } else {
        const hi = intervals[alloc.hotInterval];
        const ci = intervals[alloc.coldInterval];
        hotTop = realHot(alloc.hot, hi.hi);
        hotBottom = realHot(alloc.hot, hi.lo);
        coldTop = realCold(alloc.cold, ci.hi);
        coldBottom = realCold(alloc.cold, ci.lo);
        hHot = hotStream.h;
        hCold = coldStream.h;
      }
      const dt1 = hotTop - coldTop;
      const dt2 = hotBottom - coldBottom;
      const driving = lmtd(dt1, dt2);
      const u = 1 / (1 / hHot + 1 / hCold);
      const area = alloc.q / (u * driving);
      const type = isHeater ? "heater" : isCooler ? "cooler" : "recovery";
      const key = `${alloc.hot}|${alloc.cold}|${alloc.region}`;
      if (!units.has(key)) {
        units.set(key, {
          key,
          type,
          hot: alloc.hot,
          cold: alloc.cold,
          region: alloc.region,
          duty: 0,
          area: 0,
          minApproach: Infinity,
          hotIn: -Infinity,
          hotOut: Infinity,
          coldIn: Infinity,
          coldOut: -Infinity,
          u,
        });
      }
      const unit = units.get(key);
      unit.duty += alloc.q;
      unit.area += area;
      unit.minApproach = Math.min(unit.minApproach, dt1, dt2);
      if (!isHeater) { unit.hotIn = Math.max(unit.hotIn, hotTop); unit.hotOut = Math.min(unit.hotOut, hotBottom); }
      if (!isCooler) { unit.coldIn = Math.min(unit.coldIn, coldBottom); unit.coldOut = Math.max(unit.coldOut, coldTop); }
    });

    // Energy relaxation: remove recovery matches below a minimum duty and
    // return their heat to the utilities (heater on the cold stream, cooler or
    // stack on the hot stream). Hot utility then exceeds the target by exactly
    // the relaxed duty, which is reported.
    const minRecoveryDuty = Math.max(0, Number(options.minRecoveryDuty) || 0);
    const relaxedUnits = [];
    if (minRecoveryDuty > 0) {
      const addUtility = (type, hotId, coldId, region, duty, area, approach, temps) => {
        const key = `${hotId}|${coldId}|${region}`;
        if (!units.has(key)) {
          units.set(key, { key, type, hot: hotId, cold: coldId, region, duty: 0, area: 0, minApproach: Infinity, hotIn: -Infinity, hotOut: Infinity, coldIn: Infinity, coldOut: -Infinity, u: duty / Math.max(area, 1e-9) });
        }
        const unit = units.get(key);
        unit.duty += duty;
        unit.area += area;
        unit.minApproach = Math.min(unit.minApproach, approach);
        if (type === "cooler") { unit.hotIn = Math.max(unit.hotIn, temps.hotIn); unit.hotOut = Math.min(unit.hotOut, temps.hotOut); }
        if (type === "heater") { unit.coldIn = Math.min(unit.coldIn, temps.coldIn); unit.coldOut = Math.max(unit.coldOut, temps.coldOut); }
      };
      const keep = new Set((options.keepPairs || []).map(pair => `${pair[0]}|${pair[1]}`));
      let allowance = finite(options.maxRelaxedDuty) ? Math.max(0, options.maxRelaxedDuty) : Infinity;
      const candidates = [...units]
        .filter(([, unit]) => unit.type === "recovery" && unit.duty < minRecoveryDuty && !keep.has(`${unit.hot}|${unit.cold}`))
        .sort((a, b) => a[1].duty - b[1].duty);
      for (const [key, unit] of candidates) {
        if (unit.duty > allowance + 1e-9) continue;
        allowance -= unit.duty;
        units.delete(key);
        relaxedUnits.push({ hot: unit.hot, cold: unit.cold, region: unit.region, duty: unit.duty, area: unit.area });
        const coldStream = byId.get(unit.cold);
        const hotStream = byId.get(unit.hot);
        const heaterDt1 = hotUtility.supply - unit.coldOut;
        const heaterDt2 = hotUtility.return - unit.coldIn;
        const heaterU = 1 / (1 / hotUtility.h + 1 / coldStream.h);
        addUtility("heater", "HU", unit.cold, unit.region, unit.duty, unit.duty / (heaterU * lmtd(heaterDt1, heaterDt2)), Math.min(heaterDt1, heaterDt2), { coldIn: unit.coldIn, coldOut: unit.coldOut });
        hotUtilityUsed += unit.duty;
        if (hotStream.soft) {
          vented.push({ hot: unit.hot, q: unit.duty, hotInterval: null, region: unit.region });
        } else {
          const coolerDt1 = unit.hotIn - coldUtility.return;
          const coolerDt2 = unit.hotOut - coldUtility.supply;
          const coolerU = 1 / (1 / hotStream.h + 1 / coldUtility.h);
          addUtility("cooler", unit.hot, "CU", unit.region, unit.duty, unit.duty / (coolerU * lmtd(coolerDt1, coolerDt2)), Math.min(coolerDt1, coolerDt2), { hotIn: unit.hotIn, hotOut: unit.hotOut });
        }
      }
    }

    const order = { recovery: 0, heater: 1, cooler: 2 };
    const regionOrder = { above: 0, single: 1, below: 2 };
    const exchangers = [...units.values()]
      .filter(unit => unit.duty > 1e-6)
      .sort((a, b) => order[a.type] - order[b.type] || regionOrder[a.region] - regionOrder[b.region] || b.duty - a.duty)
      .map((unit, index) => ({ ...unit, id: `${unit.type === "recovery" ? "E" : unit.type === "heater" ? "F" : "AC"}-${String(index + 1).padStart(2, "0")}` }));
    // Re-number per type for readability.
    const counters = { recovery: 0, heater: 0, cooler: 0 };
    exchangers.forEach(unit => {
      counters[unit.type] += 1;
      // Tags: E = heat recovery exchanger, F = fired-heat duty (hot oil from a fired heater), AC = air cooler.
      // Different letters from the stream IDs (H1..H6 hot, C1..C5 cold) so a tag never reads like a stream.
      const prefix = unit.type === "recovery" ? "E" : unit.type === "heater" ? "F" : "AC";
      unit.id = `${prefix}-${String(counters[unit.type]).padStart(2, "0")}`;
      unit.effectiveU = unit.duty / Math.max(unit.area, 1e-9);
    });

    const qc = sum(exchangers.filter(unit => unit.type === "cooler").map(unit => unit.duty));
    const ventedQ = sum(vented.map(entry => entry.q));
    const recovery = sum(exchangers.filter(unit => unit.type === "recovery").map(unit => unit.duty));
    const minApproach = Math.min(...exchangers.filter(unit => unit.type === "recovery").map(unit => unit.minApproach), Infinity);
    const nStreamsAbove = new Set();
    const nStreamsBelow = new Set();
    allocations.forEach(alloc => {
      const set = alloc.region === "below" ? nStreamsBelow : nStreamsAbove;
      set.add(alloc.hot);
      set.add(alloc.cold);
    });
    const minUnits = pinch === null
      ? Math.max(0, nStreamsAbove.size - 1)
      : Math.max(0, nStreamsAbove.size - 1) + Math.max(0, nStreamsBelow.size - 1);
    return {
      dTmin,
      targets,
      exchangers,
      allocations,
      vented,
      relaxedUnits,
      relaxedDuty: sum(relaxedUnits.map(unit => unit.duty)),
      minRecoveryDuty,
      qh: hotUtilityUsed,
      qc,
      ventedQ,
      recovery,
      totalArea: sum(exchangers.map(unit => unit.area)),
      unitCount: exchangers.length,
      recoveryUnits: exchangers.filter(unit => unit.type === "recovery").length,
      minUnitsTarget: minUnits,
      minApproach,
      hotUtility,
      coldUtility,
    };
  }

  /* ------------------------------------------------------------------------
     4. EXISTING (BASE-CASE) TWO-STREAM EXCHANGERS
     ------------------------------------------------------------------------ */
  function twoStreamMaxDuty(hot, cold, approach) {
    const qMax = Math.min(streamDuty(hot), streamDuty(cold));
    const feasible = q => {
      const hotOut = hot.ts - q / hot.cp;
      const coldOut = cold.ts + q / cold.cp;
      return hot.ts - coldOut >= approach - 1e-9 && hotOut - cold.ts >= approach - 1e-9;
    };
    if (!(hot.ts - cold.ts >= approach)) return { q: 0, area: 0 };
    let lo = 0;
    let hi = qMax;
    if (feasible(hi)) lo = hi;
    else {
      for (let iteration = 0; iteration < 80; iteration++) {
        const mid = (lo + hi) / 2;
        if (feasible(mid)) lo = mid;
        else hi = mid;
      }
    }
    const q = lo;
    const hotOut = hot.ts - q / hot.cp;
    const coldOut = cold.ts + q / cold.cp;
    const u = 1 / (1 / hot.h + 1 / cold.h);
    const area = q > 0 ? q / (u * lmtd(hot.ts - coldOut, hotOut - cold.ts)) : 0;
    return { q, area, hotOut, coldOut };
  }

  function baseCase(streams, baseMatches, approach) {
    const byId = new Map(streams.map(stream => [stream.id, stream]));
    const matches = [];
    const usedHot = new Map();
    const usedCold = new Map();
    (baseMatches || []).forEach(([hotId, coldId]) => {
      const hot = byId.get(hotId);
      const cold = byId.get(coldId);
      if (!hot || !cold || hot.type !== "hot" || cold.type !== "cold") return;
      const result = twoStreamMaxDuty(hot, cold, approach);
      matches.push({ hot: hotId, cold: coldId, ...result });
      usedHot.set(hotId, (usedHot.get(hotId) || 0) + result.q);
      usedCold.set(coldId, (usedCold.get(coldId) || 0) + result.q);
    });
    const recovered = sum(matches.map(match => match.q));
    const qh = sum(streams.filter(stream => stream.type === "cold").map(stream => streamDuty(stream) - (usedCold.get(stream.id) || 0)));
    const qc = sum(streams.filter(stream => stream.type === "hot" && !stream.soft).map(stream => streamDuty(stream) - (usedHot.get(stream.id) || 0)));
    return { matches, recovered, qh, qc, approach };
  }

  /* ------------------------------------------------------------------------
     5. EQUIPMENT COST (Turton et al. purchased-cost form, CEPCI-escalated)
     ------------------------------------------------------------------------ */
  function exchangerInstalledCost(area, cost) {
    const { k1, k2, k3, aMin, aMax, fbm, cepciBase, cepciNow, fx } = cost;
    if (!(area > 0)) return { cost: 0, shells: 0, clamped: false };
    const shells = Math.max(1, Math.ceil(area / aMax));
    const perShell = area / shells;
    const sized = Math.max(perShell, aMin);
    const log = Math.log10(sized);
    const purchasedUsd2001 = Math.pow(10, k1 + k2 * log + k3 * log * log);
    const installed = purchasedUsd2001 * fbm * (cepciNow / cepciBase) * fx * shells;
    return { cost: installed, shells, clamped: perShell < aMin };
  }

  /* ------------------------------------------------------------------------
     6. TYPE CURVE AND PLANT INLET FORECAST
     ------------------------------------------------------------------------ */
  function hyperbolicCumFactor(D, b, T) {
    // ∫0^T (1 + b D t)^(-1/b) dt  (rate normalised to qi = 1)
    if (D <= 1e-12) return T;
    if (Math.abs(b) < 1e-9) return (1 - Math.exp(-D * T)) / D;
    if (Math.abs(b - 1) < 1e-9) return Math.log(1 + D * T) / D;
    return (Math.pow(1 + b * D * T, 1 - 1 / b) - 1) / (D * (b - 1));
  }

  function calibrateDecline(ratio12to3, b) {
    // Solve nominal initial decline D (1/yr) so avg(0–1 yr)/avg(0–0.25 yr) equals the observed ratio.
    const target = clamp(ratio12to3, 0.05, 0.9999);
    const f = D => (hyperbolicCumFactor(D, b, 1) / 1) / (hyperbolicCumFactor(D, b, 0.25) / 0.25) - target;
    let lo = 1e-6;
    let hi = 200;
    if (f(lo) < 0) return lo;
    if (f(hi) > 0) return hi;
    for (let iteration = 0; iteration < 200; iteration++) {
      const mid = Math.sqrt(lo * hi);
      if (f(mid) > 0) lo = mid;
      else hi = mid;
    }
    return Math.sqrt(lo * hi);
  }

  function annualRates(q12, D, b, years, terminalDecline) {
    // Modified hyperbolic: switch to exponential when nominal decline falls to the terminal rate.
    const qiFactor = 1 / hyperbolicCumFactor(D, b, 1);
    const qi = q12 * qiFactor;
    const dLim = terminalDecline > 0 ? -Math.log(1 - Math.min(terminalDecline, 0.99)) : 0;
    const tSwitch = dLim > 0 && D > dLim && b > 0 ? (D / dLim - 1) / (b * D) : Infinity;
    const qSwitch = Number.isFinite(tSwitch) ? qi * Math.pow(1 + b * D * tSwitch, -1 / b) : 0;
    const cum = t => {
      if (t <= tSwitch) return qi * hyperbolicCumFactor(D, b, t);
      const before = qi * hyperbolicCumFactor(D, b, tSwitch);
      return before + qSwitch * (1 - Math.exp(-dLim * (t - tSwitch))) / dLim;
    };
    const rates = [];
    for (let year = 1; year <= years; year++) rates.push(cum(year) - cum(year - 1));
    return { qi, rates, tSwitch };
  }

  function plantForecast({ q12, D, b, terminalDecline, wellsPerYear, devYears, horizon }) {
    const curve = annualRates(q12, D, b, horizon, terminalDecline);
    const inlet = [];
    for (let year = 1; year <= horizon; year++) {
      let total = 0;
      for (let cohort = 1; cohort <= Math.min(devYears, year); cohort++) {
        total += wellsPerYear * curve.rates[year - cohort];
      }
      inlet.push(total / 1000); // mcf/d → MMscf/d
    }
    const peak = Math.max(0, ...inlet);
    return { curve, inlet, peak, peakYear: inlet.indexOf(peak) + 1 };
  }

  /* ------------------------------------------------------------------------
     7. GAS-PLANT STREAM GENERATION FROM A STATED BASIS
     ------------------------------------------------------------------------ */
  function generateGasPlantStreams(basis) {
    const Q = basis.capacity; // MMscf/d
    const gasKmolH = Q * KMOL_H_PER_MMSCFD;
    const cpGas = gasKmolH * basis.gasCpMolar / 3600; // kW/K
    const acidKmolH = gasKmolH * basis.acidGasPct / 100;
    const amineMolarity = basis.amineWtPct / 100 * basis.amineDensity / 119.16; // kmol/m3 MDEA
    const amineM3H = acidKmolH / Math.max(basis.acidPickup * amineMolarity, 1e-9);
    const amineKgS = amineM3H * basis.amineDensity / 3600;
    const cpAmine = amineKgS * basis.amineCp;
    const reboilerKw = amineM3H * basis.steamRatio * 1000 * basis.steamLatent / 3600; // kg/L × L/m3 × kJ/kg
    const condenserKw = reboilerKw * basis.condenserFraction;
    const waterKgS = Q * basis.waterRemoved * 0.45359237 / 86400;
    const tegKgS = waterKgS * basis.tegRatio * 3.78541 / 0.45359237 * 1.12; // gal/lb → L/kg × kg/L (TEG 1.12 kg/L)
    const cpTeg = tegKgS * basis.tegCp;
    const tegReboilerKw = cpTeg * (basis.tegReboilerT - basis.tegFeedT) + waterKgS * 2257 * (1 + basis.tegReflux);
    const compKw = Q * basis.compressionKwPerMmscfd;
    const exhaustKgS = compKw / 1000 * basis.exhaustKgPerSPerMw;
    const cpExhaust = exhaustKgS * basis.exhaustCp;
    const streams = [];
    const add = stream => { if (stream.cp > 1e-6) streams.push(stream); };
    if (basis.includeInletCompression) add({ id: "H1", name: "Inlet compressor discharge", type: "hot", ts: basis.compDischargeT, tt: basis.gasCoolT, cp: cpGas, h: 0.35, group: "Compression", basisNote: "Gas molar flow × molar Cp" });
    add({ id: "H2", name: "Sales compressor discharge", type: "hot", ts: basis.compDischargeT + 5, tt: basis.gasCoolT, cp: cpGas, h: 0.35, group: "Compression", basisNote: "Gas molar flow × molar Cp" });
    add({ id: "H3", name: "Lean amine (regenerator bottoms)", type: "hot", ts: basis.leanAmineT, tt: basis.absorberLeanT, cp: cpAmine, h: 1.2, group: "Amine", basisNote: "Stoichiometric MDEA circulation × solution Cp" });
    add({ id: "H4", name: "Regenerator overhead condenser", type: "hot", ts: 102, tt: 50, cp: condenserKw / 52, h: 1.5, group: "Amine", basisNote: "Condenser duty as fraction of reboiler duty, linearised" });
    add({ id: "H5", name: "Lean TEG (reboiler outlet)", type: "hot", ts: basis.tegReboilerT, tt: 60, cp: cpTeg, h: 0.6, group: "Dehydration", basisNote: "TEG circulation × TEG Cp" });
    if (basis.includeTurbineExhaust) add({ id: "H6", name: "Gas-turbine exhaust (via WHRU / hot-oil loop)", type: "hot", ts: basis.exhaustT, tt: basis.stackT, cp: cpExhaust, h: 0.06, dtc: basis.exhaustExtraDt, soft: true, group: "Waste heat", basisNote: "Driver power × specific exhaust flow × Cp; heat not recovered is vented" });
    add({ id: "C1", name: "Rich amine to regenerator", type: "cold", ts: basis.richAmineT, tt: basis.richToStripperT, cp: cpAmine * 1.02, h: 1.2, group: "Amine", basisNote: "Lean flow + absorbed acid gas" });
    add({ id: "C2", name: "Amine reboiler", type: "cold", ts: 119, tt: 121, cp: reboilerKw / 2, h: 2.0, group: "Amine", basisNote: "Steam-ratio rule × latent heat; boiling linearised over 2 °C" });
    add({ id: "C3", name: "Rich TEG to still", type: "cold", ts: 50, tt: basis.tegFeedT, cp: cpTeg * 1.02, h: 0.6, group: "Dehydration", basisNote: "TEG circulation × TEG Cp" });
    add({ id: "C4", name: "TEG reboiler", type: "cold", ts: basis.tegFeedT, tt: basis.tegReboilerT, cp: tegReboilerKw / Math.max(basis.tegReboilerT - basis.tegFeedT, 1), h: 1.0, group: "Dehydration", basisNote: "Sensible heat + water vaporisation with reflux" });
    if (basis.includeInletHeater) add({ id: "C5", name: "Inlet gas heater (winter hydrate control)", type: "cold", ts: basis.winterInletT, tt: basis.inletHeatToT, cp: cpGas, h: 0.35, group: "Inlet", basisNote: "Gas molar flow × molar Cp, winter design case" });
    const derived = { gasKmolH, cpGas, acidKmolH, amineMolarity, amineM3H, cpAmine, reboilerKw, condenserKw, waterKgS, tegKgS, cpTeg, tegReboilerKw, compKw, exhaustKgS, cpExhaust };
    return { streams, derived };
  }

  /* ------------------------------------------------------------------------
     8. ECONOMICS
     ------------------------------------------------------------------------ */
  function carbonPriceForYear(year, schedule) {
    const keys = Object.keys(schedule).map(Number).sort((a, b) => a - b);
    if (!keys.length) return 0;
    if (year <= keys[0]) return schedule[keys[0]];
    if (year >= keys[keys.length - 1]) return schedule[keys[keys.length - 1]];
    for (let index = 0; index < keys.length - 1; index++) {
      const a = keys[index];
      const b = keys[index + 1];
      if (year >= a && year <= b) return schedule[a] + (schedule[b] - schedule[a]) * (year - a) / (b - a);
    }
    return schedule[keys[keys.length - 1]];
  }

  function npv(rate, flows) {
    return flows.reduce((total, flow, t) => total + flow / Math.pow(1 + rate, t), 0);
  }

  function irr(flows) {
    const f = rate => npv(rate, flows);
    let lo = -0.95;
    let hi = 5;
    if (f(lo) * f(hi) > 0) return null;
    for (let iteration = 0; iteration < 200; iteration++) {
      const mid = (lo + hi) / 2;
      if (f(lo) * f(mid) <= 0) hi = mid;
      else lo = mid;
    }
    return (lo + hi) / 2;
  }

  function optionEconomics({ deltaQh, deltaQc, capex, utilization, econ, priceFactor = 1, carbonFactor = 1, extraPowerKw = 0 }) {
    const years = utilization.length;
    const flows = [-capex];
    const annual = [];
    const dep = capex / Math.max(1, econ.depreciationYears);
    let cumulative = -capex;
    let payback = null;
    for (let t = 1; t <= years; t++) {
      const year = econ.startYear + t - 1;
      const u = utilization[t - 1];
      const gasPrice = econ.gasPrice * Math.pow(1 + econ.gasEscalation, t - 1) * priceFactor;
      const carbon = carbonPriceForYear(year, econ.carbonSchedule) * econ.carbonRealization * carbonFactor;
      // fuel saved at the fired heaters
      const fuelGj = deltaQh / econ.heaterEfficiency * econ.hours * KWH_TO_GJ * u;
      const co2 = fuelGj * econ.emissionFactor;
      const fanMwh = deltaQc * econ.fanFactor * econ.hours / 1000 * u;
      const pumpMwh = extraPowerKw * econ.hours / 1000 * u;
      const fuelSaving = fuelGj * gasPrice;
      const carbonSaving = co2 * carbon;
      const powerSaving = (fanMwh - pumpMwh) * econ.powerPrice;
      const om = capex * econ.omPct;
      const preTax = fuelSaving + carbonSaving + powerSaving - om;
      const taxable = preTax - (t <= econ.depreciationYears ? dep : 0);
      const tax = taxable * econ.taxRate;
      const cash = preTax - tax;
      flows.push(cash);
      const before = cumulative;
      cumulative += cash;
      if (payback === null && cumulative >= 0 && cash > 0) payback = (t - 1) + (-before) / cash;
      annual.push({ t, year, u, gasPrice, carbon, fuelGj, co2, fanMwh, pumpMwh, fuelSaving, carbonSaving, powerSaving, om, tax, cash });
    }
    return {
      flows,
      annual,
      npv: npv(econ.discountRate, flows),
      irr: capex > 0 ? irr(flows) : null,
      payback: capex > 0 ? payback : 0,
      co2Year1: annual[0]?.co2 || 0,
      co2Life: sum(annual.map(row => row.co2)),
      fuelYear1: annual[0]?.fuelGj || 0,
      savingsYear1: annual[0] ? annual[0].fuelSaving + annual[0].carbonSaving + annual[0].powerSaving : 0,
      pvFuel: npv(econ.discountRate, [0, ...annual.map(row => row.fuelSaving)]),
      pvCarbon: npv(econ.discountRate, [0, ...annual.map(row => row.carbonSaving)]),
      pvPower: npv(econ.discountRate, [0, ...annual.map(row => row.powerSaving)]),
      pvOm: npv(econ.discountRate, [0, ...annual.map(row => -row.om)]),
      pvTax: npv(econ.discountRate, [0, ...annual.map(row => -row.tax)]),
    };
  }

  function utilityCostPv({ qh, qc, utilization, econ }) {
    const flows = [0];
    for (let t = 1; t <= utilization.length; t++) {
      const year = econ.startYear + t - 1;
      const u = utilization[t - 1];
      const fuelGj = qh * econ.hours * KWH_TO_GJ / econ.heaterEfficiency * u;
      const gasPrice = econ.gasPrice * Math.pow(1 + econ.gasEscalation, t - 1);
      const carbon = carbonPriceForYear(year, econ.carbonSchedule) * econ.carbonRealization;
      const fan = qc * econ.fanFactor * econ.hours / 1000 * u * econ.powerPrice;
      flows.push(fuelGj * gasPrice + fuelGj * econ.emissionFactor * carbon + fan);
    }
    return npv(econ.discountRate, flows);
  }

  /* ------------------------------------------------------------------------
     9. WEIGHTED DECISION MATRIX (CHE 383 screening)
     ------------------------------------------------------------------------ */
  function decisionMatrix(options, criteria) {
    const totalWeight = sum(criteria.map(criterion => criterion.weight)) || 1;
    const scored = options.map(option => ({ option, scores: {}, total: 0 }));
    criteria.forEach(criterion => {
      const values = options.map(option => criterion.value(option));
      const valid = values.filter(finite);
      const lo = Math.min(...valid);
      const hi = Math.max(...valid);
      scored.forEach((row, index) => {
        const value = values[index];
        let score;
        if (!finite(value)) score = 1;
        else if (Math.abs(hi - lo) < 1e-12) score = 3;
        else {
          const fraction = (value - lo) / (hi - lo);
          score = 1 + 4 * (criterion.higherIsBetter ? fraction : 1 - fraction);
        }
        row.scores[criterion.key] = score;
        row.total += score * criterion.weight / totalWeight;
      });
    });
    const ranked = [...scored].sort((a, b) => b.total - a.total);
    ranked.forEach((row, index) => { row.rank = index + 1; });
    return scored;
  }

  /* ------------------------------------------------------------------------
     10. VERIFICATION CASES (published textbook problems)
     ------------------------------------------------------------------------ */
  const VERIFICATION_CASES = [
    {
      id: "smith-4",
      title: "Four-stream reactor problem (Smith, Chemical Process Design and Integration)",
      units: "MW",
      dTmin: 10,
      streams: [
        { id: "1", name: "Reactor 1 feed", type: "cold", ts: 20, tt: 180, cp: 0.2, h: 1 },
        { id: "2", name: "Reactor 1 product", type: "hot", ts: 250, tt: 40, cp: 0.15, h: 1 },
        { id: "3", name: "Reactor 2 feed", type: "cold", ts: 140, tt: 230, cp: 0.3, h: 1 },
        { id: "4", name: "Reactor 2 product", type: "hot", ts: 200, tt: 80, cp: 0.25, h: 1 },
      ],
      expected: { qhMin: 7.5, qcMin: 10.0, pinchHot: 150, pinchCold: 140 },
    },
    {
      id: "kemp-4",
      title: "Four-stream problem (Linnhoff et al. User Guide; Kemp, Pinch Analysis and Process Integration)",
      units: "kW",
      dTmin: 10,
      streams: [
        { id: "1", name: "Cold 1", type: "cold", ts: 20, tt: 135, cp: 2.0, h: 1 },
        { id: "2", name: "Hot 2", type: "hot", ts: 170, tt: 60, cp: 3.0, h: 1 },
        { id: "3", name: "Cold 3", type: "cold", ts: 80, tt: 140, cp: 4.0, h: 1 },
        { id: "4", name: "Hot 4", type: "hot", ts: 150, tt: 30, cp: 1.5, h: 1 },
      ],
      expected: { qhMin: 20, qcMin: 60, pinchHot: 90, pinchCold: 80 },
    },
  ];

  function runVerification() {
    return VERIFICATION_CASES.map(testCase => {
      const targets = problemTable(testCase.streams, testCase.dTmin);
      // Textbook cases specify utilities only as "above/below all process streams".
      const network = synthesizeNetwork(testCase.streams, testCase.dTmin, {
        targets,
        utilities: { hot: { supply: 300, return: 290 }, cold: { supply: 5, return: 15 } },
      });
      const checks = [];
      const close = (a, b, tol) => finite(a) && finite(b) && Math.abs(a - b) <= tol;
      const tol = 1e-6 * Math.max(1, testCase.expected.qhMin, testCase.expected.qcMin);
      checks.push({ label: "Minimum hot utility", expected: testCase.expected.qhMin, actual: targets.qhMin, pass: close(targets.qhMin, testCase.expected.qhMin, tol) });
      checks.push({ label: "Minimum cold utility", expected: testCase.expected.qcMin, actual: targets.qcMin, pass: close(targets.qcMin, testCase.expected.qcMin, tol) });
      checks.push({ label: "Pinch (hot side, °C)", expected: testCase.expected.pinchHot, actual: targets.pinchHot, pass: close(targets.pinchHot, testCase.expected.pinchHot, 1e-6) });
      checks.push({ label: "Pinch (cold side, °C)", expected: testCase.expected.pinchCold, actual: targets.pinchCold, pass: close(targets.pinchCold, testCase.expected.pinchCold, 1e-6) });
      const balance = targets.qhMin - targets.qcMin - (targets.totalCold - targets.totalHot);
      checks.push({ label: "Energy balance QH − QC = ΣQcold − ΣQhot", expected: 0, actual: balance, pass: Math.abs(balance) <= tol });
      checks.push({ label: "Synthesised network achieves QHmin", expected: targets.qhMin, actual: network.qh, pass: close(network.qh, targets.qhMin, tol) });
      checks.push({ label: "No exchanger below ΔTmin (°C)", expected: testCase.dTmin, actual: network.minApproach, pass: network.minApproach >= testCase.dTmin - 1e-6 });
      return { ...testCase, targets, network, checks, pass: checks.every(check => check.pass) };
    });
  }

  const api = {
    KMOL_H_PER_MMSCFD,
    finite,
    clamp,
    sum,
    median,
    lmtd,
    streamDuty,
    validateStreams,
    problemTable,
    compositeCurves,
    grandComposite,
    synthesizeNetwork,
    twoStreamMaxDuty,
    baseCase,
    exchangerInstalledCost,
    hyperbolicCumFactor,
    calibrateDecline,
    annualRates,
    plantForecast,
    generateGasPlantStreams,
    carbonPriceForYear,
    npv,
    irr,
    optionEconomics,
    utilityCostPv,
    decisionMatrix,
    VERIFICATION_CASES,
    runVerification,
  };
  if (typeof module === "object" && module.exports) module.exports = api;
  root.CapstoneEngine = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
