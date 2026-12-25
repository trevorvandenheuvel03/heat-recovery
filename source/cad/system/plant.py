"""S2 system layout: every new item at its real size and position, plus the existing plant around it for reference.

Plant coordinates in millimetres: X east, Y north, Z up from grade. Existing equipment positions come from the plant
model in the app and are indicative; the new work is laid out to them.
"""
import json
import math
import os

from solids import *

HERE = os.path.dirname(os.path.abspath(__file__))
B = json.load(open(os.path.join(HERE, "basis.json")))
MW, M1, M3 = B["mech"]["WHRU"], B["mech"]["E-01"], B["mech"]["E-03"]
INS_OIL, INS_AM, INS_GAS = 75, 50, 50          # mm insulation


class Plant:
    def __init__(self, internals=False):
        self.parts, self.lines, self.info = [], {}, {}
        self.internals = internals
        self.nozzles = {}

    def add(self, name, group, shapes, colour, new=True, tag=""):
        shapes = shapes if isinstance(shapes, list) else [shapes]
        p = Part(name, group, shapes, COL[colour], new, tag)
        self.parts.append(p)
        return p

    def multi(self, name, group, items, new=True, tag=""):
        """items: (solid, colour) pairs, one part per colour."""
        by = {}
        for s, c in items:
            by.setdefault(c, []).append(s)
        for i, (c, ss) in enumerate(by.items()):
            self.add(name if len(by) == 1 else f"{name} {['body', 'trim', 'operator', 'detail'][min(i, 3)]}", group, ss, c, new, tag)

    def line(self, ln, group):
        ln.build()
        self.lines[ln.no] = ln
        pipe = [s for s, c in ln.solids if c == ln.colour]
        self.add(f"{ln.no} {ln.service}, NPS {ln.nps} Sch {ln.sch}", group, pipe, ln.colour, True, ln.no)
        rest = [(s, c) for s, c in ln.solids if c != ln.colour]
        if rest:
            self.multi(f"{ln.no} valves", group, rest, True, ln.no)
        return ln


# ------------------------------------------------------------------ positions
WH = dict(x=-26900.0, y=29000.0, z=4500.0)                                       # centre of the coil
E1A, E1B = dict(x=-11500.0, y=-15500.0, z=1980.0), dict(x=-11500.0, y=-18500.0, z=1980.0)     # tubesheet face on the shell axis
E3 = dict(x=-53000.0, y=8600.0, z=2000.0)
REGEN = dict(x=-2000.0, y=-13000.0, r=1050.0, skirt=2500.0, h=18000.0)
TK = dict(x=-25000.0, y=-22600.0, z=9000.0)
PUMP_X, PA_Y, PB_Y, SH_Z = -20500.0, -15800.0, -18200.0, 754.0                     # suction flange face, pump axes, shaft height
TURB = [("inlet", -43000.0, 16000.0), ("sales", -25000.0, 16000.0)]
TANK = dict(ID=1500.0, t=9.5, TT=3000.0)                                      # expansion tank, from design.py
ANCHOR_Y = 23000.0                                                          # line anchor on the hot-oil mains, next to the WHRU
EL_SUP, EL_DIS, EL_RACK = 4200.0, 3360.0, 7200.0
RACK = dict(x0=-58000.0, x1=8000.0, step=6000.0, y=4000.0, lv=[5200.0, 7900.0], top=9600.0)


# ------------------------------------------------------------------ steelwork helpers
def ladder(x, y, z0, z1, face):
    """Vertical ladder with side rails; face is the direction a climber looks at."""
    f = V(*face)
    s = f.cross(Z)
    p = V(x, y, 0)
    out = [box(*sorted_box(p + s * k - f * 5 + Z * z0, p + s * k + f * 60 + s * 10 + Z * z1)) for k in (-225, 215)]
    n = int((z1 - z0) // 300)
    out += [cyl(10, 430, p + s * -215 + f * 25 + Z * (z0 + 300 * (i + 1)), s) for i in range(n)]
    return out


def sorted_box(a, b):
    return min(a.x, b.x), min(a.y, b.y), min(a.z, b.z), max(a.x, b.x), max(a.y, b.y), max(a.z, b.z)


def handrail(pts, z):
    """Posts and two rails along a polyline at platform level z."""
    out = []
    for a, b in zip(pts, pts[1:]):
        a, b = V(a[0], a[1], z), V(b[0], b[1], z)
        L, d = (b - a).Length, (b - a).normalized()
        n = max(1, int(math.ceil(L / 1500)))
        for i in range(n + 1):
            out.append(cyl(21, 1100, a + d * (L * i / n), Z))
        for h in (550, 1100):
            out.append(cyl(21, L, a + Z * h, d))
    return out


def pier(x, y, dx, dy, top, depth=600):
    return box(x - dx / 2, y - dy / 2, -depth, x + dx / 2, y + dy / 2, top)


# ------------------------------------------------------------------ WHRU train
def rect_ring_loft(p0, w0, h0, p1, w1, h1, t=6.0):
    """Transition along X between two rectangles (width along Y, height along Z), wall t."""
    def wire(x, y, z, w, h):
        return cq.Wire.makePolygon([V(x, y - w / 2, z - h / 2), V(x, y + w / 2, z - h / 2), V(x, y + w / 2, z + h / 2), V(x, y - w / 2, z + h / 2)], close=True)
    o = cq.Solid.makeLoft([wire(p0[0], p0[1], p0[2], w0 + 2 * t, h0 + 2 * t), wire(p1[0], p1[1], p1[2], w1 + 2 * t, h1 + 2 * t)], True)
    i = cq.Solid.makeLoft([wire(p0[0], p0[1], p0[2], w0, h0), wire(p1[0], p1[1], p1[2], w1, h1)], True)
    return o.cut(i).Solids()[0]


def duct_path(pts, w, h, t=5.0, cut_start=None, cut_end=None):
    """Rectangular duct along orthogonal points with mitred corners. w is the plan width, h the height (for a riser, both plan sides)."""
    P = [V(*p) for p in pts]
    out = []
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        d = (b - a).normalized()
        if abs(d.z) > 0.9:
            u, v, hw, hh = X, Y, w / 2, w / 2
        else:
            u, v, hw, hh = d.cross(Z), Z, w / 2, h / 2
        ext0, ext1 = (max(w, h) if i > 0 else 0), (max(w, h) if i < len(P) - 2 else 0)
        A = a - d * ext0
        Ln = (b - a).Length + ext0 + ext1

        def pris(k):
            q = cq.Wire.makePolygon([A + u * (sx * (hw + k)) + v * (sy * (hh + k)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], close=True)
            return extrude(cq.Face.makeFromWires(q, []), d * Ln)
        s = pris(t).cut(pris(0))
        for j, (nb, end) in enumerate(((P[i - 1] if i > 0 else None, a), (P[i + 2] if i < len(P) - 2 else None, b))):
            if nb is None:
                continue
            other = (end - nb).normalized() if j == 0 else (nb - end).normalized()
            # keep the side of the mitre plane that holds this leg
            din, dout = (other, d) if j == 0 else (d, other)
            nrm = (din + dout).normalized()
            big = 4 * max(w, h)
            f = cq.Face.makePlane(2 * big, 2 * big, end, nrm)
            half = extrude(f, nrm * (big if j == 1 else -big))
            s = s.cut(half)
        out.append(s.Solids()[0])
    return out


def whru(pl):
    C, L, W = MW, MW["L"], MW["W"]
    xc, yc, zc = WH["x"], WH["y"], WH["z"]
    end, pitch, rowp, ro, ri, rfin = 150.0, C["pitch"], C["rowP"], C["dOut"] / 2, C["dIn"] / 2, C["finOd"] / 2
    x1 = xc - (C["rows"] - 1) * rowp / 2                               # first gas row, hot end (west)
    y0, y1 = yc - L / 2, yc + L / 2
    z0 = zc - W / 2
    mod = 600.0                                                        # half length of the coil module
    cw, ch = L + 2 * end, W + 2 * end
    # casing plates with stiffened end frames
    t = 6.4
    walls = [box(xc - mod, yc - cw / 2 - t, zc - ch / 2 - t, xc + mod, yc - cw / 2, zc + ch / 2 + t), box(xc - mod, yc + cw / 2, zc - ch / 2 - t, xc + mod, yc + cw / 2 + t, zc + ch / 2 + t),
             box(xc - mod, yc - cw / 2, zc - ch / 2 - t, xc + mod, yc + cw / 2, zc - ch / 2), box(xc - mod, yc - cw / 2, zc + ch / 2, xc + mod, yc + cw / 2, zc + ch / 2 + t)]
    south = walls[0]
    rows, tubes, fins, bends, stubs = C["rows"], [], [], [], []
    pos = lambda i, j: (x1 + j * rowp, z0 + (i + 0.5) * pitch + (pitch / 4 if j % 2 else -pitch / 4))
    tube_ = tube(ro, ri, (0, 0, 0), (0, L + 2 * end - 40, 0))
    fin_ = tube(rfin, ro + 0.05, (0, 0, 0), (0, L, 0))
    hx = {"hot": x1, "cold": x1 + (rows - 1) * rowp}
    yh = y0 - end - 60 - C["hdr"]["od"] / 2
    for i in range(C["nT"]):
        for j in range(rows):
            x, z = pos(i, j)
            tubes.append(tube_.moved(cq.Location(V(x, y0 - end + 20, z))))
            fins.append(fin_.moved(cq.Location(V(x, y0, z))))
        # return bends: far side joins rows 10-9, 8-7 ...; near side joins 9-8, 7-6 ...
        for j in range(rows - 1):
            (xa, za), (xb, zb) = pos(i, j), pos(i, j + 1)
            far = (rows - 1 - j) % 2 == 1
            ye = y1 + end - 20 if far else y0 - end + 20
            a, b = V(xa, ye, za), V(xb, ye, zb)
            d = Y if far else Y * -1
            bends.append(bend_pi(ro, ri, a, b, d))
        for k, j in (("hot", 0), ("cold", rows - 1)):
            x, z = pos(i, j)
            stubs.append(tube(ro, ri, (x, y0 - end + 20, z), (x, yh, z)))
            south = south.cut(cyl(ro + 3, 40, V(x, y0 - end - 20, z), Y))
    walls[0] = south.Solids()[0]
    sup = []
    ys = [y0 - 12, yc - 6, y1]
    for y in ys:
        holes = [(p[0] - xc, p[1] - zc) for i in range(C["nT"]) for j in range(rows) for p in [pos(i, j)]]
        outer = cq.Wire.makePolygon([V(xc - mod + 60, y, zc - ch / 2 + 2), V(xc + mod - 60, y, zc - ch / 2 + 2), V(xc + mod - 60, y, zc + ch / 2 - 2), V(xc - mod + 60, y, zc + ch / 2 - 2)], close=True)
        r = rfin + 0.4 if y == ys[1] else ro + 0.6
        f = cq.Face.makeFromWires(outer, [cq.Wire.makeCircle(r, V(xc + a, y, zc + b), Y) for a, b in holes])
        sup.append(extrude(f, Y * 12))
    if pl.internals:
        pl.add("WHRU finned tubes, 2 in. OD (270)", "WHRU", tubes, "tube", tag="WHRU")
        pl.add("WHRU fins, 0.75 in. high, shown as envelope", "WHRU", fins, "flange", tag="WHRU")
        pl.add("WHRU return bends", "WHRU", bends, "tube", tag="WHRU")
        pl.add("WHRU tube support plates", "WHRU", sup, "steel", tag="WHRU")
    pl.add("WHRU coil casing", "WHRU", walls, "duct", tag="WHRU")
    fr = []
    for x in (xc - mod, xc + mod - 10):
        ring = box(x, yc - cw / 2 - 90, zc - ch / 2 - 90, x + 10, yc + cw / 2 + 90, zc + ch / 2 + 90).cut(box(x - 5, yc - cw / 2 - t, zc - ch / 2 - t, x + 15, yc + cw / 2 + t, zc + ch / 2 + t)).Solids()[0]
        fr.append(ring)
    pl.add("WHRU casing frames", "WHRU", fr, "steel", tag="WHRU")
    # headers
    hdr, hz0, hz1 = C["hdr"], z0 - 60, z0 + W + 60
    for k, nm, col in (("hot", "outlet", "oil_s"), ("cold", "inlet", "oil_r")):
        x = hx[k]
        turn = lambda q: q.rotate(V(x, yh, 0), V(x, yh, 1), 45)          # seam away from the stubs
        body = turn(tube(hdr["od"] / 2, hdr["id"] / 2, (x, yh, hz0), (x, yh, hz1)))
        stub_len = 220.0
        ys_ = yh - hdr["od"] / 2 - stub_len
        st = tube(hdr["od"] / 2, hdr["id"] / 2, (x, yh, zc), (x, ys_ + FLANGE[150][12][3], zc)).rotate(V(x, 0, zc), V(x, 1, zc), 30).cut(turn(cyl(hdr["od"] / 2, 2000, V(x, yh, zc - 1000), Z))).Solids()[0]
        caps = [turn(cyl(hdr["od"] / 2, 20, V(x, yh, hz0 - 20), Z)), turn(cyl(hdr["od"] / 2, 20, V(x, yh, hz1), Z))]
        ss = [s.cut(cyl(hdr["od"] / 2, 4000, V(x, yh, zc - 2000), Z)).Solids()[0] for s in stubs if abs(s.Center().x - x) < 5]
        body = body.cut(cyl(hdr["id"] / 2, hdr["od"], V(x, yh, zc), Y * -1).rotate(V(x, 0, zc), V(x, 1, zc), 30))
        pl.add(f"WHRU {nm} header, NPS 12", "WHRU", fuse([body.Solids()[0], st] + caps) + [wn_flange(12, 150, V(x, ys_, zc), Y, hdr["id"] / 2)], col, tag="WHRU")
        pl.add(f"WHRU {nm} header stubs (27)", "WHRU", ss, "tube", tag="WHRU")
        pl.nozzles["WHRU-" + k] = (V(x, ys_, zc), Y * -1)
    # duct train
    dw = 2000.0
    xi, xd1, xd0 = xc - mod, xc - mod - 2600, xc - mod - 2600 - 2400                    # casing inlet, diverter box east and west faces
    pl.add("WHRU inlet transition", "DUCT", rect_ring_loft((xd1, yc, zc), dw, dw, (xi, yc, zc), cw, ch), "duct", tag="WHRU")
    dvw = 2400.0
    dv = box(xd0, yc - dvw / 2, zc - dvw / 2, xd1, yc + dvw / 2, zc + dvw / 2).cut(box(xd0 + 8, yc - dvw / 2 + 8, zc - dvw / 2 + 8, xd1 - 8, yc + dvw / 2 - 8, zc + dvw / 2 - 8))
    dv = dv.cut(box(xd0 - 5, yc - dw / 2, zc - dw / 2, xd0 + 20, yc + dw / 2, zc + dw / 2)).cut(box(xd1 - 20, yc - dw / 2, zc - dw / 2, xd1 + 5, yc + dw / 2, zc + dw / 2)).cut(cyl(950, 60, V((xd0 + xd1) / 2, yc, zc + dvw / 2 - 30), Z))
    shaft = cyl(45, dvw + 500, V(xd1 - 60, yc - dvw / 2 - 450, zc + dvw / 2 - 60), Y)
    pl.add("DM-01 diverter damper box", "DUCT", dv.cut(cyl(46, dvw + 500, V(xd1 - 60, yc - dvw / 2 - 450, zc + dvw / 2 - 60), Y)).Solids()[0], "duct", tag="DM-01")
    pl.add("DM-01 blade (open to the coil)", "DUCT", box((xd0 + xd1) / 2 - 1000, yc - 985, zc + dvw / 2 - 70, xd1 - 105, yc + 985, zc + dvw / 2 - 50), "steel", tag="DM-01")
    pl.add("DM-01 shaft and actuator", "DUCT", fuse([shaft, cbox((xd1 - 60, yc - dvw / 2 - 560, zc + dvw / 2 - 60), 320, 260, 420)]), "act", tag="DM-01")
    sb = (xd0 + xd1) / 2
    ztop = 20000.0
    pl.add("Bypass stack, 1.9 m", "DUCT", tube(956, 950, (sb, yc, zc + dvw / 2), (sb, yc, ztop)), "duct", tag="STACK-B")
    # outlet plenum and main stack
    xo, sx = xc + mod, xc + mod + 1700 + 900
    pl.add("WHRU outlet transition", "DUCT", rect_ring_loft((xo, yc, zc), cw, ch, (xo + 1700, yc, zc), 1750, 2200), "duct", tag="WHRU")
    pb = box(xo + 1700, yc - 900, zc - 1150, xo + 1700 + 1800, yc + 900, zc + 1150).cut(box(xo + 1708, yc - 892, zc - 1142, xo + 1700 + 1792, yc + 892, zc + 1142)).cut(box(xo + 1690, yc - 875, zc - 1100, xo + 1720, yc + 875, zc + 1100)).cut(cyl(800, 60, V(sx, yc, zc + 1120), Z))
    pl.add("Stack base", "DUCT", pb.Solids()[0], "duct", tag="STACK-M")
    pl.add("Main stack, 1.6 m", "DUCT", tube(806, 800, (sx, yc, zc + 1150), (sx, yc, ztop)), "duct", tag="STACK-M")
    rings = [tube(870, 806, (sx, yc, z), (sx, yc, z + 12)) for z in (8000, 11500, 15000, 18500)] + [tube(1020, 956, (sb, yc, z), (sb, yc, z + 12)) for z in (8000, 11500, 15000, 18500)]
    pl.add("Stack stiffening rings", "DUCT", rings, "steel", tag="STACK-M")
    # ducts from the two turbine exhausts
    bw, zt = 1400.0, zc
    xt = xd0 - 2500                                                       # where the sales branch joins
    pl.add("EX-101 duct, inlet compressor turbine to WHRU", "DUCT", duct_path([(TURB[0][1], TURB[0][2], 3000), (TURB[0][1], TURB[0][2], zt), (TURB[0][1], yc, zt), (xt - 1600, yc, zt)], bw, bw), "duct", tag="EX-101")
    pl.add("Duct enlargement", "DUCT", rect_ring_loft((xt - 1600, yc, zt), bw, bw, (xt - 900, yc, zt), dw, dw, 5.0), "duct", tag="EX-103")
    main = duct_path([(xt - 900, yc, zt), (xd0, yc, zt)], dw, dw)[0]
    main = main.cut(box(xt - bw / 2, yc - dw / 2 - 20, zt - bw / 2, xt + bw / 2, yc - dw / 2 + 20, zt + bw / 2)).Solids()[0]
    pl.add("EX-103 common duct, 2.0 m square", "DUCT", main, "duct", tag="EX-103")
    yb = 21500.0
    Bd = duct_path([(TURB[1][1], TURB[1][2], 3000), (TURB[1][1], TURB[1][2], zt), (TURB[1][1], yb, zt), (xt, yb, zt), (xt, yc - dw / 2 - 5, zt)], bw, bw)
    pl.add("EX-102 duct, sales compressor turbine to WHRU", "DUCT", Bd, "duct", tag="EX-102")
    # guillotine isolation damper on each branch
    for nm, c, along in (("DM-02A", (TURB[0][1], 24500.0, zt), Y), ("DM-02B", (-30500.0, yb, zt), X)):
        w2 = bw / 2 + 130
        if along is Y:
            fr_ = box(c[0] - w2, c[1] - 90, zt - w2, c[0] + w2, c[1] + 90, zt + w2 + 1500).cut(box(c[0] - bw / 2 - 5, c[1] - 95, zt - bw / 2 - 5, c[0] + bw / 2 + 5, c[1] + 95, zt + bw / 2 + 5))
        else:
            fr_ = box(c[0] - 90, c[1] - w2, zt - w2, c[0] + 90, c[1] + w2, zt + w2 + 1500).cut(box(c[0] - 95, c[1] - bw / 2 - 5, zt - bw / 2 - 5, c[0] + 95, c[1] + bw / 2 + 5, zt + bw / 2 + 5))
        pl.add(f"{nm} guillotine isolation damper", "DUCT", [fr_.Solids()[0], cbox((c[0], c[1], zt + w2 + 1500 + 150), 260, 260, 300)], "valve", tag=nm)
    # support steel, foundations, platform
    st, fd = [], []
    zb = zc - ch / 2 - 90
    for x in (xc - mod + 5, xc + mod - 5):
        for y in (yc - cw / 2 + 60, yc + cw / 2 - 60):
            st.append(wbeam((x, y, 330), (x, y, zb), 200, 200, up=X))
            st.append(box(x - 175, y - 175, 300, x + 175, y + 175, 330))
            fd.append(pier(x, y, 700, 700, 300))
    for y in (yc - cw / 2 + 60, yc + cw / 2 - 60):
        st.append(wbeam((xc - mod + 105, y, zb - 110), (xc + mod - 105, y, zb - 110), 200, 150))
    for x, bot in ((sb, zc - dvw / 2), (sx, zc - 1150)):
        for sx_, sy_ in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            dx, dy = (1000 if x == sb else 750), (1000 if x == sb else 750)
            st.append(wbeam((x + sx_ * dx, yc + sy_ * dy, 330), (x + sx_ * dx, yc + sy_ * dy, bot), 200, 200, up=X))
            st.append(box(x + sx_ * dx - 175, yc + sy_ * dy - 175, 300, x + sx_ * dx + 175, yc + sy_ * dy + 175, 330))
            fd.append(pier(x + sx_ * dx, yc + sy_ * dy, 700, 700, 300))
    # duct supports
    for x, y, along in ((TURB[0][1], 20500.0, Y), (TURB[0][1], 27000.0, Y), (-39500.0, yc, X), (xt - 300, yc, X), (TURB[1][1], 19200.0, Y), (-29000.0, yb, X), (xt, 25000.0, Y)):
        half = (dw if y == yc and x > xt - 1000 else bw) / 2
        s_ = along.cross(Z)
        for k in (-1, 1):
            q = V(x, y, 0) + s_ * (k * (half - 100))
            st.append(wbeam((q.x, q.y, 330), (q.x, q.y, zt - half - 5 - 200), 150, 150, up=X))
            fd.append(pier(q.x, q.y, 600, 600, 330))
        a, b = V(x, y, zt - half - 5 - 100) - s_ * (half + 150), V(x, y, zt - half - 5 - 100) + s_ * (half + 150)
        st.append(wbeam(a.toTuple(), b.toTuple(), 200, 150))
    pl.add("WHRU and duct support steel", "STEEL", st, "steel")
    pl.add("WHRU and duct foundations", "CONCRETE", fd, "concrete")
    zp = 3000.0
    px0, px1, py0, py1 = xc - 1500, xc + 1500, yc - cw / 2 - 2900, yc - cw / 2 - 1500
    pl.add("WHRU valve platform", "STEEL", [box(px0, py0, zp - 40, px1, py1, zp)], "grating")
    pl.add("WHRU platform steel", "STEEL", [wbeam((x, y, 0), (x, y, zp - 40), 150, 150, up=X) for x in (px0 + 80, px1 - 80) for y in (py0 + 80, py1 - 80)], "steel")
    pl.add("WHRU platform handrail and ladder", "STEEL", fuse(handrail([(px0, py1), (px0, py0), (px1 - 800, py0)], zp) + handrail([(px1, py0), (px1, py1)], zp) + ladder(px1 - 400, py0 - 80, 0, zp + 1100, (0, 1, 0))), "rail")
    pl.info["whru"] = dict(xi=xi, xo=xo, xd0=xd0, xd1=xd1, sb=sb, sx=sx, cw=cw, ch=ch, ztop=ztop, xt=xt, yb=yb, dw=dw, bw=bw, dvw=dvw, hx=hx, yh=yh, mod=mod, end=end)
    return pl


def bend_pi(ro, ri, a, b, d):
    """180-degree return bend from a to b, bulging along d."""
    c = (a + b) * 0.5
    ax = (b - a).normalized().cross(d).normalized()
    f = ring_face(a, d, ro, ri)
    s = cq.Solid(BRepPrimAPI_MakeRevol(f.wrapped, gp_Ax1(gp_Pnt(c.x, c.y, c.z), gp_Dir(ax.x, ax.y, ax.z)), PI).Shape())
    if (s.Center() - c).dot(d) < 0:
        s = cq.Solid(BRepPrimAPI_MakeRevol(f.wrapped, gp_Ax1(gp_Pnt(c.x, c.y, c.z), gp_Dir(-ax.x, -ax.y, -ax.z)), PI).Shape())
    return s


# ------------------------------------------------------------------ exchangers
_EX = {}


def exchanger(pl, M, at, name, group, base_el):
    if (M["tag"], pl.internals) not in _EX:                             # both E-01 shells use the same parts
        ex = Exchanger(M).external()
        ex.internals() if pl.internals else ex.sheet_only()
        ex.stud_solids = [cyl(r, L, p, X) for p, L, r in ex.studs]
        _EX[M["tag"], pl.internals] = ex
    ex = _EX[M["tag"], pl.internals]
    mv = cq.Location(V(at["x"], at["y"], at["z"]))
    for n, s, c in ex.parts:
        pl.add(f"{name} {n[0].lower() + n[1:]}", group, s.moved(mv), c, tag=name)
    pl.add(f"{name} body flange studs", group, [s.moved(mv) for s in ex.stud_solids], "valve", tag=name)
    if pl.internals:
        pl.add(f"{name} tubes, 3/4 in. OD ({len(ex.tube_pts)})", group, [ex.tube.moved(cq.Location(V(at["x"], at["y"] + p[0], at["z"] + p[1]))) for p in ex.tube_pts], "tube", tag=name)
        bs = [s.moved(cq.Location(V(at["x"] + x, at["y"], at["z"]))) for s, xs in ex.baffles for x in xs]
        pl.add(f"{name} {'support plates' if M['cut'] == 'vertical' else 'baffles'} ({len(bs)})", group, bs, "oil_r", tag=name)
    for t, (p, d, nps, cls) in ex.noz.items():
        pl.nozzles[f"{name}-{t}"] = (V(at["x"], at["y"], at["z"]) + p, d, nps, cls)
    sd = M["saddle"]
    top = at["z"] - sd["h"]
    pl.add(f"{name} foundations", "CONCRETE", [pier(at["x"] + x, at["y"], 600, sd["len"] + 250, top) for x in (sd["a"], sd["b"])], "concrete")
    return ex


# ------------------------------------------------------------------ pumps and tank
def pump(pl, name, yp):
    x, z = PUMP_X, SH_Z
    it = [(cyl(FLANGE[150][10][0] / 2, FLANGE[150][10][1], V(x, yp, z), X * -1), "valve"), (cyl(145, 190, V(x - 30, yp, z), X * -1), "motor"), (cyl(330, 230, V(x - 215, yp, z), X * -1), "motor"), (cyl(255, 60, V(x - 445, yp, z), X * -1), "motor"),
          (cone(255, 130, 170, V(x - 505, yp, z), X * -1), "motor"), (cyl(130, 330, V(x - 675, yp, z), X * -1), "motor"), (cyl(38, 120, V(x - 1005, yp, z), X * -1), "valve"), (cyl(150, 260, V(x - 1125, yp, z), X * -1), "act"), (cyl(45, 60, V(x - 1385, yp, z), X * -1), "valve"),
          (cyl(275, 780, V(x - 1445, yp, z), X * -1), "motor"), (cyl(262, 130, V(x - 2225, yp, z), X * -1), "valve"), (cbox((x - 1830, yp + 330, z + 60), 260, 170, 230), "motor")]
    dz = 520.0
    xd = x - 330
    it += [(cyl(118, dz - FLANGE[150][8][1] - 250, V(xd, yp, z + 250), Z), "motor"), (cyl(FLANGE[150][8][0] / 2, FLANGE[150][8][1], V(xd, yp, z + dz - FLANGE[150][8][1]), Z), "valve")]
    base = [box(x - 2420, yp - 380, 300, x - 60, yp + 380, 300 + 130), box(x - 480, yp - 210, 430, x - 180, yp - 90, z - 250), box(x - 480, yp + 90, 430, x - 180, yp + 210, z - 250)]
    base += [box(x - 2150, yp + s * 235 - 45, 430, x - 1500, yp + s * 235 + 45, z - 215) for s in (-1, 1)]
    it = fuse_colours(it)
    pl.multi(f"{name} pump and motor", "PUMPS", it, tag=name)
    solid = fuse(base)
    for q, _ in it:
        solid = [x for b in solid for x in (b.cut(q).Solids() if boxes_touch(b, q) else [b])]
    pl.add(f"{name} baseplate", "PUMPS", solid, "steel", tag=name)
    pl.add(f"{name} foundation", "CONCRETE", pier(x - 1240, yp, 2660, 1060, 300), "concrete")
    pl.nozzles[name + "-S"] = (V(x, yp, z), X, 10, 150)
    pl.nozzles[name + "-D"] = (V(xd, yp, z + dz), Z, 8, 150)


def tank(pl, D):
    """TK-01 expansion tank: horizontal vessel on saddles on an elevated frame."""
    x, y, z = TK["x"], TK["y"], TK["z"]
    R, t, LT = D["ID"] / 2, D["t"], D["TT"]
    xa, xb = x - LT / 2, x + LT / 2
    sh = tube(R + t, R, (xa, y, z), (xb, y, z))
    h1, dep = head(R, t, V(xa, y, z), X * -1)
    h2, _ = head(R, t, V(xb, y, z), X)
    N = {"N1": (x, -1, 4, "Expansion line"), "N2": (xa + 700, 1, 2, "Nitrogen and vent"), "N3": (xa + 1300, 1, 3, "Relief valve"), "N4": (xa + 1900, 1, 2, "Fill")}
    out = []
    for tag, (nx, s, nps, _) in N.items():
        od, w = PIPE[nps][0], PIPE[nps][1]
        d = V(0, 0, s)
        face = R + t + 200
        sh = sh.cut(cyl(od / 2, R + t + 50, V(nx, y, z), d)).Solids()[0]
        out.append(tube(od / 2, od / 2 - w, V(nx, y, z + s * R * 0.8), V(nx, y, z + s * (face - FLANGE[150][nps][3]))).cut(cyl(R, 1000, V(nx - 500, y, z), X)).Solids()[0])
        out.append(wn_flange(nps, 150, V(nx, y, z + s * face), d * -1, od / 2 - w))
        pl.nozzles["TK-01-" + tag] = (V(nx, y, z + s * face), d, nps, 150)
    # level bridle on the north side and a manway on the west head
    for nz in (z - R * 0.62, z + R * 0.62):
        yo = math.sqrt((R + t) ** 2 - (R * 0.62) ** 2)
        out.append(tube(30.15, 26.24, V(xa + 500, y + yo - 12, nz), V(xa + 500, y + R + t + 260, nz)).cut(cyl(R + t, 200, V(xa + 400, y, z), X)).Solids()[0])
    out.append(tube(30.15, 26.24, V(xa + 500, y + R + t + 290, z - R * 0.62 - 120), V(xa + 500, y + R + t + 290, z + R * 0.62 + 120)))
    pl.add("TK-01 shell and heads", "TANK", [sh, h1, h2], "vessel", tag="TK-01")
    pl.add("TK-01 nozzles and level bridle", "TANK", out, "flange", tag="TK-01")
    mw = [tube(254, 244.5, V(xb + dep - 90, y, z), V(xb + dep + 160, y, z)), cyl(349, 43, V(xb + dep + 160, y, z), X), cyl(349, 43, V(xb + dep + 206, y, z), X)]
    mw[0] = mw[0].cut(head_solid(R, t, V(xb, y, z), X)).Solids()[0]
    pl.add("TK-01 manway, 20 in.", "TANK", mw, "flange", tag="TK-01")
    # saddles and frame
    zf = z - R - t - 350                                                                  # top of steel
    sad = []
    for sx in (xa + LT * 0.2, xb - LT * 0.2):
        web = box(sx - 7, y - R * 0.86, zf + 14, sx + 7, y + R * 0.86, z - R * 0.35).cut(cyl(R + t, 200, V(sx - 100, y, z), X)).Solids()[0]
        sad += [web, box(sx - 110, y - R * 0.88, zf, sx + 110, y + R * 0.88, zf + 14)]
    pl.add("TK-01 saddles", "TANK", sad, "steel", tag="TK-01")
    fx, fy = LT * 0.3, 1150.0
    st = [wbeam((x + a * fx, y + b * fy, 330), (x + a * fx, y + b * fy, zf - 200), 200, 200, up=X) for a in (-1, 1) for b in (-1, 1)]
    st += [box(x + a * fx - 175, y + b * fy - 175, 300, x + a * fx + 175, y + b * fy + 175, 330) for a in (-1, 1) for b in (-1, 1)]
    st += [wbeam((x + a * fx, y - fy - 100, zf - 100), (x + a * fx, y + fy + 100, zf - 100), 200, 200) for a in (-1, 1)]
    zp = zf - 200 - 1500
    st += [wbeam((x - fx + 102, y + b * fy, zp - 90), (x + fx - 102, y + b * fy, zp - 90), 150, 150) for b in (-1, 1)]
    st += [wbeam((x + a * fx, y - fy + 102, zp - 90), (x + a * fx, y + fy - 102, zp - 90), 150, 150) for a in (-1, 1)]
    for b in (-1, 1):                                                                       # X-bracing below the platform
        for a in (-1, 1):
            p, q = V(x - a * fx, y + b * (fy + 125), 500), V(x + a * fx, y + b * (fy + 125) + a * 14, zp - 300)
            p = V(p.x, p.y + a * 14, p.z)
            st.append(cyl(13, (q - p).Length, p, (q - p).normalized()))
    pl.add("TK-01 support frame", "STEEL", st, "steel")
    w = 900.0                                                                               # platform on the south side, for the level gauge and valves
    g = box(x - fx - 100, y + fy + 160, zp - 40, x + fx + 100, y + fy + 160 + w, zp)
    br = [wbeam((x + a * fx, y + fy + 102, zp - 90 - 25), (x + a * fx, y + fy + 160 + w, zp - 90 - 25), 150, 150) for a in (-1, 1)]
    pl.add("TK-01 platform", "STEEL", [g], "grating")
    pl.add("TK-01 platform brackets", "STEEL", br, "steel")
    yo = y + fy + 160 + w
    pl.add("TK-01 handrail and ladder", "STEEL", fuse(handrail([(x - fx - 60, y + fy + 200), (x - fx - 60, yo - 40), (x + fx - 740, yo - 40)], zp) + handrail([(x + fx + 60, yo - 40), (x + fx + 60, y + fy + 200)], zp) + ladder(x + fx - 340, yo + 75, 0, zp + 1100, (0, -1, 0))), "rail")
    pl.add("TK-01 foundations", "CONCRETE", [pier(x + a * fx, y + b * fy, 900, 900, 300) for a in (-1, 1) for b in (-1, 1)], "concrete")
    pl.info["tank"] = dict(D, x=x, y=y, z=z, zf=zf, zp=zp, fx=fx, fy=fy, dep=dep, N=N)


def head_solid(R, t, p, axis):
    """Ball that matches the crown of the dished head, outside radius, for trimming what is welded to it."""
    rk, rc, a, depth = head_pts(R)
    return cq.Solid.makeSphere(rc + t, p + axis * (depth - rc), axis, -90, 90, 360)


def piping(pl):
    n = pl.nozzles
    H, C = n["WHRU-hot"][0], n["WHRU-cold"][0]
    xs, xr = H.x, C.x
    yN = 25700.0                                                       # risers next to the WHRU platform
    yS, yRet = -17000.0, -13400.0
    xT = E1A["x"] + (-M1["chL"] + (M1["chL"] - M1["fT"]["t"]) / 2)              # channel nozzles
    ins = INS_OIL
    x3 = -16600.0                                                      # three-way valve
    a, b = n["E-01A-T1"][0], n["E-01B-T1"][0]
    g10 = GATE[150][10]
    legA = EL_SUP - a.z
    pl.line(Line("HO-102", "Hot-oil supply to E-01A and E-01B", 10, "STD", 150, [a, (xT, a.y, EL_SUP), (xT, b.y, EL_SUP), b], "oil_s", ("F", "F"),
                 [(0, g10 / 2, "gate", {"stem": (-1, 0, 0), "bolted_start": True, "at_nozzle": True}), (2, legA - g10 / 2, "gate", {"stem": (-1, 0, 0), "bolted_end": True})], ins, "HO-101", "E-01A/B"), "PIPING-OIL")
    g12, r12 = GATE[150][12], REDUCER[12]
    v8 = GLOBE[150][8] + 2 * FLANGE[150][8][3]                          # TV-102 is NPS 8 between 12 x 8 reducers
    a3 = x3 - xs
    pl.line(Line("HO-101", "Hot-oil supply, WHRU to E-01", 12, "STD", 150, [H, (xs, yN, H.z), (xs, yN, EL_RACK), (xs, yS, EL_RACK), (xs, yS, EL_SUP), (xT, yS, EL_SUP)], "oil_s", ("F", ("T", pl.lines["HO-102"])),
                 [(0, g12 / 2, "gate", {"stem": (-1, 0, 0), "bolted_start": True, "at_nozzle": True}), (4, a3 - v8 / 2 - r12, "reducer", {"to": 8}), (4, a3, "3way", {"port": (0, 0, -1), "stem": (0, 0, 1)}), (4, a3 + v8 / 2, "reducer", {"to": 12})], ins, "WHRU", "E-01A/B"), "PIPING-OIL")
    # return
    a2, b2 = n["E-01A-T2"][0], n["E-01B-T2"][0]
    zR = SH_Z
    pl.line(Line("HO-103", "Hot-oil return from E-01A and E-01B", 10, "STD", 150, [a2, (xT, a2.y, zR), (xT, b2.y, zR), b2], "oil_r", ("F", "F"),
                 [(1, 930, "gate", {"stem": (-1, 0, 0)}), (1, abs(a2.y - b2.y) - 930, "gate", {"stem": (-1, 0, 0)})], ins, "E-01A/B", "HO-104"), "PIPING-OIL")
    xsh = -17800.0                                                     # suction header
    for tag, yp in (("A", PA_Y), ("B", PB_Y)):
        sgn = 1 if tag == "A" else -1
        f = n[f"P-01{tag}-S"][0]
        Lx = xsh - f.x
        g12, wn12, wn10 = GATE[150][12], FLANGE[150][12][3], FLANGE[150][10][3]
        st_len = 4.4 * PIPE[12][0] / 2 + 2 * FLANGE[150][12][1]
        d0 = lr(12) + wn12 + g12 / 2 + 5
        d1 = d0 + g12 / 2 + st_len / 2
        d2 = d1 + st_len / 2 + wn12
        # header half, from the return line to this pump
        pl.line(Line(f"HO-105{tag}", f"Suction to P-01{tag}", 12, "STD", 150, [(xsh, yS, zR), (xsh, yp, zR), (f.x, yp, zR)], "oil_r", ("", "F"),
                     [(1, d0, "gate", {"stem": (0, 0, 1), "bolted_end": True}), (1, d1, "strainer", {"bolted_start": True}), (1, max(d2 + 20, Lx - wn10 - REDUCER[12] - 40), "reducer", {"to": 10})], ins, "HO-104", f"P-01{tag}"), "PIPING-OIL")
    m = pl.line(Line("HO-104", "Hot-oil return to pump suction", 12, "STD", 150, [(xT, yS, zR), (xsh, yS, zR)], "oil_r", (("T", pl.lines["HO-103"]), ("T", pl.lines["HO-105A"])), [], ins, "HO-103", "P-01A/B"), "PIPING-OIL")
    # discharge
    da, db = n["P-01A-D"][0], n["P-01B-D"][0]
    wn8, wn12 = FLANGE[150][8][3], FLANGE[150][12][3]
    ck, gt = CHECK[150][12], GATE[150][12]
    # pump B feeds the header; pump A joins it
    zD = EL_DIS
    for tag, f in (("A", da), ("B", db)):
        ex, _ = reducer(8, 12, "STD", V(f.x, f.y, f.z + wn8), Z)
        pl.add(f"HO-106{tag} NPS 8 flange and 8 x 12 reducer", "PIPING-OIL", [wn_flange(8, 150, f, Z, PIPE[8][0] / 2 - PIPE[8][1]), ex], "oil_r", tag="HO-106")
    top = V(db.x, db.y, db.z + wn8 + 203)
    topA = V(da.x, da.y, da.z + wn8 + 203)
    pl.line(Line("HO-106", "Pump discharge to WHRU", 12, "STD", 150, [top, (db.x, db.y, zD), (db.x, yRet, zD), (xr, yRet, zD), (xr, yRet, EL_RACK), (xr, yN, EL_RACK), (xr, yN, C.z), C], "oil_r", ("", "F"),
                 [(0, wn12 + ck / 2, "check", {"stem": (-1, 0, 0), "bolted_end": True}), (0, wn12 + ck + gt / 2, "gate", {"stem": (-1, 0, 0), "bolted_start": True}), (4, 14000, "orifice", {}), (6, yN * -1 + C.y - g12 / 2, "gate", {"stem": (1, 0, 0), "bolted_end": True})], ins, "P-01A/B", "WHRU"), "PIPING-OIL")
    pl.line(Line("HO-107", "P-01A discharge to header", 12, "STD", 150, [topA, (da.x, da.y, zD)], "oil_r", ("", ("T", pl.lines["HO-106"])),
                 [(0, wn12 + ck / 2, "check", {"stem": (-1, 0, 0), "bolted_end": True}), (0, wn12 + ck + gt / 2, "gate", {"stem": (-1, 0, 0), "bolted_start": True})], ins, "P-01A", "HO-106"), "PIPING-OIL")
    # reboiler bypass from the three-way valve to the return
    p3 = pl.lines["HO-101"].ports["3way"]
    pl.line(Line("HO-108", "E-01 bypass, TV-102 to return", 8, "STD", 150, [p3, (p3.x, yS, zR)], "oil_s", ("F", ("T", m)), [(0, 1500, "globe", {"stem": (0, 1, 0)})], ins, "TV-102", "HO-104"), "PIPING-OIL")
    # expansion line, tank to pump suction
    t = n["TK-01-N1"][0]
    xE = -17150.0                                                      # ties in on top of the return header, just ahead of the pumps
    pl.line(Line("HO-109", "Expansion line, TK-01 to pump suction", 4, "STD", 150, [t, (t.x, t.y, 2500), (xE, t.y, 2500), (xE, yS, 2500), (xE, yS, zR)], "oil_r", ("F", ("T", m)),
                 [(0, t.z - 3750, "gate", {"stem": (1, 0, 0)})], 0, "TK-01", "HO-104"), "PIPING-OIL")      # left bare, so the tank stays cool
    # amine side of E-01
    ma, mb = n["E-01A-S1"][0], n["E-01B-S1"][0]
    zA = 700.0
    pl.line(Line("AM-102", "Amine liquid to E-01A and E-01B", 4, "STD", 150, [ma, (ma.x, ma.y, zA), (ma.x, mb.y, zA), mb], "amine", ("F", "F"), [], INS_AM, "AM-101", "E-01A/B"), "PIPING-AMINE")
    rg = REGEN
    xsk = rg["x"] - rg["r"] - 25
    pl.line(Line("AM-101", "Amine liquid, regenerator to E-01", 6, "STD", 150, [(xsk, rg["y"] - 400, 1300), (xsk - 900, rg["y"] - 400, 1300), (xsk - 900, yS, 1300), (xsk - 900, yS, zA), (ma.x, yS, zA)], "amine", ("", ("T", pl.lines["AM-102"])),
                 [], INS_AM, "Regenerator (TP-01)", "E-01A/B"), "PIPING-AMINE")
    zV = 3500.0
    col = Column(rg["x"], rg["y"], rg["r"], rg["skirt"], rg["skirt"] + rg["h"])
    for tag, tgt in (("A", "W"), ("B", "S")):
        s2, s3 = n[f"E-01{tag}-S2"][0], n[f"E-01{tag}-S3"][0]
        yv = s2.y
        if tgt == "W":
            pts = [(s2.x - 450, yv, zV), (-4700, yv, zV), (-4700, rg["y"], zV), (-4700, rg["y"], 4700), (rg["x"], rg["y"], 4700)]
        else:
            pts = [(s2.x - 450, yv, zV), (rg["x"], yv, zV), (rg["x"], yv, 4700), (rg["x"], rg["y"], 4700)]
        no = "AM-103" if tag == "A" else "AM-104"
        ln = pl.line(Line(no, f"Vapour and liquid, E-01{tag} to regenerator", 12, "STD", 150, pts, "amine", ("", ("T", col)), [], INS_AM, f"E-01{tag}", "Regenerator (TP-0%d)" % (2 if tag == "A" else 3)), "PIPING-AMINE")
        pl.add(f"{no} end cap", "PIPING-AMINE", cyl(PIPE[12][0] / 2, 12, V(s2.x - 462, yv, zV), X), "amine", tag=no)
        for k, q in (("a", s2), ("b", s3)):
            pl.line(Line(f"{no}{k}", f"E-01{tag} outlet {'S2' if k == 'a' else 'S3'}", 8, "STD", 150, [q, (q.x, q.y, zV)], "amine", ("F", ("T", ln)), [], INS_AM, f"E-01{tag}", no), "PIPING-AMINE")
    # inlet gas preheater
    s1, s2, t1, t2 = (n["E-03-" + k][0] for k in ("S1", "S2", "T1", "T2"))
    zg1, zg2 = 5000.0, 4100.0
    pl.line(Line("NG-101", "Raw gas, inlet separator to E-03", 14, "80", 600, [(-54500, 13000, 3400), (-54500, 13000, zg1), (-54500, 10000, zg1), (s1.x, 10000, zg1), (s1.x, s1.y, zg1), s1], "gas", ("", "F"), [], INS_GAS, "Inlet separator (TP-04)", "E-03 shell"), "PIPING-GAS")
    pl.line(Line("NG-102", "Raw gas, E-03 to inlet gas heater", 14, "80", 600, [s2, (s2.x, s2.y, zg2), (s2.x, 10800, zg2), (-50400, 10800, zg2), (-50400, 15000, zg2), (-48850, 15000, zg2)], "gas", ("F", ""), [], INS_GAS, "E-03 shell", "Inlet gas heater (TP-05)"), "PIPING-GAS")
    zh1, zh2 = 6500.0, 5600.0
    yh1, yh2 = 6600.0, 5600.0
    hh = pl.line(Line("NG-103", "Compressor discharge to E-03", 12, "80", 600, [(-31500, 11800, 3200), (-31500, 11800, zh1), (-31500, yh1, zh1), (t1.x, yh1, zh1), (t1.x, t1.y, zh1), t1], "gas", ("", "F"), [(4, 1900, "gate", {"stem": (-1, 0, 0)})], INS_GAS, "Inlet compressor (TP-06)", "E-03 tubes"), "PIPING-GAS")
    ho = pl.line(Line("NG-104", "Gas from E-03 to AC-01", 12, "80", 600, [t2, (t2.x, t2.y, 630), (t2.x - 1500, t2.y, 630), (t2.x - 1500, yh2, 630), (t2.x - 1500, yh2, zh2), (-29700, yh2, zh2), (-29700, yh2, 7000)], "gas", ("F", ""), [(2, 1500, "gate", {"stem": (0, 0, 1)})], INS_GAS, "E-03 tubes", "AC-01 (TP-07)"), "PIPING-GAS")
    xb = -44500.0
    pl.line(Line("NG-105", "E-03 bypass, TV-103", 6, "80", 600, [(xb, yh1, zh1), (xb, 8300, zh1), (xb, 8300, 1800), (xb + 2600, 8300, 1800), (xb + 2600, yh2, 1800), (xb + 2600, yh2, zh2)], "gas", (("T", hh), ("T", ho)),
                 [(2, 1300, "control", {"stem": (0, 0, 1)})], INS_GAS, "NG-103", "NG-104"), "PIPING-GAS")
    pl.info["pipe"] = dict(xs=xs, xr=xr, yN=yN, yS=yS, yRet=yRet, xT=xT, xsh=xsh, x3=x3, xE=xE, xPump=da.x, elRack=EL_RACK, elSup=EL_SUP, elDis=EL_DIS)
    pl.info["e01z"] = E1A["z"]
    pl.info["anchor"] = ANCHOR_Y


def supports(pl):
    p = pl.info["pipe"]
    st, fd, sh = [], [], []
    xs, xr = p["xs"], p["xr"]
    xm, arm = (xs + xr) / 2, 1500.0
    zt = EL_RACK - PIPE[12][0] / 2 - 100                                                    # top of cross arm, 100 mm shoes
    ys = [23000.0, 18800.0, 11800.0, 6800.0, -7000.0, -11800.0]
    for y in ys:
        st += [wbeam((xm, y, 330), (xm, y, zt - 200), 250, 250, 14, 9, up=X), wbeam((xm - arm / 2, y, zt - 100), (xm + arm / 2, y, zt - 100), 200, 200), box(xm - 200, y - 200, 300, xm + 200, y + 200, 330)]
        fd.append(pier(xm, y, 1300, 1300, 300, 900))
    yy = sorted(ys + [4000.0, -4000.0])
    pl.info["spans"] = [b - a for a, b in zip(yy, yy[1:])]
    for y in (4000.0, -4000.0):                                                               # inside the rack the lines sit on a beam between two bents
        st.append(wbeam((-28000 + 180, y, zt - 100), (-22000 - 180, y, zt - 100), 200, 200))
    for y in ys + [4000.0, -4000.0]:
        for x in (xs, xr):
            sh.append(box(x - 60, y - 110, zt, x + 60, y + 110, EL_RACK - PIPE[12][0] / 2 + 6).cut(cyl(PIPE[12][0] / 2, 400, V(x, y - 200, EL_RACK), Y)).Solids()[0])
    # supply main east of the drop, distribution headers, discharge header
    yS = p["yS"]
    for x in (-24500.0, -19300.0, -13900.0):
        zz = EL_SUP - PIPE[12][0] / 2 - 100
        st += [wbeam((x, yS + 420, 330), (x, yS + 420, zz), 200, 200, up=X), wbeam((x, yS + 420 - 102, zz - 100), (x, yS - 260, zz - 100), 200, 150), box(x - 175, yS + 245, 300, x + 175, yS + 595, 330)]
        fd.append(pier(x, yS + 420, 900, 900, 300))
        sh.append(box(x - 110, yS - 60, zz, x + 110, yS + 60, EL_SUP - PIPE[12][0] / 2 + 6).cut(cyl(PIPE[12][0] / 2, 400, V(x - 200, yS, EL_SUP), X)).Solids()[0])
    zz = EL_DIS - PIPE[12][0] / 2 - 100
    for x in (-24800.0, -22100.0):
        y = p["yRet"]
        st += [wbeam((x, y, 330), (x, y, zz), 200, 200, up=X), box(x - 175, y - 175, 300, x + 175, y + 175, 330)]
        fd.append(pier(x, y, 900, 900, 300))
        sh.append(box(x - 110, y - 60, zz, x + 110, y + 60, EL_DIS - PIPE[12][0] / 2 + 6).cut(cyl(PIPE[12][0] / 2, 400, V(x - 200, y, EL_DIS), X)).Solids()[0])
    # low supports under the return main
    for x in (-13100.0, -15300.0):
        zl = SH_Z - PIPE[12][0] / 2 - 100
        fd.append(pier(x, yS, 500, 700, zl))
        sh.append(box(x - 110, yS - 60, zl, x + 110, yS + 60, SH_Z - PIPE[12][0] / 2 + 6).cut(cyl(PIPE[12][0] / 2, 400, V(x - 200, yS, SH_Z), X)).Solids()[0])
    # E-03 lines on T-posts next to the rack
    for x in (-50000.0, -44500.0 - 1200, -39000.0, -33500.0):
        zz = 5600.0 - PIPE[12][0] / 2 - 100
        zy = 6500.0 - PIPE[12][0] / 2 - 100
        st += [wbeam((x, 6100.0, 330), (x, 6100.0, zy - 200), 250, 250, 14, 9, up=X), wbeam((x, 6100.0 - 126, zz - 100), (x, 5250.0, zz - 100), 200, 150), wbeam((x, 5850.0, zy - 100), (x, 6950.0, zy - 100), 200, 150), box(x - 200, 5900, 300, x + 200, 6300, 330)]
        fd.append(pier(x, 6100.0, 1100, 1100, 300, 900))
        for y, z in ((5600.0, 5600.0), (6600.0, 6500.0)):
            sh.append(box(x - 110, y - 60, z - PIPE[12][0] / 2 - 100, x + 110, y + 60, z - PIPE[12][0] / 2 + 6).cut(cyl(PIPE[12][0] / 2, 400, V(x - 200, y, z), X)).Solids()[0])
    # one post under the cold gas lines at E-03
    x, r14 = -51300.0, PIPE[14][0] / 2
    za, zb = 5000.0 - r14 - 100, 4100.0 - r14 - 100
    st += [wbeam((x, 10400.0, 330), (x, 10400.0, za - 200), 200, 200, up=X), wbeam((x, 9700.0, za - 100), (x, 10650.0, za - 100), 200, 150), wbeam((x, 10400.0 + 102, zb - 100), (x, 11150.0, zb - 100), 200, 150), box(x - 175, 10225, 300, x + 175, 10575, 330)]
    fd.append(pier(x, 10400.0, 900, 900, 300))
    for y, z in ((10000.0, 5000.0), (10800.0, 4100.0)):
        sh.append(box(x - 110, y - 60, z - r14 - 100, x + 110, y + 60, z - r14 + 6).cut(cyl(r14, 400, V(x - 200, y, z), X)).Solids()[0])
    pl.add("Pipe support steel", "STEEL", st, "steel")
    pl.add("Pipe shoes", "STEEL", sh, "steel")
    pl.add("Pipe support foundations", "CONCRETE", fd, "concrete")


# ------------------------------------------------------------------ existing plant, for reference
def existing(pl):
    G = "EXISTING"
    r = RACK
    st = []
    xs = [r["x0"] + i * r["step"] for i in range(int((r["x1"] - r["x0"]) / r["step"]) + 1)]
    for x in xs:
        st += [wbeam((x, s * r["y"], 0), (x, s * r["y"], r["top"]), 350, 350, 17, 11, up=X) for s in (-1, 1)]
        st += [wbeam((x, -r["y"] + 176, z), (x, r["y"] - 176, z), 300, 200, 14, 8) for z in r["lv"] + [r["top"] - 150]]
    for s in (-1, 1):
        st += [wbeam((a + 176, s * r["y"], z), (b - 176, s * r["y"], z), 300, 200, 14, 8) for a, b in zip(xs, xs[1:]) for z in r["lv"] + [r["top"] - 150]]
    pl.add("Existing pipe rack", G, st, "exist", False)
    for nm, x in (("Inlet compressor (existing)", -36000.0), ("Sales compressor (existing)", -18000.0)):
        y = 16000.0
        pl.add(nm, G, [box(x - 6500, y - 2500, 0, x + 6500, y + 2500, 500), box(x - 5700, y - 2000, 500, x + 900, y + 2000, 4300), box(x + 1500, y - 1700, 500, x + 5700, y + 1700, 3500), box(x - 5700, y - 2300, 4900, x - 2700, y + 2300, 7500), box(x - 4900, y - 700, 4300, x - 3500, y + 700, 4900)], "exist", False)
    for nm, x, y in (("Turbine exhaust, inlet compressor (existing)", *TURB[0][1:]), ("Turbine exhaust, sales compressor (existing)", *TURB[1][1:])):
        pl.add(nm, G, [box(x - 705, y - 705, 0, x + 705, y + 705, 3000)], "exist", False)
    def col(nm, x, y, R, h, sk):
        o, dep = head(R - 20, 20, V(x, y, sk + h), Z)
        pl.add(nm, G, [tube(R + 20, R, (x, y, 0), (x, y, sk)), tube(R, R - 20, (x, y, sk), (x, y, sk + h)), o], "exist", False)
    g = REGEN
    col("Amine regenerator (existing)", g["x"], g["y"], g["r"], g["h"], g["skirt"])
    col("Amine contactor (existing)", -2000.0, 12000.0, 1250.0, 20000.0, 2500.0)
    def drum(nm, x0, x1, y, R, z):
        a, _ = head(R - 16, 16, V(x0, y, z), X * -1)
        b, _ = head(R - 16, 16, V(x1, y, z), X)
        L = x1 - x0
        sd = [box(x0 + L * f - 150, y - R * 0.8, 0, x0 + L * f + 150, y + R * 0.8, z - R * 0.6).cut(cyl(R, 400, V(x0 + L * f - 200, y, z), X)).Solids()[0] for f in (0.2, 0.8)]
        pl.add(nm, G, [tube(R, R - 16, (x0, y, z), (x1, y, z)), a, b] + sd, "exist", False)
    drum("Inlet separator (existing)", -62500.0, -53500.0, 13000.0, 1300.0, 2100.0)
    drum("Existing amine reboiler, fired hot oil (standby)", 600.0, 7000.0, -13000.0, 900.0, 1800.0)
    pl.add("Inlet gas heater, fired (existing, standby)", G, [cyl(1800, 6000, V(-47000, 15000, 2200), Z), box(-48400, 13600, 8200, -45600, 16400, 10400), cyl(550, 6000, V(-47000, 15000, 10400), Z)] + [box(-47000 + a * 1300 - 150, 15000 + b * 1300 - 150, 0, -47000 + a * 1300 + 150, 15000 + b * 1300 + 150, 2200) for a in (-1, 1) for b in (-1, 1)], "exist", False)
    for nm, x in (("AC-01 air cooler (existing)", -27000.0), ("AC-03 air cooler (existing)", -3000.0), ("AC-02 air cooler (existing)", -9000.0), ("AC-04 air cooler (existing)", 3000.0)):
        pl.add(nm, G, [box(x - 2950, -3800, 11200, x + 2950, 3800, 12100)] + [tube(1450, 1420, (x + k * 1500, 0, 10500), (x + k * 1500, 0, 11200)) for k in (-1, 1)] + [box(x + a * 2800 - 90, b * 3600 - 90, 9600, x + a * 2800 + 90, b * 3600 + 90, 11200) for a in (-1, 1) for b in (-1, 1)], "exist", False)
    # existing lean/rich exchanger E-02, three shells
    e = []
    for i in range(3):
        x = -11500.0 + i * 1500
        e += [cyl(330, 6500, V(x, -11600, 1100), Y), cyl(420, 80, V(x, -10900, 1100), Y), cyl(420, 80, V(x, -5700, 1100), Y), box(x - 250, -10200, 0, x + 250, -10000, 900), box(x - 250, -6600, 0, x + 250, -6400, 900)]
    e = [s.cut(cyl(330, 9000, V(-11500 + (i // 5) * 1500, -12500, 1100), Y)).Solids()[0] if i % 5 in (1, 2, 3, 4) else s for i, s in enumerate(e)]
    pl.add("E-02 lean/rich amine exchanger (existing)", G, e, "exist", False)


def build(tank_dim, internals=False, with_existing=True):
    pl = Plant(internals)
    whru(pl)
    exchanger(pl, M1, E1A, "E-01A", "E-01", E1A["z"])
    exchanger(pl, M1, E1B, "E-01B", "E-01", E1B["z"])
    exchanger(pl, M3, E3, "E-03", "E-03", E3["z"])
    pump(pl, "P-01A", PA_Y)
    pump(pl, "P-01B", PB_Y)
    tank(pl, tank_dim)
    piping(pl)
    supports(pl)
    if with_existing:
        existing(pl)
    return pl
