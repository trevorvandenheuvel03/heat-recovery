/* ---------------- 3D model: the piping model of the CAD package, and the inside of each exchanger built from its mechanical design ---------------- */
const MESH = "%PLANT_MESH%";
let T3 = null, V = null, meshJson = null;
const dpr = () => Math.min(2, window.devicePixelRatio || 1);

/* ---- shared viewer: one canvas, two scenes, drawn only when something changes ---- */
function viewer() {
  if (V) return V; T3 = Plant3D.lib(); if (!T3) return null;
  const host = $("cv-w"), r = new T3.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }); r.localClippingEnabled = true; r.setPixelRatio(dpr()); host.prepend(r.domElement);
  const lay = document.createElement("div"); lay.className = "cv-l"; host.appendChild(lay);
  const mk = () => { const s = new T3.Scene(), h = new T3.HemisphereLight(0xffffff, 0x9aa3ab, .78), d = new T3.DirectionalLight(0xffffff, .62), f = new T3.DirectionalLight(0xffffff, .22); d.position.set(-30, 60, 40); f.position.set(40, 20, -50); s.add(h, d, f); return s; };
  V = { r, host, lay, dirty: true, scenes: { cad: mk(), hx: mk() }, cam: {}, mode: "cad", plane: new T3.Plane(new T3.Vector3(0, -1, 0), 0), sec: { ax: "", at: .5, flip: false }, meas: null, tags: [], ray: new T3.Raycaster() };
  ["cad", "hx"].forEach(k => { const p = new T3.PerspectiveCamera(38, 1, .05, 900), o = new T3.OrthographicCamera(-1, 1, 1, -1, -400, 900), c = new T3.OrbitControls(p, r.domElement); c.enableDamping = false; c.enabled = false; c.screenSpacePanning = true; c.addEventListener("change", () => { V.dirty = true; }); V.cam[k] = { p, o, c, on: p }; });
  V.cam.cad.c.maxDistance = 320; V.cam.hx.c.maxDistance = 60;
  const near = c => { if (c.on !== c.p) return; const n = Math.max(.05, c.p.position.distanceTo(c.c.target) * .012); if (Math.abs(n / c.p.near - 1) > .15) { c.p.near = n; c.p.updateProjectionMatrix(); } };
  const loop = () => { requestAnimationFrame(loop); if (!V.dirty || !vis("model") || ui.mview === "live") return; V.dirty = false; const c = V.cam[V.mode].on; if (V.anim) stepAnim(); if (V.mode === "cad" && C3 && CADSTATE.edges) fadeEdges(); near(V.cam[V.mode]); CUT.value = V.mode === "hx" || V.sec.ax ? 1 : 0; r.render(V.scenes[V.mode], c); placeTags(); triad(); };
  loop(); new ResizeObserver(() => sizeView()).observe(host); bindPick(); return V;
}
function sizeView() {
  if (!V) return; const w = V.host.clientWidth, h = V.host.clientHeight; if (!w || !h) return; V.r.setSize(w, h, false);
  Object.values(V.cam).forEach(c => { c.p.aspect = w / h; c.p.updateProjectionMatrix(); const s = (c.o.top - c.o.bottom) / 2 || 10; c.o.top = s; c.o.bottom = -s; c.o.left = -s * w / h; c.o.right = s * w / h; c.o.updateProjectionMatrix(); }); V.dirty = true;
}
function useCam(mode, ortho) {
  const c = V.cam[mode], to = ortho ? c.o : c.p; if (c.on === to) return; const from = c.on, t = c.c.target, dist = from.position.distanceTo(t), dir = from.position.clone().sub(t).normalize();
  if (ortho) { const s = dist * Math.tan(c.p.fov * Math.PI / 360), w = V.host.clientWidth / Math.max(1, V.host.clientHeight); Object.assign(c.o, { top: s, bottom: -s, left: -s * w, right: s * w, zoom: 1 }); c.o.position.copy(t).addScaledVector(dir, 200); c.o.up.copy(from.up); c.o.updateProjectionMatrix(); }
  else { const s = (c.o.top - c.o.bottom) / 2 / c.o.zoom; c.p.position.copy(t).addScaledVector(dir, s / Math.tan(c.p.fov * Math.PI / 360)); }
  c.on = to; c.c.object = to; to.lookAt(t); c.c.update(); V.dirty = true;
}
// Moves the camera so that the parts fill the view, looking along dir. what: a box, or a list of boxes.
function frame(mode, what, dir, fill = 1.08, instant) {
  const c = V.cam[mode], cam = c.on, d = dir ? dir.clone().normalize() : cam.position.clone().sub(c.c.target).normalize(), asp = V.asp || V.host.clientWidth / Math.max(1, V.host.clientHeight), up = Math.abs(d.y) > .995 ? new T3.Vector3(0, 0, -1) : new T3.Vector3(0, 1, 0);
  const x = new T3.Vector3().crossVectors(up, d).normalize(), y = new T3.Vector3().crossVectors(d, x), pts = [], q = new T3.Vector3(); (Array.isArray(what) ? what : [what]).forEach(b => { for (let i = 0; i < 8; i++) { q.set(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z); pts.push([q.dot(x), q.dot(y), q.dot(d)]); } });
  const th = Math.tan(c.p.fov * Math.PI / 360) / fill, tw = th * asp, lim = k => [Math.min(...pts.map(p => p[k])), Math.max(...pts.map(p => p[k]))], [x0, x1] = lim(0), [y0, y1] = lim(1), [z0, z1] = lim(2), zc = (z0 + z1) / 2; let cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, D = 1;
  // centre and distance in turn: near corners need more room than far ones
  for (let k = 0; k < 8; k++) { let l = 1e9, r_ = -1e9, b = 1e9, t = -1e9; D = 0; pts.forEach(p => { D = Math.max(D, Math.abs(p[0] - cx) / tw + p[2] - zc, Math.abs(p[1] - cy) / th + p[2] - zc); }); pts.forEach(p => { const e = D - (p[2] - zc); l = Math.min(l, (p[0] - cx) / e); r_ = Math.max(r_, (p[0] - cx) / e); b = Math.min(b, (p[1] - cy) / e); t = Math.max(t, (p[1] - cy) / e); }); cx += (l + r_) / 2 * D * .9; cy += (b + t) / 2 * D * .9; }
  if (cam === c.o) { cx = (x0 + x1) / 2; cy = (y0 + y1) / 2; } const ctr = new T3.Vector3().addScaledVector(x, cx).addScaledVector(y, cy).addScaledVector(d, zc), half = Math.max((y1 - y0) / 2, (x1 - x0) / 2 / asp) * fill;
  const pos = ctr.clone().addScaledVector(d, cam === c.o ? 200 : D); if (cam === c.o) { c.o.top = half; c.o.bottom = -half; c.o.left = -half * asp; c.o.right = half * asp; c.o.zoom = 1; c.o.updateProjectionMatrix(); }
  cam.up.copy(up); if (instant || cam === c.o || matchMedia("(prefers-reduced-motion:reduce)").matches) { V.anim = null; cam.position.copy(pos); c.c.target.copy(ctr); cam.lookAt(ctr); c.c.update(); } else V.anim = { mode, t0: performance.now(), p0: cam.position.clone(), p1: pos, a0: c.c.target.clone(), a1: ctr }; V.dirty = true;
}
function stepAnim() { const a = V.anim, c = V.cam[a.mode], k = Math.min(1, (performance.now() - a.t0) / 420), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; c.on.position.lerpVectors(a.p0, a.p1, e); c.c.target.lerpVectors(a.a0, a.a1, e); c.on.lookAt(c.c.target); if (k >= 1) { V.anim = null; c.c.update(); } V.dirty = true; }
function placeTags() {
  const w = V.host.clientWidth, h = V.host.clientHeight, c = V.cam[V.mode].on, used = [], v = new T3.Vector3(); let lead = "";
  V.tags.forEach(t => {
    v.copy(t.p).project(c); let ok = !(V.sec.ax && V.mode === "cad" && t.c !== "me" && V.plane.distanceToPoint(t.p) < -.3) && v.z > -1 && v.z < 1 && Math.abs(v.x) < 1.02 && Math.abs(v.y) < 1.02; const x = (v.x + 1) / 2 * w, y = (1 - v.y) / 2 * h; let q = null;
    if (ok) { const X = Math.max(4, Math.min(w - t.w - 4, x - t.w / 2)); for (const dy of t.keep ? [26] : [26, 44, 62, 80, -8]) { const Y = Math.max(3, y - dy), r = [X, Y, X + t.w, Y + 18]; if (t.keep || !used.some(u => r[0] < u[2] + 3 && r[2] > u[0] - 3 && r[1] < u[3] + 2 && r[3] > u[1] - 2)) { q = r; break; } } if (!q) ok = false; else used.push(q); }
    t.el.style.display = ok ? "" : "none"; if (ok) { t.el.style.transform = `translate(${q[0].toFixed(1)}px,${q[1].toFixed(1)}px)`; const ay = q[1] > y ? q[1] : q[3]; if (Math.abs(ay - y) > 3 && t.c !== "me") lead += `M${x.toFixed(1)} ${y.toFixed(1)}L${Math.max(q[0] + 4, Math.min(q[2] - 4, x)).toFixed(1)} ${ay.toFixed(1)}`; } });
  if (V.lead) V.lead.setAttribute("d", lead);
}
function setTags(list) { V.lay.innerHTML = '<svg style="position:absolute;inset:0;width:100%;height:100%"><path fill="none" stroke="#5a626b" stroke-width="1"/></svg>'; V.lead = V.lay.querySelector("path"); V.tags = list.map(t => { const e = document.createElement(t.o ? "button" : "div"); e.className = `cv-t ${t.c || ""}${t.o && sameObj(obj, parseObj(t.o)) ? " on" : ""}`; e.textContent = t.t; if (t.o) { e.type = "button"; e.dataset.obj = t.o; } V.lay.appendChild(e); return { ...t, el: e, w: e.offsetWidth || 40 }; }); V.tags.sort((a, b) => (b.keep ? 9 : 0) + (b.pr || 0) - (a.keep ? 9 : 0) - (a.pr || 0)); V.dirty = true; }
function triad() {
  let s = $("cv-ax"); if (!s) { V.host.insertAdjacentHTML("beforeend", '<svg class="cv-ax" id="cv-ax" viewBox="-34 -34 68 68" aria-hidden="true"></svg>'); s = $("cv-ax"); } s.style.display = V.mode === "cad" ? "" : "none"; if (V.mode !== "cad") return;
  const q = V.cam.cad.on.quaternion.clone().invert(); s.innerHTML = [["E", 1, 0, 0, "#c4331f"], ["N", 0, 0, -1, "#2c7a4b"], ["Up", 0, 1, 0, "#2a5caa"]].map(([l, x, y, z, c]) => { const v = new T3.Vector3(x, y, z).applyQuaternion(q); return [v.z, `<path d="M0 0L${(v.x * 22).toFixed(1)} ${(-v.y * 22).toFixed(1)}" stroke="${c}" stroke-width="2.4"/><text x="${(v.x * 29).toFixed(1)}" y="${(-v.y * 29 + 4).toFixed(1)}" text-anchor="middle" font-size="11" font-weight="600" style="fill:${c};stroke:#fff;stroke-width:3px">${l}</text>`]; }).sort((a, b) => a[0] - b[0]).map(x => x[1]).join("");
}

/* ---- the piping model: 191 parts packed by cad/system/web_mesh.py ---- */
let cadLoad = null, C3 = null;
const CADSTATE = { col: "part", old: "ghost", tags: true, lines: false, edges: null, hide: new Set(), only: null };
async function loadCad() {
  if (C3) return C3; if (cadLoad) return cadLoad;
  return cadLoad = (async () => {
    const z = await JSZip.loadAsync(b64ToBytes(MESH)), j = JSON.parse(await z.file("mesh.json").async("string")), bin = await z.file("mesh.bin").async("uint8array"); meshJson = j; const parts = [], root = new T3.Group();
    const stream = (at, n) => { const a = new Uint16Array(n); let run = 0; for (let i = 0; i < n; i++) { const u = bin[at + i] | bin[at + n + i] << 8; run = run + ((u >>> 1) ^ -(u & 1)) & 0xffff; a[i] = run; } return a; };
    for (const p of j.parts) {
      let at = p.at; const X = stream(at, p.nv); at += 2 * p.nv; const Y = stream(at, p.nv); at += 2 * p.nv; const Z = stream(at, p.nv); at += 2 * p.nv; const I = stream(at, 3 * p.nf), pos = new Float32Array(3 * p.nv);
      for (let i = 0; i < p.nv; i++) { pos[3 * i] = (p.o[0] + p.k * X[i]) / 1000; pos[3 * i + 1] = (p.o[2] + p.k * Z[i]) / 1000; pos[3 * i + 2] = -(p.o[1] + p.k * Y[i]) / 1000; }
      const g = new T3.BufferGeometry(); g.setAttribute("position", new T3.BufferAttribute(pos, 3)); g.setIndex(new T3.BufferAttribute(I, 1)); g.computeVertexNormals(); g.computeBoundingBox();
      const mt = new T3.MeshLambertMaterial({ color: "#" + p.c, side: T3.DoubleSide }); cutFace(mt); const me = new T3.Mesh(g, mt); me.userData = { i: parts.length }; root.add(me);
      parts.push({ n: p.n, g: p.g, t: p.t || (p.new ? "" : oldTag(p.n)), c: "#" + p.c, isNew: !!p.new, me, mt, box: g.boundingBox });
    }
    const grid = new T3.GridHelper(120, 24, 0xa9b1b8, 0xcdd3d8); grid.position.set(-25, -.02, 0); root.add(grid); V.scenes.cad.add(root); C3 = { parts, root, grid, lines: j.lines }; return C3;
  })();
}
const oldTag = n => { const a = /^(AC-0\d|E-0\d)/.exec(n); if (a) return a[1]; const p = PLANT.find(x => x.t.some(t => n.startsWith(t))); return p ? p.id : ""; };
// Behind a section the inside of a part shows as a solid, darker tone.
const CUT = { value: 0 };
function cutFace(mt) { mt.onBeforeCompile = s => { s.uniforms.uCut = CUT; s.fragmentShader = "uniform float uCut;\n" + s.fragmentShader.replace("#include <dithering_fragment>", "#include <dithering_fragment>\n if (!gl_FrontFacing && uCut > .5) gl_FragColor = vec4(diffuse * .42 + vec3(.05), gl_FragColor.a);"); }; }
function partObj(p) {
  const t = p.t; if (!t) return null; if (/^E-01[AB]$/.test(t)) return { k: "unit", id: "E-01" }; if (/^(WHRU|E-0\d|AC-0\d)$/.test(t)) return { k: "unit", id: t }; if (/^P-01[AB]$/.test(t)) return { k: "eq", id: "P-01A/B" };
  if (/^EX-10/.test(t)) return { k: "st", id: { "EX-101": 5, "EX-102": 6, "EX-103": 7 }[t] }; if (/^(HO|AM|NG)-/.test(t)) return { k: "line", id: t }; return PLANT.some(x => x.id === t) ? { k: "eq", id: t } : null;
}
const partsOf = o => { const g = objTags(o); return C3 && g.length ? C3.parts.filter(p => g.some(t => p.t === t || p.n.startsWith(t) || (o.k === "eq" && o.id === p.t))) : []; };
const CLASSCOL = { 150: "#6f8aa5", 600: "#c4331f" };
const svcOfLine = no => /^HO-10[128]/.test(no) ? "oil" : /^HO/.test(no) ? "ret" : /^AM/.test(no) ? "am" : /^NG/.test(no) ? "gas" : /^EX/.test(no) ? "exh" : "";
const LIGHT = { oil: "#cf6216", ret: "#8b4c20", am: "#2a5caa", gas: "#3a4046", exh: "#8e1f18" };
const ratioCol = f => f > 1.0001 ? "#c4331f" : f > .9 ? "#e8a200" : f > .6 ? "#8fb35a" : "#5b9a72";
function partColour(p, P) {
  const k = CADSTATE.col, L = P && /^(HO|AM|NG)-/.test(p.t) ? P.by[p.t] : null, L2 = m.S2.loop, grey = "#c3c9cf"; if (k === "part") return p.c;
  if (k === "new") return p.isNew ? /STEEL|CONCRETE/.test(p.g) ? "#e9d9a0" : "#f2bd1d" : "#c9ced3"; if (!p.isNew) return "#d5d9dd";
  if (k === "service") return LIGHT[svcOfLine(p.t)] || (p.g === "DUCT" || p.t === "WHRU" ? "#8e1f18" : grey);
  if (k === "temp") { if (L) return tempCol(L.T); if (!L2) return grey; const t = { "EX-101": L2.exhaustIn, "EX-102": L2.exhaustIn, "EX-103": L2.exhaustIn, "DM-01": L2.exhaustIn, "STACK-B": L2.exhaustIn, "STACK-M": L2.exhaustOut, WHRU: (L2.exhaustIn + L2.exhaustOut) / 2, "E-01A": 121, "E-01B": 121, "P-01A": L2.ret, "P-01B": L2.ret, "TK-01": 60, "E-03": 70 }[p.t]; return t ? tempCol(t) : grey; }
  if (k === "load") return L && L.m > 0 ? ratioCol(L.rv2 / L.limit) : grey; if (k === "class") return L ? CLASSCOL[L.cls] || grey : p.t === "E-03" ? CLASSCOL[600] : /^E-01/.test(p.t) ? CLASSCOL[150] : grey; return p.c;
}
function paintCad() {
  if (!C3) return; const P = pipe(), S = new Set(partsOf(obj)), st_ = CADSTATE, clip = V.sec.ax ? [V.plane] : [];
  C3.parts.forEach(p => {
    const on = S.has(p), old = !p.isNew, show = !st_.hide.has(p) && (!st_.only || st_.only.has(p)) && (!old || st_.old !== "off" || on); p.me.visible = show; if (p.ed) p.ed.visible = show && !!st_.edges && !(old && st_.old === "ghost" && !on);
    p.mt.color.set(on ? "#fed34c" : partColour(p, P)); p.mt.emissive.set(on ? "#4a3800" : "#000000"); const gh = old && st_.old === "ghost" && !on; p.mt.transparent = gh; p.mt.opacity = gh ? .32 : 1; p.mt.depthWrite = !gh; p.mt.clippingPlanes = clip; p.mt.needsUpdate = true; if (p.ed) p.ed.material.clippingPlanes = clip;
  });
  V.dirty = true;
}
function fadeEdges() { const c = V.cam.cad, k = c.on === c.o ? V.host.clientHeight / ((c.o.top - c.o.bottom) / c.o.zoom) : V.host.clientHeight / (2 * Math.tan(c.p.fov * Math.PI / 360) * Math.max(1, c.on.position.distanceTo(c.c.target))), a = Math.max(.05, Math.min(.5, (k - 7) / 60)); if (Math.abs(a - (fadeEdges.a || 0)) < .02) return; fadeEdges.a = a; C3.parts.forEach(p => { if (p.ed) p.ed.material.opacity = a; }); }
// Outlines are worked out in slices so the page stays responsive.
async function edgesCad() { for (const p of C3.parts) { if (p.ed || /rings|handrail|studs|frames|stubs|shoes|valves trim/.test(p.n)) continue; const e = new T3.LineSegments(new T3.EdgesGeometry(p.me.geometry, 36), new T3.LineBasicMaterial({ color: 0x20262c, transparent: true, opacity: fadeEdges.a || .1 })); p.ed = e; C3.root.add(e); if (performance.now() - (edgesCad.t || 0) > 30) { await new Promise(r => setTimeout(r, 0)); edgesCad.t = performance.now(); } } paintCad(); }
function setSection() {
  const s = V.sec, b = V.focus || CADBOX(); if (!s.ax) { paintCad(); return; } const ax = { x: "x", y: "z", z: "y" }[s.ax], n = new T3.Vector3(); let lo = b.min[ax], hi = b.max[ax]; if (s.ax === "y") { [lo, hi] = [-b.max.z, -b.min.z]; }
  const at = lo + (hi - lo) * s.at; s.val = at; n[ax] = s.ax === "y" ? (s.flip ? -1 : 1) : (s.flip ? 1 : -1); V.plane.normal.copy(n); V.plane.constant = s.flip ? -at : at; const o = $("cv-val"); if (o) o.textContent = secText(); paintCad();
}
const secText = () => V && V.sec.ax ? `${{ x: "E", y: "N", z: "EL" }[V.sec.ax]} ${fx(V.sec.val, 1)} m` : "";
// The half in front of the camera is the one taken away.
function secSide() { const c = V.cam.cad.on.position, q = (V.focus || CADBOX()).getCenter(new T3.Vector3()); V.sec.flip = { x: c.x < q.x, y: c.z > q.z, z: c.y < q.y }[V.sec.ax] || false; }
const CADBOX = () => { if (C3.bb) return C3.bb; const b = new T3.Box3(); C3.parts.forEach(p => { if (p.isNew) b.union(p.box); }); return C3.bb = b; };
const boxes = ps => ps.map(p => p.box), newBoxes = () => boxes(C3.parts.filter(p => p.isNew));
const boxOf = ps => { const b = new T3.Box3(); ps.forEach(p => b.union(p.box)); return b; };
const DIRS = { iso: [-.75, .62, 1], iso2: [.85, .6, .8], plan: [0, 1, 0], n: [0, .001, -1], s: [0, .001, 1], e: [1, .001, 0], w: [-1, .001, 0] };
const AREAS = { all: ["Whole system", null, "iso"], reb: ["Reboiler, pumps and tank", ["E-01A", "E-01B", "P-01A", "P-01B", "TK-01", "REG"], "iso2"], whru: ["Exhaust coil and stacks", ["WHRU", "DM-01", "STACK-M", "STACK-B", "EX-103"], "iso"], pre: ["Inlet gas preheater", ["E-03", "NG-105"], "iso"] };
function cadView(k) { useCam("cad", k !== "iso" && k !== "iso2"); const S = partsOf(obj); frame("cad", CADSTATE.only ? boxes([...CADSTATE.only]) : S.length && V.lastFit === objKey(obj) ? boxes(S) : newBoxes(), new T3.Vector3(...DIRS[k])); }
function cadArea(k) { const a = AREAS[k]; useCam("cad", false); V.focus = a[1] ? boxOf(C3.parts.filter(p => a[1].includes(p.t))) : null; if (V.sec.ax) setSection(); frame("cad", a[1] ? boxes(C3.parts.filter(p => a[1].includes(p.t))) : newBoxes(), new T3.Vector3(...DIRS[a[2]]), a[1] ? 1.2 : 1.14); V.lastFit = ""; }
function cadFit(o) { const p = partsOf(o); if (!p.length) return false; V.lastFit = objKey(o); const b = boxOf(p), s = b.getSize(new T3.Vector3()).length(); b.expandByScalar(Math.max(.4, s * .08)); V.focus = b.clone(); if (V.sec.ax) setSection(); frame("cad", b, null); return true; }
const SHORTT = { GTI: "Turbine", GTS: "Turbine", FIH: "Fired heater", FRB: "Fired reboiler", "STACK-B": "Bypass stack", "STACK-M": "Main stack", SEP: "Separator", CON: "Contactor", REG: "Regenerator" };
function cadTags() {
  if (!V || V.mode !== "cad" || !C3) return; const L = [], top = (ps, dy = .05) => { const b = boxOf(ps), c = b.getCenter(new T3.Vector3()); c.y = b.max.y + dy; return c; }, grp = {};
  if (CADSTATE.tags) { C3.parts.forEach(p => { if (p.me.visible && p.t && !/^(HO|AM|NG|EX)-/.test(p.t) && !/^DM-02/.test(p.t) && !/rings/.test(p.n) && (p.isNew || !isPhone() || sameObj(obj, partObj(p)))) (grp[p.t] = grp[p.t] || []).push(p); }); Object.entries(grp).forEach(([t, ps]) => { const o = partObj(ps[0]), n = PLANT.find(x => x.id === t), old = !ps[0].isNew; if (old && CADSTATE.old === "off") return; L.push({ t: SHORTT[t] || (n && !n.id.includes("-") ? n.name : t), p: top(ps), o: o ? objKey(o) : "", c: old ? "old" : "", pr: old ? 0 : 1 }); }); }
  const P = pipe(), mid = no => { const l = C3.lines[no]; if (!l || !l.pts.length) return null; let best = null, len = 0; for (let i = 1; i < l.pts.length; i++) { const a = l.pts[i - 1], b = l.pts[i], d = Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); if (d > len) { len = d; best = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2]; } } return best && new T3.Vector3(best[0] / 1000, best[2] / 1000 + .1, -best[1] / 1000); };
  Object.keys(C3.lines).forEach(no => { const on = obj && obj.k === "line" && obj.id === no; if (!CADSTATE.lines && !on) return; const q = mid(no); if (!q) return; const l = P && P.by[no]; L.push({ t: on && l ? `${no}, NPS ${l.nps}, ${fx(l.v, 2)} m/s, ${fx(l.T, 0)} °C` : no, p: q, o: "line:" + no, c: "ln", keep: on }); });
  if (V.meas && V.meas.pts.length === 2) { const [a, b] = V.meas.pts, d = b.clone().sub(a); L.push({ t: `${fx(d.length(), 3)} m   E ${fx(Math.abs(d.x), 3)}, N ${fx(Math.abs(d.z), 3)}, up ${fx(Math.abs(d.y), 3)}`, p: a.clone().add(b).multiplyScalar(.5), c: "me", keep: true }); }
  setTags(L);
}
function cadLegend() {
  let n = $("cv-n"); if (!n) { V.host.insertAdjacentHTML("beforeend", '<div class="cv-n" id="cv-n"></div>'); n = $("cv-n"); } if (V.mode !== "cad") return;
  const k = (a, h = "") => `<div class="cv-k">${a.map(([c, t]) => `<span><i style="background:${c}"></i>${t}</span>`).join("")}</div>${h}`, c = CADSTATE.col, P = pipe();
  const t = c === "temp" ? '<span class="ramp">0<i></i>480 °C</span>' : c === "service" ? k([["#cf6216", "Hot-oil supply"], ["#8b4c20", "Hot-oil return"], ["#2a5caa", "Amine"], ["#3a4046", "Process gas"], ["#8e1f18", "Exhaust"]]) : c === "new" ? k([["#f2bd1d", "New"], ["#c9ced3", "Existing"]]) : c === "load" ? k([["#5b9a72", "under 60 %"], ["#8fb35a", "60 to 90 %"], ["#e8a200", "90 to 100 %"], ["#c4331f", "over the limit"]], "Line ρv² as a share of its limit") : c === "class" ? k([["#6f8aa5", "Class 150"], ["#c4331f", "Class 600"]]) : "";
  const m1 = V.meas ? V.meas.pts.length === 0 ? "Click the first point." : V.meas.pts.length === 1 ? "Click the second point." : "" : "", dr = P && !atKickoff() ? "Drawn for the kick-off plant (100 MMscf/d, 2 % acid gas). Numbers on it are of this case." : sel !== "S2" ? `Shows S2, the only option with a piping model. ${sel === "A" ? "Today's plant" : sel} is selected.` : "";
  n.innerHTML = [m1 && `<b>${m1}</b>`, t, dr].filter(Boolean).join("<br>"); n.style.display = n.innerHTML ? "" : "none";
}

/* ---- picking and measuring ---- */
function bindPick() {
  const c = V.r.domElement; let d = null; const pt = ev => { const r = c.getBoundingClientRect(); return new T3.Vector2((ev.clientX - r.left) / r.width * 2 - 1, 1 - (ev.clientY - r.top) / r.height * 2); };
  const hit = ev => { V.ray.setFromCamera(pt(ev), V.cam.cad.on); const vis_ = C3.parts.filter(p => p.me.visible && !(CADSTATE.old === "ghost" && !p.isNew && V.meas)).map(p => p.me); return V.ray.intersectObjects(vis_, false).filter(h => !V.sec.ax || V.plane.distanceToPoint(h.point) >= -1e-4); };
  c.addEventListener("pointerdown", ev => { V.anim = null; d = [ev.clientX, ev.clientY, performance.now()]; });
  c.addEventListener("pointerup", ev => {
    if (!d || Math.hypot(ev.clientX - d[0], ev.clientY - d[1]) > 5 || V.mode !== "cad" || !C3 || ev.button) return; const hs = hit(ev);
    if (V.meas) { if (!hs.length) return; const h = hs[0], g = h.object.geometry.attributes.position, vs = [h.face.a, h.face.b, h.face.c].map(i => new T3.Vector3().fromBufferAttribute(g, i)), px = v => { const q = v.clone().project(V.cam.cad.on), r = c.getBoundingClientRect(); return [(q.x + 1) / 2 * r.width + r.left, (1 - q.y) / 2 * r.height + r.top]; }; let best = h.point, bd = 11; vs.forEach(v => { const q = px(v), e = Math.hypot(q[0] - ev.clientX, q[1] - ev.clientY); if (e < bd) { bd = e; best = v; } }); measure(best.clone()); return; }
    const solid = hs.find(h => !(CADSTATE.old === "ghost" && !C3.parts[h.object.userData.i].isNew)) || hs[0], p = solid ? C3.parts[solid.object.userData.i] : null, o = p ? partObj(p) : null;
    if (p && !o) { toast(p.n); return; } if (o && (sel !== "S2" || !objExists(o))) { if (sel !== "S2") { sel = "S2"; save(); render(); } } pick(o, "3d");
  });
  c.addEventListener("dblclick", () => { if (V.mode === "cad" && obj) cadFit(obj); });
}
function measure(p) {
  const M = V.meas; if (M.pts.length === 2) clearMeas(true); V.meas.pts.push(p); const g = V.meas.g || (V.meas.g = new T3.Group()); if (!g.parent) V.scenes.cad.add(g); const s = new T3.Mesh(new T3.SphereGeometry(.07, 12, 10), new T3.MeshBasicMaterial({ color: 0x000000, depthTest: false })); s.position.copy(p); s.renderOrder = 9; g.add(s);
  if (V.meas.pts.length === 2) { const [a, b] = V.meas.pts, c = [a, new T3.Vector3(b.x, a.y, a.z), new T3.Vector3(b.x, a.y, b.z), b], ln = (pts, col) => { const l = new T3.Line(new T3.BufferGeometry().setFromPoints(pts), new T3.LineBasicMaterial({ color: col, depthTest: false })); l.renderOrder = 9; g.add(l); }; ln([a, b], 0x000000); ln([c[0], c[1]], 0xc4331f); ln([c[1], c[2]], 0x2c7a4b); ln([c[2], c[3]], 0x2a5caa); }
  cadTags(); cadLegend();
}
function clearMeas(keep) { if (V.meas && V.meas.g) V.scenes.cad.remove(V.meas.g); V.meas = keep ? { pts: [] } : null; V.host.classList.toggle("meas", !!keep); if (C3) { cadTags(); cadLegend(); } }

/* ---- tool strip ---- */
const tb3 = (a, l, on, tip_) => `<button type="button" class="tbtn" data-c3="${a}"${on === undefined ? "" : ` aria-pressed="${!!on}"`}${tip_ ? ` data-tip="${tip_}"` : ""}>${l}</button>`;
function cadBar() {
  const s = CADSTATE, sec = V ? V.sec : { ax: "" }, hx = ui.mview === "hx";
  if (hx) { const u = hxUnits(); $("cv-b").innerHTML = `<label class="tb-f"><span>Unit</span><select id="hv-u">${u.map(x => `<option value="${x.id}"${x.id === HX.id ? " selected" : ""}>${x.id}, ${esc(x.t)}</option>`).join("")}</select></label><span class="sep"></span><label class="tb-f"><span>Shell</span><select id="hv-s"><option value="cut">Cut away</option><option value="solid">Whole</option><option value="off">Hidden</option></select></label>${tb3("hv-tubes", "Tubes", HX.tubes)}${HX.id === "WHRU" ? "" : tb3("hv-baf", "Baffles", HX.baf)}${tb3("hv-temp", "Temperature", HX.temp)}${tb3("hv-tags", "Nozzles", HX.tags)}${HX.id === "WHRU" ? "" : `<label class="tb-f"><span>Pull the bundle</span><input type="range" id="hv-pull" min="0" max="100" value="${HX.pull}" aria-label="Pull the bundle"></label>`}<span class="sep"></span>${tb3("hv-iso", "Reset view")}${tb3("hv-end", "End view")}${tb3("hv-side", "Side view")}`; $("hv-s").value = HX.shell; $("cv-top").innerHTML = `<button type="button" class="tbtn" data-act="hx:${HX.id}">Data sheet</button><button type="button" class="tbtn" data-c3="img">Save image</button>`; return; }
  $("cv-b").innerHTML = `<label class="tb-f"><span>Go to</span><select id="cv-area"><option value="">Area</option>${Object.entries(AREAS).map(([k, a]) => `<option value="${k}">${a[0]}</option>`).join("")}${(ui.views || []).map((v, i) => `<option value="v${i}">${esc(v.n)}</option>`).join("")}</select></label><div class="db-g" role="group" aria-label="Views">${[["iso", "Iso"], ["plan", "Plan"], ["n", "N"], ["s", "S"], ["e", "E"], ["w", "W"]].map(([k, l]) => tb3("v-" + k, l, undefined, k === "iso" ? "Isometric, perspective" : k === "plan" ? "Plan, parallel projection" : `From the ${{ n: "north", s: "south", e: "east", w: "west" }[k]}, parallel projection`)).join("")}</div><span class="sep"></span>
    <label class="tb-f"><span>Colour</span><select id="cv-col">${[["part", "As drawn"], ["service", "Service"], ["temp", "Temperature"], ["load", "Line loading"], ["class", "Flange class"], ["new", "New and existing"]].map(([k, l]) => `<option value="${k}"${s.col === k ? " selected" : ""}>${l}</option>`).join("")}</select></label><label class="tb-f"><span>Existing plant</span><select id="cv-old">${[["ghost", "Ghosted"], ["solid", "Solid"], ["off", "Hidden"]].map(([k, l]) => `<option value="${k}"${s.old === k ? " selected" : ""}>${l}</option>`).join("")}</select></label>${tb3("tags", "Tags", s.tags)}${tb3("lines", "Line numbers", s.lines)}${tb3("edges", "Edges", !!s.edges)}<span class="sep"></span>
    <label class="tb-f"><span>Section</span><select id="cv-sec"><option value="">Off</option><option value="x"${sec.ax === "x" ? " selected" : ""}>East-west</option><option value="y"${sec.ax === "y" ? " selected" : ""}>North-south</option><option value="z"${sec.ax === "z" ? " selected" : ""}>Level</option></select></label>${sec.ax ? `<input type="range" id="cv-at" min="0" max="1000" value="${Math.round(sec.at * 1000)}" aria-label="Position of the section"><span class="un" id="cv-val" style="min-width:62px">${secText()}</span>${tb3("flip", "Flip")}` : ""}${tb3("meas", "Measure", !!(V && V.meas))}<span class="sep"></span>${tb3("only", "Isolate")}${tb3("hide", "Hide")}${tb3("all", "Show all")}`;
  $("cv-top").innerHTML = `${tb3("save", "Save view")}${tb3("img", "Save image")}`;
}
const viewData = () => { const c = V.cam.cad; return { p: c.on.position.toArray(), t: c.c.target.toArray(), o: c.on === c.o, s: (c.o.top - c.o.bottom) / 2 / c.o.zoom, sec: { ...V.sec }, col: CADSTATE.col, old: CADSTATE.old }; };
function viewLoad(v) { const c = V.cam.cad; useCam("cad", v.o); V.anim = null; c.on.position.fromArray(v.p); c.c.target.fromArray(v.t); if (v.o) { const a = V.host.clientWidth / V.host.clientHeight; Object.assign(c.o, { top: v.s, bottom: -v.s, left: -v.s * a, right: v.s * a, zoom: 1 }); c.o.updateProjectionMatrix(); } c.on.up.set(0, 1, 0); if (Math.abs(v.p[0] - v.t[0]) + Math.abs(v.p[2] - v.t[2]) < 1e-3) c.on.up.set(0, 0, -1); c.on.lookAt(c.c.target); c.c.update(); Object.assign(V.sec, v.sec || { ax: "" }); CADSTATE.col = v.col || "part"; CADSTATE.old = v.old || "ghost"; setSection(); cadBar(); cadTags(); cadLegend(); }
document.addEventListener("change", ev => {
  const t = ev.target; if (!V) return;
  if (t.id === "cv-area" && t.value) { if (/^v\d/.test(t.value)) viewLoad(ui.views[+t.value.slice(1)]); else cadArea(t.value); t.value = ""; } else if (t.id === "cv-col") { CADSTATE.col = t.value; paintCad(); cadLegend(); } else if (t.id === "cv-old") { CADSTATE.old = t.value; paintCad(); cadTags(); }
  else if (t.id === "cv-sec") { V.sec.ax = t.value; V.sec.at = .5; if (t.value) secSide(); setSection(); cadBar(); } else if (t.id === "hv-u") { HX.id = t.value; HX.pull = 0; drawHx3(true); } else if (t.id === "hv-s") { HX.shell = t.value; hxPaint(); }
});
document.addEventListener("input", ev => { if (!V) return; if (ev.target.id === "cv-at") { V.sec.at = ev.target.value / 1000; setSection(); } else if (ev.target.id === "hv-pull") { HX.pull = +ev.target.value; hxPaint(); } });
document.addEventListener("click", ev => {
  const b = ev.target.closest("[data-c3]"); if (!b || !V) return; const k = b.dataset.c3, s = CADSTATE;
  if (k.startsWith("v-")) return cadView(k.slice(2)); if (k === "img") return saveImg3();
  if (k === "tags" || k === "lines") { s[k] = !s[k]; cadTags(); cadBar(); } else if (k === "edges") { s.edges = !s.edges; cadBar(); if (s.edges) edgesCad(); else paintCad(); } else if (k === "flip") { V.sec.flip = !V.sec.flip; setSection(); } else if (k === "meas") { if (V.meas) clearMeas(false); else clearMeas(true); cadBar(); }
  else if (k === "only" || k === "hide") { const p = partsOf(obj); if (!p.length) { toast("Select an item in the model first."); return; } if (k === "only") { s.only = new Set(p); cadFit(obj); } else { p.forEach(x => s.hide.add(x)); obj = null; pick(null, "3d"); } paintCad(); cadTags(); }
  else if (k === "all") { s.hide.clear(); s.only = null; paintCad(); cadTags(); } else if (k === "save") { ui.views = ui.views || []; ui.views.push({ n: `View ${ui.views.length + 1}`, ...viewData() }); if (ui.views.length > 9) ui.views.shift(); save(); cadBar(); toast(`Saved as ${ui.views[ui.views.length - 1].n}. It is under Go to.`); }
  else if (k === "hv-tubes" || k === "hv-baf" || k === "hv-temp" || k === "hv-tags") { const z = k.slice(3); HX[z] = !HX[z]; if (z === "temp") drawHx3(false); else hxPaint(); cadBar(); } else if (k === "hv-iso") hxView([-.62, .42, 1]); else if (k === "hv-end") hxView([-1, .001, .001]); else if (k === "hv-side") hxView([0, .001, 1]);
});
// Picture with the tags drawn on it.
function saveImg3() {
  const src = V.r.domElement, w = src.width, h = src.height, c = document.createElement("canvas"), k = w / V.host.clientWidth; c.width = w; c.height = h; V.r.render(V.scenes[V.mode], V.cam[V.mode].on); const g = c.getContext("2d"), bg = g.createLinearGradient(0, 0, 0, h); bg.addColorStop(0, "#dfe5eb"); bg.addColorStop(.6, "#f3f5f7"); bg.addColorStop(1, "#e6e8ea"); g.fillStyle = bg; g.fillRect(0, 0, w, h); g.drawImage(src, 0, 0); g.font = `500 ${12 * k}px Barlow, sans-serif`; g.textBaseline = "middle";
  if (V.lead && V.lead.getAttribute("d")) { g.save(); g.scale(k, k); g.strokeStyle = "#5a626b"; g.lineWidth = 1; g.stroke(new Path2D(V.lead.getAttribute("d"))); g.restore(); }
  V.tags.forEach(t => { if (t.el.style.display === "none") return; const r = t.el.getBoundingClientRect(), o = V.host.getBoundingClientRect(), cs = getComputedStyle(t.el), x = (r.left - o.left) * k, y = (r.top - o.top) * k; g.fillStyle = cs.backgroundColor; g.fillRect(x, y, r.width * k, r.height * k); g.fillStyle = cs.color; g.fillText(t.el.textContent, x + 5 * k, y + r.height * k / 2 + k); });
  c.toBlob(b => saveOut(V.mode === "cad" ? "piping-model.png" : `${HX.id}-inside.png`, b, null), "image/png");
}
