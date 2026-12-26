"""The S2 system model as a compact mesh for the 3D view of the app.

    python web_mesh.py            writes ../../src/assets/plant_mesh.zip (mesh.bin and mesh.json)

Every part keeps its name, group, tag and colour, so the app can select, hide, section and measure real items. Vertices are
kept apart between CAD faces: edges stay sharp and curved faces shade smoothly. Positions are whole millimetres or finer.
"""
import json
import os
import sys
import zipfile

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

import plant as P

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(P.HERE, "..", "..", "src", "assets", "plant_mesh.zip")


def tessellate(shape):
    """Triangles of one solid, with vertices shared only inside a face."""
    bb = shape.BoundingBox(); size = max(bb.xlen, bb.ylen, bb.zlen)
    lin, ang = (3.0, 0.62) if size < 260 else (6.0, 0.52) if size < 900 else (10.0, 0.42)
    w = shape.wrapped
    BRepTools.Clean_s(w)
    BRepMesh_IncrementalMesh(w, lin, False, ang, True)
    ex, V, F, n = TopExp_Explorer(w, TopAbs_FACE), [], [], 0
    while ex.More():
        f = TopoDS.Face_s(ex.Current()); loc = TopLoc_Location(); tr = BRep_Tool.Triangulation_s(f, loc)
        if tr is not None:
            t = loc.Transformation(); rev = f.Orientation() == TopAbs_REVERSED
            for i in range(1, tr.NbNodes() + 1):
                p = tr.Node(i).Transformed(t); V.append((p.X(), p.Y(), p.Z()))
            for i in range(1, tr.NbTriangles() + 1):
                a, b, c = tr.Triangle(i).Get()
                F.append((n + a - 1, n + c - 1, n + b - 1) if rev else (n + a - 1, n + b - 1, n + c - 1))
            n += tr.NbNodes()
        ex.Next()
    return np.array(V, float).reshape(-1, 3), np.array(F, int).reshape(-1, 3)


def split16(a):
    """Low bytes, then high bytes: neighbouring values differ little, so this packs much better."""
    a = a.astype("<u2"); return (a & 255).astype("u1").tobytes() + (a >> 8).astype("u1").tobytes()


def zigzag(a):
    d = np.diff(np.concatenate([[0], a.astype(np.int64)])); d = ((d + 32768) % 65536) - 32768
    return ((d << 1) ^ (d >> 63)) & 0xFFFF


def main():
    pl = P.build(P.TANK)
    blob, parts, tris, verts = bytearray(), [], 0, 0
    for p in pl.parts:
        chunks, V0, F0, n = [], [], [], 0
        for s in p.shapes:
            v, f = tessellate(s)
            if n + len(v) > 65000:
                chunks.append((V0, F0)); V0, F0, n = [], [], 0
            V0.append(v); F0.append(f + n); n += len(v)
        chunks.append((V0, F0))
        for vs, fs in chunks:
            v, f = np.vstack(vs), np.vstack(fs)
            lo, hi = v.min(0), v.max(0); k = max((hi - lo).max() / 65535, 1 / 16)
            q = np.round((v - lo) / k).astype(np.int64)
            rec = dict(n=p.name, g=p.group, t=p.tag, c="%02x%02x%02x" % tuple(round(255 * x) for x in p.colour), new=int(p.new), o=[round(float(x), 3) for x in lo], k=float(k), nv=len(v), nf=len(f), at=len(blob))
            for a in range(3):
                blob += split16(zigzag(q[:, a]))
            blob += split16(zigzag(f.reshape(-1)))
            parts.append(rec); tris += len(f); verts += len(v)
    lines = {no: dict(service=l.service, nps=l.nps, sch=l.sch, cls=l.cls, frm=l.frm, to=l.to, insul=l.insul, L=round(l.length / 1000, 2), od=l.od, pts=[[round(c, 1) for c in (q.x, q.y, q.z)] for q in l.pts]) for no, l in pl.lines.items()}
    info = dict(parts=parts, lines=lines, pos=dict(whru=P.WH, e01a=P.E1A, e01b=P.E1B, e03=P.E3, tk=P.TK, regen=P.REGEN, pump=dict(x=P.PUMP_X, a=P.PA_Y, b=P.PB_Y, z=P.SH_Z)), tris=tris, verts=verts, units="mm, X east, Y north, Z up")
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in (("mesh.json", json.dumps(info, separators=(",", ":"))), ("mesh.bin", bytes(blob))):
            zi = zipfile.ZipInfo(name, (2026, 12, 26, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED; z.writestr(zi, data)
    big = sorted(parts, key=lambda r: -r["nf"])[:12]
    print(f"{len(parts)} parts, {tris:,} triangles, {verts:,} vertices, {len(blob) / 1e6:.2f} MB raw, {os.path.getsize(OUT) / 1e6:.2f} MB zipped")
    print("largest:", [(r["n"][:44], r["nf"]) for r in big])


if __name__ == "__main__":
    main()
