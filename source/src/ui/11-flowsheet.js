/* ---------------- flowsheet: engineering symbols, numbered streams and live values, for every option ---------------- */
const FS = { W: 1290, H: 838 };
const fsW = id => id === "S2" && m.S2.loop ? 1290 : 1086;   // without the oil loop the sheet is narrower
const TSTOPS = [[0, 44, 90, 160], [.12, 63, 176, 201], [.25, 242, 209, 58], [.44, 240, 138, 36], [1, 200, 16, 46]];
// The temperature scale of the 3D tour, 0 to 480 °C.
function tempCol(t) { const f = Math.max(0, Math.min(1, t / 480)); for (let i = 1; i < TSTOPS.length; i++) { const a = TSTOPS[i - 1], b = TSTOPS[i]; if (f <= b[0]) { const k = (f - a[0]) / (b[0] - a[0]); return `rgb(${[1, 2, 3].map(j => Math.round(a[j] + k * (b[j] - a[j]))).join(",")})`; } } return "rgb(200,16,46)"; }

function flowsheetSvg(id, o = {}) {
  const s2 = id === "S2" && !!m.S2.loop, by = Object.fromEntries(streamList(id).map(s => [s.no, s])), nd = netData(id), U = nd.units, L = s2 ? m.S2.loop : null, P = s2 ? pipe() : null;
  const rec = (h, c) => U.find(u => u.type === "recovery" && u.hot === h && u.cold === c), heat = c => U.find(u => u.type === "heater" && u.cold === c), cool = h => U.find(u => u.type === "cooler" && u.hot === h);
  const c5 = m.streams.some(s => s.id === "C5"), xe = U.find(u => u.type === "recovery" && u.cold === "C5"), fromH1 = xe && xe.hot === "H1", fromH2 = xe && xe.hot === "H2", isNew = u => !!u && /^New/.test(u.status || "");
  const mode = o.colour || ui.fscol, vals = o.vals ?? ui.fsnum, pipes = [], syms = [], nums = [], sel_ = o.sel === undefined ? obj : o.sel, warn = o.warn || {};
  const T = (x, y, t, a = "", z = 11) => `<text x="${x}" y="${y}" font-size="${z}"${a}>${t}</text>`, mid = ' text-anchor="middle"', end = ' text-anchor="end"', B = ' font-weight="600"';
  /* ---- pipes: stream number, service, points, new or existing ---- */
  const pipeL = (no, svc, pts, k = {}) => pipes.push({ no, svc, pts, isNew: !!k.n, arrow: k.arrow !== false, dash: k.dash, at: k.at, obj: k.obj || (no ? `st:${no}` : ""), key: k.key, val: k.val });
  /* ---- symbols ---- */
  const wrap = (key, isN, body, tip) => { const ob = parseObj(key), on = sameObj(sel_, ob); syms.push(`<g class="o${isN ? "" : " old"}${on ? " on" : ""}" data-obj="${esc(key)}" tabindex="0" role="button" aria-label="${esc(tip)}" data-tip="${esc(tip)}">${body}${warn[key] ? `<path d="M${warn[key][0]} ${warn[key][1]}l6 10.5h-12z" fill="${warn[key][2] === "bad" ? "var(--bad)" : "#e8a200"}" stroke="#000" stroke-width=".7"/><path d="M${warn[key][0]} ${warn[key][1] + 4}v3.2" stroke="#000" stroke-width="1.3"/>` : ""}</g>`); };
  const xch = (x, y, r) => `<circle class="e" cx="${x}" cy="${y}" r="${r}"/><path class="e d" d="M${x - r} ${y}h${r * .45}l${r * .3} ${-r * .55}l${r * .5} ${r * 1.1}l${r * .3} ${-r * .55}h${r * .45}"/>`;
  const fan = (x, y) => `<rect class="e" x="${x - 17}" y="${y - 6.5}" width="34" height="13"/><path class="e d" d="M${x - 17} ${y}l4 -4l5 8l5 -8l5 8l5 -8l5 8l5 -4M${x} ${y + 6.5}v5"/><path class="e d" d="M${x} ${y + 12}c-4 -4 -11 -3 -12 0c1 3 8 4 12 0c4 -4 11 -3 12 0c-1 3 -8 4 -12 0z"/>`;
  const col = (x, y1, y2, w) => { const h = w * .28; let t = ""; for (let i = 1; i < 6; i++) { const y = y1 + h + (y2 - y1 - 2 * h) * i / 6; t += `M${x - w / 2} ${y.toFixed(1)}h${w}`; } return `<path class="e" d="M${x - w / 2} ${y1 + h}a${w / 2} ${h} 0 0 1 ${w} 0V${y2 - h}a${w / 2} ${h} 0 0 1 ${-w} 0z"/><path class="e d" stroke-dasharray="5 3" d="${t}"/>`; };
  const drum = (x, y, w, h) => `<path class="e" d="M${x - w / 2 + 6} ${y - h / 2}h${w - 12}a6 ${h / 2} 0 0 1 0 ${h}h${12 - w}a6 ${h / 2} 0 0 1 0 ${-h}z"/><path class="e d" d="M${x - w / 2 + 6} ${y - h / 2}v${h}M${x + w / 2 - 6} ${y - h / 2}v${h}"/>`;
  const comp = (x, y, flip) => `<path class="e" d="${flip ? `M${x - 14} ${y - 9}L${x + 14} ${y - 17}V${y + 17}L${x - 14} ${y + 9}z` : `M${x - 14} ${y - 17}L${x + 14} ${y - 9}V${y + 9}L${x - 14} ${y + 17}z`}"/>`;
  const fire = (x, y, w, h) => `<rect class="e" x="${x - w / 2}" y="${y - h / 2}" width="${w}" height="${h}"/><path class="e d" d="M${x - w / 2} ${y}h${w * .2}l${w * .12} ${-h * .25}l${w * .24} ${h * .5}l${w * .12} ${-h * .25}h${w * .32}"/><path class="e d" d="M${x} ${y + h / 2 + 8}c-4 -3 -3 -6 0 -8c3 2 4 5 0 8z"/>`;
  const stk = (x, y1, y2, w) => `<path class="e" d="M${x - w / 2} ${y2}L${x - w / 2 + 1.5} ${y1}h${w - 3}L${x + w / 2} ${y2}z"/>`;
  const pump = (x, y) => `<path class="e" d="M${x - 7} ${y + 9}l-6 9h26l-6 -9z"/><circle class="e" cx="${x}" cy="${y}" r="12"/><path class="e" d="M${x + 2} ${y - 12}h15v7h-6"/>`;
  const name = (x, y, a, b, k = mid, z = 11.5) => T(x, y, esc(a), k + B, z) + (b ? T(x, y + 12, esc(b), k, 10.5) : "");
  const kw = u => u ? `${fx(u.duty, 0)} kW` : "";

  /* ---- gas path ---- */
  const yG = 222; let xIn = 122;
  wrap("eq:SEP", false, drum(80, yG, 72, 30) + name(80, yG + 30, "Inlet separator"), "Inlet separator");
  pipeL(0, "gas", [[2, yG], [44, yG]], {});
  if (xe) {
    pipeL(1, "gas", [[98, yG - 15], [98, yG - 32], [134, yG - 32], [134, yG], [155, yG]], { n: isNew(xe), at: [116, yG - 32], val: 1 });
    wrap("unit:" + xe.id, isNew(xe), xch(173, yG, 18) + name(166, yG + 33, xe.id, kw(xe), end), `${xe.id}, inlet gas preheater, ${kw(xe)}`);
    pipeL(2, "gas", [[191, yG], [246, yG]], { n: isNew(xe), at: [217, yG] });
    wrap("eq:FIH", false, fire(264, yG, 34, 34) + T(264, yG + 41, "Inlet heater", mid, 10.5) + T(264, yG + 53, "(standby)", mid, 10.5), "Fired inlet gas heater, on standby");
    pipeL(0, "gas", [[281, yG], [338, yG]], { obj: "st:2" });
  } else if (c5) {
    const f = heat("C5"); pipeL(1, "gas", [[98, yG - 15], [98, yG - 32], [150, yG - 32], [150, yG], [195, yG]], { at: [150, yG - 14] });
    if (f) wrap("unit:" + f.id, false, fire(213, yG, 36, 36) + name(213, yG + 42, `${f.id} inlet gas heater`, kw(f)), `${f.id}, fired inlet gas heater, ${kw(f)}`); else wrap("eq:FIH", false, fire(213, yG, 36, 36), "Inlet gas heater");
    pipeL(2, "gas", [[231, yG], [338, yG]], { at: [286, yG] });
  } else pipeL(0, "gas", [[98, yG - 15], [98, yG - 32], [150, yG - 32], [150, yG], [338, yG]], {});
  void xIn;
  wrap("eq:KI", false, comp(352, yG) + T(fromH1 ? 346 : 354, yG + 32, "Inlet", fromH1 ? mid : end, 10.5) + T(fromH1 ? 346 : 354, yG + 44, "compressor", fromH1 ? mid : end, 10.5), "Inlet compressor"); syms.push(`<path d="M366 ${yG}h28" stroke="var(--sv-old)" stroke-width="2.4"/>`);
  wrap("eq:GTI", false, comp(408, yG, true) + T(410, yG + 32, "Turbine", mid, 10.5), "Gas turbine that drives the inlet compressor");
  const ac1 = cool("H1"), yA = 312;
  if (fromH1) {
    pipeL(3, "gas", [[360, yG - 11], [360, 148], [173, 148], [173, yG - 18]], { n: isNew(xe), at: [262, 148] });
    pipeL(4, "gas", [[173, yG + 18], [173, yA], [433, yA]], { n: isNew(xe), at: [300, yA] });
  } else pipeL(3, "gas", [[360, yG + 11], [360, yA], [433, yA]], { at: [396, yA] });
  if (ac1) wrap("unit:" + ac1.id, false, fan(450, yA) + name(450, yA + 32, ac1.id, kw(ac1)), `${ac1.id}, inlet gas aftercooler, ${kw(ac1)}`);
  pipeL(15, "gas", [[467, yA], [497, yA], [497, 356], [526, 356]], { at: [497, 337] });
  wrap("eq:CON", false, col(540, 212, 376, 28) + T(540, 193, "Amine", mid, 10.5) + T(540, 205, "contactor", mid, 10.5), "Amine contactor");
  pipeL(0, "gas", [[554, 222], [632, 222], [632, 356], [686, 356]], {}); syms.push(T(660, 371, "sweet gas", mid + ' class="m"', 10));
  wrap("eq:DEH", false, col(700, 212, 376, 28) + T(700, 193, "Glycol", mid, 10.5) + T(700, 205, "contactor", mid, 10.5), "Glycol contactor, dehydration");
  pipeL(0, "gas", [[714, 222], [838, 222]], {}); syms.push(T(786, 216, "dry gas", mid + ' class="m"', 10));
  wrap("eq:KS", false, comp(852, yG) + T(852, yG + 32, "Sales", end, 10.5) + T(852, yG + 44, "compressor", end, 10.5), "Sales compressor"); syms.push(`<path d="M866 ${yG}h28" stroke="var(--sv-old)" stroke-width="2.4"/>`);
  wrap("eq:GTS", false, comp(908, yG, true) + T(910, yG + 32, "Turbine", mid, 10.5), "Gas turbine that drives the sales compressor");
  const ac2 = cool("H2");
  if (fromH2) {
    pipeL(16, "gas", [[860, yG - 11], [860, 62], [173, 62], [173, yG - 18]], { n: isNew(xe), at: [500, 62] });
    pipeL(17, "gas", [[173, yG + 18], [173, 398], [824, 398], [824, yA], [925, yA]], { n: isNew(xe), at: [300, 398] });
  } else pipeL(16, "gas", [[860, yG + 11], [860, yA], [925, yA]], { at: [892, yA] });
  if (ac2) wrap("unit:" + ac2.id, false, fan(942, yA) + name(942, yA + 32, ac2.id, kw(ac2)), `${ac2.id}, sales gas aftercooler, ${kw(ac2)}`);
  pipeL(18, "gas", [[959, yA], [1006, yA]], { at: [981, yA] }); syms.push(T(1010, yA + 4, "Sales gas", B, 11));

  /* ---- glycol regeneration ---- */
  const e4 = rec("H5", "C3"), ac5 = cool("H5"), f4 = heat("C4");
  if (by[26]) {
    pipeL(26, "gly", [[700, 376], [700, 428], [745, 428]], { at: [700, fromH2 ? 413 : 404] });
    if (e4) wrap("unit:" + e4.id, false, xch(760, 428, 15) + name(746, 451, e4.id, "", end), `${e4.id}, lean and rich glycol exchanger, ${kw(e4)}`);
    pipeL(27, "gly", [[775, 428], [843, 428]], { at: [812, 428] });
    wrap("eq:STL", false, col(855, 396, 462, 22) + T(872, 410, "Glycol still", "", 10.5), "Glycol still");
    if (f4) wrap("unit:" + f4.id, false, drum(855, 474, 64, 20) + `<path class="e d" d="M${830} 474h12l4 -5l6 10l6 -10l6 10l4 -5h10"/>` + name(892, 474, f4.id, kw(f4), ""), `${f4.id}, fired glycol reboiler, ${kw(f4)}`);
    pipeL(28, "gly", [[823, 474], [760, 474], [760, 443]], { at: [790, 474] });
    pipeL(29, "gly", [[760, 413], [760, 326]], { at: [760, 382] });
    if (ac5) wrap("unit:" + ac5.id, false, fan(760, 312) + name(781, 316, ac5.id, "", ""), `${ac5.id}, lean glycol cooler, ${kw(ac5)}`);
    pipeL(30, "gly", [[760, 305], [760, 246], [714, 246]], { at: [760, 285] });
  }
  /* ---- amine regeneration ---- */
  const e2 = rec("H3", "C1"), ac3 = cool("H3"), ac4 = cool("H4"), rb = rec("H6", "C2") || U.find(u => u.type === "recovery" && u.cold === "C2"), f1 = heat("C2");
  pipeL(19, "am", [[540, 376], [540, 578], [612, 578]], { at: [540, 520] });
  if (e2) wrap("unit:" + e2.id, false, xch(630, 578, 18) + name(653, 566, e2.id, "", "") + T(653, 602, kw(e2), "", 10.5), `${e2.id}, lean and rich amine exchanger, ${kw(e2)}`);
  pipeL(20, "am", [[648, 578], [765, 578]], { at: [712, 578] });
  wrap("eq:REG", false, col(780, 536, 742, 30) + T(764, 528, "Amine", end, 10.5) + T(764, 540, "regenerator", end, 10.5), "Amine regenerator");
  pipeL(24, "acid", [[795, 552], [843, 552]], { at: [820, 552] });
  if (ac4) wrap("unit:" + ac4.id, false, fan(860, 552) + name(860, 541, ac4.id, ""), `${ac4.id}, regenerator condenser, ${kw(ac4)}`);
  pipeL(25, "acid", [[877, 552], [916, 552]], { at: [896, 552] });
  wrap("eq:DRM", false, drum(938, 552, 44, 18), "Reflux drum"); pipeL(0, "acid", [[960, 552], [990, 552]], {}); syms.push(T(994, 549, "Acid gas to the", "", 10.5) + T(994, 561, "sulphur plant", "", 10.5));
  pipeL(0, "acid", [[938, 561], [938, 592], [795, 592]], {}); syms.push(T(910, 588, "reflux", mid + ' class="m"', 10));
  pipeL(21, "am", [[780, 742], [780, 772], [630, 772], [630, 596]], { at: [690, 772] });
  pipeL(22, "am", [[630, 560], [630, 516]], { at: [630, 540] });
  if (ac3) wrap("unit:" + ac3.id, false, fan(630, 502) + name(651, 506, ac3.id, "", ""), `${ac3.id}, lean amine cooler, ${kw(ac3)}`);
  pipeL(23, "am", [[630, 495], [630, 446], [590, 446], [590, 246], [554, 246]], { at: [590, 330] });
  // reboiler: fired today, on exhaust heat through the oil loop in S2
  if (f1 || s2) {
    const key = f1 ? "unit:" + f1.id : "eq:FRB";
    pipeL(0, "am", [[765, 722], [705, 722], [705, 702]], { arrow: true, dash: s2 && !f1 }); pipeL(0, "am", [[705, 664], [705, 640], [765, 640]], { dash: s2 && !f1 });
    wrap(key, false, fire(705, 683, 40, 38) + (f1 ? name(682, 676, f1.id, "", end) + T(682, 689, "Reboiler", end, 10.5) + T(682, 701, kw(f1), end, 10.5) : T(680, 674, "Fired", end, 10.5) + T(680, 686, "reboiler", end, 10.5) + T(680, 698, "(standby)", end, 10.5)), f1 ? `${f1.id}, fired amine reboiler, ${kw(f1)}` : "Fired amine reboiler, on standby");
  }
  /* ---- exhaust ---- */
  if (s2) {
    const yE = 92, xW = 1100;
    pipeL(5, "exh", [[417, yG - 17], [417, yE], [917, yE]], { n: 1, arrow: false, at: [417, 128] }); pipeL(6, "exh", [[917, yG - 17], [917, yE]], { n: 1, arrow: false, at: [917, 150] });
    pipeL(7, "exh", [[917, yE], [983, yE]], { n: 1, at: [950, yE] });
    wrap("eq:STACK-B", true, stk(998, 14, 77, 17) + T(985, 24, "Bypass stack", end, 10.5), "Bypass stack");
    wrap("eq:DM-01", true, `<rect class="e" x="983" y="77" width="30" height="30"/><path class="e d" d="M987 81.5L1009 84" stroke-width="2.4"/>` + T(998, 121, "DM-01", mid + B, 11.5), "DM-01, exhaust diverter damper");
    pipeL(0, "exh", [[1013, yE], [1036, yE]], { n: 1, obj: "st:7" });
    wrap("unit:WHRU", true, `<path class="e" d="M1036 ${yE - 14}l20 -20h88l20 20v28l-20 20h-88l-20 -20z"/><path class="e d" stroke-width="1.6" d="M1068 ${yE + 34}V${yE - 16}a6.5 6.5 0 0 1 13 0V${yE + 12}a6.5 6.5 0 0 0 13 0V${yE - 16}a6.5 6.5 0 0 1 13 0V${yE + 12}a6.5 6.5 0 0 0 13 0V${yE - 16}a6.5 6.5 0 0 1 13 0V${yE + 34}"/>` + T(xW, yE - 40, "WHRU", mid + B, 11.5) + T(1172, yE + 30, `${fx(L.Q, 0)} kW`, "", 10.5), `WHRU, exhaust to hot oil, ${fx(L.Q, 0)} kW`);
    pipeL(8, "exh", [[1164, yE], [1207, yE]], { n: 1, at: [1184, yE] });
    wrap("eq:STACK-M", true, stk(1217, 14, 110, 19) + T(1232, 24, "Main stack", "", 10.5), "Main stack");
    /* ---- hot-oil loop ---- */
    const xS = 1068, xR = 1133, yR = 762, e1 = rb;
    pipeL(9, "oil", [[xS, yE + 34], [xS, 508]], { n: 1, at: [xS, 380], obj: "st:9" });
    wrap("eq:TV-102", true, `<path class="e" d="M${xS} ${516}l-7 -10h14zM${xS} 516l-7 10h14zM${xS} 516l10 -7v14z"/><path class="e d" d="M${xS} 516h-14"/><path class="e" d="M${xS - 14} 509a7 7 0 0 0 0 14z"/>` + T(xS - 25, 512, "TV-102", end + B, 11), "TV-102, three-way control valve");
    pipeL(0, "oil", [[xS, 526], [xS, 610], [1012, 610], [1012, 648]], { n: 1, obj: "st:9" });
    pipeL(0, "oil", [[xS + 10, 516], [1096, 516], [1096, yR]], { n: 1, obj: P ? "line:HO-108" : "" });
    if (e1) { const y = 664;
      wrap("unit:" + e1.id, true, `<path class="e" d="M918 ${y - 16}h76v32h-76a12 16 0 0 1 0 -32z"/><path class="e" d="M994 ${y - 20}h4v40h-4zM998 ${y - 16}h16a12 16 0 0 1 0 32h-16z"/><path class="e d" d="M998 ${y}h28M994 ${y - 8}h-68a8 8 0 0 0 0 16h68M994 ${y - 3}h-64a3 3 0 0 0 0 6h64"/>` + T(938, y + 34, shellName(e1), B, 11.5) + T(938, y + 46, "Amine reboiler", "", 10.5) + T(938, y + 58, kw(e1), "", 10.5), `${e1.id}A/B, oil-heated amine reboiler, ${kw(e1)}`);
      pipeL(13, "am", [[795, 722], [905, 722], [905, 690], [932, 690], [932, y + 16]], { n: 1, at: [850, 722] });
      pipeL(14, "am", [[932, y - 16], [932, 628], [795, 628]], { n: 1, at: [866, 628] });
      pipeL(10, "ret", [[1012, y + 16], [1012, yR], [1096, yR]], { n: 1, at: [1048, yR], arrow: false });
    }
    pipeL(11, "ret", [[1096, yR], [1188, yR]], { n: 1, at: [1118, yR] }); pipeL(0, "ret", [[1152, yR], [1152, 806], [1188, 806]], { n: 1, obj: "st:11" });
    wrap("eq:P-01A/B", true, pump(1200, yR) + pump(1200, 806) + T(1217, yR + 14, "P-01A", B, 11.5) + T(1217, 818, "P-01B", B, 11.5), "P-01A/B, hot-oil pumps");
    pipeL(12, "ret", [[1217, yR - 8.5], [1258, yR - 8.5], [1258, 172], [xR, 172], [xR, yE + 34]], { n: 1, at: [1258, 560], key: "HO-106" }); pipeL(0, "ret", [[1217, 797.5], [1258, 797.5], [1258, yR - 8.5]], { n: 1, arrow: false, obj: "st:12" });
    wrap("eq:FE-101", true, `<rect x="1244" y="398" width="28" height="16" fill="transparent"/><path class="e d" stroke-width="1.7" d="M1250 403.5h16M1250 408.5h16"/>` + T(1246, 410, "FE-101", end + B, 11), "FE-101, flow orifice");
    pipeL(0, "ret", [[1140, 326], [1140, yR]], { n: 1, arrow: false, obj: P ? "line:HO-109" : "" }); pipeL(0, "n2", [[1210, 272], [1184, 272], [1184, 296]], { n: 1 }); syms.push(T(1213, 276, "Nitrogen", "", 10.5));
    wrap("eq:TK-01", true, drum(1168, 311, 74, 30) + name(1149, 341, "TK-01", "Expansion tank", ""), "TK-01, hot-oil expansion tank");
  } else {
    [[417, "GTI", 5], [917, "GTS", 6]].forEach(([x, k, no]) => { pipeL(no, "exh", [[x, yG - 17], [x, 176]], { arrow: false, at: [x, 188] }); syms.push(`<g class="old">${stk(x, 104, 176, 15)}${T(x + 13, 116, "Exhaust", "", 10.5)}</g>`); });
  }
  /* ---- draw the pipes: horizontal runs hop over vertical ones ---- */
  const V = []; pipes.forEach((p, i) => p.pts.slice(1).forEach((b, j) => { const a = p.pts[j]; if (a[0] === b[0]) V.push([a[0], Math.min(a[1], b[1]), Math.max(a[1], b[1]), i]); }));
  const colour = p => { const s = by[Number((p.obj || "").replace("st:", ""))]; if (mode === "temp") return s ? tempCol(s.T) : "var(--line)"; return mode === "service" || p.isNew ? `var(${SVCS[p.svc][1]})` : "var(--sv-old)"; };
  const g = pipes.map((p, i) => {
    let d = `M${p.pts[0].join(" ")}`;
    p.pts.slice(1).forEach((b, j) => { const a = p.pts[j];
      if (a[1] === b[1]) { const dir = Math.sign(b[0] - a[0]), hops = V.filter(v => v[3] !== i && v[1] < a[1] - 1 && v[2] > a[1] + 1 && (v[0] - a[0]) * dir > 7 && (b[0] - v[0]) * dir > 7).sort((x, y) => (x[0] - y[0]) * dir); let last = null; hops.forEach(v => { if (last !== null && Math.abs(v[0] - last) < 11) return; d += `H${v[0] - 5 * dir}a5 5 0 0 ${dir > 0 ? 1 : 0} ${10 * dir} 0`; last = v[0]; }); d += `H${b[0]}`; } else d += `L${b.join(" ")}`; });
    const e = p.pts[p.pts.length - 1], q = p.pts[p.pts.length - 2], an = Math.atan2(e[1] - q[1], e[0] - q[0]) * 180 / Math.PI, c = colour(p), w = mode !== "new" ? 2 : p.isNew ? 2 : 1.1, on = p.obj && sameObj(sel_, parseObj(p.obj)), s = by[Number((p.obj || "").replace("st:", ""))];
    const tip = s ? `Stream ${s.no}: ${s.name}\n${fx(s.T, 0)} °C${fin(s.P) ? `, ${fx(s.P, s.P < 5 ? 1 : 0)} kPag` : ""}${fin(s.m) ? `, ${fx(s.m, s.m > 100 ? 1 : 2)} kg/s` : ""}` : "";
    if (p.at && s && (p.no || p.val)) nums.push({ p, s, on, c });
    return `<g class="${p.obj ? "o" : ""}${on ? " on" : ""}"${p.obj ? ` data-obj="${esc(p.obj)}"` : ""}${tip ? ` data-tip="${esc(tip)}"` : ""}>${p.obj ? `<path class="hit" d="${d}"/>` : ""}<path class="ln" d="${d}" stroke="${c}" stroke-width="${w}"${p.dash ? ' stroke-dasharray="5 4"' : ""}/>${p.arrow ? `<path d="M0 0l-8.5 -3.4v6.8z" fill="${c}" transform="translate(${e[0]} ${e[1]}) rotate(${an})"/>` : ""}</g>`;
  }).join("");
  const n = nums.map(({ p, s, on }) => { const [x, y] = p.at, k = 9.5, w = Math.max(24, `${fx(s.T, 0)} °C`.length * 5.3 + 5);
    let vert = false; p.pts.slice(1).forEach((b, j) => { const a = p.pts[j]; if (a[0] === b[0] && a[0] === x && y >= Math.min(a[1], b[1]) && y <= Math.max(a[1], b[1])) vert = true; });
    const vx = vert ? (x > FS.W - 60 ? x - 12 - w : x + 12) : x - w / 2, vy = vert ? y - 7 : y - 24;
    return `<g class="o${on ? " on" : ""}" data-obj="st:${s.no}" tabindex="0" role="button" aria-label="Stream ${s.no}, ${esc(s.name)}" data-tip="${esc(`Stream ${s.no}: ${s.name}\n${fx(s.T, 0)} °C${fin(s.P) ? `, ${fx(s.P, s.P < 5 ? 1 : 0)} kPag` : ""}${fin(s.m) ? `, ${fx(s.m, s.m > 100 ? 1 : 2)} kg/s` : ""}`)}">${vals ? `<g class="cal"><rect x="${vx.toFixed(1)}" y="${vy}" width="${w.toFixed(1)}" height="13.5"/>${T((vx + w / 2).toFixed(1), vy + 10.3, `${fx(s.T, 0)} °C`, mid, 10.3)}</g>` : ""}<path class="no" d="M${x} ${y - k}l${k} ${k}l${-k} ${k}l${-k} ${-k}z"/>${T(x, y + 3.5, s.no, mid + ' class="nt" font-weight="600"', 9.6)}</g>`; }).join("");
  /* ---- match table and results on the sheet ---- */
  const X = U.filter(u => u.type === "recovery"), y0 = 458, cw = [52, 146, 146, 58, 56], xs = cw.reduce((a, w) => (a.push(a[a.length - 1] + w), a), [16]);
  const cell = (r, c, t, a = "") => T(c > 2 ? xs[c + 1] - 6 : xs[c] + 5, y0 + 16 * r + 11.5, t, (c > 2 ? end : "") + a, 10.4);
  let tb = T(16, y0 - 6, "Heat exchange matches", B, 11.5) + ["Unit", "Hot stream, °C", "Cold stream, °C", "Duty, kW", "Area, m²"].map((h, c) => cell(0, c, h, B)).join("");
  X.forEach((u, i) => { tb += [esc(u.id), `${u.hot}, ${fx(u.viaLoop && L ? L.exhaustIn : u.hi, 0)} to ${fx(u.viaLoop && L ? L.exhaustOut : u.ho, 0)}`, `${u.cold}, ${fx(u.ci, 0)} to ${fx(u.co, 0)}`, fx(u.duty, 0), fx(u.dz ? u.dz.aInst : u.area, 0)].map((t, c) => cell(i + 1, c, t)).join(""); });
  const hT = (X.length + 1) * 16; tb += `<path class="tb-l" fill="none" d="${[...Array(X.length + 2)].map((_, i) => `M16 ${y0 + i * 16}H${xs[5]}`).join("")}${xs.map(x => `M${x} ${y0}V${y0 + hT}`).join("")}"/>`;
  const op = opt(id), res = [["Fired heat", `${fx(op.qh, 0)} kW`, id === "A" ? "" : `${fx((1 - op.qh / m.base.qh) * 100, 0)} % less than today`], ["Air cooling", `${fx(op.qc, 0)} kW`, ""], s2 ? ["Exhaust to stack", `${fx(L.exhaustOut, 0)} °C`, ""] : ["Exhaust to stack", `${fx(by[5] ? by[5].T : 480, 0)} °C`, "not recovered"], s2 ? ["Oil circulation", `${fx(L.m3h, 0)} m³/h`, ""] : null].filter(Boolean), y1 = y0 + hT + 34;
  tb += T(16, y1 - 6, "Result", B, 11.5) + res.map((r, i) => T(21, y1 + 16 * i + 11.5, r[0], "", 10.4) + T(212, y1 + 16 * i + 11.5, r[1], end, 10.4) + T(222, y1 + 16 * i + 11.5, r[2], ' class="m"', 10.4)).join("") + `<path class="tb-l" fill="none" d="${[...Array(res.length + 1)].map((_, i) => `M16 ${y1 + i * 16}H218`).join("")}M16 ${y1}v${res.length * 16}M218 ${y1}v${res.length * 16}"/>`;
  const y2 = y1 + res.length * 16 + 34, used = new Set(pipes.filter(p => mode === "service" || p.isNew).map(p => p.svc)), kk = mode === "temp" || !used.size ? [] : Object.entries(SVCS).filter(([k]) => used.has(k)).concat(mode === "new" ? [["old", ["Existing plant", "--sv-old"]]] : []);
  const legend = (kk.length ? T(16, y2 - 6, mode === "new" ? "New lines, by service" : "Lines, by service", B, 11.5) : "") + kk.map(([, [t, v]], i) => { const cx = 16 + (i % 3) * 128, cy = y2 + 9 + Math.floor(i / 3) * 16; return `<path d="M${cx} ${cy}h22" stroke="var(${v})" stroke-width="${v === "--sv-old" ? 1.2 : 2}"/>${T(cx + 27, cy + 3.8, t, "", 10.4)}`; }).join("");
  const title = T(16, 26, esc(id === "A" ? "Today's plant" : `${id}  ${info(id)}`), B, 15) + T(16, 43, esc(`${caseName()}, ${volFmt(inp.capacity)}, ${fx(inp.acidGasPct, 1)} % acid gas`), ' class="m"', 11.5) + T(2, yG - 6, "Raw gas", "", 10.5);
  return `<svg viewBox="0 0 ${fsW(id)} ${FS.H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Process flowsheet of ${esc(id === "A" ? "today's plant" : id)}">${title}${tb}${legend}${g}${syms.join("")}${n}</svg>`;
}

/* ---- pan, zoom and selection on the sheet ---- */
let fsBox = null, fsFit = null;
function fsApply() {
  const f = $("fs"), s = f.querySelector("svg"); if (!s || !fsBox) return; s.setAttribute("viewBox", fsBox.map(v => v.toFixed(2)).join(" "));
  const v = f.querySelector(".vw"), full = fsFull(); f.classList.toggle("zm", fsBox[2] < full[2] * .86); if (v) ["x", "y", "width", "height"].forEach((a, i) => v.setAttribute(a, fsBox[i].toFixed(1)));
}
// On a phone the sheet opens at reading size on the new equipment; the button beside the zoom keys shows the whole sheet.
function fsStart() { const f = $("fs"); if (!isPhone()) return fsFull(); const h = FS.H + 14, w = h * f.clientWidth / f.clientHeight, c = sel === "S2" ? 1010 : 300; return w > fsW(sel) ? fsFull() : [Math.max(-8, Math.min(fsW(sel) + 8 - w, c - w / 2)), -7, w, h]; }
// Small overview of the whole sheet, shown while it is zoomed in. Tap or drag it to move the view.
function fsMap() {
  const f = $("fs"), c = f.querySelector("svg").cloneNode(true); let b = f.querySelector(".fs-m"); if (!b) { b = document.createElement("div"); b.className = "fs-m"; b.setAttribute("aria-hidden", "true"); f.appendChild(b); }
  c.querySelectorAll("text,.cal,.tb-l,.hit,.ho,.no,.xt").forEach(n => n.remove()); c.querySelectorAll("[data-obj],[tabindex]").forEach(n => ["data-obj", "tabindex", "data-tip", "aria-label", "role"].forEach(a => n.removeAttribute(a))); c.removeAttribute("role"); c.removeAttribute("aria-label");
  c.setAttribute("viewBox", `-8 -7 ${fsW(sel) + 16} ${FS.H + 14}`); c.insertAdjacentHTML("beforeend", '<rect class="vw"/>'); b.replaceChildren(c);
}
// Every symbol answers over its whole outline, not only on its lines.
function fsHits() { $("fs").querySelectorAll("svg:first-child g.o[tabindex]").forEach(g => { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; g.querySelectorAll(".e").forEach(e => { const q = e.getBBox(); a = Math.min(a, q.x); b = Math.min(b, q.y); c = Math.max(c, q.x + q.width); d = Math.max(d, q.y + q.height); }); if (c > a) g.insertAdjacentHTML("afterbegin", `<rect class="ho" x="${(a - 4).toFixed(1)}" y="${(b - 4).toFixed(1)}" width="${(c - a + 8).toFixed(1)}" height="${(d - b + 8).toFixed(1)}"/>`); }); }
// A finger is wider than a line: take the closest item within 24 px.
function fsNear(x, y) { let best = null, bd = 24; $("fs").querySelectorAll("svg:first-child [data-obj]").forEach(g => { const e = g.querySelector(".ho,.no") || (g.matches(".ln,.no") ? g : null); if (!e) return; const r = e.getBoundingClientRect(), dx = Math.max(r.left - x, 0, x - r.right), dy = Math.max(r.top - y, 0, y - r.bottom), d = Math.hypot(dx, dy); if (d < bd) { bd = d; best = g; } }); return best; }
function fsFull() { const f = $("fs"), a = f.clientWidth / Math.max(1, f.clientHeight), w = fsW(sel) + 16, h = FS.H + 14; return a > w / h ? [-8 - (h * a - w) / 2, -7, h * a, h] : [-8, -7 - (w / a - h) / 2, w, w / a]; }
function drawFlow() {
  if (!m || !vis("flow")) return; const f = $("fs"); if (!f.clientWidth) return;
  const w = {}; const put = (k, x, y, c) => { w[k] = [x, y, c]; };
  if (sel === "S2") findings().forEach(q => { if (q[0] === "ok" || !q[4] || !q[4].k) return; const k = objKey(q[4]); if (k === "unit:E-01") put(k, 906, 634, q[0]); else if (k === "unit:WHRU") put(k, 1046, 40, q[0]); else if (k === "eq:TK-01") put(k, 1122, 296, q[0]); else if (/P-01/.test(k)) put(k, 1180, 736, q[0]); });
  const keep = f.querySelector(".fs-k");
  const old = f.querySelector("svg:not(.i)"); const t = document.createElement("div"); t.innerHTML = flowsheetSvg(sel, { warn: w }); if (old) old.replaceWith(t.firstChild); else f.prepend(t.firstChild);
  if (!keep) f.insertAdjacentHTML("beforeend", `<div class="fs-k">${[["in", "Zoom in", "M12 5v14M5 12h14"], ["out", "Zoom out", "M5 12h14"], ["fit", "Fit the sheet", "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"]].map(([k, l, d]) => `<button type="button" class="ic" data-fz="${k}" aria-label="${l}" data-tip="${l}"><svg class="i" viewBox="0 0 24 24"><path d="${d}"/></svg></button>`).join("")}</div>`);
  const full = fsFull(), key = full[2].toFixed(0) + "x" + full[3].toFixed(0); fsHits(); fsMap(); if (!fsBox || fsFit !== key) { fsBox = fsStart(); fsFit = key; }
  fsApply(); flowBar();
}
function flowBar() {
  $("flow-bar").innerHTML = `<span class="un">Colour by</span><div class="vt" role="group" aria-label="Colour by">${[["new", "New or existing"], ["service", "Service"], ["temp", "Temperature"]].map(([k, l]) => `<button type="button" data-fscol="${k}" aria-pressed="${ui.fscol === k}">${l}</button>`).join("")}</div><button type="button" class="tbtn" data-fsnum aria-pressed="${!!ui.fsnum}">Show temperatures</button>${ui.fscol === "temp" ? '<span class="ramp">0<i></i>480 °C</span>' : ""}<span class="db-x"></span><button type="button" class="tbtn" data-act="book:streams">Stream table</button><button type="button" class="tbtn" data-act="tod">Edit a copy</button><button type="button" class="tbtn" data-act="fssvg">Save drawing</button>`;
}
function fsZoom(k, cx, cy) { const b = fsBox, w = Math.max(160, Math.min(FS.W * 1.8, b[2] / k)), q = w / b[2]; fsBox = [cx - (cx - b[0]) * q, cy - (cy - b[1]) * q, w, b[3] * q]; fsApply(); }
{
  const f = $("fs"), pts = new Map(); let moved = false, last = null;
  const at = ev => { const r = f.getBoundingClientRect(), b = fsBox; return [b[0] + (ev.clientX - r.left) / r.width * b[2], b[1] + (ev.clientY - r.top) / r.height * b[3]]; };
  f.addEventListener("wheel", ev => { if (!fsBox) return; ev.preventDefault(); const [x, y] = at(ev); fsZoom(Math.exp(-ev.deltaY * (ev.ctrlKey ? .01 : .0015)), x, y); }, { passive: false });
  f.addEventListener("pointerdown", ev => { if (ev.target.closest(".fs-k,.fs-m") || !fsBox) return; pts.set(ev.pointerId, [ev.clientX, ev.clientY]); moved = false; last = null; try { f.setPointerCapture(ev.pointerId); } catch (e) { } });
  f.addEventListener("pointermove", ev => {
    if (!pts.has(ev.pointerId)) return; const a = pts.get(ev.pointerId), r = f.getBoundingClientRect(), k = fsBox[2] / r.width;
    if (pts.size === 1) { const dx = ev.clientX - a[0], dy = ev.clientY - a[1]; if (!moved && Math.hypot(dx, dy) < 5) return; moved = true; f.classList.add("drag"); fsBox[0] -= dx * k; fsBox[1] -= dy * k; pts.set(ev.pointerId, [ev.clientX, ev.clientY]); fsApply(); }
    else { pts.set(ev.pointerId, [ev.clientX, ev.clientY]); moved = true; const [p, q] = [...pts.values()], d = Math.hypot(p[0] - q[0], p[1] - q[1]), cx = (p[0] + q[0]) / 2, cy = (p[1] + q[1]) / 2; if (last) { fsBox[0] -= (cx - last[1]) * k; fsBox[1] -= (cy - last[2]) * k; const [x, y] = at({ clientX: cx, clientY: cy }); fsZoom(d / last[0], x, y); } last = [d, cx, cy]; }
  });
  const up = ev => { if (!pts.delete(ev.pointerId)) return; f.classList.remove("drag"); last = null; if (moved) return; const el = document.elementFromPoint(ev.clientX, ev.clientY), o = (el && el.closest("[data-obj]")) || (ev.pointerType !== "mouse" && fsNear(ev.clientX, ev.clientY)); if (ev.type === "pointerup") pick(o && f.contains(o) ? parseObj(o.dataset.obj) : null, "flow"); };
  f.addEventListener("pointerup", up); f.addEventListener("pointercancel", up);
  f.addEventListener("dblclick", ev => { const o = ev.target.closest("[data-obj]"); if (o) { const q = parseObj(o.dataset.obj); if (q.k === "unit" && unitOf(q.id) && /recovery|coil/.test(unitOf(q.id).type)) { openHx(q.id); return; } } if (!ev.target.closest(".fs-k,.fs-m")) { fsBox = fsBox[2] < fsFull()[2] * .86 ? fsFull() : fsStart(); fsApply(); } });
  let md = false; const mm_ = ev => { const c = f.querySelector(".fs-m svg"), r = c.getBoundingClientRect(), x = -8 + (ev.clientX - r.left) / r.width * (fsW(sel) + 16), y = -7 + (ev.clientY - r.top) / r.height * (FS.H + 14); fsBox[0] = x - fsBox[2] / 2; fsBox[1] = y - fsBox[3] / 2; fsApply(); };
  f.addEventListener("pointerdown", ev => { const b = ev.target.closest(".fs-m"); if (!b) return; md = true; b.setPointerCapture(ev.pointerId); mm_(ev); ev.preventDefault(); }); f.addEventListener("pointermove", ev => { if (md) mm_(ev); }); ["pointerup", "pointercancel"].forEach(k => f.addEventListener(k, () => { md = false; }));
  f.addEventListener("click", ev => { const z = ev.target.closest("[data-fz]"); if (!z) return; const k = z.dataset.fz; if (k === "fit") { fsBox = fsFull(); fsApply(); } else fsZoom(k === "in" ? 1.35 : 1 / 1.35, fsBox[0] + fsBox[2] / 2, fsBox[1] + fsBox[3] / 2); });
  f.addEventListener("keydown", ev => { const o = ev.target.closest && ev.target.closest("[data-obj]"); if (o && (ev.key === "Enter" || ev.key === " ")) { ev.preventDefault(); pick(parseObj(o.dataset.obj), "flow"); } });
}
// Moves the sheet so that the item is in view.
function fsShow(o) {
  const el = $("fs").querySelector(`[data-obj="${CSS.escape(objKey(o))}"][tabindex]`) || $("fs").querySelector(`[data-obj="${CSS.escape(objKey(o))}"]`); if (!el || !fsBox) return;
  const b = el.getBBox(), cx = b.x + b.width / 2, cy = b.y + b.height / 2, [x, y, w, h] = fsBox; if (cx < x + w * .08 || cx > x + w * .92 || cy < y + h * .08 || cy > y + h * .92 || w > FS.W * 1.02 || isPhone()) { const f = isPhone() ? Math.min(1, 460 / w) : Math.min(1, FS.W * .72 / w); fsBox = [cx - w * f / 2, cy - h * f / 2, w * f, h * f]; fsApply(); }
}
