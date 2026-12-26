/* ---------------- report: the case as an engineering document, with the same drawings, tables and numbers as the screens ---------------- */
const rTable = (cap, head, rows, num = [], cls = "") => `${cap ? `<p class="tc">${cap}</p>` : ""}<table class="${cls}${rows.length < 15 ? " kp" : ""}"><thead><tr>${head.map((h, i) => `<th${num.includes(i) ? ' class="n"' : ""}>${h}</th>`).join("")}</tr></thead><tbody>${rows.map(rw => `<tr${rw.k ? ` class="${rw.k}"` : ""}>${(rw.c || rw).map((c, i) => `<td${num.includes(i) ? ' class="n"' : ""}>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
const rFig = (svg, cap, cls = "") => svg ? `<figure class="${cls}">${svg}<figcaption>${cap}</figcaption></figure>` : "";
// A chart that normally fills a box on screen, drawn at a given size.
const rChart = (draw, W, H) => { const b = { clientWidth: W, clientHeight: H, innerHTML: "", style: {} }; draw(b); return b.innerHTML; };
// A workbook table, all columns or some of them.
function rBook(cap, k, cols, cls = "sm tg") {
  const D = bookData(k); if (!D.rows.length) return ""; const C = cols || D.cols.map((_, i) => i), num = C.map((c, i) => D.cols[c][2] === "" ? -1 : i).filter(i => i >= 0);
  return rTable(cap, C.map(c => D.cols[c][0] + (D.cols[c][1] ? `<small>${D.cols[c][1]}</small>` : "")), D.rows.filter(r => !r.g).map(r => ({ k: r.t ? "t" : "", c: C.map(c => bookCell(D, r, c)) })), num, cls) + (D.note ? `<p class="meta">${D.note}</p>` : "");
}

/* A picture of the piping model from its own camera. The view on the screen is put back afterwards. */
async function cadPicture(w, h) {
  if (!Plant3D.available() || !viewer()) return ""; try { await loadCad(); } catch (e) { return ""; }
  const c = V.cam.cad, r = V.r, sv = { on: c.on, p: c.p.position.clone(), q: c.p.quaternion.clone(), up: c.p.up.clone(), t: c.c.target.clone(), near: c.p.near, obj, sec: { ...V.sec }, st: { ...CADSTATE }, anim: V.anim }, grid = C3.grid.visible;
  try {
    obj = null; V.sec.ax = ""; Object.assign(CADSTATE, { col: "part", old: "ghost", hide: new Set(), only: null }); paintCad(); C3.grid.visible = false;
    r.setPixelRatio(1); r.setSize(w, h, false); V.asp = w / h; c.on = c.p; c.p.aspect = w / h; frame("cad", newBoxes(), new T3.Vector3(...DIRS.iso), 1.24, true); c.p.near = Math.max(.05, c.p.position.distanceTo(c.c.target) * .012); c.p.updateProjectionMatrix(); c.p.updateMatrixWorld(); CUT.value = 0; r.render(V.scenes.cad, c.p);
    const k = document.createElement("canvas"); k.width = w; k.height = h; const g = k.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); g.drawImage(r.domElement, 0, 0);
    const grp = {}, used = [], F = Math.round(w / 95), v = new T3.Vector3(); C3.parts.forEach(p => { if (p.isNew && p.t && !/^(HO|AM|NG|EX|DM-02)/.test(p.t) && !/rings/.test(p.n)) (grp[p.t] = grp[p.t] || []).push(p); }); g.font = `600 ${F}px Barlow, Arial, sans-serif`; g.textBaseline = "middle";
    Object.entries(grp).forEach(([t, ps]) => {
      const b = boxOf(ps); b.getCenter(v); v.y = b.max.y; v.project(c.p); const x = (v.x + 1) / 2 * w, y = (1 - v.y) / 2 * h, s = SHORTT[t] || t, tw = g.measureText(s).width + F, th = F * 1.6;
      for (const dy of [1.8, 3.4, 5, 6.6, 8.2]) { const q = [x - tw / 2, y - dy * F * 1.1 - th / 2]; if (used.some(u => q[0] < u[0] + u[2] + 6 && q[0] + tw > u[0] - 6 && q[1] < u[1] + th + 4 && q[1] + th > u[1] - 4)) continue; used.push([q[0], q[1], tw]); g.strokeStyle = "#5a626b"; g.lineWidth = Math.max(1, w / 1100); g.beginPath(); g.moveTo(x, y); g.lineTo(x, q[1] + th); g.stroke(); g.fillStyle = "#fff"; g.fillRect(q[0], q[1], tw, th); g.strokeStyle = "#14171a"; g.strokeRect(q[0], q[1], tw, th); g.fillStyle = "#14171a"; g.fillText(s, q[0] + F / 2, q[1] + th / 2 + 1); break; }
    });
    return k.toDataURL("image/jpeg", .9);
  } finally {
    obj = sv.obj; Object.assign(V.sec, sv.sec); Object.assign(CADSTATE, sv.st); V.asp = 0; V.anim = sv.anim; c.on = sv.on; c.p.position.copy(sv.p); c.p.quaternion.copy(sv.q); c.p.up.copy(sv.up); c.p.near = sv.near; c.c.target.copy(sv.t); C3.grid.visible = grid; r.setPixelRatio(dpr()); sizeView(); setSection(); V.dirty = true;
  }
}

function reportHtml(pic) {
  const id = focusId(), o = opt(id), d = netData(id), r = runMc(id), t = m.targetsProc, P = id === "S2" ? pipe() : null, L = id === "S2" ? m.S2.loop : null, hd = i => i === "A" ? "Today" : i, tie = tieSum();
  const today = new Date().toLocaleDateString("en-CA", { year: "numeric", month: "long", day: "numeric" }), num = n => [...Array(n).keys()].slice(1), F = findings().filter(f => !f[4] || !f[4].o || f[4].o === id), warn = F.filter(f => f[0] !== "ok");
  const optRows = m.options.map(x => ({ k: x.id === id ? "on" : "", c: [`<b>${hd(x.id)}</b>${x.id === "A" ? "" : ` ${esc(SF.OPTION_INFO[x.id].name)}`}`, mw(x.qh), x.id === "A" ? "–" : fx((1 - x.qh / m.base.qh) * 100, 0) + " %", mw(x.qc), x.capex ? money(x.capex) : "–", x.id === "A" ? "–" : money(x.econ.npv), fin(x.econ.irr) ? fx(x.econ.irr * 100, 0) + " %" : "–", fin(x.econ.payback) && x.capex ? fx(x.econ.payback, 1) : "–", fx((x.econ.co2Year1 || 0) / 1000, 1), fx(x.score, 2)] }));
  const basis = [["Plant size", volBoth(inp.capacity)], ["Acid gas, H₂S and CO₂", fx(inp.acidGasPct, 1) + " %"], ["Utilisation", fx(inp.utilPct, 0) + " %"], ["Winter inlet heater", inp.inletHeater ? `Yes, ${fx(inp.inletPct, 0)} % of the hours` : "No"], ["ΔTmin", fx(inp.dTmin, 0) + " °C"], ["Exhaust stack limit", fx(inp.stackT, 0) + " °C"], ["Hot-oil supply", fx(inp.oilSupply, 0) + " °C"], ["Fouling allowance", inp.fouling === false ? "No" : "TEMA"], ["Gas price, AECO", "$" + fx(inp.gasPrice, 2) + "/GJ"], ["Carbon value", fx(inp.carbonPct, 0) + " % of the TIER price"], ["Discount rate", fx(inp.discountPct, 1) + " %"], ["Project life", fx(inp.life, 0) + " years"]];
  const C = constraints(), row = Object.fromEntries(m.matrix.map(x => [x.option.id, x])), W = SF.WEIGHTS, K = [["npv", "After-tax NPV"], ["co2", "CO₂e avoided"], ["capex", "Capital"], ["units", "New units"], ["payback", "Payback"], ["robust", "NPV with prices halved"]];
  const newX = allUnits(id).filter(u => (u.type === "recovery" && !isOld(u)) || u.type === "coil"), old = allUnits(id).filter(u => u.type === "recovery" && isOld(u));
  const M = v => { const x = v / 1e6; return Math.abs(x) < .0005 ? "–" : x < 0 ? `(${fx(-x, 2)})` : fx(x, 2); }, a = o.econ.annual, dr = 1 + inp.discountPct / 100; let cum = -o.capex; const cums = a.map(y => (cum += y.cash)), cr = (l, f, z = "", k = "") => ({ k, c: [l, z, ...a.map(f)] });
  const grid = gridSvg(d, null, 1080).svg.replace(/ width="\d+" height="\d+"/, "");
  return `<header><div class="bar"></div><h1>Heat Recovery design report</h1>
  <table class="tb0"><tbody><tr><th>Project</th><td>Heat integration retrofit of a ${volFmt(inp.capacity)} sour-gas plant</td><th>Case</th><td>${esc(caseName())}</td></tr><tr><th>By</th><td>Trevor van den Heuvel, CHE 482, University of Waterloo</td><th>Option</th><td>${id} ${esc(info(id))}</td></tr><tr><th>Date</th><td>${today}</td><th>Software</th><td>Heat Recovery ${APP_VERSION}</td></tr></tbody></table></header>
  <h2>Result</h2>
  <p>${id === m.recommended.id ? `${id} scores highest of the four options.` : `${id} is the option selected in the app. ${hd(m.recommended.id)} scores highest.`} ${esc(SF.OPTION_INFO[id].what)} Fired heat falls from ${mw(m.base.qh)} MW to ${mw(o.qh)} MW. The capital is ${money(o.capex)} (AACE Class 5) and the after-tax NPV is ${money(o.econ.npv)} at ${fx(inp.discountPct, 1)} %, with a payback of ${fin(o.econ.payback) ? fx(o.econ.payback, 1) + " years" : "more than the project life"}. It avoids ${fx((o.econ.co2Year1 || 0) / 1000, 1)} kt of CO₂e in the first year.</p>
  ${rTable("Results of the four options", ["Option", "Fired heat, MW", "Cut", "Air cooling, MW", "Capital", "NPV", "IRR", "Payback, yr", "CO₂e, kt/yr", "Score of 5"], optRows, num(10))}
  ${warn.length ? `<p><b>To note.</b> ${warn.map(f => `${esc(f[1])}: ${esc(f[2])}${/[.!?]$/.test(f[2]) ? "" : "."}`).join(" ")}</p>` : ""}
  <h2>Design basis</h2>
  ${rTable("Inputs of this case", ["Input", "Value", "Input", "Value"], basis.slice(0, 6).map((b, i) => [b[0], b[1], basis[i + 6][0], basis[i + 6][1]]))}
  <section class="wide"><h2>Process flowsheet</h2>
  ${rFig(`<div class="fs">${flowsheetSvg(id, { sel: null, colour: "new", vals: true })}</div>`, `Process flowsheet of ${id}. Numbers in diamonds are streams; new lines are coloured by service and the existing plant is grey.`, "sheet")}</section>
  <section class="wide">${rBook("Stream table", "streams")}</section>
  <h2>Energy targets</h2>
  ${rBook("Process streams used in the pinch analysis", "pinch", [0, 1, 2, 3, 4, 7, 8, 9, 10])}
  ${rTable("Minimum heating and cooling against today's plant", ["", "Process streams only", "With the turbine exhaust"], [["Minimum fired heat, MW", mw(t.qhMin), mw(m.targetsAll.qhMin)], ["Minimum air cooling, MW", mw(t.qcMin), mw(m.targetsAll.qcMin)], ["Pinch, hot / cold, °C", fin(t.pinchHot) ? `${fx(t.pinchHot, 0)} / ${fx(t.pinchCold, 0)}` : "none", fin(m.targetsAll.pinchHot) ? `${fx(m.targetsAll.pinchHot, 0)} / ${fx(m.targetsAll.pinchCold, 0)}` : "none"], ["Fired heat today, MW", mw(m.base.qh), mw(m.base.qh)]], [1, 2])}
  <div class="two">${rFig(rChart(drawComp, 480, 330), "Composite curves of the process streams.")}${rFig(gccSvg(480, 330), "Grand composite curve.")}</div>
  ${rTable("Problem table, process streams", ["Interval", "Shifted temperature, °C", "ΣCP hot less ΣCP cold, kW/K", "Surplus or deficit, kW", "Heat cascaded, kW"], ptableRows().map(([x, b, c, e, f, pin]) => ({ k: pin ? "on" : "", c: [x + (pin ? " (pinch)" : ""), b, fin(c) ? fx(c, 1) : "", fin(e) ? fx(e, 0) : "", fx(f, 0)] })), [2, 3, 4], "sm")}
  <h2>Heat exchanger network</h2>
  ${rFig(grid, `Grid diagram of ${id}. Black circles are new exchangers, open circles are existing, H is fired heat and C is air cooling.`)}
  ${rBook("Heat exchangers", "hx", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13])}
  ${rBook("Fired heaters and air coolers", "units", [0, 1, 2, 3, 4, 5, 6])}
  <h2>Choice of option</h2>
  ${rTable("Constraints", ["No.", "Constraint", "Limit", ...IDS.map(hd)], [...C.map(x => [String(x.n), x.t, x.lim, ...IDS.map(i => x.v[i] ? x.v[i].s + (x.v[i].ok ? "" : " (not met)") : "–")]), { k: "t", c: ["", "Meets the constraints", "", ...IDS.map(i => C.every(x => !x.v[i] || x.v[i].ok) ? "Yes" : "No")] }], [3, 4, 5, 6], "sm")}
  ${rTable("Decision matrix, scores from 1 for the worst option to 5 for the best", ["Criterion", "Weight", ...IDS.map(hd)], [...K.map(([k, l]) => [l, W[k] + " %", ...IDS.map(i => fx(row[i].scores[k], 2))]), { k: "t", c: ["Weighted score", "100 %", ...IDS.map(i => fx(row[i].total, 2))] }], [1, 2, 3, 4, 5], "sm")}
  ${newX.length ? `<h2 class="pb">New equipment</h2>${rBook("Equipment list", "equip")}${newX.map(u => { const [x, y] = specSheet(u); return `<div class="keep"><h3>${esc(shellName(u))}, ${u.type === "coil" ? "exhaust coil" : u.viaLoop ? "oil-heated amine reboiler" : `${esc(nm(u.hot, true).toLowerCase())} to ${esc(nm(u.cold, true).toLowerCase())}`}</h3><div class="two">${`<div>${x}</div><div>${y}</div>`}</div></div>`; }).join("")}` : ""}
  ${P ? `<h2 class="pb">Hot-oil system and piping</h2>
  ${rTable("Hot-oil loop", ["Item", "Value", "Item", "Value"], (() => { const x = loopRows(L), h = Math.ceil(x.length / 2); return x.slice(0, h).map((b, i) => [b[0], b[1], (x[i + h] || ["", ""])[0], (x[i + h] || ["", ""])[1]]); })())}
  <div class="two">${rFig(profileSvg(480, 300, P), "Pressure around the loop at the design flow.")}${rFig(pumpSvg(480, 300, P), "Pump curve and loop curve.")}</div>
  ${rTable("Pressure drop of the loop, kPa", ["Item", "Drop"], [...P.items.map(i => [esc(i[0]), fx(i[1], 1)]), { k: "t", c: ["Total", fx(P.total, 1)] }, ["Pump rating", fx(P.rated, 1)]], [1], "sm")}
  ${rTable("Piping checks", ["Check", "Value", "Limit", "", "Result"], P.checks.map(c => [esc(c.what), fx(c.value, c.d), `${c.rule === "max" ? "at most" : "at least"} ${fx(c.limit, c.d)}`, c.unit, c.ok ? "Pass" : "Not met"]), [1, 2], "sm")}
  ${pic ? rFig(`<img src="${pic}" alt="Piping model of the retrofit">`, `3D piping model of the retrofit, drawn for the kick-off plant: ${P.lines.length} lines, ${fx(P.lines.reduce((s, l) => s + l.L, 0), 0)} m of pipe. The existing plant is shown faint.`) : ""}
  <section class="wide">${rBook("Line list", "lines", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14], "sm tg ln")}</section>` : ""}
  ${operateReport()}
  <h2>Second law</h2>
  ${rFig(exergySvg(720).svg, "Exergy lost, by option and place.")}
  ${rTable("Exergy balance", ["", ...IDS.map(hd)], [["Fuel exergy burned, MW", x => mw(x.fuel)], ["Exergy given to the process, MW", x => mw(x.out)], ["Exergy lost, MW", x => mw(x.lost)], ["Second-law efficiency", x => fx(x.psi * 100, 1) + " %"]].map(([l, f]) => [l, ...IDS.map(i => f(exergy(i)))]), [1, 2, 3, 4])}
  <p class="meta">${esc(exergyText())}</p>
  <h2>Economics</h2>
  <div class="two">${rFig(rChart(drawCash, 480, 300), "Cumulative after-tax cash, $M.")}${rFig(rChart(drawWaterfall, 480, 300), `NPV of ${id}, from its parts, $M.`)}</div>
  ${r && !r.none ? `${rFig(mcSvg(720, 230, r), `NPV of ${id} over ${MC_N.toLocaleString("en-CA")} runs. P10 ${money(r.p10)}, P50 ${money(r.p50)}, P90 ${money(r.p90)}; chance of a negative NPV ${fx(r.loss * 100, 1)} %.`)}${rTable("Ranges used in the runs", ["Variable", "Low", "Most likely", "High", "Basis"], mcSpec().map(x => [x.label, x.show(x.lo), x.show(x.ml), x.show(x.hi), esc(x.basis)]), [], "sm")}` : ""}
  <section class="wide">${rTable(`After-tax cash flow of ${id}, $M, incremental to today's plant`, ["Year", "0", ...a.map(y => String(y.year))], [cr("Utilisation, %", y => fx(y.u * 100, 0)), cr("Gas price, $/GJ", y => fx(y.gasPrice, 2)), cr("Carbon price, $/t", y => fx(y.carbon, 0)), cr("Fuel saved", y => M(y.fuelSaving)), cr("Carbon cost avoided", y => M(y.carbonSaving)), cr("Fan and pump power", y => M(y.powerSaving)), cr("Operating, maintenance", y => M(-y.om)), cr("Cash flow before tax", y => M(y.fuelSaving + y.carbonSaving + y.powerSaving - y.om), "", "t"), cr("Income tax", y => M(-y.tax)), cr("Capital", () => "", M(-o.capex)), cr("Cash flow after tax", y => M(y.cash), M(-o.capex), "t"), cr(`Present value at ${fx(inp.discountPct, 1)} %`, y => M(y.cash / Math.pow(dr, y.t)), M(-o.capex)), cr("Cumulative cash", y => M(cums[y.t - 1]), M(-o.capex))], num(a.length + 2), "cf")}
  ${(() => { const ue = unitEcon(); return `${rTable(`Unit economics, per ${ue.u}`, ue.head, ue.body, [2, 3, 4, 5], "sm")}<p class="meta">${esc(ue.note)}</p>`; })()}</section>
  <h2>Checks</h2>
  <p>${tie.plants ? `The app and the Excel model were compared cell by cell on ${tie.plants} plants: ${fx(tie.n, 0)} values, ${tie.bad ? `${tie.bad} of them different` : "all within 0.01 %"}.` : "The app and the Excel model are compared cell by cell under Checks, Excel tie-out."} ${old.length ? `Existing exchangers kept: ${old.map(u => esc(u.id)).join(", ")}.` : ""}</p>
  ${rTable("Design rules and model checks", ["Check", "Value", "Result"], [...RULES.map(x => [esc(x.label), "", x.test(inp) ? "Pass" : "Not met"]), ...F.map(f => [`${esc(f[1])}: ${esc(f[2])}`, esc(f[3] || ""), f[0] === "ok" ? "Pass" : f[0] === "warn" ? "Note" : "Not met"])], [1], "sm")}
  <h3>Published problems</h3>
  ${validationHtml().replace(/<details>[\s\S]*?<\/details>/g, "")}
  <h2>Basis and sources</h2>
  ${rTable("Assumptions and sources", ["Item", "Value used", "Source"], assumeRows().map(([x, b, c]) => [x, b, esc(c)]), [], "sm")}
  <h2 class="pb">Nomenclature</h2>
  ${nomenSections().map(([title, heads, rows]) => `<h3>${esc(title)}</h3>${rTable("", heads, rows.map(x => x.map(esc)), [], "sm")}`).join("")}
  <p class="meta">Screening-level results, AACE Class 5. Confirm the stream data with a process simulation and the prices with vendor quotes before detailed design.</p>`;
}

let reportBusy = false;
const reportPage = title => `<!DOCTYPE html><html lang="en" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(title)}</title><style>${[...document.querySelectorAll("style")].map(s => s.textContent).join("\n").replace(/@media print\s*\{/g, "@media all{")}
@media screen{body{display:block;overflow:auto}#report{max-width:270mm;margin:0 auto;padding:16px}#report .wide{width:auto}#report .prt{font:inherit;padding:8px 14px;margin:0 0 14px;border:1px solid #14171a;background:#fff;color:#14171a}}
@media screen and (max-width:900px){#report table{display:block;overflow-x:auto}#report .two{grid-template-columns:minmax(0,1fr)}#report .sheet .fs{overflow-x:auto}#report .sheet .fs svg{width:900px;height:auto;max-height:none;max-width:none}}
@media print{#report .prt{display:none}}</style></head><body><div id="report"><button type="button" class="prt" onclick="print()">Print or save as PDF</button>${$("report").innerHTML}</div></body></html>`;
async function saveReport() {
  if (!m || reportBusy) return; reportBusy = true; toast("Writing the report.");
  const root = document.documentElement, th = root.dataset.theme, keep = [sel, netSel], id = focusId(), wait = t => new Promise(r => setTimeout(r, t));
  let pic = ""; if (id === "S2" && pipe()) { try { pic = await Promise.race([cadPicture(1800, 940), wait(15000).then(() => "")]); } catch (e) { pic = ""; } }
  // The report is always printed on white, and shows the option in focus.
  root.dataset.theme = "light"; sel = id; netSel = null;
  try { $("report").innerHTML = reportHtml(pic); } catch (e) { console.error("report", e); }
  [sel, netSel] = keep;
  const name = `Heat Recovery report - ${id} - ${new Date().toISOString().slice(0, 10)}.pdf`, done = () => setTimeout(() => { $("report").innerHTML = ""; if (th) root.dataset.theme = th; else delete root.dataset.theme; reportBusy = false; }, 500);
  await Promise.all([...$("report").querySelectorAll("img")].map(i => i.decode ? i.decode().catch(() => { }) : 0));
  if (window.nativeApp && typeof window.nativeApp.printPdf === "function") { window.nativeApp.printPdf(name).then(rs => { if (rs && rs.saved) toast(`Report saved to ${rs.path}.`); done(); }, () => { toast("Could not save the report."); done(); }); return; }
  // Where the page may not print, the report is saved as a page of its own that opens and prints in any browser.
  if (window.nativeApp.platform === "viewer") { saveOut(name.replace(/pdf$/, "html"), reportPage(name.replace(/\.pdf$/, ""))); done(); return; }
  const prev = document.title; document.title = name.replace(/\.pdf$/, ""); await wait(50); try { window.print(); } finally { document.title = prev; done(); }
}
