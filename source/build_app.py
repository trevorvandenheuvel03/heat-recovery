"""Build every version of Heat Recovery from src/ and fonts/.

Run:  python build_app.py

Outputs
  app/Heat Recovery.html    one offline file; double-click to open in Edge or Chrome
  desktop/app/index.html    the page used by the Windows app (see desktop/)
  web/                      the installable web app for phones and computers (works offline once installed)
  excel/out/                the Excel model (.xlsm) built for the kick-off case; the app embeds it for Export Excel model

The Excel model is rebuilt first (needs Node.js and Python with openpyxl and the ms_ovba package; see excel/README in README.md).
Skip that step with:  python build_app.py --no-excel   (the app then embeds the existing excel/out files)
"""
import base64, hashlib, json, pathlib, re, sys
from PIL import Image  # pip install pillow

VERSION = "2.0.0"
R = pathlib.Path(__file__).parent
import subprocess
X = R / "excel" / "out"
if "--no-excel" not in sys.argv:
    X.mkdir(parents=True, exist_ok=True)
    case = subprocess.run(["node", str(R / "src" / "dump_case.js"), "{}", "S2", VERSION, ""], capture_output=True, text=True, check=True).stdout
    (X / "case.json").write_text(case)
    subprocess.run([sys.executable, str(R / "excel" / "build_model.py"), str(X / "case.json"), str(X / "model.xlsx"), str(X / "map.json")], check=True, cwd=R / "excel")
    subprocess.run([sys.executable, str(R / "excel" / "make_xlsm.py"), str(X / "model.xlsx"), str(X / "map.json"), str(X / "Heat-Recovery-Model.xlsm")], check=True, cwd=R / "excel")
t = (R / "src" / "app-template.html").read_text(encoding="utf-8")
UI = R / "src" / "ui"
ui = "\n".join(f.read_text(encoding="utf-8").strip() for f in sorted(UI.glob("*.js"), key=lambda f: (f.name[:2], f.name)))
pip = (R / "src" / "piping.js").read_text(encoding="utf-8")
tie = (R / "src" / "tieout.js").read_text(encoding="utf-8")
lay = json.loads((R / "cad" / "system" / "layout.json").read_text(encoding="utf-8"))
mesh = base64.b64encode((R / "src" / "assets" / "plant_mesh.zip").read_bytes()).decode()
# drawings: the pictures inside the workbook, in the order of its Drawings tab
sys.path.insert(0, str(R / "excel"))
from layout_tabs import SHEETS, VIEWS
import hashlib as _h, zipfile
_z = zipfile.ZipFile(X / "Heat-Recovery-Model.xlsm")
_m = {_h.md5(_z.read(n)).hexdigest(): n for n in _z.namelist() if n.startswith("xl/media/")}
dwgs = []
for no, title, *_ in SHEETS:
    dwgs.append(dict(no=no, title=title, file=_m[_h.md5((R / "excel" / "assets" / (no + ".png")).read_bytes()).hexdigest()]))
for k, title in VIEWS:
    dwgs.append(dict(no="", title=title, file=_m[_h.md5((R / "excel" / "assets" / (k + ".jpg")).read_bytes()).hexdigest()]))
eng = (R / "src" / "engine.js").read_text(encoding="utf-8")
sim = (R / "src" / "simple.js").read_text(encoding="utf-8")
opm = (R / "src" / "operate.js").read_text(encoding="utf-8")
xle = (R / "src" / "xlexport.js").read_text(encoding="utf-8")
cad = (R / "src" / "cad.js").read_text(encoding="utf-8")
jsz = (R / "vendor" / "jszip.min.js").read_text(encoding="utf-8")
p3d = (R / "src" / "plant3d.js").read_text(encoding="utf-8")
nom = json.loads((R / "src" / "nomenclature.json").read_text(encoding="utf-8"))
thr = (R / "vendor" / "three.min.js").read_text(encoding="utf-8")
orb = (R / "vendor" / "three-OrbitControls.js").read_text(encoding="utf-8")
xlt = base64.b64encode((X / "Heat-Recovery-Model.xlsm").read_bytes()).decode()
xlm = json.loads((X / "Heat-Recovery-Model.xlsm.map.json").read_text())
xlm = {k: xlm[k] for k in ("cells", "results", "appSheet", "sim", "paths", "mime")}
for n, x in [("engine", eng), ("simple", sim), ("operate", opm), ("xlexport", xle), ("cad", cad), ("jszip", jsz), ("plant3d", p3d), ("piping", pip), ("tieout", tie), ("ui", ui), ("three", thr), ("orbit", orb)]:
    if "</script" in x.lower():
        sys.exit(n + ".js contains a closing script tag")
logo = base64.b64encode((R / "src" / "uw_logo_black.png").read_bytes()).decode()
faces = []
for fam, f, w in [("Barlow", "barlow", 400), ("Barlow", "barlow", 500), ("Barlow", "barlow", 600),
                  ("Barlow Condensed", "barlow-condensed", 600), ("Barlow Condensed", "barlow-condensed", 700)]:
    b = base64.b64encode((R / "fonts" / f"{f}-latin-{w}-normal.woff2").read_bytes()).decode()
    faces.append(f'@font-face{{font-family:"{fam}";font-style:normal;font-weight:{w};font-display:swap;src:url(data:font/woff2;base64,{b}) format("woff2")}}')
t, k = re.subn(r'<link rel="preconnect"[^>]*>\n<link rel="preconnect"[^>]*>\n<link href="https://fonts.googleapis.com[^>]*>', "<style>" + "".join(faces) + "</style>", t)
assert k == 1, "font links not found"
for a, b in [("/*APPCSS*/", (UI / "app.css").read_text(encoding="utf-8")), ("/*CONTENTCSS*/", (UI / "content.css").read_text(encoding="utf-8")), ("/*UI*/", ui), ("/*PIPING*/", pip + "\n" + tie), ("/*LAYOUT*/null", json.dumps(lay, separators=(",", ":"))),
             ("/*XLTIE*/null", (R / "src" / "assets" / "excel_tie.json").read_text(encoding="utf-8")), ("/*DWGS*/null", json.dumps(dwgs)), ("%PLANT_MESH%", mesh), ("/*ENGINE*/", eng), ("/*SIMPLE*/", sim), ("/*OPERATE*/", opm), ("/*XLEXPORT*/", xle), ("/*CADMODEL*/", cad), ("/*JSZIP*/", jsz), ("%LOGO%", logo), ("%VERSION%", VERSION),
             ("%XL_TEMPLATE%", xlt), ("/*XL_MAP*/null", json.dumps(xlm)), ("/*PLANT3D*/", p3d), ("/*NOMEN*/null", json.dumps(nom, ensure_ascii=False))]:
    assert t.count(a) == 1, a
    t = t.replace(a, b)
for a, b in [("/*THREEORBIT*/", orb), ("/*THREE*/", thr)]:   # last, so nothing is substituted inside the library text
    assert t.count(a) == 1, a
    t = t.replace(a, b)
t = t.replace("<title>Gas Plant Heat Recovery</title>", "<title>Heat Recovery</title>", 1)

# 1) single offline file and 2) the Windows app page (same page; the app detects where it runs)
(R / "app").mkdir(exist_ok=True)
(R / "app" / "Heat Recovery.html").write_text(t, encoding="utf-8")
(R / "desktop" / "app").mkdir(parents=True, exist_ok=True)
(R / "desktop" / "app" / "index.html").write_text(t, encoding="utf-8")

# 3) installable web app
W = R / "web"; W.mkdir(exist_ok=True)
GOLD = (254, 211, 76, 255)
src = Image.open(R / "desktop" / "build" / "icon.png").convert("RGBA"); n = src.size[0]
glyph = src.crop((int(n * .14), int(n * .14), int(n * .86), int(n * .86)))
def icon(sz, frac):
    im = Image.new("RGBA", (sz, sz), GOLD); k = int(sz * frac)
    im.alpha_composite(glyph.resize((k, k), Image.LANCZOS), ((sz - k) // 2, (sz - k) // 2)); return im.convert("RGB")
icon(192, .8).save(W / "icon-192.png"); icon(512, .8).save(W / "icon-512.png")
icon(512, .68).save(W / "icon-maskable-512.png"); icon(180, .8).save(W / "apple-touch-icon.png")
head = ('<link rel="manifest" href="manifest.webmanifest">\n<link rel="icon" href="icon-192.png" sizes="192x192">\n'
        '<link rel="apple-touch-icon" href="apple-touch-icon.png">\n<meta name="apple-mobile-web-app-capable" content="yes">\n'
        '<meta name="mobile-web-app-capable" content="yes">\n<meta name="apple-mobile-web-app-title" content="Heat Recovery">\n'
        '<meta name="apple-mobile-web-app-status-bar-style" content="default">\n</head>')
w = t.replace("</head>", head, 1)
(W / "index.html").write_text(w, encoding="utf-8")
man = {"name": "Heat Recovery", "short_name": "Heat Recovery",
       "description": "Gas plant heat recovery design tool: pinch analysis, retrofit options and economics.",
       "id": "./", "start_url": "./", "scope": "./", "display": "standalone", "orientation": "any",
       "background_color": "#dfe2e6", "theme_color": "#000000",
       "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
                 {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
                 {"src": "icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}
(W / "manifest.webmanifest").write_text(json.dumps(man, indent=2))
files = ["./", "index.html", "manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png"]
tag = VERSION + "-" + hashlib.sha256(w.encode()).hexdigest()[:10]
(W / "sw.js").write_text((R / "src" / "sw_template.js").read_text().replace("%CACHE%", "heat-recovery-" + tag).replace("%FILES%", json.dumps(files)))
print("built version", VERSION, "| app/Heat Recovery.html", len(t.encode()), "bytes | web/ cache", tag)
