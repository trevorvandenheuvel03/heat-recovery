"""A1 sheets for the S2 drawing set, written with ezdxf in the same style as the equipment drawings.

Model space is true size in millimetres; the A1 frame is drawn around it at the plot scale. Every sheet also has a paper-space
layout "A1" with one locked viewport, so it plots at scale from AutoCAD without any setting up.
"""
import math

import ezdxf
from ezdxf.enums import TextEntityAlignment as A

W, H = 841.0, 594.0
AL = {0: A.LEFT, 1: A.CENTER, 2: A.RIGHT, 3: A.MIDDLE_CENTER, 4: A.MIDDLE_LEFT, 5: A.MIDDLE_RIGHT}
# name: colour, linetype, line weight (1/100 mm)
LAYERS = {
    "BORDER": (7, "CONTINUOUS", 35), "TEXT": (7, "CONTINUOUS", 18), "TABLES": (8, "CONTINUOUS", 13), "DIMENSIONS": (3, "CONTINUOUS", 13), "CENTRE": (1, "CENTER", 13),
    "EQUIPMENT": (7, "CONTINUOUS", 30), "DUCT": (7, "CONTINUOUS", 30), "PIPE-HOT-OIL-SUPPLY": (30, "CONTINUOUS", 35), "PIPE-HOT-OIL-RETURN": (32, "CONTINUOUS", 35), "PIPE-AMINE": (150, "CONTINUOUS", 35), "PIPE-GAS": (42, "CONTINUOUS", 35),
    "VALVES": (7, "CONTINUOUS", 25), "STEEL": (7, "CONTINUOUS", 13), "FOUNDATIONS": (7, "CONTINUOUS", 13), "BELOW-GRADE": (8, "HIDDEN", 13), "EXISTING": (8, "CONTINUOUS", 13), "GRID": (8, "CONTINUOUS", 9), "GRADE": (7, "CONTINUOUS", 35),
    "PROCESS": (7, "CONTINUOUS", 50), "PROCESS-EXISTING": (8, "CONTINUOUS", 25), "SIGNAL": (7, "DASHED", 13), "INSTRUMENTS": (7, "CONTINUOUS", 18), "NITROGEN": (3, "CONTINUOUS", 25), "EXHAUST": (1, "CONTINUOUS", 50), "TIE-IN": (6, "CONTINUOUS", 35), "VIEWPORT": (9, "CONTINUOUS", 0),
}
# The CAD files keep standard layer colours, which read well on AutoCAD's dark background. The PDF uses these softer ones.
RGB = {"DIMENSIONS": (27, 127, 59), "CENTRE": (192, 57, 43), "PIPE-HOT-OIL-SUPPLY": (214, 90, 10), "PIPE-HOT-OIL-RETURN": (140, 72, 24), "PIPE-AMINE": (36, 86, 184), "PIPE-GAS": (150, 122, 10), "EXISTING": (120, 120, 120), "STEEL": (70, 70, 70), "FOUNDATIONS": (90, 90, 90), "BELOW-GRADE": (120, 120, 120),
       "GRID": (205, 205, 205), "TABLES": (110, 110, 110), "TUBES": (36, 86, 184), "BAFFLES": (194, 106, 26), "SUPPORTS": (90, 90, 90), "TIE-IN": (160, 30, 130), "NITROGEN": (27, 127, 59), "EXHAUST": (170, 40, 30), "PROCESS-EXISTING": (110, 110, 110)}
clean = lambda s: str(s).replace("³", "3").replace("²", "2").replace("–", "-").replace("—", "-").replace("×", "x").replace("Δ", "Delta ").replace("’", "'")


class Sheet:
    def __init__(self, no, title, sub, scale=None, origin=(0.0, 0.0), date="24 Dec 2026", projection="Third angle", rev="A", units="mm, unless noted"):
        self.no, self.S, self.o = no, float(scale or 1), origin
        d = self.doc = ezdxf.new("R2018")
        d.header["$INSUNITS"], d.header["$MEASUREMENT"], d.header["$LTSCALE"], d.header["$LWDISPLAY"], d.header["$DIMSCALE"] = 4, 1, self.S * 0.5, 1, self.S
        for n, desc, pat in (("CENTER", "Center ____ _ ____ _ ____", [50.8, 31.75, -6.35, 6.35, -6.35]), ("HIDDEN", "Hidden __ __ __ __", [9.525, 6.35, -3.175]), ("DASHED", "Dashed __ __ __", [9.0, 6.0, -3.0])):
            d.linetypes.add(n, pat, description=desc)
        for n, (c, lt, w) in LAYERS.items():
            d.layers.add(n, color=c, linetype=lt, lineweight=w)
        d.styles.add("HR", font="arial.ttf")
        s = d.dimstyles.add("HR")
        s.dxf.dimtxsty, s.dxf.dimscale, s.dxf.dimtxt, s.dxf.dimasz, s.dxf.dimexe, s.dxf.dimexo, s.dxf.dimgap = "HR", self.S, 2.5, 2.6, 1.5, 1.2, 0.9
        s.dxf.dimclrd = s.dxf.dimclre = s.dxf.dimclrt = 256
        s.dxf.dimtad, s.dxf.dimdec, s.dxf.dimtih, s.dxf.dimtoh, s.dxf.dimzin, s.dxf.dimtofl = 1, 0, 0, 0, 8, 1
        d.header["$DIMSTYLE"], d.header["$TEXTSTYLE"], d.header["$CLAYER"] = "HR", "HR", "0"
        self.m = d.modelspace()
        self._frame(title, sub, scale, date, projection, rev, units)
        self._layout()

    # ---- everything below takes sheet millimetres
    def p(self, x, y):
        return self.o[0] + x * self.S, self.o[1] + y * self.S

    def line(self, l, x1, y1, x2, y2, **k):
        return self.m.add_line(self.p(x1, y1), self.p(x2, y2), dxfattribs=dict(layer=l, **k))

    def poly(self, l, pts, closed=False, w=0, **k):
        return self.m.add_lwpolyline([self.p(*q) for q in pts], close=closed, dxfattribs=dict(layer=l, const_width=w * self.S, **k))

    def rect(self, l, x1, y1, x2, y2, w=0, **k):
        return self.poly(l, [(x1, y1), (x2, y1), (x2, y2), (x1, y2)], True, w, **k)

    def circle(self, l, x, y, r, **k):
        return self.m.add_circle(self.p(x, y), r * self.S, dxfattribs=dict(layer=l, **k))

    def arc(self, l, x, y, r, a, b, **k):
        return self.m.add_arc(self.p(x, y), r * self.S, a, b, dxfattribs=dict(layer=l, **k))

    def fill(self, l, pts, color=None):
        q = [self.p(*t) for t in pts]
        q += [q[-1]] * (4 - len(q))
        k = dict(layer=l)
        if color is not None:
            k["color"] = color
        return self.m.add_solid([q[0], q[1], q[3], q[2]], dxfattribs=k)

    def text(self, x, y, h, s, al=0, rot=0, l="TEXT", **k):
        t = self.m.add_text(clean(s), height=h * self.S, rotation=rot, dxfattribs=dict(layer=l, style="HR", **k))
        t.set_placement(self.p(x, y), align=AL[al])
        return t

    def width(self, s, h):
        """Width of a text in sheet mm (Arial average advance)."""
        return sum(0.33 if c in "ijl.,:;'|!()[] " else 0.5 if c in "ftrI-/" else 1.05 if c in "mwMW%" else 0.86 if c.isupper() else 0.72 for c in clean(s)) * h * 1.02

    def trim(self, pts):
        """Cut away the linework drawn so far inside a polygon (model units), the way a drafter trims lines around a label."""
        from shapely.geometry import LineString, Polygon
        poly = Polygon(pts)
        x0, y0, x1, y1 = poly.bounds
        if not hasattr(self, "_bb"):
            self._bb = {}
        for e in list(self.m):
            t = e.dxftype()
            if t not in ("LINE", "LWPOLYLINE", "ARC", "CIRCLE") or e.dxf.layer in ("BORDER", "TABLES"):
                continue
            h = e.dxf.handle
            if h not in self._bb:
                if t == "LINE":
                    q = [e.dxf.start, e.dxf.end]
                    self._bb[h] = (min(q[0].x, q[1].x), min(q[0].y, q[1].y), max(q[0].x, q[1].x), max(q[0].y, q[1].y))
                elif t == "LWPOLYLINE":
                    q = e.get_points("xy")
                    self._bb[h] = (min(a for a, _ in q), min(b for _, b in q), max(a for a, _ in q), max(b for _, b in q))
                else:
                    c, r = e.dxf.center, e.dxf.radius
                    self._bb[h] = (c.x - r, c.y - r, c.x + r, c.y + r)
            b = self._bb[h]
            if b[2] < x0 or b[0] > x1 or b[3] < y0 or b[1] > y1:
                continue
            if t == "LINE":
                q = [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]
            elif t == "LWPOLYLINE":
                q = [tuple(v) for v in e.get_points("xy")]
                q = q + [q[0]] if e.closed else q
            else:
                c, r = e.dxf.center, e.dxf.radius
                a0, a1 = (0, 360) if t == "CIRCLE" else (e.dxf.start_angle, e.dxf.start_angle + ((e.dxf.end_angle - e.dxf.start_angle) % 360 or 360))
                n = max(6, int((a1 - a0) / 5))
                q = [(c.x + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c.y + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
            ls = LineString(q)
            if not ls.intersects(poly):
                continue
            left = ls.difference(poly)
            if abs(left.length - ls.length) < 1e-6:
                continue
            k = {a: e.dxf.get(a) for a in ("layer", "color", "linetype", "lineweight", "const_width") if e.dxf.hasattr(a)}
            self.m.delete_entity(e)
            for g in getattr(left, "geoms", [left]):
                if g.is_empty or g.length < 1e-3:
                    continue
                c = list(g.coords)
                if len(c) == 2 and not k.get("const_width"):
                    self.m.add_line(c[0], c[1], dxfattribs={a: v for a, v in k.items() if a != "const_width"})
                else:
                    self.m.add_lwpolyline(c, dxfattribs=k)

    def label(self, x, y, h, s, al=0, l="TEXT", pad=0.8):
        """Text with the linework trimmed back around it."""
        s = clean(s)
        w = self.width(s, h)
        x0 = {0: x, 1: x - w / 2, 2: x - w, 3: x - w / 2, 4: x, 5: x - w}[al]
        y0 = y - h / 2 if al >= 3 else y
        self.trim([self.p(*q) for q in ((x0 - pad, y0 - pad), (x0 + w + pad, y0 - pad), (x0 + w + pad, y0 + h + pad), (x0 - pad, y0 + h + pad))])
        return self.text(x, y, h, s, al, l=l)

    def table(self, x, y, cols, rows, title=None, mid=(), rh=7.0, h=2.5, head=True, bold=()):
        """x, y: top-left corner. rows: lists of text, the first one is the heading. Returns the y of the bottom edge."""
        if title:
            self.text(x, y + 2.5, 3.5, title)
        wt = sum(cols)
        yy = y
        for i, r in enumerate(rows):
            yb = yy - rh
            xx = x
            for j, t in enumerate(r):
                if t not in ("", None):
                    c = j in mid
                    self.text(xx + cols[j] / 2 if c else xx + 1.6, yb + (rh - h) / 2 + 0.2, h, t, 1 if c else 0)
                xx += cols[j]
            yy = yb
        hd = max([0, *bold]) + 1 if head else -1                      # a heavy line closes the heading
        for i in range(len(rows) + 1):
            self.line("TABLES", x, y - i * rh, x + wt, y - i * rh, lineweight=40 if i in (0, hd) and head else 13)
        xx = x
        for w in [0, *cols]:
            xx += w
            self.line("TABLES", xx, y, xx, yy)
        return yy

    def notes(self, x, y, title, items, h=2.5, lead=1.75):
        self.text(x, y, 3.5, title)
        yy = y - 6.5
        for i, t in enumerate(items):
            for k, part in enumerate(t if isinstance(t, (list, tuple)) else [t]):
                self.text(x + (0 if k == 0 else 4.2), yy, h, (f"{i + 1}. " if k == 0 else "") + part)
                yy -= h * lead
        return yy

    def view_title(self, x, y, s, sub=None):
        self.text(x, y, 4, s, 1)
        if sub:
            self.text(x, y - 5, 2.5, sub, 1)

    # ---- model units
    def geo(self, es, layer, dx=0.0, dy=0.0, **k):
        """Projected geometry in true size, moved by (dx, dy)."""
        k = dict(layer=layer, **k)
        for e in es:
            if e[0] == "l":
                self.m.add_line((e[1][0] + dx, e[1][1] + dy), (e[2][0] + dx, e[2][1] + dy), dxfattribs=k)
            elif e[0] == "c":
                self.m.add_circle((e[1][0] + dx, e[1][1] + dy), e[2], dxfattribs=k)
            elif e[0] == "a":
                self.m.add_arc((e[1][0] + dx, e[1][1] + dy), e[2], e[3], e[4], dxfattribs=k)
            else:
                self.m.add_lwpolyline([(q[0] + dx, q[1] + dy) for q in e[1]], dxfattribs=k)

    def dim(self, a, b, at, vert=False, text="<>", k=1.0):
        """AutoCAD linear dimension between two points in model units; at: position of the dimension line; k: enlargement of the view."""
        base = (at, a[1]) if vert else (a[0], at)
        d = self.m.add_linear_dim(base=base, p1=a, p2=b, angle=90 if vert else 0, text=text, dimstyle="HR", override={"dimlfac": 1 / k} if k != 1 else None, dxfattribs=dict(layer="DIMENSIONS"))
        d.render()
        for e in d.dimension.get_geometry_block():                   # extension lines and arrows follow the layer too
            if e.dxf.layer != "Defpoints":
                e.dxf.layer, e.dxf.color = "DIMENSIONS", 256
        return d

    def pointer(self, a, b, s, h=2.5, al=None, l="TEXT"):
        """Leader from a (model units) to b (model units) with one or more lines of text."""
        r = b[0] >= a[0] if al is None else al == 0
        S = self.S
        self.m.add_line(a, b, dxfattribs=dict(layer="DIMENSIONS"))
        e = (b[0] + (3 if r else -3) * S, b[1])
        self.m.add_line(b, e, dxfattribs=dict(layer="DIMENSIONS"))
        self.m.add_circle(a, 0.5 * S, dxfattribs=dict(layer="DIMENSIONS"))
        for i, t in enumerate([s] if isinstance(s, str) else s):
            self.m.add_text(clean(t), height=h * S, dxfattribs=dict(layer=l, style="HR")).set_placement((e[0] + (1 if r else -1) * S, e[1] - h * 0.45 * S - i * h * 1.6 * S), align=A.LEFT if r else A.RIGHT)

    # ---- frame
    def _frame(self, title, sub, scale, date, proj, rev, units):
        m = 10
        self.rect("BORDER", 0, 0, W, H, lineweight=13)
        self.rect("BORDER", 20, m, W - m, H - m, 0.7)
        w, hh = 190, 62
        x0, y0 = W - m - w, m
        self.rect("BORDER", x0, y0, x0 + w, y0 + hh, 0.5)
        for a, b, c, d in ((0, 48, w, 48), (0, 26, w, 26), (0, 13, w, 13), (60, 0, 60, 26), (110, 0, 110, 26), (150, 0, 150, 26)):
            self.line("BORDER", x0 + a, y0 + b, x0 + c, y0 + d)
        t = lambda a, b, h, s, al=0: self.text(x0 + a, y0 + b, h, s, al)
        t(3, 54, 4, "UNIVERSITY OF WATERLOO")
        t(w - 3, 54.3, 2.5, "CHE 482 Individual Project", 2)
        t(3, 41, 2.2, "Heat Recovery Retrofit, Sour-Gas Plant")
        t(3, 33, 4.5, title)
        t(3, 28.3, 2.5, sub)
        for a, b, s in ((2, 21.5, "Drawn by"), (62, 21.5, "Date"), (112, 21.5, "Scale at A1"), (152, 21.5, "Revision"), (2, 8.5, "Drawing number"), (62, 8.5, "Units"), (112, 8.5, "Projection"), (152, 8.5, "Sheet")):
            t(a, b, 1.9, s)
        for a, b, s in ((2, 15.5, "T. van den Heuvel"), (62, 15.5, date), (112, 15.5, f"1:{scale:g}" if scale else "NTS"), (152, 15.5, rev), (2, 2.5, self.no), (62, 2.5, units), (112, 2.5, proj), (152, 2.5, "1 of 1")):
            t(a, b, 3, s)
        self.text(x0 + w, y0 + hh + 3, 3.5, "PRELIMINARY. NOT FOR CONSTRUCTION.", 2)

    def _layout(self):
        lay = self.doc.layout("Layout1")
        self.doc.layouts.rename("Layout1", "A1")
        lay.page_setup(size=(W, H), margins=(0, 0, 0, 0), units="mm", offset=(0, 0), rotation=0, scale=16, name="ISO_full_bleed_A1_(841.00_x_594.00_MM)", device="DWG To PDF.pc3")
        for vp in list(lay.query("VIEWPORT")):
            if vp.dxf.id != 1:
                lay.delete_entity(vp)
        v = lay.add_viewport(center=(W / 2, H / 2), size=(W, H), view_center_point=(self.o[0] + W / 2 * self.S, self.o[1] + H / 2 * self.S), view_height=H * self.S, status=2)
        v.dxf.layer = "VIEWPORT"
        v.dxf.flags = v.dxf.flags | 0x4000                         # locked

    def save(self, path):
        S, (x, y) = self.S, self.o
        self.doc.header["$EXTMIN"], self.doc.header["$EXTMAX"] = (x, y, 0), (x + W * S, y + H * S, 0)
        self.doc.header["$LIMMIN"], self.doc.header["$LIMMAX"] = (x, y), (x + W * S, y + H * S)
        vp = self.doc.viewports.get("*Active")[0]
        vp.dxf.center, vp.dxf.height = (x + W * S / 2, y + H * S / 2), H * S * 1.03
        a = self.doc.audit()
        assert not a.errors, [e.message for e in a.errors[:5]]
        self.doc.saveas(path)
        return path


def pdf_page(path, dpi=None):
    """One A1 page of a DXF file: PDF bytes, or PNG bytes when dpi is given."""
    from ezdxf.addons.drawing import Frontend, RenderContext, config, layout, pymupdf
    from ezdxf.fonts import fonts
    fonts.font_manager.add_synonyms({"arial.ttf": "LiberationSans-Regular.ttf"})          # same widths as Arial
    doc = ezdxf.readfile(path)
    for y in doc.layers:
        if y.dxf.name in RGB:
            y.rgb = RGB[y.dxf.name]
    b = pymupdf.PyMuPdfBackend()
    cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE, lineweight_policy=config.LineweightPolicy.ABSOLUTE, min_lineweight=0.09, lineweight_scaling=1.0, custom_fg_color="#000000")
    Frontend(RenderContext(doc), b, config=cfg).draw_layout(doc.modelspace())
    pg = layout.Page(W, H, layout.Units.mm, layout.Margins.all(0))
    st = layout.Settings(fit_page=True)
    return b.get_pixmap_bytes(pg, fmt="png", dpi=dpi, settings=st) if dpi else b.get_pdf_bytes(pg, settings=st)
