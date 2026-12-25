"""Writes the 3D CAD files: the whole system, and E-01, E-03 and the WHRU coil with their internals."""
import json
import os
import sys

import plant as P
import step
from solids import *

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(P.HERE, "out")
os.makedirs(OUT, exist_ok=True)


def exchanger_detail(M, tag, group):
    ex = Exchanger(M).external().internals()
    parts = [Part(f"{tag} {n[0].lower() + n[1:]}", group, [s], COL[c], True, tag) for n, s, c in ex.parts]
    loc = lambda x, y, z: cq.Location(V(x, y, z))
    inst = [(group, f"{tag} tube, 3/4 in. OD x 2.11 mm", ex.tube, [loc(0, a, b) for a, b in ex.tube_pts], COL["tube"])]
    for i, (s, xs) in enumerate(ex.baffles):
        nm = "support plate" if M["cut"] == "vertical" else ("baffle, cut up" if i == 0 else "baffle, cut down")
        inst.append((group, f"{tag} {nm}", s, [loc(x, 0, 0) for x in xs], COL["oil_r"]))
    inst.append((group, f"{tag} tie rod", ex.rod, [loc(0, a, b) for a, b in ex.rods], COL["steel"]))
    by = {}
    for p, L, r in ex.studs:
        by.setdefault((round(L, 3), r), []).append(p)
    for (L, r), ps in by.items():
        nm = next(k["nm"] for k in M["studs"].values() if abs(k["d"] / 2 - r) < 1e-6)
        inst.append((group, f"{tag} body flange stud, {nm} in.", cyl(r, L, V(0, 0, 0), X), [loc(p.x, p.y, p.z) for p in ps], COL["valve"]))
    return parts, inst, ex


def whru_detail():
    pl = P.Plant(True)
    P.whru(pl)
    parts = [p for p in pl.parts if p.group == "WHRU" and not any(k in p.name for k in ("finned tubes", "fins,"))]
    C, W = P.MW, P.WH
    x1 = W["x"] - (C["rows"] - 1) * C["rowP"] / 2
    y0, z0 = W["y"] - C["L"] / 2, W["z"] - C["W"] / 2
    pts = [(x1 + j * C["rowP"], z0 + (i + 0.5) * C["pitch"] + (C["pitch"] / 4 if j % 2 else -C["pitch"] / 4)) for i in range(C["nT"]) for j in range(C["rows"])]
    ro, ri = C["dOut"] / 2, C["dIn"] / 2
    tube_ = tube(ro, ri, (0, 0, 0), (0, C["L"] + 260, 0))
    inst = [("WHRU", "Finned tube, 2 in. OD x 3.05 mm", tube_, [cq.Location(V(x, y0 - 130, z)) for x, z in pts], COL["tube"]),
            ("WHRU", "Fins, 19.1 mm high, 4 per inch, shown as an envelope", tube(C["finOd"] / 2, ro + 0.05, (0, 0, 0), (0, C["L"], 0)), [cq.Location(V(x, y0, z)) for x, z in pts], COL["flange"])]
    # put the coil centre at the origin of its own file
    T = cq.Location(V(-W["x"], -W["y"], -W["z"]))
    parts = [Part(p.name, p.group, [s.moved(T) for s in p.shapes], p.colour, True, p.tag) for p in parts]
    return parts, [(g, n, s, [T * l for l in ls], c) for g, n, s, ls, c in inst]


if __name__ == "__main__":
    rep = {}
    pl = P.build(P.TANK)
    f = os.path.join(OUT, "HR-S2 System Model.step")
    step.write(f, "S2 heat recovery system", pl.parts)
    rep["system"] = dict(step.read(f), mb=os.path.getsize(f) / 1e6, wrote=sum(len(p.shapes) for p in pl.parts), vol=sum(s.Volume() for p in pl.parts for s in p.shapes) / 1e9)
    for tag, M, nm in (("E-01", P.M1, "HR-E01 Amine Reboiler"), ("E-03", P.M3, "HR-E03 Inlet Gas Preheater")):
        parts, inst, ex = exchanger_detail(M, tag, tag)
        f = os.path.join(OUT, nm + ".step")
        step.write(f, nm[3:], parts, inst, groups=False)
        rep[tag] = dict(step.read(f), mb=os.path.getsize(f) / 1e6, wrote=len(parts) + sum(len(i[3]) for i in inst), studs=ex.stud_spec)
    parts, inst = whru_detail()
    f = os.path.join(OUT, "HR-WHRU Exhaust Coil.step")
    step.write(f, "WHRU exhaust coil", parts, inst, groups=False)
    rep["WHRU"] = dict(step.read(f), mb=os.path.getsize(f) / 1e6, wrote=sum(len(p.shapes) for p in parts) + sum(len(i[3]) for i in inst))
    json.dump(rep, open(os.path.join(OUT, "report.json"), "w"), indent=1, default=str)
    for k, v in rep.items():
        print(k, v)
