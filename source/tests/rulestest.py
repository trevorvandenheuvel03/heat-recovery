from playwright.sync_api import sync_playwright
url = (__import__("pathlib").Path(__file__).resolve().parent.parent / "app" / "Heat Recovery.html").as_uri()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    errs = []
    ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda mm: errs.append(mm.text) if mm.type == "error" else None)
    pg.goto(url); pg.wait_for_timeout(1200)
    h0 = pg.inner_text("#ov-h")
    pg.evaluate("document.querySelectorAll('.grp').forEach(d=>d.open=true)")
    pg.fill("#in-acidGasPct", "0"); pg.dispatch_event("#in-acidGasPct", "input"); pg.wait_for_timeout(300)
    print("blocked:", pg.eval_on_selector("#block", "e=>!e.hidden"), "|", pg.inner_text("#block").split("\n")[0], "| heading unchanged:", pg.inner_text("#ov-h") == h0, "| bad field:", pg.eval_on_selector("#in-acidGasPct", "e=>e.closest('.fd').classList.contains('bad')"))
    pg.click("[data-fixrule='0']"); pg.wait_for_timeout(300)
    print("after fix:", pg.eval_on_selector("#block", "e=>e.hidden"), pg.inner_text("#out-acidGasPct"), "|", pg.inner_text("#ov-h"))
    pg.fill("#in-stackT", "110"); pg.dispatch_event("#in-stackT", "input"); pg.fill("#in-s4CutPct", "30"); pg.dispatch_event("#in-s4CutPct", "input"); pg.wait_for_timeout(300)
    print("two rules:", pg.eval_on_selector_all("#block li", "e=>e.length"))
    pg.click("#save-case"); print("save blocked placeholder:", pg.eval_on_selector("#case-name", "e=>e.placeholder"))
    pg.screenshot(path="shots/blocked.png")
    pg.click("#go-back"); pg.wait_for_timeout(300)
    print("go back:", pg.eval_on_selector("#block", "e=>e.hidden"), pg.inner_text("#out-stackT"), pg.inner_text("#out-s4CutPct"))
    # sweep many combos for false blocks
    res = pg.evaluate("""() => { const SF = window.SimpleFacility; let n=0, fails=[];
      for (const cap of [20,60,100,200,300]) for (const ag of [0.5,2,5,8]) for (const dt of [5,10,20,30]) for (const st of [120,150,200]) for (const ih of [true,false]) {
        n++; const i = {...SF.DEFAULTS, capacity:cap, acidGasPct:ag, dTmin:dt, stackT:st, inletHeater:ih}; let mm; try { mm = SF.compute(i); } catch(e) { fails.push([cap,ag,dt,st,ih,'throw']); continue; }
        if (!isFinite(mm.S2.econ.npv)) fails.push([cap,ag,dt,st,ih,'nan']); }
      return {n, fails: fails.slice(0,5), nf: fails.length}; }""")
    print("sweep:", res)
    # model checks through the app on a sample of combos
    bad = pg.evaluate("""async () => { const out=[]; const set=(k,v)=>{const el=document.getElementById('in-'+k); el.value=v; el.dispatchEvent(new Event('input',{bubbles:true}));};
      for (const [cap,ag,dt,st] of [[20,0.5,5,120],[300,8,30,200],[100,2,5,120],[300,0.5,30,120],[20,8,5,200],[200,5,20,150]]) {
        set('capacity',cap); set('acidGasPct',ag); set('dTmin',dt); set('stackT',st); await new Promise(r=>setTimeout(r,250));
        out.push([cap,ag,dt,st, document.getElementById('block').hidden ? 'ok' : document.getElementById('block').innerText.split('\\n').slice(0,2).join(' | ')]); }
      return out; }""")
    for r in bad: print("combo", r)
    pg.click('[data-preset="base"]'); pg.wait_for_timeout(300)
    # designer rules
    pg.click('.rail [data-go="pfd"]'); pg.click('[data-pfdview="designer"]'); pg.select_option("#d-tpl", "blank"); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelectorAll('#d-wrap').forEach(x=>x)")
    pg.click('[data-add="product"]'); pg.click('[data-add="feed"]'); pg.wait_for_timeout(100)
    pg.click("#d-connect")
    pg.click('#d-wrap [data-bid] >> nth=0'); print("product as source msg:", pg.inner_text("#d-msg"))
    pg.click('#d-wrap [data-bid] >> nth=1'); pg.click('#d-wrap [data-bid] >> nth=0'); pg.wait_for_timeout(100)
    print("feed->product edges:", pg.eval_on_selector_all("#d-wrap .ed", "e=>e.length"), "| msg:", pg.inner_text("#d-msg"))
    pg.select_option("#d-kind", "heat"); pg.wait_for_timeout(100)
    print("heat feed->product msg:", pg.inner_text("#d-msg"), "| kind now:", pg.eval_on_selector("#d-kind", "e=>e.value"))
    pg.click("#d-connect")
    # help panel
    pg.click("#open-help"); pg.wait_for_timeout(500)
    print("help note:", pg.inner_text("#ask-note"), "| guide topics:", pg.eval_on_selector_all("#guide details", "e=>e.length"))
    pg.screenshot(path="shots/help_none.png")
    print("errors", errs)
    ctx.close()
    # native mock for ask
    ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.add_init_script("""window.__asked=null; window.nativeApp={saveFile:()=>Promise.resolve({saved:false}), ai:{ status:()=>Promise.resolve({hasKey:!!window.__k, model:'claude-sonnet-5-5'}), set:(o)=>{window.__k=o.key; return Promise.resolve({ok:true});}, clear:()=>{window.__k=null; return Promise.resolve({ok:true});}, ask:(o)=>{window.__asked=o; return new Promise(r=>setTimeout(()=>r({text:'S2 wins because it recovers 5.51 MW of exhaust heat (Options screen).'}),300));} }};""")
    pg.goto(url); pg.wait_for_timeout(1000); pg.click("#open-help"); pg.wait_for_timeout(300)
    print("native setup shown:", pg.eval_on_selector("#ask-setup", "e=>!e.hidden"))
    pg.fill("#ai-key", "sk-ant-test-123"); pg.click("#ai-save"); pg.wait_for_timeout(300)
    print("ask box shown:", pg.eval_on_selector("#ask-box", "e=>!e.hidden"), "|", pg.inner_text("#ask-note"))
    pg.click("[data-sug] >> nth=0"); pg.wait_for_timeout(700)
    print("chat:", pg.inner_text("#ask-out").replace("\n", " / "))
    a = pg.evaluate("window.__asked")
    print("system has state:", "CURRENT STATE" in a["system"], "| msgs:", [m["role"] for m in a["messages"]], len(a["system"]))
    pg.screenshot(path="shots/help_native.png")
    print("errors", errs)
    b.close()
