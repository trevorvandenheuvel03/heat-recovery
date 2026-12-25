"""Checks the Heat Network screen and the exported Excel model for several plants.

Run from the source folder after python build_app.py:
    python tests/test_network_export.py [folder for the exported files]
The exported workbooks are recalculated in LibreOffice and their comparison with the app on Checks is read back.
Uses the browser named in CHROME, or Playwright's own Chromium. Exits with status 1 if any check fails.
"""
import base64, json, os, pathlib, re, sys, tempfile
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
KEY = re.search(r'\bKEY = "([^"]+)"', (ROOT / "src" / "app-template.html").read_text(encoding="utf-8")).group(1)
sys.path.insert(0, str(ROOT / "excel"))
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
OUT.mkdir(parents=True, exist_ok=True)
fails, errs = [], []


def check(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what, flush=True)
    if not ok:
        fails.append(what)


CASES = [("base", {}), ("small sour", {"capacity": 40, "acidGasPct": 6}), ("large lean", {"capacity": 250, "acidGasPct": 0.5}), ("no heater, clean, boe", {"inletHeater": False, "fouling": False, "units": "boe"}),
         ("no hot-oil loop", {"capacity": 20, "acidGasPct": 0.5, "stackT": 120, "oilSupply": 130})]
files = []
with sync_playwright() as p:
    kw = {"args": ["--no-sandbox"]}
    if os.environ.get("CHROME"):
        kw["executable_path"] = os.environ["CHROME"]
    b = p.chromium.launch(**kw)
    for name, inp in CASES:
        pg = b.new_page(viewport={"width": 1400, "height": 1000}, accept_downloads=True)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.add_init_script("if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.setItem(%s, JSON.stringify({ inp: %s, sel: 'S1', screen: 'network', dock: false })); }" % (json.dumps(KEY), json.dumps(inp)))
        pg.goto((ROOT / "web" / "index.html").as_uri())
        pg.wait_for_timeout(1500)
        for opt in ("S1", "S2"):
            pg.click(f'[data-sel="{opt}"]:visible')
            pg.wait_for_timeout(300)
            pg.click('.rail [data-go="network"]')
            pg.wait_for_timeout(300)
            rows = pg.evaluate("[...document.querySelectorAll('#pairs tbody tr')].map(r => [...r.children].map(c => c.innerText.trim()))")
            good = bool(rows) and all(re.match(r"H\d ", r[0]) and re.match(r"C\d ", r[1]) and r[2] in ("Direct", "Hot oil") and r[8] for r in rows)
            check(good, f"{name}, {opt}: {len(rows)} stream pairs named, with a reason each")
            built = [r for r in rows if r[6] != "Not built"]
            check(all(re.fullmatch(r"[\d–, ]+", r[3]) and re.fullmatch(r"[\d–, ]+", r[4]) for r in built), f"{name}, {opt}: every exchanger shows its intervals")
            tags = pg.evaluate("[...document.querySelectorAll('#units tbody tr')].map(r => r.dataset.unit)")
            for t in tags:                                              # every unit opens its sheet, with each tab it has
                pg.click(f'#units tr[data-unit="{t}"]')
                for tab in ("calc", "dwg", "data"):
                    if pg.is_visible(f'[data-netbot="{tab}"]'):
                        pg.click(f'[data-netbot="{tab}"]')
                        body = pg.inner_text(f"#nb-{tab}")
                        if len(body) < 20 or re.search(r"undefined|NaN", body) or t not in pg.inner_text("#ds-h"):
                            fails.append(f"{name}, {opt}, {t}, {tab}")
                            print("FAIL ", fails[-1])
            check(pg.evaluate("[...document.querySelectorAll('#hen .hu')].every(g => document.querySelector(`#units tr[data-unit='${g.dataset.unit}']`))"), f"{name}, {opt}: {len(tags)} units, all in the list and the diagram")
            check(re.search(r"\d,\d+,\d+,", pg.inner_text("#ivl-note")) is None and "undefined" not in pg.inner_text("#network, [data-page=network], main"), f"{name}, {opt}: no raw values on the page")
        for scr in pg.evaluate("[...new Set([...document.querySelectorAll('.rail [data-go]')].map(e => e.dataset.go))]"):
            pg.click(f'.rail [data-go="{scr}"]')
            pg.wait_for_timeout(250)
            txt = pg.inner_text("main") if pg.query_selector("main") else pg.inner_text("body")
            check(not re.search(r"\bNaN\b|undefined|Infinity", txt), f"{name}: {scr} screen has no missing values")
        pg.evaluate("window.__x = null; window.nativeApp.saveFile = async (n, d) => { window.__x = d; return { saved: true, path: n }; }; 1")
        pg.keyboard.press("Control+e")
        pg.wait_for_function("window.__x !== null", timeout=30000)
        f = OUT / f"export {name.replace(',', '')}.xlsm"
        f.write_bytes(base64.b64decode(pg.evaluate("window.__x")))
        files.append((name, f))
        pg.close()
    b.close()
check(not errs, "no page errors " + "; ".join(errs[:3]))

from calcbook import Book  # noqa: E402  needs LibreOffice

for name, f in files:
    with Book(str(f)) as bk:
        e, bad = bk.errors(), bk.failing()
        check(not e, f"{name}: exported workbook has no formula errors {e[:4]}")
        check(not bad, f"{name}: exported workbook passes its checks {bad}")
        n = bk.get("App_Differences")
        check(n == 0, f"{name}: workbook agrees with the app ({n:.0f} results more than 1 % apart)")
print(f"\n{len(fails)} failed")
sys.exit(1 if fails else 0)
