"""Views cut from the A1 sheets for the report, with lettering, symbols and lines enlarged so they read on letter paper.

python3 report_views.py <folder with the 2D DXF sheets> <out folder> [name ...]      needs ezdxf, pymupdf and Pillow

The linework is that of the drawing: only text height, symbol size, dimension text and line weight change. Labels that would
run into each other at the larger size are moved or shortened in VIEWS and SETS below; what still touches is printed.
"""
import math
import os
import sys

import ezdxf
from ezdxf.enums import TextEntityAlignment as A
from ezdxf.math import Vec3

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet import H, RGB, W

PAPER_H = 1.72                  # cap height on paper, mm: about 7 point type
WIDTHS = {c: 0.278 for c in "ijl.,:;'|! "} | {c: 0.333 for c in "ft-()r"} | {c: 0.722 for c in "ABCDEHKNRSUXYwV&"} | {c: 0.833 for c in "Mm"} | {c: 0.944 for c in "W"} | {c: 0.778 for c in "GOQ"} | {"I": 0.278, "J": 0.5, "/": 0.278, "%": 0.889, "°": 0.4, "FTLZP"[0]: 0.611, "T": 0.611, "L": 0.556, "Z": 0.611, "P": 0.667}


def width(s, h):
    """Width of a line of Arial with cap height h."""
    return sum(WIDTHS.get(c, 0.556) for c in s.replace("%%d", "°").replace("%%c", "O")) * h / 0.716


def _cross(x0, y0, x1, y1, a, b, c, d):
    """Does the segment pass through the box."""
    t0, t1, dx, dy = 0.0, 1.0, x1 - x0, y1 - y0
    for p, q in ((-dx, x0 - a), (dx, c - x0), (-dy, y0 - b), (dy, d - y0)):
        if abs(p) < 1e-9:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
    return t1 - t0 > 1e-6


class View:
    def __init__(self, path, win, inches, h=PAPER_H, edits=None, drop=(), masks=True, lw=None, dim=1.0, keep=None, power=0.5, sym=1.0, hide=(), extra=(), cut=(), quiet=(), kill=(), without=(), dims=None):
        self.win, self.inches, self.edits, self.masks, self.keep = win, inches, dict(edits or {}), masks, keep
        self.doc = ezdxf.readfile(path)
        self.m = self.doc.modelspace()
        frame = []
        for e in self.m.query("LWPOLYLINE POLYLINE"):
            if e.dxf.layer == "BORDER":
                q = [tuple(v)[:2] for v in e.get_points("xy")] if e.dxftype() == "LWPOLYLINE" else [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
                frame.append((min(a for a, _ in q), min(b for _, b in q), max(a for a, _ in q)))
        x0, y0, x1 = max(frame, key=lambda t: t[2] - t[0])
        self.S, self.o = (x1 - x0) / W, (x0, y0)
        self.scale = inches * 25.4 / (win[2] - win[0])            # paper mm per sheet mm
        self.lw = lw or max(1.0, 0.8 / self.scale)
        self.h, self.power, self.dimk, self.sym = h, power, dim, sym
        self.drop, self.hide, self.quiet = set(drop), set(hide), set(quiet)
        self.moves = dict(dims or {})                             # dimension text -> (dx, dy of its line in mm, text height factor, dx, dy of the text), or None to leave it out
        self.top = []                                             # drawn last, over everything else
        self.boxes = []                                           # every line of lettering, for clashes()
        for x0, y0, x1, y1 in cut:                                # a neighbouring part of the sheet inside the window
            self.top.append(("mask", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
            for e in list(self.m.query("TEXT CIRCLE")):
                x, y = self.s(self._at(e) if e.dxftype() == "TEXT" else e.dxf.center)
                if x0 < x < x1 and y0 < y < y1:
                    self.m.delete_entity(e)
        for e in [q for q in self.m if q.dxf.layer in without or q.dxf.layer == "BORDER"]:
            self.m.delete_entity(e)
        for e in list(self.m.query("LINE LWPOLYLINE CIRCLE SOLID")) if kill else ():      # leaders of labels that are dropped
            q = ([self.s(v) for v in e.get_points("xy")] if e.dxftype() == "LWPOLYLINE" else [self.s(e.dxf.center)] if e.dxftype() == "CIRCLE"
                 else [self.s(e.dxf.start), self.s(e.dxf.end)] if e.dxftype() == "LINE" else [self.s(e.dxf.vtx0)])
            if e.dxf.layer in ("DIMENSIONS", "TEXT", "LEADERS") and any(all(a - .1 <= x <= c + .1 and b - .1 <= y <= d + .1 for x, y in q) for a, b, c, d in kill):
                self.m.delete_entity(e)
        self._symbols()
        self._texts()
        self._dims()
        for x, y, h, t, *o in extra:                              # values taken from the tables of the same sheet
            al, rot = (o + [None, 0])[:2] if len(o) < 2 else o[:2]
            e = self.m.add_text(t, height=h, rotation=rot or 0, dxfattribs=dict(layer="TEXT", style="HR" if "HR" in self.doc.styles else "Standard"))
            e.set_placement(self.p(x, y), align=al or A.CENTER)
            self._put(e, x, y, self.height(h), t, masks)
        self._finish()

    # ---- sheet millimetres and back
    def s(self, p):
        return (p[0] - self.o[0]) / self.S, (p[1] - self.o[1]) / self.S

    def p(self, x, y):
        return self.o[0] + x * self.S, self.o[1] + y * self.S

    def inside(self, x, y, pad=0):
        a, b, c, d = self.win
        return a - pad <= x <= c + pad and b - pad <= y <= d + pad

    def height(self, h0):
        return max(h0, self.h / self.scale * (h0 / 2.3) ** self.power)

    # ---- balloons, stream diamonds, tie-in hexagons
    def _symbols(self):
        self.held = {}                                            # centre of a symbol -> its growth
        found = []
        for e in list(self.m.query("LWPOLYLINE CIRCLE")):
            t, l = e.dxftype(), e.dxf.layer
            if t == "CIRCLE" and l in ("INSTRUMENTS", "NOZZLES", "TEXT", "DIMENSIONS"):
                c = self.s(e.dxf.center)
                r = e.dxf.radius / self.S
                if 3.0 < r < 5.5:
                    found.append((c, r, "circle", e))
            elif t == "LWPOLYLINE" and e.closed:
                q = [self.s(v) for v in e.get_points("xy")]
                c = (sum(a for a, _ in q) / len(q), sum(b for _, b in q) / len(q))
                r = max(math.dist(c, a) for a in q)
                if l == "TEXT" and len(q) == 4 and 3 < r < 4.5:
                    found.append((c, r, "diamond", e))
                elif l == "TIE-IN" and len(q) == 6 and r < 6.5:
                    found.append((c, r, "hexagon", e))
        for c, r, kind, e in found:
            if not self.inside(*c, 6):
                continue
            inner = [t for t in self.m.query("TEXT") if math.dist(self.s(self._at(t)), c) < r * 0.9]
            if not inner:
                continue
            h0 = max(t.dxf.height / self.S for t in inner)
            f = max(1.0, self.height(h0) / h0 * (0.92 if kind != "hexagon" else 0.86) * self.sym)
            ed = next((self.edits[t.dxf.text] for t in inner if t.dxf.text in self.edits), {})
            to = ed.get("dx", 0), ed.get("dy", 0)
            self.held[(round(c[0], 2), round(c[1], 2))] = (f, r, inner, to)
            grow = [e]
            if kind == "circle":                                  # the line across a control-room balloon, the box of a trip
                for x in self.m.query("LINE LWPOLYLINE"):
                    if x.dxf.layer != "INSTRUMENTS":
                        continue
                    q = [self.s(x.dxf.start), self.s(x.dxf.end)] if x.dxftype() == "LINE" else [self.s(v) for v in x.get_points("xy")]
                    if all(math.dist(a, c) < r * 1.62 for a in q) and (x.dxftype() == "LINE" and abs(q[0][1] - c[1]) < 0.01 and abs(q[1][1] - c[1]) < 0.01 or x.dxftype() == "LWPOLYLINE" and x.closed and len(q) == 4):
                        grow.append(x)
            C, D = self.p(*c), self.p(c[0] + to[0], c[1] + to[1])
            box = any(g.dxftype() == "LWPOLYLINE" and g.dxf.layer == "INSTRUMENTS" for g in grow)
            R = r * f + (0.4 * f if box else 0)
            if box:
                pts = [(c[0] + a * R, c[1] + b * R) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            elif kind == "circle":
                pts = [(c[0] + R * math.cos(math.radians(a)), c[1] + R * math.sin(math.radians(a))) for a in range(0, 360, 12)]
            else:
                pts = [(c[0] + (a - c[0]) * f, c[1] + (b - c[1]) * f) for a, b in (self.s(v) for v in e.get_points("xy"))]
            self.top.append(("mask", [(a + to[0], b + to[1]) for a, b in pts]))
            for g in grow:
                g.translate(-C[0], -C[1], 0)
                g.scale(f, f, f)
                g.translate(D[0], D[1], 0)
                self.top.append(("move", g))

    def _at(self, t):
        if t.dxf.hasattr("align_point") and (t.dxf.get("halign", 0) or t.dxf.get("valign", 0)):
            return t.dxf.align_point
        return t.dxf.insert

    # ---- lettering
    def _texts(self):
        T = []
        for t in self.m.query("TEXT"):
            x, y = self.s(self._at(t))
            if not self.inside(x, y) and t.dxf.text not in self.edits:
                self.m.delete_entity(t)                           # nothing outside the view is needed
                continue
            T.append(dict(e=t, x=x, y=y, h=t.dxf.height / self.S, s=t.dxf.text, rot=t.dxf.get("rotation", 0) % 360, al=t.get_align_enum()))
        inner = {id(t): c for c, (f, r, q, to) in self.held.items() for t in q}
        used = {}
        blocks = []                                               # lines of one label keep together
        for t in sorted(T, key=lambda q: (round(q["x"], 1), -q["y"])):
            b = blocks[-1] if blocks else None
            if b and id(t["e"]) not in inner and id(b[-1]["e"]) not in inner and abs(b[-1]["x"] - t["x"]) < 0.06 and b[-1]["al"] == t["al"] and t["rot"] == b[-1]["rot"] == 0 and 0.9 * t["h"] < b[-1]["y"] - t["y"] < 2.35 * max(t["h"], b[-1]["h"]):
                b.append(t)
            else:
                blocks.append([t])
        for b in blocks:
            head = b[0]
            c = inner.get(id(head["e"]))
            k = used[head["s"]] = used.get(head["s"], 0) + 1
            ed = self.edits.get((head["s"], k), self.edits.get(head["s"], {}))
            if head["s"] in self.drop or ed.get("drop"):
                for t in b:
                    self.m.delete_entity(t["e"])
                continue
            if c:
                f, to = self.held[c][0], self.held[c][3]
                for t in b:
                    self._put(t["e"], c[0] + to[0] + (t["x"] - c[0]) * f, c[1] + to[1] + (t["y"] - c[1]) * f, t["h"] * f, t["s"], False)
                continue
            y, lines = head["y"] + ed.get("dy", 0), ed.get("lines")
            H0 = [self.height(t["h"]) * ed.get("k", 1) for t in b]
            if lines:                                             # new wording for the whole label
                for i, s in enumerate(lines):
                    h = H0[min(i, len(H0) - 1)]
                    y -= 1.5 * h if i else 0
                    self._new(b[0]["e"], head["x"] + ed.get("dx", 0), y, h, s, ed)
                for t in b[1:]:
                    self.m.delete_entity(t["e"])
                self.m.delete_entity(b[0]["e"])
                continue
            for i, t in enumerate(b):
                if i:
                    y -= (b[i - 1]["y"] - t["y"]) * H0[i] / t["h"]
                self._put(t["e"], t["x"] + ed.get("dx", 0), y, H0[i], ed.get("text", t["s"]) if i == 0 else t["s"], self.masks, ed)

    def _new(self, e, x, y, h, s, ed):
        n = self.m.add_text(s, height=h * self.S, rotation=e.dxf.get("rotation", 0), dxfattribs=dict(layer=e.dxf.layer, style=e.dxf.get("style", "Standard")))
        n.set_placement(self.p(x, y), align=ed.get("al", e.get_align_enum()))
        self._put(n, x, y, h, s, self.masks, ed)

    def _put(self, e, x, y, h, s, mask, ed=None):
        al = (ed or {}).get("al", e.get_align_enum())
        e.dxf.text, e.dxf.height = s, h * self.S
        if "rot" in (ed or {}):
            e.dxf.rotation = ed["rot"]
        e.set_placement(self.p(x, y), align=al)
        def box(pad):
            w, name = width(s, h), al.name
            a = x - (w if "RIGHT" in name else w / 2 if "CENTER" in name else 0)
            b = y - (h / 2 if name.startswith("MIDDLE") else 0)
            q = [(a - pad, b - pad), (a + w + pad, b - pad), (a + w + pad, b + h + pad), (a - pad, b + h + pad)]
            r = math.radians(e.dxf.get("rotation", 0))
            return [(x + (u - x) * math.cos(r) - (v - y) * math.sin(r), y + (u - x) * math.sin(r) + (v - y) * math.cos(r)) for u, v in q] if r else q
        self.boxes.append((s, box(0), mask))
        if mask:
            self.top.append(("mask", box(0.2 * h)))
        self.top.append(("move", e))

    # ---- dimensions
    def _dims(self):
        f = self.height(2.5) / 2.5 * self.dimk
        seen = {}
        for d in sorted(self.m.query("DIMENSION"), key=lambda d: -d.dxf.defpoint.y):
            x, y = self.s(d.dxf.defpoint)
            q, r = self.s(d.dxf.get("defpoint2", d.dxf.defpoint)), self.s(d.dxf.get("defpoint3", d.dxf.defpoint))
            if not any(self.inside(*a) for a in ((x, y), q, r)) or (round(d.get_measurement()) in self.hide):
                self.m.delete_entity(d)
                continue
            old = [e.dxf.text if e.dxftype() == "TEXT" else e.plain_text() for e in (d.get_geometry_block() or ()) if e.dxftype() in ("TEXT", "MTEXT")]
            to = (0, 0)
            if old:
                d.dxf.text = old[0]                               # the words and rounding of the drawing
                k = seen[old[0]] = seen.get(old[0], 0) + 1
                to = self.moves.get((old[0], k), self.moves.get(old[0], (0, 0)))
                if to is None:
                    self.m.delete_entity(d)
                    continue
                d.dxf.defpoint = d.dxf.defpoint + Vec3(to[0] * self.S, to[1] * self.S)
            o = d.override()
            kt, tx, ty = (tuple(to) + (1, 0, 0)[len(to) - 2:])[2:]
            o["dimtxt"], o["dimasz"], o["dimgap"], o["dimtxsty"] = 2.5 * f * kt, 2.6 * min(f, 1.7), 0.9 * min(f, 1.5), "HR"
            o.render()
            b = d.get_geometry_block()
            if b is not None:
                for e in b:
                    if e.dxf.layer != "Defpoints":
                        e.dxf.layer, e.dxf.color = "DIMENSIONS", 256
                    if (tx or ty) and e.dxftype() in ("TEXT", "MTEXT"):
                        e.translate(tx * self.S, ty * self.S, 0)

    def _finish(self):
        """Masks and lettering go to the end of the drawing order."""
        for kind, x in self.top:
            if kind == "mask":
                q = [self.p(*a) for a in x]
                hatch = self.m.add_hatch(dxfattribs=dict(layer="TEXT", true_color=0xFFFFFF))
                hatch.paths.add_polyline_path(q, is_closed=True)
                hatch.set_solid_fill(rgb=(255, 255, 255))
            else:
                c = x.copy()
                self.m.add_entity(c)
                self.m.delete_entity(x)

    # ---- check
    def clashes(self):
        """Lettering that touches other lettering, linework or the edge of the view."""
        out, B = [], []
        for t, q, mask in self.boxes:
            u, v = [a for a, _ in q], [b for _, b in q]
            B.append((t, min(u), min(v), max(u), max(v), mask))
        for i, (t, a, b, c, d, mask) in enumerate(B):
            if (a < self.win[0] or b < self.win[1] or c > self.win[2] or d > self.win[3]) and c > self.win[0] and a < self.win[2] and d > self.win[1] and b < self.win[3]:
                out.append(f"outside: {t}")
            for t2, a2, b2, c2, d2, m2 in B[i + 1:]:
                if (mask or m2) and min(c, c2) - max(a, a2) > 0.05 and min(d, d2) - max(b, b2) > 0.05:
                    out.append(f"label on label: {t} | {t2}")
        L = []
        for e in self.m.query("LINE LWPOLYLINE CIRCLE"):
            if e.dxf.layer in ("DEFPOINTS",) or e.dxf.layer in self.quiet:
                continue
            if e.dxftype() == "LINE":
                q = [self.s(e.dxf.start), self.s(e.dxf.end)]
            elif e.dxftype() == "CIRCLE":
                (x, y), r = self.s(e.dxf.center), e.dxf.radius / self.S
                q = [(x + r * math.cos(k * math.pi / 12), y + r * math.sin(k * math.pi / 12)) for k in range(25)]
            else:
                q = [self.s(v) for v in e.get_points("xy")]
                q = q + q[:1] if e.closed else q
            L += [(m, n, e.dxf.layer) for m, n in zip(q, q[1:])]
        for t, a, b, c, d, mask in B:
            if mask and self.inside((a + c) / 2, (b + d) / 2):
                hit = {l for (x0, y0), (x1, y1), l in L if l not in ("GRID", "BORDER") and _cross(x0, y0, x1, y1, a, b, c, d)}
                if hit:
                    out.append(f"label on line: {t} ({', '.join(sorted(hit))})")
        return out

    # ---- picture
    def pdf(self):
        from ezdxf.addons.drawing import Frontend, RenderContext, config, layout, pymupdf
        from ezdxf.fonts import fonts
        fonts.font_manager.add_synonyms({"arial.ttf": "LiberationSans-Regular.ttf"})
        for y in self.doc.layers:
            if y.dxf.name in RGB:
                y.rgb = RGB[y.dxf.name]
        b = pymupdf.PyMuPdfBackend()
        cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE, lineweight_policy=config.LineweightPolicy.ABSOLUTE, min_lineweight=0.12 * self.lw, lineweight_scaling=self.lw, custom_fg_color="#000000")
        Frontend(RenderContext(self.doc), b, config=cfg).draw_layout(self.m)
        from ezdxf.math import BoundingBox2d
        return b.get_pdf_bytes(layout.Page(W, H, layout.Units.mm, layout.Margins.all(0)), settings=layout.Settings(fit_page=True), render_box=BoundingBox2d([self.p(0, 0), self.p(W, H)]))

    def png(self, out, dpi=330, colors=96):
        """Picture of the window at a paper resolution of dpi."""
        import fitz
        from PIL import Image
        pg = fitz.open("pdf", self.pdf())[0]
        k = 72 / 25.4
        a, b, c, d = self.win
        x = pg.get_pixmap(clip=fitz.Rect(a * k, (H - d) * k, c * k, (H - b) * k), dpi=round(dpi * self.scale), colorspace="rgb")
        im = Image.frombytes("RGB", (x.width, x.height), x.samples)
        if colors:
            im = im.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        im.save(out, dpi=(dpi, dpi))
        return im.size


D = dict(drop=True)
L, Rt, C = A.LEFT, A.RIGHT, A.CENTER

# name: (sheet, window in sheet mm, width on paper in inches, options)
VIEWS = {
    "fig_pfd": ("HR-PFD-01", (22, 182, 697, 582.5), 9.0, dict(
        edits={"FEED": dict(dy=12, dx=-1), "INLET SEPARATOR": dict(dy=-3), "E-03": dict(lines=["E-03"], dy=2), "1,383 kW": dict(dy=-7.5, dx=-51),
               "INLET GAS HEATER": dict(lines=["HEATER", "(STANDBY)"], dy=-3, dx=2), "INLET COMPRESSOR": dict(lines=["INLET", "COMPRESSOR"], dy=-3), "TURBINE": dict(dy=-3, dx=4),
               "SALES COMPRESSOR": dict(lines=["SALES", "COMPRESSOR"], dy=-3), "AC-01": dict(dy=-4), "DM-01": dict(dy=-5), "5,918 kW": dict(dy=-4), ("5,918 kW", 2): D,
               "NITROGEN": dict(dx=-26, dy=4), "EXPANSION TANK": dict(lines=["EXPANSION", "TANK"], dy=-5, dx=3), "AMINE REBOILER": dict(lines=["5,918 kW"], dx=-3, dy=-4, k=.88),
               "FIRED REBOILER": dict(dy=-15), "TK-01": dict(dy=1), "412 m3/h, 28 m, ONE SPARE": dict(lines=["412 m³/h, ONE SPARE"], dx=-18, dy=-7), "P-01A": dict(dy=-3), "P-01B": dict(dy=-3),
               "AMINE CONTACTOR": dict(dy=-1), "MAIN STACK": dict(dx=2)},
        extra=[(83, 531, 2, "5 °C"), (178, 492.6, 2, "30 °C"), (208, 561, 2, "130 °C"), (149, 471.5, 2, "105 °C", L), (482, 544, 2, "480 °C"), (613, 516, 2, "275 °C", L),
               (562, 397.5, 2, "165 °C", L), (546, 236, 2, "140 °C"), (670, 317.5, 2, "140 °C", L), (479, 269.5, 2, "121 °C", L), (460, 345, 2, "121 °C")])),
    "fig_pid_heat": ("HR-PID-01", (22, 406, 398, 583), 6.5, dict(
        cut=[(22, 534, 75.8, 545), (22, 494, 75.8, 505), (376, 405, 400, 452)],
        extra=[(50, 541, 2.1, "INLET COMP."), (50, 535, 2.1, "TURBINE"), (50, 501, 2.1, "SALES COMP."), (50, 495, 2.1, "TURBINE"), (325, 423, 2.2, "HO-106  NPS 12")],
        edits={"DM-01": dict(al=L, dx=24.5, dy=1.5), "WHRU": dict(lines=["WHRU, 5,918 kW", "27 CIRCUITS x 10 ROWS"], dy=3.5), "SNUFFING NITROGEN": dict(lines=["SNUFFING", "NITROGEN"], dy=6),
               "H 300 °C": dict(dx=2.8), "HH 320 °C": dict(dx=3), "PSV-101, 1,000 kPag": dict(lines=["PSV-101", "1,000 kPag"], dx=3), "TO TK-01": dict(dx=1.5, dy=-1.4), "H 1.0 kPa: CLEAN COIL": dict(dy=-1.2, dx=1),
               "165 °C, H 175 °C": dict(al=L, dx=15, dy=16), "HH 185 °C": dict(al=C, dx=6.5, dy=-7.5), "HO-101  NPS 12  CL150  75 mm": dict(text="HO-101  NPS 12", dx=7.6, dy=34), "FAILS TO": dict(dy=-14)})),
    "fig_pid_reboilers": ("HR-PID-01", (20.8, 146, 284, 393), 5.4, dict(
        cut=[(270, 151.2, 292, 176), (57, 379, 100, 389)], extra=[(59, 383, 2.1, "TO CONDENSER AC-04", L)],
        edits={"AMINE REGENERATOR": dict(lines=["AMINE", "REGENERATOR"], dy=-2, dx=2.5), "102 °C": dict(dy=1.5), "HO-102  NPS 10": dict(rot=0, dx=22.4, dy=17.5), "PSV-104A": dict(lines=["PSV-", "104A"], dx=-1.1, dy=-.4),
               "PSV-104B": dict(lines=["PSV-", "104B"], dx=-1.1, dy=-.4), "AM-104  NPS 12": dict(dx=5.5), "AM-101  NPS 6": dict(al=L, dx=18, dy=-2.6), "HO-103  NPS 10": dict(dy=20),
               "NPS 8, Kv 630": dict(lines=["NPS 8, Kv 630", "FAILS TO", "BYPASS"]), "HV-103A": dict(dy=-1), "HV-103B": dict(dy=-1), "HV-102A": dict(dy=.6), "HV-102B": dict(dy=.6)})),
    "fig_pid_tank": ("HR-PID-01", (592, 428, 829, 579), 4.5, dict(
        cut=[(785, 537, 828, 551)], extra=[(806.5, 545.5, 2.1, "NITROGEN"), (806.5, 539.6, 2.1, "700 kPag")],
        edits={"H 85 %, L 15 %": dict(dx=5.5, dy=7.4), "LL 8 %": dict(dy=-5), "FC": D, "PV-103A": dict(text="PV-103A, FC", dy=-2), "PV-103B": dict(text="PV-103B, FC", dy=-2),
               "PSV-103, 350 kPag": dict(al=Rt, dx=11.3, dy=-1.2), "100 kPag": dict(dx=-1.5)})),
    "fig_pid_pumps": ("HR-PID-01", (354, 119, 628, 258), 5.4, dict(
        extra=[(546.2, 238, 2.2, "HO-106  NPS 12", C, 90)],
        edits={"L: START SPARE PUMP": dict(lines=["L: START", "SPARE PUMP"], dx=2.2), **{k + c: dict(dy=-1.4) for k in ("HV-105", "HV-107", "HO-105", "P-01") for c in "AB"}})),
    "fig_pid_preheater": ("HR-PID-02", (140, 142.5, 754, 550), 6.5, dict(
        cut=[(683, 510, 760, 530), (683, 160, 760, 180)],
        extra=[(687, 522, 2.1, "TO INLET GAS", L), (687, 513, 2.1, "HEATER", L), (687, 172, 2.1, "INLET COMP.", L), (687, 163, 2.1, "DISCHARGE", L)],
        edits={"HV-303, NORMALLY CLOSED": dict(dy=-5.4), "HV-306, NORMALLY CLOSED": dict(dy=-5.4), "EXISTING NPS 14 LINE, BYPASS OF E-03": dict(dy=.6), "EXISTING NPS 12 LINE, BYPASS OF E-03": dict(dy=.6),
               "NG-101  NPS 14  Sch 80  CL600  50 mm": dict(text="NG-101  NPS 14", dy=1), "NG-102  NPS 14  Sch 80  CL600": dict(text="NG-102  NPS 14", al=L, dx=-39, dy=-11),
               "NG-103  NPS 12  Sch 80  CL600  50 mm": dict(text="NG-103  NPS 12", dy=1), "NG-104  NPS 12  Sch 80  CL600  50 mm": dict(text="NG-104  NPS 12", dy=1), "NG-105  NPS 6  Sch 80  CL600": dict(text="NG-105  NPS 6", dx=-8, dy=2),
               "METHANOL, START-UP": dict(al=L, dx=-20, dy=2), "30 °C, L 20 °C, H 45 °C": dict(dy=7), "DESIGN 44 kPa, H 80": dict(dy=7), "DESIGN 49 kPa, H 90": dict(lines=["DESIGN 49 kPa", "H 90"], al=L, dx=33, dy=-3),
               "TP-04": dict(dx=-2, dy=6), "TP-05": dict(dx=4, dy=6), "TP-06": dict(dx=6, dy=-3), "TP-07": dict(dx=-2, dy=-3), **{f"HV-30{i}": dict(dx=1.5) for i in (1, 2, 4, 5)},
               "E-03": dict(lines=["E-03, 1,383 kW", "29-240 BES"], dx=22), "CLOSED DRAIN": dict(al=Rt, dx=-5, dy=3), "PSV-301, 5,930 kPag": dict(text="PSV-301", dx=-1.5, k=.9),
               "PSV-302, 7,700 kPag": dict(text="PSV-302", dy=-2, k=.88, dx=-1), ("FLARE", 2): dict(dx=-21.5, dy=5, k=.95), "FC": D, "TV-103": dict(lines=["TV-103, FC", "NPS 6, Kv 224"], dy=-6)})),
    "fig_plot": ("HR-PLT-01", (18, 47, 626, 535), 6.5, dict(
        without=("TIE-IN",),
        edits={**{(f"E {k}.000", 1): D for k in (40, 50, 60, 70, 80, 90, 100)}, "DM-01 AND BYPASS STACK, 1.9 m, EL 20,000": dict(text="DM-01, BYPASS STACK", dy=1.4), "EX-103, 2.0 m SQUARE": dict(text="EX-103", dy=-1.8),
               "MAIN STACK, 1.6 m, EL 20,000": dict(text="MAIN STACK"), "EX-101, 1.4 m SQUARE": dict(text="EX-101"), "EX-102, 1.4 m SQUARE": dict(text="EX-102", dx=-3, dy=1.5), "INLET GAS HEATER (STANDBY)": dict(text="HEATER", dx=-7, dy=-43),
               "HO-101 SUPPLY, NPS 12": dict(lines=["HO-101", "SUPPLY"]), "HO-106 RETURN, NPS 12": dict(lines=["HO-106", "RETURN"]), "NG-103, NPS 12, EL 6,500": dict(text="NG-103"), "AM-103, NPS 12": dict(text="AM-103", dy=2),
               "AMINE REGENERATOR": dict(dy=1.5, dx=-5), "EXISTING REBOILER": dict(text="REBOILER", dy=1.6), "(STANDBY)": dict(dy=-2.6), "HO-109, NPS 4": dict(text="HO-109"),
               "INLET COMPRESSOR": dict(lines=["INLET", "COMPRESSOR"], dy=4), "SALES COMPRESSOR": dict(lines=["SALES", "COMPRESSOR"], dy=4), "INLET SEPARATOR": dict(text="SEPARATOR", dx=5)}, dims={"17000": (0, 0, 1, -9.5, 7), "2296": (0, 0, 1, -21, 0)})),
    "fig_iso": ("HR-ISO-01", (46, 281, 600, 577), 6.5, dict(
        cut=[(558, 270, 640, 300.5)], kill=[(320, 545, 366, 562)],
        edits={"AMINE CONTACTOR": dict(al=L, dx=45, dy=-2), "BYPASS STACK": dict(lines=["BYPASS", "STACK"]), "HOT-OIL MAINS": dict(lines=["HOT-OIL MAINS"]), "AMINE REGENERATOR": dict(lines=["AMINE", "REGENERATOR"]),
               "E-01A AND E-01B": dict(text="E-01A/B"), "P-01A AND P-01B": dict(text="P-01A/B")})),
    "fig_iso_reboilers": ("HR-ISO-01", (27.5, 25, 329, 238.6), 5.6, dict(edits={"P-01A AND P-01B": dict(text="P-01A, P-01B")})),
    "fig_ga_whru": ("HR-GA-01", (39, 29, 317, 270), 5.2, dict(edits={"EL 3,000 PLATFORM": dict(text="EL 3,000"), "WHRU COIL MODULE": dict(lines=["WHRU COIL", "27 x 10 TUBES"]), "BYPASS STACK": dict(k=.85)})),
    "fig_ga_reboilers": ("HR-GA-02", (35, 25, 676, 248), 6.5, dict(
        cut=[(640.5, 20, 690, 76)], kill=[(150, 70, 200, 95)], extra=[(158, 71, 2.5, "P-01")],
        edits={"E-01B (E-01A BEHIND)": dict(text="E-01B"), "CHECK AND": D, "HO-108, NPS 8": dict(lines=["HO-108"]), "HO-109, NPS 4": dict(lines=["HO-109"], dy=-5), "HO-101": dict(dy=9.5), "HO-104": dict(dy=9.5), "AM-104": dict(dy=10.5, dx=-36)})),
    "fig_ga_preheater": ("HR-GA-03", (42, 29, 416, 184), 6.5, {}),
    "fig_e03": ("HR-E03-GA", (13, 416, 428, 570), 6.5, dict(edits={"SECTIONAL ELEVATION   SCALE 1:20": D})),
    "fig_tank": ("HR-TK01-GA", (34, 209, 561, 429), 6.5, dict(edits={"165 °C, 65 % FULL": dict(lines=["165 °C", "65 % FULL"], dy=8.5), "-40 °C, 25 % FULL": dict(lines=["-40 °C", "25 % FULL"])})),
}

E1 = {"SECTIONAL ELEVATION   SCALE 1:15": D, "SECTION A-A   SCALE 1:5": D, "VIEW ON BONNET END   SCALE 1:15": D, "TUBE PITCH   1:1": D, "728 tubes, two passes, support plates with side windows (hidden lines)": D}
W0 = {"VIEW ON THE GAS INLET FACE   SCALE 1:15": D, "SIDE VIEW   SCALE 1:15": D, "FINNED TUBE   1:1": D, "TUBE PITCH   1:2": D}
# name: (width on paper in inches, [(sheet, window, width, x and y of the top left corner in inches, options)])
SETS = {
    "fig_e01": (6.5, [
        ("HR-E01-GA", (13, 380, 553, 570), 6.5, 0, 0, dict(edits=E1, dims={("303", 1): None, "6096 TUBE LENGTH": (0, -3), "3429": (0, -6), ("303", 2): (0, -1), "7587": (0, 3)})),
        ("HR-E01-GA", (30, 40, 206, 246), 2.25, 0, 2.4, dict(edits=E1)),
        ("HR-E01-GA", (264, 68, 366, 212), 1.6, 2.6, 2.75, dict(edits=E1)),
        ("HR-E01-GA", (428, 112, 556, 176), 1.9, 4.45, 3.2, dict(edits=E1))]),
    "fig_whru": (6.5, [
        ("HR-WHRU-GA", (20, 328, 292, 570), 3.1, 0, 0, dict(edits={**W0, "EXHAUST": D, "480 %%dC": D, "OIL OUT": D, "HEADERS, NPS 12": dict(al=L, dx=-41, dy=5)})),
        ("HR-WHRU-GA", (296, 314, 456, 562), 1.85, 3.2, 0, dict(edits={**W0, "EXHAUST": dict(al=Rt, dx=17.3, dy=12, k=.95), "480 %%dC": dict(al=Rt, dx=17.3, dy=11)}, dims={"893 (10 ROWS)": (0, -6.5, .82)})),
        ("HR-WHRU-GA", (62, 72, 172, 204), 1.35, 5.15, 0, dict(edits={**W0, "FINS 1.27 THICK, 19.1 HIGH": dict(lines=["FINS 1.27 THICK", "19.1 HIGH"], dx=9, dy=9)}, dims={"6.35": (0, 0, 1, -14, 0)})),
        ("HR-WHRU-GA", (250, 68, 360, 192), 1.35, 5.15, 1.65, dict(edits=W0))]),
}


def main(src, out, only=(), dpi=330):
    from PIL import Image
    os.makedirs(out, exist_ok=True)
    jobs = {n: (i, [(sh, win, i, 0, 0, o)]) for n, (sh, win, i, o) in VIEWS.items()} | SETS
    for name, (wide, parts) in jobs.items():
        if only and name not in only:
            continue
        ims, tmp = [], os.path.join(out, name + ".part.png")
        for sh, win, inches, x, y, o in parts:
            v = View(os.path.join(src, sh + ".dxf"), win, inches, **o)
            v.png(tmp, dpi, None)
            ims.append((Image.open(tmp).convert("RGB"), round(x * dpi), round(y * dpi)))
            for c in v.clashes():
                print("   ", name, c)
        os.remove(tmp)
        page = Image.new("RGB", (round(wide * dpi), max(y + i.height for i, x, y in ims)), (255, 255, 255))
        for i, x, y in ims:
            page.paste(i, (x, y))
        page.quantize(128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(os.path.join(out, name + ".png"), dpi=(dpi, dpi))
        print(name, page.size, f"{wide} x {page.height / dpi:.2f} in")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
