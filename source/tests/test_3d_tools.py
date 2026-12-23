"""Browser test for the 3D Build, Operating range and Start-here tools.

Run from the repository's source folder after python build_app.py:
    python tests/test_3d_tools.py
Uses Playwright's own Chromium, or the browser named in the CHROME environment variable.
Exits with status 1 if any check fails.
"""
import os, pathlib, re, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
URL = (ROOT / "web" / "index.html").as_uri()
fails, errs = [], []
def check(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what, flush=True)
    if not ok: fails.append(what)
def money(t): return float(re.sub(r"[^\d.]", "", t))

with sync_playwright() as p:
    kw = {"args": ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]}
    if os.environ.get("CHROME"): kw["executable_path"] = os.environ["CHROME"]
    b = p.chromium.launch(**kw)

    def open_page(w=1366, h=900, **extra):
        pg = b.new_page(viewport={"width": w, "height": h}, **extra)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(URL); pg.wait_for_timeout(2500)
        if pg.is_visible("#dock.open"): pg.click("#open-inputs"); pg.wait_for_timeout(300)
        return pg
    def preset(pg, k):
        if not pg.is_visible("#dock.open"): pg.click("#open-inputs"); pg.wait_for_timeout(300)
        pg.click(f'[data-preset="{k}"]'); pg.wait_for_timeout(1500); pg.click("#open-inputs"); pg.wait_for_timeout(300)
    def to3d(pg, opt):
        pg.click(f'[data-sel="{opt}"]'); pg.wait_for_timeout(800)
        pg.click('.rail [data-go="pfd"]'); pg.wait_for_timeout(300); pg.click('[data-pfdview="3d"]'); pg.wait_for_timeout(2500)
        pg.evaluate("document.getElementById('p3').scrollIntoView({block:'end'})")
    def build_steps(pg):
        pg.click("[data-p3build]"); pg.wait_for_timeout(900); pg.click('.p3-cap [data-t="pause"]'); pg.wait_for_timeout(200)
        n = int(pg.inner_text(".p3-cap-b span").split("/")[1]); out = []
        for i in range(n):
            if i: pg.click('.p3-cap [data-t="next"]'); pg.wait_for_timeout(350)
            v = pg.inner_text(".p3-capv"); add = re.search(r"\+\$([\d.]+)M", v)
            out.append((pg.inner_text(".p3-cap-t"), float(add.group(1)) if add else 0.0, v,
                        pg.evaluate("Array.from(document.querySelectorAll('.p3-tag')).filter(e=>e.style.display!=='none').map(e=>e.textContent)")))
        return out
    def visible_tags(pg, cls=""):
        return pg.evaluate(f"Array.from(document.querySelectorAll('.p3-tag{cls}')).filter(e=>e.style.display!=='none').map(e=>e.textContent)")

    # 1. Kick-off S2: build adds up, first step hides duty readings, last step shows them
    pg = open_page()
    capex = money(pg.inner_text("#kpis").split("Capital")[1].split("\n")[1])
    to3d(pg, "S2"); steps = build_steps(pg)
    check("existing plant" in steps[0][0], "build starts from the existing plant")
    check(not any(" MW" in t for t in steps[0][3]), "no duty readings on the first build step")
    check(abs(sum(s[1] for s in steps) - capex) < 0.05, f"build items add up to the capital ({sum(s[1] for s in steps):.2f} vs {capex:.2f} $M)")
    check(f"${capex:.2f}M of ${capex:.2f}M" in steps[-1][2], "last step shows the full capital")
    check(not any("Not itemized" in s[0] for s in steps), "every dollar of capital is itemized")
    check(any(" MW" in t for t in steps[-1][3]), "duty readings return when the build is complete")
    # entering Operating range ends the build
    pg.click('.p3-cap [data-t="pause"]') if pg.is_visible(".p3-cap") else None
    pg.click("[data-p3build]"); pg.wait_for_timeout(900); pg.click("[data-p3op]"); pg.wait_for_timeout(1200)
    check(not pg.is_visible(".p3-cap") and pg.get_attribute("[data-p3build]", "aria-pressed") == "false", "Operating range ends the build sequence")
    check(any("exhaust" in t.lower() or "Diverter" in t for t in visible_tags(pg, ".op")), "WHRU is back on the model in Operating range (its diverter tag only shows when the WHRU is visible)")
    # 2. Operating range: idle E-03 in summer, flux shown with matching precision
    pg.click('.p3-op [data-o="f"][data-v="0.5"]'); pg.wait_for_timeout(500); pg.click('.p3-op [data-o="season"][data-v="summer"]'); pg.wait_for_timeout(500)
    pg.click('.p3-op [data-o="clean"][data-v="true"]'); pg.wait_for_timeout(1200)
    tags = visible_tags(pg)
    check("E-03 idle" in tags, "E-03 is tagged idle at 50 % summer")
    check(not any(t.startswith("E-03 ·") for t in tags), "E-03's design duty tag is hidden in that case")
    pg.click('.p3-op [data-o="f"][data-v="1"]'); pg.wait_for_timeout(500); pg.click('.p3-op [data-o="season"][data-v="winter"]'); pg.wait_for_timeout(1200)
    flux = pg.inner_text(".p3-op ul")
    check(re.search(r"heat flux \d+\.\d\d kW/m²", flux) is not None and "Limit 25.2" in flux, "heat flux and its limit use the same precision")
    # 3. Play all 12 cases stops on the last case
    pg.click('.p3-op [data-o="play"]'); pg.wait_for_timeout(36000)
    on = pg.evaluate("Array.from(document.querySelectorAll('.p3-op .sw button.on')).map(b=>b.textContent).join(',')")
    check("Play all 12 cases" in pg.inner_text(".p3-op .opb") and on == "50 %,Summer,Clean", f"playback stops on case 12 ({on})")
    pg.close()

    # 4. Large plant: the direct exhaust coil is in the build with its own cost
    pg = open_page(); preset(pg, "large")
    capex = money(pg.inner_text("#kpis").split("Capital")[1].split("\n")[1])
    to3d(pg, "S2"); steps = build_steps(pg)
    check(any("direct exhaust coil" in s[0] for s in steps), "large plant build includes the direct exhaust coil")
    check(abs(sum(s[1] for s in steps) - capex) < 0.05, f"large plant items add up ({sum(s[1] for s in steps):.2f} vs {capex:.2f} $M)")
    check(not any("Not itemized" in s[0] for s in steps), "large plant capital fully itemized")
    pg.close()

    # 5. Low prices: Start here does not promise a build for S4
    pg = open_page(); preset(pg, "low"); pg.click('.rail [data-go="overview"]'); pg.wait_for_timeout(600)
    txt = pg.inner_text("#start") if pg.is_visible("#start") else ""
    check("S4" in txt and "being built" not in txt, "Start here follows S4 without promising a build")
    pg.close()

    # 6. Phone: the More menu stays on screen
    pg = open_page(390, 844, device_scale_factor=2, is_mobile=True, has_touch=True); to3d(pg, "S2")
    pg.click(".p3-more summary"); pg.wait_for_timeout(400)
    bb = pg.query_selector(".p3-menu").bounding_box()
    check(bb is not None and bb["x"] >= 0 and bb["x"] + bb["width"] <= 390 and bb["y"] >= 0 and bb["y"] + bb["height"] <= 844, "More menu fits a 390 px phone screen")
    hit = pg.evaluate("""() => [...document.querySelectorAll('.p3-menu button')].map(e => { const r = e.getBoundingClientRect(), t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !!t && (t === e || e.contains(t)); })""")
    check(len(hit) == 5 and all(hit), f"every More menu button can be tapped on a phone {hit}")
    pg.close()
    b.close()

check(not errs, "no page errors" + (": " + "; ".join(errs[:3]) if errs else ""))
print(f"\n{len(fails)} failed")
sys.exit(1 if fails else 0)
