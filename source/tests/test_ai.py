"""Browser test of Ask and Build with Claude, with a stand-in for the API. No key and no connection needed.

Run from the source folder after python build_app.py:   python tests/test_ai.py
Uses the browser named in CHROME, or Playwright's own Chromium. Exits with status 1 if any check fails.
"""
import json, os, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
URL = (ROOT / "app" / "Heat Recovery.html").as_uri()
DESIGN = {"summary": "Sweet gas plant with inlet separation, TEG dehydration and two compression stages.",
          "blocks": [{"id": "f", "type": "feed", "label": "Raw gas", "x": 20, "y": 40}, {"id": "sep", "type": "separator", "label": "Inlet separator", "x": 20, "y": 40},
                     {"id": "teg", "type": "column", "label": "TEG contactor", "x": 20, "y": 40, "note": "duty 0.17 MW\nlean TEG 99.5 wt %"}, {"id": "c1", "type": "compressor", "label": "Stage 1 compressor"},
                     {"id": "c2", "type": "compressor", "label": "Stage 2 compressor"}, {"id": "p", "type": "product", "label": "Sales gas"},
                     {"id": "reg", "type": "column", "label": "TEG regenerator"}, {"id": "reb", "type": "reboiler", "label": "TEG reboiler"}, {"id": "stk", "type": "stack", "label": "Stack"}],
          "edges": [{"from": "f", "to": "sep", "kind": "gas"}, {"from": "sep", "to": "teg", "kind": "gas"}, {"from": "teg", "to": "c1", "kind": "gas"}, {"from": "c1", "to": "c2", "kind": "gas"}, {"from": "c2", "to": "p", "kind": "gas"},
                    {"from": "teg", "to": "reg", "kind": "liquid", "label": "rich TEG"}, {"from": "reg", "to": "teg", "kind": "liquid", "label": "lean TEG"}, {"from": "reb", "to": "reg", "kind": "liquid"},
                    # these four break a connection rule and must be dropped
                    {"from": "p", "to": "f", "kind": "gas"}, {"from": "c2", "to": "stk", "kind": "heat"}, {"from": "c1", "to": "c1", "kind": "gas"}, {"from": "ghost", "to": "p", "kind": "gas"}]}
fails, errs = [], []


def check(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what, flush=True)
    if not ok:
        fails.append(what)


def click(pg, sel, ms=300):
    pg.eval_on_selector(sel, "e => e.click()")
    pg.wait_for_timeout(ms)


def designer(pg):
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.docOpen = 'des'; document.body.appendChild(b); b.click(); b.remove(); }")
    pg.wait_for_timeout(300)


count = lambda pg, s: pg.eval_on_selector_all(s, "e => e.length")
with sync_playwright() as p:
    kw = {"args": ["--no-sandbox"]}
    if os.environ.get("CHROME"):
        kw["executable_path"] = os.environ["CHROME"]
    b = p.chromium.launch(**kw)
    # 1. installed app: the key lives in the app
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("window.__asked=null; window.nativeApp={saveFile:()=>Promise.resolve({saved:false}), ai:{status:()=>Promise.resolve({hasKey:true,model:'claude-sonnet-5-6'}), set:()=>Promise.resolve({ok:true}), clear:()=>Promise.resolve({ok:true}), ask:(o)=>{window.__asked=o; return new Promise(r=>setTimeout(()=>r({text:'Here is the design:\\n```json\\n'+JSON.stringify(" + json.dumps(DESIGN) + ")+'\\n```'}),300));}}};")
    pg.goto(URL)
    pg.wait_for_timeout(1500)
    designer(pg)
    check(pg.eval_on_selector("#ai-build-box", "e => !e.hidden"), "installed app: Build with Claude is offered")
    n0 = count(pg, "#d-wrap .pb")
    pg.fill("#ai-req", "Sweet gas plant: inlet separator, TEG dehydration, two-stage compression")
    click(pg, "#ai-build", 1300)
    check(count(pg, "#d-wrap .pb") == 9 and count(pg, "#d-wrap .ed") == 8, f"design loads with 9 units and 8 streams, the four bad ones dropped ({pg.inner_text('#ai-msg')[:90]})")
    a = pg.evaluate("window.__asked")
    check("PLANT DATA" in a["system"] and "CURRENT DESIGN" not in a["system"], "a new design gets the plant data, not the old drawing")
    g = pg.evaluate("[...document.querySelectorAll('#d-wrap .pb')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
    lap = [(i, j) for i in range(len(g)) for j in range(i) if g[i][0] < g[j][2] - 2 and g[j][0] < g[i][2] - 2 and g[i][1] < g[j][3] - 2 and g[j][1] < g[i][3] - 2]
    check(not lap, f"no unit lies on another after the arrangement {lap}")
    click(pg, "#d-undo")
    check(count(pg, "#d-wrap .pb") == n0, "undo brings back the previous design")
    click(pg, '[data-aimode="change"]')
    pg.fill("#ai-req", "add a stack")
    click(pg, "#ai-build", 1200)
    check("CURRENT DESIGN" in pg.evaluate("window.__asked")["system"], "a change sends the drawing on the page")
    pg.close()
    # 2. inside claude.ai: the page asks Claude itself
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("(()=>{ const D=" + json.dumps(DESIGN) + "; const fn=(input,opts)=>Promise.resolve({text:'Ask answer',truncated:false}); fn.json=(input,opts)=>{ window.__in=input; return new Promise(r=>setTimeout(()=>r(D),300)); }; window.claude={use:(n)=>Promise.resolve(n==='sample'?fn:null)}; })();")
    pg.goto(URL)
    pg.wait_for_timeout(1800)
    designer(pg)
    check(pg.eval_on_selector("#ai-build-box", "e => !e.hidden"), "artifact: Build with Claude is offered")
    pg.eval_on_selector_all("[data-aisug]", "e => e[1].click()")
    pg.wait_for_timeout(1200)
    check(count(pg, "#d-wrap .pb") == 9 and "drops any stream" in pg.evaluate("window.__in"), "artifact: a suggestion builds a design and sends the rules")
    pg.close()
    # 3. a plain browser without a key
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(URL)
    pg.wait_for_timeout(1200)
    designer(pg)
    check(pg.eval_on_selector("#ai-build-box", "e => e.hidden") and len(pg.inner_text("#ai-off")) > 20, "without a key the page says how to add one")
    b.close()
check(not errs, f"no page errors {errs[:3]}")
print(f"\n{len(fails)} failed" if fails else "\nAll AI checks pass")
sys.exit(1 if fails else 0)
