/* ---------------- process flow: plant view and designer ---------------- */
const ICON = { feed: "M4 12h13M13 7l5 5-5 5", product: "M4 7h10l5 5-5 5H4z", compressor: "M5 6l14 3v6L5 18z", turbine: "M5 9l14-3v12L5 15zM9 12h6", column: "M8 3h8v18H8zM8 8h8M8 12h8M8 16h8", exchanger: "M12 3a9 9 0 1 0 .01 0M3 12h4l2-4 3 8 2-4h7", heater: "M12 3c3 4 6 6 6 10a6 6 0 0 1-12 0c0-3 2-4 3-7 1 2 2 3 3 3", reboiler: "M4 4h16v16H4zM12 8c2 2 3 3 3 5a3 3 0 0 1-6 0c0-1.5 1-2 1.5-3.5.5 1 1 1.5 1.5 1.5", cooler: "M12 4a8 8 0 1 0 .01 0M12 12V5M12 12l6 4M12 12l-6 4", separator: "M5 8h14a4 4 0 0 1 0 8H5a4 4 0 0 1 0-8zM3 12h18", pump: "M12 6a6 6 0 1 0 .01 0M12 6h8M8 21h8", stack: "M9 21V4h6v17M6 21h12", note: "M5 6h14M5 12h14M5 18h9" };
const TYPES = [["feed", "Feed"], ["product", "Product"], ["compressor", "Compressor"], ["turbine", "Turbine"], ["column", "Column"], ["exchanger", "Exchanger"], ["heater", "Fired heater"], ["reboiler", "Reboiler"], ["cooler", "Air cooler"], ["separator", "Separator"], ["pump", "Pump"], ["stack", "Stack"], ["note", "Note"]];
const KINDS = { gas: "Gas", liquid: "Liquid", heat: "Heat recovered", utility: "Utility", fuel: "Fuel" };
const DOT = { fire: "var(--flame)", air: "var(--steel)", rec: "var(--rec)", stack: "var(--stack)" };
const AIRN = { H1: "aftercooler", H2: "aftercooler", H3: "lean cooler", H4: "condenser", H5: "lean cooler" };
const PKEY = KEY + "-pfd";
let p3src = "option", des = { blocks: [], edges: [] }, dsel = null, connectMode = false, connectFrom = null, undoStack = [], savedDes = [], drag = null, nid = 1, desSeen = false;
try { const s = JSON.parse(localStorage.getItem(PKEY) || "{}"); if (s.cur && Array.isArray(s.cur.blocks)) des = s.cur; if (Array.isArray(s.saved)) savedDes = s.saved; if (s.p3src === "design") p3src = "design"; desSeen = !!s.seen || des.blocks.length > 0; } catch (e) { }
const savePfd = () => { try { localStorage.setItem(PKEY, JSON.stringify({ cur: des, saved: savedDes, p3src, seen: desSeen })); } catch (e) { } };
const uid = p => p + Date.now().toString(36) + (nid++);

function wrapLabel(t, max) { const w = String(t || "").split(/\s+/); const out = [""]; w.forEach(x => { const c = out[out.length - 1]; if ((c + " " + x).trim().length > max && c) out.push(x); else out[out.length - 1] = (c + " " + x).trim(); }); return out.slice(0, 2); }
function blines(b) { if (b.sub && b.sub.length) return b.sub; if (b.note) return String(b.note).split("\n").map(x => x.trim()).filter(Boolean).slice(0, 4).map(x => ({ t: "", s: x })); return []; }
/* Symbols of the designer, drawn by the same rules as the flowsheet: [width, height, shape]. */
const SYM = {
  compressor: [34, 44, '<path class="e" d="M1 1L33 12V32L1 43z"/>'], turbine: [34, 44, '<path class="e" d="M1 12L33 1V43L1 32z"/>'],
  column: [32, 96, '<path class="e" d="M1 9a15 8 0 0 1 30 0v78a15 8 0 0 1 -30 0z"/><path class="e d" stroke-dasharray="6 3" d="M1 22h30M1 35h30M1 48h30M1 61h30M1 74h30"/>'],
  exchanger: [38, 38, '<circle class="e" cx="19" cy="19" r="18"/><path class="e d" d="M1 19h8l6 -10l9 20l6 -10h7"/>'],
  heater: [38, 44, '<rect class="e" x="1" y="1" width="36" height="34"/><path class="e d" d="M1 18h7l5 -9l9 18l5 -9h10M19 43c-5 -2 -4 -6 0 -8c4 2 5 6 0 8"/>'],
  reboiler: [72, 32, '<path class="e" d="M10 1h52a9 15 0 0 1 0 30h-52a9 15 0 0 1 0 -30z"/><path class="e d" d="M2 11h50a5 5 0 0 1 0 10h-50"/>'],
  cooler: [46, 30, '<rect class="e" x="1" y="1" width="44" height="14"/><path class="e d" d="M1 8h6l4 -5l7 10l7 -10l7 10l4 -5h9M23 15v5M23 24c-5 -4 -14 -3 -15 0c1 4 10 4 15 0c5 -4 14 -3 15 0c-1 4 -10 4 -15 0"/>'],
  separator: [66, 28, '<path class="e" d="M9 1h48a8 13 0 0 1 0 26h-48a8 13 0 0 1 0 -26z"/><path class="e d" d="M9 1v26M57 1v26"/>'],
  pump: [34, 34, '<path class="e" d="M9 24l-6 9h24l-6 -9z"/><circle class="e" cx="15" cy="15" r="13"/><path class="e" d="M17 2h16v8h-7"/>'], stack: [18, 70, '<path class="e" d="M1 69L4 1h10L17 69z"/>'] };
const CY = 56;   // units placed at the same height share this centre line, so their streams run straight
// x, y, w, h is the symbol, where streams end; bx, by, bw, bh also takes in the text beside it.
function geom(b) {
  const ls = blines(b), box = g => ({ ...g, cx: g.x + g.w / 2, cy: g.y + g.h / 2, bx: g.x, by: g.y, bw: g.w, bh: g.h }), s = SYM[b.type];
  if (b.type === "feed" || b.type === "product") { const lab = wrapLabel(b.label, Math.max(8, Math.floor((b.w - 28) / 6.4))), h = lab.length > 1 ? 40 : 28; return box({ lab, x: b.x, y: b.y + CY - h / 2, w: b.w, h }); }
  if (!s) { const lab = wrapLabel(b.label, Math.max(8, Math.floor((b.w - 20) / 6.6))); return box({ lab, x: b.x, y: b.y, w: b.w, h: 16 + lab.length * 16 + ls.length * 15 }); }
  const lab = wrapLabel(b.label, Math.max(10, Math.floor(b.w / 8.5))), x = b.x + (b.w - s[0]) / 2, y = b.y + CY - s[1] / 2, tw = Math.max(0, ...lab.map(l => l.length * 6.7), ...ls.map(l => l.s.length * 5.9 + (l.t ? 11 : 0)));
  const top = Math.min(y, b.y + CY - 6 - lab.length * 15), bot = Math.max(y + s[1], b.y + CY + 8 + ls.length * 15);
  return { s, lab, x, y, w: s[0], h: s[1], cx: x + s[0] / 2, cy: b.y + CY, tx: x + s[0] + 7, bx: x, by: top, bw: s[0] + 7 + tw, bh: bot - top };
}
function route(A, B, off, kind) {
  const dx = B.cx - A.cx, dy = B.cy - A.cy, hz = Math.abs(dx) >= Math.abs(dy) * 1.1, lim = (o, a) => Math.max(5 - a / 2, Math.min(a / 2 - 5, o)), ov = Math.sign(off) * Math.min(Math.abs(lim(off, A.w)), Math.abs(lim(off, B.w))), oh = Math.sign(off) * Math.min(Math.abs(lim(off, A.h)), Math.abs(lim(off, B.h)));
  // recovered heat between units on one line runs underneath, clear of the process streams
  if (kind === "heat" && Math.abs(dy) < 40) { const sx = A.cx + ov, ex = B.cx + ov, by = Math.max(A.y + A.h, B.y + B.h) + 56 + Math.abs(off); return { d: `M${sx} ${A.y + A.h}V${by}H${ex}V${B.y + B.h}`, lx: sx + (ex - sx) * (Math.abs(dx) > 340 ? .72 : .5), ly: by, v: false }; }
  if (hz) { const sx = dx > 0 ? A.x + A.w : A.x, ex = dx > 0 ? B.x : B.x + B.w, sy = A.cy + oh, ey = B.cy + oh, st = Math.abs(ey - sy) < 4, mx = (sx + ex) / 2; return { d: st ? `M${sx} ${sy}H${ex}` : `M${sx} ${sy}H${mx}V${ey}H${ex}`, lx: mx, ly: (sy + ey) / 2, v: false, straight: st }; }
  const sy = dy > 0 ? A.y + A.h : A.y, ey = dy > 0 ? B.y : B.y + B.h, sx = A.cx + ov, ex = B.cx + ov, my = (sy + ey) / 2, st = Math.abs(ex - sx) < 4;
  return { d: st ? `M${sx} ${sy}V${ey}` : `M${sx} ${sy}V${my}H${ex}V${ey}`, lx: (sx + ex) / 2, ly: my, v: true, straight: st };
}
function pfdMarkup(d, o) {
  o = o || {}; const G = Object.fromEntries(d.blocks.map(b => [b.id, geom(b)])), px = o.px || "x"; let W = 0, H = 0; d.blocks.forEach(b => { const g = G[b.id]; W = Math.max(W, g.bx + g.bw); H = Math.max(H, g.by + g.bh); });
  const heatUnder = d.edges.filter(e => e.kind === "heat" && G[e.from] && G[e.to] && Math.abs(G[e.from].cy - G[e.to].cy) < 40).map(e => Math.max(G[e.from].y + G[e.from].h, G[e.to].y + G[e.to].h) + 56 + Math.abs(Number(e.off) || 0) + (e.sub2 ? 50 : e.sub ? 34 : 18));
  W = Math.max(o.minW || 900, W + 24); H = Math.max(o.minH || 420, H + 24, ...heatUnder);
  const defs = `<defs>${Object.keys(KINDS).map(k => `<marker id="${px}ar-${k}" viewBox="0 0 10 10" refX="9.5" refY="5" markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="8" preserveAspectRatio="none" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="mk-${k}"/></marker>`).join("")}</defs>`;
  const T = (x, y, t, a = "", z = 12) => `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="${z}"${a}>${esc(t)}</text>`, mid = ' text-anchor="middle"'; let labels = "";
  const edges = d.edges.map(e => {
    const A = G[e.from], B = G[e.to]; if (!A || !B || e.from === e.to) return "";
    const r = route(A, B, Number(e.off) || 0, e.kind), on = o.sel && o.sel.kind === "e" && o.sel.id === e.id; let lab = "";
    if (e.label && e.kind === "heat") { const tw = e.label.length * 6.4 + 14; lab = `<g class="elab heat"><rect x="${(r.lx - tw / 2).toFixed(1)}" y="${(r.ly - 10).toFixed(1)}" width="${tw.toFixed(1)}" height="20"/>${T(r.lx, r.ly + 4, e.label, mid + ' font-weight="600"')}${e.sub ? T(r.lx, r.ly + 25, e.sub, mid + ' class="m"', 11.5) : ""}${e.sub2 ? T(r.lx, r.ly + 40, e.sub2, mid + ' class="m"', 11.5) : ""}</g>`; }
    else if (e.label) { const left = (Number(e.off) || 0) < 0, [x, y, an] = r.v && r.straight ? [r.lx + (left ? -6 : 6), r.ly + 4, left ? "end" : "start"] : r.v || r.straight ? [r.lx, r.ly - 6, "middle"] : [r.lx + 6, r.ly + 4, "start"]; lab = T(x, y, e.label, ` class="elt" text-anchor="${an}"`); }
    labels += lab ? `<g data-eid="${esc(e.id)}">${lab}</g>` : "";
    return `<g data-eid="${esc(e.id)}"><path class="ehit" d="${r.d}"/><path class="ed ${esc(e.kind)}${on ? " sel" : ""}" d="${r.d}" marker-end="url(#${px}ar-${esc(e.kind)})"/></g>`;
  }).join("");
  const blocks = d.blocks.map(b => {
    const g = G[b.id], on = o.sel && o.sel.kind === "b" && o.sel.id === b.id, ls = blines(b), t = TYPES.some(x => x[0] === b.type) ? b.type : "note", bold = ' font-weight="600"'; let body;
    if (g.s) body = `<g transform="translate(${g.x} ${g.y})">${g.s[2]}</g>` + g.lab.map((l, i) => T(g.tx, g.cy - 7 - (g.lab.length - 1 - i) * 15, l, bold, 12.5)).join("") + ls.map((l, i) => { const y = g.cy + 16 + i * 15; return `${l.t ? `<rect x="${g.tx}" y="${y - 8}" width="7" height="7" fill="${DOT[l.t] || "var(--mute)"}"/>` : ""}${T(g.tx + (l.t ? 11 : 0), y, l.s, ' class="m"', 11.5)}`; }).join("");
    else if (t === "note") body = `<rect class="e" x="${g.x}" y="${g.y}" width="${g.w}" height="${g.h}" stroke-dasharray="5 4"/>` + g.lab.map((l, i) => T(g.x + 9, g.y + 18 + i * 16, l, bold, 12.5)).join("") + ls.map((l, i) => T(g.x + 9, g.y + 18 + g.lab.length * 16 + i * 15, l.s, ' class="m"', 11.5)).join("");
    else body = `<path class="e" d="M${g.x} ${g.y}h${g.w - 13}l13 ${g.h / 2}l-13 ${g.h / 2}h${13 - g.w}z"/>` + g.lab.map((l, i) => T(g.x + (g.w - 11) / 2, g.cy + 4.5 + (i - (g.lab.length - 1) / 2) * 15, l, mid + bold, 12.5)).join("");
    return `<g class="pb ${t}${on ? " sel" : ""}${o.from === b.id ? " src" : ""}" data-bid="${esc(b.id)}"><rect class="bx" x="${g.x - 5}" y="${g.y - 5}" width="${g.w + 10}" height="${g.h + 10}"/>${body}</g>`;
  }).join("");
  const empty = !d.blocks.length ? `<text class="m" x="${W / 2}" y="${H / 2}" text-anchor="middle" font-size="15">Add a unit from the buttons above, or start from a template.</text>` : "";
  return { W, H, svg: `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Process flow diagram">${defs}${edges}${blocks}${labels}${empty}</svg>` };
}

function plantDesign(id) {
  const heater = !!inp.inletHeater, s2 = id === "S2", blocks = [], edges = [];
  const B = (bid, type, label, x, y, w) => blocks.push({ id: bid, type, label, x, y, w: w || 170, sub: [] });
  const E = (from, to, kind, label, off) => edges.push({ id: "e" + edges.length, from, to, kind, label: label || "", off: off || 0 });
  B("feed", "feed", "Raw sour gas", 16, 40, 104);
  if (heater) B("inheat", "heater", "Inlet gas heater", 140, 40, 160);
  B("incomp", "compressor", "Inlet compression", 320, 40, 160);
  B("amc", "column", "Amine contactor", 500, 40, 160);
  B("glc", "column", "Glycol contactor", 680, 40, 160);
  B("salescomp", "compressor", "Sales compression", 860, 40, 160);
  B("sales", "product", "Sales gas", 1096, 40, 100);
  // With a WHRU the exhaust runs turbine → WHRU → stack along the bottom left, so the WHRU's heat line to the
  // reboiler runs straight across and does not appear to leave the acid-gas block.
  if (s2) { B("stack", "stack", "Exhaust stack", 150, 290, 140); B("whru", "exchanger", "WHRU, exhaust to hot oil", 150, 500, 140); }
  else B("stack", "stack", "Exhaust stack", 16, 290, 120);
  B("acid", "product", "Acid gas to sulphur unit", 344, 290, 136);
  B("amr", "column", "Amine regenerator", 500, 290, 160);
  B("glr", "column", "Glycol regenerator", 680, 290, 160);
  B("water", "product", "Water vapour", 924, 290, 118);
  B("gt", "turbine", "Gas turbines", s2 ? 0 : 16, 500, s2 ? 110 : 120);
  B("amreb", "reboiler", "Amine reboiler", 500, 500, 160);
  B("glreb", "reboiler", "Glycol reboiler", 680, 500, 160);
  const chain = ["feed", heater ? "inheat" : null, "incomp", "amc", "glc", "salescomp", "sales"].filter(Boolean);
  chain.slice(1).forEach((b, i) => E(chain[i], b, "gas"));
  E("amc", "amr", "liquid", "rich amine", -26); E("amr", "amc", "liquid", "lean amine", 26);
  E("glc", "glr", "liquid", "rich TEG", -26); E("glr", "glc", "liquid", "lean TEG", 26);
  E("amr", "acid", "gas"); E("glr", "water", "gas");
  E("amreb", "amr", "liquid", "vapour"); E("glreb", "glr", "liquid", "vapour");
  if (s2) { E("gt", "whru", "utility"); E("whru", "stack", "utility", "exhaust"); } else E("gt", "stack", "utility", "exhaust");
  const where = { H1: "incomp", H2: "salescomp", H3: "amr", H4: "amr", H5: "glr", H6: s2 ? "whru" : "gt", C1: "amr", C2: "amreb", C3: "glr", C4: "glreb", C5: "inheat" };
  const SELF = { "H3>C1": "lean/rich HX", "H5>C3": "glycol HX" };
  const sub = (bid, t, txt) => { const b = blocks.find(x => x.id === bid); if (b) b.sub.push({ t, s: txt }); };
  const d = sankeyData(id);
  // Each recovery tag carries its hot-side and cold-side temperatures, from the same energy balance the design uses.
  const exs = id === "S1" || id === "S2" ? opt(id).n.exchangers : [];
  const tq = ids => { const x = (ids || []).map(k => exs.find(e => e.id === k)).filter(Boolean)[0]; if (!x || ![x.hotIn, x.hotOut, x.coldIn, x.coldOut].every(fin)) return "";
    const hs = x.viaLoop && opt(id).loop ? `oil ${fx(opt(id).loop.supply, 0)} to ${fx(opt(id).loop.ret, 0)}` : `${fx(x.hotIn, 0)} to ${fx(x.hotOut, 0)}`;
    return `${hs} | ${fx(x.coldIn, 0)} to ${fx(x.coldOut, 0)} °C`; };
  const ivd = ivData(id), iv2 = ids => { const p = ivd && ivd.pairs.find(z => (ids || []).includes(z.unit)); return p ? `intervals ${span(p.hotInts)} to ${span(p.coldInts)}` : ""; };
  d.links.forEach(l => {
    if (l.kind === "fuel") sub(where[l.t], "fire", `fired ${mw(l.kw)} MW`);
    else if (l.kind === "air") sub(where[l.s], "air", `${AIRN[l.s] || "cooler"} ${mw(l.kw)} MW`);
    else if (l.kind === "stack") sub("stack", "stack", `${mw(l.kw)} MW to air`);
    else if (l.kind === "rec") { const a = where[l.s], b = where[l.t], tag = l.ids && l.ids.length ? l.ids.join(", ") : SELF[l.s + ">" + l.t] || "HX";
      const tt = tq(l.ids), t3 = iv2(l.ids);
      if (a === b) { sub(a, "rec", `${tag} ${mw(l.kw)} MW`); if (tt) sub(a, "", tt); if (t3) { if (t3.length <= 24) sub(a, "", t3); else { const [ha, ca] = t3.replace("intervals ", "").split(" to "); sub(a, "", `hot in int. ${ha}`); sub(a, "", `cold in int. ${ca}`); } } }
      else { E(a, b, "heat", `${tag} ${mw(l.kw)} MW`, edges.filter(e => e.kind === "heat" && e.to === b).length * 14); if (tt) edges[edges.length - 1].sub = tt; if (t3) edges[edges.length - 1].sub2 = t3; } }
  });
  sub("gt", "", "both compressors");
  if (s2 && opt(id).loop) { const lp = opt(id).loop; sub("whru", "", `exhaust ${fx(lp.exhaustIn, 0)} to ${fx(lp.exhaustOut, 0)} °C`); sub("whru", "", `oil ${fx(lp.ret, 0)} to ${fx(lp.supply, 0)} °C`); }
  return { blocks, edges };
}

/* ---------------- "Why S2" evidence for the 3-D view ---------------- */
let whyCache = null;
const WHY_CASES = [["Kick-off", {}], ["Small sour plant", { capacity: 40, acidGasPct: 6, utilPct: 85 }], ["Large lean plant", { capacity: 250, acidGasPct: 0.5, utilPct: 95 }], ["No winter heater", { inletHeater: false }],
  ["Gas $1.50/GJ", { gasPrice: 1.5 }], ["Gas $3.50/GJ", { gasPrice: 3.5 }], ["Gas $5.00/GJ", { gasPrice: 5 }], ["Carbon at 50 %", { carbonPct: 50 }], ["Carbon at 150 %", { carbonPct: 150 }],
  ["No carbon value", { carbonPct: 0 }], ["Capital +50 %", { capexFactor: 1.5 }], ["Gas $1.50 and carbon 50 %", { gasPrice: 1.5, carbonPct: 50 }]];
function whyRobust(id) {
  const key = JSON.stringify([id, inp]); if (whyCache && whyCache.key === key) return whyCache.v;
  let best = 0, n = 0; const lose = [];
  WHY_CASES.forEach(([lab, ch]) => { try { const mm = SF.compute({ ...inp, ...ch }); n++; const top = ["S4", "S1", "S2"].reduce((a, k) => mm[k].econ.npv > mm[a].econ.npv ? k : a, "S2"); if (top === id && mm[id].econ.npv > 0) best++; else lose.push(lab); } catch (e) { } });
  whyCache = { key, v: { best, n, lose } }; return whyCache.v;
}
function whyInfo(id) {
  if (id === "A") return null;
  const a = m.base, o = opt(id), eta = m.econIn.heaterEfficiency, util = m.utilization[0], hrs = m.econIn.hours, ef = m.econIn.emissionFactor;
  const co2 = kw => kw * hrs * util * 0.0036 * ef / 1000;   // kt/yr from fuel kW
  const xa = exergy("A"), xo = exergy(id), A_ = opData(), rg = A_.range[id];
  const maxFired = rg ? Math.max(...rg.cases.map(c => c.fired)) : o.qh, target = m.base.qh * 0.5;
  const tStack = id === "S2" && o.loop ? o.loop.exhaustOut : (m.exhaust ? m.exhaust.ts : 480);
  const rob = whyRobust(id), rank = o.rank;
  return {
    id, eta, co2k: hrs * util * 0.0036 * ef / eta,   // t/yr per kW of fired heat
    rows: [["Fired heat", `${mw(a.qh)} MW`, `${mw(o.qh)} MW`], ["CO₂ from fired heat", `${fx(co2(a.qh / eta), 1)} kt/yr`, `${fx(co2(o.qh / eta), 1)} kt/yr`],
      ["Heat thrown to air", `${mw(a.qc)} MW`, `${mw(o.qc)} MW`], ["Exhaust to stack", `${fx(m.exhaust ? m.exhaust.ts : 480, 0)} °C`, `${fx(tStack, 0)} °C`],
      ["Second-law efficiency ψ", `${fx(xa.psi * 100, 1)} %`, `${fx(xo.psi * 100, 1)} %`], ["After-tax NPV", "–", money(o.econ.npv)]],
    criteria: [[`Fired heat at or below ${mw(target)} MW from 50 to 100 % throughput`, maxFired <= target + 1, `worst case ${mw(maxFired)} MW`],
      ["Meets the process and code constraints", id !== "S2" || (o.loop && o.loop.ok && tStack >= (m.basis.stackT || 150) - 0.5), id === "S2" ? `loop checks ${o.loop && o.loop.ok ? "pass" : "fail"}, stack ${fx(tStack, 0)} °C` : "no new hot-oil loop"],
      ["NPV positive with gas and carbon both halved", o.low.npv > 0, money(o.low.npv)]],
    rank, score: o.score, robust: `${id} has the highest NPV in ${rob.best} of ${rob.n} cases tested${rob.lose.length ? ` (not with ${rob.lose.slice(0, 3).join(", ").toLowerCase()})` : ""}.`,
    tour: [`Today the plant burns ${mw(a.qh)} MW of fuel gas for heat, about ${fx(co2(a.qh / eta), 1)} kt of CO₂ a year, while the turbine exhaust leaves at ${fx(m.exhaust ? m.exhaust.ts : 480, 0)} °C and ${mw(a.qc)} MW goes to air. The grey clouds are the CO₂; the red plumes are heat thrown away.`,
      `${id} moves the reboiler onto exhaust heat. Fired heat drops to ${mw(o.qh)} MW, the exhaust leaves at ${fx(tStack, 0)} °C, and the second-law efficiency rises from ${fx(xa.psi * 100, 0)} to ${fx(xo.psi * 100, 0)} %. It avoids ${fx(o.econ.co2Year1 / 1000, 1)} kt CO₂e a year and returns ${money(o.econ.npv)} after tax.`,
      `${id} ranks ${rank === 1 ? "first" : "number " + rank} of four on the weighted decision matrix and has the highest NPV in ${rob.best} of ${rob.n} cases tested. Against the problem statement: ${maxFired <= target + 1 ? "the fired-heat cut is met at every throughput" : "the fired-heat cut is not met"}, the loop passes its design checks, and the NPV stays at ${money(o.low.npv)} with prices halved.`] };
}
// Operating range for the 3D model: the 12 off-design cases from Operate, reduced to what the model shows.
function opsData(id) {
  if (!(id === "S1" || id === "S2") || !OM || !OM.analyse) return null;
  const r = opData().range[id], o = m[id]; if (!r || !o) return null;
  const cases = {}, P = v => fx(v * 100, 0) + " %";
  r.cases.forEach(c => {
    const units = {};
    c.rows.forEach(x => { units[x.id] = { req: x.req, cap: x.cap, bypass: x.req > 1 ? x.bypass : 0, short: x.short, idle: x.req <= 1 }; });
    if (c.loop) c.loop.users.forEach(x => { units[x.id] = { req: x.req, cap: x.cap, bypass: x.req > 1 ? x.bypass : 0, short: x.short, idle: x.req <= 1, loopUser: true }; });
    const big = Object.entries(units).filter(([, u]) => !u.idle && u.short < 1).sort((a, b) => b[1].bypass - a[1].bypass)[0], L = c.loop, lines = [];
    lines.push([c.met, c.met ? "Every exchanger carries its duty" : `Exchangers fall ${mw(c.short)} MW short`, c.met ? "" : "The fired heater lights to make up the difference."]);
    lines.push([true, `Fired heat ${mw(c.fired)} MW for the whole plant`, `${mw(o.qh)} MW at the design point`]);
    if (L) {
      lines.push([L.whru.short < 1, L.whru.divert >= 0.02 ? `WHRU diverter sends ${P(L.whru.divert)} of the exhaust around the coil` : "All exhaust goes through the WHRU coil", `Stack ${fx(L.stack, 0)} °C; oil returns at ${fx(L.ret, 0)} °C`]);
      lines.push([L.maxFlux <= OM.OPS.heatFluxMax + 0.05, `Reboiler peak heat flux ${fx(L.maxFlux, 2)} kW/m²`, `Limit ${fx(OM.OPS.heatFluxMax, 2)} kW/m² (${fx((1 - L.maxFlux / OM.OPS.heatFluxMax) * 100, 1)} % margin)`]);
    }
    if (big && big[1].bypass >= 0.03) lines.push([true, `Largest bypass: ${big[0]} at ${P(big[1].bypass)}`, "Its control valve holds the outlet temperature."]);
    lines.push([true, `Air coolers ${mw(c.cooler)} MW`, c.coolerExtra > 1 ? `Includes ${mw(c.coolerExtra)} MW that the idle inlet heater cannot use in summer` : ""]);
    cases[`${c.f}|${c.season}|${c.clean ? 1 : 0}`] = { units, fired: c.fired, short: c.short, met: c.met, lines,
      loop: L ? { divert: L.whru.divert, short: L.whru.short, stack: L.stack, ret: L.ret } : null };
  });
  return { title: `${id} ${info(id)}`, cases, note: `Each exchanger is rated off-design with ε-NTU on its required area, without credit for spare area in the chosen shell. Fouled uses the TEMA allowances. ${r.met ? "All 12 cases meet duty." : "Some cases need fired make-up."}` };
}
// Build sequence for the 3D model: every new item with its installed cost, adding up to the option's capital.
const COLDKEY = { C1: "amr", C2: "reb", C3: "glr", C4: "glr", C5: "inh" };
function buildData(id) {
  if (!(id === "S1" || id === "S2")) return null;
  const o = m[id]; if (!o || !o.n) return null;
  const C = SF.COST, L = id === "S2" ? o.loop : null, cf = Math.min(3, Math.max(0.3, Number(inp.capexFactor) || 1)), F = 1.3 * 1.2 * cf;   // same factors as the model's capital
  const loopIds = new Set(L ? L.users.flatMap(r => r.ids) : []), xs = o.n.exchangers.filter(x => x.type === "recovery"), items = [];
  if (L) {
    items.push({ cost: L.costs.whru * F, eq: ["whru"], exhaust: true, focus: "whru", title: "WHRU on the turbine exhaust",
      text: `A finned-tube coil in one duct fed by both turbine exhausts, with a diverter damper. It cools the exhaust from ${fx(L.exhaustIn, 0)} to ${fx(L.exhaustOut, 0)} °C and heats oil from ${fx(L.ret, 0)} to ${fx(L.supply, 0)} °C, ${mw(L.Q)} MW. The two old turbine stacks come down.` });
    L.users.forEach((u, i) => { const key = COLDKEY[u.cold] || "reb";
      items.push({ cost: L.costs.users[i] * F, pulse: [key], tags: ["loop:" + u.id], focus: key, title: `${u.id}: oil-heated ${nm(u.cold, true).toLowerCase()}`,
        text: `A new oil-heated bundle so exhaust heat replaces fired heat: ${mw(u.duty)} MW, process side ${fx(u.coldIn, 0)} to ${fx(u.coldOut, 0)} °C.` }); });
    items.push({ cost: L.costs.pump * F, eq: ["pump"], focus: "pump", title: "P-01 hot-oil pump", text: `Moves ${fx(L.m3h, 0)} m³/h of oil around the loop on ${fx(o.pumpKw, 0)} kW of power.` });
    items.push({ cost: L.costs.allowance * F, eq: ["tank"], loop: true, focus: "tank", title: "Hot-oil piping, expansion tank, oil and controls",
      text: "The supply and return lines on the pipe rack, the TK-01 expansion tank, the oil fill and the loop controls, carried as a 25 % allowance on the loop equipment." });
  }
  xs.filter(x => (x.areaNew || 0) > 0 && !loopIds.has(x.id)).forEach(x => { const isNew = /^New/.test(o.status[x.id] || ""), direct = x.hot === "H6";
    items.push(Object.assign({ cost: (fin(x.costNew) ? x.costNew : E.exchangerInstalledCost(x.areaNew, C).cost) * F, focus: "ex:" + x.id,
      title: `${x.id}: ${direct ? "direct exhaust coil" : isNew ? "new exchanger" : "existing exchanger enlarged"}`,
      text: direct ? `A coil in the exhaust duct heating ${nm(x.cold).toLowerCase()} directly, ${mw(x.duty)} MW on ${fx(x.areaNew, 0)} m².`
        : `${nm(x.hot)} heats ${nm(x.cold).toLowerCase()}, ${mw(x.duty)} MW. ${isNew ? `${fx(x.areaNew, 0)} m² of new area and its tie-ins.` : `${fx(x.areaNew, 0)} m² added to the existing shell; the tie-ins are already there.`}` },
      isNew ? { eq: ["ex:" + x.id], unit: x.id } : { pulse: ["ex:" + x.id] })); });
  const sum = items.reduce((a, it) => a + it.cost, 0), gap = o.capex - sum;
  if (Math.abs(gap) > 1) items.push({ cost: gap, focus: null, title: "Not itemized", text: `The itemized costs differ from the model's capital by ${money(gap)}. Treat the itemized list as incomplete.` });
  return { id, total: o.capex, items, n: items.length,
    start: `The existing plant, with the ${id} equipment taken out. Duty readings stay hidden until the build is complete, because the heat balance only holds for the finished design. Each step adds one item at its installed cost, including ×1.3 installation and ×1.2 contingency.`,
    end: `${id} is built: ${money(o.capex)} installed (Class 5 estimate). It cuts fired heat from ${mw(m.base.qh)} to ${mw(o.qh)} MW${o.econ ? ` and returns ${money(o.econ.npv)} after tax` : ""}. Duty readings are back on.` };
}
function plant3dData(id) {
  const o = opt(id), d = netData(id), fired = {}, firedTag = {}, dutyMap = {}, names = {};
  d.streams.forEach(x => { dutyMap[x.id] = duty(x); names[x.id] = nm(x.id, true); });
  m.streams.forEach(x => { if (!(x.id in dutyMap)) dutyMap[x.id] = duty(x); if (!(x.id in names)) names[x.id] = nm(x.id, true); });
  d.units.filter(u => u.type === "heater").forEach(u => { fired[u.cold] = (fired[u.cold] || 0) + u.duty; firedTag[u.cold] = u.id; });
  const temps = {}; m.streams.forEach(x => { temps[x.id] = [x.ts, x.tt]; }); d.streams.forEach(x => { temps[x.id] = [x.ts, x.tt]; });
  const firedHot = d.units.filter(u => u.type === "heater" && u.cold !== "C4" && u.cold !== "C5").reduce((a, u) => a + u.duty, 0);
  const L = o && o.loop, e = o && o.econ;
  const summary = id === "A" ? `Today the plant burns ${mw(m.base.qh)} MW of fuel gas for heat and rejects ${mw(m.base.qc)} MW to air.` :
    `${id} cuts fired heat from ${mw(m.base.qh)} to ${mw(o.qh)} MW${e ? `, returns ${money(e.npv)} after tax and pays back in ${fin(e.payback) ? fx(e.payback, 1) + " years" : "more than the project life"}` : ""}.`;
  let trip = null;
  if (id === "S2" && L && OM && OM.trip) { trip = {}; Object.keys(OM.TRIP_MODES).forEach(k => { const r = OM.trip(m, k); if (r) trip[k] = r; }); if (!Object.keys(trip).length) trip = null; }
  const why = id !== "A" && !plant3dData.inner ? whyInfo(id) : null;
  let todayData = null; if (why) { plant3dData.inner = true; try { todayData = plant3dData("A"); } finally { plant3dData.inner = false; } }
  return { why, today: todayData, rebTag: L ? shellName(allUnits(id).find(u => u.viaLoop && u.cold === "C2")) : "", ops: plant3dData.inner ? null : opsData(id), build: plant3dData.inner ? null : buildData(id), loopIds: L ? L.users.flatMap(r => r.ids) : [], exergy: { stack: exergy(id).parts.stack }, id, title: info(id), caption: `${id === "A" ? "Today's plant" : id + " " + info(id)}  ·  Heat Recovery ${APP_VERSION}`, heater: !!inp.inletHeater, s2: id === "S2", units: d.units, fired, firedTag, firedHot, firedBase: m.base.qh, firedTotal: o ? o.qh : m.base.qh, duty: dutyMap, names, temps, summary,
    capacity: inp.capacity, vol: volFmt(inp.capacity), volDay: isBoe() ? `about ${fx(inp.capacity * 1000 / BOE, 0)} barrels of oil equivalent` : `about ${fx(inp.capacity * 0.0283, 1)} million cubic metres of gas`, acid: inp.acidGasPct, acidKmolH: m.derived.acidKmolH,
    loop: L ? { exOut: L.exhaustOut, pumpKw: o.pumpKw, supply: L.supply, ret: L.ret, m3h: L.m3h, dp: OM.OPS.loopDp, eff: OM.OPS.pumpEff, rho: OM.OPS.oilRho, allowance: L.costs ? L.costs.allowance : 0 } : null, trip };
}
function p3Save(name, blob) {
  const rd = new FileReader();
  rd.onload = () => { const b64 = String(rd.result).split(",")[1];
    window.nativeApp.saveFile(name, b64, "base64").then(r => { if (r && r.saved) toast(`Saved to ${r.path}.`); }, () => toast("Could not save the file.")); };
  rd.readAsDataURL(blob);
}
function designData() {
  const n = (($("d-name") && $("d-name").value) || "").trim(), title = n || "Your design";
  return { mode: "design", id: "design", title, caption: `${title}, Heat Recovery ${APP_VERSION}`,
    blocks: des.blocks.filter(b => b.type !== "note").map(b => { const g = geom(b); return { id: b.id, type: b.type, label: b.label || "", cx: g.cx, cy: g.cy, lines: blines(b).map(l => l.s) }; }),
    edges: des.edges.map(e => ({ id: e.id, from: e.from, to: e.to, kind: e.kind, label: e.label || "" })) };
}
function p3Draw() {
  if (!window.Plant3D) return;
  if (!(m && vis("model") && ui.mview === "live")) { Plant3D.hide(); return; }
  const id = sel, name = id === "A" ? "Today's plant" : `${id} ${info(id)}`, dz = p3src === "design";
  document.querySelectorAll("[data-p3src]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.p3src === p3src)));
  $("p3-key").hidden = dz; $("p3-key-d").hidden = !dz;
  const dd = dz ? designData() : null;
  $("p3-title").textContent = dz ? `${dd.title}, from the Designer` : name;
  document.querySelectorAll("[data-p3why]").forEach(b => { b.textContent = `Why ${id === "A" ? m.recommended.id : id}`; });
  document.querySelectorAll("[data-p3build]").forEach(b => { b.textContent = `Build ${id === "S1" ? "S1" : "S2"}`; });
  Plant3D.hooks({ say: t => toast(t), save: p3Save });
  if (dz && !dd.blocks.length) { Plant3D.hide(); $("p3").querySelectorAll(".p3-msg").forEach(x => x.remove()); }
  const err = Plant3D.show($("p3"), $("p3-bar"), dz ? dd : plant3dData(id));
  if (dz && !dd.blocks.length) toast("The Designer drawing is empty. Add units in the Designer, then come back.");
  if (err) $("p3").innerHTML = `<div class="p3-msg">${esc(err)} The flowsheet shows the same process.</div>`;
}
function drawDesigner() {
  if (!desSeen && !des.blocks.length) { desSeen = true; loadDesign(plantDesign(sel), `A copy of ${sel === "A" ? "today's plant" : sel} to change. Start from a blank page to draw your own.`); return; }
  const r = pfdMarkup(des, { sel: dsel, from: connectMode ? connectFrom : null, minW: 760, minH: 440, px: "d" });
  const wrap = $("d-wrap"); wrap.innerHTML = r.svg; wrap.classList.add("edit");
  $("d-connect").setAttribute("aria-pressed", String(connectMode));
  const sv = $("d-saved"); sv.innerHTML = savedDes.length ? savedDes.map((x, i) => `<option value="${i}">${esc(x.name)}</option>`).join("") : `<option value="">No saved designs</option>`;
}
function connRule(fromId, toId, kind, ignoreId, dd) {
  dd = dd || des;
  const A = dd.blocks.find(b => b.id === fromId), B = dd.blocks.find(b => b.id === toId);
  if (!A || !B) return "Pick two units.";
  if (A.id === B.id) return "A unit can't send a stream to itself.";
  if (A.type === "note" || B.type === "note") return "Notes can't be connected.";
  if (B.type === "feed") return "A feed can't receive a stream. Start the stream from the feed instead.";
  if (A.type === "product") return "A product is an end point. It can't send a stream on.";
  if (kind === "heat" && [A.type, B.type].some(t => t === "feed" || t === "product" || t === "stack")) return "Recovered heat has to pass between two process units.";
  if (kind === "fuel" && !["heater", "reboiler", "turbine"].includes(B.type)) return "Fuel can only go to a fired heater, a reboiler or a turbine.";
  if (dd.edges.some(e => e.id !== ignoreId && e.from === A.id && e.to === B.id && e.kind === kind)) return "These units are already joined by that kind of stream.";
  return null;
}
function designIssues() {
  const out = [];
  des.blocks.forEach(b => {
    if (b.type === "note") return;
    const ins = des.edges.filter(e => e.to === b.id).length, outs = des.edges.filter(e => e.from === b.id).length;
    if (!ins && !outs) out.push(`${b.label} is not connected.`);
    else if (b.type === "feed" && !outs) out.push(`${b.label} has no outlet.`);
    else if (b.type === "product" && !ins) out.push(`${b.label} has no inlet.`);
  });
  return out;
}
function drawProps() {
  const p = $("d-props");
  if (dsel && dsel.kind === "b") { const b = des.blocks.find(x => x.id === dsel.id); if (!b) { dsel = null; return drawProps(); }
    p.innerHTML = `<h3>Unit</h3><label for="pp-label">Name</label><input id="pp-label" data-pp="label" value="${esc(b.label)}"><label for="pp-type">Type</label><select id="pp-type" data-pp="type">${TYPES.map(t => `<option value="${t[0]}"${t[0] === b.type ? " selected" : ""}>${t[1]}</option>`).join("")}</select><label for="pp-note">Notes, one per line</label><textarea id="pp-note" data-pp="note" placeholder="e.g. duty 5.9 MW">${esc(b.note || "")}</textarea><label for="pp-w">Width</label><input id="pp-w" type="range" data-pp="w" min="110" max="300" step="10" value="${b.w}"><div class="row" style="margin-top:10px"><button type="button" class="btn" data-pact="dup">Duplicate</button><button type="button" class="btn" data-pact="del">Delete</button></div>`; return; }
  if (dsel && dsel.kind === "e") { const e = des.edges.find(x => x.id === dsel.id); if (!e) { dsel = null; return drawProps(); }
    p.innerHTML = `<h3>Stream</h3><label for="pp-elabel">Label</label><input id="pp-elabel" data-pe="label" value="${esc(e.label || "")}"><label for="pp-kind">Type</label><select id="pp-kind" data-pe="kind">${Object.entries(KINDS).map(([k, v]) => `<option value="${k}"${k === e.kind ? " selected" : ""}>${v}</option>`).join("")}</select><label for="pp-off">Offset</label><input id="pp-off" type="range" data-pe="off" min="-40" max="40" step="2" value="${Number(e.off) || 0}"><div class="row" style="margin-top:10px"><button type="button" class="btn" data-pact="flip">Reverse</button><button type="button" class="btn" data-pact="del">Delete</button></div>`; return; }
  const iss = designIssues();
  p.innerHTML = `<h3>${connectMode ? "Connect" : "Edit"}</h3><p>${connectMode ? (connectFrom ? "Now tap the unit the stream goes to." : "Tap the unit the stream starts from.") : "Tap a unit or stream to edit it. Drag units to move them."}</p><p>${des.blocks.length} units, ${des.edges.length} streams</p>` +
    (iss.length ? `<h3 style="margin-top:12px">To check</h3>${iss.slice(0, 6).map(x => `<p>${esc(x)}</p>`).join("")}` : des.blocks.length ? `<p>Every unit is connected.</p>` : "");
}
function pushUndo() { undoStack.push(JSON.stringify(des)); if (undoStack.length > 60) undoStack.shift(); }
function changed() { savePfd(); drawDesigner(); }
function loadDesign(d, msg) { pushUndo(); des = JSON.parse(JSON.stringify(d)); des.blocks.forEach(b => { if (b.sub) { b.note = b.sub.map(x => x.s).join("\n"); delete b.sub; } }); dsel = null; connectFrom = null; changed(); drawProps(); $("d-msg").textContent = msg || ""; }
function svgPoint(ev) { const sv = $("d-wrap").querySelector("svg"); const pt = sv.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY; const p2 = pt.matrixTransform(sv.getScreenCTM().inverse()); return { x: p2.x, y: p2.y }; }
function addBlock(type) {
  pushUndo(); const lab = (TYPES.find(t => t[0] === type) || [type, "Unit"])[1];
  const ref = dsel && dsel.kind === "b" ? des.blocks.find(b => b.id === dsel.id) : null;
  let x = ref ? ref.x + ref.w + 50 : 40 + (des.blocks.length % 5) * 190, y = ref ? ref.y : 40 + Math.floor(des.blocks.length / 5) % 4 * 140;
  const b = { id: uid("b"), type, label: lab, note: "", x, y, w: 160 }; des.blocks.push(b);
  if (ref && !connectMode && !connRule(ref.id, b.id, $("d-kind").value)) des.edges.push({ id: uid("e"), from: ref.id, to: b.id, kind: $("d-kind").value, label: "", off: 0 });
  dsel = { kind: "b", id: b.id }; changed(); drawProps();
}
function delSel() {
  if (!dsel) return; pushUndo();
  if (dsel.kind === "b") { des.blocks = des.blocks.filter(b => b.id !== dsel.id); des.edges = des.edges.filter(e => e.from !== dsel.id && e.to !== dsel.id); }
  else des.edges = des.edges.filter(e => e.id !== dsel.id);
  dsel = null; changed(); drawProps();
}
function resolvedStyle() {
  const cs = getComputedStyle(document.documentElement), v = n => cs.getPropertyValue(n).trim() || "#000";
  const c = { ink: v("--ink"), mute: v("--mute"), panel: v("--panel"), soft: v("--soft"), line: v("--line"), rec: v("--rec"), steel: v("--steel"), flame: v("--flame"), sel: v("--sel"), stack: v("--stack") };
  let fonts = ""; try { fonts = [...document.querySelectorAll("style")].map(x => x.textContent).find(t => t.includes("@font-face")) || ""; } catch (e) { fonts = ""; }
  return `<style>${fonts}text{font-family:Barlow,"Segoe UI",Arial,sans-serif;fill:${c.ink}}text.m,.elt{fill:${c.mute}}.pb rect.bx{fill:none}.pb .e{fill:${c.panel};stroke:${c.ink};stroke-width:1.5;stroke-linejoin:round}.pb .e.d{fill:none;stroke-width:1}.ed{fill:none;stroke-width:1.8}.ed.gas{stroke:${c.ink}}.ed.liquid{stroke:${c.steel}}.ed.heat{stroke:${c.rec};stroke-width:2;stroke-dasharray:7 4}.ed.utility{stroke:${c.mute};stroke-dasharray:5 4;stroke-width:1.5}.ed.fuel{stroke:${c.flame};stroke-dasharray:3 3}.ehit{display:none}.elab rect{fill:${c.sel};stroke:${c.rec}}.mk-gas{fill:${c.ink}}.mk-liquid{fill:${c.steel}}.mk-heat{fill:${c.rec}}.mk-utility{fill:${c.mute}}.mk-fuel{fill:${c.flame}}</style>`.replace(/var\(--flame\)/g, c.flame).replace(/var\(--steel\)/g, c.steel);
}
function exportSvgString() {
  const r = pfdMarkup(des, { minW: 600, minH: 300 });
  const bg = getComputedStyle(document.documentElement).getPropertyValue("--panel").trim() || "#fff";
  const fix = s => s.replace(/var\(--flame\)/g, getComputedStyle(document.documentElement).getPropertyValue("--flame").trim()).replace(/var\(--steel\)/g, getComputedStyle(document.documentElement).getPropertyValue("--steel").trim()).replace(/var\(--rec\)/g, getComputedStyle(document.documentElement).getPropertyValue("--rec").trim()).replace(/var\(--stack\)/g, getComputedStyle(document.documentElement).getPropertyValue("--stack").trim()).replace(/var\(--mute\)/g, getComputedStyle(document.documentElement).getPropertyValue("--mute").trim());
  return { W: r.W, H: r.H, svg: fix(r.svg.replace("<defs>", `${resolvedStyle()}<rect width="100%" height="100%" fill="${bg}"/><defs>`)) };
}
function saveOut(name, payload, msgEl) {
  const say = t => { if (msgEl) msgEl.textContent = t; else if (t) toast(t); };
  const go = (data, enc) => window.nativeApp.saveFile(name, data, enc).then(r => say(r && r.saved ? `Saved to ${r.path}` : ""), () => say("Saving failed."));
  if (payload instanceof Blob) { const fr = new FileReader(); fr.onload = () => go(String(fr.result).split(",")[1], "base64"); fr.readAsDataURL(payload); } else go(payload, "utf8");
}
function exportDesign(kind) {
  const msg = $("d-msg"), base = (($("d-name").value || "").trim() || "process-flow").replace(/[^\w\- ]+/g, "").replace(/\s+/g, "-").toLowerCase() || "process-flow";
  if (kind === "json") return saveOut(base + ".json", JSON.stringify({ app: "Heat Recovery", kind: "process-flow", version: 1, design: des }, null, 2), msg);
  const x = exportSvgString();
  if (kind === "svg") return saveOut(base + ".svg", x.svg, msg);
  const img = new Image(), sc = 2;
  img.onload = () => { const c = document.createElement("canvas"); c.width = x.W * sc; c.height = x.H * sc; const g = c.getContext("2d"); g.scale(sc, sc); g.drawImage(img, 0, 0, x.W, x.H); c.toBlob(bl => bl ? saveOut(base + ".png", bl, msg) : (msg.textContent = "Could not draw the image."), "image/png"); };
  img.onerror = () => { msg.textContent = "Could not draw the image."; };
  img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(x.svg);
}

$("pal").innerHTML = TYPES.map(([t, l]) => `<button type="button" data-add="${t}"><svg viewBox="0 0 24 24"><path d="${ICON[t]}"/></svg>${l}</button>`).join("");
document.addEventListener("click", ev => {
  const t = ev.target;
  const a = t.closest("[data-add]"); if (a) { addBlock(a.dataset.add); return; }
  if (t.closest("#d-3d")) { p3src = "design"; modelView("live"); openDoc("model"); return; }
  if (t.closest("[data-p3src]")) { p3src = t.closest("[data-p3src]").dataset.p3src; savePfd(); p3Draw(); return; }
  if (t.closest("#d-connect")) { connectMode = !connectMode; connectFrom = null; drawDesigner(); drawProps(); return; }
  if (t.closest("#d-undo")) { if (undoStack.length) { des = JSON.parse(undoStack.pop()); dsel = null; savePfd(); drawDesigner(); drawProps(); } return; }
  if (t.closest("#d-del")) { delSel(); return; }
  const pa = t.closest("[data-pact]");
  if (pa) { const act = pa.dataset.pact;
    if (act === "del") delSel();
    else if (act === "flip") { const e = des.edges.find(x => x.id === dsel.id); if (e) { const why = connRule(e.to, e.from, e.kind, e.id); if (why) $("d-msg").textContent = "Not allowed: " + why; else { pushUndo(); [e.from, e.to] = [e.to, e.from]; changed(); } } }
    else if (act === "dup") { const b = des.blocks.find(x => x.id === dsel.id); if (b) { pushUndo(); const c = { ...b, id: uid("b"), x: b.x + 30, y: b.y + 30 }; des.blocks.push(c); dsel = { kind: "b", id: c.id }; changed(); drawProps(); } }
    return; }
  if (t.closest("#d-save")) { const n = ($("d-name").value || "").trim() || `Design ${savedDes.length + 1}`; savedDes = savedDes.filter(x => x.name !== n); savedDes.push({ name: n, design: JSON.parse(JSON.stringify(des)) }); if (savedDes.length > 20) savedDes.shift(); savePfd(); drawDesigner(); $("d-saved").value = String(savedDes.length - 1); $("d-msg").textContent = `Saved "${n}" in this app.`; return; }
  if (t.closest("#d-load")) { const x = savedDes[Number($("d-saved").value)]; if (x) { loadDesign(x.design, `Opened "${x.name}".`); $("d-name").value = x.name; } return; }
  if (t.closest("#d-remove")) { const i = Number($("d-saved").value); if (savedDes[i]) { const n = savedDes[i].name; savedDes.splice(i, 1); savePfd(); drawDesigner(); $("d-msg").textContent = `Removed "${n}".`; } return; }
  const ex = t.closest("[data-dexp]"); if (ex) { exportDesign(ex.dataset.dexp); return; }
});
document.addEventListener("change", ev => {
  const t = ev.target;
  if (t.id === "d-tpl" && t.value) { if (t.value === "blank") loadDesign({ blocks: [], edges: [] }, "Blank page. Undo brings back your previous design."); else loadDesign(plantDesign(t.value), `Loaded ${t.value === "A" ? "today's plant" : t.value}. Undo brings back your previous design.`); t.value = ""; return; }
  if (t.id === "d-kind" && dsel && dsel.kind === "e") { const e = des.edges.find(x => x.id === dsel.id); if (e) { const why = connRule(e.from, e.to, t.value, e.id); if (why) { $("d-msg").textContent = "Not allowed: " + why; t.value = e.kind; } else { pushUndo(); e.kind = t.value; changed(); drawProps(); } } return; }
  if (t.id === "d-import" && t.files && t.files[0]) {
    const fr = new FileReader();
    fr.onload = () => { try { const j = JSON.parse(String(fr.result)); const d = j.design || j; if (!Array.isArray(d.blocks) || !Array.isArray(d.edges)) throw new Error("x");
      const clean = { blocks: d.blocks.filter(b => b && b.id != null && fin(Number(b.x)) && fin(Number(b.y))).map(b => ({ id: String(b.id), type: String(b.type || "note"), label: String(b.label || "Unit").slice(0, 60), note: String(b.note || (b.sub ? b.sub.map(x => x.s).join("\n") : "")).slice(0, 300), x: Number(b.x), y: Number(b.y), w: Math.min(300, Math.max(110, Number(b.w) || 160)) })), edges: d.edges.filter(e => e && e.from != null && e.to != null).map(e => ({ id: String(e.id || uid("e")), from: String(e.from), to: String(e.to), kind: KINDS[e.kind] ? e.kind : "gas", label: String(e.label || "").slice(0, 60), off: Number(e.off) || 0 })) };
      loadDesign(clean, `Opened ${t.files[0].name}.`); } catch (e) { $("d-msg").textContent = "That file is not a Heat Recovery design."; } t.value = ""; };
    fr.readAsText(t.files[0]); }
});
document.addEventListener("input", ev => {
  const t = ev.target;
  if (t.dataset && t.dataset.pp && dsel && dsel.kind === "b") { const b = des.blocks.find(x => x.id === dsel.id); if (!b) return; if (!t.dataset.u) { pushUndo(); t.dataset.u = "1"; } b[t.dataset.pp] = t.dataset.pp === "w" ? Number(t.value) : t.value; changed(); }
  if (t.dataset && t.dataset.pe && dsel && dsel.kind === "e") { const e = des.edges.find(x => x.id === dsel.id); if (!e) return;
    if (t.dataset.pe === "kind") { const why = connRule(e.from, e.to, t.value, e.id); if (why) { $("d-msg").textContent = "Not allowed: " + why; t.value = e.kind; return; } }
    if (!t.dataset.u) { pushUndo(); t.dataset.u = "1"; } e[t.dataset.pe] = t.dataset.pe === "off" ? Number(t.value) : t.value; changed(); }
});
const dwrap = $("d-wrap");
dwrap.addEventListener("pointerdown", ev => {
  const bEl = ev.target.closest("[data-bid]"), eEl = ev.target.closest("[data-eid]");
  if (bEl) { const id = bEl.getAttribute("data-bid");
    if (connectMode) {
      if (!connectFrom) { const B0 = des.blocks.find(b => b.id === id); if (B0 && B0.type === "product") $("d-msg").textContent = "A product is an end point. It can't send a stream on."; else if (B0 && B0.type === "note") $("d-msg").textContent = "Notes can't be connected."; else { connectFrom = id; $("d-msg").textContent = ""; } }
      else { const why = connRule(connectFrom, id, $("d-kind").value); if (why) { $("d-msg").textContent = "Not allowed: " + why; } else { pushUndo(); const rev = des.edges.find(f => f.from === id && f.to === connectFrom); if (rev && !rev.off) rev.off = -22; const e = { id: uid("e"), from: connectFrom, to: id, kind: $("d-kind").value, label: "", off: rev ? 22 : 0 }; des.edges.push(e); connectFrom = null; dsel = { kind: "e", id: e.id }; savePfd(); $("d-msg").textContent = ""; } }
      drawDesigner(); drawProps(); return; }
    dsel = { kind: "b", id }; const b = des.blocks.find(x => x.id === id), p = svgPoint(ev);
    drag = { id, dx: p.x - b.x, dy: p.y - b.y, moved: false, snap: JSON.stringify(des) };
    try { dwrap.setPointerCapture(ev.pointerId); } catch (e) { }
    drawDesigner(); drawProps(); ev.preventDefault(); return; }
  if (eEl) { dsel = { kind: "e", id: eEl.getAttribute("data-eid") }; const e = des.edges.find(x => x.id === dsel.id); if (e) $("d-kind").value = e.kind; drawDesigner(); drawProps(); return; }
  if (ev.target.closest("svg")) { dsel = null; connectFrom = null; drawDesigner(); drawProps(); }
});
dwrap.addEventListener("pointermove", ev => {
  if (!drag) return; const b = des.blocks.find(x => x.id === drag.id); if (!b) return; const p = svgPoint(ev);
  const nx = Math.max(0, Math.round((p.x - drag.dx) / 5) * 5), ny = Math.max(0, Math.round((p.y - drag.dy) / 5) * 5);
  if (nx !== b.x || ny !== b.y) { if (!drag.moved) { undoStack.push(drag.snap); drag.moved = true; } b.x = nx; b.y = ny; drawDesigner(); }
});
const endDrag = () => { if (drag) { if (drag.moved) savePfd(); drag = null; } };
dwrap.addEventListener("pointerup", endDrag); dwrap.addEventListener("pointercancel", endDrag);
document.addEventListener("keydown", ev => {
  if (!vis("des")) return;
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test((ev.target.tagName || ""));
  if (!typing && (ev.key === "Delete" || ev.key === "Backspace") && dsel) { ev.preventDefault(); delSel(); }
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "z" && !typing) { ev.preventDefault(); $("d-undo").click(); }
  if (ev.key === "Escape") { connectMode = false; connectFrom = null; drawDesigner(); drawProps(); }
});

