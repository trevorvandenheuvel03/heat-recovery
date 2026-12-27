"""Shaded pictures of the 3D model: whole system, reboiler and pumps, WHRU, inlet gas preheater.   python3 shots.py out_dir"""
import sys

import plant as P
from render import Scene

out = sys.argv[1]
pl = P.build(P.TANK)
G = (-66500, -27000, 11500, 34500)
sc = Scene(pl.parts, 3.0, hide=("foundation",), ground=G)
V = [("system", (2400, 1500), (-27500, 3500, 7200), (0.72, 1.0, -0.62), 24300),
     ("reboiler", (2000, 1300), (-14800, -17600, 4300), (0.75, 1.0, -0.5), 7400)]
for n, size, t, d, k in V:
    sc.shot(f"{out}/{n}.png", size, t, d, k)
sc = Scene(pl.parts, 3.0, hide=("foundation", "pipe rack", "heater, fired", "cooler (existing)"), ground=G)
V = [("whru", (2000, 1300), (-31800, 25200, 9300), (0.8, 1.0, -0.45), 12800),
     ("preheater", (2000, 1300), (-49300, 8800, 3400), (0.7, 1.0, -0.6), 7200)]
for n, size, t, d, k in V:
    sc.shot(f"{out}/{n}.png", size, t, d, k)
