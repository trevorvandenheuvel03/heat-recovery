"""Solid builders for the S2 system model. Millimetres, X east, Y north, Z up, grade at Z = 0.

Everything is made from planes, cylinders, cones, spheres and tori, so the STEP file opens as true solids in
SolidWorks, AutoCAD, Inventor and Fusion. Standard sizes: pipe ASME B36.10M, flanges ASME B16.5, elbows ASME B16.9
long radius, valve lengths ASME B16.10.
"""
import math
from dataclasses import dataclass, field

import cadquery as cq
from cadquery import Vector as V
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Vec

PI = math.pi
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)

# NPS: outside diameter, standard wall, Sch. 80 wall (ASME B36.10M)
PIPE = {1: (33.4, 3.38, 4.55), 2: (60.3, 3.91, 5.54), 3: (88.9, 5.49, 7.62), 4: (114.3, 6.02, 8.56), 6: (168.3, 7.11, 10.97), 8: (219.1, 8.18, 12.70),
        10: (273.0, 9.27, 15.09), 12: (323.8, 9.53, 17.48), 14: (355.6, 9.53, 19.05), 16: (406.4, 9.53, 21.44)}
# class -> NPS: flange OD, thickness, hub diameter at the ring, length through hub (weld neck), bolt circle, bolts, bolt diameter (ASME B16.5)
FLANGE = {
    150: {1: (108.0, 14.3, 49.3, 55.6, 79.4, 4, 12.7), 2: (152.4, 19.1, 77.8, 63.5, 120.7, 4, 15.9), 3: (190.5, 23.9, 108.0, 69.9, 152.4, 4, 15.9), 4: (228.6, 23.9, 134.9, 76.2, 190.5, 8, 15.9),
          6: (279.4, 25.4, 192.0, 88.9, 241.3, 8, 19.1), 8: (342.9, 28.4, 246.1, 101.6, 298.5, 8, 19.1), 10: (406.4, 30.2, 304.8, 101.6, 362.0, 12, 22.2),
          12: (482.6, 31.8, 365.3, 114.3, 431.8, 12, 22.2), 14: (533.4, 35.1, 400.1, 127.0, 476.3, 12, 25.4), 16: (596.9, 36.6, 457.2, 127.0, 539.8, 16, 25.4), 20: (698.5, 42.9, 558.8, 144.5, 635.0, 20, 28.6)},
    600: {2: (165.1, 25.4, 84.1, 73.2, 127.0, 8, 15.9), 4: (273.1, 38.1, 152.4, 101.6, 215.9, 8, 22.2), 6: (355.6, 47.8, 222.3, 117.3, 292.1, 12, 25.4), 8: (419.1, 55.6, 273.1, 133.4, 349.3, 12, 28.6),
          10: (508.0, 63.5, 342.9, 152.4, 431.8, 16, 31.8), 12: (558.8, 66.5, 400.1, 155.4, 489.0, 20, 31.8), 14: (603.3, 69.9, 431.8, 165.1, 527.1, 20, 34.9), 16: (685.8, 76.2, 495.3, 177.8, 603.3, 20, 38.1)},
}
GATE = {150: {1: 127, 2: 178, 3: 203, 4: 229, 6: 267, 8: 292, 10: 330, 12: 356, 14: 381, 16: 406}, 600: {2: 292, 4: 432, 6: 559, 8: 660, 10: 787, 12: 838, 14: 889, 16: 991}}
CHECK = {150: {4: 292, 6: 356, 8: 495, 10: 622, 12: 699}, 600: {8: 660, 10: 787, 12: 838}}
GLOBE = {150: {2: 203, 4: 292, 6: 406, 8: 495, 10: 622, 12: 699}, 600: {2: 292, 4: 432, 6: 559, 8: 660, 10: 787, 12: 838}}
REDUCER = {4: 102, 6: 140, 8: 152, 10: 178, 12: 203, 14: 330, 16: 356}        # end to end, by the larger size (ASME B16.9)


def lr(nps):
    """Long-radius elbow, centre to face."""
    return 1.5 * nps * 25.4


# ------------------------------------------------------------------ primitives
def cyl(r, h, p=(0, 0, 0), d=Z):
    return cq.Solid.makeCylinder(r, h, V(*p) if not isinstance(p, V) else p, d)


def cone(r1, r2, h, p=(0, 0, 0), d=Z):
    if abs(r1 - r2) < 1e-6:
        return cyl(r1, h, p, d)
    return cq.Solid.makeCone(r1, r2, h, V(*p) if not isinstance(p, V) else p, d)


def box(x0, y0, z0, x1, y1, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cbox(c, dx, dy, dz):
    """Box by centre and size."""
    return cq.Solid.makeBox(dx, dy, dz, V(c[0] - dx / 2, c[1] - dy / 2, c[2] - dz / 2))


def frame(d):
    """Two unit vectors at right angles to d."""
    d = d.normalized()
    a = Z if abs(d.z) < 0.9 else X
    u = d.cross(a).normalized()
    return u, d.cross(u).normalized()


def ring_face(p, d, ro, ri):
    outer = cq.Wire.makeCircle(ro, p, d)
    return cq.Face.makeFromWires(outer, [cq.Wire.makeCircle(ri, p, d)]) if ri > 0 else cq.Face.makeFromWires(outer, [])


def extrude(face, vec):
    return cq.Solid(BRepPrimAPI_MakePrism(face.wrapped, gp_Vec(vec.x, vec.y, vec.z)).Shape())


def tube(ro, ri, p, q):
    """Hollow cylinder from p to q."""
    p, q = V(*p) if not isinstance(p, V) else p, V(*q) if not isinstance(q, V) else q
    d = q - p
    return extrude(ring_face(p, d.normalized(), ro, ri), d)


def bend(ro, ri, start, d_in, d_out, radius):
    """Hollow elbow that starts at `start` heading d_in and leaves heading d_out."""
    ax = d_in.cross(d_out).normalized()
    centre = start + ax.cross(d_in).normalized() * radius
    ang = d_in.getAngle(d_out)
    f = ring_face(start, d_in, ro, ri)
    a = gp_Ax1(gp_Pnt(centre.x, centre.y, centre.z), gp_Dir(ax.x, ax.y, ax.z))
    return cq.Solid(BRepPrimAPI_MakeRevol(f.wrapped, a, ang).Shape())


def revolve(pts, p=(0, 0, 0), axis=X, up=Z, angle=360):
    """Revolve a closed profile of (along axis, radius) points about an axis through p."""
    p = V(*p) if not isinstance(p, V) else p
    w = cq.Wire.makePolygon([p + axis * a + up * r for a, r in pts], close=True)
    f = BRepBuilderAPI_MakeFace(w.wrapped).Face()
    return cq.Solid(BRepPrimAPI_MakeRevol(f, gp_Ax1(gp_Pnt(p.x, p.y, p.z), gp_Dir(axis.x, axis.y, axis.z)), math.radians(angle)).Shape())


def head_pts(R, k=0.17, d=0.90, n=10):
    """2:1 ellipsoidal head as knuckle 0.17D and crown 0.90D (the equivalent allowed by UG-32): returns depth, crown and knuckle centres."""
    D = 2 * R
    rk, rc = k * D, d * D
    a = math.asin((R - rk) / (rc - rk))
    depth = rc - (rc - rk) * math.cos(a)
    return rk, rc, a, depth


def head(R, t, p, axis):
    """Dished head: inside radius R, thickness t, tangent plane at p, bulging along axis. True sphere and torus surfaces."""
    rk, rc, a, depth = head_pts(R)
    u, _ = frame(axis)
    P = lambda z, r: p + axis * z + u * r
    zc = depth - rc
    def arcs(dt):
        k0, k1 = P(0, R + dt), P((rk + dt) * math.cos(a), (R - rk) + (rk + dt) * math.sin(a))
        km = P((rk + dt) * math.sin((PI / 2 - a) / 2), (R - rk) + (rk + dt) * math.cos((PI / 2 - a) / 2))
        cm = P(zc + (rc + dt) * math.cos(a / 2), (rc + dt) * math.sin(a / 2))
        top = P(zc + rc + dt, 0)
        return k0, km, k1, cm, top
    i0, im, i1, icm, it = arcs(0)
    o0, om, o1, ocm, ot = arcs(t)
    E = cq.Edge
    w = cq.Wire.assembleEdges([E.makeThreePointArc(i0, im, i1), E.makeThreePointArc(i1, icm, it), E.makeLine(it, ot), E.makeThreePointArc(ot, ocm, o1), E.makeThreePointArc(o1, om, o0), E.makeLine(o0, i0)])
    f = BRepBuilderAPI_MakeFace(w.wrapped).Face()
    s = cq.Solid(BRepPrimAPI_MakeRevol(f, gp_Ax1(gp_Pnt(p.x, p.y, p.z), gp_Dir(axis.x, axis.y, axis.z))).Shape())
    return s, depth + t


def fuse(solids):
    """One body from overlapping pieces; pieces that do not touch stay separate."""
    if len(solids) < 2:
        return list(solids)
    return solids[0].fuse(*solids[1:]).Solids()


def fuse_colours(items):
    """Fuse (solid, colour) pairs colour by colour, then cut each colour by the ones before it so nothing overlaps."""
    by = {}
    for s, c in items:
        by.setdefault(c, []).append(s)
    out, done = [], []
    for c, ss in by.items():
        for b in fuse(ss):
            for d in done:
                if boxes_touch(b, d):
                    q = b.cut(d).Solids()
                    if not q:
                        b = None
                        break
                    b = max(q, key=lambda x: x.Volume())
            if b is not None:
                out.append((b, c))
        done = [s for s, _ in out]
    return out


def boxes_touch(a, b):
    p, q = a.BoundingBox(), b.BoundingBox()
    return p.xmin < q.xmax and q.xmin < p.xmax and p.ymin < q.ymax and q.ymin < p.ymax and p.zmin < q.zmax and q.zmin < p.zmax


def plate_with_holes(centre, normal, r, thick, holes, hr, notch=None):
    """Round plate with round holes. holes: (u, v) offsets in the plate's plane; notch: ('h', y0) keeps v <= y0."""
    u, v = Y, Z
    w = cq.Wire.makeCircle(r, centre, normal)
    f = cq.Face.makeFromWires(w, [cq.Wire.makeCircle(hr, centre + u * a + v * b, normal) for a, b in holes])
    s = extrude(f, normal * thick)
    return s


def wbeam(p, q, h=200, b=200, tf=11, tw=7, up=None):
    """I-section from p to q; `up` is the web direction."""
    p, q = V(*p), V(*q)
    d = (q - p).normalized()
    if up is None:
        up = Z if abs(d.z) < 0.9 else X
    s = d.cross(up).normalized()
    c = [(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, -h / 2 + tf), (tw / 2, -h / 2 + tf), (tw / 2, h / 2 - tf), (b / 2, h / 2 - tf), (b / 2, h / 2), (-b / 2, h / 2), (-b / 2, h / 2 - tf), (-tw / 2, h / 2 - tf), (-tw / 2, -h / 2 + tf), (-b / 2, -h / 2 + tf)]
    w = cq.Wire.makePolygon([p + s * a + up * k for a, k in c], close=True)
    return extrude(cq.Face.makeFromWires(w, []), q - p)


# ------------------------------------------------------------------ parts register
@dataclass
class Part:
    name: str
    group: str
    shapes: list
    colour: tuple
    new: bool = True
    tag: str = ""

    @property
    def compound(self):
        return self.shapes[0] if len(self.shapes) == 1 else cq.Compound.makeCompound(self.shapes)


COL = {"vessel": (0.74, 0.77, 0.80), "flange": (0.55, 0.58, 0.62), "tube": (0.70, 0.52, 0.33), "oil_s": (0.86, 0.45, 0.10), "oil_r": (0.93, 0.66, 0.30), "amine": (0.25, 0.45, 0.66), "gas": (0.93, 0.80, 0.18),
       "duct": (0.62, 0.64, 0.66), "steel": (0.36, 0.40, 0.45), "concrete": (0.80, 0.79, 0.75), "exist": (0.86, 0.87, 0.88), "valve": (0.30, 0.33, 0.37), "act": (0.75, 0.15, 0.12), "rail": (0.92, 0.72, 0.05), "motor": (0.20, 0.38, 0.58), "grating": (0.55, 0.57, 0.58), "n2": (0.45, 0.68, 0.45)}


# ------------------------------------------------------------------ piping components, built along +d from p
def wn_flange(nps, cls, p, d, ri):
    """Weld-neck flange. Face at p, hub pointing along d."""
    od, t, hub, L, *_ = FLANGE[cls][nps]
    po = PIPE[nps][0]
    return revolve([(0, ri), (0, od / 2), (t, od / 2), (t, hub / 2), (L, po / 2), (L, ri)], p, d, frame(d)[0])


def blind(nps, cls, p, d):
    od, t = FLANGE[cls][nps][:2]
    return cyl(od / 2, t, p, d)


def reducer(n1, n2, sch, p, d):
    """Concentric reducer from n1 at p to n2; returns solid and length."""
    L = REDUCER[max(n1, n2)]
    a, b = (PIPE[n][0] / 2 for n in (n1, n2))
    ta, tb = (PIPE[n][2 if sch == "80" else 1] for n in (n1, n2))
    return revolve([(0, a - ta), (0, a), (L, b), (L, b - tb)], p, d, frame(d)[0]), L


def handwheel(p, d, r):
    u, _ = frame(d)
    rim = cq.Solid.makeTorus(r, max(6, r * 0.06), p, d)
    return [rim, cyl(max(8, r * 0.09), 2 * r * 0.96, p - u * r * 0.96, u)]


def gate_valve(nps, cls, p, d, stem, lengths=GATE):
    """Flanged gate or manual globe valve, first face at p. Returns [(solid, colour)], length."""
    L = lengths[cls][nps]
    od, t = FLANGE[cls][nps][:2]
    r = PIPE[nps][0] / 2
    c = p + d * (L / 2)
    out = [(cyl(od / 2, t, p, d), "valve"), (cyl(od / 2, t, p + d * (L - t), d), "valve")]
    out.append((cyl(r * 1.08, L - 2 * t, p + d * t, d), "valve"))
    hb = r * 2.0
    side = d.cross(stem).normalized()
    out.append((cyl(r * 0.78, hb - r * 0.6, c + stem * r * 0.6, stem), "valve"))
    out.append((cyl(r * 1.05, t * 0.9, c + stem * hb, stem), "valve"))
    out.append((cyl(r * 0.36, r * 1.3, c + stem * (hb + t * 0.9), stem), "valve"))
    top = hb + t * 0.9 + r * 1.3
    out.append((cyl(max(9, r * 0.09), r * 0.9, c + stem * top, stem), "valve"))
    out += [(s, "act") for s in handwheel(c + stem * (top + r * 0.35), stem, max(100, r * 1.15))]
    return out, L


def check_valve(nps, cls, p, d, up):
    L = CHECK[cls][nps]
    od, t = FLANGE[cls][nps][:2]
    r = PIPE[nps][0] / 2
    c = p + d * (L * 0.48)
    return [(cyl(od / 2, t, p, d), "valve"), (cyl(od / 2, t, p + d * (L - t), d), "valve"), (cyl(r * 1.15, L - 2 * t, p + d * t, d), "valve"), (cyl(r * 0.9, r * 1.35, c + up * r * 0.4, up), "valve"), (cyl(r * 1.1, t, c + up * r * 1.75, up), "valve")], L


def control_valve(nps, cls, p, d, stem, three_way=None):
    """Globe-body control valve with a diaphragm actuator; three_way is the direction of the third port."""
    L = GLOBE[cls][nps]
    od, t = FLANGE[cls][nps][:2]
    r = PIPE[nps][0] / 2
    c = p + d * (L / 2)
    out = [(cyl(od / 2, t, p, d), "valve"), (cyl(od / 2, t, p + d * (L - t), d), "valve"), (cyl(r * 1.05, L - 2 * t, p + d * t, d), "valve"),
           (cyl(r * 0.8, r * 1.5, c, stem), "valve"), (cyl(r * 1.0, t, c + stem * r * 1.5, stem), "valve")]
    y0 = r * 1.5 + t
    out += [(cyl(r * 0.3, r * 1.5, c + stem * y0, stem), "valve"), (cyl(r * 1.45, r * 0.16, c + stem * (y0 + r * 1.5), stem), "act"), (cone(r * 1.45, r * 0.7, r * 0.55, c + stem * (y0 + r * 1.66), stem), "act")]
    port = None
    if three_way is not None:
        H = L / 2
        out += [(cyl(r * 1.05, H - t - r * 0.2, c + three_way * r * 0.2, three_way), "valve"), (cyl(od / 2, t, c + three_way * (H - t), three_way), "valve")]
        port = c + three_way * H
    return out, L, port


def strainer(nps, cls, p, d, down):
    """Basket strainer: body with a flanged cover on top."""
    od, t = FLANGE[cls][nps][:2]
    r = PIPE[nps][0] / 2
    L = 4.4 * r + 2 * t
    c = p + d * (L / 2)
    up = down * -1
    return [(cyl(od / 2, t, p, d), "valve"), (cyl(od / 2, t, p + d * (L - t), d), "valve"), (cyl(r * 1.02, L - 2 * t, p + d * t, d), "valve"), (cyl(r * 1.55, r * 4.0, c + down * r * 2.3, up), "valve"), (cyl(r * 1.95, t, c + up * r * 1.7, up), "valve")], L


class Column:
    """Existing column shell that a new line is welded to (same interface as a header)."""

    def __init__(self, x, y, r, z0, z1):
        self.od, self.axis = 2 * r, [(V(x, y, z0), V(x, y, z1))]


@dataclass
class Line:
    """Pipe route along centre-line points with components on its legs.

    pts   : intersection points of the centre line
    ends  : what is at each end: 'F' weld-neck flange on an equipment nozzle, ('T', header Line) branch into a header, '' plain end
    comps : (leg, distance from the leg's first point to the component centre, kind, options)
    """
    no: str
    service: str
    nps: int
    sch: str
    cls: int
    pts: list
    colour: str
    ends: tuple = ("F", "F")
    comps: list = field(default_factory=list)
    insul: float = 0
    frm: str = ""
    to: str = ""
    flow: float = 0
    temp: float = 0

    def __post_init__(self):
        self.pts = [V(*p) if not isinstance(p, V) else p for p in self.pts]
        self.od = PIPE[self.nps][0]
        self.wall = PIPE[self.nps][2 if self.sch == "80" else 1]
        self.ri = self.od / 2 - self.wall
        self.solids, self.fit, self.straight, self.length, self.axis, self.ports = [], {}, 0.0, 0.0, [], {}

    def _add(self, s, c=None):
        self.solids.append((s, c or self.colour))

    def build(self):
        P, n = self.pts, len(self.pts)
        R = lr(self.nps)
        dirs = [(P[i + 1] - P[i]).normalized() for i in range(n - 1)]
        self.length = sum((P[i + 1] - P[i]).Length for i in range(n - 1))
        for i in range(n - 1):
            L, d = (P[i + 1] - P[i]).Length, dirs[i]
            a = R * math.tan(dirs[i - 1].getAngle(d) / 2) if i > 0 else 0
            b = R * math.tan(d.getAngle(dirs[i + 1]) / 2) if i < n - 2 else 0
            if a + b > L + 1e-6:
                raise ValueError(f"{self.no}: leg {i} is {L:.0f} mm, too short for its elbows ({a + b:.0f} mm)")
            pos, hi = a, L - b
            nps, od, ri = self.nps, self.od, self.ri
            first = [c for c in self.comps if c[0] == 0 and c[3].get("bolted_start") and c[3].get("at_nozzle")]
            if i == 0 and first:
                pos = 0
            elif i == 0 and self.ends[0] == "F":
                self._add(wn_flange(nps, self.cls, P[0], d, ri))
                pos = FLANGE[self.cls][nps][3]
                self.fit["flange"] = self.fit.get("flange", 0) + 1
            if i == n - 2 and self.ends[1] == "F":
                hi = L - FLANGE[self.cls][nps][3]
            for leg, at, kind, o in sorted([c for c in self.comps if c[0] == i], key=lambda c: c[1]):
                o = dict(o)
                self.fit[kind] = self.fit.get(kind, 0) + 1
                wn = FLANGE[self.cls].get(nps, (0, 0, 0, 0))[3]
                if kind == "reducer":
                    s, Lr = reducer(nps, o["to"], self.sch, P[i] + d * at, d)
                    self._pipe(P[i] + d * pos, P[i] + d * at, od / 2, ri, d)
                    self._add(s)
                    pos = at + Lr
                    nps = o["to"]
                    od, w = PIPE[nps][0], PIPE[nps][2 if self.sch == "80" else 1]
                    ri = od / 2 - w
                    if i == n - 2 and self.ends[1] == "F":
                        hi = L - FLANGE[self.cls][nps][3]
                    continue
                side = V(*o.get("stem", (0, 0, 1)))
                if kind in ("gate", "globe"):
                    body = lambda p: gate_valve(nps, self.cls, p, d, side, GLOBE if kind == "globe" else GATE)
                elif kind == "check":
                    body = lambda p: check_valve(nps, self.cls, p, d, side)
                elif kind == "strainer":
                    body = lambda p: strainer(nps, self.cls, p, d, V(0, 0, -1))
                elif kind in ("control", "3way"):
                    body = lambda p: control_valve(nps, self.cls, p, d, side, V(*o["port"]) if "port" in o else None)
                elif kind == "orifice":
                    body = lambda p: ([(cyl(FLANGE[self.cls][nps][0] / 2 * 0.86, 6, p, d), "valve"), (cbox((p + V(0, 0, 1) * (od / 2 + 330)).toTuple(), 130, 130, 180), "motor"), (cyl(17, 155 - 6, p + V(0, 0, 1) * (od / 2 + 91), Z), "valve")], 6)
                else:
                    raise ValueError(kind)
                r0 = body(V(0, 0, 0))
                Lb = r0[1]
                direct0, direct1 = o.get("bolted_start"), o.get("bolted_end")      # bolted straight to the neighbour's flange
                s0, s1 = at - Lb / 2, at + Lb / 2
                r1 = body(P[i] + d * s0)
                for s, c in (r1[0] if kind == "orifice" else fuse_colours(r1[0])):
                    self._add(s, c)
                if len(r1) > 2 and r1[2] is not None:
                    self.ports[kind] = r1[2]
                if not direct0:
                    self._add(wn_flange(nps, self.cls, P[i] + d * s0, d * -1, ri))
                    self._pipe(P[i] + d * pos, P[i] + d * (s0 - wn), od / 2, ri, d)
                pos = s1
                if not direct1:
                    self._add(wn_flange(nps, self.cls, P[i] + d * s1, d, ri))
                    pos = s1 + wn
            if i == n - 2 and self.ends[1] == "F":
                if L - pos > 1:
                    self._add(wn_flange(nps, self.cls, P[i + 1], d * -1, ri))
                    self._pipe(P[i] + d * pos, P[i] + d * hi, od / 2, ri, d)
                    self.fit["flange"] = self.fit.get("flange", 0) + 1
            else:
                self._pipe(P[i] + d * pos, P[i] + d * hi, od / 2, ri, d)
            self.axis.append((P[i], P[i + 1]))
            if i < n - 2:
                self._add(bend(self.od / 2, self.ri, P[i + 1] - d * b, d, dirs[i + 1], R))
                self.fit["elbow"] = self.fit.get("elbow", 0) + 1
        for k, e in enumerate(self.ends):
            if isinstance(e, tuple) and e[0] == "T":         # trim the branch to the header's outside surface
                h = e[1]
                i = 0 if k == 0 else n - 2
                p = P[0] if k == 0 else P[-1]
                a, b = min(h.axis, key=lambda s: _dist(p, s))
                u = (b - a).normalized()
                cutter = cyl(h.od / 2, 6 * h.od, p - u * 3 * h.od, u)
                j = min(range(len(self.solids)), key=lambda q: (self.solids[q][0].Center() - p).Length if self.solids[q][1] == self.colour else 1e12)
                self.solids[j] = (self.solids[j][0].cut(cutter).Solids()[0], self.colour)
                self.fit["branch"] = self.fit.get("branch", 0) + 1
                self.length -= h.od / 2                      # the branch stops at the header's outside surface
        return self

    def _pipe(self, a, b, ro, ri, d):
        g = (b - a).dot(d)
        if g < -1:
            raise ValueError(f"{self.no}: fittings overlap by {-g:.0f} mm near ({a.x:.0f}, {a.y:.0f}, {a.z:.0f})")
        if g < 1:
            return
        self._add(tube(ro, ri, a, b))
        self.straight += (b - a).Length

    def envelope(self):
        """Solid envelope including insulation, for the clash check."""
        r = self.od / 2 + self.insul
        return [cyl(r, (b - a).Length, a, (b - a).normalized()) for a, b in self.axis]

    def volume(self):
        return PI * self.ri ** 2 * self.length / 1e9      # m3


def _dist(p, seg):
    a, b = seg
    ab = b - a
    t = max(0, min(1, (p - a).dot(ab) / ab.dot(ab)))
    return (a + ab * t - p).Length


# ------------------------------------------------------------------ shell-and-tube exchanger
def rotz(s, deg, p=(0, 0, 0)):
    return s.rotate(V(*p), V(p[0], p[1], p[2] + 1), deg)


class Exchanger:
    """TEMA BJS or BES exchanger from the mechanical sizing. Axis along +X, stationary tubesheet face at x = 0, axis at z = 0."""

    def __init__(self, M):
        self.M = M
        self.parts = []          # (name, solid, colour)
        self.noz = {}            # tag -> (face point, direction, nps, class)
        self._size()

    def _size(self):
        M = self.M
        self.R, self.ts, self.tc = M["ID"] / 2, M["shell"]["t"], M["channel"]["t"]
        self.Rs, self.Rc = self.R + self.ts, self.R + self.tc
        self.Rv, self.tv = M["covID"] / 2, M["coverT"]["t"]
        self.sh, self.L = M["sheet"]["t"], M["L"]
        self.xSf = self.sh + M["fS"]["t"]
        self.rf = M["otl"] / 2 + 12
        self.bx = [self.sh + M["endGap"] + i * M["spacing"] for i in range(int(M["nB"]))]

    def nozzle_x(self, n):
        M = self.M
        if n["side"] == "tube":
            return -M["chL"] + (M["chL"] - M["fT"]["t"]) / 2
        if n["at"] == "mid":
            return self.sh + (M["L"] - 2 * self.sh) / 2 + (M["spacing"] / 2 if M["nB"] % 2 else 0)
        if n["at"] == "front":
            return 0.18 * M["L"] if M["boil"] else self.xSf + n["od"] / 2 + 90
        return M["L"] - self.sh - n["od"] / 2 - (0.18 * M["L"] if M["boil"] else 60)

    def add(self, name, s, c):
        self.parts.append((name, s, c))

    def external(self):
        M, R, Rs, Rc, Rv = self.M, self.R, self.Rs, self.Rc, self.Rv
        ft, fw, st, sw = M["fT"]["t"], M["fT"]["w"], M["fS"]["t"], M["fS"]["w"]
        xR, chL, xSf = M["xR"], M["chL"], self.xSf
        o = V(0, 0, 0)
        channel = revolve([(-chL, R), (-chL, Rc), (-ft, Rc), (-ft, Rc + fw), (0, Rc + fw), (0, R)], up=Y)
        shell = revolve([(self.sh, R), (self.sh, Rs + sw), (xSf, Rs + sw), (xSf, Rs), (xR - st, Rs), (xR - st, Rs + sw), (xR, Rs + sw), (xR, R)], up=Y)
        co = max(Rs + sw, Rv + self.tv + 40)
        cover = revolve([(xR, Rv), (xR, co), (xR + st, co), (xR + st, Rv + self.tv), (xR + M["revL"], Rv + self.tv), (xR + M["revL"], Rv)], up=Y)
        bonnet, self.dB = head(R, M["headT"]["t"], V(-chL, 0, 0), V(-1, 0, 0))
        rear, self.dC = head(Rv, self.tv, V(xR + M["revL"], 0, 0), V(1, 0, 0))
        proj, r1 = M["proj"], Rs + M["proj"]
        nozzles = []
        for n in M["noz"]:
            x, s = self.nozzle_x(n), 1 if n["top"] else -1
            d = V(0, 0, s)
            nps, cls = int(n["nps"]), int(n["cls"])
            od, idn, wnl = n["od"], n["id"], FLANGE[cls][int(nps)][3]
            hole = cyl(od / 2, r1 + 5, V(x, 0, 0), d)
            if n["side"] == "tube":
                channel = channel.cut(hole).Solids()[0]
                rin = R
            else:
                shell = shell.cut(hole).Solids()[0]
                rin = R
            pipe = tube(od / 2, idn / 2, V(x, 0, s * rin * 0.80), V(x, 0, s * (r1 - wnl))).rotate(V(x, 0, 0), V(x, 0, 1), 37).cut(cyl(rin, 6 * od, V(x - 3 * od, 0, 0), X)).Solids()[0]
            fl = wn_flange(nps, cls, V(x, 0, s * r1), d * -1, idn / 2)
            nozzles += [(f"Nozzle {n['tag']} pipe", pipe, "vessel"), (f"Nozzle {n['tag']} flange NPS {nps} CL{cls}", fl, "flange")]
            self.noz[n["tag"]] = (V(x, 0, s * r1), d, nps, cls)
        self.add("Channel", channel, "vessel")
        self.add("Bonnet head", bonnet, "vessel")
        self.add("Shell", shell, "vessel")
        self.add("Shell cover", cover, "vessel")
        self.add("Shell cover head", rear, "vessel")
        for a in nozzles:
            self.add(*a)
        # body-flange studs with holes, two joints
        self.studs = []
        rb, rb2 = Rc + fw * 0.6, Rs + sw * 0.75
        joints = [(x, g, r, int(k["n"]), k["nm"], k["d"]) for x, g, r, k in ((-ft, ft + self.sh + st, rb, M["studs"]["channel"]), (xR - st, 2 * st, rb2, M["studs"]["cover"]))]
        cut = {"Channel": [], "Shell": [], "Shell cover": []}
        for j, (x0, grip, r, n, nm, d) in enumerate(joints):
            for i in range(n):
                t = 2 * PI * (i + 0.5) / n
                y, z = r * math.cos(t), r * math.sin(t)
                self.studs.append((V(x0 - 1.6 * d, y, z), grip + 3.2 * d, d / 2))
                h = cyl(d / 2 + 1.6, grip + 40, V(x0 - 20, y, z), X)
                for k in (("Channel", "Shell") if j == 0 else ("Shell", "Shell cover")):
                    cut[k].append(h)
        self.stud_spec = [(n, nm) for _, _, _, n, nm, _ in joints]
        for i, (nme, body, c) in enumerate(self.parts):
            if nme in cut:
                self.parts[i] = (nme, body.cut(*cut[nme]).Solids()[0], c)
        # saddles
        sd = M["saddle"]
        for i, x in enumerate((sd["a"], sd["b"])):
            web = box(x - sd["w"] / 2, -sd["len"] / 2, -sd["h"] + 20, x + sd["w"] / 2, sd["len"] / 2, -Rs * 0.25).cut(cyl(Rs, sd["w"] + 40, V(x - sd["w"] / 2 - 20, 0, 0), X)).Solids()[0]
            keep = web.cut(box(x - sd["w"] / 2 + 14, -sd["len"] / 2 - 1, -sd["h"] + 20, x - 7, sd["len"] / 2 + 1, -Rs * 0.2)).cut(box(x + 7, -sd["len"] / 2 - 1, -sd["h"] + 20, x + sd["w"] / 2 - 14, sd["len"] / 2 + 1, -Rs * 0.2))
            for j, s in enumerate(keep.Solids()):
                self.add(f"Saddle {i + 1} plate {j + 1}", s, "steel")
            self.add(f"Saddle {i + 1} base plate", box(x - sd["w"] / 2 - 30, -sd["len"] / 2 - 25, -sd["h"], x + sd["w"] / 2 + 30, sd["len"] / 2 + 25, -sd["h"] + 20), "steel")
        return self

    def sheet_only(self):
        """Stationary tubesheet without holes, for the light model."""
        self.add("Stationary tubesheet", cyl(self.Rs + self.M["fS"]["w"] * 0.42, self.sh, V(0, 0, 0), X), "flange")
        return self

    def internals(self):
        M, R, L, sh = self.M, self.R, self.L, self.sh
        pts, ro, ri = M["field"], M["tubeOd"] / 2, M["tubeOd"] / 2 - M["tubeWall"]
        hr = ro + 0.2
        self.add("Stationary tubesheet", plate_with_holes(V(0, 0, 0), X, self.Rs + M["fS"]["w"] * 0.42, sh, pts, hr), "flange")
        self.add("Floating tubesheet", plate_with_holes(V(L - sh, 0, 0), X, self.rf, sh, pts, hr), "flange")
        ring = revolve([(L, self.rf - 28), (L, self.rf), (L + 30, self.rf), (L + 30, self.rf - 28)])
        dome, _ = head(self.rf - 14, 14, V(L + 30, 0, 0), X)
        self.add("Floating head ring", ring, "flange")
        self.add("Floating head cover", dome, "vessel")
        self.add("Pass partition", box(-M["chL"], -R + 1, -6, 0, R - 1, 6), "flange")
        # baffles or support plates: one shape each way up, reused
        bT, vert = M["bT"], M["cut"] == "vertical"
        rb = R - 3
        rr = (M["otl"] / 2 + R) / 2
        self.rods = [(rr * math.cos(2 * PI * (i + 0.5) / M["rods"][0]), rr * math.sin(2 * PI * (i + 0.5) / M["rods"][0])) for i in range(int(M["rods"][0]))]
        self.rod_r = M["rods"][1] / 2
        if vert:
            holes = [p for p in pts if abs(p[0]) <= 0.3 * M["ID"] - ro - 3]
            base = plate_with_holes(V(-bT / 2, 0, 0), X, rb, bT, holes, hr)
            w = 0.3 * M["ID"]
            self.baffles = [(base.cut(box(-50, w, -2 * R, 50, 2 * R, 2 * R)).cut(box(-50, -2 * R, -2 * R, 50, -w, 2 * R)).Solids()[0], self.bx)]
        else:
            yc = R - 0.25 * M["ID"]
            # tubes crossing the baffle: every tube below the cut line
            up = [p for p in pts if p[1] <= yc - ro - 3]
            a = plate_with_holes(V(-bT / 2, 0, 0), X, rb, bT, up, hr).cut(box(-50, -2 * R, yc, 50, 2 * R, 2 * R)).Solids()[0]
            b = a.rotate(V(0, 0, 0), V(1, 0, 0), 180)
            self.baffles = [(a, self.bx[0::2]), (b, self.bx[1::2])]
        self.tube = tube(ro, ri, (0, 0, 0), (L, 0, 0))
        self.tube_pts = pts
        self.rod = cyl(self.rod_r, self.bx[-1] + bT / 2 - sh, V(sh, 0, 0), X)
        return self
