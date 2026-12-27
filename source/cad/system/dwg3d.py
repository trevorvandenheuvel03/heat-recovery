"""3D DXF of the system model: one closed MESH per solid, on layers, in plant coordinates (mm). dxf2dwg.mjs turns it into a DWG."""
import os
import sys

import ezdxf
from ezdxf import colors
from ezdxf.render import MeshBuilder

LAYER = {"WHRU": "3D-WHRU", "DUCT": "3D-DUCT-STACK", "E-01": "3D-EXCH-E01", "E-03": "3D-EXCH-E03", "PUMPS": "3D-PUMPS", "TANK": "3D-TANK-TK01", "PIPING-OIL": "3D-PIPE-HOT-OIL", "PIPING-AMINE": "3D-PIPE-AMINE", "PIPING-GAS": "3D-PIPE-GAS", "STEEL": "3D-STEEL", "CONCRETE": "3D-FOUNDATIONS", "EXISTING": "3D-EXISTING"}
ACI = {"WHRU": 8, "DUCT": 253, "E-01": 254, "E-03": 254, "PUMPS": 150, "TANK": 254, "PIPING-OIL": 30, "PIPING-AMINE": 152, "PIPING-GAS": 50, "STEEL": 251, "CONCRETE": 9, "EXISTING": 9}


def merge(verts, tris):
    """Join triangles that lie in one plane, face by face, so flat faces and pipe facets show no diagonals."""
    import numpy as np
    P = np.array(verts)
    n = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
    ln = np.linalg.norm(n, axis=1)
    keep = ln > 1e-9
    tris, n = tris[keep], n[keep] / ln[keep][:, None]
    edge = {}
    for i, t in enumerate(tris):
        for k in range(3):
            edge.setdefault((min(t[k], t[(k + 1) % 3]), max(t[k], t[(k + 1) % 3])), []).append(i)
    par = list(range(len(tris)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for (a, b), fs in edge.items():
        if len(fs) == 2 and n[fs[0]].dot(n[fs[1]]) > 0.999999 and abs((P[tris[fs[1]][0]] - P[tris[fs[0]][0]]).dot(n[fs[0]])) < 0.01:
            par[find(fs[0])] = find(fs[1])
    grp = {}
    for i in range(len(tris)):
        grp.setdefault(find(i), []).append(i)
    out = []
    for fs in grp.values():
        if len(fs) == 1:
            out.append(tuple(tris[fs[0]]))
            continue
        nxt, ok = {}, True
        inner = {}
        for i in fs:
            t = tris[i]
            for k in range(3):
                inner[(t[k], t[(k + 1) % 3])] = 1
        for a, b in inner:
            if (b, a) not in inner:
                if a in nxt:
                    ok = False
                nxt[a] = b
        if ok and nxt:
            s = next(iter(nxt))
            loop, c = [s], nxt[s]
            while c != s and len(loop) <= len(nxt):
                loop.append(c)
                c = nxt[c]
            ok = c == s and len(loop) == len(nxt)
        if ok and len(loop) <= 64:
            out.append(tuple(loop))
        else:                                                # plate with holes: keep the triangles
            out += [tuple(tris[i]) for i in fs]
    return out


def weld(verts, tris, tol=1e-4):
    import numpy as np
    P = np.array([(p.x, p.y, p.z) for p in verts])
    key = np.round(P / 0.01).astype(np.int64)
    u, idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    T = inv.ravel()[np.array(tris)]
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
    return P[idx], T


def closed(faces):
    e = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            e[(a, b)] = e.get((a, b), 0) + 1
    return all(v == 1 and e.get((b, a)) == 1 for (a, b), v in e.items())


def write(parts, path, tol=4.0, ang=0.45):
    doc = ezdxf.new("R2018")                                           # no visual styles: fewer objects for AutoCAD to check
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    doc.header["$DIMSTYLE"] = "Standard"
    for g, l in LAYER.items():
        doc.layers.add(l, color=ACI[g])
    msp = doc.modelspace()
    n, nf, op = 0, 0, []
    for p in parts:
        for s in p.shapes:
            for k in (1, 0.7, 0.5, 0.3):                         # a finer mesh if the first one does not close
                P, T = weld(*s.copy().tessellate(tol * k, ang * k)) if k < 1 else weld(*s.tessellate(tol, ang))
                F = merge(P, T)
                if closed(F):
                    break
            m = msp.add_mesh(dxfattribs={"layer": LAYER[p.group], "true_color": colors.rgb2int(tuple(int(255 * c) for c in p.colour))})
            with m.edit_data() as d:
                d.vertices = [tuple(float(a) for a in q) for q in P]
                d.faces = [[int(i) for i in f] for f in F]
            n += 1
            nf += len(F)
            if not closed(F):
                op.append(p.name)
    vp = doc.viewports.get("*Active")[0]
    vp.dxf.direction = (-1, -1.3, 0.9)
    vp.dxf.target = (-26000, 2000, 4000)
    vp.dxf.height = 60000
    doc.saveas(path)
    return n, nf, op


def mesh_of(shape, tol, ang):
    for k in (1, 0.7, 0.5, 0.3):
        P, T = weld(*(shape.copy() if k < 1 else shape).tessellate(tol * k, ang * k))
        F = merge(P, T)
        if closed(F):
            break
    return P, F


def write_equipment(parts, inst, path, target, height):
    """One exchanger or the coil with its internals. Repeated parts (tubes, baffles, studs) are blocks, so AutoCAD can count them."""
    doc = ezdxf.new("R2018")                                           # no visual styles: fewer objects for AutoCAD to check
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"], doc.header["$MEASUREMENT"], doc.header["$DIMSTYLE"] = 4, 1, "Standard"
    msp = doc.modelspace()
    names, n, op, blocks = {}, 0, [], {}

    def lay(t):
        """A layer for each kind of part, named like the part."""
        k = "3D-" + "".join(c if c.isalnum() else "-" for c in t.split(",")[0].upper()).strip("-")
        while "--" in k:
            k = k.replace("--", "-")
        if k not in names:
            names[k] = doc.layers.add(k, color=8)
        return k

    def put(sp, shape, layer, colour):
        # shells are drawn round, tubes and bends with 12 sides, the 8-sided holes of a tubesheet keep the file small
        many, small = len(shape.Faces()) > 100, any(w in layer for w in ("TUBE", "BEND", "FIN", "ROD", "STUD", "STUB")) and "SHEET" not in layer
        P, F = mesh_of(shape, 3.0 if many else 1.5 if small else 1.0, 0.8 if many else 0.53 if small else 0.2)
        m = sp.add_mesh(dxfattribs={"layer": layer, "true_color": colors.rgb2int(tuple(int(255 * c) for c in colour))})
        with m.edit_data() as d:
            d.vertices = [tuple(float(a) for a in q) for q in P]
            d.faces = [[int(i) for i in f] for f in F]
        if not closed(F):
            op.append(layer)
        return len(F)

    for p in parts:
        for s in p.shapes:
            put(msp, s, lay(p.name), p.colour)
            n += 1
    for _, nm, shape, locs, colour in inst:
        k = lay(nm)
        b = k[3:]
        i = 2
        while b in blocks:
            b = f"{k[3:]}-{i}"
            i += 1
        blk = doc.blocks.new(b)
        put(blk, shape, k, colour)
        blocks[b] = len(locs)
        for q in locs:
            t = q.toTuple()
            assert max(abs(a) for a in t[1]) < 1e-9, nm                 # repeated parts are only moved, never turned
            msp.add_blockref(b, t[0], dxfattribs={"layer": k})
            n += 1
    vp = doc.viewports.get("*Active")[0]
    vp.dxf.direction, vp.dxf.target, vp.dxf.height = (-1, -1.3, 0.9), target, height
    doc.saveas(path)
    return n, op, blocks


def equipment(out):
    """3D DXF of E-01, E-03 and the coil. AutoCAD for Mac cannot import STEP, so these are its way in."""
    import build3d as B
    import plant as P
    rep = {}
    for tag, M, nm in (("E-01", P.M1, "HR-E01 Amine Reboiler 3D"), ("E-03", P.M3, "HR-E03 Inlet Gas Preheater 3D")):
        parts, inst, _ = B.exchanger_detail(M, tag, tag)
        rep[nm] = write_equipment(parts, inst, os.path.join(out, nm + ".dxf"), (3000, 0, 0), 5200)
    parts, inst = B.whru_detail()
    rep["HR-WHRU Exhaust Coil 3D"] = write_equipment(parts, inst, os.path.join(out, "HR-WHRU Exhaust Coil 3D.dxf"), (0, 0, 0), 6500)
    return rep


if __name__ == "__main__":
    import plant as P
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(P.HERE, "out")
    f = os.path.join(out, "HR-S2 System Model 3D.dxf")
    n, nf, op = write(P.build(P.TANK).parts, f)
    print(n, "meshes", nf, "faces,", len(op), "not closed", sorted(set(op))[:12], round(os.path.getsize(f) / 1e6, 1), "MB")
