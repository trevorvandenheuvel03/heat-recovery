"""HR-PFD-01: process flow diagram of S2 with the stream table and the exchanger matches."""
import json
import os
import sys

import plant as P
from schem import NEW, OLD, Schem

B = P.B
D = json.load(open(os.path.join(P.HERE, "design.json")))
DATE = "24 Dec 2026"
G = 9.80665


def oil_pressures():
    """Pressure around the loop at design flow, kPag, from the expansion tank and back to the pump suction."""
    rows = {r["line"]: r["dp"] for r in D["loop"]["rows"]}
    it = dict((a, b) for a, b in D["loop"]["items"])
    rho, pu = 0.9, D["pump"]
    st = lambda a, b: rho * G * (a - b)                                   # static gain going from EL a to EL b
    header = pu["pn2"] + st(pu["zliq"], pu["zp"])
    suction = header - rows["HO-105"] - it["Suction strainer, part blocked"]
    disch = suction + pu["dp"]
    margin = pu["dp"] - D["loop"]["total"]
    whru_in = disch - margin - rows["P-01 nozzle"] - rows["HO-106"] - it["FE-101 orifice, permanent loss"] + st(pu["zp"], 4.5)
    whru_out = whru_in - it["WHRU coil, tube side"]
    tv_in = whru_out - rows["HO-101"] + st(4.5, 4.2)
    e_in = tv_in - it["TV-102 three-way valve, Kv 630"] - rows["TV-102 body ends"] - rows["HO-102"] + st(4.2, 2.715)
    e_out = e_in - it["E-01, tube side"] + st(2.715, 1.245)
    back = e_out - rows["HO-103"] - rows["HO-104"] + st(1.245, pu["zp"])
    assert abs(back - header) < 1.0, (back, header)                        # the loop closes
    return dict(header=header, suction=suction, disch=disch, margin=margin, whru_in=whru_in, whru_out=whru_out, tv_in=tv_in, e_in=e_in, e_out=e_out, high=whru_out + st(4.5, 7.2), back=back)


def main(path, live=False):
    """live=True leaves out every number and table: the background of the Flow tab in the workbook."""
    s = Schem("HR-PFD-01", "Process flow diagram", "Selected design S2: exhaust heat to the amine reboiler, inlet gas preheat", DATE)
    # ------------------------------------------------ raw gas
    yG = 505
    s.pipe(OLD, [(25, yG - 4), (37, yG - 4)], True)
    s.text(25, yG - 2, 2.2, "FEED")
    s.drum(60, yG, 38, 15, OLD)
    s.text(60, yG - 13, 2.4, "INLET SEPARATOR", 1, l=OLD)
    s.pipe(NEW, [(66, yG + 7.5), (66, yG + 17), (100, yG + 17), (100, yG), (129, yG)])
    s.pipe(NEW, [(150, yG), (188, yG)])
    s.flow(NEW, 170, yG, 1, 0)
    # E-03 with the cold gas through the shell and the hot gas through the tubes
    s.pipe(NEW, [(271, yG + 4.6), (271, 552), (139, 552), (139, yG + 10)], True)
    s.pipe(NEW, [(139, yG - 10), (139, 452), (201, 452)], True)
    s.exch(139, yG, NEW, 10)
    s.text(152, yG + 9, 3.2, "E-03")
    s.text(152, yG + 4.6, 2.1, "INLET GAS PREHEATER")
    if not live:
        s.text(152, yG - 8.5, 2.1, f"{P.M3['duty']:,.0f} kW")
    # standby heater and compressor
    s.pipe(OLD, [(188, yG), (200, yG)])
    s.rect(OLD, 200, yG - 9, 216, yG + 9)
    s.poly(OLD, [(203, yG), (206, yG + 4), (209, yG - 4), (213, yG)], lineweight=18)
    s.text(208, yG - 14, 2.2, "INLET GAS HEATER", 1, l=OLD)
    s.text(208, yG - 17.6, 2.2, "(STANDBY)", 1, l=OLD)
    s.pipe(OLD, [(216, yG), (258, yG)], True)
    s.compressor(266, yG)
    s.line(OLD, 274, yG, 292, yG, lineweight=35)
    s.compressor(300, yG, OLD, 16, 7, 4, -1)
    s.text(266, yG - 13, 2.4, "INLET COMPRESSOR", 1, l=OLD)
    s.text(300, yG - 13, 2.4, "TURBINE", 1, l=OLD)
    # AC-01 and the contactor
    s.air_cooler(212, 452, OLD)
    s.text(212, 438, 2.4, "AC-01", 1, l=OLD)
    s.pipe(OLD, [(223, 452), (318, 452), (318, 402), (333, 402)], True)
    s.column(341, 395, 470, 16, OLD, 5)
    s.text(337, 384, 2.4, "AMINE CONTACTOR", 2, l=OLD)
    s.pipe(OLD, [(341, 474), (341, 483), (417, 483)], True)
    s.text(380, 485, 2.1, "VIA DEHYDRATION", 1, l=OLD)
    s.compressor(425, 483)
    s.line(OLD, 433, 483, 446, 483, lineweight=35)
    s.compressor(454, 483, OLD, 16, 7, 4, -1)
    s.text(423, 470.5, 2.4, "SALES COMPRESSOR", 1, l=OLD)
    s.text(456, 470.5, 2.4, "TURBINE", 1, l=OLD)
    s.pipe(OLD, [(431, 487), (431, 498), (400, 498)], True)
    s.text(398, 500, 2.1, "TO AC-02 AND SALES", 2, l=OLD)
    # ------------------------------------------------ exhaust
    yE = 535
    s.pipe("EXHAUST", [(304, yG + 6), (304, yE), (500, yE)])
    s.pipe("EXHAUST", [(458, 489), (458, yE)])
    s.flow("EXHAUST", 380, yE, 1, 0)
    s.erase(500, yE - 9, 518, yE + 9)
    s.rect("EXHAUST", 500, yE - 9, 518, yE + 9)
    s.line("EXHAUST", 515.5, yE + 7, 503, yE + 7.5, lineweight=70)
    s.rect("EXHAUST", 504, yE + 9, 514, 572)
    s.text(509, 574.5, 2.4, "BYPASS STACK", 1)
    s.text(498, yE - 14, 3.0, "DM-01", 0)
    s.pipe("EXHAUST", [(518, yE), (533, yE)], True)
    s.poly(NEW, [(533, yE - 9), (543, yE - 19), (597, yE - 19), (607, yE - 9), (607, yE + 9), (597, yE + 19), (543, yE + 19), (533, yE + 9)], True)
    for i in range(7):
        x = 552 + i * 6
        s.line(NEW, x, yE - 14, x, yE + 14, lineweight=35)
        if i < 6:
            s.arc(NEW, x + 3, yE + (14 if i % 2 == 0 else -14), 3, 0 if i % 2 == 0 else 180, 180 if i % 2 == 0 else 360, lineweight=35)
    s.text(570, yE + 23, 3.2, "WHRU", 1)
    if not live:
        s.text(594, yE - 25, 2.1, f"{B['loop']['Q']:,.0f} kW")
    s.pipe("EXHAUST", [(607, yE), (622, yE)], True)
    s.rect("EXHAUST", 622, yE - 9, 632, 572)
    s.text(627, 574.5, 2.4, "MAIN STACK", 1)
    # ------------------------------------------------ hot-oil loop
    xs, xr, xb, xp = 552, 588, 566, 660
    HS, HR = "PIPE-HOT-OIL-SUPPLY", "PIPE-HOT-OIL-RETURN"
    pw = 60
    s.pipe(HS, [(xs, yE - 14), (xs, 345), (530, 345), (530, 319)], True, w=pw)
    s.flow(HS, xs, 440, 0, -1)
    s.pipe(HS, [(xs, 366), (xb, 366), (xb, 250)], True, w=pw)
    s.three_way(xs, 366, (1, 0), NEW)
    s.text(xs - 10.5, 371, 3.0, "TV-102", 2)
    s.pipe(HR, [(530, 301), (530, 250), (614, 250)], True, w=pw)
    s.pipe(HR, [(606, 250), (606, 214), (614, 214)], True, w=pw)
    pa = s.pump(620, 250, NEW, 5, True)
    pb = s.pump(620, 214, NEW, 5, True)
    s.pipe(HR, [(pa[0], pa[1]), (640, pa[1]), (640, 262), (xp, 262), (xp, 480), (xr, 480), (xr, yE - 14)], True, w=pw)
    s.pipe(HR, [(pb[0], pb[1]), (xp, pb[1]), (xp, 262)], w=pw)
    s.flow(HR, xp, 360, 0, 1)
    s.orifice(xp, 420, True)
    s.text(xp + 4.5, 418.8, 2.6, "FE-101")
    s.text(620, 238.5, 3.0, "P-01A", 1)
    s.text(620, 202.5, 3.0, "P-01B", 1)
    if not live:
        s.text(606, 196.5, 2.1, f"{D['pump']['q']:.0f} m3/h, {D['pump']['head']:.0f} m, ONE SPARE", 0)
    s.drum(612, 425, 34, 14, NEW)
    s.text(620, 435, 3.0, "TK-01", 1)
    s.text(604, 413, 2.1, "EXPANSION TANK", 0)
    s.pipe(HR, [(600, 418), (600, 250)], w=35)
    s.pipe("NITROGEN", [(634, 450), (602, 450), (602, 432)], True)
    s.text(636, 449, 2.4, "NITROGEN")
    # ------------------------------------------------ reboiler and regenerator
    s.shell_tube(502, 310, 66, 18, NEW, "right")
    s.text(486, 323, 3.2, "E-01A/B", 0)
    s.text(498, 294.5, 2.1, "AMINE REBOILER", 0)
    if not live:
        s.text(498, 290.5, 2.1, f"{P.M1['duty']:,.0f} kW", 0)
    s.column(430, 292, 398, 18, OLD, 7)
    s.text(430, 414, 2.4, "AMINE REGENERATOR", 1, l=OLD)
    s.pipe("PIPE-AMINE", [(439, 300), (450, 300), (450, 282), (492, 282), (492, 301)], True, w=50)
    s.pipe("PIPE-AMINE", [(482, 319), (482, 336), (439, 336)], True, w=50)
    s.pipe(OLD, [(341, 391), (341, 362), (421, 362)], True)
    s.pipe(OLD, [(430, 287.5), (430, 262), (381, 262), (381, 420), (381, 460), (349, 460)], True)
    s.exch(381, 362, OLD, 7)
    s.text(389.5, 367, 2.4, "E-02", 0, l=OLD)
    s.air_cooler(381, 432, OLD, 18)
    s.text(393, 431, 2.4, "AC-03", 0, l=OLD)
    s.rect(OLD, 446, 236, 474, 250)
    s.text(460, 243.6, 2.1, "FIRED REBOILER", 3, l=OLD)
    s.text(460, 239.6, 2.1, "(STANDBY)", 3, l=OLD)
    s.pipe(OLD, [(430, 266), (460, 266), (460, 250)], True)
    s.pipe(OLD, [(446, 243), (412, 243), (412, 325), (421, 325)], True, jumps=[(412, 262)])
    # ------------------------------------------------ streams
    pr = oil_pressures()
    m3, m1, L, ex = P.M3, P.M1, B["loop"], B["derived"]["exhaustKgS"]
    ds, dt = m3["design"]["rate"]["s"]["dp"], m3["design"]["rate"]["t"]["dp"]
    gas = lambda p, t: (p + 101.3) * 18 / (0.9 * 8.314 * (t + 273.15))
    exh = lambda t: 101300 * 0.95 / (287 * (t + 273.15))
    pc, ph = B["pressure"]["C5"], B["pressure"]["H1"]
    ma = 2 * m1["cold"]["m"]
    rv = 1 / (0.2 / 1.13 + 0.8 / 1000)
    dv = D["duct"]
    back = dv["net"] + dv["coil"]
    S = [("Raw gas to E-03", "Gas", m3["cold"]["m"], 5, pc, gas(pc, 5), "NG-101"), ("Raw gas from E-03", "Gas", m3["cold"]["m"], 30, pc - ds, gas(pc - ds, 30), "NG-102"), ("Compressor discharge", "Gas", m3["hot"]["m"], 130, ph, gas(ph, 130), "NG-103"), ("Gas to AC-01", "Gas", m3["hot"]["m"], 105, ph - dt, gas(ph - dt, 105), "NG-104"),
         ("Exhaust, inlet turbine", "Gas", ex / 2, 480, back, exh(480), "EX-101"), ("Exhaust, sales turbine", "Gas", ex / 2, 480, back, exh(480), "EX-102"), ("Exhaust to coil", "Gas", ex, 480, back - 0.13, exh(480), "EX-103"), ("Exhaust to stack", "Gas", ex, L["exhaustOut"], None, exh(L["exhaustOut"]), "-"),
         ("Hot-oil supply", "Liquid", L["mOil"], L["supply"], pr["whru_out"], 900, "HO-101"), ("Hot oil from E-01", "Liquid", L["mOil"], L["ret"], pr["e_out"], 900, "HO-103"), ("Pump suction", "Liquid", L["mOil"], L["ret"], pr["suction"], 900, "HO-105"), ("Pump discharge", "Liquid", L["mOil"], L["ret"], pr["disch"], 900, "HO-106"),
         ("Amine to E-01", "Liquid", ma, 121, 125, 1000, "AM-101"), ("Amine from E-01", "20 % vapour", ma, 121, 105, rv, "AM-103/104")]
    pos = [(83, yG + 17), (178, yG), (208, 552), (139, 474), (304, 522), (458, 512), (482, yE), (614.5, yE), (xs, 400), (546, 250), (589, 250), (xp, 320), (470, 282), (460, 336)]
    for i, (x, y) in enumerate(pos):
        s.stream(x, y, i + 1)
    if live:
        s.save(path)
        return pos
    f = lambda v, n: "-" if v is None else f"{v:,.{n}f}"
    rows = [["STREAM"] + [str(i + 1) for i in range(len(S))]]
    c0, cw = 34, 41
    y0 = 172
    names = [x[0] for x in S]
    rows.append(["Description"] + names)
    rows.append(["Phase"] + [x[1] for x in S])
    rows.append(["Flow, kg/s"] + [f(x[2], 1 if x[2] > 100 else 2) for x in S])
    rows.append(["Temperature, °C"] + [f(x[3], 0) for x in S])
    rows.append(["Pressure, kPag"] + [f(x[4], 1 if x[4] is not None and x[4] < 5 else 0) for x in S])
    rows.append(["Density, kg/m3"] + [f(x[5], 2 if x[5] < 10 else 1 if x[5] < 100 else 0) for x in S])
    rows.append(["Volume flow, m3/h"] + [f(x[2] / x[5] * 3600, 0) for x in S])
    rows.append(["Line"] + [x[6] for x in S])
    s.table(25, y0, [c0] + [cw] * 14, rows, "STREAM TABLE, DESIGN CASE", tuple(range(1, 15)), 6.2, 2.15)
    # matches
    U = {u["id"]: u for u in B["units"]}
    nm = {x["id"]: x["name"].split(" (")[0] for x in B["streams"]}
    rng = lambda a: f"{a[0]}" if len(a) == 1 else f"{a[0]} to {a[-1]}"
    rows = [["UNIT", "HOT STREAM, °C", "COLD STREAM, °C", "DUTY, kW", "INTERVALS, HOT / COLD", "AREA, m2"]]
    short = {"H6": "Turbine exhaust", "H3": "Lean amine", "H1": "Inlet comp. discharge", "H5": "Lean glycol", "C2": "Amine reboiler", "C1": "Rich amine", "C5": "Inlet raw gas", "C3": "Rich glycol"}
    for q in B["pairs"]:
        if not q["unit"]:
            continue
        u = U[q["unit"]]
        rows.append([q["unit"], f"{q['hot']} {short[q['hot']]}, {u['hi']:.0f} to {u['ho']:.0f}", f"{q['cold']} {short[q['cold']]}, {u['ci']:.0f} to {u['co']:.0f}", f"{q['q']:,.0f}", f"{rng(q['hotInts'])} / {rng(q['coldInts'])}", f"{u['area']:,.0f}"])
    s.table(25, 105.5, [14, 72, 66, 22, 46, 20], rows, "HEAT EXCHANGE MATCHES", (3, 4, 5), 6.2, 2.15)
    s.notes(280, 107, "NOTES", [["Interval numbers are those of the heat cascade in the report, with a minimum approach of 10 °C (20 °C on exhaust matches)."], ["E-01 takes exhaust heat through the hot-oil loop, so amine never meets the exhaust duct. Oil 165 / 140 °C."],
                               ["E-02 and E-04 are already in the plant. E-04 (glycol) is not drawn here."], [f"Pump discharge is at the rated {D['pump']['dp']} kPa; the loop needs {D['loop']['total']:.0f} kPa at design flow."],
                               ["Oil never drops below " + f"{min(pr['suction'], pr['high'], pr['e_out']):.0f}" + " kPag anywhere in the loop, so it cannot boil or draw in air."], ["Exhaust flow is split equally between the turbines (assumed)."]], 2.4)
    s.text(700, 565, 3.5, "LEGEND")
    for k, (l, t) in enumerate(((NEW, "New raw gas line and equipment"), ("EXHAUST", "Turbine exhaust"), (HS, "Hot-oil supply"), (HR, "Hot-oil return"), ("PIPE-AMINE", "New amine line"), ("NITROGEN", "Nitrogen"), (OLD, "Existing plant"))):
        s.line(l, 700, 558 - 6 * k, 718, 558 - 6 * k)
        s.text(722, 557.1 - 6 * k, 2.5, t)
    s.stream(709, 515, "n")
    s.text(722, 514.1, 2.5, "Stream number, see table")
    rows = [["RESULT", ""], ["Heat recovered from exhaust", f"{L['Q']:,.0f} kW"], ["Heat recovered from discharge gas", f"{m3['duty']:,.0f} kW"], ["Fired reboiler duty avoided", f"{m1['duty']:,.0f} kW"], ["Exhaust to stack", f"{L['exhaustOut']:.0f} °C"], ["Hot-oil circulation", f"{L['m3h']:.0f} m3/h"], ["Capital cost", f"${B['econ']['capex'] / 1e6:.2f} M"]]
    s.table(700, 500, [72, 32], rows, None, (1,), 6.4, 2.4)
    return s.save(path)


if __name__ == "__main__":
    print({k: round(v, 1) for k, v in oil_pressures().items()})
    if "--live" in sys.argv:
        json.dump(main(os.path.join(sys.argv[1], "HR-PFD-LIVE.dxf"), True), open(os.path.join(sys.argv[1], "HR-PFD-LIVE.json"), "w"))
    else:
        main(os.path.join(sys.argv[1], "HR-PFD-01.dxf"))
