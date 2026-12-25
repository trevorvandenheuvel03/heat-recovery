"""Builds and checks the whole CAD package: 13 A1 sheets as DWG, DXF and one PDF, and four 3D models as STEP, DWG and DXF.

python3 make_set.py out_dir [--no3d]      needs node, and "npm install" once in tools/ (or a CADTOOLS folder that has it)
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections import Counter

import ezdxf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
TOOLS = os.environ.get("CADTOOLS", os.path.join(HERE, "tools"))
ORDER = ["HR-PFD-01", "HR-PID-01", "HR-PID-02", "HR-PLT-01", "HR-GA-01", "HR-GA-02", "HR-GA-03", "HR-ISO-01", "HR-LST-01", "HR-E01-GA", "HR-E03-GA", "HR-WHRU-GA", "HR-TK01-GA"]
TITLE = {"HR-PFD-01": "Process flow diagram", "HR-PID-01": "P&ID, hot-oil system", "HR-PID-02": "P&ID, inlet gas preheater tie-in", "HR-PLT-01": "Plot plan", "HR-GA-01": "WHRU, ducts and stacks", "HR-GA-02": "Reboiler, pumps and expansion tank", "HR-GA-03": "Inlet gas preheater area", "HR-ISO-01": "Isometric views", "HR-LST-01": "Equipment, line and valve lists",
         "HR-E01-GA": "E-01 amine reboiler", "HR-E03-GA": "E-03 inlet gas preheater", "HR-WHRU-GA": "WHRU coil", "HR-TK01-GA": "TK-01 expansion tank"}
LW = {"BORDER": 25, "OUTLINE": 25, "NOZZLES": 25, "METAL": 13, "TUBES": 13, "BAFFLES": 13, "SUPPORTS": 13, "CENTRE": 13, "HIDDEN": 13, "DIMENSIONS": 13, "TEXT": 18, "TABLES": 13}


def upgrade(src, dst):
    """Equipment sheets from src/cad.js (R12): newer format, line weights and a plot layout."""
    d = ezdxf.readfile(src)
    d.dxfversion = "R2018"
    for y in d.layers:
        y.dxf.lineweight = LW.get(y.dxf.name, 13)
    t = [e for e in d.modelspace().query("LWPOLYLINE POLYLINE") if e.dxf.layer == "BORDER"]
    S = max((v.dxf.location.x if hasattr(v, "dxf") else v[0]) for e in t for v in (e.vertices if e.dxftype() == "POLYLINE" else e.get_points())) / 841
    d.header["$INSUNITS"], d.header["$MEASUREMENT"], d.header["$LWDISPLAY"], d.header["$DIMSTYLE"], d.header["$TEXTSTYLE"], d.header["$LTSCALE"] = 4, 1, 1, "HR", "HR", S * 0.5 if d.header.get("$LTSCALE", 1) == 1 else d.header["$LTSCALE"]
    d.header["$TILEMODE"] = 1                                            # opens in Model like the other sheets
    lay = d.layout("Layout1") if "Layout1" in d.layout_names() else d.layouts.new("Layout1")
    d.layouts.rename("Layout1", "A1")
    if "VIEWPORT" not in d.layers:
        d.layers.add("VIEWPORT", color=9)
    lay.page_setup(size=(841, 594), margins=(0, 0, 0, 0), units="mm", offset=(0, 0), rotation=0, scale=16, name="ISO_full_bleed_A1_(841.00_x_594.00_MM)", device="DWG To PDF.pc3")
    for vp in list(lay.query("VIEWPORT")):
        if vp.dxf.id != 1:
            lay.delete_entity(vp)
    v = lay.add_viewport(center=(420.5, 297), size=(841, 594), view_center_point=(420.5 * S, 297 * S), view_height=594 * S, status=2)
    v.dxf.layer = "VIEWPORT"
    v.dxf.flags = v.dxf.flags | 0x4000
    a = d.audit()
    assert not a.errors, a.errors[:3]
    d.saveas(dst)


def shape(d):
    """What a drawing holds, for comparing a DWG with its DXF: entity counts, texts, dimensions and total linework length."""
    m = d.modelspace()
    c = Counter(e.dxftype() for e in m)
    if c.get("POLYLINE"):
        c["LWPOLYLINE"] += c.pop("POLYLINE")
    txt = Counter(e.dxf.text for e in m.query("TEXT"))
    L = sum(e.dxf.start.distance(e.dxf.end) for e in m.query("LINE")) + sum(e.dxf.radius * math.radians((e.dxf.end_angle - e.dxf.start_angle) % 360 or 360) for e in m.query("ARC")) + sum(2 * math.pi * e.dxf.radius for e in m.query("CIRCLE"))
    dm = sorted(round(e.get_measurement(), 2) if not isinstance(e.get_measurement(), (tuple, list)) else 0 for e in m.query("DIMENSION"))
    return c, txt, round(L, 1), dm, sorted(y.dxf.name for y in d.layers)


def dims_ok(d):
    """No dimension line lies on top of another, so each figure is the distance between the two arrows around it."""
    lines = []
    for e in d.modelspace().query("DIMENSION"):
        p, q, at = e.dxf.defpoint2, e.dxf.defpoint3, e.dxf.defpoint
        a = round(e.dxf.angle) % 180
        if a in (0, 90):
            lines.append((a, at.y, *sorted((p.x, q.x))) if a == 0 else (a, at.x, *sorted((p.y, q.y))))
    return not any(m[0] == n[0] and abs(m[1] - n[1]) < 1 and min(m[3], n[3]) - max(m[2], n[2]) > 1 for i, m in enumerate(lines) for n in lines[i + 1:])


def to_dwg(dxf, dwg, ver):
    r = subprocess.run(["node", os.path.join(TOOLS, "dxf2dwg.mjs"), dxf, dwg, ver], capture_output=True, text=True, cwd=TOOLS)
    assert os.path.exists(dwg), r.stderr[-600:]
    r = subprocess.run(["node", os.path.join(TOOLS, "dwgcheck.mjs"), dwg], capture_output=True, text=True, cwd=TOOLS)
    base = dwg[:-4]
    back = ezdxf.readfile(base + ".rust.dxf")
    libre = json.loads(re.search(r"libredwg ok (\{.*?\})", r.stdout).group(1))
    for x in (".rust.dxf", ".libre.json"):
        if os.path.exists(base + x):
            os.remove(base + x)
    return back, libre, "error code" in r.stdout + r.stderr


def main(out, with3d=True):
    d2, dx, d3 = (os.path.join(out, k) for k in ("2D DWG", "2D DXF", "3D"))
    for k in (d2, dx, d3):
        os.makedirs(k, exist_ok=True)
    env = dict(os.environ)
    tmp = os.path.join(out, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    for s in ("draw_plant.py", "draw_pfd.py", "draw_pid.py", "draw_lists.py"):
        subprocess.run([sys.executable, os.path.join(HERE, s), tmp], check=True, env=env, stdout=subprocess.DEVNULL)
    subprocess.run(["node", os.path.join(ROOT, "cad", "make_dxf.js"), "{}", "S2", tmp, "24 Dec 2026"], check=True, stdout=subprocess.DEVNULL)
    from sheet import pdf_page
    import fitz
    pdf = fitz.open()
    rep = []
    for n in ORDER:
        src, dst = os.path.join(tmp, n + ".dxf"), os.path.join(dx, n + ".dxf")
        if n in ("HR-E01-GA", "HR-E03-GA", "HR-WHRU-GA"):
            upgrade(src, dst)
        else:
            shutil.copy(src, dst)
        a = ezdxf.readfile(dst)
        assert not a.audit().errors
        assert dims_ok(a), (n, "dimension lines overlap")
        back, libre, warn = to_dwg(dst, os.path.join(d2, n + ".dwg"), "AC1015")
        A, Z = shape(a), shape(back)
        same = [A[0] == Z[0], A[1] == Z[1], abs(A[2] - Z[2]) < 1e-3 * max(1, A[2]), A[3] == Z[3], set(A[4]) - {"VIEWPORTS"} <= set(Z[4])]
        lib = sum(v for k, v in libre.items() if k != "VIEWPORT")
        ok = all(same) and lib == sum(A[0].values()) and not warn
        rep.append((n, sum(A[0].values()), ok))
        print(n, sum(A[0].values()), "entities", "OK" if ok else ("DIFFERS", same, lib, warn))
        q = fitz.open("pdf", pdf_page(dst))
        pdf.insert_pdf(q)
    pdf.set_toc([[1, f"{n}  {TITLE[n]}", i + 1] for i, n in enumerate(ORDER)])
    pdf.set_metadata({"title": "S2 heat recovery system, drawing set", "author": "T. van den Heuvel", "subject": "CHE 482 Individual Project, University of Waterloo", "creator": "", "producer": ""})
    pdf.save(os.path.join(out, "HR Drawing Set A1.pdf"), garbage=4, deflate=True)
    shutil.rmtree(tmp)
    assert all(r[2] for r in rep), [r for r in rep if not r[2]]
    if with3d:
        subprocess.run([sys.executable, os.path.join(HERE, "build3d.py"), d3], check=True, env=env)
        subprocess.run([sys.executable, os.path.join(HERE, "dwg3d.py"), d3], check=True, env=env)
        r = json.load(open(os.path.join(d3, "report.json")))
        assert all(v["solids"] == v["valid"] == v["wrote"] for v in r.values()), r
        os.remove(os.path.join(d3, "report.json"))
        import dwg3d
        eq = dwg3d.equipment(d3)
        assert not any(v[1] for v in eq.values()), eq
        kinds = lambda sp: sorted((len(e.vertices), len(e.faces), e.dxf.layer) for e in sp.query("MESH"))
        d3x = os.path.join(out, "3D DXF")
        os.makedirs(d3x, exist_ok=True)
        for n in ["HR-S2 System Model 3D"] + list(eq):
            f = os.path.join(d3, n)
            a = ezdxf.readfile(f + ".dxf")
            assert not a.audit().errors
            back, libre, _ = to_dwg(f + ".dxf", f + ".dwg", "AC1027")
            ins = lambda d: Counter((e.dxf.name, tuple(round(x, 2) for x in e.dxf.insert)) for e in d.modelspace().query("INSERT"))
            assert kinds(a.modelspace()) == kinds(back.modelspace()) and ins(a) == ins(back), n
            for b in {e.dxf.name for e in a.modelspace().query("INSERT")}:
                assert kinds(a.blocks[b]) == kinds(back.blocks[b]), (n, b)
            N = len(a.modelspace())
            assert sum(v for k, v in libre.items() if k != "VIEWPORT") == N, (n, libre)
            shutil.move(f + ".dxf", os.path.join(d3x, n + ".dxf"))
            print(n, N, "parts, identical on reading back")


if __name__ == "__main__":
    main(sys.argv[1], "--no3d" not in sys.argv)
