/* ---------------- drawing set: the CAD sheets and renders that travel inside the Excel model ---------------- */
let dwList = null, dwBusy = null, dwT = { i: 0, k: 1, x: 0, y: 0, w: 0, h: 0 };
let xlZip = null;
const xlOpen = () => xlZip || (xlZip = JSZip.loadAsync(b64ToBytes(XL_TEMPLATE)));
async function loadSheets() {
  if (dwList) return dwList; if (dwBusy) return dwBusy;
  return dwBusy = (async () => { const z = await xlOpen(), idx = /*DWGS*/null || []; const out = []; for (const d of idx) { const f = z.file(d.file); if (f) out.push({ ...d, url: URL.createObjectURL(new Blob([await f.async("uint8array")], { type: /png$/.test(d.file) ? "image/png" : "image/jpeg" })) }); } dwList = out; dwBusy = null; return out; })();
}
async function drawSheets() {
  if (!vis("dwg")) return; if (!dwList) { $("dw-v").innerHTML = '<p class="cv-m">Opening the drawing set</p>'; try { await loadSheets(); } catch (e) { $("dw-v").innerHTML = '<p class="cv-m">The drawing set is not in this build.</p>'; return; } }
  if (!dwList.length) { $("dw-v").innerHTML = '<p class="cv-m">The drawing set is not in this build.</p>'; return; }
  if (!$("dw-l").children.length) { $("dw-l").innerHTML = dwList.map((d, i) => `<button type="button" data-dw="${i}"><img src="${d.url}" alt="">${esc(d.no ? `${d.no} ${d.title}` : d.title)}</button>`).join(""); $("dw-pick").innerHTML = dwList.map((d, i) => `<option value="${i}">${esc(d.no ? `${d.no}  ${d.title}` : d.title)}</option>`).join(""); }
  if (ui.dw >= 0 && ui.dw < dwList.length) dwT.i = ui.dw; sheetShow(dwT.i, true);
}
function sheetShow(i, keep) {
  i = (i + dwList.length) % dwList.length; const d = dwList[i], v = $("dw-v"), same = v.dataset.i === String(i) && v.querySelector("img"); dwT.i = ui.dw = i; save();
  document.querySelectorAll("[data-dw]").forEach(b => { const on = +b.dataset.dw === i; b.setAttribute("aria-pressed", String(on)); if (on && !keep) b.scrollIntoView({ block: "nearest" }); }); $("dw-pick").value = i;
  $("dw-n").textContent = `Sheet ${i + 1} of ${dwList.length}. ${atKickoff() ? "Matches this case." : "Drawn for the kick-off plant, not for this case."}`;
  if (same) return; v.dataset.i = i; v.innerHTML = ""; const im = new Image(); im.alt = d.title; im.draggable = false; im.onload = () => { dwT.w = im.naturalWidth; dwT.h = im.naturalHeight; sheetFit(); }; im.src = d.url; v.appendChild(im);
}
const dwApply = () => { const im = $("dw-v").querySelector("img"); if (im) im.style.transform = `translate(${dwT.x}px,${dwT.y}px) scale(${dwT.k})`; };
function sheetFit() { const v = $("dw-v"), W = v.clientWidth, H = v.clientHeight; if (!W || !dwT.w) return; dwT.k = Math.min((W - 16) / dwT.w, (H - 16) / dwT.h); dwT.x = (W - dwT.w * dwT.k) / 2; dwT.y = (H - dwT.h * dwT.k) / 2; dwApply(); }
{
  const v = $("dw-v"), pts = new Map(); let last = null;
  const zoom = (f, x, y) => { const k = Math.max(.05, Math.min(6, dwT.k * f)), q = k / dwT.k; dwT.x = x - (x - dwT.x) * q; dwT.y = y - (y - dwT.y) * q; dwT.k = k; dwApply(); };
  const rel = (x, y) => { const r = v.getBoundingClientRect(); return [x - r.left, y - r.top]; };
  v.addEventListener("wheel", ev => { ev.preventDefault(); zoom(Math.exp(-ev.deltaY * (ev.ctrlKey ? .01 : .0015)), ...rel(ev.clientX, ev.clientY)); }, { passive: false });
  v.addEventListener("pointerdown", ev => { pts.set(ev.pointerId, [ev.clientX, ev.clientY]); last = null; try { v.setPointerCapture(ev.pointerId); } catch (e) { } });
  v.addEventListener("pointermove", ev => { if (!pts.has(ev.pointerId)) return; const a = pts.get(ev.pointerId); pts.set(ev.pointerId, [ev.clientX, ev.clientY]); if (pts.size === 1) { dwT.x += ev.clientX - a[0]; dwT.y += ev.clientY - a[1]; dwApply(); } else { const [p, q] = [...pts.values()], d = Math.hypot(p[0] - q[0], p[1] - q[1]), c = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]; if (last) { dwT.x += c[0] - last[1]; dwT.y += c[1] - last[2]; zoom(d / last[0], ...rel(...c)); } last = [d, ...c]; } });
  const up = ev => { pts.delete(ev.pointerId); last = null; }; v.addEventListener("pointerup", up); v.addEventListener("pointercancel", up); v.addEventListener("dblclick", ev => { const f = Math.min((v.clientWidth - 16) / dwT.w, (v.clientHeight - 16) / dwT.h); if (dwT.k > f * 1.3) sheetFit(); else zoom(1 / dwT.k, ...rel(ev.clientX, ev.clientY)); });
}
document.addEventListener("click", ev => { const t = ev.target, b = t.closest("[data-dw]"); if (!dwList || !dwList.length) return; if (b) sheetShow(+b.dataset.dw); else if (t.closest("#dw-prev")) sheetShow(dwT.i - 1); else if (t.closest("#dw-next")) sheetShow(dwT.i + 1); else if (t.closest("#dw-fit")) sheetFit(); else if (t.closest("#dw-save")) { const d = dwList[dwT.i]; fetch(d.url).then(r => r.blob()).then(bl => saveOut(`${(d.no || d.title).replace(/[^\w\- ]+/g, "")}.${/png$/.test(d.file) ? "png" : "jpg"}`, bl, null)); } });
document.addEventListener("change", ev => { if (ev.target.id === "dw-pick" && dwList) sheetShow(+ev.target.value); });
