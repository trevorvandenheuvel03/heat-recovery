/* ---- the inside of an exchanger, built from the same mechanical design as its drawing ---- */
const HX = { id: "", shell: "cut", tubes: true, baf: true, temp: false, tags: true, pull: 0 };
let H3 = null;
const hxOpt = () => sel === "S1" || sel === "S2" ? sel : "S2";
function hxUnits() {
  const id = hxOpt(), out = [], o = opt(id); if (id === "S2" && o.loop && o.coil) out.push({ id: "WHRU", t: "exhaust coil" });
  o.n.exchangers.filter(x => x.type === "recovery" && x.duty >= 1 && x.design && (x.hot !== "H6" || x.viaLoop)).forEach(x => out.push({ id: x.id, x, t: x.viaLoop ? "amine reboiler" : `${nm(x.hot, true).toLowerCase()} to ${nm(x.cold, true).toLowerCase()}` }));
  if (!out.some(u => u.id === HX.id)) HX.id = (out.find(u => u.id === "E-01") || out[0] || {}).id || ""; return out;
}
function hxView(d) { useCam("hx", Math.abs(d[1]) < .01); if (H3) frame("hx", H3.box, new T3.Vector3(...d), 1.16); }
function drawHx3(reset) {
  if (!viewer()) return; const u = hxUnits().find(x => x.id === HX.id); if (H3) { V.scenes.hx.remove(H3.g); H3.g.traverse(o => { if (o.geometry) o.geometry.dispose(); }); H3 = null; }
  if (!u) { setTags([]); V.dirty = true; cadBar(); return; } const id = hxOpt(); H3 = u.id === "WHRU" ? coil3(opt(id)) : shell3(CadModel.mechanical(u.x, id === "S2" ? m.streams : m.proc, opt(id).loop), u.x, id); if (!H3) return;
  V.scenes.hx.add(H3.g); const b = new T3.Box3().setFromObject(H3.g); H3.box = b; cadBar(); hxPaint(); if (reset || !V.hxSeen) { V.hxSeen = true; useCam("hx", false); sizeView(); frame("hx", b, new T3.Vector3(-.62, .42, 1), 1.16, true); }
}
const mt3 = (c, o = {}) => { const x = new T3.MeshLambertMaterial(Object.assign({ color: c, side: T3.DoubleSide }, o)); cutFace(x); return x; };
function shell3(k, x, id) {
  if (!k) return null; const g = new T3.Group(), S = .001, mm = v => v * S, Ro = mm(k.OD / 2), Ri = mm(k.ID / 2), tS = mm(k.sheet.t), L = mm(k.L), G = { shell: new T3.Group(), bundle: new T3.Group(), tubes: new T3.Group(), baf: new T3.Group(), cut: new T3.Group(), base: new T3.Group() };
  Object.values(G).forEach(z => g.add(z)); G.bundle.add(G.tubes, G.baf); const steel = mt3("#c3cad1"), dark = mt3("#8f98a1"), sup = mt3("#6d7783"), tags = [];
  const cyl = (r, x0, x1, mat, open = true, seg = 56) => { const c = new T3.CylinderGeometry(r, r, x1 - x0, seg, 1, open); c.rotateZ(Math.PI / 2); c.translate((x0 + x1) / 2, 0, 0); return new T3.Mesh(c, mat); };
  const ring = (ro, ri, x0, x1, mat) => { const s = new T3.Shape(); s.absarc(0, 0, ro, 0, 2 * Math.PI); const h = new T3.Path(); h.absarc(0, 0, ri, 0, 2 * Math.PI, true); s.holes.push(h); const e = new T3.ExtrudeGeometry(s, { depth: x1 - x0, bevelEnabled: false, curveSegments: 40 }); e.rotateY(Math.PI / 2); e.translate(x0, 0, 0); return new T3.Mesh(e, mat); };
  const head = (r, x0, dir, mat) => { const s = new T3.SphereGeometry(r, 44, 16, 0, 2 * Math.PI, 0, Math.PI / 2); s.rotateZ(dir > 0 ? -Math.PI / 2 : Math.PI / 2); s.scale(.5, 1, 1); s.translate(x0, 0, 0); return new T3.Mesh(s, mat); };
  const xC = -mm(k.chL), xR = mm(k.xR), Rc = mm(k.covID / 2 + k.shell.t), revL = mm(k.revL), wS = mm(k.fS.w), wT = mm(k.fT.w);
  // pressure parts; the section edges are drawn as solid strips so the wall thickness shows
  G.shell.add(cyl(Ro, tS, xR, steel), cyl(Ri, tS, xR, steel), cyl(Ro, xC, 0, steel), cyl(Ri, xC, 0, steel), head(Ro, xC, -1, steel), ring(Ro + wT, Ri, -mm(k.fT.t), 0, dark), ring(Ro + wS, Ri, tS, tS + mm(k.fS.t), dark), ring(Rc + wS, Ri, xR - mm(k.fS.t), xR, dark), ring(Rc + wS, Rc - .01, xR, xR + mm(k.fS.t), dark), cyl(Rc, xR, xR + revL, steel), head(Rc, xR + revL, 1, steel));
  const strip = (x0, x1, r0, r1) => [1, -1].forEach(s => { const b = new T3.Mesh(new T3.BoxGeometry(x1 - x0, r1 - r0, .004), new T3.MeshBasicMaterial({ color: "#3b444d" })); b.position.set((x0 + x1) / 2, s * (r0 + r1) / 2, 0); G.cut.add(b); }); strip(tS, xR, Ri, Ro); strip(xC, 0, Ri, Ro); strip(xR, xR + revL, Rc - mm(k.coverT.t), Rc);
  // bundle: both tubesheets, floating head, tubes in two passes, baffles
  G.bundle.add(cyl(mm(k.ID / 2) + wS * .55, 0, tS, dark, false), cyl(mm(k.field.otl / 2) + .02, L - tS, L, dark, false), head(mm(k.field.otl / 2) + .015, L, 1, dark)); const part = new T3.Mesh(new T3.BoxGeometry(-xC, .012, 2 * Ri * .985), mt3("#a9b2ba")); part.position.set(xC / 2, 0, 0); G.shell.add(part);
  const rt = mm(k.tubeOd / 2), T_ = k.T, two = [[], []]; k.field.pts.forEach(p => two[p[1] > 0 ? 0 : 1].push(p)); const top = (k.noz.find(n => n.tag === "T1") || {}).top !== false, tm = (T_.tin + T_.tout) / 2;
  two.forEach((pts, i) => { if (!pts.length) return; const c = new T3.CylinderGeometry(rt, rt, L - tS, 9, HX.temp ? 12 : 1, true); c.rotateZ(Math.PI / 2); c.translate((L) / 2, 0, 0); let mat = mt3("#b98a5a");
    if (HX.temp) { const first = (i === 0) === top, p = c.attributes.position, col = new Float32Array(p.count * 3), q = new T3.Color(); for (let j = 0; j < p.count; j++) { const f = p.getX(j) / L; q.set(tempCol(first ? T_.tin + (tm - T_.tin) * f : T_.tout + (tm - T_.tout) * f)); q.toArray(col, 3 * j); } c.setAttribute("color", new T3.BufferAttribute(col, 3)); mat = mt3("#ffffff", { vertexColors: true }); }
    const im = new T3.InstancedMesh(c, mat, pts.length), M = new T3.Matrix4(); pts.forEach((p, j) => { M.makeTranslation(0, mm(p[1]), mm(p[0])); im.setMatrixAt(j, M); }); im.frustumCulled = false; G.tubes.add(im); });
  const rb = Ri - .004, vert = k.cut === "vertical", bm = mt3("#dfb64a", { transparent: true, opacity: .93 }); for (let i = 0; i < k.nB; i++) { const xb = tS + mm(k.endGap + i * k.spacing), h = rb * (vert ? .3 : .5), a = Math.acos(h / rb), s = new T3.Shape(); s.absarc(0, 0, rb, a, 2 * Math.PI - a); const e = new T3.ExtrudeGeometry(s, { depth: mm(k.bT), bevelEnabled: false, curveSegments: 40 }); e.rotateZ((vert ? 0 : Math.PI / 2) + (i % 2 ? Math.PI : 0)); e.rotateY(Math.PI / 2); e.translate(xb, 0, 0); G.baf.add(new T3.Mesh(e, bm)); }
  // nozzles where the drawing has them
  const xSf = mm(k.sheet.t + k.fS.t), bMid = tS + mm(k.endGap) + (L - tS - 2 * mm(k.endGap)) / 2 + (k.nB % 2 ? mm(k.spacing) / 2 : 0);
  k.noz.forEach(n => { const y = n.top ? 1 : -1, xn = n.side === "tube" ? xC + (-xC - mm(k.fT.t)) / 2 : n.at === "mid" ? bMid : n.at === "front" ? (k.boil ? .18 * L : xSf + mm(n.od / 2 + 90)) : k.boil ? .82 * L : xR - mm(k.fS.t + n.od / 2 + 90), r = mm(n.od / 2), pr = mm(k.proj), c = new T3.CylinderGeometry(r, r, pr, 26, 1, true); c.translate(xn, y * (Ro + pr / 2 - .01), 0); const f = new T3.CylinderGeometry(r * 1.75, r * 1.75, .035, 26); f.translate(xn, y * (Ro + pr), 0); G.shell.add(new T3.Mesh(c, steel), new T3.Mesh(f, dark));
    const hot = (n.side === "tube") === k.hotInTubes, inn = /in\b/.test(n.service) && !/out/.test(n.service), ar = new T3.Mesh(new T3.ConeGeometry(r * .85, r * 2.2, 18), new T3.MeshBasicMaterial({ color: hot ? "#c4331f" : "#2a5caa" })); ar.position.set(xn, y * (Ro + pr + r * 1.5), 0); if ((y > 0) === inn) ar.rotation.x = Math.PI; G.base.add(ar);
    const t = n.side === "tube" ? inn ? k.T.tin : k.T.tout : inn ? k.S.tin : k.S.tout; tags.push({ t: isPhone() ? `${n.tag}  ${fx(t, 0)} °C` : `${n.tag}  ${n.service}, NPS ${n.nps}, ${fx(t, 0)} °C`, p: new T3.Vector3(xn, y * (Ro + pr + r * (y > 0 ? 3 : 1.4)) - (y < 0 ? .25 : 0), 0) }); });
  [k.saddle.a, k.saddle.b].forEach(a => { const w = mm(k.saddle.w), z = mm(k.saddle.len), h = mm(k.saddle.h), pl = new T3.Mesh(new T3.BoxGeometry(w, .02, z), sup); pl.position.set(mm(a), -h + .01, 0); const web = new T3.Mesh(new T3.BoxGeometry(.012, h - Ro + .06, z * .92), sup); web.position.set(mm(a), -(h + Ro) / 2 + .03, 0); G.base.add(pl, web); [-1, 0, 1].forEach(q => { const rib = new T3.Mesh(new T3.BoxGeometry(w * .9, h - Ro + .02, .012), sup); rib.position.set(mm(a), -(h + Ro) / 2, q * z * .38); G.base.add(rib); }); });
  const d = k.design, note = `<b>${esc(k.tag)} ${esc(k.title)}, ${id}.</b> TEMA ${k.type}, ${k.shells} shell${k.shells > 1 ? "s" : ""} of ${inch(d.shellIn)}, ${k.tubes} tubes of 3/4 in. by 20 ft in two passes, ${k.nB} ${k.boil ? "support plates" : "baffles"} every ${fx(k.spacing, 0)} mm. ${fx(k.dry / 1000, 1)} t dry, bundle ${fx(k.bundle / 1000, 1)} t.${HX.temp ? '<br><span class="ramp">0<i></i>480 °C</span> Tube side, taken as linear along the two passes.' : ""}`;
  return { g, G, tags, note, pull: L * 1.02, status: x.status };
}
function coil3(o) {
  const c = o.coil, L = o.loop, W = CadModel.coilMech(c, L), g = new T3.Group(), G = { shell: new T3.Group(), tubes: new T3.Group(), cut: new T3.Group(), base: new T3.Group(), baf: new T3.Group(), bundle: new T3.Group() }; Object.values(G).forEach(z => g.add(z));
  const mm = v => v * .001, H = c.L, wd = mm(W.W), rp = mm(W.rowP), dp = (c.rows - 1) * rp, rf = mm(W.finOd / 2), ro = mm(W.dOut / 2), M = new T3.Matrix4();
  // finned tubes: a striped texture stands for the fins, 4 per inch
  const cv = document.createElement("canvas"); cv.width = 4; cv.height = 32; const q = cv.getContext("2d"); q.fillStyle = "#fff"; q.fillRect(0, 0, 4, 32); q.fillStyle = "#6f655c"; q.fillRect(0, 18, 4, 14); const tx = new T3.CanvasTexture(cv); tx.wrapS = tx.wrapT = T3.RepeatWrapping; tx.repeat.set(1, H * 60); tx.anisotropy = 8;
  const tg = new T3.CylinderGeometry(rf, rf, H, 12, 1, true), im = new T3.InstancedMesh(tg, mt3("#ffffff", { map: tx }), c.nT * c.rows), col = new T3.Color(); let n = 0;
  for (let r = 0; r < c.rows; r++) for (let t = 0; t < c.nT; t++) { M.makeTranslation(-dp / 2 + r * rp, 0, -wd / 2 + (t + .25 + (r % 2 ? .5 : 0)) * mm(W.pitch)); im.setMatrixAt(n, M); col.set(HX.temp ? tempCol(L.exhaustIn + (L.exhaustOut - L.exhaustIn) * (r + .5) / c.rows) : "#c08a5c"); im.setColorAt(n, col); n++; }
  G.tubes.add(im); const bend = new T3.TorusGeometry(rp / 2, ro, 7, 12, Math.PI), bn = new T3.InstancedMesh(bend, mt3("#b98a5a"), c.nT * (c.rows - 1)); let b = 0; const R = new T3.Matrix4(); for (let r = 0; r < c.rows - 1; r++) for (let t = 0; t < c.nT; t++) { const up = r % 2 === 0 ? 1 : -1; R.makeRotationZ(up > 0 ? 0 : Math.PI); R.setPosition(-dp / 2 + (r + .5) * rp, up * (H / 2 + .06), -wd / 2 + (t + .5) * mm(W.pitch)); bn.setMatrixAt(b++, R); } G.tubes.add(bn);
  const steel = mt3("#c3cad1"), dark = mt3("#8f98a1"), x0 = -dp / 2 - .35, x1 = dp / 2 + .35, hh = H / 2 + .03, wz = wd / 2 + .05, plate = (w, h, d, x, y, z, k = steel) => { const e = new T3.Mesh(new T3.BoxGeometry(w, h, d), k); e.position.set(x, y, z); return e; };
  G.shell.add(plate(x1 - x0, .012, 2 * wz, 0, hh, 0), plate(x1 - x0, .012, 2 * wz, 0, -hh, 0), plate(x1 - x0, 2 * hh, .012, 0, 0, -wz)); G.front = plate(x1 - x0, 2 * hh, .012, 0, 0, wz); G.shell.add(G.front); [x0, x1].forEach(x => [[-hh, 0], [hh, 0]].forEach(([y]) => G.shell.add(plate(.1, .1, 2 * wz + .1, x, y, 0, dark)))); [x0, x1].forEach(x => [-wz, wz].forEach(z => G.shell.add(plate(.1, 2 * hh, .1, x, 0, z, dark))));
  const hd = (x, y, k) => { const e = new T3.CylinderGeometry(.162, .162, 2 * wz + .5, 28); e.rotateX(Math.PI / 2); e.translate(x, y, .1); return new T3.Mesh(e, mt3(k)); }, yI = H / 2 + .42; G.base.add(hd(dp / 2, yI, "#8b4c20"), hd(-dp / 2, yI, "#cf6216"));
  const arr = (x, y, z, rx, rz, k, s = .13) => { const e = new T3.Mesh(new T3.ConeGeometry(s, s * 2.6, 18), new T3.MeshBasicMaterial({ color: k })); e.position.set(x, y, z); e.rotation.set(rx, 0, rz); return e; }; [-.8, 0, .8].forEach(z => G.base.add(arr(x0 - .45, 0, z, 0, -Math.PI / 2, "#c4331f"), arr(x1 + .35, 0, z, 0, -Math.PI / 2, "#b98a1d"))); G.base.add(arr(dp / 2, yI, wz + .62, -Math.PI / 2, 0, "#8b4c20"), arr(-dp / 2, yI, wz + .62, Math.PI / 2, 0, "#cf6216"));
  const tags = [{ t: `Exhaust in, ${fx(L.exhaustIn, 0)} °C, ${fx(c.mGas, 2)} kg/s`, p: new T3.Vector3(x0 - .6, .5, 0) }, { t: `Exhaust out, ${fx(L.exhaustOut, 0)} °C`, p: new T3.Vector3(x1 + .5, .5, 0) }, { t: `Oil in, ${fx(L.ret, 0)} °C`, p: new T3.Vector3(dp / 2, yI + .3, wz + .5) }, { t: `Oil out, ${fx(L.supply, 0)} °C`, p: new T3.Vector3(-dp / 2, yI + .3, wz + .9) }];
  const note = `<b>WHRU exhaust coil.</b> ${c.rows} rows of ${c.nT} finned tubes, 2 in. with 0.75 in. fins at 4 per inch, ${fx(c.L, 2)} m long, ${fx(c.area, 0)} m² of surface in a ${fx(c.width, 2)} m wide duct. ${W.circuits} oil circuits of ${W.passes} passes.${HX.temp ? '<br><span class="ramp">0<i></i>480 °C</span> Exhaust temperature row by row, taken as linear.' : ""}`;
  return { g, G, tags, note, coil: true, pull: 0 };
}
function hxPaint() {
  if (!H3 || !V) return; const G = H3.G, cut = HX.shell === "cut", clip = cut && !H3.coil ? [new T3.Plane(new T3.Vector3(0, 0, -1), .0005)] : []; G.shell.visible = HX.shell !== "off"; G.cut.visible = cut; G.shell.traverse(o => { if (o.material) { o.material.clippingPlanes = clip; o.material.needsUpdate = true; } }); if (G.front) G.front.visible = !cut;
  G.tubes.visible = HX.tubes; G.baf.visible = HX.baf; if (!H3.coil) G.bundle.position.x = H3.pull * HX.pull / 100; if (!H3.coil && HX.pull > 0) { G.shell.visible = HX.shell !== "off"; }
  setTags(HX.tags ? H3.tags.map(t => ({ ...t })) : []); let n = $("cv-n"); if (!n) { V.host.insertAdjacentHTML("beforeend", '<div class="cv-n" id="cv-n"></div>'); n = $("cv-n"); } n.innerHTML = H3.note + (HX.pull > 0 && !H3.coil ? `<br>Bundle pulled ${fx(H3.pull * HX.pull / 100, 1)} m. Keep ${fx(H3.pull, 1)} m clear behind the shell cover.` : ""); n.style.display = ""; V.dirty = true;
}

/* ---- which 3D view shows ---- */
function modelView(v) { ui.mview = v; save(); }
async function drawModel() {
  if (!vis("model")) { p3Draw(); return; } const v = ui.mview === "live" || ui.mview === "hx" ? ui.mview : "cad"; document.querySelectorAll("[data-mview]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.mview === v)));
  $("cv").hidden = v === "live"; $("cv-live").hidden = v !== "live"; if (v === "live") { $("cv-top").innerHTML = ""; p3Draw(); return; } p3Draw();
  if (!Plant3D.available() || !viewer()) { $("cv-w").innerHTML = '<p class="cv-m">This device cannot show 3D graphics (WebGL is off).</p>'; return; }
  V.mode = v; Object.entries(V.cam).forEach(([k, c]) => { c.c.enabled = k === v; }); sizeView();
  if (v === "hx") { drawHx3(false); return; }
  if (!C3) { cadBar(); if (!$("cv-m")) V.host.insertAdjacentHTML("beforeend", '<p class="cv-m" id="cv-m">Opening the piping model</p>'); await new Promise(r => setTimeout(r, 20)); try { await loadCad(); } catch (e) { $("cv-m").textContent = "The piping model is not in this build."; return; } const w = $("cv-m"); if (w) w.remove(); if (CADSTATE.edges === null) CADSTATE.edges = !isPhone(); paintCad(); useCam("cad", false); frame("cad", newBoxes(), new T3.Vector3(...DIRS.iso), 1.14, true); if (CADSTATE.edges) setTimeout(edgesCad, 60); }
  if (V.mode !== "cad") return; cadBar(); setSection(); cadTags(); cadLegend(); if (V.want) { const w = V.want; V.want = null; cadFit(w); }
}
// Shows an item in the 3D model, whichever document is open.
function show3d(o) { if (V && V.anim) V.anim = null; obj = o; ui.mview = "cad"; CADSTATE.only = null; if (V) V.want = o; openDoc("model"); if (!V) { const t = setInterval(() => { if (V && C3) { clearInterval(t); setTimeout(() => cadFit(o), 60); } }, 120); setTimeout(() => clearInterval(t), 15000); } }
document.addEventListener("click", ev => { const b = ev.target.closest("[data-mview]"); if (b) { modelView(b.dataset.mview); drawModel(); } });
