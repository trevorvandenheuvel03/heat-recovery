/* Heat Recovery: 3-D plant model.
   Builds a plot-plan scale model (metres) of the sour-gas plant from the same network the app solves:
   static equipment (separator, compressors, columns, reboilers, heaters, pipe rack, flare) plus the
   option's E- exchangers, F- fired duties and AC- air coolers, with piping coloured by service.
   three.js r147 (UMD) and its OrbitControls are loaded on first use from inline text blocks. */
(function () {
  "use strict";
  let T = null;                       // THREE namespace once loaded
  let S = null;                       // live scene state
  const COL = {
    ground: 0xaeb1a9, pad: 0xc4c5bf, road: 0x6f7378, steel: 0x5d636a, rail: 0xd9a400, vessel: 0xb4bcc4, vesselDark: 0x858f99,
    insul: 0xb9b2a3, heater: 0x7d4636, refr: 0x5a3328, turbine: 0xd6d0c2, whru: 0x8b939b, building: 0xe4e1da, roof: 0x8c9196,
    gas: 0x2a2d31, amine: 0x3f6f9a, glycol: 0x79a6cb, exhaust: 0x8e9399, oil: 0xd9822b, acid: 0xa4a13a, rec: 0xe8b400, water: 0x5fb0c9,
    newEq: 0xf2bd1d, sel: 0xff5a36, fan: 0x3a3f44, bundle: 0x9aa7b3,
  };
  const RACK = { z0: -4, z1: 4, lv: [5.2, 7.9], top: 9.6, x0: -64, x1: 64 };

  /* ---------- loading ---------- */
  function load() {
    if (T) return true;
    if (!window.THREE) {
      ["three-src", "three-orbit-src"].forEach(id => { const src = document.getElementById(id); if (!src) return; const s = document.createElement("script"); s.textContent = src.textContent; document.head.appendChild(s); });
    }
    T = window.THREE || null;
    return !!(T && T.OrbitControls);
  }
  function webgl() { try { const c = document.createElement("canvas"); return !!(window.WebGLRenderingContext && (c.getContext("webgl2") || c.getContext("webgl"))); } catch (e) { return false; } }

  /* ---------- materials ---------- */
  const matCache = {};
  function mat(color, o) {
    o = o || {};
    const k = color + "|" + JSON.stringify(o);
    if (!matCache[k]) matCache[k] = new T.MeshStandardMaterial({ color, roughness: o.r != null ? o.r : 0.62, metalness: o.m != null ? o.m : 0.25, emissive: o.e || 0x000000, emissiveIntensity: o.ei || 0, transparent: !!o.t, opacity: o.t || 1 });
    return matCache[k];
  }
  function mesh(geo, color, o) { const m = new T.Mesh(geo, mat(color, o)); m.castShadow = true; m.receiveShadow = true; return m; }

  /* ---------- primitive builders ---------- */
  function cyl(r, h, color, o) { return mesh(new T.CylinderGeometry(r, r, h, o && o.seg || 24), color, o); }
  function box(w, h, d, color, o) { return mesh(new T.BoxGeometry(w, h, d), color, o); }
  function head(r, color, o) { const g = new T.SphereGeometry(r, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2); const m = mesh(g, color, o); m.scale.y = 0.5; return m; }
  function at(obj, x, y, z) { obj.position.set(x, y, z); return obj; }

  // vertical vessel / column with skirt, heads, platforms, ladder
  function column(r, h, color, opt) {
    opt = opt || {};
    const g = new T.Group(), skirt = opt.skirt != null ? opt.skirt : 2.5;
    g.add(at(cyl(r * 1.02, skirt, COL.vesselDark), 0, skirt / 2, 0));
    g.add(at(cyl(r, h, color), 0, skirt + h / 2, 0));
    g.add(at(head(r, color), 0, skirt + h, 0));
    const bot = head(r, color); bot.rotation.x = Math.PI; g.add(at(bot, 0, skirt, 0));
    for (let y = skirt + 5; y < skirt + h - 1; y += 6) {
      const ring = mesh(new T.RingGeometry(r + 0.05, r + 1.1, 32, 1, 0, Math.PI * 1.25), COL.steel); ring.rotation.x = -Math.PI / 2; ring.position.y = y; g.add(ring);
      const rail = mesh(new T.TorusGeometry(r + 1.05, 0.035, 4, 32, Math.PI * 1.25), COL.rail); rail.rotation.x = -Math.PI / 2; rail.position.y = y + 1.05; g.add(rail);
    }
    const lad = box(0.5, h + skirt - 1, 0.08, COL.rail); lad.position.set(0, (h + skirt) / 2, r + 0.6); g.add(lad);
    if (opt.nozzles !== false) [0.25, 0.75].forEach(f => g.add(at(cyl(r * 0.18, 0.9, color), 0, skirt + h * f, 0).rotateX(Math.PI / 2).translateY(r + 0.3)));
    g.userData.top = skirt + h + r * 0.5;
    return g;
  }
  // horizontal drum or exchanger shell on saddles
  function drum(r, len, color, opt) {
    opt = opt || {};
    const g = new T.Group(), y = opt.elev != null ? opt.elev : r + 0.7;
    const sh = cyl(r, len, color); sh.rotation.z = Math.PI / 2; sh.position.y = y; g.add(sh);
    if (opt.channel) { const ch = cyl(r * 1.08, len * 0.16, COL.vesselDark); ch.rotation.z = Math.PI / 2; ch.position.set(-len / 2 - len * 0.08, y, 0); g.add(ch); const cv = cyl(r * 1.15, 0.12, COL.vesselDark); cv.rotation.z = Math.PI / 2; cv.position.set(-len / 2 - len * 0.16 - 0.06, y, 0); g.add(cv); }
    else { const h1 = head(r, color); h1.rotation.z = Math.PI / 2; h1.position.set(-len / 2, y, 0); g.add(h1); }
    const h2 = head(r, color); h2.rotation.z = -Math.PI / 2; h2.position.set(len / 2, y, 0); g.add(h2);
    if (opt.kettle) { const k = cyl(r * 1.45, len * 0.62, color); k.rotation.z = Math.PI / 2; k.position.set(len * 0.12, y + r * 0.35, 0); g.add(k); }
    [-0.3, 0.3].forEach(f => g.add(at(box(0.4, y - r * 0.6, r * 1.6, COL.vesselDark), f * len, (y - r * 0.6) / 2, 0)));
    [-0.25, 0.25].forEach(f => g.add(at(cyl(r * 0.22, 0.8, color), f * len, y + r + 0.3, 0)));
    g.userData.top = y + r * (opt.kettle ? 1.8 : 1) + 0.6;
    return g;
  }
  // fired heater: cylindrical radiant box on legs, convection section, stack
  function firedHeater(r, h, duty, color) {
    const g = new T.Group();
    [0, 1, 2, 3].forEach(i => { const a = i * Math.PI / 2 + Math.PI / 4; g.add(at(box(0.35, 2.2, 0.35, COL.steel), Math.cos(a) * r * 0.8, 1.1, Math.sin(a) * r * 0.8)); });
    g.add(at(cyl(r, h, color || COL.heater), 0, 2.2 + h / 2, 0));
    g.add(at(box(r * 1.6, 2.2, r * 1.6, COL.refr), 0, 2.2 + h + 1.1, 0));
    g.add(at(cyl(r * 0.32, 9, COL.vesselDark), 0, 2.2 + h + 2.2 + 4.5, 0));
    if (duty > 0.02) { const glow = mesh(new T.CylinderGeometry(r * 0.75, r * 0.75, 0.4, 24), 0xff7a2f, { e: 0xff5a1f, ei: Math.min(1.6, 0.4 + duty * 0.25) }); glow.position.y = 2.25; g.add(glow); }
    g.userData.top = 2.2 + h + 2.2 + 9;
    return g;
  }
  // gas-turbine driven compressor package with enclosure, filter house and exhaust stack
  function compressorPackage(len, opt) {
    opt = opt || {};
    const g = new T.Group();
    g.add(at(box(len + 1, 0.5, 5, COL.steel), 0, 0.25, 0));
    g.add(at(box(len * 0.55, 3.8, 4, COL.turbine), -len * 0.2, 2.4, 0));
    for (let i = 0; i < 6; i++) g.add(at(box(0.04, 2.6, 4.04, COL.vesselDark), -len * 0.45 + i * len * 0.1, 2.4, 0));
    g.add(at(box(len * 0.35, 3, 3.4, COL.vessel), len * 0.3, 2, 0));
    g.add(at(box(3, 3, 4.6, COL.turbine), -len * 0.35, 6, 0));
    if (!opt.noStack) g.add(at(cyl(1, 10, COL.exhaust), -len * 0.5 - 1, 5, 0));
    g.userData.top = 9;
    return g;
  }
  function whru(color) {
    const g = new T.Group();
    g.add(at(box(6, 7, 4.2, color), 0, 4.5, 0));
    g.add(at(box(1.2, 4.6, 4.6, COL.vesselDark), -3.6, 4.5, 0));                  // inlet transition
    g.add(at(cyl(1.1, 12, COL.exhaust), 1.2, 14, 0));                               // stack
    g.add(at(box(2.4, 2, 2.4, COL.vesselDark), -3.6, 8.2, 0));                      // bypass damper
    g.add(at(cyl(0.9, 8, COL.exhaust), -3.6, 13.2, 0));                             // bypass stack
    [-2.5, 2.5].forEach(x => g.add(at(box(0.4, 1, 4.6, COL.steel), x, 0.5, 0)));
    g.userData.top = 20;
    return g;
  }
  function airCooler(len, nFans, color, spin) {
    const g = new T.Group();
    g.add(at(box(len, 0.6, 7.6, color || COL.bundle, { m: 0.5 }), 0, 0.3, 0));
    for (let i = 0; i < len / 0.5; i++) g.add(at(box(0.04, 0.62, 7.62, COL.vesselDark), -len / 2 + 0.25 + i * 0.5, 0.3, 0));
    g.add(at(box(len, 1.3, 7.6, COL.vesselDark, { t: 0.85 }), 0, -0.65, 0));
    for (let i = 0; i < nFans; i++) {
      const x = -len / 2 + len * (i + 0.5) / nFans;
      const ring = mesh(new T.TorusGeometry(1.45, 0.1, 6, 28), COL.steel); ring.rotation.x = Math.PI / 2; ring.position.set(x, -1.35, 0); g.add(ring);
      const fan = new T.Group(); fan.position.set(x, -1.4, 0);
      for (let b = 0; b < 4; b++) { const bl = box(2.7, 0.04, 0.32, COL.fan); bl.rotation.y = b * Math.PI / 4; fan.add(bl); }
      spin.push(fan); g.add(fan);
    }
    g.userData.top = 0.7;
    return g;
  }
  function pump(color) {
    const g = new T.Group();
    g.add(at(box(2.2, 0.3, 0.9, COL.steel), 0, 0.15, 0));
    const mo = cyl(0.33, 1.1, color); mo.rotation.z = Math.PI / 2; mo.position.set(-0.4, 0.7, 0); g.add(mo);
    const vo = cyl(0.42, 0.35, COL.vesselDark); vo.rotation.x = Math.PI / 2; vo.position.set(0.55, 0.7, 0); g.add(vo);
    g.userData.top = 1.4;
    return g;
  }
  function building(w, h, d) {
    const g = new T.Group();
    g.add(at(box(w, h, d, COL.building, { m: 0 }), 0, h / 2, 0));
    g.add(at(box(w + 0.4, 0.3, d + 0.4, COL.roof), 0, h + 0.15, 0));
    g.add(at(box(1.2, 2.2, 0.05, COL.vesselDark), w * 0.3, 1.1, d / 2 + 0.03));
    g.userData.top = h + 0.5;
    return g;
  }
  // field and market equipment for the field-to-customer view
  const WELLX = [-6.5, -4.5, -2.5, -0.5, 1.5];
  function wellPad() {
    const g = new T.Group();
    const pad = new T.Mesh(new T.PlaneGeometry(20, 14), mat(0xb9b6ab, { m: 0, r: 1 })); pad.rotation.x = -Math.PI / 2; pad.position.y = 0.05; pad.receiveShadow = true; pad.userData.keep = true; g.add(pad);
    // a row of wellheads (multi-well pad): casing head, master valves and a red-handled tree on each
    WELLX.forEach(x => {
      g.add(at(cyl(0.4, 1.1, COL.vesselDark), x, 0.55, 0)); g.add(at(cyl(0.26, 2, 0x9a2b23), x, 2.1, 0));
      [1.5, 2.4].forEach(y => { const v = box(0.35, 0.3, 1.1, COL.vesselDark); v.position.set(x, y, 0); g.add(v); });
      g.add(at(cyl(0.3, 0.35, COL.steel), x, 3.3, 0));
    });
    const fl = cyl(0.2, 12, COL.gas); fl.rotation.z = Math.PI / 2; fl.position.set(-0.5, 1.5, -1.2); g.add(fl);
    const lh = drum(0.55, 3.2, COL.vessel, { elev: 0.4 }); lh.position.set(6.5, 0, -3); g.add(lh);         // line heater
    const sp = drum(0.45, 2.4, COL.vessel, { elev: 0.4 }); sp.position.set(6.5, 0, 1.5); g.add(sp);        // test separator
    [-5, -2.4].forEach(x => g.add(at(cyl(1.1, 3.2, 0xcfc8b8), x, 1.6, 4.2)));                                // condensate and water tanks
    g.userData.top = 4.4;
    return g;
  }
  function meterStation() {
    const g = new T.Group();
    g.add(at(box(7, 3.2, 4.5, COL.building, { m: 0 }), 0, 1.6, -4.5)); g.add(at(box(7.4, 0.25, 4.9, COL.roof), 0, 3.3, -4.5));
    [-1.2, 1.2].forEach(z => { const r = cyl(0.32, 10, COL.gas); r.rotation.z = Math.PI / 2; r.position.set(0, 1.1, z); g.add(r);
      [-3, 0, 3].forEach(x => { const f = cyl(0.5, 0.25, COL.vesselDark); f.rotation.z = Math.PI / 2; f.position.set(x, 1.1, z); g.add(f); }); });
    g.add(at(box(0.9, 1.6, 0.9, 0xe0dccf), 3.5, 0.8, 3)); g.userData.top = 4;
    return g;
  }
  function sru() {
    const g = new T.Group();
    const fur = drum(1.5, 9, COL.refr, { elev: 0.8 }); fur.position.set(-6, 0, 0); g.add(fur);               // reaction furnace and waste-heat boiler
    [0, 4].forEach(x => g.add(at(cyl(1.3, 6, COL.vessel), x + 2, 3.5, -3)));                                  // catalytic converters
    g.add(at(box(9, 1.2, 5, 0xe8c81e, { m: 0, r: 0.9 }), 3, 0.6, 5));                                          // sulphur block
    g.add(at(cyl(0.8, 22, COL.vesselDark), -14, 11, -2));                                                     // incinerator stack
    g.userData.top = 9;
    return g;
  }
  function house(c) {
    const g = new T.Group();
    g.add(at(box(6, 3, 5, c, { m: 0 }), 0, 1.5, 0));
    const roof = mesh(new T.CylinderGeometry(0.01, 4.2, 2.2, 4, 1), 0x6c5248, { m: 0 }); roof.rotation.y = Math.PI / 4; roof.scale.set(1.05, 1, 0.88); roof.position.y = 4.1; g.add(roof);
    g.userData.top = 5.2; return g;
  }
  function powerPlant() {
    const g = new T.Group();
    g.add(at(box(22, 9, 12, COL.building, { m: 0 }), 0, 4.5, 0)); g.add(at(box(22.4, 0.4, 12.4, COL.roof), 0, 9.2, 0));
    g.add(at(box(8, 12, 6, COL.whru), 14, 6, 0)); g.add(at(cyl(1.4, 34, COL.vesselDark), 20, 17, 0));
    [-6, 0, 6].forEach(x => g.add(at(box(4, 2, 3, COL.turbine), x, 10.4, 0)));
    g.userData.top = 35; return g;
  }
  function flare() {
    const g = new T.Group();
    g.add(at(cyl(0.35, 34, COL.vesselDark), 0, 17, 0));
    g.add(at(cyl(0.55, 1.2, COL.steel), 0, 34.6, 0));
    const fl = mesh(new T.ConeGeometry(0.5, 2.2, 12), 0xffa23a, { e: 0xff6a00, ei: 1.4, t: 0.85 }); fl.position.y = 36.3; g.add(fl);
    [0, 2.1, 4.2].forEach(a => { const p = [new T.Vector3(0, 30, 0), new T.Vector3(Math.cos(a) * 14, 0, Math.sin(a) * 14)]; g.add(line(p, COL.steel)); });
    g.userData.top = 37;
    return g;
  }
  function line(pts, color) { const g = new T.BufferGeometry().setFromPoints(pts); return new T.Line(g, new T.LineBasicMaterial({ color })); }

  /* ---------- pipe rack ---------- */
  function pipeRack() {
    const g = new T.Group();
    for (let x = RACK.x0; x <= RACK.x1 + 0.1; x += 6) {
      [RACK.z0, RACK.z1].forEach(z => g.add(at(box(0.36, RACK.top, 0.36, COL.steel), x, RACK.top / 2, z)));
      RACK.lv.concat([RACK.top]).forEach(y => g.add(at(box(0.3, 0.36, RACK.z1 - RACK.z0 + 0.4, COL.steel), x, y, 0)));
    }
    [RACK.z0, RACK.z1].forEach(z => RACK.lv.concat([RACK.top]).forEach(y => g.add(at(box(RACK.x1 - RACK.x0, 0.3, 0.26, COL.steel), 0, y + 0.02, z))));
    return g;
  }

  /* ---------- piping ---------- */
  function pipe(points, color, r, opt) {
    opt = opt || {};
    const g = new T.Group(), m = mat(color, { m: 0.35, r: 0.45, e: opt.glow ? color : 0, ei: opt.glow ? 0.12 : 0 }), meshes = [];
    let total = 0; for (let i = 1; i < points.length; i++) total += points[i].distanceTo(points[i - 1]);
    let run = 0, corners = 0;
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1], b = points[i], d = new T.Vector3().subVectors(b, a), L = d.length(); if (L < 1e-3) continue;
      const c = new T.Mesh(new T.CylinderGeometry(r, r, L, 12, 1, true), m); c.castShadow = true;
      c.position.copy(a).addScaledVector(d, 0.5); c.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), d.normalize()); g.add(c);
      c.userData.f = total > 0 ? (run + L / 2) / total : 0; meshes.push(c); run += L;
      if (i < points.length - 1) { const e = new T.Mesh(new T.SphereGeometry(r * 1.02, 12, 8), m); e.position.copy(b); e.userData.f = total > 0 ? run / total : 0; g.add(e); meshes.push(e); corners++; }
    }
    Object.assign(g.userData, { path: points, flow: !!opt.flow, color, r, meshes, baseMat: m, len: total, corners });
    return g;
  }
  const V = (x, y, z) => new T.Vector3(x, y, z);
  // orthogonal route through the rack: up from the source nozzle, along the rack lane, down to the target
  function viaRack(a, b, lane) {
    const lv = RACK.lv[lane % 2], zl = RACK.z0 + 0.8 + (lane % 7) * 1.05;
    return [a, V(a.x, lv + (lane % 2 ? 0 : 0.01), a.z), V(a.x, lv, zl), V(b.x, lv, zl), V(b.x, lv, b.z), b];
  }
  function direct(a, b, y) { return [a, V(a.x, y, a.z), V(b.x, y, a.z), V(b.x, y, b.z), b]; }

  /* ---------- labels ---------- */
  function addLabel(st, text, anchor, cls, data) {
    const el = document.createElement("button"); el.type = "button"; el.className = "p3-tag" + (cls ? " " + cls : ""); el.textContent = text;
    el.addEventListener("click", ev => { ev.stopPropagation(); select(st, data); });
    st.labelBox.appendChild(el);
    // priority when labels collide: network tags first (bigger duty first), then plant equipment, then small items
    const m = /^((E|F|AC|X)-\d|WHRU)/.exec(text), duty = parseFloat((/([\d.]+) MW/.exec(text) || [0, 0])[1]) || 0;
    const pri = /\b(op|why)\b/.test(cls || "") ? 60 : m ? 20 + duty : cls === "end" ? 4 : /^(P|TK)-/.test(text) ? 2 : 8;
    st.labels.push({ el, p: anchor.clone(), data, pri, w: 0, h: 0, mw: / MW\b/.test(text) && !/\b(op|why)\b/.test(cls || "") });
  }

  /* ---------- model build ---------- */
  // ground, pad, roads
  function site(root, field) {
    const plane = (w, x, m_) => { const g = new T.Mesh(new T.PlaneGeometry(w, 340), m_); g.rotation.x = -Math.PI / 2; g.position.x = x; g.receiveShadow = true; g.userData.keep = true; root.add(g); return g; };
    if (field) { plane(326, 67, mat(COL.ground, { m: 0, r: 1 })); const f = plane(134, -163, mat(COL.ground, { m: 0, r: 1, t: 0.22 })); f.material.depthWrite = false; f.renderOrder = 2; }
    else plane(460, 0, mat(COL.ground, { m: 0, r: 1 }));
    const pad = new T.Mesh(new T.PlaneGeometry(150, 84), mat(COL.pad, { m: 0, r: 1 })); pad.rotation.x = -Math.PI / 2; pad.position.set(0, 0.02, 2); pad.receiveShadow = true; pad.userData.keep = true; root.add(pad);
    [[0, 46, 160, 6], [-78, 2, 6, 96], [78, 2, 6, 96]].forEach(([x, z, w, d]) => { const r = new T.Mesh(new T.PlaneGeometry(w, d), mat(COL.road, { m: 0, r: 1 })); r.rotation.x = -Math.PI / 2; r.position.set(x, 0.03, z); r.userData.keep = true; root.add(r); });
    const grid = new T.GridHelper(150, 30, 0xa3a59e, 0xb2b4ad); grid.position.set(0, 0.04, 2); grid.scale.z = 84 / 150; root.add(grid);
  }
  function flowDots(st, root) {
    st.flows.forEach(p => {
      const pts = p.userData.path, segs = []; let L = 0;
      for (let i = 1; i < pts.length; i++) { const l = pts[i].distanceTo(pts[i - 1]); segs.push([pts[i - 1], pts[i], L, l]); L += l; }
      const n = Math.max(2, Math.floor(L / 7)), dots = [], mwv = (p.userData.meta && p.userData.meta.mw || 0) / 1000;
      const k = mwv > 0 ? Math.max(0.8, Math.min(2.2, 0.75 + 0.45 * Math.sqrt(mwv))) : 1;
      for (let i = 0; i < n; i++) { const s = new T.Mesh(new T.SphereGeometry(p.userData.r * 1.4 * k, 10, 8), mat(0xffffff, { e: p.userData.color, ei: 0.9, m: 0 })); s.userData.keep = true; root.add(s); dots.push(s); }
      p.userData.anim = { segs, L, dots };
    });
  }

  /* ---------- a plant built from the PFD designer ---------- */
  const DKIND = { gas: ["Gas", COL.gas, 0.32], liquid: ["Liquid", COL.amine, 0.2], heat: ["Heat recovered", COL.rec, 0.18], utility: ["Utility", COL.exhaust, 0.55], fuel: ["Fuel", 0xd8432b, 0.12] };
  const DTYPE = { feed: "Feed", product: "Product", compressor: "Compressor", turbine: "Gas turbine", column: "Column", exchanger: "Heat exchanger", heater: "Fired heater", reboiler: "Reboiler", cooler: "Air cooler", separator: "Separator", pump: "Pump", stack: "Stack" };
  const DWHAT = { feed: "Where a stream enters the drawing.", product: "Where a stream leaves the drawing.", compressor: "Raises gas pressure; the discharge is hot.", turbine: "Drives the compressors; its exhaust is the largest heat source.", column: "Contactor or regenerator.", exchanger: "Moves heat from one stream to another.", heater: "Burns fuel gas to supply heat.", reboiler: "Boils the column bottoms.", cooler: "Rejects heat to air with fans.", separator: "Splits liquid from gas.", pump: "Moves liquid around the loop.", stack: "Sends exhaust to atmosphere." };
  function designUnit(st, b, gold) {
    const c = gold ? COL.newEq : COL.vessel, MW = (b.lines.join(" ").match(/([\d.]+)\s*MW/) || [])[1];
    let o;
    switch (b.type) {
      case "feed": case "product": { o = new T.Group(); const p = cyl(0.5, 8, COL.gas); p.rotation.z = Math.PI / 2; p.position.set(0, 1, 0); o.add(p); const f = cyl(0.8, 0.25, COL.vesselDark); f.rotation.z = Math.PI / 2; f.position.set(b.type === "feed" ? -4 : 4, 1, 0); o.add(f); o.userData.top = 2; break; }
      case "compressor": o = compressorPackage(10, { noStack: true }); break;
      case "turbine": o = compressorPackage(10, {}); break;
      case "column": o = column(1.1, 16, c); break;
      case "exchanger": if (/waste|whru|exhaust|hrsg/i.test(b.label)) o = whru(gold ? COL.newEq : COL.whru); else { o = drum(0.7, 5.5, c, { channel: true }); } break;
      case "heater": o = firedHeater(1.8, 7, Math.max(0.03, MW ? +MW : 1)); break;
      case "reboiler": o = drum(0.9, 6, c, { kettle: true }); break;
      case "separator": o = drum(1.2, 6.5, c); break;
      case "pump": o = pump(c); break;
      case "stack": { o = new T.Group(); o.add(at(cyl(1.6, 1.2, COL.vesselDark), 0, 0.6, 0)); o.add(at(cyl(1.0, 22, COL.whru), 0, 12, 0)); o.userData.top = 23; break; }
      case "cooler": { o = new T.Group(); const nf = Math.max(1, Math.min(3, MW ? Math.round(+MW / 1.5) + 1 : 2)); const ac = airCooler(6, nf, COL.bundle, st.spin); ac.position.y = 5.2; o.add(ac); [[-2.8, -1.4], [2.8, -1.4], [-2.8, 1.4], [2.8, 1.4]].forEach(([x, z]) => o.add(at(cyl(0.14, 5.2, COL.steel), x, 2.6, z))); o.userData.top = 8; break; }
      default: return null;
    }
    return o;
  }
  function buildDesign(st, D) {
    const root = new T.Group(); st.root = root; st.pick = []; st.spin = []; st.flows = []; st.labels.forEach(l => l.el.remove()); st.labels = [];
    st.pipes = []; st.eq = {}; st.eqLabel = {}; st.heaterGlow = null;
    site(root);
    const blocks = D.blocks.filter(b => DTYPE[b.type]);
    if (!blocks.length) { st.scene.add(root); return; }
    const xs = blocks.map(b => b.cx), ys = blocks.map(b => b.cy), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const k = Math.min(118 / Math.max(x1 - x0, 1), 64 / Math.max(y1 - y0, 1), 0.2), mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
    const heatIds = new Set(); D.edges.filter(e => e.kind === "heat").forEach(e => { heatIds.add(e.from); heatIds.add(e.to); });
    const hl = st.opts.highlight, U = {};
    blocks.forEach(b => {
      const gold = hl && (heatIds.has(b.id) || b.lines.some(l => /recover|new/i.test(l))) && !["feed", "product", "note"].includes(b.type);
      const o = designUnit(st, b, gold); if (!o) return;
      const x = (b.cx - mx) * k, z = (b.cy - my) * k + 2;
      o.position.set(x, 0, z); root.add(o);
      const ins = D.edges.filter(e => e.to === b.id).map(e => (D.blocks.find(q => q.id === e.from) || {}).label).filter(Boolean);
      const outs = D.edges.filter(e => e.from === b.id).map(e => (D.blocks.find(q => q.id === e.to) || {}).label).filter(Boolean);
      const data = { name: b.label || DTYPE[b.type], what: `${DTYPE[b.type]}. ${DWHAT[b.type] || ""}`, rows: b.lines.map(l => ["", l]).concat(ins.length ? [["In from", ins.join(", ")]] : []).concat(outs.length ? [["Out to", outs.join(", ")]] : []), key: "u:" + b.id };
      o.traverse(m_ => { if (m_.isMesh) { m_.userData.eq = data; st.pick.push(m_); if (b.type === "heater" && m_.material && m_.material.emissiveIntensity > 0) st.heaterGlow = m_; } }); data.obj = o; st.eq[data.key] = data;
      const box = new T.Box3().setFromObject(o);
      U[b.id] = { b, x, z, box, top: o.userData.top || 6, data };
      addLabel(st, b.label || DTYPE[b.type], V(x, (o.userData.top || 6) + 1.6, z), gold ? "new" : ["feed", "product"].includes(b.type) ? "end" : "", data);
    });
    // streams: orthogonal runs at one elevation per stream so crossings separate
    let lane = 0;
    D.edges.forEach(e => {
      const A = U[e.from], B = U[e.to]; if (!A || !B || A === B) return;
      const [svc, col, r] = DKIND[e.kind] || DKIND.gas, n = lane++;
      const nozzle = (P, Q) => { const dx = Q.x - P.x, dz = Q.z - P.z, y = Math.min(Math.max(1.2, P.box.max.y - 1), 2.4 + (n % 4) * 0.4);
        return Math.abs(dx) >= Math.abs(dz) ? V(dx > 0 ? P.box.max.x + 0.2 : P.box.min.x - 0.2, y, P.z) : V(P.x, y, dz > 0 ? P.box.max.z + 0.2 : P.box.min.z - 0.2); };
      const a = nozzle(A, B), b2 = nozzle(B, A), yl = e.kind === "utility" ? 8 + (n % 3) * 1.4 : 4.2 + (n % 7) * 0.75;
      const pts = Math.abs(a.x - b2.x) < 0.3 || Math.abs(a.z - b2.z) < 0.3 ? [a, V(a.x, yl, a.z), V(b2.x, yl, b2.z), b2] : direct(a, b2, yl);
      const p = pipe(pts, col, r, { flow: true, glow: e.kind === "heat" }); root.add(p); st.flows.push(p);
      const name = `${A.b.label} to ${B.b.label}${e.label ? ` (${e.label})` : ""}`;
      const mt = { svc, name, isNew: true, exhaust: e.kind === "utility" && /exhaust/i.test(e.label + A.b.label + B.b.label) }; p.userData.meta = mt; st.pipes.push(p);
      const data = { name, what: `${svc} line.`, rows: [["Run length", Math.round(p.userData.len) + " m"], ["Bends", String(p.userData.corners)]] };
      p.userData.meshes.forEach(ms => { ms.userData.eq = data; st.pick.push(ms); });
    });
    flowDots(st, root);
    st.scene.add(root);
  }

  function build(st, D) {
    if (D.mode === "design") return buildDesign(st, D);
    const root = new T.Group(); st.root = root; st.pick = []; st.spin = []; st.flows = []; st.labels.forEach(l => l.el.remove()); st.labels = [];
    const hl = st.opts.highlight, NEWC = hl ? COL.newEq : COL.vessel;
    st.pipes = []; st.eq = {}; st.eqLabel = {}; st.acPos = []; st.ovAnim = [];
    const reg = (obj, data) => { obj.traverse(o => { if (o.isMesh) { o.userData.eq = data; st.pick.push(o); } }); data.obj = obj; if (data.key) st.eq[data.key] = data; return obj; };
    const place = (obj, x, z, data, label, cls) => { obj.position.set(x, 0, z); root.add(obj); reg(obj, data); if (label) addLabel(st, label, V(x, (obj.userData.top || 6) + 1.6, z), cls, data); return obj; };
    const MW = v => (v / 1000).toFixed(v >= 9950 ? 1 : 2);

    site(root, true);
    root.add(pipeRack());

    const info = (name, what, rows, extra) => Object.assign({ name, what, rows: rows || [] }, extra || {});
    const P = {};   // nozzle points by equipment key
    // --- north side: inlet, compression, contactors
    place(drum(1.3, 10, COL.vessel), -58, -13, info("Inlet separator", "Knocks out liquids before the gas is heated and compressed.", [], { key: "sep" }), "Inlet separator");
    P.sep = V(-53, 2, -13);
    if (D.heater) { place(firedHeater(1.8, 6, D.fired.C5 || 0), -47, -15, info("Inlet gas heater", "Warms raw gas in winter for hydrate control (stream C5).", [["Fired duty", (D.fired.C5 || 0) / 1000 > 0 ? MW(D.fired.C5) + " MW" : "none"]], { key: "inh" }), "Inlet gas heater"); P.inh = V(-47, 3, -13); }
    place(compressorPackage(12, { noStack: D.s2 }), -36, -16, info("Inlet compressor", "Gas-turbine driven. Hot discharge gas is stream H1.", [["Duty to cool", MW(D.duty.H1 || 0) + " MW"]], { key: "k1" }), "Inlet compressor");
    place(compressorPackage(12, { noStack: D.s2 }), -18, -16, info("Sales compressor", "Gas-turbine driven. Hot discharge gas is stream H2.", [["Duty to cool", MW(D.duty.H2 || 0) + " MW"]], { key: "k2" }), "Sales compressor");
    if (D.s2 && st.build) { const os = new T.Group(); [[-43, -16], [-25, -16]].forEach(([x, z]) => os.add(at(cyl(1, 10, COL.exhaust), x, 5, z))); root.add(os); st.oldStacks = os; } else st.oldStacks = null;
    P.k1in = V(-30, 2.5, -14); P.k1out = V(-30, 3, -13.5); P.k2in = V(-12, 2.5, -14); P.k2out = V(-12, 3, -13.5);
    place(column(1.25, 20, COL.vessel), -2, -12, info("Amine contactor", "Gas meets lean amine, which removes H₂S and CO₂.", [], { key: "amc" }), "Amine contactor");
    place(column(0.85, 13, COL.vessel), 12, -12, info("Glycol contactor", "Gas meets lean TEG, which removes water.", [], { key: "glc" }), "Glycol contactor");
    P.amcGas = V(-2, 3, -10.6); P.amcLean = V(-2, 19, -10.6); P.amcRich = V(-2, 2.2, -10.6);
    P.glcIn = V(12, 3, -11); P.glcOut = V(12, 16.5, -12); P.glcLean = V(12, 13, -11); P.glcRich = V(12, 2.2, -11);
    const sales = new T.Group(); sales.add(at(cyl(0.45, 6, COL.gas), 0, 3, 0)); const sp = cyl(0.45, 12, COL.gas); sp.rotation.z = Math.PI / 2; sp.position.set(6, 0.8, 0); sales.add(sp); sales.userData.top = 6;
    place(sales, 56, -12, info("Sales gas", "Dry sweet gas to the pipeline."), "Sales gas", "end");
    const feed = new T.Group(); const fp = cyl(0.5, 14, COL.gas); fp.rotation.z = Math.PI / 2; fp.position.set(-7, 0.9, 0); feed.add(fp); feed.userData.top = 2;
    place(feed, -66, -13, info("Raw sour gas", "Inlet from the field gathering system."), "Raw gas in", "end");

    // turbine exhaust: separate stacks today, a WHRU with a common duct in S2
    if (D.s2) {
      const wu = D.units.find(u => u.hot === "H6");
      const wdata = info("WHRU", "Waste-heat recovery unit: finned coil in the turbine exhaust that heats the hot oil.", wu ? [["Heats", `${wu.id}, amine reboiler`], ["Duty", MW(wu.duty) + " MW"], ["Exhaust", `${Math.round(wu.hi)} to ${Math.round(wu.ho)} °C`], ["Status", wu.status || "New"]] : [], { tag: wu && wu.id });
      wdata.key = "whru"; place(whru(NEWC), -27, -29, wdata, wu ? `WHRU, ${MW(wu.duty)} MW` : "WHRU", hl ? "new" : "");
    }

    // --- south side: regeneration, reboilers, utilities
    place(column(1.05, 18, COL.vessel), -2, 13, info("Amine regenerator", "Boils acid gas out of rich amine so it can be reused.", [["Reboiler duty", MW(D.duty.C2 || 0) + " MW"], ["Overhead to cool (H4)", MW(D.duty.H4 || 0) + " MW"]], { key: "amr" }), "Amine regenerator");
    P.amrFeed = V(-2, 16, 11.6); P.amrBot = V(-2, 2.2, 11.8); P.amrTop = V(-2, 21.5, 13);
    const rebU = D.s2 && D.units.find(u => u.hot === "H6" && u.cold === "C2"), rebTag = rebU ? D.rebTag || rebU.id : "", rebFired = (D.fired.C2 || 0) > 1, rebColor = D.s2 && !rebFired ? NEWC : COL.vessel;
    place(drum(0.9, 7, rebColor, { kettle: !D.s2 }), -12, 17, info(rebTag ? `${rebTag} amine reboiler` : "Amine reboiler", D.s2 ? "Heated by hot oil from the WHRU loop; the fired heater covers any rest." : "Boils the regenerator bottoms. Today the heat comes from burning fuel gas.", [["Duty", MW(D.duty.C2 || 0) + " MW"], ["Fired share", MW(D.fired.C2 || 0) + " MW"]], { key: "reb" }), rebTag ? `${rebTag} amine reboiler` : "Amine reboiler", rebTag && hl ? "new" : "");
    P.reb = V(-12, 2.6, 15.6); P.rebOil = V(-15, 2.4, 17);
    const drumR = drum(0.6, 3.2, COL.vessel, { elev: 4 }); place(drumR, 5, 18, info("Reflux drum", "Collects condensed water from the regenerator overhead."), null);
    place(column(0.45, 4.5, COL.vessel, { skirt: 4.5, nozzles: false }), 16, 15, info("Glycol still", "Strips water from rich TEG."), null);
    place(drum(0.75, 6, COL.vessel, { kettle: false, elev: 1.6 }), 16, 15.5, info("TEG reboiler", "Direct-fired firetube reboiler, limited to 204 °C.", [["Duty", MW(D.duty.C4 || 0) + " MW"], ["Fired", MW(D.fired.C4 || 0) + " MW"]], { key: "glr" }), "Glycol regenerator");
    P.glr = V(16, 2.4, 14); P.glrFeed = V(16, 6.5, 14.4);
    const hoTotal = Object.keys(D.fired).filter(k => k !== "C5" && k !== "C4").reduce((a, k) => a + D.fired[k], 0);
    st.heaterGlow = null;
    const hoh = place(firedHeater(2.2, 7, Math.max(hoTotal / 1000, 0.03)), 32, 20, info("Fired heater of the amine reboiler", "Burns fuel gas to heat the amine reboiler. The F- tags are the duties it still supplies.", Object.keys(D.fired).filter(k => k !== "C5" && k !== "C4" && D.fired[k] > 1).map(k => [`${D.firedTag[k] || "Fired"} to ${D.names[k] || k}`, MW(D.fired[k]) + " MW"]).concat([["Total", MW(hoTotal) + " MW"]]), { key: "hoh" }), D.s2 ? "Fired heater, backup" : "Fired heater");
    hoh.traverse(o => { if (o.isMesh && o.material && o.material.emissiveIntensity > 0) st.heaterGlow = o; });
    P.hoh = V(29, 2.6, 20);
    place(building(14, 4.5, 7), 48, 24, info("Control room and MCC", "Operators' building and motor control centre."), null);
    place(flare(), 66, 34, info("Flare", "Relief and blowdown destination."), "Flare");

    // --- process piping
    const add = (pts, c, r, o) => {
      o = o || {}; const p = pipe(pts, c, r, o); root.add(p); if (o.flow) st.flows.push(p);
      const mt = o.meta || { svc: "Process", name: "Process line" };
      p.userData.meta = mt; st.pipes.push(p);
      const t = (isFinite(mt.t0) && isFinite(mt.t1)) ? `${Math.round(mt.t0)} to ${Math.round(mt.t1)} °C` : isFinite(mt.t0) ? `${Math.round(mt.t0)} °C` : "–";
      const data = info(mt.name, `${mt.svc} line${mt.isNew ? ", new with this option" : ""}.`, [["Temperature", t], ["Run length", Math.round(p.userData.len) + " m"]].concat(mt.mw ? [["Heat carried", MW(mt.mw) + " MW"]] : []));
      p.userData.meshes.forEach(ms => { ms.userData.eq = data; st.pick.push(ms); });
      return p;
    };
    const ST = D.temps || {};
    // gas train
    let lane = 0, gasLeg;
    const g = (n, t0, t1) => ({ svc: "Gas", name: n, t0, t1 });
    const tIn = ST.C5 ? ST.C5[0] : 15, tHeated = ST.C5 && D.heater ? ST.C5[1] : tIn, tCool = ST.H1 ? ST.H1[1] : 45;
    if (P.inh) { add(direct(P.sep, P.inh, 2.2), COL.gas, 0.32, { meta: g("Raw gas to inlet heater", tIn, tIn) }); add(direct(P.inh, P.k1in, 2.6), COL.gas, 0.32, { meta: g("Heated gas to compression", tHeated, tHeated) }); }
    else add(direct(P.sep, P.k1in, 2.2), COL.gas, 0.32, { meta: g("Raw gas to compression", tIn, tIn) });
    gasLeg = (a, b, ln, mt) => add(viaRack(a, b, ln || 0), COL.gas, 0.32, { meta: mt });
    gasLeg(P.k1out, P.amcGas, 0, g("Compressed gas to amine contactor (after cooling)", tCool, tCool));
    add([V(-2, 22.4, -12), V(-2, 23.4, -12), V(5, 23.4, -12), V(5, 3, -12), V(5, 3, -11), P.glcIn], COL.gas, 0.3, { meta: g("Sweet gas to glycol contactor", tCool, tCool) });
    add([P.glcOut, V(12, 17.4, -12), V(12, 17.4, -8), V(12, RACK.lv[1], -8)].concat(viaRack(V(12, RACK.lv[1], -8), P.k2in, 2).slice(1)), COL.gas, 0.3, { meta: g("Dry gas to sales compression", tCool, tCool) });
    add(viaRack(P.k2out, V(56, 1, -12), 1), COL.gas, 0.32, { meta: g("Sales gas to pipeline (after cooling)", ST.H2 ? ST.H2[1] : 45, ST.H2 ? ST.H2[1] : 45) });
    // amine circuit across the rack
    add(viaRack(P.amcRich, P.amrFeed, 3), COL.amine, 0.2, { meta: { svc: "Amine", name: "Rich amine to regenerator", t0: ST.C1 ? ST.C1[0] : 55, t1: ST.C1 ? ST.C1[1] : 99 } });
    add(viaRack(P.amrBot, P.amcLean, 4), COL.amine, 0.2, { meta: { svc: "Amine", name: "Lean amine to contactor", t0: ST.H3 ? ST.H3[0] : 121, t1: ST.H3 ? ST.H3[1] : 45 } });
    add([P.amrBot, V(-2, 1.4, 15.6), V(-12, 1.4, 15.6), P.reb], COL.amine, 0.22, { meta: { svc: "Amine", name: "Regenerator bottoms to reboiler", t0: ST.C2 ? ST.C2[0] : 119, t1: ST.C2 ? ST.C2[0] : 119 } });
    add([P.amrTop, V(-2, 23, 13), V(5, 23, 13), V(5, 23, 18), V(5, 5.2, 18)], COL.water, 0.18, { meta: { svc: "Overhead", name: "Regenerator overhead to condenser", t0: ST.H4 ? ST.H4[0] : 102, t1: ST.H4 ? ST.H4[1] : 50 } });
    add([P.amrTop, V(-2, 23.6, 13), V(-0.2, 23.6, 13), V(-0.2, 3.2, 13), V(-0.2, 3.2, 40)], COL.acid, 0.16, { meta: { svc: "Acid gas", name: "Acid gas to sulphur unit", t0: 50, t1: 50 } });
    // --- upstream: sour-gas wells and gathering lines
    const cap = D.capacity || 100, acid = D.acid || 2, tField = ST.C5 ? ST.C5[0] : 15;
    const pads = [[-182, -58], [-196, 8], [-166, 62], [-134, -34]], DEEP = -22;
    const mz = info("Montney Formation", "Tight Triassic siltstone under northeast BC and northwest Alberta, from about 700 m deep in the northeast to 3,500 m in the southwest and up to about 300 m thick. Fluids range from oil to dry gas, with a lot of condensate and liquids-rich gas.", [["Depth to the top", "about 700 to 3,500 m (drawn much shallower here)"], ["Development", "horizontal wells, multi-stage fracturing, multi-well pads"]], { key: "montney" });
    const slab = new T.Mesh(new T.BoxGeometry(124, 8, 232), mat(0xb98a4a, { m: 0, r: 1, t: 0.72 })); slab.position.set(-163, DEEP - 1, 2); slab.material.depthWrite = false; root.add(slab);
    slab.userData.eq = mz; st.pick.push(slab); mz.obj = slab; mz.focus = [-165, DEEP, 4, 120]; st.eq.montney = mz;
    addLabel(st, "Montney Formation (depth not to scale)", V(-150, DEEP + 3, 92), "end", mz);
    const fracM = mat(0xff6a00, { e: 0xff5a00, ei: 1.1, m: 0 });
    pads.forEach(([x, z], i) => {
      const d = info(`Montney pad ${i + 1}`, "A multi-well pad: several horizontal wells drilled from one surface location, each fractured in stages along its lateral. Raw gas comes up with condensate, water and H₂S and CO₂.", [["Wells on this pad", String(WELLX.length)], ["Share of plant feed", `${Math.round(cap / pads.length)} MMscf/d (${Math.round(cap * 1000 / 6 / pads.length).toLocaleString("en-CA")} boe/d)`], ["Acid gas", `${acid} % H₂S + CO₂`]], i === 0 ? { key: "well" } : {});
      place(wellPad(), x, z, d, i === 0 ? "Montney well pads" : null, "end");
      const dirZ = z < 0 || i === 1 && false ? -1 : 1, len = 46;
      WELLX.forEach((wx, j) => {
        const sx = x + wx, toeX = x + wx * 2.6, yL = DEEP - 1.2 + (j % 2) * 1.4;
        const path = [V(sx, 0, z), V(sx, yL + 4, z), V(sx, yL, z + dirZ * 4), V(toeX, yL, z + dirZ * len)];
        const w = pipe(path, 0x2f2f2f, 0.16); root.add(w); w.userData.meshes.forEach(ms => { ms.userData.eq = d; st.pick.push(ms); });
        for (let k = 1; k <= 7; k++) { const f = k / 8, p0 = path[2], p1 = path[3], fr = new T.Mesh(new T.SphereGeometry(0.55, 8, 6), fracM); fr.position.lerpVectors(p0, p1, f); fr.userData.keep = true; root.add(fr); }
      });
      add(direct(V(x + 2.2 + 2, 0.6, z), V(-84, 0.6, -13), 0.6 + i * 0.12), 0x5b4a2a, 0.24, { flow: true, meta: { svc: "Raw gas", name: `Gathering line from well pad ${i + 1}`, t0: tField, t1: tField } });
    });
    add([V(-84, 0.6, -13), V(-73, 0.9, -13)], 0x5b4a2a, 0.34, { flow: true, meta: { svc: "Raw gas", name: "Gathering header to the plant inlet", t0: tField, t1: tField } });
    const gl = info("Gathering system", "Buried or on-sleeper pipelines collect raw gas from the well pads and bring it to the plant inlet.", [["Plant feed", `${cap} MMscf/d (about ${(cap * 0.0283).toFixed(1)} million m³/d, ${Math.round(cap * 1000 / 6).toLocaleString("en-CA")} boe/d)`]], { key: "gather" });
    gl.focus = [-120, 0, -13, 60]; st.eq.gather = gl;
    addLabel(st, "Gathering lines", V(-110, 3, -13), "end", gl);
    // --- sulphur recovery
    add([V(-0.2, 3.2, 40), V(-0.2, 3.2, 53), V(-51, 3.2, 53), V(-51, 2.4, 61)], COL.acid, 0.16, { meta: { svc: "Acid gas", name: "Acid gas to the sulphur recovery unit", t0: 50, t1: 50 } });
    place(sru(), -45, 64, info("Sulphur recovery unit", "Claus process: a third of the H₂S is burned to SO₂, which reacts with the rest over catalyst to make elemental sulphur.", [["Acid gas in", `${(D.acidKmolH || 0).toFixed(0)} kmol/h`], ["Product", "Elemental sulphur"]], { key: "sru" }), "Sulphur recovery unit");
    // --- downstream: custody meter, transmission line, customers
    const tSales = ST.H2 ? ST.H2[1] : 45, sg = (n, mw_) => ({ svc: "Sales gas", name: n, t0: tSales, t1: tSales });
    place(meterStation(), 102, -12, info("Custody-transfer meter station", "The sales gas is measured for sale and checked against pipeline specifications (H₂S, water and heating value) before it enters the transmission system.", [["Volume", `${cap} MMscf/d`]], { key: "meter" }), "Meter station", "end");
    add([V(68, 0.8, -12), V(97, 0.8, -12), V(97, 1.1, -10.8)], COL.gas, 0.34, { flow: true, meta: sg("Sales gas to the meter station") });
    add([V(107, 1.1, -10.8), V(107, 0.8, -12), V(150, 0.8, -12)], COL.gas, 0.42, { flow: true, meta: sg("Transmission pipeline") });
    const tp = info("Transmission pipeline", "A large-diameter, high-pressure pipeline carries the gas hundreds of kilometres to market, with compressor stations along the way.", [], { key: "pipe" });
    tp.focus = [128, 0, -12, 36]; st.eq.pipe = tp;
    addLabel(st, "Transmission pipeline to market", V(128, 3, -12), "end", tp);
    add([V(150, 0.8, -12), V(150, 0.8, -40), V(166, 0.8, -40)], COL.gas, 0.24, { flow: true, meta: sg("Distribution to homes and businesses") });
    add([V(150, 0.8, -12), V(150, 0.8, 28), V(158, 0.8, 28)], COL.gas, 0.3, { flow: true, meta: sg("Fuel gas to a power plant") });
    const homes = info("Homes and businesses", "A local distribution company lowers the pressure at a city gate, adds odorant and delivers the gas for heating, hot water and cooking.", [], { key: "city" }); homes.focus = [182, 0, -40, 34];
    [[172, -52], [182, -52], [192, -52], [172, -40], [182, -40], [192, -40], [177, -28], [188, -28]].forEach(([x, z], i) => place(house([0xe2d6c4, 0xcfd8dc, 0xe8e0d0, 0xd7cfc2][i % 4]), x, z, homes, i === 0 ? "Homes and businesses" : null, "end"));
    place(powerPlant(), 172, 30, info("Gas-fired power plant", "Industrial users and power plants take the largest share of Canadian gas demand.", [], { key: "power" }), "Power plant", "end");
    addLabel(st, "Acid gas to SRU", V(-0.2, 4.8, 40), "end", info("Acid gas to sulphur unit", "H₂S and CO₂ stripped from the amine go to the sulphur recovery unit."));
    // glycol circuit
    add(viaRack(P.glcRich, P.glrFeed, 5), COL.glycol, 0.14, { meta: { svc: "Glycol", name: "Rich TEG to still", t0: ST.C3 ? ST.C3[0] : 50, t1: ST.C3 ? ST.C3[1] : 150 } });
    add(viaRack(P.glr, P.glcLean, 6), COL.glycol, 0.14, { meta: { svc: "Glycol", name: "Lean TEG to contactor", t0: ST.H5 ? ST.H5[0] : 204, t1: ST.H5 ? ST.H5[1] : 60 } });

    // turbine exhaust ducts to the WHRU (S2)
    if (D.s2) { const wu = D.units.find(u => u.hot === "H6"); [[-42.5, -16, "Inlet"], [-24.5, -16, "Sales"]].forEach(([x, z, k]) => add([V(x, 7, z), V(x, 7, -24), V(-30.6, 7, -24), V(-30.6, 5, -26)], COL.exhaust, 0.9, { flow: true, meta: { svc: "Exhaust duct", name: `${k} compressor turbine exhaust to WHRU`, t0: wu ? wu.hi : 480, t1: wu ? wu.hi : 480, isNew: true, mw: wu ? wu.duty / 2 : 0, exhaust: true } })); }
    // --- network units
    const spot = { C1: V(-10, 0, 8.5), C2: V(-20, 0, 9), C3: V(8, 0, 8.5), C4: V(22, 0, 9), C5: V(-50, 0, -7.5) };
    const coldPt = { C1: P.amrFeed, C2: P.reb, C3: P.glrFeed, C4: P.glr, C5: P.inh || P.k1in };
    const hotPt = { H1: P.k1out, H2: P.k2out, H3: P.amrBot, H4: P.amrTop, H5: P.glr, H6: V(-27, 3, -27) };
    const used = {};
    let loopBuilt = false;
    D.units.filter(u => u.type === "recovery").forEach(u => {
      const isNew = /New|enlarged/i.test(u.status || ""), col = isNew ? NEWC : COL.vessel;
      const data = info(u.id, `Heat recovery exchanger: ${u.hs} to ${u.cs}.`, [["Duty", MW(u.duty) + " MW"], ["Hot side", isFinite(u.hi) && isFinite(u.ho) ? `${Math.round(u.hi)} to ${Math.round(u.ho)} °C` : "–"], ["Cold side", isFinite(u.ci) && isFinite(u.co) ? `${Math.round(u.ci)} to ${Math.round(u.co)} °C` : "–"], ["Area", u.area > 0 ? Math.round(u.area) + " m²" : "–"], ["Status", u.status || "–"]], { tag: u.id });
      if (u.hot === "H6") {
        const inLoop = !(D.loopIds && D.loopIds.length) || D.loopIds.includes(u.id), tgt = coldPt[u.cold] || P.reb;
        if (inLoop) {     // exhaust heat reaches this user through the hot-oil loop; pump, tank and main lines are shared
          data.key = "loop:" + u.id;
          const sup = D.loop ? D.loop.supply : 165, ret = D.loop ? D.loop.ret : 135, pumpAt = V(-21, 0, 24);
          if (!loopBuilt) {
            loopBuilt = true;
            place(pump(NEWC), pumpAt.x, pumpAt.z, info("P-01 hot-oil pump", "Circulates oil around the loop.", [["Power", (D.loop && D.loop.pumpKw ? Math.round(D.loop.pumpKw) : "–") + " kW"]], { key: "pump" }), "P-01", hl ? "new" : "");
            place(drum(0.75, 3, NEWC, { elev: 5 }), -28, 26, info("TK-01 expansion tank", "Takes up oil expansion and sets the loop pressure.", [["Drawn for S2", "1.5 m ID × 3.0 m, 6.2 m³"]], { key: "tank" }), "TK-01", hl ? "new" : "");
            const lq = D.loop && D.loop.q ? D.loop.q : u.duty;
            add([V(-27, 6, -27), V(-27, 6, -22), V(-27, RACK.lv[1] + 0.7, -22), V(-27, RACK.lv[1] + 0.7, 26), V(-15, RACK.lv[1] + 0.7, 26), V(-15, 3, 26), V(-15, 3, 17.6)], COL.oil, 0.22, { flow: true, meta: { svc: "Hot oil", name: "Hot-oil supply, WHRU to the users", t0: sup, t1: sup, isNew: true, mw: lq, loop: "sup" } });
            add([V(-12, 1.2, 18.6), V(-12, 0.7, 24), V(pumpAt.x + 0.6, 0.7, 24)], COL.oil, 0.2, { flow: true, meta: { svc: "Hot oil", name: "Hot-oil return to the pump", t0: ret, t1: ret, isNew: true, mw: lq, loop: "ret" } });
            add([V(pumpAt.x - 1, 0.7, 24), V(-31, 0.7, 24), V(-31, RACK.lv[0] + 0.6, 24), V(-31, RACK.lv[0] + 0.6, -24), V(-31, 3, -27), V(-30, 3, -27)], COL.oil, 0.2, { flow: true, meta: { svc: "Hot oil", name: "Hot-oil return, pump to WHRU", t0: ret, t1: ret, isNew: true, mw: lq, loop: "ret" } });
          }
          if (u.cold !== "C2" && tgt) add(direct(V(-15, RACK.lv[1] + 0.7, 26), V(tgt.x, tgt.y + 0.6, tgt.z), RACK.lv[1] + 0.7), COL.oil, 0.15, { flow: true, meta: { svc: "Hot oil", name: `Hot-oil branch to ${D.names[u.cold] || u.cold}`, t0: sup, t1: sup, isNew: true, mw: u.duty, loop: "sup", unit: u.id } });
          const at_ = u.cold === "C2" || !tgt ? V(-15, RACK.lv[1] + 2.6, 22) : V(tgt.x, RACK.lv[1] + 2.6, tgt.z);
          addLabel(st, `${u.id} to ${D.names[u.cold] || u.cold}`, at_, hl ? "new" : "", data);
        } else {          // a coil in the exhaust duct that heats its process stream directly
          data.key = "ex:" + u.id; data.what = `Direct exhaust coil: turbine exhaust heats ${u.cs} without the oil loop.`;
          const cx = -20.5, cz = -31, coil = new T.Group(); coil.add(at(box(3.2, 6, 3.6, NEWC), 0, 3, 0)); coil.add(at(cyl(0.5, 5, COL.vesselDark), 0, 8.5, 0)); coil.userData.top = 11;
          place(coil, cx, cz, data, `${u.id}, ${MW(u.duty)} MW`, isNew && hl ? "new" : "");
          if (tgt) add(viaRack(V(cx, 6.2, cz + 1.8), V(tgt.x, tgt.y + 0.6, tgt.z), 1 + (lane++ % 5)), COL.rec, 0.15, { flow: true, glow: true, meta: { svc: "Recovery tie-in", name: `${u.id} to ${u.cs}`, t0: u.hi, t1: u.hi, isNew, mw: u.duty, unit: u.id } });
        }
        return;
      }
      const k = u.cold, n = used[k] = (used[k] || 0) + 1, base = spot[k] || V(0, 0, 8), x = base.x + (n - 1) * 4.2 * (k === "C5" ? 1 : -1), z = base.z;
      const r = Math.max(0.35, Math.min(0.95, 0.25 + Math.sqrt(Math.max(u.area || 20, 5)) * 0.045)), len = Math.max(3, Math.min(7.5, 2.5 + (u.area || 20) / 70));
      data.key = "ex:" + u.id;
      const ex = drum(r, len, col, { channel: true }); ex.rotation.y = Math.PI / 2; place(ex, x, z, data, `${u.id}, ${MW(u.duty)} MW`, isNew && hl ? "new" : "");
      const inH = hotPt[u.hot], inC = coldPt[k];
      if (inH) add((Math.abs(inH.z - z) > 6 ? viaRack(inH, V(x, r + 1, z - 1.5), 1 + (lane++ % 5)) : direct(inH, V(x, r + 1, z - 1.5), 3.2)), COL.rec, 0.15, { flow: true, glow: true, meta: { svc: "Recovery tie-in", name: `${u.hs} to ${u.id}`, t0: u.hi, t1: u.hi, isNew, mw: u.duty, unit: u.id } });
      if (inC) add((Math.abs(inC.z - z) > 6 ? viaRack(V(x, r + 1, z + 1.5), inC, 2 + (lane++ % 5)) : direct(V(x, r + 1, z + 1.5), inC, 2.6)), COL.amine, 0.12, { meta: { svc: "Recovery tie-in", name: `${u.id} to ${u.cs}`, t0: u.co, t1: u.co, isNew, unit: u.id } });
    });
    // fired duties: hot oil from the fired heater to each user
    D.units.filter(u => u.type === "heater" && u.duty > 1).forEach((u, i) => {
      const tgt = coldPt[u.cold]; if (!tgt || u.cold === "C5" || u.cold === "C4") return;
      add(direct(P.hoh, V(tgt.x + 0.4 * i, tgt.y, tgt.z + 0.8), 1.6 + i * 0.5), COL.oil, 0.13, { flow: true, meta: { svc: "Fired heat", name: `${u.id}: fired heat to ${u.cs}`, t0: u.hi, t1: u.hi, mw: u.duty, fired: true } });
    });
    // air coolers on the rack, placed near their hot stream
    const near = { H1: -30, H2: -12, H3: -6, H4: 2, H5: 14, H6: -27 };
    const taken = [];
    D.units.filter(u => u.type === "cooler" && u.duty > 1).sort((a, b) => (near[a.hot] || 0) - (near[b.hot] || 0)).forEach(u => {
      const len = 6, nf = Math.max(1, Math.min(3, Math.round(u.duty / 1500) + 1));
      let x = near[u.hot] != null ? near[u.hot] : 20; x = Math.round(x / 6) * 6 + 3;
      while (taken.includes(x)) x += 6; taken.push(x);
      const data = info(u.id, `Air cooler: rejects ${u.hs} heat to air.`, [["Duty", MW(u.duty) + " MW"], ["Hot side", isFinite(u.hi) && isFinite(u.ho) ? `${Math.round(u.hi)} to ${Math.round(u.ho)} °C` : "–"], ["Fans", String(nf)]], { tag: u.id });
      data.key = "ac:" + u.id;
      const ac = airCooler(len, nf, COL.bundle, st.spin); ac.position.set(x, RACK.top + 2.2, 0); root.add(ac); reg(ac, data); st.acPos.push({ x, duty: u.duty, id: u.id });
      addLabel(st, `${u.id}, ${MW(u.duty)} MW`, V(x, RACK.top + 4.2, 0), "", data);
    });
    flowDots(st, root);
    if (st.opts.why && st.whyRef) whyOverlay(st, D, root);
    if (st.opts.op && D.ops) opOverlay(st, D, root);
    st.scene.add(root);
    if (st.build) buildApply(st, st.build.k, false);
  }


  /* ---------- "Why S2": evidence laid over the model ---------- */
  function whyOverlay(st, D, root) {
    const W = st.whyRef.why, k = W.co2k, MWs = v => (v / 1000).toFixed(2), g = new T.Group(); root.add(g);
    const lab = (text, p, cls, d) => addLabel(st, text, p, cls, d || { name: text, what: "Evidence overlay for the Why view.", rows: [] });
    const cloud = (x, y, z, kw, what) => {
      const t = kw * k / 1000; if (t < 0.02) return;   // kt/yr
      const r = 1.4 + 3.4 * Math.cbrt(t), m_ = mat(0x55595f, { m: 0, r: 1, t: 0.42 }); m_.depthWrite = false;
      const c = new T.Group(); [[0, 0, 0, 1], [r * 0.55, r * 0.25, 0, 0.7], [-r * 0.5, r * 0.15, r * 0.2, 0.65]].forEach(([dx, dy, dz, f]) => { const sp = new T.Mesh(new T.SphereGeometry(r * f, 18, 12), m_); sp.position.set(dx, dy, dz); sp.userData.keep = true; c.add(sp); });
      c.position.set(x, y + r, z); g.add(c);
      st.ovAnim.push(tt => { c.position.y = y + r + Math.sin(tt * 0.6 + x) * 0.6; c.rotation.y = tt * 0.05; });
      lab(`CO₂ ${t.toFixed(1)} kt/yr`, V(x, y + r * 2.2, z), "why co2", { name: `CO₂ from ${what}`, what: "Fuel gas burned for heat, at 0.051 t CO₂e per GJ.", rows: [["Heat supplied", MWs(kw) + " MW"], ["CO₂e", `${t.toFixed(2)} kt/yr`]] });
    };
    const plume = (x, y, z, tC, mwEx, label) => {
      const h = 4 + 5 * mwEx, col = tColor(tC), m_ = mat(col, { m: 0, r: 1, e: col, ei: 0.6, t: 0.32 }); m_.depthWrite = false;
      const c = new T.Mesh(new T.ConeGeometry(1.6 + 0.5 * mwEx, h, 20, 1, true), m_); c.rotation.x = Math.PI; c.position.set(x, y + h / 2, z); c.userData.keep = true; g.add(c);
      st.ovAnim.push(tt => { const f = 1 + 0.06 * Math.sin(tt * 2.2 + z); c.scale.set(f, 1 + 0.04 * Math.sin(tt * 1.7), f); });
      if (label) lab(label, V(x, y + h + 1.5, z), "why", { name: "Exhaust to atmosphere", what: "Heat still leaving the turbines through the stack.", rows: [["Temperature", `${Math.round(tC)} °C`], ["Exergy lost", `${mwEx.toFixed(2)} MW`]] });
    };
    // fired heat as CO2
    const fh = D.firedHot || 0; cloud(32, 21, 20, fh, "the fired heater of the amine reboiler");
    if (D.heater && D.fired && D.fired.C5 > 1) cloud(-47, 19.5, -15, D.fired.C5, "the inlet gas heater");
    if (D.fired && D.fired.C4 > 1) cloud(16, 10, 15.5, D.fired.C4, "the TEG reboiler");
    // exhaust: two open stacks today, the WHRU stack in S2
    const tIn = D.temps && D.temps.H6 ? D.temps.H6[0] : 480, ex = D.exergy || {};
    if (D.s2) { plume(-25.8, 20, -29, D.loop ? D.loop.exOut : 289, (ex.stack || 2355) / 1000, `Exhaust ${Math.round(D.loop ? D.loop.exOut : 289)} °C`); }
    else [[-43, -16], [-25, -16]].forEach(([x, z], i) => plume(x, 10, z, tIn, (ex.stack || 5433) / 2000, i ? `Exhaust ${Math.round(tIn)} °C` : null));
    // heat rejected by the air coolers
    st.acPos.forEach(a => { const mwv = a.duty / 1000, h = 2 + 1.7 * mwv, m_ = mat(0xff6a3d, { m: 0, r: 1, e: 0xff6a3d, ei: 0.35, t: 0.2 }); m_.depthWrite = false;
      const c = new T.Mesh(new T.CylinderGeometry(2.3, 2.8, h, 18, 1, true), m_); c.position.set(a.x, RACK.top + 4.2 + h / 2, 0); c.userData.keep = true; g.add(c);
      st.ovAnim.push(tt => { c.material.opacity = 0.16 + 0.06 * Math.sin(tt * 1.5 + a.x); }); });
    g.traverse(o => { if (o.isMesh) o.castShadow = false; });
  }
  function whyPanel(st) {
    const el = st.whyEl, R = st.whyRef, W = R && R.why; if (!W || !st.opts.why) { el.hidden = true; return; }
    el.hidden = false; const showA = st.whyWhich === "A";
    el.innerHTML = `<button type="button" class="p3-x" aria-label="Close">×</button><b class="t">Why ${W.id} beats today's plant</b>
      <div class="sw" role="group" aria-label="Show"><button type="button" data-w="A" class="${showA ? "on" : ""}">Today</button><button type="button" data-w="opt" class="${showA ? "" : "on"}">With ${W.id}</button></div>
      <table><thead><tr><th></th><th>Today</th><th>${W.id}</th></tr></thead><tbody>${W.rows.map(r => `<tr><th>${esc(r[0])}</th><td>${esc(r[1])}</td><td class="o">${esc(r[2])}</td></tr>`).join("")}</tbody></table>
      <ul>${W.criteria.map(c => `<li class="${c[1] ? "" : "no"}"><i>${c[1] ? "✓" : "✗"}</i><span>${esc(c[0])}<small>${esc(c[2])}</small></span></li>`).join("")}</ul>
      <p>${esc(W.robust)} Ranked ${W.rank} of 4 on the weighted decision matrix (score ${Number(W.score).toFixed(2)} of 5).</p>
      <p style="color:#666">Grey clouds: CO₂ from fuel burned for heat. Red cones: hot exhaust and heat thrown to air, sized by MW.</p>`;
    el.querySelector(".p3-x").onclick = () => whyToggle(st, false);
    el.querySelectorAll("[data-w]").forEach(b => b.onclick = () => whyShow(st, b.dataset.w));
  }
  function whyShow(st, which) {
    if (!st.whyRef) return; st.whyWhich = which; st.data = which === "A" ? st.whyRef.today : st.whyRef; st.keepView = true; rebuild(st); st.keepView = false; whyPanel(st);
  }
  function whyToggle(st, on) {
    if (on && !(st.data && st.data.why) && !st.whyRef) { st.say(st.data && st.data.mode === "design" ? "Why S2 compares an option with today. Switch the 3D view to Selected option." : "Pick S1, S2 or S4 at the top to compare it with today."); return; }
    if (on) { if (st.tour && st.tour.kind === "build") tourEnd(st); if (st.trip && st.trip.on) tripStop(st); if (st.opts.op) opToggle(st, false); st.whyRef = st.data.why ? st.data : st.whyRef; st.whyWhich = "opt"; st.opts.why = true; }
    else { st.opts.why = false; if (st.whyRef) st.data = st.whyRef; st.whyWhich = "opt"; }
    mark(st, "[data-p3why]", !!st.opts.why); st.keepView = true; rebuild(st); st.keepView = false; whyPanel(st); if (on && !st.tour) view(st, (st.host.clientWidth || 0) > 640 ? "why" : "iso", 900);
  }

  /* ---------- operating range: the off-design rating shown on the model ---------- */
  const OPORDER = []; ["winter", "summer"].forEach(se => [1, 0.75, 0.5].forEach(f => [false, true].forEach(c => OPORDER.push({ f, season: se, clean: c }))));
  function opCase(st) { const O = st.data && st.data.ops; if (!O) return null; const s = st.op; return O.cases[`${s.f}|${s.season}|${s.clean ? 1 : 0}`] || null; }
  function opOverlay(st, D, root) {
    const c = opCase(st); if (!c) return;
    const top = key => { const d = st.eq[key]; if (!d || !d.obj || !d.obj.visible) return null; const b = new T.Box3().setFromObject(d.obj); return V((b.min.x + b.max.x) / 2, b.max.y + 2.6, (b.min.z + b.max.z) / 2); };
    const tag = (text, p, bad, d) => { if (p) addLabel(st, text, p, "op" + (bad ? " bad" : ""), Object.assign({ name: text, what: "Off-design rating for the case set in the Operating range panel.", rows: [] }, d || {})); };
    const pc = v => Math.round(v * 100) + " %", MWs = v => (v / 1000).toFixed(2);
    const loopKey = id => { const lu = (D.units || []).find(x => x.id === id); return lu ? ({ C1: "amr", C2: "reb", C3: "glr", C4: "glr", C5: "inh" })[lu.cold] || "reb" : "reb"; };
    Object.keys(c.units).forEach(id => { const u = c.units[id], p = top("ex:" + id) || (u.loopUser ? top(loopKey(id)) : null);
      st.labels.forEach(l => { if (l.data && l.data.key === "ex:" + id) l.data.opHide = true; });
      if (u.idle) (st.pipes || []).forEach(q => { if ((q.userData.meta || {}).unit === id) q.userData.idle = true; });
      const rows = [["This case", MWs(u.req) + " MW"], ["Capability", MWs(u.cap) + " MW"], ["Bypass", u.idle ? "–" : pc(u.bypass)]];
      if (u.idle) tag(`${id} idle`, p, false, { name: `${id}: no duty in this case`, what: "Its process stream needs no heat in this case (the inlet heater is off in summer), so the exchanger and its tie-in carry nothing.", rows });
      else if (u.short > 1) tag(`${id} ${MWs(u.req)} MW, short ${MWs(u.short)}`, p, true, { name: `${id}: short of duty`, what: "The exchanger cannot carry the duty in this case; the fired heater makes up the rest.", rows });
      else tag(`${id} ${MWs(u.req)} MW${u.bypass >= 0.03 ? `, bypass ${pc(u.bypass)}` : ""}`, p, false, { name: `${id} in this case`, what: u.bypass >= 0.03 ? "The exchanger has more area than this case needs, so its bypass valve opens to hold the outlet temperature." : "The exchanger carries this case's duty with its bypass closed.", rows }); });
    if (c.loop) tag(c.loop.divert >= 0.02 ? `Diverter ${pc(c.loop.divert)} around the coil` : "All exhaust through the coil", top("whru"), c.loop.short > 1,
      { name: "WHRU diverter damper", what: "Sends exhaust around the coil so the oil leaves at its set point.", rows: [["Diverted", pc(c.loop.divert)], ["Stack", Math.round(c.loop.stack) + " °C"], ["Oil return", Math.round(c.loop.ret) + " °C"]] });
    tag(`Plant fired heat ${MWs(c.fired)} MW`, top("hoh"), c.short > 1, { name: "Fired heat in this case", what: "All fired heaters together, including any make-up for exchangers that fall short.", rows: [["Fired", MWs(c.fired) + " MW"]] });
    if (D.heater && st.op.season === "summer") tag("Off in summer", top("inh"), false, { name: "Inlet gas heater", what: "No hydrate risk in summer, so the heater and its recovery duty are idle." });
  }
  function opPanel(st) {
    const el = st.opEl, O = st.data && st.data.ops; if (!O || !st.opts.op) { el.hidden = true; return; }
    const c = opCase(st), s = st.op; el.hidden = false;
    const seg = (k, opts) => `<div class="sw sw3" role="group" aria-label="${k}">${opts.map(([v, t]) => `<button type="button" data-o="${k}" data-v="${v}" class="${String(s[k]) === String(v) ? "on" : ""}">${t}</button>`).join("")}</div>`;
    el.innerHTML = `<button type="button" class="p3-x" aria-label="Close">×</button><b class="t">Operating range: ${esc(O.title)}</b>
      <div class="opg"><span>Throughput</span>${seg("f", [[1, "100 %"], [0.75, "75 %"], [0.5, "50 %"]])}</div>
      <div class="opg"><span>Season</span>${seg("season", [["winter", "Winter"], ["summer", "Summer"]])}</div>
      <div class="opg"><span>Exchangers</span>${seg("clean", [[false, "Fouled"], [true, "Clean"]])}</div>
      ${c ? `<ul>${c.lines.map(l => `<li class="${l[0] ? "" : "no"}"><i>${l[0] ? "✓" : "!"}</i><span>${esc(l[1])}${l[2] ? `<small>${esc(l[2])}</small>` : ""}</span></li>`).join("")}</ul>` : ""}
      <div class="opb"><button type="button" class="btn" data-o="play">${st.opPlay ? "Stop" : "Play all 12 cases"}</button><span>${st.opPlay ? `Case ${Math.max(1, st.opPlay.i)} of 12` : ""}</span></div>
      <p>${esc(O.note)}</p>`;
    el.querySelector(".p3-x").onclick = () => opToggle(st, false);
    el.querySelectorAll("[data-o]").forEach(b => b.onclick = () => { const k = b.dataset.o;
      if (k === "play") { if (st.opPlay) st.opPlay = null; else { st.opPlay = { i: 0, next: 0 }; } opPanel(st); return; }
      st.opPlay = null; st.op[k] = k === "f" ? Number(b.dataset.v) : k === "clean" ? b.dataset.v === "true" : b.dataset.v; opApply(st); });
  }
  function opApply(st) { st.keepView = true; st.keepTour = true; rebuild(st); st.keepView = false; st.keepTour = false; opPanel(st); }
  function opTick(st, now) {
    const P_ = st.opPlay; if (!P_ || !st.opts.op) return;
    if (now < P_.next) return;
    if (P_.i >= OPORDER.length) { st.opPlay = null; opPanel(st); return; }   // stop on the last case shown
    Object.assign(st.op, OPORDER[P_.i]); P_.i++; P_.next = now + 2600; opApply(st);
  }
  function opToggle(st, on) {
    if (on && !(st.data && st.data.ops)) { st.say(st.data && st.data.mode === "design" ? "The operating range is rated for the options, not for a Designer drawing." : "The operating range is rated for S1 and S2, the options that add exchangers. Pick one at the top."); return; }
    if (on) { if (st.tour) tourEnd(st); if (st.trip && st.trip.on) tripStop(st); if (st.opts.why) whyToggle(st, false); }
    st.opts.op = on; st.opPlay = null; if (!on) Object.assign(st.op, { f: 1, season: "winter", clean: false });
    mark(st, "[data-p3op]", on); opApply(st); if (on && !st.tour) view(st, (st.host.clientWidth || 0) > 640 ? "why" : "iso", 900);
  }

  /* ---------- build sequence: each new item appears with its installed cost ---------- */
  function buildStops(st) {
    const B = st.data.build, out = [];
    out.push({ bstep: 0, view: "iso", title: `Building ${B.id}: the existing plant`, text: B.start });
    B.items.forEach((it, i) => out.push({ bstep: i + 1, d: st.eq[it.focus] || null, view: "iso", title: it.title, text: it.text }));
    out.push({ bstep: B.items.length + 1, view: "iso", title: `${B.id} built`, text: B.end });
    return out;
  }
  function buildBar(st, s) {
    const B = st.data.build, k = Math.min(s.bstep, B.items.length), spent = B.items.slice(0, k).reduce((a, it) => a + it.cost, 0), it = s.bstep >= 1 && s.bstep <= B.items.length ? B.items[s.bstep - 1] : null;
    const M = v => "$" + (v / 1e6).toFixed(2) + "M";
    return `<div class="p3-capbar" role="img" aria-label="Capital so far ${M(spent)} of ${M(B.total)}"><i style="width:${(spent / B.total * 100).toFixed(1)}%"></i></div><div class="p3-capv"><span>${it ? `+${M(it.cost)}` : ""}</span><b>${M(spent)} of ${M(B.total)}</b></div>`;
  }
  function pipeIn(p, it) { const mt = p.userData.meta || {}; return (it.exhaust && mt.exhaust) || (it.loop && mt.loop) || (it.unit && mt.unit === it.unit); }
  function grow(st, obj) { const t0 = performance.now(); obj.scale.setScalar(0.01); st.fx.push(now => { const f = Math.min(1, (now - t0) / 750), e = 1 - Math.pow(1 - f, 3); obj.scale.setScalar(Math.max(0.01, e * (1 + 0.08 * Math.sin(f * Math.PI)))); return f < 1; }); }
  function pulse(st, obj) { const t0 = performance.now(), s0 = obj.scale.x || 1; st.fx.push(now => { const f = Math.min(1, (now - t0) / 1200); obj.scale.setScalar(s0 * (1 + 0.14 * Math.sin(f * Math.PI * 2) * (1 - f))); return f < 1; }); }
  function layPipe(st, p) { const ms = p.userData.meshes || [], t0 = performance.now(); ms.forEach(m_ => { m_.visible = false; }); st.fx.push(now => { const f = Math.min(1, (now - t0) / 1100); ms.forEach(m_ => { m_.visible = (m_.userData.f || 0) <= f; }); return f < 1; }); }
  function buildApply(st, k, anim) {
    const B = st.data && st.data.build; if (!B || !st.root) return;
    st.build.k = k; const hidden = new Set();
    B.items.forEach((it, i) => { const step = i + 1, on = step <= k, fresh = anim && step === k;
      (it.eq || []).forEach(key => { const d = st.eq[key]; if (!on) hidden.add(key); if (!d || !d.obj) return; d.obj.visible = on; if (fresh) grow(st, d.obj); });
      (it.tags || []).forEach(key => { if (!on) hidden.add(key); });
      if (fresh) (it.pulse || []).forEach(key => { const d = st.eq[key]; if (d && d.obj) pulse(st, d.obj); });
      (st.pipes || []).forEach(p => { if (!pipeIn(p, it)) return; p.visible = on; if (fresh) layPipe(st, p); else (p.userData.meshes || []).forEach(m_ => { m_.visible = true; }); }); });
    st.labels.forEach(l => { if (l.data && l.data.key != null) l.data.hidden = hidden.has(l.data.key); });
    if (st.oldStacks) st.oldStacks.visible = k < 1;
  }
  function buildStart(st) {
    const D = st.data;
    if (!(D && D.build)) { st.say(D && D.mode === "design" ? "The build sequence is for the options. Switch the 3D view to Selected option." : D && D.id === "S4" ? "S4 changes the amine steam ratio; it adds no equipment to build." : "Pick S1 or S2 at the top to watch it being built."); return; }
    if (st.tour) tourEnd(st); if (st.opts.why) whyToggle(st, false); if (st.opts.op) opToggle(st, false); tripStop(st);
    st.build = { k: 0 }; st.keepView = true; rebuild(st); st.keepView = false;
    st.tour = { stops: buildStops(st), i: 0, playing: true, rec: false, kind: "build" }; mark(st, "[data-p3build]", true); tourGo(st, 0);
  }
  function buildEnd(st) { if (!st.build) return; st.build = null; mark(st, "[data-p3build]", false); st.keepView = true; st.keepTour = true; rebuild(st); st.keepView = false; st.keepTour = false; }

  /* ---------- temperature view ---------- */
  const TSTOP = [[15, 0x2c5aa0], [70, 0x3fb0c9], [130, 0xf2d13a], [220, 0xf08a24], [480, 0xc8102e]];
  function tColor(t) {
    if (!isFinite(t)) return 0x9aa0a6;
    if (t <= TSTOP[0][0]) return TSTOP[0][1];
    for (let i = 1; i < TSTOP.length; i++) if (t <= TSTOP[i][0]) {
      const [a, ca] = TSTOP[i - 1], [b, cb] = TSTOP[i], f = (t - a) / (b - a);
      const ch = (c, sft) => (c >> sft) & 255, mix = sft => Math.round(ch(ca, sft) + (ch(cb, sft) - ch(ca, sft)) * f);
      return (mix(16) << 16) | (mix(8) << 8) | mix(0);
    }
    return TSTOP[TSTOP.length - 1][1];
  }
  const TM = {};
  function tMat(t) { const q = Math.round(t / 5) * 5; return TM[q] || (TM[q] = mat(tColor(q), { m: 0.1, r: 0.55, e: tColor(q), ei: 0.55 })); }
  function pipeTemps(st, p) {
    const mt = p.userData.meta || {}, tr = st.trip && st.trip.on ? st.trip.now : null;
    if (tr && mt.loop) { const half = Math.max(0, (st.data.loop ? st.data.loop.supply - st.data.loop.ret : 30) / 2 * (tr.qLoop / Math.max(tr.loopQ, 1))); return mt.loop === "sup" ? [tr.T + half, tr.T + half] : [tr.T - half, tr.T - half]; }
    if (tr && mt.exhaust && tr.t > 0) return [120, 120];
    return [mt.t0, isFinite(mt.t1) ? mt.t1 : mt.t0];
  }
  const GHOST = () => mat(0xb9c1c9, { m: 0, r: 0.9, t: 0.38 });
  function recolor(st) {
    if (!st.root) return;
    const on = !!st.opts.temp;
    if (st.ghosted !== on) {
      if (st.selObj) select(st, null);
      st.root.traverse(o => {
        if (!o.isMesh || o.userData.keep || o.userData.f !== undefined) return;
        if (on) { o.userData.ghostOrig = o.material; o.material = GHOST(); o.castShadow = false; }
        else if (o.userData.ghostOrig) { o.material = o.userData.ghostOrig; delete o.userData.ghostOrig; o.castShadow = true; }
      });
      (st.pipes || []).forEach(p => p.userData.meshes.forEach(ms => { const k = on ? 1.6 : 1; if (ms.geometry.type === "SphereGeometry") ms.scale.setScalar(k); else ms.scale.set(k, 1, k); }));
      st.ghosted = on;
    }
    (st.pipes || []).forEach(p => {
      const [t0, t1] = pipeTemps(st, p);
      p.userData.meshes.forEach(ms => { if (ms.userData.orig) return; ms.material = st.opts.temp && isFinite(t0) ? tMat(t0 + ((isFinite(t1) ? t1 : t0) - t0) * (ms.userData.f || 0)) : p.userData.baseMat; });
    });
    if (st.legend) st.legend.hidden = !st.opts.temp || !!(st.data && st.data.mode === "design");
  }

  /* ---------- guided tour ---------- */
  function tourStops(st) {
    const D = st.data, E = st.eq, out = [], name = D.id === "A" ? "today's plant" : D.id;
    if (D.mode === "design") {
      out.push({ view: "iso", title: D.title, text: `${D.blocks.filter(b => DTYPE[b.type]).length} units and ${D.edges.length} streams, laid out as drawn in the Designer.` });
      D.blocks.filter(b => DTYPE[b.type] && E["u:" + b.id]).sort((a, b) => a.cx - b.cx || a.cy - b.cy).slice(0, 14).forEach(b => { const d = E["u:" + b.id]; out.push({ d, title: d.name, text: [d.what].concat(b.lines.slice(0, 2)).join(" ") }); });
      out.push({ view: "iso", title: D.title, text: "End of the tour. Edit the drawing in the Designer and this view follows it." });
      return out;
    }
    const MW = v => (v / 1000).toFixed(2);
    const ST = D.temps || {}, T_ = (k, i) => ST[k] ? Math.round(ST[k][i]) : null, cap = D.capacity || 100, row = (d, k) => ((d && d.rows || []).find(r => r[0] === k) || [0, ""])[1];
    const opt = D.id === "A" ? "today's plant" : D.id, CH = (c, d, title, text, extra) => { if (d || (extra && extra.view)) out.push(Object.assign({ ch: c, d, title, text }, extra || {})); };
    CH(0, null, "From the Montney to the customer", `Follow the gas from the Montney wells to the people who use it. ${D.vol || cap + " MMscf/d"} of raw sour gas is gathered, cleaned, dried and compressed here, then metered and sent down a transmission pipeline. The heat recovery in ${opt} sits inside the plant, between those steps.`, { view: "site" });
    CH(0, E.montney && Object.assign({}, E.montney, { cam: [[-70, 26, 140], [-168, -20, 10]] }), "The Montney Formation", `The plant is fed from the Montney, a tight siltstone under northeast BC and northwest Alberta and one of the largest gas resources in North America. It lies about 700 to 3,500 m down and ranges from oil to dry gas, with a lot of condensate and liquids-rich gas. The ground is see-through here and the depth is squeezed so the wells fit on screen.`);
    CH(0, E.well, "Montney well pads", `Each pad drills several wells from one surface location. They run down, turn and go horizontal through the Montney, and are fractured in stages along the lateral (the orange marks) so the tight rock will flow. Raw gas comes up with condensate, water and ${D.acid || 2} % H₂S and CO₂; a line heater stops hydrates and a test separator measures each well.`);
    CH(1, E.gather, "Gathering system", `Gathering lines carry the raw gas from every pad to the plant inlet. Because the gas is sour and wet, they are built for H₂S service and can freeze or corrode if water drops out.`);
    CH(2, E.sep, "Inlet separator", `The first stop at the plant. Free water and Montney condensate drop out here; the liquids go to stabilization and the gas carries on.${D.heater ? ` In winter the inlet heater warms it from ${T_("C5", 0) ?? 5} to ${T_("C5", 1) ?? 30} °C to stay clear of hydrates.` : ""}`);
    CH(2, E.k1, "Inlet compression", `A gas-turbine-driven compressor raises the pressure for treating. Compression heats the gas to about ${T_("H1", 0) ?? 130} °C (stream H1); it has to be cooled back to ${T_("H1", 1) ?? 45} °C before the amine contactor.`);
    CH(2, E.amc, "Amine contactor: removing H₂S and CO₂", `Gas flows up through the column against lean amine flowing down. The amine absorbs the H₂S and CO₂, so sweet gas leaves the top. The rich amine is sent to the regenerator to be cleaned and reused.`);
    CH(2, E.amr, "Amine regenerator", `The rich amine is heated to about ${T_("C1", 1) ?? 99} °C by the hot lean amine in the existing lean/rich exchanger, then stripped in this column. Heat at the bottom drives the acid gas out; hot lean amine leaves for the contactor.`);
    CH(2, E.reb, "Amine reboiler: the plant's biggest heat user", `Boiling the regenerator bottoms takes ${((D.duty && D.duty.C2 || 0) / 1000).toFixed(2)} MW. ${D.s2 ? "In this option the heat comes from turbine exhaust through the hot-oil loop instead of burning fuel gas." : "Today that heat comes from burning fuel gas in the fired heater."}`);
    CH(2, E.sru, "Sulphur recovery", `The acid gas goes to a Claus unit. Part of the H₂S is burned to SO₂, which reacts with the rest over catalyst to make elemental sulphur, sold as a by-product. The tail gas goes to the incinerator stack.`);
    CH(2, E.glc, "Glycol dehydration", `Sweet gas still holds water. In this contactor lean triethylene glycol (TEG) absorbs it, so the gas meets pipeline water limits. The rich glycol is boiled at up to 204 °C in the regenerator and reused.`);
    CH(2, E.k2, "Sales compression", `The second turbine-driven compressor lifts the dry gas to pipeline pressure. Its discharge, about ${T_("H2", 0) ?? 135} °C (stream H2), is another heat source that air coolers throw away today.`);
    // heat recovery chapter
    if (E.whru) CH(3, E.whru, "Waste-heat recovery unit", `Both turbines exhaust at about ${T_("H6", 0) ?? 480} °C. A finned coil in the exhaust (${row(E.whru, "Duty")}) heats hot oil; the exhaust leaves at about ${Math.round((D.loop && D.loop.exOut) || 289)} °C. A diverter damper lets the turbines run with the coil out of service.`);
    if (E.pump) CH(3, E.pump, "Hot-oil loop", `Pump P-01 moves about ${Math.round(D.loop ? D.loop.m3h : 0)} m³/h of oil at ${Math.round(D.loop ? D.loop.supply : 165)} °C to the amine reboiler and back at ${Math.round(D.loop ? D.loop.ret : 135)} °C. The supply temperature is capped by the reboiler's 8,000 Btu/h·ft² heat-flux limit, and TK-01 takes up the oil's expansion.`);
    Object.keys(E).filter(k => k.startsWith("ex:")).sort().forEach(k => { const d = E[k]; CH(3, d, `${d.name}: heat recovery exchanger`, `${d.what.replace(/^Heat recovery exchanger: /, "").replace(/\.$/, "")}. ${row(d, "Duty")}, ${String(row(d, "Status")).toLowerCase()}. Heat that used to go to an air cooler now does useful work.`); });
    const acs = Object.keys(E).filter(k => k.startsWith("ac:"));
    if (acs.length) { const tot = acs.reduce((a, k) => a + parseFloat(row(E[k], "Duty") || 0), 0); CH(3, E[acs[0]], "Air coolers on the pipe rack", `${acs.length} cooler${acs.length > 1 ? "s" : ""} still reject ${tot.toFixed(2)} MW to air. Fans cost power, so every MW recovered upstream saves fan power too.`); }
    if (E.hoh) CH(3, E.hoh, "Fired heater of the amine reboiler", `It still supplies ${((D.firedHot || 0) / 1000).toFixed(2)} MW in ${opt}.${D.s2 ? " It stays as the backup: if the turbines trip, it lights and carries the reboiler." : " Burning this fuel is what the retrofit sets out to cut."}`);
    // sales and market
    CH(4, E.meter, "Custody-transfer meter", `The gas leaving the plant is measured for sale and checked against pipeline specifications for H₂S, water and heating value. This is where the plant gets paid.`);
    CH(4, E.pipe, "Transmission pipeline", `A large-diameter, high-pressure pipeline carries the gas hundreds of kilometres to market. Compressor stations along the way keep the pressure up.`);
    CH(5, E.city, "Homes and businesses", `A local distribution company cuts the pressure at a city gate, adds the odorant you smell in a leak, and delivers the gas for heating, hot water and cooking.`);
    CH(5, E.power, "Industry and power", `Power plants and industrial users take the largest share. ${D.vol || cap + " MMscf/d"} is ${D.volDay || "about " + (cap * 0.0283).toFixed(1) + " million cubic metres of gas"} every day.`);
    if (D.why) {
      CH(6, null, `Why ${D.id}: today's plant`, D.why.tour[0], { view: "why", act: "A" });
      CH(6, null, `Why ${D.id}: with ${D.id}`, D.why.tour[1], { view: "why", act: "opt" });
      CH(6, null, `Does ${D.id} meet the brief?`, D.why.tour[2], { view: "why", act: "opt" });
    }
    CH(6, null, D.id === "A" ? "Summary: today's plant" : `Summary: ${D.id}`, D.summary || "", { view: "site", act: D.why ? "off" : null });
    out.forEach((x, i) => { x.n = i; });
    return out;
  }
  const CHAPTERS = ["Field", "Gathering", "Processing", "Heat recovery", "Sales", "Customer", "Why it wins"];
  function camTo(st, cam, dur) {
    const to = V(...cam[0]), c = V(...cam[1]), from = st.camera.position.clone(), t0 = st.controls.target.clone(), start = performance.now();
    st.tween = now => { const f = Math.min(1, (now - start) / dur), e = f < 0.5 ? 2 * f * f : 1 - Math.pow(-2 * f + 2, 2) / 2; st.camera.position.lerpVectors(from, to, e); st.controls.target.lerpVectors(t0, c, e); if (f >= 1) st.tween = null; };
  }
  function focusOn(st, d, dur) {
    let c, sz;
    if (d.focus) { c = new T.Vector3(d.focus[0], d.focus[1], d.focus[2]); sz = d.focus[3]; }
    else { const box = new T.Box3().setFromObject(d.obj); c = box.getCenter(new T.Vector3()); sz = box.getSize(new T.Vector3()).length(); }
    const dir = new T.Vector3(0.55, 0.5, 0.85).normalize(), dist = Math.max(22, Math.min(75, sz * 2.6)) * Math.max(1, fit(st) * 0.8);
    // keep the subject clear of the caption in the lower left: aim a little below and to the left of it
    const right = new T.Vector3().crossVectors(dir.clone().negate(), new T.Vector3(0, 1, 0)).normalize();
    if (st.tour && (st.host.clientWidth || 0) > 640) c = c.clone().addScaledVector(right, -dist * 0.17).add(new T.Vector3(0, -dist * 0.1, 0));
    const to = c.clone().addScaledVector(dir, dist), from = st.camera.position.clone(), t0 = st.controls.target.clone(), start = performance.now();
    st.tween = now => { const f = Math.min(1, (now - start) / dur), e = f < 0.5 ? 2 * f * f : 1 - Math.pow(-2 * f + 2, 2) / 2; st.camera.position.lerpVectors(from, to, e); st.controls.target.lerpVectors(t0, c, e); if (f >= 1) st.tween = null; };
  }
  function tourGo(st, i) {
    const tr = st.tour; if (!tr) return;
    if (i >= tr.stops.length) { tourEnd(st); return; }
    tr.i = Math.max(0, i); const s = tr.stops[tr.i];
    if (s.act) { st.keepTour = true; if (s.act === "off") { if (st.opts.why && st.tourWhy) whyToggle(st, false); st.tourWhy = false; } else { if (!st.opts.why) { whyToggle(st, true); st.tourWhy = true; } if (st.opts.why) whyShow(st, s.act); } st.keepTour = false; }
    select(st, null); st.selData = s.d || null; st.labels.forEach(l => l.el.classList.toggle("on", !!s.d && (l.data === s.d || !!(l.data && l.data.key && l.data.key === s.d.key))));
    if (s.d && s.d.cam) camTo(st, s.d.cam, 1600); else if (s.d) focusOn(st, s.d, 1400); else view(st, s.view || "iso", 1400);
    if (s.bstep != null) buildApply(st, s.bstep, true);   // after the camera move, so focus uses the full-size item
    tr.next = performance.now() + Math.max(5200, Math.min(9000, 2600 + (s.text || "").length * 32));
    st.cap.hidden = false;
    const chips = tr.kind === "build" ? buildBar(st, s) : st.data.mode === "design" ? "" : `<div class="p3-ch">${CHAPTERS.map((c, i) => `<span${i === s.ch ? ' class="on"' : i < s.ch ? ' class="done"' : ""}>${c}</span>`).join("")}</div>`;
    st.cap.innerHTML = `${chips}<div class="p3-cap-t">${esc(s.title)}</div><p>${esc(s.text)}</p><div class="p3-cap-b"><span>${tr.i + 1} / ${tr.stops.length}</span>${tr.rec ? `<span class="rec">Recording</span>` : `<button type="button" data-t="prev">Back</button><button type="button" data-t="pause">${tr.playing ? "Pause" : "Play"}</button><button type="button" data-t="next">Next</button><button type="button" data-t="end">End tour</button>`}</div>`;
    st.cap.querySelectorAll("[data-t]").forEach(b => b.onclick = () => { const k = b.dataset.t; if (k === "prev") tourGo(st, tr.i - 1); else if (k === "next") tourGo(st, tr.i + 1); else if (k === "end") tourEnd(st); else { tr.playing = !tr.playing; tr.next = performance.now() + 3000; b.textContent = tr.playing ? "Pause" : "Play"; } });
  }
  function tourStart(st, rec) { if (st.build) buildEnd(st); tripStop(st); st.tour = { stops: tourStops(st), i: 0, playing: true, rec: !!rec }; mark(st, "[data-p3tour]", true); tourGo(st, 0); }
  function tourEnd(st) { const tr = st.tour; st.tour = null; st.cap.hidden = true; select(st, null); mark(st, "[data-p3tour]", false); if (tr && tr.kind === "build") buildEnd(st); if (st.tourWhy) { st.tourWhy = false; whyToggle(st, false); } if (tr && tr.rec) recStop(st); }
  function mark(st, sel, on) { st.ui.querySelectorAll(sel).forEach(b => b.setAttribute("aria-pressed", String(on))); }

  /* ---------- image and video export ---------- */
  function rr(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }
  function composite(st, ctx, W, H) {
    const src = st.renderer.domElement, sw = src.width, sh = src.height, cw = st.host.clientWidth, ch = st.host.clientHeight;
    const k = Math.max(W / sw, H / sh), dw = sw * k, dh = sh * k, ox = (W - dw) / 2, oy = (H - dh) / 2, ks = dw / cw;
    ctx.fillStyle = "#dfe5ea"; ctx.fillRect(0, 0, W, H); ctx.drawImage(src, ox, oy, dw, dh);
    const fs = Math.round(13 * ks);
    ctx.font = `600 ${fs}px Barlow, Arial, sans-serif`; ctx.textBaseline = "middle";
    st.labels.forEach(l => { if (l.el.style.display === "none" || !st.opts.labels || !l.on) return;
      const tw = ctx.measureText(l.el.textContent).width + fs, th = fs * 1.7, x = ox + l.sx * ks - tw / 2, y = oy + l.sy * ks - th;
      const cls = l.el.classList, dark = ["why", "co2", "op"].some(c => cls.contains(c)); ctx.fillStyle = cls.contains("why") || cls.contains("bad") ? "#c8102e" : cls.contains("co2") ? "#4a4f55" : cls.contains("op") ? "#1f5f8b" : cls.contains("new") ? "#fed34c" : "rgba(255,255,255,.94)"; rr(ctx, x, y, tw, th, 1); ctx.fill();
      ctx.strokeStyle = cls.contains("new") || cls.contains("end") ? "#14171a" : dark ? "rgba(0,0,0,0)" : "#8b939b"; ctx.lineWidth = Math.max(1, ks); ctx.stroke();
      ctx.fillStyle = dark ? "#fff" : "#14171a"; ctx.fillText(l.el.textContent, x + fs / 2, y + th / 2); });
    // title bar
    const pad = Math.round(H * 0.025), tf = Math.round(H * 0.032);
    ctx.font = `700 ${tf}px "Barlow Condensed", "Arial Narrow", Arial, sans-serif`; const title = st.data.caption || "Heat Recovery";
    const tw = ctx.measureText(title).width + pad * 2; ctx.fillStyle = "#000"; rr(ctx, pad, pad, tw, tf * 1.7, 1); ctx.fill(); ctx.fillStyle = "#fff"; ctx.fillText(title, pad * 2, pad + tf * 0.85);
    // tour caption or trip readout
    const box = (head, body) => { const bf = Math.round(H * 0.022), hf = Math.round(H * 0.028), mw = W * 0.42; ctx.font = `400 ${bf}px Barlow, Arial, sans-serif`;
      const words = String(body || "").split(" "), lines = []; let cur = ""; words.forEach(w_ => { const t = cur ? cur + " " + w_ : w_; if (ctx.measureText(t).width > mw - pad * 2) { lines.push(cur); cur = w_; } else cur = t; }); if (cur) lines.push(cur);
      const bh = hf * 1.6 + lines.length * bf * 1.4 + pad, y = H - pad - bh; ctx.fillStyle = "rgba(255,255,255,.96)"; rr(ctx, pad, y, mw, bh, 1); ctx.fill(); ctx.strokeStyle = "#8b939b"; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.fillStyle = "#0d0d0d"; ctx.font = `700 ${hf}px "Barlow Condensed", "Arial Narrow", Arial, sans-serif`; ctx.fillText(head, pad * 1.8, y + hf * 0.9);
      ctx.font = `400 ${bf}px Barlow, Arial, sans-serif`; ctx.fillStyle = "#333"; lines.forEach((ln, i) => ctx.fillText(ln, pad * 1.8, y + hf * 1.7 + i * bf * 1.4 + bf * 0.5)); };
    if (st.tour) { const s = st.tour.stops[st.tour.i]; box((st.data.mode === "design" || s.ch == null ? "" : CHAPTERS[s.ch] + ": ") + s.title, s.text); }
    else if (st.trip && st.trip.on && st.trip.now) { const n = st.trip.now; box(`Turbine trip, ${st.trip.label}: ${fmtT(n.t)}`, `Reboiler duty delivered ${Math.round(n.pct * 100)} %. Oil ${Math.round(n.T)} °C. Backup firing ${Math.round(n.qBackup / Math.max(n.Qdem, 1) * 100)} % of demand.`); }
    if (st.opts.temp) { const lw = W * 0.22, lh = Math.round(H * 0.018), x = W - pad - lw, y = H - pad - lh * 3; const g = ctx.createLinearGradient(x, 0, x + lw, 0);
      TSTOP.forEach(([t, c]) => g.addColorStop((t - 15) / (480 - 15), "#" + c.toString(16).padStart(6, "0"))); ctx.fillStyle = "rgba(255,255,255,.92)"; rr(ctx, x - 10, y - lh * 1.9, lw + 20, lh * 4.4, 6); ctx.fill();
      ctx.fillStyle = g; ctx.fillRect(x, y, lw, lh); ctx.fillStyle = "#333"; ctx.font = `500 ${Math.round(lh * 0.9)}px Barlow, Arial, sans-serif`; ctx.fillText("Line temperature, °C", x, y - lh * 0.8); ctx.fillText("15", x, y + lh * 1.8); ctx.textAlign = "right"; ctx.fillText("480", x + lw, y + lh * 1.8); ctx.textAlign = "left"; }
  }
  function snapshotBlob(st, W, H, type) {
    const c = document.createElement("canvas"); c.width = W; c.height = H; st.renderer.render(st.scene, st.camera); composite(st, c.getContext("2d"), W, H);
    return new Promise(res => c.toBlob(b => res(b), type || "image/png"));
  }
  function recMime() { const M = window.MediaRecorder; if (!M) return null; return ["video/mp4;codecs=avc1.42E01E", "video/mp4", "video/webm;codecs=vp9", "video/webm"].find(t => { try { return M.isTypeSupported(t); } catch (e) { return false; } }) || null; }
  function recStart(st) {
    const mime = recMime(); if (!mime || !HTMLCanvasElement.prototype.captureStream) { st.say("Video recording is not supported in this browser. Save image still works."); return; }
    const c = document.createElement("canvas"); c.width = 1600; c.height = 900; const ctx = c.getContext("2d");
    const rec = new MediaRecorder(c.captureStream(30), { mimeType: mime, videoBitsPerSecond: 6e6 }), chunks = [];
    rec.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
    rec.onstop = () => { const b = new Blob(chunks, { type: mime.split(";")[0] }); const ext = mime.startsWith("video/mp4") ? "mp4" : "webm"; st.save(`Heat Recovery ${st.data.id} plant tour.${ext}`, b); st.recState = null; st.ui.querySelectorAll("[data-p3rec]").forEach(x => x.disabled = false); };
    st.recState = { c, ctx, rec }; rec.start(500); st.ui.querySelectorAll("[data-p3rec]").forEach(x => x.disabled = true);
    tourStart(st, true);
  }
  function recStop(st) { if (st.recState && st.recState.rec.state !== "inactive") setTimeout(() => st.recState && st.recState.rec.stop(), 600); }

  /* ---------- piping take-off ---------- */
  const NPS = [[2, 0.0525], [3, 0.0779], [4, 0.1023], [6, 0.1541], [8, 0.2027], [10, 0.2545], [12, 0.3033], [14, 0.3333], [16, 0.381], [18, 0.4286], [20, 0.4778]];
  function takeoff(st) {
    if (!st.pipes) return null;
    const D = st.data, groups = {};
    st.pipes.forEach(p => { const mt = p.userData.meta || {}; if (!mt.isNew && !mt.fired) return; const k = mt.svc; const g = groups[k] || (groups[k] = { svc: k, lines: 0, len: 0, elbows: 0 }); g.lines++; g.len += p.userData.len; g.elbows += p.userData.corners; });
    const rows = Object.values(groups).sort((a, b) => b.len - a.len), out = { rows, notes: [] };
    const oil = groups["Hot oil"];
    if (oil && D.loop && D.loop.m3h > 0) {
      const Q = D.loop.m3h / 3600, pick = NPS.find(([, id]) => Q / (Math.PI * id * id / 4) <= 2.5) || NPS[NPS.length - 1], id = pick[1], v = Q / (Math.PI * id * id / 4);
      const nu = 1.5e-6, rho = D.loop.rho || 900, Re = v * id / nu, eps = 4.5e-5, f = 0.25 / Math.pow(Math.log10(eps / (3.7 * id) + 5.74 / Math.pow(Re, 0.9)), 2);
      const Leq = oil.len + oil.elbows * 30 * id, dp = f * Leq / id * rho * v * v / 2 / 1000;
      oil.nps = pick[0]; oil.v = v; oil.dp = dp; oil.inchM = pick[0] * oil.len;
      const allow = D.loop.dp || 250, kw = Q * dp / (D.loop.eff || 0.7);
      out.oil = { nps: pick[0], v, Re, f, Leq, dp, allow, kwPipe: kw, kwModel: D.loop.pumpKw, inchM: oil.inchM, allowance: D.loop.allowance };
      out.notes.push(`Hot-oil loop: ${Math.round(oil.len)} m of ${pick[0]}-inch pipe (${v.toFixed(1)} m/s), ${oil.elbows} bends. Friction loss ${dp.toFixed(0)} kPa of the ${allow} kPa the pump is rated for; the rest covers the WHRU coil, the reboiler, the control valve and a margin.`);
      out.notes.push(`Piping quantity for the estimator: ${Math.round(oil.inchM)} inch-metres of insulated hot-oil line. The model's 25 % loop allowance is $${(D.loop.allowance / 1e3).toFixed(0)}k and also covers the expansion tank and instruments.`);
      out.notes.push("Assumptions: Schedule 40 pipe, 0.045 mm roughness, oil viscosity 1.5 mm²/s near 150 °C, each bend counted as 30 pipe diameters. Lengths come from the representative 3-D layout.");
    }
    return out;
  }
  function takeoffHtml(t) {
    if (!t || !t.rows.length) return `<p class="p3-empty">This option adds no new piping. Open S2 to see the hot-oil loop take-off.</p>`;
    return `<table><thead><tr><th>Service</th><th>Lines</th><th>Length, m</th><th>Bends</th><th>Size</th></tr></thead><tbody>${t.rows.map(r => `<tr><td>${esc(r.svc)}</td><td>${r.lines}</td><td>${Math.round(r.len)}</td><td>${r.elbows}</td><td>${r.nps ? r.nps + " in" : "–"}</td></tr>`).join("")}</tbody></table>${t.notes.map(n => `<p>${esc(n)}</p>`).join("")}`;
  }

  /* ---------- turbine-trip playback ---------- */
  function fmtT(t) { return t <= 0 ? "normal running" : t < 60 ? `${Math.round(t)} s after the trip` : `${Math.floor(t / 60)} min ${String(Math.round(t % 60)).padStart(2, "0")} s after the trip`; }
  function tripAt(tr, t) {
    const S_ = tr.series; if (!S_ || !S_.length) return null;
    if (t <= 0) return Object.assign({}, S_[0], { t: 0, pct: 1, qBackup: tr.firedQ || 0, qLoop: tr.loopQ, T: S_[0].T, Qdem: tr.Qdem, loopQ: tr.loopQ });
    const i = Math.min(S_.length - 2, Math.floor(t / 10)), a = S_[i], b = S_[i + 1], f = Math.min(1, (t - a.t) / Math.max(1, b.t - a.t)), L = (x, y) => x + (y - x) * f;
    return { t, pct: L(a.pct, b.pct), T: L(a.T, b.T), qLoop: L(a.qLoop, b.qLoop), qBackup: L(a.qBackup, b.qBackup), Qdem: tr.Qdem, loopQ: tr.loopQ };
  }
  function tripStart(st) {
    const T_ = st.data.trip; if (!T_) { st.say(st.data.mode === "design" ? "Trip playback runs on the S2 option. Switch the 3D view to the option to use it." : "Trip playback applies to S2, the option with the hot-oil loop."); return; }
    if (st.tour) tourEnd(st); if (st.opts.op) opToggle(st, false); if (st.opts.why) whyToggle(st, false);
    st.trip = { on: true, mode: st.trip && st.trip.mode || "pilot", t: -20, playing: true, last: performance.now() };
    st.tripBar.hidden = false; mark(st, "[data-p3trip]", true); st.opts.tempWas = st.opts.temp; st.opts.temp = true; syncBtns(st); tripUI(st); view(st, "iso");
  }
  function tripStop(st) {
    if (!st.trip || !st.trip.on) return; st.trip.on = false; st.tripBar.hidden = true; mark(st, "[data-p3trip]", false);
    st.opts.temp = !!st.opts.tempWas; syncBtns(st); tripApply(st, null); recolor(st);
  }
  function tripUI(st) {
    const tr = st.trip, T_ = st.data.trip, m = T_[tr.mode];
    st.tripBar.innerHTML = `<div class="p3-trip-r"><b>Turbine trip playback</b><select aria-label="Backup burner mode">${Object.keys(T_).map(k => `<option value="${k}"${k === tr.mode ? " selected" : ""}>${esc(T_[k].label)}</option>`).join("")}</select><button type="button" data-tr="play">${tr.playing ? "Pause" : "Play"}</button><button type="button" data-tr="restart">Restart</button><button type="button" data-tr="close" aria-label="Close trip playback">×</button></div>
      <input type="range" min="-20" max="1800" step="1" value="${Math.round(tr.t)}" aria-label="Time after the trip"><div class="p3-trip-v"><span data-v="time"></span><span data-v="pct"></span><span data-v="oil"></span><span data-v="bk"></span></div><p class="p3-trip-n">${esc(m.note)}. Minimum duty ${Math.round(m.minPct * 100)} %, ${m.underM3.toFixed(1)} m³ of amine under-stripped.</p>`;
    const q = s_ => st.tripBar.querySelector(s_);
    q("select").onchange = e => { tr.mode = e.target.value; tr.t = -20; tr.playing = true; tripUI(st); };
    q('[data-tr="play"]').onclick = e => { tr.playing = !tr.playing; tr.last = performance.now(); e.target.textContent = tr.playing ? "Pause" : "Play"; if (tr.playing && tr.t >= 1800) tr.t = -20; };
    q('[data-tr="restart"]').onclick = () => { tr.t = -20; tr.playing = true; tr.last = performance.now(); q('[data-tr="play"]').textContent = "Pause"; };
    q('[data-tr="close"]').onclick = () => tripStop(st);
    const rg = q("input"); rg.oninput = () => { tr.t = +rg.value; tr.playing = false; q('[data-tr="play"]').textContent = "Play"; };
    st.tripRange = rg;
  }
  function tripApply(st, n) {
    const setTag = (key, txt) => { const l = st.labels.find(x => x.data && x.data.key === key); if (!l) return; if (!l.base) l.base = l.el.textContent; const want = txt == null ? l.base : txt; if (l.el.textContent !== want) { l.el.textContent = want; l.w = 0; } };
    if (!n) { ["k1", "k2", "reb", "hoh", "whru"].forEach(k => setTag(k, null)); if (st.heaterGlow) st.heaterGlow.material = st.heaterGlowMat || st.heaterGlow.material; return; }
    const tripped = n.t > 0;
    setTag("k1", tripped ? "Inlet compressor, tripped" : null); setTag("k2", tripped ? "Sales compressor, tripped" : null);
    setTag("reb", `Amine reboiler, ${Math.round(n.pct * 100)} % of duty`); setTag("whru", tripped ? "WHRU, no exhaust" : null);
    setTag("hoh", `Fired heater, backup ${Math.round(n.qBackup / Math.max(n.Qdem, 1) * 100)} %`);
    if (st.heaterGlow) { if (!st.heaterGlowMat) st.heaterGlowMat = st.heaterGlow.material; st.heaterGlow.material = mat(0xff7a2f, { e: 0xff5a1f, ei: Math.round((0.15 + 2.2 * n.qBackup / Math.max(n.Qdem, 1)) * 20) / 20 }); }
  }
  function tripTick(st, now) {
    const tr = st.trip; if (!tr || !tr.on) return;
    if (tr.playing) { tr.t = Math.min(1800, tr.t + (now - tr.last) / 1000 * (tr.t < 0 ? 4 : 60)); if (tr.t >= 1800) { tr.playing = false; const b = st.tripBar.querySelector('[data-tr="play"]'); if (b) b.textContent = "Play"; } }
    tr.last = now;
    const m = st.data.trip[tr.mode]; tr.label = m.label; tr.now = tripAt(m, tr.t);
    if (st.tripRange && document.activeElement !== st.tripRange) st.tripRange.value = Math.round(tr.t);
    const v = k => st.tripBar.querySelector(`[data-v="${k}"]`), n = tr.now;
    if (n) { v("time").textContent = tr.t < 0 ? "Normal running" : fmtT(tr.t); v("pct").textContent = `Reboiler duty ${Math.round(n.pct * 100)} %`; v("oil").textContent = `Oil ${Math.round(n.T)} °C`; v("bk").textContent = `Backup firing ${Math.round(n.qBackup / Math.max(n.Qdem, 1) * 100)} %`;
      v("pct").className = n.pct < 0.95 ? "bad" : ""; }
    tripApply(st, n); recolor(st);
  }
  function syncBtns(st) { st.ui.querySelectorAll("[data-p3opt]").forEach(b => b.setAttribute("aria-pressed", String(!!st.opts[b.dataset.p3opt]))); }

  /* ---------- selection and info ---------- */
  function select(st, data) {
    if (st.selObj) { st.selObj.traverse(o => { if (o.isMesh && o.userData.orig) { o.material = o.userData.orig; delete o.userData.orig; } }); st.selObj = null; }
    st.selData = data; st.labels.forEach(l => l.el.classList.toggle("on", l.data === data));
    if (!data) { st.info.hidden = true; return; }
    if (data.obj) { st.selObj = data.obj; data.obj.traverse(o => { if (o.isMesh) { o.userData.orig = o.material; o.material = mat(COL.sel, { e: COL.sel, ei: 0.35 }); } }); }
    st.info.hidden = false;
    const midBuild = st.build && st.data.build && st.build.k <= st.data.build.n, designNote = st.opts.op && data.key && /^(ex:|loop:|reb$|hoh$|inh$)/.test(data.key);
    st.info.innerHTML = `<button type="button" class="p3-x" aria-label="Close">×</button><b>${esc(data.name)}</b><p>${esc(data.what)}</p>${midBuild ? `<p class="q">Readings appear when the build is complete.</p>` : `${designNote ? `<p class="q">Design values. The blue tag shows the case set in Operating range.</p>` : ""}${data.rows.length ? `<table>${data.rows.map(r => `<tr><td>${esc(r[0])}</td><td>${esc(r[1])}</td></tr>`).join("")}</table>` : ""}`}`;
    st.info.querySelector(".p3-x").onclick = () => select(st, null);
  }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

  /* ---------- camera presets ---------- */
  // pull the camera back on tall, narrow canvases (phones) so the whole plot fits across
  function fit(st) { const w = st.host.clientWidth || 800, h = st.host.clientHeight || 520; return Math.max(1, Math.min(3.2, 1.6 / (w / h))); }
  const VIEWS = { why: [[30, 80, 125], [17, 8, 2]], site: [[20, 250, 290], [0, 0, -4]], iso: [[38, 68, 108], [0, 3, 4]], plan: [[0, 168, 24], [0, 0, 4]], front: [[0, 14, 125], [0, 8, 0]], side: [[-135, 20, 2], [0, 8, 0]] };
  function view(st, k, dur) {
    const v = VIEWS[k] || VIEWS.iso, from = st.camera.position.clone(), to = V(...v[0]), t0 = st.controls.target.clone(), t1 = V(...v[1]);
    to.sub(t1).multiplyScalar(fit(st)).add(t1);
    const start = performance.now(); dur = dur || 650;
    st.tween = now => { const f = Math.min(1, (now - start) / dur), e = f < 0.5 ? 2 * f * f : 1 - Math.pow(-2 * f + 2, 2) / 2; st.camera.position.lerpVectors(from, to, e); st.controls.target.lerpVectors(t0, t1, e); if (f >= 1) st.tween = null; };
  }

  /* ---------- lifecycle ---------- */
  function init(host, ui) {
    const st = { host, ui, labels: [], pick: [], spin: [], flows: [], pipes: [], eq: {}, opts: { labels: true, flow: true, highlight: true, temp: false, op: false }, op: { f: 1, season: "winter", clean: false }, fx: [], visible: true, say: () => {}, save: () => {} };
    const w = host.clientWidth || 800, h = host.clientHeight || 520, rich = w > 900 && !matchMedia("(pointer:coarse)").matches;
    const r = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    r.setPixelRatio(Math.min(window.devicePixelRatio || 1, rich ? 2 : 1.5)); r.setSize(w, h);
    r.outputEncoding = T.sRGBEncoding; r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 0.92;
    r.shadowMap.enabled = rich; r.shadowMap.type = T.PCFSoftShadowMap;
    host.appendChild(r.domElement); r.domElement.className = "p3-canvas";
    const scene = new T.Scene(); scene.background = new T.Color(0xdfe5ea); scene.fog = new T.Fog(0xdfe5ea, 480, 980);
    const cam = new T.PerspectiveCamera(38, w / h, 0.5, 1200);
    scene.add(new T.HemisphereLight(0xffffff, 0x8a8d90, 0.95));
    const sun = new T.DirectionalLight(0xffffff, 1.05); sun.position.set(-60, 110, 70); sun.castShadow = rich;
    Object.assign(sun.shadow.camera, { left: -110, right: 110, top: 80, bottom: -80, near: 10, far: 320 }); sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; scene.add(sun);
    const ctl = new T.OrbitControls(cam, r.domElement); ctl.enableDamping = true; ctl.dampingFactor = 0.08; ctl.maxPolarAngle = Math.PI * 0.495; ctl.minDistance = 12; ctl.maxDistance = 560; ctl.screenSpacePanning = true;
    const labelBox = document.createElement("div"); labelBox.className = "p3-labels"; host.appendChild(labelBox);
    const infoEl = document.createElement("div"); infoEl.className = "p3-info"; infoEl.hidden = true; host.appendChild(infoEl);
    const mk = (cls) => { const d = document.createElement("div"); d.className = cls; d.hidden = true; host.appendChild(d); return d; };
    const cap = mk("p3-cap"), legend = mk("p3-legend"), take = mk("p3-take"), tripBar = mk("p3-trip"), whyEl = mk("p3-why"), opEl = mk("p3-why p3-op");
    legend.innerHTML = `<span>Line temperature</span><i></i><span><b>15</b><b>130</b><b>480 °C</b></span>`;
    Object.assign(st, { renderer: r, scene, camera: cam, controls: ctl, labelBox, info: infoEl, cap, legend, take, tripBar, whyEl, opEl });
    ctl.addEventListener("start", () => { if (st.tour && !st.tour.rec) { st.tour.playing = false; const b = cap.querySelector('[data-t="pause"]'); if (b) b.textContent = "Play"; } });
    cam.position.set(...VIEWS.iso[0]); ctl.target.set(...VIEWS.iso[1]); cam.position.sub(ctl.target).multiplyScalar(fit(st)).add(ctl.target);
    // picking
    const ray = new T.Raycaster(), ndc = new T.Vector2(); let down = null;
    r.domElement.addEventListener("pointerdown", e => { down = [e.clientX, e.clientY]; });
    r.domElement.addEventListener("pointerup", e => {
      if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
      const b = r.domElement.getBoundingClientRect(); ndc.set((e.clientX - b.left) / b.width * 2 - 1, -(e.clientY - b.top) / b.height * 2 + 1);
      ray.setFromCamera(ndc, cam); const shown = o => { for (let q = o; q; q = q.parent) if (!q.visible) return false; return true; }; const hit = ray.intersectObjects(st.pick, false).find(h => shown(h.object));
      select(st, hit ? hit.object.userData.eq : null);
    });
    const ro = new ResizeObserver(() => resize(st)); ro.observe(host); st.ro = ro;
    const tmp = new T.Vector3();
    const loop = now => {
      st.raf = requestAnimationFrame(loop);
      if (!st.visible || document.hidden) return;
      if (st.tween) st.tween(now);
      ctl.update();
      const t = now / 1000;
      st.spin.forEach((f, i) => { f.rotation.y = t * 3.2 + i; });
      tripTick(st, now); (st.ovAnim || []).forEach(f => f(t)); if (st.fx.length) st.fx = st.fx.filter(f => f(now) !== false); opTick(st, now);
      if (st.tour && st.tour.playing && now > st.tour.next) tourGo(st, st.tour.i + 1);
      const dtf = st.lastT ? Math.min(0.1, t - st.lastT) : 0; st.lastT = t;
      st.flows.forEach(p => { const a = p.userData.anim; if (!a) return; const mt = p.userData.meta || {}, n = st.trip && st.trip.on ? st.trip.now : null;
        const sp = n && n.t > 0 ? (mt.exhaust ? 0 : mt.loop ? n.qLoop / Math.max(n.loopQ, 1) : mt.fired ? 1 + 2 * n.qBackup / Math.max(n.Qdem, 1) : 1) : 1;
        a.ph = (a.ph || 0) + dtf * 5 * sp * (st.opts.op && st.data && st.data.ops ? st.op.f : 1);
        a.dots.forEach((d, i) => { d.visible = st.opts.flow && sp > 0.02 && p.visible && !(st.opts.op && p.userData.idle); if (!d.visible) return; let s = ((a.ph + i * a.L / a.dots.length) % a.L); for (const [p0, p1, s0, l] of a.segs) { if (s <= s0 + l) { d.position.lerpVectors(p0, p1, (s - s0) / l); break; } } }); });
      r.render(scene, cam);
      const W = r.domElement.clientWidth, H = r.domElement.clientHeight, placed = [];
      st.labels.forEach(l => { tmp.copy(l.p).project(cam); l.on = st.opts.labels && !(l.data && (l.data.hidden || l.data.opHide)) && !(l.mw && st.build && st.build.k <= (st.data.build ? st.data.build.n : 0)) && tmp.z < 1 && Math.abs(tmp.x) < 1.02 && Math.abs(tmp.y) < 1.02; l.sx = (tmp.x + 1) / 2 * W; l.sy = (1 - tmp.y) / 2 * H; });
      st.labels.slice().sort((a, b) => (b.data === st.selData) - (a.data === st.selData) || b.pri - a.pri).forEach(l => {
        if (l.on && !l.w) { l.el.style.display = ""; l.w = l.el.offsetWidth; l.h = l.el.offsetHeight; }
        let ok = l.on;
        if (ok) { const x0 = l.sx - l.w / 2 - 3, x1 = l.sx + l.w / 2 + 3, y0 = l.sy - l.h - 3, y1 = l.sy + 3; ok = !placed.some(q => x0 < q[2] && x1 > q[0] && y0 < q[3] && y1 > q[1]); if (ok) placed.push([x0, y0, x1, y1]); }
        l.el.style.display = ok ? "" : "none";
        if (ok) l.el.style.transform = `translate(${(l.sx - l.w / 2).toFixed(1)}px,${(l.sy - l.h).toFixed(1)}px)`;
      });
      if (st.recState) composite(st, st.recState.ctx, st.recState.c.width, st.recState.c.height);
    };
    st.raf = requestAnimationFrame(loop);
    // toolbar
    ui.querySelectorAll("[data-p3view]").forEach(b => b.onclick = () => view(st, b.dataset.p3view));
    ui.querySelectorAll("[data-p3opt]").forEach(b => { const k = b.dataset.p3opt; b.setAttribute("aria-pressed", String(st.opts[k])); b.onclick = () => { st.opts[k] = !st.opts[k]; b.setAttribute("aria-pressed", String(st.opts[k])); if (k === "highlight") rebuild(st); if (k === "temp") recolor(st); }; });
    const on = (sel, fn) => ui.querySelectorAll(sel).forEach(b => b.onclick = fn);
    on("[data-p3tour]", () => st.tour ? tourEnd(st) : tourStart(st, false));
    on("[data-p3why]", () => whyToggle(st, !st.opts.why));
    on("[data-p3op]", () => opToggle(st, !st.opts.op));
    on("[data-p3build]", () => st.tour && st.tour.kind === "build" ? tourEnd(st) : buildStart(st));
    ui.querySelectorAll(".p3-more").forEach(m_ => {
      const mn = m_.querySelector(".p3-menu"), place_ = () => { const b_ = m_.querySelector("summary").getBoundingClientRect(), w_ = mn.offsetWidth || 200, h_ = mn.offsetHeight || 220, vw = window.innerWidth, vh = window.innerHeight;
        mn.style.left = Math.max(8, Math.min(vw - w_ - 8, b_.right - w_)) + "px"; mn.style.top = (b_.bottom + 4 + h_ > vh - 8 ? Math.max(8, b_.top - h_ - 4) : b_.bottom + 4) + "px"; };
      m_.addEventListener("toggle", () => { if (m_.open) place_(); });
      m_.addEventListener("click", e => { if (e.target.closest(".p3-menu button")) m_.removeAttribute("open"); });
      document.addEventListener("pointerdown", e => { if (m_.open && !m_.contains(e.target)) m_.removeAttribute("open"); });
      window.addEventListener("scroll", () => { if (m_.open) m_.removeAttribute("open"); }, true);
      window.addEventListener("resize", () => { if (m_.open) place_(); }); });
    on("[data-p3trip]", () => st.trip && st.trip.on ? tripStop(st) : tripStart(st));
    on("[data-p3take]", () => { st.take.hidden = !st.take.hidden; mark(st, "[data-p3take]", !st.take.hidden); if (!st.take.hidden) { st.take.innerHTML = `<button type="button" class="p3-x" aria-label="Close">×</button><b>${st.data && st.data.mode === "design" ? "Piping take-off, your design" : "Piping take-off, new lines"}</b>${takeoffHtml(takeoff(st))}`; st.take.querySelector(".p3-x").onclick = () => { st.take.hidden = true; mark(st, "[data-p3take]", false); }; } });
    on("[data-p3img]", () => snapshotBlob(st, 1920, 1080).then(b => b && st.save(`Heat Recovery ${st.data.id} 3D view.png`, b)));
    on("[data-p3rec]", () => { if (!st.recState) recStart(st); });
    if (!window.__p3keys) { window.__p3keys = true; document.addEventListener("keydown", e => {
      const s_ = S; if (!s_ || !s_.visible || !s_.root || e.ctrlKey || e.metaKey || e.altKey || /input|select|textarea/i.test((e.target && e.target.tagName) || "") || document.querySelector("dialog[open]")) return;
      const k = e.key.toLowerCase(), vw = { "0": "site", "1": "iso", "2": "plan", "3": "front", "4": "side" }[k];
      if (vw) { view(s_, vw); e.preventDefault(); }
      else if (k === "t") { s_.ui.querySelector('[data-p3opt="temp"]').click(); e.preventDefault(); }
      else if (k === "escape") { if (s_.tour) tourEnd(s_); else if (s_.opts.op) opToggle(s_, false); else if (s_.trip && s_.trip.on) tripStop(s_); else if (!s_.take.hidden) s_.take.querySelector(".p3-x").click(); else select(s_, null); }
      else if (s_.tour && (k === "arrowright" || k === "arrowleft")) { tourGo(s_, s_.tour.i + (k === "arrowright" ? 1 : -1)); e.preventDefault(); }
    }); }
    const fs = ui.querySelector("[data-p3full]"); if (fs) fs.onclick = () => { const el = host.closest(".p3-shell") || host; if (document.fullscreenElement) document.exitFullscreen(); else if (el.requestFullscreen) el.requestFullscreen().catch(() => {}); };
    return st;
  }
  function resize(st) { const w = st.host.clientWidth, h = st.host.clientHeight; if (!w || !h) return; st.renderer.setSize(w, h); st.camera.aspect = w / h; st.camera.updateProjectionMatrix(); }
  function clear(st) {
    if (!st.root) return;
    st.scene.remove(st.root);
    st.root.traverse(o => { if (o.geometry) o.geometry.dispose(); });
    st.root = null; st.selObj = null; st.ghosted = false; st.info.hidden = true;
  }
  function rebuild(st) {
    if (!st.data) return;
    if (st.tour && !st.tour.rec && !st.keepTour) tourEnd(st);
    if (st.trip && st.trip.on && !st.data.trip) tripStop(st);
    clear(st); build(st, st.data); st.heaterGlowMat = null; recolor(st);
    const key = (st.data.mode || "option") + ":" + st.data.id; if (st.lastKey && st.lastKey !== key && !st.keepView) view(st, "iso", 500); st.lastKey = key;
    if (!st.take.hidden) st.take.innerHTML = `<button type="button" class="p3-x" aria-label="Close">×</button><b>${st.data && st.data.mode === "design" ? "Piping take-off, your design" : "Piping take-off, new lines"}</b>${takeoffHtml(takeoff(st))}`, st.take.querySelector(".p3-x").onclick = () => { st.take.hidden = true; };
  }

  window.Plant3D = {
    available() { return webgl(); },
    lib() { return webgl() && load() ? T : null; },   // the 3-D library, for the piping model and the equipment view
    show(host, ui, data) {
      if (!webgl()) return "This device cannot show 3-D graphics (WebGL is off).";
      if (!load()) return "The 3-D engine did not load.";
      if (!S || S.host !== host) { S = init(host, ui); if (this._hooks) Object.assign(S, this._hooks); }
      S.visible = true; S.data = data;
      if (S.opts.why) { if (data.why) { S.whyRef = data; S.whyWhich = "opt"; } else { S.opts.why = false; S.whyRef = null; mark(S, "[data-p3why]", false); } }
      if (S.opts.op && !data.ops) { S.opts.op = false; mark(S, "[data-p3op]", false); }
      if (S.build && !data.build) S.build = null;
      rebuild(S); resize(S); whyPanel(S); opPanel(S);
      return "";
    },
    update(data) { if (!S) return; S.data = data; if (S.opts.why && data.why) { S.whyRef = data; S.whyWhich = "opt"; } if (S.opts.op && !data.ops) { S.opts.op = false; mark(S, "[data-p3op]", false); } if (S.visible) { rebuild(S); whyPanel(S); opPanel(S); } },
    hide() { if (S) S.visible = false; },
    snapshot(id) { if (!S || !S.root || (id && S.data.id !== id)) return null; const c = document.createElement("canvas"); c.width = 1600; c.height = 900; S.renderer.render(S.scene, S.camera); composite(S, c.getContext("2d"), 1600, 900); return c.toDataURL("image/jpeg", 0.88); },
    takeoff(id) { return S && S.root && (!id || S.data.id === id) ? takeoff(S) : null; },
    hooks(h) { if (S) Object.assign(S, h); else this._hooks = h; },
  };
})();
