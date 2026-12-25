"""Cached 2D projections of the plant model, by layer."""
import hashlib
import os
import pickle

import hlr
import plant as P

CACHE = os.environ.get("HLR_CACHE", "/tmp/hlr_cache")
os.makedirs(CACHE, exist_ok=True)
STAMP = hashlib.sha1(b"".join(open(os.path.join(P.HERE, f), "rb").read() for f in ("plant.py", "solids.py", "basis.json", "hlr.py", "visible.c"))).hexdigest()[:12]
LAYER = {"WHRU": "EQUIPMENT", "E-01": "EQUIPMENT", "E-03": "EQUIPMENT", "PUMPS": "EQUIPMENT", "TANK": "EQUIPMENT", "DUCT": "DUCT", "PIPING-AMINE": "PIPE-AMINE", "PIPING-GAS": "PIPE-GAS", "STEEL": "STEEL", "CONCRETE": "FOUNDATIONS", "EXISTING": "EXISTING"}
_pl = None


def plant():
    global _pl
    if _pl is None:
        _pl = P.build(P.TANK)
    return _pl


def layer(p):
    if " valves" in p.name:
        return "VALVES"
    if p.group == "PIPING-OIL":
        return "PIPE-HOT-OIL-SUPPLY" if p.tag in ("HO-101", "HO-102", "HO-108") else "PIPE-HOT-OIL-RETURN"
    return LAYER[p.group]


def get(name, look, right, box=None, skip=(), hidden=False):
    """Edges by layer. box: (x0, y0, z0, x1, y1, z1) picks the solids that take part; skip: words in part names to leave out."""
    k = hashlib.sha1(repr((STAMP, look, right, box, skip, hidden)).encode()).hexdigest()[:16]
    f = os.path.join(CACHE, f"{name}_{k}.pkl")
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    items = []
    for p in plant().parts:
        if any(w in p.name for w in skip):
            continue
        for s in p.shapes:
            if box:
                b = s.BoundingBox()
                if b.xmax < box[0] or b.xmin > box[3] or b.ymax < box[1] or b.ymin > box[4] or b.zmax < box[2] or b.zmin > box[5]:
                    continue
            items.append((layer(p), s))
    r = hlr.view(items, look, right, hidden=hidden)
    pickle.dump(r, open(f, "wb"))
    return r
