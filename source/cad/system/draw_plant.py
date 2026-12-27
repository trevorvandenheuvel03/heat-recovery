"""Plot plan, area general arrangements and isometric views, projected from the 3D model."""
import json
import math
import os

import plant as P
import views as V
from sheet import Sheet

HERE = P.HERE
D = json.load(open(os.path.join(HERE, "design.json")))
B = P.B
DATE = "24 Dec 2026"
E = lambda x: f"{100 + x / 1000:.3f}"
f0 = lambda v: f"{v:,.0f}"
W = lambda: V.plant().info["whru"]
PI_ = lambda: V.plant().info["pipe"]


def put(s, v, dx=0.0, dy=0.0, box=None, grade=False, skip=()):
    """Draw projected edges on their layers. box clips in view units; grade draws what is below EL 0 as hidden lines."""
    from hlr import clip
    for l, es in v.items():
        if l in skip:
            continue
        if box:
            es = clip(es, *box)
        if grade:
            x0, x1 = (box[0], box[2]) if box else (-1e9, 1e9)
            s.geo(clip(es, x0, -5000, x1, -1), "BELOW-GRADE", dx, dy)
            es = clip(es, x0, -1, x1, 1e9)
        s.geo(es, l, dx, dy)


def axo(x, y, z, e=False):
    """Model point in the axes of the isometric view from the south-west, or from the south-east."""
    return ((x + y) / math.sqrt(2), (-x + y + 2 * z) / math.sqrt(6)) if e else ((x - y) / math.sqrt(2), (x + y + 2 * z) / math.sqrt(6))


def scaled(s, v, f, cx, cy, X, Y, box=None):
    """Projected edges at factor f with view point (cx, cy) placed at (X, Y)."""
    from hlr import clip
    m = lambda q: (X + (q[0] - cx) * f, Y + (q[1] - cy) * f)
    for l, es in v.items():
        o = [("l", m(e[1]), m(e[2])) if e[0] == "l" else ("p", [m(q) for q in e[1]]) if e[0] == "p" else (e[0], m(e[1]), e[2] * f, *e[3:]) for e in (clip(es, *box) if box else es)]
        s.geo(o, l)
    return m


def grade(s, x0, x1, dy=0.0, dx=0.0, label=True):
    S = s.S
    s.m.add_line((x0 + dx, dy), (x1 + dx, dy), dxfattribs=dict(layer="GRADE"))
    x = x0
    while x < x1 - 2 * S:
        s.m.add_line((x + dx + 2 * S, dy), (x + dx, dy - 2 * S), dxfattribs=dict(layer="GRADE", lineweight=9))
        x += 6 * S
    if label:
        s.m.add_text("GRADE EL 0", height=2.5 * S, dxfattribs=dict(layer="TEXT", style="HR")).set_placement((x1 + dx + 1.5 * S, dy - 1.1 * S))


def level(s, x, z, t, dx=0.0, dy=0.0, left=False, ext=14):
    """Level mark: a line, a triangle and the elevation."""
    S, k = s.S, -1 if left else 1
    X, Y = x + dx, z + dy
    s.m.add_line((X, Y), (X + k * ext * S, Y), dxfattribs=dict(layer="DIMENSIONS"))
    a = X + k * (ext - 5) * S
    s.m.add_solid([(a, Y), (a - 1.3 * S, Y + 2.2 * S), (a + 1.3 * S, Y + 2.2 * S)], dxfattribs=dict(layer="DIMENSIONS"))
    from ezdxf.enums import TextEntityAlignment as A
    s.m.add_text(t, height=2.5 * S, dxfattribs=dict(layer="DIMENSIONS", style="HR")).set_placement((X + k * (ext + 1) * S, Y - 1.1 * S), align=A.RIGHT if left else A.LEFT)


def cl(s, a, b):
    s.m.add_line(a, b, dxfattribs=dict(layer="CENTRE"))


def lab(s, x, y, t, h=2.5, al=3, l="TEXT"):
    """Label at a model position."""
    X, Y = (x - s.o[0]) / s.S, (y - s.o[1]) / s.S
    s.label(X, Y, h, t, al, l)


def tie(s, x, y, t, dx=0, dy=0):
    """Tie-in mark: a hexagon with the number, on a leader when moved."""
    S = s.S
    c = (x + dx, y + dy)
    if dx or dy:
        s.m.add_line((x, y), c, dxfattribs=dict(layer="TIE-IN", lineweight=13))
        s.m.add_circle((x, y), 0.8 * S, dxfattribs=dict(layer="TIE-IN", lineweight=13))
    r = 5.3 * S
    pts = [(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))) for a in range(0, 360, 60)]
    s.trim(pts)
    s.m.add_lwpolyline(pts, close=True, dxfattribs=dict(layer="TIE-IN", lineweight=18))
    from ezdxf.enums import TextEntityAlignment as A
    s.m.add_text(t, height=2.2 * S, dxfattribs=dict(layer="TIE-IN", style="HR")).set_placement(c, align=A.MIDDLE_CENTER)


def north(s, x, y, r=11):
    S = s.S
    s.circle("TEXT", x, y, r)
    s.fill("TEXT", [(x, y + r), (x - 3.2, y - r * 0.55), (x, y - r * 0.25)], 7)
    s.poly("TEXT", [(x, y + r), (x + 3.2, y - r * 0.55), (x, y - r * 0.25)])
    s.text(x, y + r + 2, 4, "N", 1)
    s.text(x, y - r - 5, 2.2, "PLANT NORTH", 1)


TIES = [
    ("TP-01", "Regenerator bottoms, new NPS 6 liquid draw to E-01", "AM-101", -3075, -13400),
    ("TP-02", "Regenerator shell, NPS 12 vapour return, west side", "AM-103", -3050, -13000),
    ("TP-03", "Regenerator shell, NPS 12 vapour return, south side", "AM-104", -2000, -14050),
    ("TP-04", "Inlet separator gas outlet, NPS 14", "NG-101", -54500, 13000),
    ("TP-05", "Inlet gas heater inlet, NPS 14", "NG-102", -48850, 15000),
    ("TP-06", "Inlet compressor discharge, NPS 12", "NG-103", -31500, 11800),
    ("TP-07", "AC-01 inlet header, NPS 12", "NG-104", -29700, 5600),
    ("TP-08", "Exhaust duct of the inlet compressor turbine", "EX-101", -43000, 16000),
    ("TP-09", "Exhaust duct of the sales compressor turbine", "EX-102", -25000, 16000),
]


def equipment():
    i, p = W(), PI_()
    r = lambda t, n, x, y, z, ref: [t, n, E(x), E(y), z, ref]
    return [
        r("WHRU", "Waste heat recovery unit", P.WH["x"], P.WH["y"], "4,500 coil CL", "HR-GA-01"),
        r("DM-01", "Exhaust diverter damper", i["sb"], P.WH["y"], "4,500 CL", "HR-GA-01"),
        r("DM-02A", "Isolation damper, inlet turbine", P.TURB[0][1], 24500, "4,500 CL", "HR-GA-01"),
        r("DM-02B", "Isolation damper, sales turbine", -30500, i["yb"], "4,500 CL", "HR-GA-01"),
        r("E-01A", "Amine reboiler, tubesheet face", P.E1A["x"], P.E1A["y"], "1,980 CL", "HR-GA-02"),
        r("E-01B", "Amine reboiler, tubesheet face", P.E1B["x"], P.E1B["y"], "1,980 CL", "HR-GA-02"),
        r("P-01A", "Hot-oil pump, suction flange", P.PUMP_X, P.PA_Y, "754 CL", "HR-GA-02"),
        r("P-01B", "Hot-oil pump, suction flange", P.PUMP_X, P.PB_Y, "754 CL", "HR-GA-02"),
        r("TK-01", "Expansion tank, centre", P.TK["x"], P.TK["y"], "9,000 CL", "HR-GA-02"),
        r("E-03", "Inlet gas preheater, tubesheet face", P.E3["x"], P.E3["y"], "2,000 CL", "HR-GA-03"),
    ]


def pull(s, x, y, half, length, text):
    """Bundle-pull space to the west of a tubesheet face."""
    s.m.add_lwpolyline([(x, y - half), (x - length, y - half), (x - length, y + half), (x, y + half)], close=True, dxfattribs=dict(layer="BELOW-GRADE", color=5))
    s.m.add_line((x, y - half), (x - length, y + half), dxfattribs=dict(layer="BELOW-GRADE", color=5))
    s.m.add_line((x, y + half), (x - length, y - half), dxfattribs=dict(layer="BELOW-GRADE", color=5))


# ------------------------------------------------------------------ plot plan
def plot_plan(path):
    S = 125
    s = Sheet("HR-PLT-01", "Plot plan", "New equipment, ducts and piping with the existing plant around them", S, (-68000, -33500), DATE)
    v = V.get("plan", (0, 0, -1), (1, 0, 0), skip=("studs",))
    X0, X1, Y0, Y1 = -64500, 9500, -26500, 32500
    for k in range(-60, 1, 10):
        s.m.add_line((k * 1000, Y0), (k * 1000, Y1), dxfattribs=dict(layer="GRID"))
        lab(s, k * 1000, Y1 + 350, "E " + E(k * 1000), 2.2, 3, "TEXT")
        lab(s, k * 1000, Y0 - 350, "E " + E(k * 1000), 2.2, 3, "TEXT")
    for k in range(-20, 31, 10):
        s.m.add_line((X0, k * 1000), (X1, k * 1000), dxfattribs=dict(layer="GRID"))
        t = s.text((X0 - 500 - s.o[0]) / S, (k * 1000 - s.o[1]) / S, 2.2, "N " + E(k * 1000), 3, 90)
    put(s, v)
    yy = 8900
    cl(s, (X0 + 300, 0), (yy, 0))
    # bundle pull
    pull(s, P.E1A["x"], P.E1A["y"], 450, 7600, "")
    pull(s, P.E1B["x"], P.E1B["y"], 450, 7600, "")
    pull(s, P.E3["x"], P.E3["y"], 450, 7600, "")
    i, p = W(), PI_()
    # new equipment
    ptr = lambda a, b, t, al=None: s.pointer(a, b, t, 2.5, al)
    ptr((P.WH["x"], 29900), (-24500, 32400), "WHRU", 0)
    ptr((i["sx"] + 500, 29400), (-20800, 30600), ["MAIN STACK, 1.6 m, EL 20,000"])
    ptr((i["sb"], 29900), (-33000, 32100), ["DM-01 AND BYPASS STACK, 1.9 m, EL 20,000"], 2)
    ptr((P.TURB[0][1] - 600, 24500), (-46500, 25600), ["DM-02A"], 2)
    ptr((-30500, i["yb"] - 700), (-32200, 19300), ["DM-02B"], 2)
    ptr((-43300, 20000), (-46500, 19200), ["EX-101, 1.4 m SQUARE"], 2)
    ptr((-34500, 21200), (-36600, 20000), ["EX-102, 1.4 m SQUARE"], 2)
    ptr((-37200, 29500), (-42000, 31300), ["EX-103, 2.0 m SQUARE"], 2)
    lab(s, -49800, 8600, "E-03", 3)
    ptr((-43200, 8300), (-41300, 9300), ["TV-103"], 0)
    lab(s, -8300, P.E1A["y"] + 1150, "E-01A", 3)
    lab(s, -8300, P.E1B["y"] - 1150, "E-01B", 3)
    ptr((-22700, P.PA_Y + 250), (-24600, -14900), ["P-01A"], 2)
    ptr((-22700, P.PB_Y - 250), (-24600, -19200), ["P-01B"], 2)
    lab(s, P.TK["x"], P.TK["y"] + 330, "TK-01", 3)
    ptr((p["x3"], p["yS"] - 150), (-15500, -20300), ["TV-102"], 0)
    ptr((p["xr"], 600), (-24600, 1500), ["FE-101"], 0)
    # lines
    ptr((p["xs"], -7000), (-29300, -8000), ["HO-101 SUPPLY, NPS 12", "EL 7,200"], 2)
    ptr((p["xr"], -7000), (-24300, -8000), ["HO-106 RETURN, NPS 12", "EL 7,200"], 0)
    ptr((-21000, P.TK["y"]), (-20200, -23900), ["HO-109, NPS 4"], 0)
    ptr((-39700, 6600), (-38800, 8000), ["NG-103, NPS 12, EL 6,500"], 0)
    ptr((-4700, -14800), (-6900, -13700), ["AM-103, NPS 12"], 2)
    # anchors
    for x in (p["xs"], p["xr"]):
        s.m.add_lwpolyline([(x - 350, P.ANCHOR_Y - 350), (x + 350, P.ANCHOR_Y - 350), (x + 350, P.ANCHOR_Y + 350), (x - 350, P.ANCHOR_Y + 350)], close=True, dxfattribs=dict(layer="TIE-IN"))
        s.m.add_line((x - 350, P.ANCHOR_Y - 350), (x + 350, P.ANCHOR_Y + 350), dxfattribs=dict(layer="TIE-IN"))
        s.m.add_line((x + 350, P.ANCHOR_Y - 350), (x - 350, P.ANCHOR_Y + 350), dxfattribs=dict(layer="TIE-IN"))
    ptr((p["xr"] + 350, P.ANCHOR_Y), (-22500, 23700), ["LINE ANCHOR, BOTH MAINS"], 0)
    # existing
    for x, y, t in ((-34400, 16000, "INLET COMPRESSOR"), (-16400, 16000, "SALES COMPRESSOR"), (-59800, 13000, "INLET SEPARATOR"), (-46300, 18000, "INLET GAS HEATER (STANDBY)"), (-2000, 14300, "AMINE CONTACTOR"), (2300, -10900, "AMINE REGENERATOR"),
                    (3800, -13000, "EXISTING REBOILER"), (3800, -13800, "(STANDBY)"), (-10000, -8300, "E-02"), (-27000, 2200, "AC-01"), (-9000, 1500, "AC-02"), (-3000, 1500, "AC-03"), (3000, 1500, "AC-04"), (-49000, 1500, "EXISTING PIPE RACK")):
        lab(s, x, y, t, 2.2, 3, "PROCESS-EXISTING")
    for t, _, _, x, y in TIES:
        dx, dy = {"TP-01": (-900, 1500), "TP-02": (-300, 2200), "TP-03": (1600, -900), "TP-04": (-1500, 1900), "TP-05": (-900, 1500), "TP-06": (900, 900), "TP-07": (1500, 900), "TP-08": (-1500, -900), "TP-09": (1500, -900)}[t]
        tie(s, x, y, t, dx, dy)
    # setting-out dimensions
    s.dim((8000, 0), (P.WH["x"] + 4300, P.WH["y"]), yy, True)
    s.dim((8000, 0), (-2000, p["yS"]), yy, True)
    cl(s, (P.WH["x"] - 18800, P.WH["y"]), (-21500, P.WH["y"]))
    s.dim((P.TK["x"], P.TK["y"]), (P.E1A["x"], -19500), -25600)
    s.dim((P.E1A["x"], -19500), (-2000, -14000), -25600)
    s.dim((p["xs"], -17000), (P.TK["x"], -23000), -25600)
    s.dim((-24300, P.PA_Y), (-24300, P.PB_Y), -30200, True)
    s.dim((-4600, P.E1A["y"]), (-4600, P.E1B["y"]), 700, True)
    north(s, 598, 553)
    # right-hand column
    x = 628
    y = s.table(x, 566, [18, 62, 24, 24, 27, 27], [["TAG", "EQUIPMENT", "EAST, m", "NORTH, m", "ELEVATION", "DETAIL"]] + equipment(), "NEW EQUIPMENT", (2, 3, 4, 5), 6.4, 2.3)
    y = s.table(x, y - 14, [18, 106, 30], [["TIE-IN", "LOCATION", "LINE"]] + [[a, b, c] for a, b, c, *_ in TIES], "TIE-INS TO THE EXISTING PLANT", (2,), 6.4, 2.3)
    y -= 14
    s.text(x, y + 2.5, 3.5, "LEGEND")
    for k, (l, t) in enumerate((("PIPE-HOT-OIL-SUPPLY", "Hot-oil supply, 165 °C"), ("PIPE-HOT-OIL-RETURN", "Hot-oil return, 140 °C"), ("PIPE-AMINE", "Amine"), ("PIPE-GAS", "Raw gas"), ("EQUIPMENT", "New equipment and ducts"), ("EXISTING", "Existing plant, position indicative"))):
        s.line(l, x, y - 3.5 - 5.5 * k, x + 16, y - 3.5 - 5.5 * k)
        s.text(x + 19, y - 4.4 - 5.5 * k, 2.5, t)
    s.m.add_lwpolyline([s.p(x, y - 38.5), s.p(x + 16, y - 38.5), s.p(x + 16, y - 34.5), s.p(x, y - 34.5)], close=True, dxfattribs=dict(layer="BELOW-GRADE", color=5))
    s.line("BELOW-GRADE", x, y - 38.5, x + 16, y - 34.5, color=5)
    s.line("BELOW-GRADE", x, y - 34.5, x + 16, y - 38.5, color=5)
    s.text(x + 19, y - 37.5, 2.5, "Bundle pull, 7,600 mm, keep clear above EL 1,500")
    s.notes(x, y - 51, "NOTES", ["Plant grid E 100.000, N 100.000 is at 0,0 in the CAD files. Grade is EL 0.",
                                 ["Existing equipment is shown at indicative positions. Confirm by site", "survey before detailed design."],
                                 ["The fired reboiler and the inlet gas heater stay in place as standby."],
                                 ["Drawn from the 3D model HR-S2 System Model; see HR-LST-01 for lines."]], 2.4)
    return s.save(path)


# ------------------------------------------------------------------ WHRU area
def ga_whru(path):
    S = 100
    s = Sheet("HR-GA-01", "WHRU, ducts and stacks", "General arrangement, plan and elevations", S, (-49500, -6000), DATE)
    i, p, L = W(), PI_(), {r["no"]: r for r in D["lines"]}
    bx = (-46500, 14000, -1000, -21000, 31500, 23200)
    sk, old = ("studs",), ("studs", "compressor (existing)", "heater, fired", "cooler (existing)", "separator", "pipe rack")
    # south elevation at true height; plan above it; east elevation to its right
    ve = V.get("whru_s", (0, 1, 0), (1, 0, 0), bx, old)
    put(s, ve, box=(-45400, -1000, -21400, 20300), grade=True)
    grade(s, -45400, -21400)
    vp = V.get("whru_p", (0, 0, -1), (1, 0, 0), bx, sk)
    dy = 24500 - 14600
    put(s, vp, dy=dy, box=(-45400, 14600, -21400, 31400))
    vs = V.get("whru_e", (-1, 0, 0), (0, 1, 0), bx, old)
    dx = -17500 - 14600
    put(s, vs, dx=dx, box=(14600, -1000, 31400, 20300), grade=True)
    grade(s, 14600, 31400, dx=dx)
    yc, zc, sb, sx = P.WH["y"], P.WH["z"], i["sb"], i["sx"]
    # centre lines and labels, south elevation
    for x, z1 in ((sb, 20900), (sx, 20900), (P.WH["x"], 7600)):
        cl(s, (x, 200), (x, z1))
    cl(s, (-45000, zc), (-21600, zc))
    s.pointer((sb + 700, 15800), (-28600, 17400), ["BYPASS STACK", "1,900 ID, 6 mm"], al=0)
    s.pointer((sx - 500, 13200), (-26000, 14600), ["MAIN STACK", "1,600 ID, 6 mm"], al=2)
    s.pointer((-27800, 5600), (-29500, 9800), ["WHRU COIL MODULE", "27 x 10 FINNED TUBES"], al=0)
    s.pointer((sb - 900, 5000), (-33500, 9300), ["DM-01 DIVERTER", "FAILS TO BYPASS"], al=2)
    s.pointer((-30900, 4000), (-36900, 2300), ["EX-102"], al=2)
    s.pointer((-41500, 4900), (-41000, 7600), ["EX-101 TO EX-103", "(BEHIND)"], al=0)
    level(s, sb + 1000, i["ztop"], "EL 20,000 TOP OF STACKS", left=True, ext=34)
    level(s, -21400, zc, "EL 4,500", ext=10)
    level(s, -25400, 3000, "EL 3,000 PLATFORM", ext=44)
    s.dim((sb, 0), (P.WH["x"], 0), -2600)
    s.dim((P.WH["x"], 0), (sx, 0), -2600)
    s.dim((P.TURB[0][1], 0), (sb, 0), -2600)
    # plan
    cl(s, (-45000, yc + dy), (-21600, yc + dy))
    for x in (sb, sx, P.WH["x"]):
        cl(s, (x, yc + dy - 2300), (x, yc + dy + 2200))
    s.dim((P.TURB[0][1], 16000 + dy), (P.TURB[0][1], yc + dy), -46100, True)
    s.dim((-25000, i["yb"] + dy), (-24500, yc + dy), -20500, True)
    s.dim((-25000, 16000 + dy), (-25000, i["yb"] + dy), -20500, True)
    s.dim((P.TURB[0][1], 24000 + dy), (i["xt"], 25500 + dy), 18600 + dy)
    lab(s, -43000, 26300 + dy, "EX-101", 2.5)
    lab(s, -33000, 21500 + dy, "EX-102", 2.5)
    lab(s, -34200, yc + dy, "EX-103", 2.5)
    lab(s, -40700, 24500 + dy, "DM-02A", 2.5)
    lab(s, -30500, 20000 + dy, "DM-02B", 2.5)
    s.pointer((-25700, 24900 + dy), (-23900, 24200 + dy), ["PLATFORM", "EL 3,000"], al=0)
    s.pointer((p["xs"], 20300 + dy), (-27900, 19300 + dy), ["HO-101"], al=2)
    tie(s, P.TURB[0][1], 16000 + dy, "TP-08", 1500, -700)
    tie(s, P.TURB[1][1], 16000 + dy, "TP-09", 1700, -700)
    # east elevation
    cl(s, (yc + dx, 200), (yc + dx, 20900))
    s.pointer((26660 + dx, 4900), (23600 + dx, 9700), ["ISOLATION VALVES", "NPS 12 CL150"], al=2)
    s.pointer((17200 + dx, 7200), (16200 + dx, 11500), ["HOT-OIL MAINS", "2 x NPS 12"], al=0)
    level(s, 31400 + dx, 7200, "EL 7,200", ext=9)
    level(s, 31400 + dx, 4500, "EL 4,500", ext=9)
    level(s, 31400 + dx, 3000, "EL 3,000", ext=9)
    s.dim((P.ANCHOR_Y + dx, 0), (yc + dx, 0), -2600)
    ox, oy = s.o
    s.view_title((-33400 - ox) / S, (dy + 14600 - oy) / S - 13, "PLAN, SCALE 1:100")
    s.view_title((-33400 - ox) / S, 19, "SOUTH ELEVATION, SCALE 1:100", "Existing compressors left out for clarity")
    s.view_title((23000 + dx - ox) / S, 19, "EAST ELEVATION, SCALE 1:100", "Existing compressors left out for clarity")
    vi = V.get("whru_i", (1, 1, -1), (1, -1, 0), (-46500, 16500, -10, -21000, 31500, 23200), old + ("foundation",))
    scaled(s, vi, 0.62, *axo(-32500, 23500, 7000), *s.p(410, 408))
    s.view_title(410, 276, "VIEW FROM THE SOUTH-WEST", "Not to scale")
    north(s, 48, 545, 9)
    # tables
    M, du = P.MW, D["duct"]
    x = 505
    rows = [["COIL DATA", ""], ["Duty", f"{B['loop']['Q']:,.0f} kW"], ["Exhaust", f"{B['derived']['exhaustKgS']:.2f} kg/s, {B['loop']['exhaustIn']:.0f} to {B['loop']['exhaustOut']:.0f} °C"], ["Hot oil", f"{D['loop']['m3h']:.0f} m3/h, {B['loop']['ret']:.0f} to {B['loop']['supply']:.0f} °C"], ["Tubes", f"{M['tubes']} finned, 2 in. OD, {M['L']:,.0f} mm fin length"], ["Arrangement", f"{M['rows']} rows, {M['circuits']} circuits, counter-current"],
            ["Outside area", f"{B['coil']['area']:,.0f} m2"], ["Casing opening", f"{i['cw']:,.0f} x {i['ch']:,.0f} mm"], ["Weight, dry", f"{M['kg'] / 1000:.1f} t"], ["Detail drawing", "HR-WHRU-GA"]]
    y = s.table(x, 566, [38, 72], rows, None, (), 6.4, 2.3)
    x2 = 626
    rows = [["DUCT OR STACK", "SIZE, mm", "GAS, °C", "m/s", "LOSS, Pa"]]
    size = ["1,400 square", "1,400 square", "2,000 square", "to 3,116 x 3,043", "to 1,800 x 2,300", "1,600 dia."]
    for r, z in zip(du["rows"], size):
        rows.append([r["name"], z, f"{r['T']:.0f}", f"{r['v']:.1f}", f"{r['dp'] * 1000:.0f}"])
    rows += [["Stack draught, 15.5 m", "", "", "", f"-{du['draft'] * 1000:.0f}"], ["Total of the longer path, less draught", "", "", "", f"{du['net'] * 1000:.0f}"], ["Coil", "", "", "", f"{du['coil'] * 1000:.0f}"], ["Allowed at the turbine for ducts", "", "", "", f"{du['allowed'] * 1000:.0f}"]]
    s.table(x2, 566, [74, 38, 19, 19, 27], rows, "" and None, (1, 2, 3, 4), 6.4, 2.3)
    s.notes(x2, 478, "NOTES", [["DM-01 swings between the coil and the bypass stack. On loss of air,", "power or oil flow it opens to the bypass."], ["DM-02A and DM-02B isolate one turbine while the other runs."], ["Ducts: 5 mm plate with stiffeners, 100 mm external insulation, cloth", "expansion joints at the turbines, dampers and coil (not shown)."], ["Exhaust flow is split equally between the two turbines (assumed)."], ["Sample ports, access doors, drains and lighting are not shown."]], 2.4)
    return s.save(path)


# ------------------------------------------------------------------ reboiler and hot-oil area
def ga_oil(path):
    S = 50
    s = Sheet("HR-GA-02", "Reboiler, pumps and expansion tank", "General arrangement, plan and elevation", S, (-30200, -39200), DATE)
    p = PI_()
    bx = (-28600, -25600, -1000, 1800, -11200, 13000)
    sk, xr = ("studs", "E-02", "standby"), 300
    vp = V.get("oil_p", (0, 0, -1), (1, 0, 0), (-28600, -25600, -1000, 1800, -11200, 7000 + 4000), sk)
    put(s, vp, box=(-28400, -25300, xr, -11600))
    ve = V.get("oil_e", (0, 1, 0), (1, 0, 0), bx, sk)
    dy = -37000
    put(s, ve, dy=dy, box=(-28400, -950, xr, 10700), grade=True)
    grade(s, -28400, xr, dy=dy)
    yA, yB, yS = P.E1A["y"], P.E1B["y"], p["yS"]
    # plan: centre lines and tags
    for y in (yA, yB):
        cl(s, (-12700, y), (-4300, y))
    for y in (P.PA_Y, P.PB_Y):
        cl(s, (-24100, y), (-17500, y))
    cl(s, (P.TK["x"] - 2300, P.TK["y"]), (P.TK["x"] + 2500, P.TK["y"]))
    lab(s, -8300, yA + 720, "E-01A", 3.5)
    lab(s, -8300, yB - 720, "E-01B", 3.5)
    lab(s, -23000, P.PA_Y + 800, "P-01A", 3.5)
    lab(s, -23000, P.PB_Y - 800, "P-01B", 3.5)
    lab(s, P.TK["x"], P.TK["y"] + 330, "TK-01", 3.5)
    lab(s, -2000, -13000, "REGENERATOR", 2.5, 3, "PROCESS-EXISTING")
    ptr = lambda a, b, t, al=None: s.pointer(a, b, t, 2.5, al)
    ptr((p["x3"], yS + 100), (-16100, -14300), ["TV-102, NPS 8 THREE-WAY"], 0)
    ptr((-19050, P.PA_Y + 250), (-18600, -14700), ["BASKET STRAINER"], 0)
    lab(s, -25600, yS, "HO-101, EL 4,200", 2.5)
    lab(s, -23700, p["yRet"], "HO-106, EL 3,360", 2.5)
    lab(s, -14800, yS, "HO-101 OVER HO-104", 2.2)
    ptr((p["xE"], -20500), (-16400, -20900), ["HO-109, NPS 4, EL 2,500"], 0)
    ptr((-4700, -14200), (-5300, -12500), ["AM-103, NPS 12"], 2)
    ptr((-2000, -16500), (-1300, -17700), ["AM-104", "NPS 12"], 0)
    ptr((-3975, -15600), (-3300, -20000), ["AM-101", "NPS 6"], 0)
    ptr((p["xs"], -14000), (-26900, -12600), ["HO-101"], 0)
    pull(s, P.E1A["x"], yA, 450, 7600, "")
    pull(s, P.E1B["x"], yB, 450, 7600, "")
    lab(s, -14600, yB, "BUNDLE PULL 7,600", 2.2)
    lab(s, -14600, yA, "BUNDLE PULL 7,600", 2.2)
    # setting out, plan
    s.dim((p["xs"], -11900), (p["xr"], -11900), -11250)
    yb = -25600
    s.dim((p["xs"], yS), (P.TK["x"], P.TK["y"]), yb)
    s.dim((P.TK["x"], P.TK["y"]), (P.PUMP_X, P.PB_Y), yb)
    s.dim((P.PUMP_X, P.PB_Y), (p["xsh"], yS), yb)
    s.dim((p["xsh"], yS), (p["x3"], yS), yb)
    s.dim((p["x3"], yS), (P.E1A["x"], yB), yb)
    s.dim((P.E1A["x"], yB), (-2000, -14000), yb)
    s.dim((-4000, yB), (-4000, yS), 900, True)
    s.dim((-4000, yS), (-4000, yA), 900, True)
    s.dim((-900, -13000), (-4000, yA), 900, True)
    s.dim((-24100, P.PB_Y), (-24100, P.PA_Y), -28750, True)
    s.dim((-27000, P.TK["y"]), (-24100, P.PB_Y), -28750, True)
    s.dim((-24100, P.PA_Y), (p["xr"], p["yRet"]), -28750, True)
    tie(s, -3075, -13400, "TP-01", -900, 1150)
    tie(s, -3050, -13000, "TP-02", 300, 1250)
    tie(s, -2000, -14050, "TP-03", 1500, -500)
    # elevation
    lab(s, P.TK["x"], 9000 + dy, "TK-01", 3.5)
    lab(s, -8300, 1980 + dy, "E-01B (E-01A BEHIND)", 3)
    ptr((-20830, 2050 + dy), (-22300, 2050 + dy), ["CHECK AND", "GATE VALVES"], 2)
    ptr((p["x3"], 4700 + dy), (-16000, 5900 + dy), ["TV-102"], 0)
    ptr((p["x3"], 2600 + dy), (-16250, 2600 + dy), ["HO-108, NPS 8", "BALANCING VALVE"], 0)
    ptr((-24990, 5500 + dy), (-23300, 5900 + dy), ["HO-109, NPS 4", "HV-109 LOCKED OPEN"], 0)
    lab(s, -14300, 4200 + dy, "HO-101", 2.5)
    lab(s, -14300, 754 + dy, "HO-104", 2.5)
    lab(s, -5600, 3500 + dy, "AM-104", 2.5)
    for z, t in ((4700, "EL 4,700"), (3500, "EL 3,500"), (1980, "EL 1,980"), (754, "EL 754")):
        level(s, xr, z, t, dy=dy, ext=9)
    level(s, P.TK["x"] + 2000, 9000, "EL 9,000", dy=dy, ext=16)
    level(s, -24000, PI_zp(), f"EL {PI_zp():,.0f} PLATFORM", dy=dy, ext=22)
    ox, oy = s.o
    s.text((-13800 - ox) / S, (-26450 - oy) / S, 4, "PLAN, SCALE 1:50", 1)
    s.text((-13800 - ox) / S, 14.5, 4, "ELEVATION LOOKING NORTH, SCALE 1:50", 1)
    # tables
    x, pu, T, V8 = 641, D["pump"], D["tank"], D["valve"]
    rows = [["HOT-OIL SYSTEM", ""], ["Circulation", f"{pu['q']:.0f} m3/h, 165 / 140 °C"], ["Pumps", f"2 x 100 %, {pu['head']:.0f} m, {pu['motor']} kW motors"], ["Loop loss, calculated", f"{D['loop']['total']:.0f} kPa of {pu['dp']} rated"], ["NPSH available", f"{pu['npsha']:.0f} m"], ["Oil in circulation", f"{T['loop']:.1f} m3"],
            ["Expansion, -40 to 165 °C", f"{T['dV']:.1f} m3"], ["TK-01", f"{T['ID']:,.0f} ID x {T['TT']:,.0f} T-T, {T['vol']:.1f} m3"], ["TV-102", f"NPS 8, Kv {V8['kv']:.0f}, authority {V8['authority']:.2f}"], ["Reboiler driving head", f"{D['thermosyphon']['drive']:.0f} kPa against {D['thermosyphon']['loss']:.0f} kPa loss"]]
    y = s.table(x, 566, [43, 69], rows, None, (), 6.4, 2.3)
    fx = D["flex"]["rows"]
    rows = [["EXPANSION", "GROWTH", "LEG, m", "NEEDED"]] + [[a, f"{r['growth']:.0f} mm", f"{r['have']:.1f}", f"{r['need']:.1f}"] for a, r in zip(("HO-101, south end", "HO-106, south end", "Both, at the WHRU"), fx)]
    y = s.table(x, y - 6, [46, 24, 21, 21], rows, None, (1, 2, 3), 6.4, 2.3)
    s.notes(x, y - 11, "NOTES", [["Lines slope 1:200 to low-point drains. Vents", "at high points, back to TK-01."], ["Oil lines: 75 mm mineral wool, closed-cell", "glass at flanges. Amine lines: 50 mm."], ["Line growth is taken for -40 to 165 °C by the", "guided-cantilever method. Check with a", "stress model in detailed design."], ["Both suction strainers have a DP gauge."], ["Curb and oil containment under P-01 and", "E-01 are not shown."]], 2.4)
    return s.save(path)


def PI_zp():
    return V.plant().info["tank"]["zp"]


# ------------------------------------------------------------------ inlet gas preheater area
def ga_gas(path):
    S = 50
    s = Sheet("HR-GA-03", "Inlet gas preheater", "General arrangement, plan and elevations", S, (-59500, -12700), DATE)
    p = PI_()
    X0, X1, Y0, Y1, Y2 = -57300, -40700, 4300, 15400, 13300
    bx = (X0 - 400, 4400, -1000, X1 + 400, Y1 + 200, 8200)
    sk, old = ("studs",), ("studs", "compressor (existing)", "heater, fired", "EX-101", "DM-02", "WHRU and duct", "exhaust, inlet")
    vp = V.get("gas_p", (0, 0, -1), (1, 0, 0), bx, sk + ("compressor (existing)", "EX-101", "DM-02", "WHRU and duct", "exhaust, inlet"))
    put(s, vp, box=(X0, Y0, X1, Y1))
    ve = V.get("gas_s", (0, 1, 0), (1, 0, 0), bx, old)
    dy = -10350
    put(s, ve, dy=dy, box=(X0, -950, X1, 8000), grade=True)
    grade(s, X0, X1, dy=dy)
    vw = V.get("gas_e", (-1, 0, 0), (0, 1, 0), bx, old)
    dx = -38300 - Y0
    put(s, vw, dx=dx, dy=dy, box=(Y0, -950, Y2, 8000), grade=True)
    grade(s, Y0, Y2, dy=dy, dx=dx)
    y3, x3 = P.E3["y"], P.E3["x"]
    cl(s, (x3 - 1300, y3), (x3 + 7200, y3))
    pull(s, x3, y3, 450, 4200, "")
    ptr = lambda a, b, t, al=None: s.pointer(a, b, t, 2.5, al)
    lab(s, x3 + 3300, y3, "E-03", 3.5)
    lab(s, x3 - 2700, y3, "BUNDLE PULL 7,600", 2.2)
    n = V.plant().nozzles
    sx1, sx2, tx = n["E-03-S1"][0].x, n["E-03-S2"][0].x, n["E-03-T1"][0].x
    lab(s, -50000, 10000, "NG-101, NPS 14, EL 5,000", 2.5)
    lab(s, -49300, 6600, "NG-103, NPS 12, EL 6,500", 2.5)
    lab(s, -49300, 5600, "NG-104, NPS 12, EL 5,600", 2.5)
    ptr((-50400, 13200), (-51300, 14300), ["NG-102, NPS 14", "EL 4,100"], 2)
    ptr((-43200, 8300), (-43700, 9700), ["TV-103, NPS 6"], 0)
    lab(s, -47000, 14600, "INLET GAS HEATER", 2.5, 3, "PROCESS-EXISTING")
    lab(s, -55600, 13600, "INLET SEPARATOR", 2.5, 3, "PROCESS-EXISTING")
    tie(s, -54500, 13000, "TP-04", 900, 700)
    tie(s, -48850, 15000, "TP-05", -300, -1300)
    yb = Y0 - 700
    s.dim((tx - 1500, 5600), (tx, 6600), yb)
    s.dim((tx, 6600), (sx2, y3), yb)
    s.dim((sx2, y3), (sx1, y3), yb)
    s.dim((sx1, y3), (-44500, 6600), yb)
    s.dim((-44500, 6600), (-41900, 5600), yb)
    s.dim((-41900, 5600), (-41900, 6600), -40000, True)
    s.dim((-41900, 6600), (-46000, y3), -40000, True)
    s.dim((-46000, y3), (sx1, 10000), -40000, True)
    # south elevation
    cl(s, (x3 - 1300, 2000 + dy), (x3 + 7200, 2000 + dy))
    lab(s, x3 + 3300, 2000 + dy, "E-03", 3.5)
    for z, t in ((6500, "EL 6,500"), (5600, "EL 5,600"), (2000, "EL 2,000")):
        level(s, X1, z, t, dy=dy, ext=9)
    ptr((-43200, 2100 + dy), (-43900, 3400 + dy), ["TV-103"], 0)
    # east elevation
    for z, t in ((5000, "EL 5,000"), (4100, "EL 4,100"), (630, "EL 630")):
        level(s, Y2, z, t, dx=dx, dy=dy, ext=9)
    cl(s, (y3 + dx, 200 + dy), (y3 + dx, 7600 + dy))
    s.dim((5600 + dx, 5800 + dy), (y3 + dx, 6900 + dy), dy + 7900)
    s.dim((y3 + dx, 6900 + dy), (10000 + dx, 5200 + dy), dy + 7900)
    ox, oy = s.o
    s.view_title(((X0 + X1) / 2 - ox) / S, (Y0 - 1500 - oy) / S, "PLAN, SCALE 1:50")
    s.view_title(((X0 + X1) / 2 - ox) / S, 17, "SOUTH ELEVATION, SCALE 1:50", "Pipe rack, compressor and heater left out for clarity")
    s.view_title(((Y0 + Y2) / 2 + dx - ox) / S, 17, "EAST ELEVATION, SCALE 1:50")
    north(s, 372, 545, 9)
    vi = V.get("gas_i", (1, 1, -1), (1, -1, 0), (X0, 4400, -10, X1, Y2, 8200), old + ("foundation",))
    scaled(s, vi, 0.62, *axo(-49500, 8800, 3400), *s.p(585, 335))
    s.view_title(585, 236, "VIEW FROM THE SOUTH-WEST", "Not to scale")
    # tables
    M, by, L = P.M3, D["bypass"], {r["no"]: r for r in D["lines"]}
    x = 440
    t, sh = M["design"]["rate"]["t"], M["design"]["rate"]["s"]
    rows = [["E-03", "SHELL SIDE", "TUBE SIDE"], ["Fluid", "Raw gas from the inlet separator", "Raw gas from the inlet compressor"], ["Flow, kg/s", f"{M['cold']['m']:.1f}", f"{M['hot']['m']:.1f}"], ["Temperature in / out, °C", f"{M['cold']['tin']:.0f} / {M['cold']['tout']:.0f}", f"{M['hot']['tin']:.0f} / {M['hot']['tout']:.0f}"], ["Operating pressure, kPag", f0(B["pressure"]["C5"]), f0(B["pressure"]["H1"])], ["Design pressure, kPag", f0(M["pS"]), f0(M["pT"])],
            ["Pressure drop, kPa", f"{sh['dp']:.0f}", f"{t['dp']:.0f}"], ["Duty, kW", f0(M["duty"]), ""], ["TEMA size and type", "29-240 BES", ""], ["Weight empty, t", f"{M['dry'] / 1000:.1f}", ""]]
    y = s.table(x, 566, [44, 58, 58], rows, None, (1, 2), 6.4, 2.3)
    x2 = 616
    rows = [["LINE", "NPS", "FROM", "TO", "m/s", "kPa"]] + [[k, f"{L[k]['nps']} Sch {L[k]['sch']}", L[k]["frm"].split(" (")[0], L[k]["to"].split(" (")[0], f"{L[k]['v']:.1f}", f"{L[k]['dp']:.1f}"] for k in ("NG-101", "NG-102", "NG-103", "NG-104", "NG-105")]
    y2 = s.table(x2, 566, [20, 25, 47, 47, 13, 13], rows, None, (1, 4, 5), 6.4, 2.1)
    s.notes(x2, y2 - 11, "NOTES", [["TV-103 bypasses up to " + f"{by['frac'] * 100:.0f}" + " % of the hot gas to hold 30 °C at the", "compressor suction line. Kv required " + f"{by['kv']:.0f}" + "."], ["Raw gas on both sides: a tube leak cannot reach the sales gas."], ["The shell is rated for 10/13 of the tube-side pressure, so a broken", "tube does not need a relief valve sized for it."], ["Sour service: NACE MR0175 / ISO 15156. CL600 flanges, RTJ facing."], ["Double block and bleed with spectacle blinds at each tie-in", "(HR-PID-02)."]], 2.4)
    return s.save(path)


# ------------------------------------------------------------------ isometric views
def iso(path):
    s = Sheet("HR-ISO-01", "Isometric views", "Projected from the 3D model, hidden lines removed", None, (0, 0), DATE, projection="Isometric")
    nog = ("studs", "foundation")
    v = V.get("iso_all", (1, 1, -1), (1, -1, 0), None, nog)
    f, ctr = 1 / 172, axo(-25500, 2500, 4500)
    m = scaled(s, v, f, *ctr, 300, 404)
    t = lambda x, y, z, X, Y, n, al=None: s.pointer(m(axo(x, y, z)), (X, Y - 12), n, 2.8, al)
    t(-26900, 29500, 6200, 236, 512, ["WHRU"], 0)
    t(W()["sx"], 29000, 17000, 232, 566, ["MAIN STACK"], 0)
    t(W()["sb"], 29000, 17500, 110, 556, ["BYPASS STACK"], 2)
    t(-43000, 22000, 5200, 84, 398, ["EX-101"], 2)
    t(-27600, 20800, 4500, 248, 496, ["EX-102"], 0)
    t(-27296, 13500, 7360, 276, 530, ["HOT-OIL MAINS", "HO-101 AND HO-106"], 0)
    t(-25600, -22600, 9600, 392, 396, ["TK-01"], 2)
    t(-22500, -18600, 700, 392, 303, ["P-01A AND P-01B"], 2)
    t(-7000, -18500, 2400, 525, 330, ["E-01A AND E-01B"], 0)
    t(-47000, 8600, 2300, 92, 330, ["E-03"], 2)
    t(-2000, -13000, 15000, 525, 490, ["AMINE REGENERATOR"], 0)
    t(-2000, 12000, 20000, 330, 566, ["AMINE CONTACTOR"], 2)
    t(-1000, 0, 11300, 470, 540, ["AC-02, AC-03 AND AC-04"], 0)
    t(-50000, -4000, 9600, 240, 300, ["EXISTING PIPE RACK"], 0)
    s.view_title(330, 256, "WHOLE SYSTEM FROM THE SOUTH-WEST")

    def window(v, f, c, x0, y0, x1, y1):
        """One detail, cut off at a frame."""
        X, Y = (x0 + x1) / 2, (y0 + y1) / 2
        s.rect("TABLES", x0, y0, x1, y1)
        return scaled(s, v, f, *c, X, Y, ((x0 - X) / f + c[0], (y0 - Y) / f + c[1], (x1 - X) / f + c[0], (y1 - Y) / f + c[1]))
    v2 = V.get("iso_oil", (-1, 1, -1), (1, 1, 0), (-28500, -26000, -10, 700, -11000, 12500), nog + ("E-02", "standby"))
    m2 = window(v2, 1 / 86, axo(-15800, -17000, 2600, True), 26, 24, 330, 240)
    t2 = lambda x, y, z, X, Y, n, al=None: s.pointer(m2(axo(x, y, z, True)), (X, Y), n, 2.8, al)
    t2(-25300, -22600, 9750, 56, 233, ["TK-01"], 0)
    t2(-22600, -18300, 1000, 82, 60, ["P-01A AND P-01B"], 0)
    t2(-16600, -17000, 4700, 205, 168, ["TV-102"], 0)
    t2(-19050, -18200, 1000, 128, 40, ["STRAINERS"], 0)
    t2(-7500, -18600, 2300, 215, 34, ["E-01B"], 2)
    t2(-7500, -15500, 2380, 262, 138, ["E-01A"], 0)
    t2(-14000, -17000, 760, 160, 52, ["HO-104"], 0)
    s.view_title(178, 16, "HOT-OIL AND REBOILER AREA FROM THE SOUTH-EAST")
    v3 = V.get("iso_gas", (1, 1, -1), (1, -1, 0), (-58500, 4300, -10, -40000, 13300, 7500), nog + ("pipe rack", "compressor (existing)", "heater, fired", "EX-101", "DM-02", "WHRU and duct", "exhaust, inlet"))
    m3 = window(v3, 1 / 82, axo(-49200, 8300, 3200), 560, 92, 828, 300)
    t3 = lambda x, y, z, X, Y, n, al=None: s.pointer(m3(axo(x, y, z)), (X, Y), n, 2.8, al)
    t3(-50000, 8600, 2400, 715, 118, ["E-03"], 0)
    t3(-43200, 8300, 2100, 782, 178, ["TV-103"], 0)
    t3(-50500, 6600, 6660, 690, 285, ["NG-103"], 2)
    t3(-50500, 10000, 5180, 625, 262, ["NG-101"], 2)
    s.view_title(694, 84, "INLET GAS PREHEATER FROM THE SOUTH-WEST")
    s.notes(640, 572, "NOTES", ["Vector views projected from HR-S2 System Model.", "Foundations and insulation are not shown.", ["The same model is supplied as STEP (solids) and as a", "3D DWG (meshes) on separate layers."]], 2.5)
    return s.save(path)


if __name__ == "__main__":
    import sys
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for f, n in ((plot_plan, "HR-PLT-01"), (ga_whru, "HR-GA-01"), (ga_oil, "HR-GA-02"), (ga_gas, "HR-GA-03"), (iso, "HR-ISO-01")):
        if len(sys.argv) > 2 and n not in sys.argv[2:]:
            continue
        f(os.path.join(out, n + ".dxf"))
        print(n)
