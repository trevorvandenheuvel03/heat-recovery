"""Clash check: common volume between every pair of parts whose boxes overlap, and insulation clearance around the pipes."""
import itertools
import sys

from OCP.Bnd import Bnd_Box
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps


def bb(s):
    b = Bnd_Box()
    BRepBndLib.Add_s(s.wrapped, b, True)
    return b.Get()


def hit(a, b, g=0.0):
    return a[0] - g < b[3] and b[0] - g < a[3] and a[1] - g < b[4] and b[1] - g < a[4] and a[2] - g < b[5] and b[2] - g < a[5]


def common(a, b):
    c = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(c.Shape(), g)
    return abs(g.Mass())


def solids(parts):
    out = []
    for p in parts:
        for i, s in enumerate(p.shapes):
            out.append((p, i, s, bb(s)))
    return out


def run(pl, tol=2000.0, verbose=True):
    """Pairs with more than `tol` mm3 in common. Parts of one item (same tag) may touch."""
    S = solids([p for p in pl.parts])
    S.sort(key=lambda r: r[3][0])
    out, n = {}, 0
    for i, (p, a, s, b) in enumerate(S):
        for q, c, t, d in S[i + 1:]:
            if d[0] > b[3]:
                break
            if p is q or (p.tag and p.tag == q.tag) or (not p.new and not q.new):
                continue
            if not hit(b, d, -0.5):
                continue
            n += 1
            v = common(s, t)
            if v > tol:
                k = (p.name, q.name)
                out[k] = max(out.get(k, 0), v)
    if verbose:
        print(n, "pairs tested,", len(out), "with common volume")
        for k, v in sorted(out.items(), key=lambda r: -r[1]):
            print(f"{v / 1000:10.1f} cm3  {k[0]}  |  {k[1]}")
    return out


def clearance(pl, gap=25.0, verbose=True):
    """Insulated pipe against everything else that is not on the same line or its supports."""
    S = solids([p for p in pl.parts])
    out = {}
    for no, l in pl.lines.items():
        if not l.insul:
            continue
        for e in l.envelope():
            b = bb(e)
            for p, i, s, d in S:
                if p.tag == no or p.tag[:6] == no[:6] or "shoe" in p.name.lower() or not hit(b, d, gap):
                    continue
                x = BRepExtrema_DistShapeShape(e.wrapped, s.wrapped)
                if x.Value() < gap:
                    k = (no, p.name)
                    out[k] = min(out.get(k, 1e9), x.Value())
    if verbose:
        print(len(out), "insulated pipes closer than", gap, "mm to something else")
        for k, v in sorted(out.items()):
            print(f"{v:8.1f} mm  {k[0]}  |  {k[1]}")
    return out


if __name__ == "__main__":
    import plant as P
    pl = P.build(P.TANK)
    run(pl)
    clearance(pl)
