"""2D views taken from the 3D model by hidden-line removal, so plan, elevations and model always agree.

Edges come from the solids themselves (lines and circles stay exact); the outline of curved surfaces is found from the
surface normals; visibility is tested against the triangles of the model in visible.c.
"""
import ctypes
import math
import os

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.TopTools import TopTools_IndexedDataMapOfShapeListOfShape

HERE = os.path.dirname(os.path.abspath(__file__))


def _lib():
    so, src = os.path.join(HERE, "libvisible.so"), os.path.join(HERE, "visible.c")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        assert os.system(f'gcc -O3 -march=native -shared -fPIC -o "{so}" "{src}" -lm 2>/dev/null') == 0
    l = ctypes.CDLL(so)
    d = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    l.visible.argtypes = [ctypes.c_long, d, ctypes.c_long, d, d, ctypes.c_double, ctypes.c_long, d]
    l.visible.restype = ctypes.c_long
    return l


def _normals(sf, P, move=False):
    """Unit normals of an analytic surface at the points P, or None for flat and free-form ones. With move, also P moved onto the surface."""
    t = sf.GetType()
    v = lambda d: np.array([d.X(), d.Y(), d.Z()])
    unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=1), 1e-12)[:, None]
    if t == GeomAbs_Cylinder:
        k = sf.Cylinder()
        d, o = v(k.Axis().Direction()), v(k.Location())
        q = P - o
        n = unit(q - np.outer(q @ d, d))
        S = o + np.outer(q @ d, d) + n * k.Radius()
    elif t == GeomAbs_Sphere:
        o = v(sf.Sphere().Location())
        n = unit(P - o)
        S = o + n * sf.Sphere().Radius()
    elif t == GeomAbs_Cone:
        k = sf.Cone()
        d, a, o = v(k.Axis().Direction()), abs(k.SemiAngle()), v(k.Apex())
        q = P - o
        h = q @ d
        r = unit(q - np.outer(h, d))
        n = r * math.cos(a) - np.outer(np.sign(h) * math.sin(a), d)
        S = o + np.outer(h, d) + r * (np.abs(h) * math.tan(a))[:, None]
    elif t == GeomAbs_Torus:
        k = sf.Torus()
        d, o = v(k.Axis().Direction()), v(k.Location())
        q = P - o
        r = unit(q - np.outer(q @ d, d)) * k.MajorRadius()
        n = unit(q - r)
        S = o + r + n * k.MinorRadius()
    else:
        return None
    return (n, S) if move else n


_CACHE = {}


def scan(solid, tol=4.0, ang=0.2):
    """Triangles, edges and curved faces of one solid, in model coordinates."""
    key = solid.wrapped.__hash__(), solid.wrapped.TShape().__hash__()
    if key in _CACHE:
        return _CACHE[key]
    w = solid.wrapped
    BRepTools.Clean_s(w)
    BRepMesh_IncrementalMesh(w, tol, False, ang, False)
    tris, curved, curves = [], [], []
    fx = TopExp_Explorer(w, TopAbs_FACE)
    while fx.More():
        f = TopoDS.Face_s(fx.Current())
        fx.Next()
        loc = TopLoc_Location()
        T = BRep_Tool.Triangulation_s(f, loc)
        if T is None:
            continue
        tr = loc.Transformation()
        P = np.array([(lambda p: (p.X(), p.Y(), p.Z()))(T.Node(i + 1).Transformed(tr)) for i in range(T.NbNodes())])
        F = np.array([T.Triangle(i + 1).Get() for i in range(T.NbTriangles())]) - 1
        tris.append(P[F].reshape(-1, 9))
        sf = BRepAdaptor_Surface(f)
        n = _normals(sf, P)
        if n is not None:
            curved.append((P, F, n, sf))
    m = TopTools_IndexedDataMapOfShapeListOfShape()
    TopExp.MapShapesAndAncestors_s(w, TopAbs_EDGE, TopAbs_FACE, m)
    for i in range(1, m.Extent() + 1):
        e = TopoDS.Edge_s(m.FindKey(i))
        if BRep_Tool.Degenerated_s(e):
            continue
        fs = list(m.FindFromIndex(i))
        if len(fs) == 2 and fs[0].IsSame(fs[1]):                        # seam
            continue
        c = BRepAdaptor_Curve(e)
        a, b = c.FirstParameter(), c.LastParameter()
        if len(fs) == 2 and _smooth(e, fs, (a + b) / 2):
            continue
        pt = lambda t: (lambda p: (p.X(), p.Y(), p.Z()))(c.Value(t))
        if c.GetType() == GeomAbs_Line:
            curves.append(("l", np.array([pt(a), pt(b)]), None))
        elif c.GetType() == GeomAbs_Circle:
            k = c.Circle()
            n = max(3, int(math.ceil((b - a) / 0.13)))
            o, x, y = k.Location(), k.XAxis().Direction(), k.YAxis().Direction()
            curves.append(("c", np.array([pt(a + (b - a) * j / n) for j in range(n + 1)]), dict(o=np.array([o.X(), o.Y(), o.Z()]), r=k.Radius(), x=np.array([x.X(), x.Y(), x.Z()]), y=np.array([y.X(), y.Y(), y.Z()]), a=a, b=b)))
        else:
            n = 24
            curves.append(("p", np.array([pt(a + (b - a) * j / n) for j in range(n + 1)]), None))
    r = (np.vstack(tris), curves, curved)
    _CACHE[key] = r
    return r


def _smooth(e, fs, t):
    """True where the two faces meet without a corner."""
    ns = []
    for f in fs:
        f = TopoDS.Face_s(f)
        s = BRepAdaptor_Surface(f)
        c = BRepAdaptor_Curve(e).Value(t)
        P = np.array([[c.X(), c.Y(), c.Z()]])
        n = _normals(s, P)
        if n is None:
            if s.GetType() != GeomAbs_Plane:
                return False
            d = s.Plane().Axis().Direction()
            n = np.array([[d.X(), d.Y(), d.Z()]])
        ns.append(n[0])
    return abs(ns[0] @ ns[1]) > 0.9995


def view(items, look, right, cell=120.0, hidden=False):
    """items: (key, solid) pairs.
    Returns {key: [entities]} in sheet axes: ('l', p, q), ('c', centre, r), ('a', centre, r, a0, a1), ('p', points)."""
    W = -np.array(look, float)
    W /= np.linalg.norm(W)
    R = np.array(right, float)
    R /= np.linalg.norm(R)
    M = np.array([R, np.cross(W, R), W])
    tris, segs, src, eps, test = [], [], [], [], []
    for si, (key, s) in enumerate(items):
        T, curves, curved = scan(s)
        tris.append((T.reshape(-1, 3) @ M.T).reshape(-1, 9))
        for kind, P, k in curves:
            Q = P @ M.T
            flat = kind == "c" and abs(abs(np.cross(k["x"], k["y"]) @ W) - 1) < 1e-6
            edge_on = kind == "c" and abs(np.cross(k["x"], k["y"]) @ W) < 1e-6
            if edge_on:                                                 # a circle seen from the side is a line: take the half that faces the viewer
                i, j = np.argmin(Q[:, :2] @ _dir(Q)), np.argmax(Q[:, :2] @ _dir(Q))
                Q = _front(Q, i, j)
            info = None
            if flat:
                x, y, o = k["x"] @ M.T, k["y"] @ M.T, k["o"] @ M.T
                info = (o[:2], k["r"], x[:2], y[:2], k["a"], k["b"])
            n = len(Q) - 1
            segs.append(np.hstack([Q[:-1], Q[1:]]))
            test.append(segs[-1])
            eps += [1.0 if kind == "l" else 2.0 + 0.012 * k["r"] if k else 4.0] * n
            src += [(key, kind if not edge_on else "p", id(P), j, n, info) for j in range(n)]
        for P, F, nr, sf in curved:                                     # outline of curved surfaces: where the normal is square to the view
            g = nr @ W
            g = np.where(np.abs(g) < 1e-9, 1e-9, g)
            t = F[(g[F].min(axis=1) < 0) & (g[F].max(axis=1) > 0)]
            if not len(t):
                continue
            A, B = [], []
            for tr in t:
                pts = [P[a] + (P[b] - P[a]) * (g[a] / (g[a] - g[b])) for a, b in ((tr[0], tr[1]), (tr[1], tr[2]), (tr[2], tr[0])) if g[a] * g[b] < 0]
                A.append(pts[0])
                B.append(pts[1])
            (na, A), (nb, B) = (_normals(sf, np.array(q), True) for q in (A, B))      # moved from the facet onto the true surface
            A, B = A @ M.T, B @ M.T
            segs.append(np.hstack([A, B]))
            off = 0.5 + 0.012 * _size(sf)                                 # visibility is tested just outside the surface, clear of its own facets
            na, nb = (q @ M.T * np.array([1, 1, 0]) * off for q in (na, nb))
            test.append(np.hstack([A + na, B + nb]))
            eps += [2.0] * len(A)
            src += [(key, "l" if sf.GetType() in (GeomAbs_Cylinder, GeomAbs_Cone) else "s", si, 0, 1, None)] * len(A)
    T, S = np.ascontiguousarray(np.vstack(tris)), np.ascontiguousarray(np.vstack(segs))
    lib = _lib()
    out = np.empty((len(S) * 6 + 1000, 3))
    n = lib.visible(len(T), T, len(S), np.ascontiguousarray(np.vstack(test)), np.array(eps, float), cell, len(out), out)
    assert n >= 0
    vis = out[:n]
    if hidden:
        vis = _complement(vis, len(S))
    return _join(vis, S, src)


def _size(sf):
    t = sf.GetType()
    return sf.Cylinder().Radius() if t == GeomAbs_Cylinder else sf.Sphere().Radius() if t == GeomAbs_Sphere else sf.Torus().MajorRadius() + sf.Torus().MinorRadius() if t == GeomAbs_Torus else 300.0


def _complement(vis, ns):
    r, last = [], {}
    by = {}
    for s, a, b in vis:
        by.setdefault(int(s), []).append((a, b))
    for s in range(ns):
        at = 0
        for a, b in sorted(by.get(s, [])) + [(1, 1)]:
            if a - at > 1e-6:
                r.append((s, at, a))
            at = max(at, b)
    return np.array(r)


def _dir(Q):
    d = Q[len(Q) // 2, :2] - Q[0, :2]
    if np.linalg.norm(d) < 1e-9:
        d = Q[len(Q) // 4, :2] - Q[0, :2]
    return d / max(np.linalg.norm(d), 1e-12)


def _front(Q, i, j):
    i, j = min(i, j), max(i, j)
    A = Q[i:j + 1]
    closed = np.linalg.norm(Q[0] - Q[-1]) < 1e-6
    if not closed:
        return Q
    B = np.vstack([Q[j:], Q[1:i + 1]])
    return A if A[:, 2].mean() > B[:, 2].mean() else B


def _join(vis, S, src):
    """Visible pieces back into whole lines, arcs and polylines."""
    out, runs, loose = {}, {}, {}
    for s, a, b in vis:
        s = int(s)
        key, kind, pid, j, n, info = src[s]
        p, q = S[s, :2], S[s, 3:5]
        if kind in ("l", "s"):
            A, B = p + (q - p) * a, p + (q - p) * b
            if kind == "l":
                out.setdefault(key, []).append(("l", tuple(A), tuple(B)))
            else:
                loose.setdefault((key, pid), []).append((tuple(A), tuple(B)))     # solid by solid, so outlines behind each other do not get mixed
            continue
        runs.setdefault((key, pid, kind, n), []).append((j + a, j + b, p, q, info, j))
    for (key, pid, kind, n), rs in runs.items():
        rs.sort(key=lambda r: r[0])
        grp = [[rs[0]]]
        for r in rs[1:]:
            (grp[-1].append(r) if r[0] - grp[-1][-1][1] < 1e-6 else grp.append([r]))
        info = rs[0][4]
        if info is not None:
            o, r, x, y, a, b = info
            whole = b - a > 2 * math.pi - 1e-6
            if whole and len(grp) > 1 and grp[0][0][0] < 1e-9 and grp[-1][-1][1] > n - 1e-9:       # the start point falls inside a visible run
                g0 = grp.pop(0)
                grp[-1] += [(u + n, v + n, *w) for u, v, *w in g0]
            for g in grp:
                t0, t1 = a + (b - a) * g[0][0] / n, a + (b - a) * g[-1][1] / n
                if whole and t1 - t0 > 2 * math.pi - 1e-6:
                    out.setdefault(key, []).append(("c", tuple(o), r))
                else:
                    e = lambda t: math.degrees(math.atan2(*(math.cos(t) * x + math.sin(t) * y)[::-1]))
                    d0, d1 = e(t0), e(t1)
                    if x[0] * y[1] - x[1] * y[0] < 0:
                        d0, d1 = d1, d0
                    out.setdefault(key, []).append(("a", tuple(o), r, d0 % 360, d1 % 360))
            continue
        for g in grp:
            pts = [tuple(g[0][2] + (g[0][3] - g[0][2]) * (g[0][0] - g[0][5]))] + [tuple(r[2] + (r[3] - r[2]) * (r[1] - r[5])) for r in g]
            out.setdefault(key, []).append(("p", simplify(pts)))
    for (key, _), ss in loose.items():
        for pts in chain(ss):
            pts = simplify(pts)
            out.setdefault(key, []).append(("l", pts[0], pts[1]) if len(pts) == 2 else ("p", pts))
    return {k: dedupe(v) for k, v in out.items()}


def chain(ss, tol=0.6):
    """Join loose segments end to end."""
    q = lambda p: (round(p[0] / tol), round(p[1] / tol))
    ss = list({tuple(sorted((tuple(round(c, 1) for c in a), tuple(round(c, 1) for c in b)))): (a, b) for a, b in ss}.values())      # the same outline twice counts once
    ends = {}
    for i, (a, b) in enumerate(ss):
        ends.setdefault(q(a), []).append(i)
        ends.setdefault(q(b), []).append(i)
    used, out = [False] * len(ss), []
    for i in range(len(ss)):
        if used[i]:
            continue
        used[i] = True
        pts = list(ss[i])
        for back in (False, True):
            if back:
                pts.reverse()
            while True:
                k = q(pts[-1])
                nx = next((j for dx in (0, 1, -1) for dy in (0, 1, -1) for j in ends.get((k[0] + dx, k[1] + dy), ()) if not used[j]), None)
                if nx is None:
                    break
                used[nx] = True
                a, b = ss[nx]
                pts.append(b if math.dist(a, pts[-1]) < math.dist(b, pts[-1]) else a)
        out.append(pts)
    return out


def simplify(pts, tol=0.4):
    """Drop points that lie on a straight line between their neighbours."""
    if len(pts) < 3:
        return pts
    keep = [0, len(pts) - 1]
    st = [(0, len(pts) - 1)]
    while st:
        a, b = st.pop()
        (x0, y0), (x1, y1) = pts[a], pts[b]
        L = math.hypot(x1 - x0, y1 - y0)
        best, k = tol, None
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / L if L > 1e-9 else math.hypot(x - x0, y - y0)
            if d > best:
                best, k = d, i
        if k is not None:
            keep.append(k)
            st += [(a, k), (k, b)]
    return [pts[i] for i in sorted(keep)]


def dedupe(es):
    """Lines on top of each other are drawn once: joins collinear overlapping lines."""
    rest, by = [], {}
    seen = set()
    for e in es:
        if e[0] != "l":
            if e[0] == "p":
                q = e[1]
                k = ("p", *sorted((round(x), round(y)) for x, y in (q[0], q[-1])), round(sum(math.dist(a, b) for a, b in zip(q, q[1:]))))
            else:
                k = (e[0], round(e[1][0]), round(e[1][1]), *(round(x) for x in e[2:]))
            if k not in seen:
                seen.add(k)
                rest.append(e)
            continue
        (x0, y0), (x1, y1) = e[1], e[2]
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 0.5:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        if ux < -1e-9 or (abs(ux) < 1e-9 and uy < 0):
            ux, uy = -ux, -uy
        c = -uy * x0 + ux * y0
        t = sorted((ux * x0 + uy * y0, ux * x1 + uy * y1))
        by.setdefault((round(ux, 4), round(uy, 4), round(c / 0.5)), []).append((*t, ux, uy, c))
    for g in by.values():
        g.sort()
        cur = list(g[0])
        for t in g[1:]:
            if t[0] <= cur[1] + 0.5:
                cur[1] = max(cur[1], t[1])
            else:
                rest.append(_line(cur))
                cur = list(t)
        rest.append(_line(cur))
    return rest


def _line(t):
    a, b, ux, uy, c = t
    return ("l", (ux * a - uy * c, uy * a + ux * c), (ux * b - uy * c, uy * b + ux * c))


def clip(es, x0, y0, x1, y1):
    """Keep what is inside the box; curves that cross it become polylines."""
    out = []
    ins = lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1
    for e in es:
        if e[0] == "l":
            s = seg(e[1], e[2], x0, y0, x1, y1)
            if s:
                out.append(("l", *s))
            continue
        if e[0] == "p":
            pts = e[1]
        else:
            a0, a1 = (0, 360) if e[0] == "c" else (e[3], e[3] + ((e[4] - e[3]) % 360 or 360))
            o, r = e[1], e[2]
            if x0 <= o[0] - r and o[0] + r <= x1 and y0 <= o[1] - r and o[1] + r <= y1:
                out.append(e)
                continue
            n = max(4, int((a1 - a0) / 6))
            pts = [(o[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), o[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
        cur = []
        for p, q in zip(pts, pts[1:]):
            s = seg(p, q, x0, y0, x1, y1)
            if not s:
                if len(cur) > 1:
                    out.append(("p", cur))
                cur = []
                continue
            if not cur:
                cur = [s[0]]
            cur.append(s[1])
            if not ins(q):
                out.append(("p", cur))
                cur = []
        if len(cur) > 1:
            out.append(("p", cur))
    return out


def seg(p, q, x0, y0, x1, y1):
    t0, t1, dx, dy = 0.0, 1.0, q[0] - p[0], q[1] - p[1]
    for a, b in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(a) < 1e-12:
            if b < 0:
                return None
            continue
        r = b / a
        if a < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
    if t0 >= t1:
        return None
    return (p[0] + t0 * dx, p[1] + t0 * dy), (p[0] + t1 * dx, p[1] + t1 * dy)
