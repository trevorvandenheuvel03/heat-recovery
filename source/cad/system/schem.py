"""Symbols for the flow diagram and the P&IDs (ISO 10628 and ISA 5.1 shapes), in sheet millimetres."""
import math

from sheet import Sheet

NEW, OLD = "PROCESS", "PROCESS-EXISTING"


class Schem(Sheet):
    def __init__(self, no, title, sub, date):
        super().__init__(no, title, sub, None, (0.0, 0.0), date, projection="None", units="as noted")

    # ---- lines
    def pipe(self, l, pts, arrow=False, start=False, w=None, jumps=()):
        """Line along points; jumps: points where it hops over another line."""
        k = {} if w is None else {"lineweight": w}
        P = [tuple(p) for p in pts]
        out, cur = [], [P[0]]
        for a, b in zip(P, P[1:]):
            on = [j for j in jumps if abs((b[0] - a[0]) * (j[1] - a[1]) - (b[1] - a[1]) * (j[0] - a[0])) < 1e-6 and min(a[0], b[0]) - 1e-6 <= j[0] <= max(a[0], b[0]) + 1e-6 and min(a[1], b[1]) - 1e-6 <= j[1] <= max(a[1], b[1]) + 1e-6]
            for j in sorted(on, key=lambda q: math.dist(a, q)):
                d = math.dist(a, b)
                u = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
                cur.append((j[0] - u[0] * 1.8, j[1] - u[1] * 1.8))
                self.poly(l, cur, **k)
                if abs(u[0]) > 0.5:
                    self.arc(l, *j, 1.8, 0, 180, **k)
                else:
                    self.arc(l, *j, 1.8, -90, 90, **k)
                cur = [(j[0] + u[0] * 1.8, j[1] + u[1] * 1.8)]
            cur.append(b)
        self.poly(l, cur, **k)
        if arrow:
            self.arrow(l, P[-2], P[-1])
        if start:
            self.arrow(l, P[1], P[0])

    def arrow(self, l, a, b, n=3.2, w=1.1):
        d = math.dist(a, b)
        u = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
        q = (b[0] - u[0] * n, b[1] - u[1] * n)
        self.fill(l, [b, (q[0] - u[1] * w, q[1] + u[0] * w), (q[0] + u[1] * w, q[1] - u[0] * w)])

    def flow(self, l, x, y, dx, dy):
        """Flow arrow in the middle of a line, pointing along (dx, dy)."""
        self.arrow(l, (x - dx * 2, y - dy * 2), (x + dx * 1.6, y + dy * 1.6))

    def erase(self, x0, y0, x1, y1):
        self.trim([self.p(x0, y0), self.p(x1, y0), self.p(x1, y1), self.p(x0, y1)])

    def blank(self, pts):
        self.trim([self.p(*q) for q in pts])

    def disc(self, x, y, r):
        self.trim([self.p(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in range(0, 360, 6)])

    # ---- valves; v: True when the pipe is vertical
    def bow(self, l, x, y, v=False, r=2.6, solid=False):
        a = [(-r, -r * 0.62), (r, r * 0.62), (r, -r * 0.62), (-r, r * 0.62)]
        pts = [(x + (q[1] if v else q[0]), y + (q[0] if v else q[1])) for q in a]
        self.erase(x - (r * 0.62 if v else r), y - (r if v else r * 0.62), x + (r * 0.62 if v else r), y + (r if v else r * 0.62))
        self.poly(l, pts, True, lineweight=25)
        if solid:
            self.fill(l, [pts[0], pts[3], (x, y)])
            self.fill(l, [pts[1], pts[2], (x, y)])

    def gate(self, x, y, v=False, l=NEW, note=None, closed=False):
        self.bow(l, x, y, v, solid=closed)
        if note:
            self.text(x + (3 if v else 0), y - (0.8 if v else 4.6), 1.8, note, 0 if v else 1)

    def globe(self, x, y, v=False, l=NEW):
        self.bow(l, x, y, v)
        self.circle(l, x, y, 0.8, lineweight=25)
        self.m.add_hatch(color=256, dxfattribs=dict(layer=l)).paths.add_edge_path().add_arc(self.p(x, y), 0.8, 0, 360)

    def check(self, x, y, d=(1, 0), l=NEW, r=2.6):
        """Check valve, flow along d."""
        u, n = d, (-d[1], d[0])
        q = lambda a, b: (x + u[0] * a + n[0] * b, y + u[1] * a + n[1] * b)
        h = r * 0.62
        self.blank([q(-r, -h), q(r, -h), q(r, h), q(-r, h)])
        self.poly(l, [q(-r, -h), q(-r, h)], lineweight=25)
        self.poly(l, [q(r, -h), q(r, h)], lineweight=25)
        self.poly(l, [q(-r, h), q(r, -h)], lineweight=25)
        self.arrow(l, q(-r, h), q(r, -h), 2.0, 0.7)

    def control(self, x, y, v=False, l=NEW, fail=None, side=1, r=3.0):
        """Globe control valve with a diaphragm actuator. Returns the point where the signal connects."""
        self.bow(l, x, y, v, r)
        n = (side, 0) if v else (0, side)
        a, b = (x + n[0] * 5, y + n[1] * 5), (x + n[0] * 5, y + n[1] * 5)
        self.poly(l, [(x, y), a], lineweight=25)
        t = math.degrees(math.atan2(n[1], n[0]))
        self.arc(l, *b, 2.6, t - 90, t + 90, lineweight=25)
        e = (-n[1] * 2.6, n[0] * 2.6)
        self.poly(l, [(b[0] - e[0], b[1] - e[1]), (b[0] + e[0], b[1] + e[1])], lineweight=25)
        if fail:
            self.text(x + (-3 if v and side > 0 else 3 if v else 4.6), y + (-0.8 if v else -3.4 * side - 0.8), 1.8, fail, 2 if v and side > 0 else 0)
        return b[0] + n[0] * 2.6, b[1] + n[1] * 2.6

    def three_way(self, x, y, third, l=NEW, act=(-1, 0), r=3.0):
        """Vertical three-way valve with its third port towards `third`."""
        self.erase(x - r * 0.62, y - r, x + r * 0.62, y + r)
        self.poly(l, [(x - r * 0.62, y + r), (x + r * 0.62, y + r), (x, y)], True, lineweight=25)
        self.poly(l, [(x - r * 0.62, y - r), (x + r * 0.62, y - r), (x, y)], True, lineweight=25)
        t = third
        q = [(x + t[0] * r, y + r * 0.62), (x + t[0] * r, y - r * 0.62), (x, y)]
        self.blank(q)
        self.poly(l, q, True, lineweight=25)
        b = (x + act[0] * 5.5, y + act[1] * 5.5)
        self.poly(l, [(x, y), b], lineweight=25)
        a = math.degrees(math.atan2(act[1], act[0]))
        self.arc(l, *b, 2.6, a - 90, a + 90, lineweight=25)
        self.poly(l, [(b[0] + act[1] * 2.6, b[1] - act[0] * 2.6), (b[0] - act[1] * 2.6, b[1] + act[0] * 2.6)], lineweight=25)
        return b[0] + act[0] * 2.6, b[1] + act[1] * 2.6

    def psv(self, x, y, out=(1, 0), l="INSTRUMENTS"):
        """Angle relief valve: inlet from below at (x, y), outlet to the side at (x +/- 4, y + 4). Returns the outlet point."""
        cy, s = y + 4, out[0]
        self.poly(l, [(x - 1.7, y + 0.6), (x + 1.7, y + 0.6), (x, cy)], True, lineweight=25)
        self.poly(l, [(x + s * 3.4, cy - 1.7), (x + s * 3.4, cy + 1.7), (x, cy)], True, lineweight=25)
        self.line(l, x, y, x, y + 0.6)
        pts = [(x, cy)] + [(x + (0.9 if i % 2 else -0.9), cy + 1.0 + i * 0.9) for i in range(5)] + [(x, cy + 6)]
        self.poly(l, pts, lineweight=18)
        return x + s * 3.4, cy

    def strainer(self, x, y, l=NEW):
        self.erase(x - 3, y - 2.2, x + 3, y + 2.2)
        self.rect(l, x - 3, y - 2.2, x + 3, y + 2.2, lineweight=25)
        self.line(l, x - 3, y - 2.2, x + 3, y + 2.2, linetype="DASHED", lineweight=18)

    def orifice(self, x, y, v=False, l=NEW):
        for s in (-1, 1):
            if v:
                self.line(l, x - 2.6, y + s * 0.6, x + 2.6, y + s * 0.6, lineweight=25)
            else:
                self.line(l, x + s * 0.6, y - 2.6, x + s * 0.6, y + 2.6, lineweight=25)

    def reducer(self, x, y, v=False, l=NEW, big=1):
        q = [(-2, -1.8), (2, -1.0), (2, 1.0), (-2, 1.8)]
        if big < 0:
            q = [(-a, b) for a, b in q]
        pts = [(x + (b if v else a), y + (a if v else b)) for a, b in q]
        self.blank(pts)
        self.poly(l, pts, True, lineweight=25)

    def blind(self, x, y, v=False, l=NEW):
        """Spectacle blind."""
        if v:
            self.circle(l, x - 1.2, y, 1.2, lineweight=18)
            self.line(l, x + 0.2, y, x + 2.4, y, lineweight=50)
        else:
            self.circle(l, x, y + 1.2, 1.2, lineweight=18)
            self.line(l, x, y - 0.2, x, y - 2.4, lineweight=50)

    # ---- equipment
    def shell_tube(self, x, y, w=60, h=18, l=NEW, channel="right", tag=None, u=False):
        """Horizontal shell and tube exchanger, centre (x, y)."""
        s = 1 if channel == "right" else -1
        self.erase(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        c = x + s * (w / 2 - 10)
        self.line(l, x - s * (w / 2 - 5), y + h / 2, c, y + h / 2)
        self.line(l, x - s * (w / 2 - 5), y - h / 2, c, y - h / 2)
        self.line(l, c, y + h / 2 + 1.6, c, y - h / 2 - 1.6)
        self.line(l, c + s * 1.2, y + h / 2 + 1.6, c + s * 1.2, y - h / 2 - 1.6)
        self._head(l, x - s * (w / 2 - 5), y, h / 2, -s)
        self.line(l, c + s * 1.2, y + h / 2, x + s * (w / 2 - 4), y + h / 2)
        self.line(l, c + s * 1.2, y - h / 2, x + s * (w / 2 - 4), y - h / 2)
        self._head(l, x + s * (w / 2 - 4), y, h / 2, s)
        self.line(l, c + s * 1.2, y, x + s * w / 2, y, lineweight=18)
        for k in (0.55, 0.25):
            self.line(l, c, y + h / 2 * k, x - s * (w / 2 - 8), y + h / 2 * k, lineweight=13)
            self.line(l, c, y - h / 2 * k, x - s * (w / 2 - 8), y - h / 2 * k, lineweight=13)
            self.arc(l, x - s * (w / 2 - 8), y, h / 2 * k, 90 if s > 0 else -90, 270 if s > 0 else 90, lineweight=13)

    def _head(self, l, x, y, r, s, k=0.5):
        """Half ellipse closing a vessel end."""
        n = 14
        self.poly(l, [(x + s * k * r * math.cos(t), y + r * math.sin(t)) for t in (math.pi * (i / n - 0.5) for i in range(n + 1))])

    def drum(self, x, y, w, h, l=NEW):
        self.erase(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        for s in (-1, 1):
            self.line(l, x - w / 2, y + s * h / 2, x + w / 2, y + s * h / 2)
            self.line(l, x + s * w / 2, y - h / 2, x + s * w / 2, y + h / 2, lineweight=13)
            self._head(l, x + s * w / 2, y, h / 2, s)

    def column(self, x, y0, y1, w, l=NEW, trays=0):
        r = w / 2
        self.erase(x - r, y0, x + r, y1)
        for s in (-1, 1):
            self.line(l, x + s * r, y0, x + s * r, y1)
        n = 14
        for y, s in ((y1, 1), (y0, -1)):
            self.poly(l, [(x + r * math.cos(t), y + s * 0.5 * r * math.sin(t)) for t in (math.pi * i / n for i in range(n + 1))])
        for i in range(trays):
            self.line(l, x - r, y0 + (y1 - y0) * (i + 1) / (trays + 1), x + r, y0 + (y1 - y0) * (i + 1) / (trays + 1), linetype="DASHED", lineweight=13)

    def pump(self, x, y, l=NEW, r=5, right=False):
        """Centrifugal pump, suction on the right (or left), discharge at the top. Returns the discharge point."""
        s = 1 if right else -1
        self.poly(l, [(x - r * 0.75, y - r * 1.5), (x + r * 0.75, y - r * 1.5), (x + r * 0.45, y - r * 0.85)])
        self.poly(l, [(x - r * 0.75, y - r * 1.5), (x - r * 0.45, y - r * 0.85)])
        self.disc(x, y, r)
        self.circle(l, x, y, r)
        self.poly(l, [(x + s * r * 0.0, y + r), (x + s * r * 1.35, y + r), (x + s * r * 1.35, y + r * 0.45), (x + s * r * 0.89, y + r * 0.45)])
        return x + s * r * 1.35, y + r * 0.72

    def compressor(self, x, y, l=OLD, w=16, a=7, b=4, s=1):
        """Centrifugal compressor, narrowing towards the discharge side s."""
        pts = [(x - s * w / 2, y - a), (x + s * w / 2, y - b), (x + s * w / 2, y + b), (x - s * w / 2, y + a)]
        self.blank(pts)
        self.poly(l, pts, True)

    def air_cooler(self, x, y, l=OLD, w=22):
        self.erase(x - w / 2, y - 3, x + w / 2, y + 3)
        self.rect(l, x - w / 2, y - 3, x + w / 2, y + 3)
        n = 7
        self.poly(l, [(x - w / 2 + w * i / n, y + (0 if i in (0, n) else 2 if i % 2 else -2)) for i in range(n + 1)], lineweight=13)
        self.line(l, x, y - 3, x, y - 7, lineweight=18)
        for s in (-1, 1):
            self.poly(l, [(x + s * 6 * math.cos(t) ** 2 if math.cos(t) >= 0 else x, y - 7 + 1.3 * math.sin(2 * t)) for t in (math.pi / 2 * (i / 6 - 1) + 0 for i in range(13))][:7], lineweight=13)
        self.line(l, x - 6, y - 7, x + 6, y - 7, lineweight=18)

    def exch(self, x, y, l=OLD, r=6, dirv=True):
        """Plain exchanger symbol: a circle, one stream straight through, the other on a zigzag."""
        self.disc(x, y, r)
        self.circle(l, x, y, r)
        z = [(-r, 0), (-r * 0.45, 0), (-r * 0.2, r * 0.45), (r * 0.2, -r * 0.45), (r * 0.45, 0), (r, 0)]
        self.poly(l, [(x + a, y + b) for a, b in z])

    # ---- tags
    def stream(self, x, y, n, l="TEXT"):
        r = 3.7
        self.blank([(x - r, y), (x, y + r), (x + r, y), (x, y - r)])
        self.poly(l, [(x - r, y), (x, y + r), (x + r, y), (x, y - r)], True, lineweight=25)
        self.text(x, y, 2.4, str(n), 3)

    def inst(self, x, y, a, b, panel=False, r=4.4, sis=False):
        """Instrument bubble: letters over number. panel: a line across, shown in the control room. sis: in a diamond box for a trip."""
        if sis:
            q = [(x - r - 0.4, y - r - 0.4), (x + r + 0.4, y - r - 0.4), (x + r + 0.4, y + r + 0.4), (x - r - 0.4, y + r + 0.4)]
            self.blank(q)
            self.poly("INSTRUMENTS", q, True)
        else:
            self.disc(x, y, r)
        self.circle("INSTRUMENTS", x, y, r)
        if panel:
            self.line("INSTRUMENTS", x - r, y, x + r, y)
        self.text(x, y + 0.7, 2.0, a, 1)
        self.text(x, y - 2.7, 2.0, b, 1)

    def signal(self, pts, arrow=False):
        self.poly("SIGNAL", pts)
        if arrow:
            self.arrow("INSTRUMENTS", pts[-2], pts[-1], 2.2, 0.7)

    def tap(self, pts):
        self.poly("INSTRUMENTS", pts)

    def lineno(self, x, y, s, v=False, h=2.2):
        """Line number written along the pipe."""
        if v:
            self.text(x - 1.4, y, h, s, 1, 90)
        else:
            self.text(x, y + 1.4, h, s, 1)

    def hexa(self, x, y, s, r=5.4):
        pts = [(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in range(0, 360, 60)]
        self.blank(pts)
        self.poly("TIE-IN", pts, True, lineweight=18)
        self.text(x, y, 2.1, s, 3, l="TIE-IN")

    def ref(self, x, y, w, lines, out=True, l=OLD):
        """Off-sheet arrow with a description."""
        h, t = 4.2 * len(lines) + 1.6, 4
        pts = [(x, y - h / 2), (x + w, y - h / 2), (x + w + t, y), (x + w, y + h / 2), (x, y + h / 2)] if out else [(x, y - h / 2), (x + w, y - h / 2), (x + w, y + h / 2), (x, y + h / 2), (x - t, y)]
        self.blank(pts)
        self.poly(l, pts, True, lineweight=18)
        for i, s in enumerate(lines):
            self.text(x + w / 2, y + h / 2 - 3.9 - i * 4.0, 2.1, s, 1)
