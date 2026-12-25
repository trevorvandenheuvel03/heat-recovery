"""HR-LST-01 equipment, line and valve lists with the design checks, and HR-TK01-GA the expansion tank."""
import json
import math
import os
import re
import sys

import plant as P
from draw_plant import TIES, equipment
from sheet import Sheet
from solids import FLANGE, PIPE, head_pts

B = P.B
D = json.load(open(os.path.join(P.HERE, "design.json")))
DATE = "24 Dec 2026"
n0 = lambda v: f"{v:,.0f}"


def checks():
    """Every design check as (what, calculated, limit, unit, ok, basis)."""
    L, T, F = D["loop"], D["tank"], D["flex"]["rows"]
    v = max(r["v"] for r in D["lines"] if r["no"].startswith("HO"))
    w = min(D["lines"], key=lambda r: r["wall"] - r["tMin"])
    g = max((r for r in D["lines"] if r["no"].startswith("NG")), key=lambda r: r["rhov2"])
    c = [
        ("Loop pressure drop, kPa", L["total"], L["rated"], "<", "0", "Darcy-Weisbach, Crane TP-410, lengths from the 3D model"),
        ("Oil velocity in any line, m/s", v, 3.0, "<", "2", "Usual limit for heat-transfer oil"),
        ("NPSH available at P-01, m", D["pump"]["npsha"], 6.0, ">", "1", "TK-01 at EL 9,000, 100 kPag nitrogen; required value allowed for"),
        ("Pump shaft power, kW", D["pump"]["shaft"] * 1.15, D["pump"]["motor"], "<", "0", "With 15 % motor margin against the motor size"),
        ("TV-102 authority", D["valve"]["authority"], 0.5, ">", "2", "Valve loss over valve plus reboiler branch"),
        ("TK-01 volume, m3", T["vol"], T["need"], ">", "1", f"{T['loop']:.1f} m3 of oil from -40 to 165 °C, level from 25 to 75 %"),
        ("TK-01 shell thickness, mm", T["t"], T["tCalc"] + 3.0, ">", "1", "UG-27 at 350 kPag, E = 0.85, 3 mm corrosion allowance"),
        ("HO-101 flexibility, leg m", F[0]["have"], F[0]["need"], ">", "1", "Guided cantilever, 205 °C range, 207 MPa"),
        ("HO-106 flexibility, leg m", F[1]["have"], F[1]["need"], ">", "1", "As above"),
        ("Mains at the WHRU, leg m", F[2]["have"], F[2]["need"], ">", "1", "As above, 2.7 m from the line anchor"),
        ("Pipe span at the rack, MPa", D["span"]["stress"], 15.9, "<", "1", f"{D['span']['longest']:.1f} m span; ASME B31.1 basis of 15.9 MPa, sag {D['span']['sag']:.1f} mm"),
        (f"Wall of {w['no']}, mm", w["wall"], w["tMin"], ">", "1", "ASME B31.3, A106 Gr. B, 3 mm corrosion, 12.5 % mill tolerance"),
        (f"Gas momentum in {g['no']}, Pa", g["rhov2"], 15000, "<", "0", "Vibration screen for gas lines"),
        ("Duct loss less draught, Pa", D["duct"]["net"] * 1000, D["duct"]["allowed"] * 1000, "<", "0", "Longer path, less 15.5 m of stack draught"),
        ("Reboiler circulation, kPa", D["thermosyphon"]["drive"], D["thermosyphon"]["loss"], ">", "1", "Natural circulation at 20 % vapour, sump level EL 3,700"),
    ]
    return [(a, b, l, s, (b < l) if s == "<" else (b > l), d, t) for a, b, l, s, d, t in c]


def scale_of(no):
    """Scale in the title block of an equipment sheet."""
    import ezdxf
    f = os.path.join(P.HERE, "..", "drawings", no + ".dxf")
    return next((e.dxf.text for e in ezdxf.readfile(f).modelspace().query("TEXT") if re.fullmatch(r"1:[0-9.]+", e.dxf.text)), "-")


def lists(path):
    s = Sheet("HR-LST-01", "Equipment, line and valve lists", "With the design checks of the layout", None, (0, 0), DATE, projection="None", units="as noted")
    M1, M3, C, pu, T = P.M1, P.M3, P.MW, D["pump"], D["tank"]
    K, rh, h = 1.27, 7.7, 2.7
    tab = lambda x, y, cols, rows, title, mid: s.table(x, y, [c * K for c in cols], rows, title, mid, rh, h)
    rows = [["TAG", "EQUIPMENT", "SIZE", "DESIGN, kPag / °C", "WEIGHT, t", "DRAWING"],
            ["WHRU", "Exhaust heat recovery coil", f"{C['tubes']} finned tubes, {B['coil']['area']:,.0f} m2", f"{n0(C['p'])} / {C['tD']} metal", f"{C['kg'] / 1000:.1f}", "HR-WHRU-GA"],
            ["DM-01", "Exhaust diverter damper", "2,000 x 2,000 mm", "2 / 510", "-", "HR-GA-01"], ["DM-02A/B", "Exhaust isolation dampers", "1,400 x 1,400 mm", "2 / 510", "-", "HR-GA-01"],
            ["E-01A/B", "Amine reboiler, 2 shells", f"31-240 BJS, {M1['design']['aInst']:,.0f} m2 total", f"S {n0(M1['pS'])}, T {n0(M1['pT'])} / {M1['tD']}", f"2 x {M1['dry'] / 1000:.1f}", "HR-E01-GA"],
            ["E-03", "Inlet gas preheater", f"29-240 BES, {M3['design']['aInst']:,.0f} m2", f"S {n0(M3['pS'])}, T {n0(M3['pT'])} / {M3['tD']}", f"{M3['dry'] / 1000:.1f}", "HR-E03-GA"],
            ["P-01A/B", "Hot-oil pumps, one spare", f"{pu['q']:.0f} m3/h, {pu['head']:.0f} m, {pu['motor']} kW motor", "1,000 / 195", "-", "HR-GA-02"],
            ["TK-01", "Expansion tank", f"{n0(T['ID'])} ID x {n0(T['TT'])} T-T, {T['vol']:.1f} m3", f"{T['pd']} / 195", f"{tank_weight() / 1000:.1f}", "HR-TK01-GA"],
            ["STACKS", "Main and bypass stacks", "1,600 and 1,900 dia., EL 20,000", "- / 510", "-", "HR-GA-01"]]
    y = tab(25, 572, [20, 50, 66, 48, 22, 30], rows, "EQUIPMENT LIST", (3, 4, 5))
    rows = [["LINE", "FROM", "TO", "NPS", "SCH", "CLASS", "LENGTH", "FLOW", "TEMP", "VEL.", "LOSS", "DESIGN", "WALL / NEEDED", "INSUL."], ["", "", "", "in.", "", "", "m", "kg/s", "°C", "m/s", "kPa", "kPag / °C", "mm", "mm"]]
    sh = lambda t: t.split(" (")[0]
    for r in sorted(D["lines"], key=lambda r: ({"HO": 0, "AM": 1, "NG": 2}[r["no"][:2]], r["no"])):
        rows.append([r["no"], sh(r["frm"]), sh(r["to"]), str(r["nps"]), r["sch"], str(r["cls"]), f"{r['L']:.1f}", f"{r['m']:.1f}" if r["m"] else "-", f"{r['T']:.0f}", f"{r['v']:.1f}" if r["m"] else "-", f"{r['dp']:.1f}" if r["m"] else "-", f"{n0(r['Pd'])} / {r['Td']}", f"{r['wall']:.1f} / {r['tMin']:.1f}", f"{r['insul']:.0f}" if r["insul"] else "bare"])
    s.table(25, y - 13, [c * K for c in [20, 37, 37, 12, 13, 14, 18, 16, 14, 14, 14, 28, 32, 16]], rows, "LINE LIST", tuple(range(3, 14)), rh, h, bold=(1,))
    x = 402
    rows = [["DESIGN CHECK", "CALCULATED", "LIMIT", "RESULT", "BASIS"]]
    ch = checks()
    assert all(c[4] for c in ch), [c[0] for c in ch if not c[4]]
    for a, b, l, sg, ok, d, t in ch:
        rows.append([a, f"{b:,.{d}f}", ("max " if sg == "<" else "min ") + f"{l:,.{d}f}", "OK" if ok else "FAILS", t])
    y = tab(x, 572, [62, 26, 28, 18, 122 + 78], rows, "DESIGN CHECKS", (1, 2, 3))
    rows = [["VALVE", "SERVICE", "SIZE AND CLASS", "SETTING"], ["TV-102", "Three-way, oil to E-01 or bypass", "NPS 8 CL150, Kv 630", "102 °C regenerator top"], ["TV-103", "Hot gas bypass of E-03", f"NPS 6 CL600, Kv {D['bypass']['kv']:.0f}", "30 °C raw gas"], ["PV-103A/B", "TK-01 nitrogen in and vent", "NPS 1 CL150", "100 kPag"], ["PSV-101", "WHRU coil, blocked in", "by detail design", "1,000 kPag"], ["PSV-103", "TK-01, fire", "by detail design", "350 kPag"],
            ["PSV-104A/B", "E-01 oil side, thermal", "NPS 3/4 x 1", "1,000 kPag"], ["PSV-301", "E-03 shell, fire", "by detail design", f"{n0(M3['pS'])} kPag"], ["PSV-302", "E-03 tubes, fire", "by detail design", f"{n0(M3['pT'])} kPag"], ["FE-101", "Oil flow orifice", f"NPS 12, bore ratio {D['loop']['beta']:.2f}", f"{D['loop']['dpFe']:.0f} kPa at 412 m3/h"]]
    y1 = tab(x, y - 13, [24, 54, 44, 42], rows, "CONTROL AND RELIEF VALVES", (2, 3))
    rows = [["TIE-IN", "LOCATION", "LINE"]] + [[a, b, c] for a, b, c, *_ in TIES]
    tab(x + 164 * K + 10, y - 13, [18, 100, 22], rows, "TIE-INS", (2,))
    rows = [["DRAWING", "TITLE", "SCALE"], ["HR-PFD-01", "Process flow diagram", "NTS"], ["HR-PID-01", "Hot-oil system, P&ID", "NTS"], ["HR-PID-02", "Inlet gas preheater tie-in, P&ID", "NTS"], ["HR-PLT-01", "Plot plan", "1:125"], ["HR-GA-01", "WHRU, ducts and stacks", "1:100"], ["HR-GA-02", "Reboiler, pumps and expansion tank", "1:50"], ["HR-GA-03", "Inlet gas preheater", "1:50"], ["HR-ISO-01", "Isometric views", "NTS"], ["HR-LST-01", "Equipment, line and valve lists", "-"]]
    rows += [[k, t, scale_of(k)] for k, t in (("HR-E01-GA", "E-01 amine reboiler"), ("HR-E03-GA", "E-03 inlet gas preheater"), ("HR-WHRU-GA", "WHRU coil"))] + [["HR-TK01-GA", "TK-01 expansion tank", "1:15"]]
    tab(x, y1 - 13, [28, 76, 20], rows, "DRAWING LIST", (2,))
    s.notes(570, y1 - 10.5, "NOTES", [["Lengths are centre-line lengths from the 3D model, up to the", "outside of the header at a branch."], ["Pipe ASTM A106 Gr. B; fittings ASME B16.9; flanges ASME B16.5", "weld neck; piping code ASME B31.3."],
                               ["HO-109 only breathes: oil moves in it as the loop warms or cools.", "It is left bare so TK-01 stays near 60 °C."], ["AM-103 and AM-104 carry 20 % vapour by mass. AM and NG lines are", "in sour service."],
                               ["Weights are dry and estimated. Dampers, stacks and pumps are for", "the supplier to weigh."]], 2.6)
    return s.save(path)


def tank_weight():
    T = P.TANK
    R, t = T["ID"] / 2000, T["t"] / 1000
    shell = math.pi * (2 * R + t) * t * T["TT"] / 1000
    heads = 2 * 1.084 * (2 * R) ** 2 * t * 1.0                              # 2:1 head surface
    return (shell + heads) * 7850 * 1.35                                   # nozzles, manway and saddles as 35 %


def tank_ga(path):
    S = 15
    s = Sheet("HR-TK01-GA", "TK-01 Expansion tank", "General arrangement", S, (-3050, -4900), DATE)
    T, tk = P.TANK, D["tank"]
    R, t, LT = T["ID"] / 2, T["t"], T["TT"]
    xa, xb = -LT / 2, LT / 2
    rk, rc, a, dep = head_pts(R)
    m = s.m
    ly = dict(layer="EQUIPMENT")
    cl = lambda p, q: m.add_line(p, q, dxfattribs=dict(layer="CENTRE"))

    def head(x, sg, r, dt):
        """Dished head outline as three arcs."""
        w = lambda c, rad, a0, a1: m.add_arc(c, rad, a0, a1, dxfattribs=ly)
        kn, ad = (x, r - rk), math.degrees(a)
        if sg > 0:
            w((x, R - rk), rk + dt, ad, 90)
            w((x, -(R - rk)), rk + dt, 270, 360 - ad)
            w((x + dep - rc, 0), rc + dt, 360 - ad, ad)
        else:
            w((x, R - rk), rk + dt, 90, 180 - ad)
            w((x, -(R - rk)), rk + dt, 180 + ad, 270)
            w((x - dep + rc, 0), rc + dt, 180 - ad, 180 + ad)
    # ---- side elevation, looking north
    for dt in (0, t):
        for sg in (-1, 1):
            m.add_line((xa, sg * (R + dt)), (xb, sg * (R + dt)), dxfattribs=ly if dt else dict(layer="BELOW-GRADE"))
            if dt:
                head(sg * LT / 2, sg, R, dt)
    for x in (xa, xb):
        m.add_line((x, -R - t), (x, R + t), dxfattribs=ly)
    cl((xa - dep - 250, 0), (xb + dep + 420, 0))
    face = R + t + 200
    N = [("N1", 0, -1, 4, "Expansion line, HO-109"), ("N2", xa + 700, 1, 2, "Nitrogen in and vent"), ("N3", xa + 1300, 1, 3, "Relief valve PSV-103"), ("N4", xa + 1900, 1, 2, "Fill and PSV-101 return")]
    for tag, x, sg, nps, _ in N:
        od = PIPE[nps][0]
        fo, ft = FLANGE[150][nps][:2]
        for k in (-1, 1):
            m.add_line((x + k * od / 2, sg * (R + t)), (x + k * od / 2, sg * (face - ft)), dxfattribs=ly)
        m.add_lwpolyline([(x - fo / 2, sg * (face - ft)), (x + fo / 2, sg * (face - ft)), (x + fo / 2, sg * face), (x - fo / 2, sg * face)], close=True, dxfattribs=ly)
        cl((x, sg * (R - 120)), (x, sg * (face + 60)))
        c = (x, sg * (face + 170))
        m.add_circle(c, 4.2 * S, dxfattribs=dict(layer="TEXT"))
        s.text((c[0] - s.o[0]) / S, (c[1] - s.o[1]) / S, 2.6, tag, 3)
    # manway
    x0 = xb + dep + t
    m.add_lwpolyline([(x0 - 32, -254), (x0 + 150, -254)], dxfattribs=ly)
    m.add_lwpolyline([(x0 - 32, 254), (x0 + 150, 254)], dxfattribs=ly)
    for q in (x0 + 150, x0 + 196):
        m.add_lwpolyline([(q, -349), (q + 43, -349), (q + 43, 349), (q, 349)], close=True, dxfattribs=ly)
    c = (x0 + 420, 0)
    m.add_circle(c, 4.2 * S, dxfattribs=dict(layer="TEXT"))
    s.text((c[0] - s.o[0]) / S, (c[1] - s.o[1]) / S, 2.6, "M1", 3)
    # saddles
    zf = -(R + t + 350)
    for k, sx in enumerate((xa + LT * 0.2, xb - LT * 0.2)):
        m.add_lwpolyline([(sx - 110, zf), (sx + 110, zf), (sx + 110, zf + 14), (sx - 110, zf + 14)], close=True, dxfattribs=ly)
        for q in (-7, 7):
            m.add_line((sx + q, zf + 14), (sx + q, -R * 0.35), dxfattribs=dict(layer="EQUIPMENT", lineweight=18))
        cl((sx, zf - 60), (sx, -R * 0.2))
        s.text((sx - s.o[0]) / S, (zf - 130 - s.o[1]) / S, 2.3, ("FIXED", "SLIDING")[k], 1)
    # level bridle, on the far side: hidden
    xl = xa + 500
    m.add_line((xl, -R * 0.62 - 120), (xl, R * 0.62 + 120), dxfattribs=dict(layer="BELOW-GRADE"))
    s.pointer((xl, 300), (xl + 420, 480), ["LEVEL BRIDLE LT-109, LG-109", "NPS 2, FAR SIDE"], 2.5, 0)
    s.dim((xa, -R), (xb, -R), zf - 560)
    s.dim((xa - dep - t, 0), (xa, -R), zf - 560)
    s.dim((xb, -R), (xb + dep + t, 0), zf - 560)
    s.dim((xa, -R), (xa + LT * 0.2, zf), zf - 340)
    s.dim((xa + LT * 0.2, zf), (xb - LT * 0.2, zf), zf - 340)
    s.dim((xb - LT * 0.2, zf), (xb, -R), zf - 340)
    s.dim((xa, R), (N[1][1], face), face + 420)
    s.dim((N[1][1], face), (N[2][1], face), face + 420)
    s.dim((N[2][1], face), (N[3][1], face), face + 420)
    s.dim((N[3][1], face), (xb, R), face + 420)
    s.dim((xa - 300, zf), (xa - dep - 100, 0), xa - dep - 480, True)
    s.dim((xa - dep - 100, 0), (N[1][1], face), xa - dep - 480, True)
    ox, oy = s.o
    s.view_title((0 - ox) / S, (zf - 1000 - oy) / S, "SIDE ELEVATION, SCALE 1:15")
    # ---- end view, looking west from the manway end
    cx = 4150
    m.add_circle((cx, 0), R + t, dxfattribs=ly)
    for r in (254, 349):
        m.add_circle((cx, 0), r, dxfattribs=ly)
    for i in range(20):
        q = 2 * math.pi * (i + 0.5) / 20
        m.add_circle((cx + 317.5 * math.cos(q), 317.5 * math.sin(q)), 15.9, dxfattribs=dict(layer="EQUIPMENT", lineweight=13))
    cl((cx - R - 300, 0), (cx + R + 420, 0))
    cl((cx, zf - 80), (cx, face + 120))
    od, fo, ft = PIPE[3][0], *FLANGE[150][3][:2]
    for sg, q in ((1, 3), (-1, 4)):
        od, (fo, ft) = PIPE[q][0], FLANGE[150][q][:2]
        for k in (-1, 1):
            m.add_line((cx + k * od / 2, sg * (R + t)), (cx + k * od / 2, sg * (face - ft)), dxfattribs=ly)
        m.add_lwpolyline([(cx - fo / 2, sg * (face - ft)), (cx + fo / 2, sg * (face - ft)), (cx + fo / 2, sg * face), (cx - fo / 2, sg * face)], close=True, dxfattribs=ly)
    b = R * 0.86
    m.add_lwpolyline([(cx - R * 0.88, zf), (cx + R * 0.88, zf), (cx + R * 0.88, zf + 14), (cx - R * 0.88, zf + 14)], close=True, dxfattribs=ly)
    yb = -math.sqrt((R + t) ** 2 - b ** 2)
    for k in (-1, 1):
        m.add_line((cx + k * b, zf + 14), (cx + k * b, yb), dxfattribs=ly)
    # bridle to the north, on the right when looking west
    yo = math.sqrt((R + t) ** 2 - (R * 0.62) ** 2)
    for z in (-R * 0.62, R * 0.62):
        for k in (-30.15, 30.15):
            m.add_line((cx + yo - 10, z + k), (cx + R + t + 260, z + k), dxfattribs=ly)
    for k in (-30.15, 30.15):
        m.add_line((cx + R + t + 290 + k, -R * 0.62 - 120), (cx + R + t + 290 + k, R * 0.62 + 120), dxfattribs=ly)
    lv = lambda f, tx: (m.add_line((cx - 520, -R + 2 * R * f), (cx + 520, -R + 2 * R * f), dxfattribs=dict(layer="PIPE-AMINE", linetype="DASHED")), m.add_line((cx - 520, -R + 2 * R * f), (cx - R - 200, -R + 2 * R * f), dxfattribs=dict(layer="DIMENSIONS")), s.text((cx - R - 215 - ox) / S, (-R + 2 * R * f - oy) / S - 1, 2.4, tx, 2))
    lv(level(full(165)), f"165 °C, {full(165) * 100:.0f} % FULL")
    lv(level(full(-40)), "-40 °C, 25 % FULL")
    s.dim((cx - R - t, 0), (cx + R + t, 0), face + 420, text="<> OUTSIDE")
    s.dim((cx - b, zf), (cx + b, zf), zf - 340)
    s.view_title((cx - ox) / S, (zf - 1000 - oy) / S, "END VIEW, SCALE 1:15")
    # ---- tables
    x = 622
    rows = [["DESIGN DATA", ""], ["Contents", "Heat-transfer oil, nitrogen blanket"], ["Operating", "100 kPag, up to 165 °C"], ["Design", "350 kPag at 195 °C, MDMT -45 °C"], ["Volume, full", f"{tk['vol']:.2f} m3"], ["Oil in the loop", f"{tk['loop']:.1f} m3"], ["Expansion, -40 to 165 °C", f"{tk['dV']:.2f} m3"], ["Volume needed, 25 to 75 % level", f"{tk['need']:.2f} m3"], ["Shell, calculated + corrosion", f"{tk['tCalc']:.1f} + 3.0 mm"], ["Shell and heads, used", f"{T['t']} mm, SA-516-70N"], ["Heads", "2:1 ellipsoidal"], ["Code", "ASME BPVC VIII Div. 1, E = 0.85"], ["Hydrotest", f"{1.3 * 350:.0f} kPag"], ["Weight, empty / full of oil", f"{tank_weight() / 1000:.1f} / {tank_weight() / 1000 + tk['vol'] * 0.9:.1f} t"]]
    y = s.table(x, 566, [62, 72], rows, None, (), 6.4, 2.3)
    rows = [["MARK", "SERVICE", "NPS", "CLASS"]] + [[a, d, str(n), "150"] for a, _, _, n, d in N] + [["M1", "Manway, hinged blind flange", "20", "150"], ["L1/L2", "Level bridle", "2", "150"]]
    y = s.table(x, y - 12, [18, 78, 18, 20], rows, "NOZZLES", (2, 3), 6.4, 2.3)
    s.notes(x, y - 11, "NOTES", [["Centreline at EL 9,000, above the highest point of the loop."], ["HO-109 is left bare, so the oil in the tank stays near", "60 °C. Put a guard on it where people can touch it."], [f"Fill to 25 % full at -40 °C, or {full(15) * 100:.0f} % when filled at 15 °C."], ["Support frame and platform: HR-GA-02."]], 2.4)
    return s.save(path)


def full(t):
    """Share of the tank that is full with the loop at t, for a 25 % fill at -40 °C."""
    k = D["tank"]
    return 0.25 + k["loop"] * k["beta"] * (t + 40) / k["vol"]


def level(f):
    """Level as a share of the diameter for a volume share f of a horizontal cylinder."""
    a, b = 0.0, 1.0
    for _ in range(60):
        h = (a + b) / 2
        th = 2 * math.acos(1 - 2 * h)
        v = (th - math.sin(th)) / (2 * math.pi)
        a, b = (h, b) if v < f else (a, h)
    return (a + b) / 2


if __name__ == "__main__":
    for c in checks():
        print(c[:5])
    lists(os.path.join(sys.argv[1], "HR-LST-01.dxf"))
    tank_ga(os.path.join(sys.argv[1], "HR-TK01-GA.dxf"))
