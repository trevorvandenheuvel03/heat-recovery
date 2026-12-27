"""Browser test of the whole workspace: documents, options, selection, inputs, menus, 3D tools, files and the phone layout.

Run from the source folder after python build_app.py:
    python tests/test_workspace.py [desktop|3d|files|viewer|phone ...]
Uses the browser named in CHROME, or Playwright's own Chromium. Exits with status 1 if any check fails.
"""
import base64, io, json, os, pathlib, re, sys, tempfile, zipfile
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
URL = (ROOT / "web" / "index.html").as_uri()
PARTS = sys.argv[1:] or ["desktop", "3d", "files", "viewer", "phone"]
OUT = pathlib.Path(tempfile.mkdtemp())
DOCS = ["sum", "flow", "book", "heat", "targets", "net", "hx", "hyd", "oper", "exergy", "opts", "econ", "study", "check", "tie", "dwg", "basis", "des"]
fails, errs = [], []


def check(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what, flush=True)
    if not ok:
        fails.append(what)


def text(pg, sel):
    return pg.eval_on_selector(sel, "e => e.innerText.replace(/\\s+/g, ' ').trim()")


def click(pg, sel):
    pg.eval_on_selector(sel, "e => e.click()")


def open_doc(pg, k, ms=350):
    pg.evaluate("k => { const b = document.createElement('button'); b.dataset.docOpen = k; document.body.appendChild(b); b.click(); b.remove(); }", k)
    pg.wait_for_timeout(ms)


def bad_text(pg):
    """Words that must never reach the screen."""
    t = pg.evaluate("document.body.innerText")
    return re.findall(r".{0,30}(?:undefined|NaN|\[object|Infinity|\bnull\b).{0,30}", t)[:3]


def setv(pg, k, v):
    pg.evaluate("([k, v]) => { const e = document.getElementById('in-' + k); if (e.type === 'checkbox') e.checked = v; else e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); }", [k, v])
    pg.wait_for_timeout(250)


with sync_playwright() as p:
    kw = {"args": ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader", "--disable-background-networking", "--disable-sync", "--no-first-run"]}
    if os.environ.get("CHROME"):
        kw["executable_path"] = os.environ["CHROME"]
    b = p.chromium.launch(**kw)

    def page(w=1440, h=900, state=None, init=None, **o):
        c = b.new_context(viewport={"width": w, "height": h}, accept_downloads=True, **o)
        pg = c.new_page()
        pg.set_default_timeout(15000)
        pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
        pg.on("console", lambda mm: errs.append(mm.text[:300]) if mm.type == "error" else None)
        if init:
            pg.add_init_script(init)
        if state:
            pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.setItem('uw-hr-app-v3', %s); }" % json.dumps(json.dumps(state)))
        pg.goto(URL)
        pg.wait_for_timeout(1500)
        return pg

    if "desktop" in PARTS:
        pg = page()
        # 1. the toolbar shows the results of the engine, for every option
        for o in ("A", "S4", "S1", "S2"):
            click(pg, f'#seg [data-sel="{o}"]')
            pg.wait_for_timeout(200)
            m = pg.evaluate("""o => { const m = SimpleFacility.compute(SimpleFacility.DEFAULTS), x = o === 'A' ? m.base : m[o]; return { qh: x.qh, npv: o === 'A' ? null : x.econ.npv, capex: o === 'A' ? null : x.capex }; }""", o)
            r = text(pg, "#tb-r")
            ok = f"{m['qh'] / 1000:.2f} MW" in r and (o == "A" or (f"${m['capex'] / 1e6:.2f}M" in r and f"{abs(m['npv']) / 1e6:.2f}M" in r))
            check(ok, f"{o}: toolbar equals the engine ({r[:60]})")
            for k in DOCS:
                open_doc(pg, k, 900 if k == "dwg" else 150)
                n = pg.evaluate("document.querySelector('.doc.on').innerText.trim().length + document.querySelectorAll('.doc.on svg, .doc.on img').length * 50")
                t = bad_text(pg)
                if n < 60 or t:
                    check(False, f"{o}, {k}: page has content ({n}) and no raw values {t}")
            check(True, f"{o}: {len(DOCS)} documents drawn")
        # 2. everything in the explorer opens a property sheet
        pg.evaluate("document.querySelectorAll('#ex-t details').forEach(d => { d.open = true; })")
        pg.wait_for_timeout(200)
        keys = pg.evaluate("[...new Set([...document.querySelectorAll('#ex-t [data-obj]')].map(e => e.dataset.obj))]")
        open_doc(pg, "flow")
        n0 = 0
        for k in keys:
            click(pg, f'#ex-t [data-obj="{k}"]')
            rows = pg.evaluate("document.querySelectorAll('#pr-obj tr').length")
            t = bad_text(pg)
            on = pg.evaluate("k => { const g = [...document.querySelectorAll('#fs>svg [data-obj]')].filter(e => e.dataset.obj === k); return g.length ? g.some(e => e.classList.contains('on')) : null; }", k)
            if (rows < 1 and not text(pg, "#pr-obj")) or t or on is False:
                check(False, f"property sheet of {k}: {rows} rows {t}, marked on the sheet {on}")
            n0 += 1
        check(n0 > 60, f"{n0} items: each has a property sheet and is marked on the flowsheet")
        # the other way: a click on the flowsheet selects
        click(pg, '[data-fz="fit"]')
        q = pg.eval_on_selector('#fs>svg [data-obj="unit:WHRU"] .ho', "e => { const r = e.getBoundingClientRect(); return [r.left + 6, r.top + 6]; }")
        pg.mouse.click(*q)
        pg.wait_for_timeout(200)
        check("Exhaust coil" in text(pg, "#pr-obj"), "a click on the WHRU symbol opens its sheet")
        # 3. search, tabs, split view
        pg.fill("#ex-q", "HO-101")
        pg.wait_for_timeout(200)
        check(pg.evaluate("document.querySelectorAll('#ex-t [data-obj]').length") == 1, "the explorer finds one line for HO-101")
        pg.fill("#ex-q", "")
        click(pg, "#tab-split")
        pg.wait_for_timeout(400)
        check(pg.evaluate("[...document.querySelectorAll('.doc')].filter(d => d.offsetWidth > 100).length") == 2, "two documents side by side")
        click(pg, "#tab-split")
        n = pg.evaluate("document.querySelectorAll('[data-doc-tab]').length")
        click(pg, '[data-doc-x="flow"]')
        pg.wait_for_timeout(150)
        check(pg.evaluate("document.querySelectorAll('[data-doc-tab]').length") == n - 1, "a tab closes")
        click(pg, "#tab-add")
        click(pg, '#filemenu [data-mi="doc:flow"]')
        pg.wait_for_timeout(200)
        check(pg.evaluate("document.querySelector('.doc.on').dataset.doc") == "flow", "and opens again from the + menu")
        # 4. menus
        for k in ("file", "view", "run", "tools", "help"):
            click(pg, f'[data-menu="{k}"]')
            n = pg.evaluate("document.querySelectorAll('#filemenu button').length")
            check(n >= 3, f"menu {k}: {n} entries")
            pg.keyboard.press("Escape")
        for a, sel in (("about", "#about"), ("nomen", "#nomen")):
            click(pg, '[data-menu="help"]')
            click(pg, f'#filemenu [data-mi="{a}"]')
            pg.wait_for_timeout(150)
            check(pg.eval_on_selector(sel, "e => e.open"), f"dialog {a} opens")
            pg.keyboard.press("Escape")
        # 5. inputs: a normal change, a broken rule with its fix, and the way back
        click(pg, '#pr [data-ptab="inp"]')
        setv(pg, "capacity", 200)
        check("200 MMscf/d" in text(pg, "#sb"), "plant size 200 MMscf/d is solved")
        t0 = text(pg, "#tb-r")
        setv(pg, "oilSupply", 180)
        check(pg.eval_on_selector("#block", "e => !e.hidden") and text(pg, "#tb-r") == t0, "oil at 180 °C is refused and the last results stay")
        click(pg, "#go-back")
        pg.wait_for_timeout(200)
        check(pg.eval_on_selector("#block", "e => e.hidden") and pg.eval_on_selector("#in-oilSupply", "e => e.value") == "165", "go back restores the input")
        setv(pg, "acidGasPct", 0)
        click(pg, "[data-fixrule='0']")
        pg.wait_for_timeout(200)
        check(pg.eval_on_selector("#block", "e => e.hidden"), "the offered fix solves a broken rule")
        pg.fill("#case-name", "Test case")
        click(pg, "#save-case")
        pg.wait_for_timeout(200)
        check("Test case" in text(pg, "#tb-case"), "a saved case is in the case list")
        # 6. unusual plants: every document, no errors, no raw values
        for name, ch in (("smallest", {"capacity": 20, "acidGasPct": .5}), ("largest and sour", {"capacity": 300, "acidGasPct": 8}), ("no winter heater", {"inletHeater": False}), ("no oil loop", {"capacity": 20, "acidGasPct": .5, "stackT": 120, "oilSupply": 140}), ("boe units", {"units": "boe"})):
            c2 = page(state={"inp": ch, "sel": "S2"})
            t = []
            for k in DOCS:
                open_doc(c2, k, 120)
                t += [f"{k}: {x}" for x in bad_text(c2)]
            check(not t, f"{name}: every document draws {t[:3]}")
            c2.close()
        # 7. the Excel tie-out runs by itself
        pg2 = page()
        for _ in range(60):
            s = text(pg2, "#sb")
            if "values agree" in s or "different" in s:
                break
            pg2.wait_for_timeout(500)
        check("4,475 values agree" in s, f"status bar: {re.search(r'Excel tie-out[^.]*', s).group(0)[:60] if 'Excel' in s else s[:80]}")
        pg2.close()
        pg.close()

    if "3d" in PARTS:
        pg = page(1366, 860)
        click(pg, '#seg [data-sel="S2"]')
        open_doc(pg, "model", 6500)
        check(pg.evaluate("document.querySelectorAll('.cv-t').length") > 10, "piping model: tags are placed")
        for v in ("top", "n", "e", "iso"):
            if pg.query_selector(f'[data-c3v="{v}"]'):
                click(pg, f'[data-c3v="{v}"]')
                pg.wait_for_timeout(200)
        acts = pg.evaluate("[...document.querySelectorAll('#cv-b [data-c3]')].map(e => e.dataset.c3)")
        for a in acts:
            if pg.query_selector(f'#cv-b [data-c3="{a}"]'):
                click(pg, f'#cv-b [data-c3="{a}"]')
                pg.wait_for_timeout(250)
        check(True, f"piping model: {len(acts)} tools pressed")
        for s in pg.evaluate("[...document.querySelectorAll('#cv-b select')].map(e => e.id)"):
            for o in pg.evaluate("s => [...document.getElementById(s).options].map(o => o.value)", s):
                if pg.query_selector("#" + s):
                    pg.evaluate("([s, o]) => { const e = document.getElementById(s); e.value = o; e.dispatchEvent(new Event('change', { bubbles: true })); }", [s, o])
                    pg.wait_for_timeout(150)
        check(True, "piping model: every area, colour, existing-plant and section choice")
        click(pg, '[data-mview="hx"]')
        pg.wait_for_timeout(1500)
        for u in pg.evaluate("[...document.querySelectorAll('#hv-u option')].map(o => o.value)"):
            pg.select_option("#hv-u", u)
            pg.wait_for_timeout(600)
            check(pg.evaluate("document.querySelectorAll('.cv-t').length") >= 3 and len(text(pg, "#cv-n")) > 30, f"inside view of {u}")
        # plant tour
        click(pg, '[data-mview="live"]')
        pg.wait_for_timeout(3000)
        capex = pg.evaluate("SimpleFacility.compute(SimpleFacility.DEFAULTS).S2.capex / 1e6")
        click(pg, "[data-p3build]")
        pg.wait_for_timeout(700)
        click(pg, '.p3-cap [data-t="pause"]')
        n, tot, last = int(text(pg, ".p3-cap-b span").split("/")[1]), 0, ""
        for i in range(n):
            if i:
                click(pg, '.p3-cap [data-t="next"]')
                pg.wait_for_timeout(250)
            last = text(pg, ".p3-capv")
            a = re.search(r"\+\$([\d.]+)M", last)
            tot += float(a.group(1)) if a else 0
        check(abs(tot - capex) < .05 and f"${capex:.2f}M of ${capex:.2f}M" in last, f"build S2: {n} steps add up to ${tot:.2f}M of ${capex:.2f}M")
        click(pg, '.p3-cap [data-t="end"]')
        click(pg, "[data-p3why]")
        pg.wait_for_timeout(600)
        check("Why S2 beats" in text(pg, ".p3-why:not([hidden])"), "why S2 panel")
        click(pg, "[data-p3op]")
        pg.wait_for_timeout(600)
        seen = set()
        for f in ("1", "0.75", "0.5"):
            click(pg, f'.p3-op [data-o="f"][data-v="{f}"]')
            pg.wait_for_timeout(250)
            seen.add(text(pg, ".p3-op ul")[:80])
        check(len(seen) >= 2 and "Every exchanger carries its duty" in " ".join(seen), "operating range answers to throughput")
        click(pg, "[data-p3op]")
        click(pg, "[data-p3trip]")
        pg.wait_for_timeout(1500)
        check("Turbine trip" in text(pg, ".p3-trip"), "turbine-trip playback")
        click(pg, '.p3-trip [data-tr="close"]')
        click(pg, "[data-p3take]")
        pg.wait_for_timeout(300)
        check("inch" in text(pg, ".p3-take") or "in." in text(pg, ".p3-take"), "piping take-off")
        click(pg, "[data-p3take]")
        click(pg, "[data-p3tour]")
        pg.wait_for_timeout(600)
        check("Montney" in text(pg, ".p3-cap"), "guided tour starts in the field")
        click(pg, '.p3-cap [data-t="end"]')
        with pg.expect_download() as d:
            click(pg, "[data-p3img]")
        d.value.save_as(OUT / "tour.png")
        check((OUT / "tour.png").stat().st_size > 50000, "tour picture saved")
        click(pg, '[data-p3src="design"]')
        pg.wait_for_timeout(1500)
        check("from the Designer" in text(pg, "#p3-title"), "designer drawing in 3D")
        check(not bad_text(pg), "no raw values in the 3D pages")
        # other options in the piping model and the tour
        click(pg, '[data-p3src="option"]')
        for o in ("A", "S4", "S1"):
            click(pg, f'#seg [data-sel="{o}"]')
            pg.wait_for_timeout(700)
            for v in ("cad", "hx", "live"):
                click(pg, f'[data-mview="{v}"]')
                pg.wait_for_timeout(700)
        check(True, "3D views of today's plant, S4 and S1")
        pg.close()

    if "files" in PARTS:
        pg = page()
        with pg.expect_download() as d:
            pg.keyboard.press("Control+s")
        d.value.save_as(OUT / "p.json")
        j = json.loads((OUT / "p.json").read_text())
        check(j.get("app") == "Heat Recovery", f"project file saved ({', '.join(list(j)[:7])})")
        with pg.expect_download(timeout=60000) as d:
            pg.keyboard.press("Control+e")
        f = OUT / d.value.suggested_filename
        d.value.save_as(f)
        check(f.suffix in (".xlsm", ".xlsx") and f.stat().st_size > 2_000_000, f"Excel model exported: {f.name}, {f.stat().st_size / 1e6:.1f} MB")
        # book tables, designer and drawings save too
        open_doc(pg, "des")
        n = pg.evaluate("document.querySelectorAll('#d-wrap .pb').length")
        check(n >= 14, f"designer opens with a copy of S2 ({n} units)")
        click(pg, '[data-add="pump"]')
        check(pg.evaluate("document.querySelectorAll('#d-wrap .pb').length") == n + 1, "a unit is added")
        click(pg, "#d-undo")
        check(pg.evaluate("document.querySelectorAll('#d-wrap .pb').length") == n, "and undone")
        box = pg.eval_on_selector('#d-wrap [data-bid="gt"] rect.bx', "e => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
        pg.mouse.move(*box)
        pg.mouse.down()
        pg.mouse.move(box[0] + 60, box[1] + 30, steps=5)
        pg.mouse.up()
        b2 = pg.eval_on_selector('#d-wrap [data-bid="gt"] rect.bx', "e => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
        check(b2[0] - box[0] > 30, "a unit moves with the mouse")
        pg.select_option("#d-tpl", "blank")
        click(pg, '[data-add="product"]')
        pg.mouse.click(700, 600)
        click(pg, '[data-add="feed"]')
        click(pg, "#d-connect")
        ids, msg = pg.evaluate("[...document.querySelectorAll('#d-wrap .pb')].map(e => e.dataset.bid)"), ""
        for i in ids:
            q = pg.evaluate("i => { const r = document.querySelector(`#d-wrap [data-bid='${i}'] rect.bx`).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }", i)
            pg.mouse.click(*q)
            msg = msg or text(pg, "#d-msg")
        check("end point" in msg, "a stream that starts at a product is refused")
        for k in ("svg", "png", "json"):
            with pg.expect_download() as d:
                click(pg, f'[data-dexp="{k}"]')
            d.value.save_as(OUT / f"d.{k}")
            check((OUT / f"d.{k}").stat().st_size > 200, f"designer {k} saved")
        # report: the printed page
        pg.evaluate("window.print = () => { const r = document.getElementById('report'); window.printed = [r.textContent, r.querySelectorAll('figure').length, r.querySelectorAll('table').length, r.querySelectorAll('img').length]; }; 1")   # the 1 keeps Playwright from calling the function itself
        pg.keyboard.press("Control+p")
        pg.wait_for_function("!!window.printed", timeout=40000)
        t, nf, nt, ni = pg.evaluate("window.printed")
        check(len(t) > 20000 and "undefined" not in t and "NaN" not in t and nf >= 12 and nt >= 25 and ni == 1, f"report: {len(t):,} characters, {nf} figures, {nt} tables, {ni} picture of the piping model")
        # open the saved project in a fresh browser
        p2 = page()
        with p2.expect_file_chooser() as fc:
            p2.keyboard.press("Control+o")
        j["inputs" if "inputs" in j else "inp"]["capacity"] = 150
        (OUT / "p2.json").write_text(json.dumps(j))
        fc.value.set_files(OUT / "p2.json")
        p2.wait_for_timeout(800)
        check("150 MMscf/d" in text(p2, "#sb"), "a project opens with its inputs")
        p2.close()
        pg.close()

    if "viewer" in PARTS:
        # a page viewer that blocks printing and direct downloads and takes only some file types
        pg = page(init="""window.saves = []; window.print = () => { window.printed = 1; };
          const OK = "gif png jpg jpeg webp mp4 webm mov txt json md docx pptx epub csv ttf html svg pdf xlsx zip".split(" ");
          window.claude = { use: async n => n !== "downloads" ? null : { save: async ({ filename, data }) => {
            if (!OK.includes(filename.split(".").pop().toLowerCase())) throw { code: "rejected_extension", message: filename };
            const a = new Uint8Array(await new Blob([data]).arrayBuffer()); if (!a.length) throw { code: "bad_request" };
            let s = ""; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode.apply(null, a.subarray(i, i + 32768));
            window.saves.push([filename, btoa(s)]); return { status: "saved" }; } } };""")

        def saved(act, ms=60000):
            n = pg.evaluate("window.saves.length")
            act()
            pg.wait_for_function("n => window.saves.length > n", arg=n, timeout=ms)
            name, data = pg.evaluate("window.saves[window.saves.length - 1]")
            return name, base64.b64decode(data)
        name, data = saved(lambda: pg.keyboard.press("Control+e"))
        z = zipfile.ZipFile(io.BytesIO(data))
        check(name.endswith(".zip") and z.namelist()[0].endswith(".xlsm") and len(z.read(z.namelist()[0])) > 2_000_000, f"viewer: Excel model saved in {name}")
        name, data = saved(lambda: pg.keyboard.press("Control+s"))
        check(name.endswith(".json") and json.loads(data).get("app") == "Heat Recovery", f"viewer: project saved as {name}")
        name, data = saved(lambda: pg.keyboard.press("Control+p"))
        (OUT / "report.html").write_bytes(data)
        check(name.endswith(".html") and not pg.evaluate("!!window.printed"), f"viewer: report saved as {name}, {len(data) / 1e6:.1f} MB")
        open_doc(pg, "hx", 900)
        for sel, ext in (("#cad-one", ".dxf"), ("#cad-all", ".dxf")):
            name, data = saved(lambda: click(pg, sel))
            inner = zipfile.ZipFile(io.BytesIO(data)).namelist()
            check(name.endswith(".zip") and inner and all(i.endswith(ext) for i in inner), f"viewer: {len(inner)} drawing file(s) in {name}")
        open_doc(pg, "book", 500)
        name, data = saved(lambda: click(pg, "#book-csv"))
        check(name.endswith(".csv") and data.count(b"\n") > 5, f"viewer: table saved as {name}")
        for w, h in ((1200, 900), (390, 760)):
            r = b.new_page(viewport={"width": w, "height": h})
            r.on("pageerror", lambda e: errs.append(str(e)[:300]))
            r.goto((OUT / "report.html").as_uri())
            r.wait_for_timeout(800)
            q = r.evaluate("({ t: document.body.innerText.length, f: document.querySelectorAll('figure').length, w: document.documentElement.scrollWidth, img: [...document.images].every(i => i.naturalWidth > 100) })")
            check(q["t"] > 20000 and q["f"] >= 12 and q["w"] <= w and q["img"], f"viewer: the saved report opens at {w} px {q}")
            if os.environ.get("SHOTS"):
                r.screenshot(path=f"{os.environ['SHOTS']}/report_{w}.png", full_page=False)
                r.pdf(path=f"{os.environ['SHOTS']}/report_{w}.pdf", prefer_css_page_size=True, print_background=True)
            r.close()
        pg.close()

    if "phone" in PARTS:
        for w, h, dark in ((390, 760, False), (360, 640, True)):
            pg = page(w, h, device_scale_factor=2, is_mobile=True, has_touch=True, color_scheme="dark" if dark else "light")
            wide = []
            for k in DOCS + ["model"]:
                open_doc(pg, k, 3500 if k == "model" else 250)
                sw = pg.evaluate("[document.documentElement.scrollWidth, document.querySelector('.doc.on').scrollWidth - document.querySelector('.doc.on').clientWidth]")
                if sw[0] > w or sw[1] > 1:
                    wide.append((k, sw))
            check(not wide, f"phone {w} px{', dark' if dark else ''}: no page is wider than the screen {wide}")
            open_doc(pg, "flow")
            q = pg.eval_on_selector('#fs>svg [data-obj="unit:E-01"] .ho', "e => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
            pg.touchscreen.tap(*q)
            pg.wait_for_timeout(500)
            check(pg.evaluate("document.body.classList.contains('m-pr')") and "amine reboiler" in text(pg, "#pr-obj"), "a tap on E-01 opens its sheet")
            click(pg, '#pr [data-pane="pr"]')
            for k in ("ex", "flow", "model", "sum", "inp"):
                click(pg, f'[data-mn="{k}"]')
                pg.wait_for_timeout(250)
            check(pg.evaluate("document.body.classList.contains('m-pr')"), "bottom navigation reaches the inputs")
            small = pg.evaluate("[...document.querySelectorAll('#mn button, .tb select, .tb button')].filter(e => e.offsetHeight && e.offsetHeight < 32).length")
            check(small == 0, "main buttons are at least 32 px high")
            for i in ("ex", "pr"):
                pg.evaluate("k => { const b = document.querySelector(`#${k} [data-pane='${k}']`); if (document.body.classList.contains('m-' + k)) b.click(); }", i)
            pg.wait_for_timeout(500)
            pg.tap('[data-menu="all"]')
            pg.wait_for_timeout(300)
            n, box = pg.evaluate("(() => { const e = document.getElementById('filemenu'), r = e.getBoundingClientRect(); return [e.querySelectorAll('button').length, [r.left, r.right, r.bottom]]; })()")
            check(n > 20 and box[0] >= 0 and box[1] <= w and box[2] <= h, f"the menu opens on the screen ({n} entries, {[round(x) for x in box]})")
            pg.tap('#filemenu [data-mi="doc:net"]')
            pg.wait_for_timeout(400)
            check(pg.evaluate("document.querySelector('.doc.on').dataset.doc") == "net" and pg.evaluate("document.getElementById('filemenu').hidden"), "and leads to a document")
            pg.close()

    check(not errs, f"no script errors {errs[:4]}")
    b.close()

print(f"\n{len(fails)} failed" if fails else "\nAll workspace checks pass")
sys.exit(1 if fails else 0)
