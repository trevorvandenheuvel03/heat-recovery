import json
from playwright.sync_api import sync_playwright
DESIGN = {"summary": "Sweet gas plant with inlet separation, TEG dehydration and two compression stages.",
  "blocks": [{"id": "f", "type": "feed", "label": "Raw gas", "x": 20, "y": 40}, {"id": "sep", "type": "separator", "label": "Inlet separator", "x": 20, "y": 40},
             {"id": "teg", "type": "column", "label": "TEG contactor", "x": 20, "y": 40, "note": "duty 0.17 MW\nlean TEG 99.5 wt %"}, {"id": "c1", "type": "compressor", "label": "Stage 1 compressor"},
             {"id": "c2", "type": "compressor", "label": "Stage 2 compressor"}, {"id": "p", "type": "product", "label": "Sales gas"},
             {"id": "reg", "type": "column", "label": "TEG regenerator"}, {"id": "reb", "type": "reboiler", "label": "TEG reboiler"}, {"id": "stk", "type": "stack", "label": "Stack"}],
  "edges": [{"from": "f", "to": "sep", "kind": "gas"}, {"from": "sep", "to": "teg", "kind": "gas"}, {"from": "teg", "to": "c1", "kind": "gas"}, {"from": "c1", "to": "c2", "kind": "gas"}, {"from": "c2", "to": "p", "kind": "gas"},
            {"from": "teg", "to": "reg", "kind": "liquid", "label": "rich TEG"}, {"from": "reg", "to": "teg", "kind": "liquid", "label": "lean TEG"}, {"from": "reb", "to": "reg", "kind": "liquid"},
            {"from": "p", "to": "f", "kind": "gas"}, {"from": "c2", "to": "stk", "kind": "heat"}, {"from": "c1", "to": "c1", "kind": "gas"}, {"from": "ghost", "to": "p", "kind": "gas"}]}
url = (__import__("pathlib").Path(__file__).resolve().parent.parent / "app" / "Heat Recovery.html").as_uri()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    errs = []
    # 1) installed-app path (mocked API)
    pg = b.new_page(viewport={"width": 1440, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("window.__asked=null; window.nativeApp={saveFile:()=>Promise.resolve({saved:false}), ai:{status:()=>Promise.resolve({hasKey:true,model:'claude-sonnet-5-5'}), set:()=>Promise.resolve({ok:true}), clear:()=>Promise.resolve({ok:true}), ask:(o)=>{window.__asked=o; return new Promise(r=>setTimeout(()=>r({text:'Here is the design:\\n```json\\n'+JSON.stringify(" + json.dumps(DESIGN) + ")+'\\n```'}),300));}}};")
    pg.goto(url); pg.wait_for_timeout(1200)
    pg.click('.rail [data-go="pfd"]'); pg.click('[data-pfdview="designer"]'); pg.wait_for_timeout(300)
    print("builder visible:", pg.eval_on_selector("#ai-build-box", "e=>!e.hidden"))
    pg.fill("#ai-req", "Sweet gas plant: inlet separator, TEG dehydration, two-stage compression"); pg.click("#ai-build"); pg.wait_for_timeout(1200)
    print("msg:", pg.inner_text("#ai-msg"))
    print("units:", pg.eval_on_selector_all("#d-wrap .pb", "e=>e.length"), "streams:", pg.eval_on_selector_all("#d-wrap .ed", "e=>e.length"), "| name:", pg.eval_on_selector("#d-name", "e=>e.value"))
    a = pg.evaluate("window.__asked"); print("maxTokens:", a["maxTokens"], "| plant data sent:", "PLANT DATA" in a["system"], "| change mode:", "CURRENT DESIGN" in a["system"])
    pg.screenshot(path="shots/ai_build_native.png")
    pg.click("#d-undo"); pg.wait_for_timeout(200); print("undo -> units:", pg.eval_on_selector_all("#d-wrap .pb", "e=>e.length"))
    pg.click('[data-aimode="change"]'); pg.fill("#ai-req", "add a stack"); pg.click("#ai-build"); pg.wait_for_timeout(1000)
    a = pg.evaluate("window.__asked"); print("change mode sends current design:", "CURRENT DESIGN" in a["system"])
    pg.click("#d-arrange"); pg.wait_for_timeout(200); print("arrange msg:", pg.inner_text("#d-msg"))
    pg.close()
    # 2) web-version path (mocked Claude sample capability)
    pg = b.new_page(viewport={"width": 1440, "height": 900}); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("""(()=>{ const D=""" + json.dumps(DESIGN) + """; const fn=(input,opts)=>Promise.resolve({text:'Ask answer',truncated:false}); fn.json=(input,opts)=>{ window.__in=input; return new Promise(r=>setTimeout(()=>r(D),300)); };
      window.claude={use:(n)=>Promise.resolve(n==='sample'?fn:null)}; })();""")
    pg.goto(url); pg.wait_for_timeout(1500)
    pg.click('.rail [data-go="pfd"]'); pg.click('[data-pfdview="designer"]'); pg.wait_for_timeout(300)
    print("web builder visible:", pg.eval_on_selector("#ai-build-box", "e=>!e.hidden"))
    pg.click('[data-aisug] >> nth=1'); pg.wait_for_timeout(1000)
    print("web msg:", pg.inner_text("#ai-msg")[:200])
    print("web input has rules:", "drops any stream" in pg.evaluate("window.__in"))
    pg.close()
    # 3) no AI available
    pg = b.new_page(viewport={"width": 1440, "height": 900}); pg.goto(url); pg.wait_for_timeout(1000)
    pg.click('.rail [data-go="pfd"]'); pg.click('[data-pfdview="designer"]'); pg.wait_for_timeout(300)
    print("plain browser:", pg.eval_on_selector("#ai-build-box", "e=>e.hidden"), "|", pg.inner_text("#ai-off"))
    print("errors", errs)
    b.close()
