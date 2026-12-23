/* ==========================================================================
   EXCEL MODEL EXPORT (CHE 482)
   The workbook does its own calculation. The app hands it two things:
   1. the inputs of the current case, written into the blue cells of case 1;
   2. the app's own results, written into App_Check for the side check.
   patchWorkbook() writes both into the template (JSZip), forces a full
   recalculation when the file is opened, and returns the file bytes.
   ========================================================================== */
(function (root) {
  "use strict";
  const fin = v => typeof v === "number" && Number.isFinite(v);
  const STREAM_IDS = ["H1", "H2", "H3", "H4", "H5", "H6", "C1", "C2", "C3", "C4", "C5"];

  function caseData(m, SF, OM, extra = {}) {
    const inp = m.inp, A = OM ? OM.analyse(m, SF) : null, L = m.S2.loop, sim = extra.sim || {}, by = new Map(m.streams.map(s => [s.id, s]));
    const g = fn => { try { const v = fn(); return fin(v) ? v : ""; } catch (e) { return ""; } };
    const inputs = { capacity: inp.capacity, acidGasPct: inp.acidGasPct, utilPct: inp.utilPct, inletHeater: inp.inletHeater ? 1 : 0, inletPct: fin(Number(inp.inletPct)) ? Number(inp.inletPct) : 58, dTmin: inp.dTmin, gasPrice: inp.gasPrice,
      carbonPct: inp.carbonPct, discountPct: inp.discountPct, s4CutPct: inp.s4CutPct, stackT: m.basis.stackT, capexFactor: inp.capexFactor, life: m.utilization.length, fouling: inp.fouling === false ? 0 : 1, oilSupply: inp.oilSupply, units: inp.units === "boe" ? 1 : 0 };
    const results = { "S1.qhMin": m.targetsProc.qhMin, "S1.pinchHot": g(() => m.targetsProc.pinchHot), "S2.qhMin": m.targetsAll.qhMin, "base.qh": m.base.qh,
      "loop.aW": g(() => L.aW), "loop.pumpKw": g(() => L.pumpKw), "coil.dp": g(() => m.S2.coil.dp), "X.S2.psi": g(() => OM.exergy(m, "S2").psi), "trip.minPct": g(() => A.trip.pilot.minPct) };
    ["S1", "S2", "S4"].forEach(id => { const o = m[id]; Object.assign(results, { [`${id}.qh`]: o.qh, [`${id}.capex`]: o.capex, [`${id}.npv`]: o.econ.npv, [`${id}.irr`]: g(() => o.econ.irr), [`${id}.co2`]: o.econ.co2Year1, [`${id}.score`]: o.score }); });
    // plate, tubesheet and shell inlet of the new exchangers on the amine reboiler and the inlet gas heater
    const CAD = root.CadModel; if (CAD) ["C2", "C5"].forEach(c => { const x = m.S2.n.exchangers.find(z => z.type === "recovery" && z.cold === c), M = x ? CAD.mechanical(x, m.streams, L) : null;
      results[`mech.${c}.sh`] = M ? M.shell.t : 0; results[`mech.${c}.ts`] = M ? M.sheet.t : 0; results[`mech.${c}.S1n`] = M ? M.noz.find(n => n.tag === "S1").nps : 0; });
    Object.keys(inputs).forEach(k => { results["in." + k] = inputs[k]; });
    return { inputs, results, sim: Object.fromEntries(STREAM_IDS.map(id => [id, fin(sim[id]) ? sim[id] : ""])), names: Object.fromEntries(STREAM_IDS.map(id => [id, (by.get(id) || {}).name || ""])),
      selected: extra.selected || m.recommended.id, appVersion: extra.appVersion || "", exported: extra.exported || "" };
  }

  /* ------------------------------------------------------------------ writing into the template */
  const xmlEsc = s => String(s).replace(/[<>&"]/g, c => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;" }[c]));
  // { "Toggles": { D12: 2.73, ... }, "App_Check": { E7: 100, ... } }
  function cellsFor(data, map) {
    const out = {}, put = (sheet, ref, v) => { (out[sheet] = out[sheet] || {})[ref] = v; };
    Object.entries(map.cells).forEach(([k, c]) => { const v = data.inputs[k]; if (v === undefined) return; put(c.sheet, c.ref, c.map ? c.map[String(v)] : v * (c.mult || 1)); });
    map.results.forEach(r => { const v = data.results[r.key]; put("App_Check", r.ref, v === undefined ? "" : v); });
    Object.entries(map.sim || {}).forEach(([id, c]) => put(c.sheet, c.ref, data.sim[id]));
    return out;
  }
  function patchSheet(xml, cells) {
    let hit = 0;
    const out = xml.replace(/<c r="([A-Z]+[0-9]+)"([^>]*?)(\/>|>([\s\S]*?)<\/c>)/g, (all, ref, attrs) => {
      if (!(ref in cells)) return all;
      hit++;
      const v = cells[ref], s = (attrs.match(/ s="\d+"/) || [""])[0];
      if (typeof v === "number" && Number.isFinite(v)) return `<c r="${ref}"${s}><v>${v}</v></c>`;
      if (v === "" || v === null || v === undefined) return `<c r="${ref}"${s}/>`;
      return `<c r="${ref}"${s} t="inlineStr"><is><t xml:space="preserve">${xmlEsc(v)}</t></is></c>`;
    });
    return { xml: out, hit };
  }
  // Formula cells keep their old cached result until Excel recalculates; drop it so no viewer shows a stale number.
  const dropCached = xml => xml.replace(/(<c [^>]*?)( t="(?:n|str|b|e)")?>(<f[^>]*?(?:\/>|>[\s\S]*?<\/f>))<v>[\s\S]*?<\/v><\/c>/g, "$1>$3</c>");
  async function patchWorkbook(JSZip, bytes, map, data) {
    const zip = await JSZip.loadAsync(bytes), cells = cellsFor(data, map);
    for (const [sheet, c] of Object.entries(cells)) { const path = map.paths[sheet], f = path && zip.file(path); if (!f) throw new Error("Template is missing " + sheet); zip.file(path, patchSheet(await f.async("string"), c).xml); }
    for (const path of Object.keys(zip.files).filter(p => /^xl\/worksheets\/sheet\d+\.xml$/.test(p))) zip.file(path, dropCached(await zip.file(path).async("string")));
    const wbPath = "xl/workbook.xml", wb = await zip.file(wbPath).async("string");
    zip.file(wbPath, /<calcPr\b/.test(wb) ? wb.replace(/<calcPr\b([^>]*?)\s*\/>/, (a, at) => `<calcPr${at.replace(/\s*fullCalcOnLoad="[^"]*"/, "")} fullCalcOnLoad="1"/>`) : wb.replace("</workbook>", '<calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>'));
    zip.remove("xl/calcChain.xml");
    const ct = await zip.file("[Content_Types].xml").async("string");
    zip.file("[Content_Types].xml", ct.replace(/<Override PartName="\/xl\/calcChain\.xml"[^>]*\/>/, ""));
    const rels = await zip.file("xl/_rels/workbook.xml.rels").async("string");
    zip.file("xl/_rels/workbook.xml.rels", rels.replace(/<Relationship [^>]*Target="\/?(?:xl\/)?calcChain\.xml"[^>]*\/>/, ""));
    return zip.generateAsync({ type: "uint8array", compression: "DEFLATE", mimeType: map.mime });
  }

  const api = { caseData, cellsFor, patchSheet, patchWorkbook, dropCached, STREAM_IDS };
  if (typeof module === "object" && module.exports) module.exports = api;
  root.XLExport = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
