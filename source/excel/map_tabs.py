"""Finding your way round the workbook: the Model Map, the divider tabs, and the line under each header that says what a tab reads and feeds.

The map is drawn with real shapes. This file lists them with their live figures; make_xlsm.py puts them on the tab.
"""
import collections
import re
from types import SimpleNamespace

from openpyxl.styles import Alignment, Border, Side
from openpyxl.utils import get_column_letter as CL

import xlkit
from xlkit import LGREY, NAVY, fill, font, hair, thin

ROW = 18                                       # pixels in a 13.5 pt row
INK, GREY, BLUE = "262626", "6B6B6B", "0000FF"


def ns(d):
    return SimpleNamespace(**{k: v for k, v in d.items() if not k.startswith("__")})


# ====================================================================================== what each tab reads and feeds, from the formulas themselves
def graph(d):
    g = ns(d)
    home = {k: re.match(r"'?([^'!]+)'?!", v).group(1) for k, v in g.NAMES.items()}
    reads = collections.defaultdict(collections.Counter)
    for n in g.ORDER:
        for row in g.S[n].ws.iter_rows(min_row=5):
            for c in row:
                v = c.value
                if not (isinstance(v, str) and v.startswith("=")) or "HYPERLINK" in v:
                    continue
                t = re.sub(r'"[^"]*"', "", v)
                for q in re.findall(r"'([^']+)'!", t):
                    reads[n][q] += 1
                for w in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", re.sub(r"'[^']+'!\$?[A-Z]+\$?\d+(?::\$?[A-Z]+\$?\d+)?", "", t)):
                    if w in home and not (w == "Recommended" and n in ("DCF", "Data Sheets")):          # only a word in their headings
                        reads[n][home[w]] += 1
    return reads


SKIP = {"Cover", "Model Map", "Dashboard", "Checks", "Nomenclature", "Inputs"}         # they show results from everywhere, so they are left out of "Feeds"


def strips(d):
    g = ns(d)
    reads = graph(d)
    real = [n for n in g.ORDER if n not in g.DIVIDERS]
    for n in real:
        if n in ("Cover", "Model Map"):
            continue
        takes = [m for m in real if m != n and reads[n][m] and m not in ("Checks",)]
        feeds = [m for m in real if m != n and reads[m][n] and m not in SKIP]
        if n == "Inputs":                               # the results it shows come back from the model; what it needs is the assumptions
            takes, feeds = ["Assumptions"], ["the whole model"]
        if len(takes) > 9:
            takes = ["most of the model"]
        if len(feeds) > 9:
            feeds = ["the whole model" if n == "Assumptions" else "most of the model"]
        g.S[n].strip(takes, feeds)
    d["READS"] = reads
    return reads


# ====================================================================================== live figures
def figures(d):
    """Short live text for each tab, and the numbers of the roll-up. Values are formulas; the map and the dividers show them."""
    g = ns(d)
    I, CF, HO, NET, TG, RU = g.I, g.CF, g.HO, g.NET, g.TG, g.RU
    pick = lambda f: "CHOOSE(Sel_No," + ",".join(f(o) for o in ("S1", "S2", "S4")) + ")"
    out = lambda k: pick(lambda o: CF[o][k])
    drv = lambda k: pick(lambda o: f"'DCF'!{CF[o]['drv'][k]}")
    yr1 = lambda k: pick(lambda o: f"INDEX('DCF'!${CL(CF[o]['first'])}${CF[o]['rows'][k]}:${CL(CF[o]['last'])}${CF[o]['rows'][k]},2+Live_Delay)")
    M = lambda x: f'TEXT(({x})/1000000,"$#,##0.00""M"";($#,##0.00""M"")")'
    K = lambda x: f'TEXT(({x})/1000,"$#,##0""k"";($#,##0""k"")")'
    N = lambda x, f="#,##0": f'TEXT({x},"{f}")'
    hot = lambda k: f"'Hot Oil Loop'!{HO[k]}"
    X = lambda j: f"'Exergy'!{CL(g.XC0 + j)}{g.XG['psi']}"
    s2_heat = f"'Options Summary'!G{RU['qh']}"
    share = f"{out('pvcarbon')}/({out('pvfuel')}+{out('pvcarbon')}+{out('pvpower')})"
    ids = f"'Data Sheets'!$D${g.HX['S2']['rows']['id']}:${CL(3 + g.HXN)}${g.HX['S2']['rows']['id']}"
    tab = {
        "Inputs": "=Live_Case_Name",
        "Assumptions": f'={N(g.ASSUME_N, "0")}&" numbers"',
        "Dashboard": f'="S2: NPV "&{M(CF["S2"]["npv"])}',
        "Options Summary": '=Recommended&" ranks first"',
        "Sensitivity": f'=IF({g.BE[0]}<0,"Pays even with free gas","Breakeven gas "&{N(g.BE[0], "$0.00")}&"/GJ")',
        "Monte Carlo": f'="P50: "&{M(g.MCS["p50"])}',
        "Stream Table": f'="Heat needed: "&{N(g.COLD_TOTAL + "/1000", "0.0")}&" MW"',
        "Pinch Targets": f'="Least fired heat: "&{N(TG["S1"]["qh"] + "/1000", "0.00")}&" MW"',
        "Stream Matches": f'="Recovered in S2: "&{N(g.MT["S2"]["total"] + "/1000", "0.0")}&" MW"',
        "Heat by Interval": f'=IF({g.HN["S2"]["feas"]}=0,"Every match is feasible","Some matches fail")',
        "Exchanger Sizing": '="126 shells per exchanger"',
        "Exchanger Network": f'="Fired heat: "&{N("(" + g.BASE_QH + ")/1000", "0.0")}&" to "&{N(s2_heat, "0.0")}&" MW"',
        "Hot Oil Loop": f'="Oil at "&{N("Live_Oil", "0")}&" °C, "&{N(hot("m3h"), "0")}&" m³/h"',
        "Data Sheets": f'="S2: "&COUNTIF({ids},"E-*")&" exchangers"',
        "Mechanical": f'={N(g.ME["C2"]("sh"), "0")}&" mm plate"',
        "Piping": f'={N("Out_LoopDp", "0")}&" kPa loss"',
        "Capital Cost": f'="S2: "&{M(g.CAPEX["S2"])}',
        "DCF": f'="S2: IRR "&IF(ISNUMBER({CF["S2"]["irr"]}),{N(CF["S2"]["irr"], "0%")},"n/a")',
        "NPV Waterfall": f'="Carbon is "&{N(share, "0%")}&" of savings"',
        "With vs Without": f'="Saves "&{K(yr1("pretax"))}&" a year"',
        "Forecast": f'="Net income "&{K(yr1("nopat"))}',
        "Operability": f'={N(g.OP["r_fired"] + "/1000", "0.00")}&" MW fired"',
        "Turbine Trip": f'="Lowest duty: "&{N(g.TP["r_min"], "0%")}',
        "Exergy": f'="Efficiency: "&{N(X(0), "0%")}&" to "&{N(X(3), "0%")}',
        "Drawings": '="13 sheets, 4 views"',
        "Checks": f'=COUNT({g.CKR})-Checks_Failing&" of "&COUNT({g.CKR})&" pass"',
        "Nomenclature": '="E-01, H6, pinch, NPV"',
        "Sizing Trials": '="Every shell tried"',
    }
    f = {
        "sel": ("Option shown", '=Sel_Option&"  "&CHOOSE(Sel_No,"Process heat recovery","Exhaust heat with hot-oil loop","Amine steam-ratio trim")'),
        "dqh": ("Fired heat saved", f'={N(drv("dqh") + "/1000", "0.00")}&" MW"'),
        "gj": ("Fuel gas saved", f'={N(yr1("gj"))}&" GJ"'),
        "co2": ("CO2e avoided", f'={N(yr1("co2"))}&" t"'),
        "mwh": ("Electricity, fans less pumps", f'=TEXT({yr1("fan")}-{yr1("pumpMwh")},"#,##0;(#,##0)")&" MWh"'),
        "cap": ("Capital cost", "=" + M(drv("cap"))),
        "gas": ("Gas price", f'={N(yr1("gas"), "$0.00")}&"/GJ"'),
        "co2p": ("Carbon value", f'={N(yr1("carbon"), "$0")}&"/t"'),
        "pow": ("Electricity price", f'={N("Live_Power", "$0")}&"/MWh"'),
        "omr": ("O&M rate", f'={N(I["om"], "0%")}&" of capital"'),
        "fuelS": ("Fuel gas savings", "=" + K(yr1("fuelSav"))),
        "co2S": ("Carbon savings", "=" + K(yr1("carbonSav"))),
        "powS": ("Electricity savings", "=" + K(yr1("powerSav"))),
        "omS": ("O&M", "=" + K(yr1("om"))),
        "ebitda": ("EBITDA", "=" + K(yr1("pretax"))),
        "tax": ("Income tax", "=" + K(yr1("taxpaid"))),
        "fcf": ("Free cash flow", "=" + K(yr1("cash"))),
        "irr": ("IRR and payback", f'=IF(ISNUMBER({out("irr")}),{N(out("irr"), "0%")},"n/a")&"  |  "&IF(ISNUMBER({out("payback")}),{N(out("payback"), "0.0")}&" years","n/a")'),
        "pv": ("PV of cash flows", "=" + M(f"{out('npv')}+{drv('cap')}")),
        "capn": ("Capital cost", "=" + M(f"-{drv('cap')}")),
        "npv": ("NPV", "=" + M(out("npv"))),
        "score": ("Decision score", '=TEXT(CHOOSE(Sel_No,' + ",".join(f"'Options Summary'!{CL(9 + j)}{g.dmT}" for j in (2, 3, 1)) + '),"0.00")&" of 5, rank "&CHOOSE(Sel_No,' + ",".join(f"'Options Summary'!{CL(9 + j)}{g.dmT + 1}" for j in (2, 3, 1)) + ")"),
        "life": ("Years and discount rate", '=Live_Life&" years at "&TEXT(Live_Disc,"0%")'),
    }
    return tab, f


# ====================================================================================== dividers
def dividers(d, FIG):
    g = ns(d)
    for i, (dv, col, line, names) in enumerate(q for q in g.SECTIONS if q[0]):
        sh = g.S[dv]
        ws = sh.ws
        for c, w in zip("ABCDEF", (2.5, 3, 30, 74, 46, 3)):
            ws.column_dimensions[c].width = w
        for r, h in {1: 12, 2: 16, 3: 14, 4: 44, 5: 20, 6: 24, 7: 5, 8: 20, 9: 18}.items():
            ws.row_dimensions[r].height = h
        for r in range(1, 7):
            for c in range(1, 7):
                ws.cell(row=r, column=c).fill = fill(NAVY)
        for c in range(1, 7):
            ws.cell(row=7, column=c).fill = fill(col if col != "1F3864" else "8497B0")
        x = ws.cell(row=2, column=3, value=xlkit.MODEL_NAME)
        x.font = font("C9D3E6", False, 9)
        x = ws.cell(row=4, column=3, value=dv.replace(" >>", ""))
        x.font, x.alignment = font("FFFFFF", True, 28), Alignment(vertical="center")
        x = ws.cell(row=5, column=3, value=line)
        x.font, x.alignment = font("D6DCE4", False, 11), Alignment(vertical="center")
        x = ws.cell(row=2, column=5, value="=HYPERLINK(\"#'Model Map'!A1\",\"Model Map\")")
        x.font, x.alignment = font("FFFFFF", False, 9, underline="single"), Alignment(horizontal="right")
        sh.heads(9, 3, ["Tab", "What It Shows", "Live Figure"], align="left")
        for k, n in enumerate(names):
            r = 10 + k
            ws.row_dimensions[r].height = 21
            x = ws.cell(row=r, column=3, value=f"=HYPERLINK(\"#'{n}'!A1\",\"{n}\")")
            x.font = font(NAVY, True, 10, underline="single")
            sh.put(r, 4, g.DESC[n], "label", size=10)
            sh.put(r, 5, f"='Model Map'!{FIG[n]}", "link", size=10)
            for c in (3, 4, 5):
                ws.cell(row=r, column=c).alignment = Alignment(vertical="center", indent=0 if c < 5 else 1)
                ws.cell(row=r, column=c).border = Border(bottom=hair)
        ws.sheet_view.zoomScale = 110
        sh.print_setup(f"A1:F{10 + len(names)}", titles=False)
        d.setdefault("DIV_END", {})[dv] = 10 + len(names)


# ====================================================================================== the map
def model_map(d):
    g = ns(d)
    sh = g.S["Model Map"]
    ws = sh.ws
    for c in range(2, 14):
        ws.column_dimensions[CL(c)].width = 19            # wide enough for the drawing in Excel for Windows and for Mac
    LAST = 13
    sh.title("Model Map", last_col=LAST)
    top = sum(xlkit.TOP) * 96 / 72
    B, L = [], []
    fr = lambda t, sz=900, b=0, col=INK, i=0: {"t": t, "sz": sz, "b": b, "col": col, "i": i}
    # ---------------------------------------------------------------- where the live figures sit: a table under the drawings
    tab, f = figures(d)
    A_ROWS, B_ROWS = 34, 23
    r1 = 5                                      # first drawing, how the tabs connect
    r2 = r1 + 1 + A_ROWS + 1                    # second drawing, how the numbers roll up
    rf = r2 + 1 + B_ROWS + 1                    # table of figures
    sh.section(r1, "How the Tabs Connect", 2, LAST, note="Click a box to open its tab. Arrows follow the order of calculation.")
    sh.section(r2, "How the Numbers Roll Up to NPV, First Operating Year", 2, LAST, note="Follows the option picked on Inputs")
    sh.section(rf, "Live Figures Shown on the Map", 2, LAST)
    FIG, ref = {}, {}
    cells = [(n, n, v) for n, v in tab.items()] + [(k, lab, v) for k, (lab, v) in f.items()]
    per = -(-len(cells) // 3)
    for i, (k, lab, v) in enumerate(cells):
        r, c = rf + 1 + i % per, 2 + 4 * (i // per)
        sh.put(r, c, lab, "label")
        sh.put(r, c + 2, v, "calc")
        FIG[k] = f"${CL(c + 2)}${r}"
        ref[k] = f"'Model Map'!{FIG[k]}"
    END = rf + per + 1

    def box(key, x, y, w, h, name, what=None, fig=None, kind="calc", link=None, size=1000):
        """One tab or one number. kind: input (yellow, blue text), calc (white), result (navy), check (green)."""
        look = {"input": ("FFFFCC", NAVY, BLUE, "404040", BLUE, "flowChartInputOutput"), "calc": ("FFFFFF", NAVY, NAVY, "595959", INK, "rect"), "result": (NAVY, NAVY, "FFFFFF", "D6DCE4", "FFFFFF", "roundRect"),
                "check": ("E2EFDA", "548235", "375623", "595959", "375623", "flowChartDecision"), "plain": ("F2F2F2", "A6A6A6", INK, "595959", INK, "rect")}[kind]
        paras = [[fr(name, size, 1, look[2])]] + ([[fr(what, 800, 0, look[3])]] if what else [])
        B.append({"key": key, "x": x, "y": y, "w": w, "h": h, "prst": look[5], "fill": look[0], "line": look[1], "lw": 12700, "paras": paras, "anchor": "t" if fig else "ctr", "link": link, "name": "Box " + name,
                  "ins": (3, 5, 3, 2), **({"adj": {"adj": 12000}} if kind == "result" else {})})
        if fig:
            vh = 15
            B.append({"key": key + "_v", "x": x + (12 if kind == "input" else 2), "y": y + h - vh - 5, "w": w - (24 if kind == "input" else 4), "h": vh, "ref": ref[fig], "font": {"sz": 900, "b": 1, "col": look[4]}, "link": link, "ins": (0, 0, 0, 0), "name": "Live " + name})

    def note(x, y, w, h, t, sz=800, al="ctr", col=GREY, b=0, i=0):
        B.append({"x": x, "y": y, "w": w, "h": h, "text": 1, "paras": [[fr(q, sz, b, col, i)] for q in t.split("\n")], "al": al, "ins": (0, 0, 0, 0), "anchor": "ctr", "name": "Label"})

    def line(a, b, **k):
        L.append({"from": a, "to": b, **k})
    # ---------------------------------------------------------------- drawing 1: five steps, left to right
    x0, y0 = 28, top + (r1 - 4) * ROW + 4
    LW, GAP = 246, 58
    lx = [x0 + i * (LW + GAP) for i in range(5)]
    BW, BH, STEP = 222, 62, 80
    hy = y0 + 32
    by = [hy + 44 + i * STEP for i in range(5)]
    lane_h = 44 + 5 * STEP - (STEP - BH) + 12
    heads = [("1  Inputs", "FFD966", INK), ("2  Process Design", "2F5597", "FFFFFF"), ("3  Equipment", "8497B0", "FFFFFF"), ("4  Financials", NAVY, "FFFFFF"), ("5  Results", NAVY, "FFFFFF")]
    for i, (t, bg, fg) in enumerate(heads):
        B.append({"x": lx[i], "y": hy, "w": LW, "h": lane_h, "fill": "F2F2F2", "back": 1, "name": "Panel"})
        B.append({"key": f"head{i}", "x": lx[i], "y": hy, "w": LW, "h": 32, "prst": "homePlate", "adj": {"adj": 35000}, "fill": bg, "paras": [[fr(t, 1200, 1, fg)]], "name": "Step", "link": {0: "Inputs >>", 1: "Process Design >>", 2: "Equipment >>", 3: "Financials >>", 4: "Results >>"}[i]})
    bx = [x + (LW - BW) / 2 for x in lx]
    HW = (BW - 8) / 2
    T = lambda col, row, n, what, kind="calc", key=None: box(key or n, bx[col], by[row], BW, BH, n, what, n, kind, n)

    def pair(col, row, a, b):
        for j, n in enumerate((a, b)):
            box(n, bx[col] + j * (HW + 8), by[row], HW, BH, n, None, n, "calc", n, 900)
    T(0, 0, "Inputs", "Case, prices and switches", "input")
    T(0, 1, "Assumptions", "Design, cost and tax basis", "input")
    T(1, 0, "Stream Table", "11 streams to heat or cool")
    T(1, 1, "Pinch Targets", "Best any design could do")
    T(1, 2, "Stream Matches", "Which streams trade heat")
    T(1, 3, "Heat by Interval", "Second-law check of the matches")
    T(2, 0, "Exchanger Sizing", "Cheapest shell that does the duty")
    T(2, 1, "Exchanger Network", "Heaters and coolers left over")
    T(2, 2, "Hot Oil Loop", "Exhaust coil, reboiler and pump")
    T(2, 3, "Data Sheets", "Every exchanger, step by step")
    pair(2, 4, "Mechanical", "Piping")
    T(3, 0, "Capital Cost", "Equipment, installation, contingency")
    T(3, 1, "DCF", "Free cash flow of S1, S2 and S4")
    T(3, 2, "NPV Waterfall", "Fuel, carbon, tax and capital, step by step")
    T(3, 3, "With vs Without", "Plant today against the project")
    T(3, 4, "Forecast", "Income, cash flow, balance sheet")
    T(4, 0, "Dashboard", "Key results and charts", "result")
    T(4, 1, "Options Summary", "Four options scored side by side", "result")
    T(4, 2, "Sensitivity", "What moves NPV, and breakevens", "result")
    T(4, 3, "Monte Carlo", "1,000 random runs", "result")
    # start here
    note(bx[0], by[2] - 8, BW, 74, "Start here", 1000, "l", NAVY, 1)
    B[-1]["paras"] += [[fr("1. Pick a case on Inputs, or change a", 850)], [fr("    price, and read the result there.", 850)], [fr("2. See the charts on Dashboard.", 850)], [fr("3. Open a box here to trace a number.", 850)]]
    B[-1]["anchor"] = "t"
    # key to the shapes
    ky = by[3] + 20
    note(bx[0], ky - 20, BW, 16, "Shapes", 1000, "l", NAVY, 1)
    for j, (kind, t) in enumerate((("input", "Input: you may change it"), ("calc", "Calculation"), ("result", "Result"), ("check", "Check"))):
        look = {"input": ("FFFFCC", NAVY, "flowChartInputOutput"), "calc": ("FFFFFF", NAVY, "rect"), "result": (NAVY, NAVY, "roundRect"), "check": ("E2EFDA", "548235", "flowChartDecision")}[kind]
        B.append({"x": bx[0], "y": ky + j * 26, "w": 40, "h": 19, "prst": look[2], "fill": look[0], "line": look[1], "lw": 9525, "name": "Key"})
        note(bx[0] + 50, ky + j * 26, BW - 50, 19, t, 850, "l", INK)
    # arrows inside the steps
    for a, b in (("Stream Table", "Pinch Targets"), ("Pinch Targets", "Stream Matches"), ("Stream Matches", "Heat by Interval"), ("Exchanger Sizing", "Exchanger Network"), ("Exchanger Network", "Hot Oil Loop"), ("Hot Oil Loop", "Data Sheets"),
                 ("Capital Cost", "DCF"), ("DCF", "NPV Waterfall"), ("NPV Waterfall", "With vs Without"), ("With vs Without", "Forecast"), ("Sensitivity", "Monte Carlo")):
        line((a, "b"), (b, "t"), head=0 if a in ("NPV Waterfall", "With vs Without") else 1)
    line(("Options Summary", "t"), ("Dashboard", "b"))
    line((bx[2] + BW / 2, by[3] + BH), (bx[2] + BW / 2, by[4]))
    # arrows between the steps
    s = {"lw": 22225, "col": NAVY}
    line(("Inputs", "r"), ("Stream Table", "l"), **s)
    line(("Assumptions", "r"), ("Stream Table", "l"), bend=0.22, **s)
    line(("Stream Matches", "r"), ("Exchanger Sizing", "l"), bend=0.22, **s)
    line(("Exchanger Network", "r"), ("Capital Cost", "l"), bend=0.22, **s)
    line(("Exchanger Network", "r"), ("DCF", "l"), **s)
    line(("Hot Oil Loop", "r"), ("DCF", "l"), bend=0.22, **s)
    line(("DCF", "r"), ("Options Summary", "l"), **s)
    line(("DCF", "r"), ("Sensitivity", "l"), bend=0.22, **s)
    g_ = lambda i: bx[i] + BW + 22
    for i, y, t in ((0, by[0] + BH / 2 - 26, "plant\ndata"), (1, by[0] + BH / 2 - 26, "heat\nduties"), (2, by[0] + BH / 2 - 26, "size\nand cost"), (2, by[1] + BH / 2 - 26, "fuel\nsaved"), (3, by[1] + BH / 2 - 26, "NPV\nand IRR")):
        note(g_(i), y, 52, 22, t, 750, "ctr", "404040", 0, 1)
    # prices run over the top, straight to the financials
    yb = y0 + 12
    px, qx = lx[0] + LW / 2, lx[3] + LW / 2
    line((px, hy), (px, yb), head=0, **s)
    line((px, yb), (qx, yb), head=0, **s)
    line((qx, yb), (qx, hy), **s)
    note((px + qx) / 2 - 190, yb - 9, 380, 18, "gas, carbon and power prices, tax, discount rate, project life", 850, "ctr", "404040", 0, 1)
    B[-1]["fill"] = "FFFFFF"
    # the supporting tabs
    sy = hy + lane_h + 34
    PH = 74
    groups = [("Operation >>", "Operation", "8497B0", ["Operability", "Turbine Trip", "Exergy"], 3.0), ("Backup >>", "Backup", "595959", ["Drawings", "Checks", "Nomenclature", "Sizing Trials"], 4.0)]
    total_w = lx[4] + LW - x0
    unit = (total_w - 20 * (len(groups) - 1)) / sum(q[4] for q in groups)
    x = x0
    for dv, t, col, names, share in groups:
        w = share * unit
        B.append({"x": x, "y": sy, "w": w, "h": PH, "fill": "F2F2F2", "back": 1, "name": "Panel"})
        B.append({"key": "grp" + t, "x": x, "y": sy, "w": 22, "h": PH, "fill": col, "name": "Group", "link": dv, "paras": [[fr(t, 900, 1, "FFFFFF")]], "ins": (0, 0, 0, 0), "vert": 1})
        inner = w - 22 - 12
        bw = (inner - 8 * (len(names) - 1)) / len(names)
        for j, n in enumerate(names):
            kind = "check" if n == "Checks" else "calc"
            if n == "Checks":
                box(n, x + 28 + j * (bw + 8), sy + 3, bw, PH - 6, "Checks", None, None, "check", n, 900)
                B.append({"x": x + 28 + j * (bw + 8), "y": sy + PH / 2 + 5, "w": bw, "h": 14, "ref": ref["Checks"], "font": {"sz": 750, "b": 0, "col": "375623"}, "link": n, "ins": (0, 0, 0, 0), "name": "Live Checks"})
                B[-2]["paras"], B[-2]["ins"] = [[fr("Checks", 900, 1, "375623")]], (0, 0, 0, 12)
            else:
                box(n, x + 28 + j * (bw + 8), sy + 10, bw, PH - 20, n, None, n, kind, n, 900)
        x += w + 20
    note(x0, sy - 26, 420, 18, "Also in the model, fed by the design and checked on every change", 900, "l", "404040", 1)
    need = (sy + PH + 10 - (top + (r1 - 4) * ROW)) / ROW
    assert A_ROWS - 1.2 < need <= A_ROWS + 0.2, need
    # ---------------------------------------------------------------- drawing 2: four products, one sum, one discounting
    z0 = top + (r2 - 4) * ROW + 16
    H, P = 60, 98
    ys = [z0 + 16 + i * P for i in range(4)]
    c1, c2, c3, c4, c5, c6 = 28, 268, 508, 728, 984, 1262
    wa, wb = 176, 150

    def num(key, x, y, w, t, where, kind="calc", link=None, h=H, big=0):
        look = {"input": ("FFFFCC", NAVY, INK, BLUE), "calc": ("FFFFFF", NAVY, INK, NAVY), "result": (NAVY, NAVY, "FFFFFF", "FFFFFF")}[kind]
        B.append({"key": "n_" + key, "x": x, "y": y, "w": w, "h": h, "prst": "flowChartInputOutput" if kind == "input" else "roundRect" if kind == "result" else "rect", "fill": look[0], "line": look[1], "lw": 12700,
                  "paras": [[fr(t, 900, 1, look[2])]], "anchor": "t", "ins": (2, 5, 2, 0), "link": link, "name": "Number " + t, **({"adj": {"adj": 12000}} if kind == "result" else {})})
        B.append({"x": x, "y": y + 19, "w": w, "h": 20 if not big else 26, "ref": ref[key], "font": {"sz": 1100 if not big else 1600, "b": 1, "col": look[3]}, "link": link, "ins": (0, 0, 0, 0), "name": "Live " + t})
        B.append({"x": x, "y": y + h - 17, "w": w, "h": 12, "text": 1, "paras": [[fr(where, 700, 0, "7F7F7F" if kind != "result" else "C9D3E6", 1)]], "ins": (0, 0, 0, 0), "anchor": "ctr", "link": link, "name": "Tab"})

    def sign(x, y, t):
        B.append({"x": x - 10, "y": y - 10, "w": 20, "h": 20, "prst": "ellipse", "fill": "D9D9D9", "paras": [[fr(t, 1100, 1, NAVY)]], "ins": (0, 0, 0, 1), "name": "Sign"})
    num("dqh", c1, ys[0], wa, "Fired heat saved", "Exchanger Network, Hot Oil Loop", link="Exchanger Network")
    num("gj", c2, ys[0], wa, "Fuel gas saved", "DCF, Operating Drivers", link="DCF")
    num("co2", c2, ys[1], wa, "CO2e avoided", "DCF, Operating Drivers", link="DCF")
    num("mwh", c2, ys[2], wa, "Net electricity", "DCF, Operating Drivers", link="DCF")
    num("cap", c2, ys[3], wa, "Capital cost", "Capital Cost", link="Capital Cost")
    for i, (k, t, w_) in enumerate((("gas", "Gas price", "Inputs"), ("co2p", "Carbon value", "Inputs, Assumptions"), ("pow", "Power price", "Inputs"), ("omr", "O&M rate", "Assumptions"))):
        num(k, c3, ys[i], wb, t, w_, "input", w_.split(",")[0])
    for i, (k, t) in enumerate((("fuelS", "Fuel gas savings"), ("co2S", "Carbon savings"), ("powS", "Electricity savings"), ("omS", "O&M cost"))):
        num(k, c4, ys[i], wa, t, "DCF, Free Cash Flow", link="DCF")
        sign((c2 + wa + c3) / 2 + 3, ys[i] + H / 2, "×")
        sign((c3 + wb + c4) / 2 - 3, ys[i] + H / 2, "=")
    line(("n_dqh", "r"), ("n_gj", "l"))
    note(c1 + wa - 2, ys[0] + H / 2 - 27, c2 - c1 - wa + 4, 22, "× hours\n÷ efficiency", 700, "ctr", "595959")
    line(("n_gj", "b"), ("n_co2", "t"))
    note(c2 + wa / 2 + 6, ys[0] + H + 8, 120, 14, "× emission factor", 750, "l", "595959")
    note(c1, ys[1] + 2, wa, 150, "How to read this", 1000, "l", NAVY, 1)
    B[-1]["paras"] += [[fr("Each row is a quantity from the design times a price from Inputs or Assumptions. The four rows add up to EBITDA.", 850)], [fr("Tax comes off, each year is discounted, and capital comes off last.", 850)]]
    B[-1]["anchor"] = "t"
    num("ebitda", c5, ys[0], wa, "EBITDA", "DCF, Free Cash Flow", link="DCF")
    num("tax", c5, ys[1], wa, "Income tax", "DCF, Free Cash Flow", link="DCF")
    num("fcf", c5, ys[2], wa, "Free cash flow", "DCF, Free Cash Flow", link="DCF")
    num("irr", c5, ys[3], wa, "IRR and payback", "DCF, Returns", "result", "DCF")
    for i, k in enumerate(("fuelS", "co2S", "powS", "omS")):
        line(("n_" + k, "r"), ("n_ebitda", "l"), bend=0.5)
    sign((c4 + wa + c5) / 2 + 0, ys[0] + H / 2, "+")
    wc = 246
    num("pv", c6, ys[0], wc, "Present value of the yearly cash", "NPV Waterfall", link="NPV Waterfall")
    num("capn", c6, ys[1], wc, "Capital cost, year 0", "Capital Cost", link="Capital Cost")
    num("npv", c6, ys[2], wc, "Net present value", "NPV Waterfall", "result", "NPV Waterfall", big=1, h=H + 6)
    num("score", c6, ys[3], wc, "Decision score", "Options Summary", "result", "Options Summary")
    gap = lambda i: ys[i] + H + (P - H) / 2
    for xx, w_, a, b in ((c5, wa, "–", "="), (c6, wc, "–", "=")):
        sign(xx + w_ / 2, gap(0), a)
        sign(xx + w_ / 2, gap(1), b)
    line(("n_fcf", "b"), ("n_irr", "t"))
    line(("n_npv", "b"), ("n_score", "t"))
    line(("n_fcf", "r"), ("n_pv", "l"), bend=0.5)
    B.append({"x": c5 + wa + 1, "y": ys[1] + 6, "w": c6 - c5 - wa - 2, "h": 14, "ref": ref["life"], "font": {"sz": 750, "b": 0, "col": "595959"}, "ins": (0, 0, 0, 0), "name": "Live discounting", "fill": "FFFFFF"})
    need = (ys[3] + H + 8 - (top + (r2 - 4) * ROW)) / ROW
    assert B_ROWS - 1.2 < need <= B_ROWS + 0.2, need
    d["AMAP"].setdefault("shapes", {})["Model Map"] = {"boxes": B, "lines": L}
    ws.sheet_view.zoomScale = 90
    sh.print_setup(f"A1:{CL(LAST + 1)}{rf - 1}", titles=False)
    ws.page_setup.fitToHeight = 1
    d["MAP_END"] = (END, LAST)
    return FIG
