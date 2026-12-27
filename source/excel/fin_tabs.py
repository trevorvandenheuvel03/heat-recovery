"""Financial tabs: capital cost, the DCF of each option, the plant with and without the project, the accounting forecast and the NPV waterfall.

build_model.py calls these with its own namespace. Every annual tab has the same columns: labels in B, units in C, totals in D,
year 0 (construction) in F, then one column a year. Years 21 to 30 are grouped and closed; they fill only when the life is set above 20.
"""
from types import SimpleNamespace

from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter as CL

from charts import color_series, columns, labels, waterfall, waterfall_block
from xlkit import LGREY, NAVY, fill, font, hair, thick, thin

T0COL = 6                      # column F = year 0
OPEN = 20                      # operating years shown before the group
WHITE = "FFFFFF"
OPTN = {"S1": "S1  Process Heat Recovery", "S2": "S2  Exhaust Heat Recovery with Hot-Oil Loop", "S4": "S4  Amine Steam-Ratio Trim"}


def ns(d):
    return SimpleNamespace(**{k: v for k, v in d.items() if not k.startswith("__")})


def frame(sh, years, label=46):
    """Column widths of an annual tab, and the closed group for years 21 to 30."""
    d = sh.ws.column_dimensions
    for c, w in (("B", label), ("C", 9), ("D", 12), ("E", 2)):
        d[c].width = w
    for t in range(years + 1):
        d[CL(T0COL + t)].width = 8.9
    d.group(CL(T0COL + OPEN + 1), CL(T0COL + years), outline_level=1, hidden=True)
    sh.ws.sheet_properties.outlinePr.summaryRight = False


def bar(sh, r, c1, c2, text, hint=None):
    """Heading of one option on a tab that holds several. hint is the column for the line that says how to open a folded one."""
    ws = sh.ws
    sh.starts.add(r)
    for c in range(c1, c2 + 1):
        x = ws.cell(row=r, column=c)
        x.fill, x.border = fill("D9E1F2"), Border(top=Side(style="medium", color=NAVY))
    x = ws.cell(row=r, column=c1, value=f'="{text}"&IF(Recommended="{text[:2]}","  (best option in the live case)","")')
    x.font, x.alignment = font(NAVY, True, 12), Alignment(vertical="center")
    if hint:
        x = ws.cell(row=r, column=hint, value="Press + in the left margin to open")
        x.font, x.alignment = font("595959", False, 9, italic=True), Alignment(vertical="center")
    ws.row_dimensions[r].height, ws.row_dimensions[r + 1].height = 22, 6


def box(sh, r, c1, c2, title, rows):
    """Small two-column table with a navy bar: rows are (key, label, formula, format). Returns the cell of every key."""
    sh.section(r, title, c1, c2)
    out = {}
    for i, (k, lab, f, fmt) in enumerate(rows):
        rr = r + 1 + i
        sh.put(rr, c1, lab, "label", indent=1)
        sh.put(rr, c2, f, "calc", fmt, align="right")
        out[k] = f"${CL(c2)}${rr}"
    return out


# ====================================================================================== capital cost
def capital(d):
    """Capital by option, item by item: equipment, installation, contingency, the estimate factor."""
    g = ns(d)
    I, HO, NET, HOT = g.I, g.HO, g.NET, "'Hot Oil Loop'!"
    sh = g.S["Capital Cost"]
    for c, w in zip("BCDEFGHIJKLMNOP", [44, 34, 12, 12, 12, 3] + [11] * 9):
        sh.ws.column_dimensions[c].width = w
    LAST = 16
    sh.title("Capital Cost", None, LAST, units="$ in thousands")
    sh.section(5, "Capital Cost by Option", 2, 6)
    for c, t_ in ((3, "Basis"), (4, "S4"), (5, "S1"), (6, "S2")):
        x = sh.ws.cell(row=5, column=c, value=t_)
        x.font, x.alignment = font(WHITE, True, 9), Alignment(horizontal="left" if c == 3 else "right", vertical="center")
    zero = "=0"
    loop = lambda k: (zero, zero, f"={HOT}{HO[k]}")
    rows = [("hx", "Process exchangers", "Turton et al., area needed beyond today's", (zero, f"={NET['S1']['equip']}", f"={NET['S2']['equip']}"), "usdk", ""),
            ("cW", "Exhaust coil (WHRU)", "Turton et al.", loop("cW"), "k", ""),
            ("cU", "Hot-oil exchangers", "Turton et al.", loop("cU"), "k", ""),
            ("cP", "Oil pump", "Turton et al.", loop("cP"), "k", ""),
            ("allow", "Piping, tank, oil and controls", f'=TEXT({I["allowance"]},"0%")&" of the loop equipment"', loop("allow"), "k", ""),
            ("eq", "Equipment", "", None, "usdk", "sum"),
            ("inst", "Retrofit installation", f'=TEXT({I["install"]}-1,"0%")&" of equipment"', None, "k", ""),
            ("cont", "Contingency", f'=TEXT({I["contingency"]}-1,"0%")&" of the two lines above"', None, "k", ""),
            ("s4", "Controls and instrumentation", "Six-tenths rule on plant size", (f"={I['s4Base']}*({g.A('capacity')}/100)^{I['s4Exp']}", zero, zero), "k", ""),
            ("pre", "Capital before the estimate factor", "", None, "usdk", "sum"),
            ("adj", "Estimate factor", '=TEXT(Live_Capex,"0.00")&"x, from Inputs"', None, "k", ""),
            ("capex", "Capital cost", "", None, "usdk", "out"),
            ("units", "New units", "Coil, exchangers and pump set", (zero, f"={NET['S1']['units']}", f"={NET['S2']['units']}+IF({HOT}{HO['q']}>0,1+COUNTIF({HOT}$F${g.U0}:$F${g.U1},\">0\"),0)"), "int", "")]
    R = {k: 6 + i for i, (k, *_r) in enumerate(rows)}
    for k, lab, basis, f, fmt, style in rows:
        r = R[k]
        sh.put(r, 2, lab, "label", bold=bool(style), indent=0 if style else 1)
        sh.put(r, 3, basis or None, "note")
        for j, L in enumerate("DEF"):
            v = f[j] if f else {"eq": f"=SUM({L}{R['hx']}:{L}{R['allow']})", "inst": f"={L}{R['eq']}*({I['install']}-1)", "cont": f"=({L}{R['eq']}+{L}{R['inst']})*({I['contingency']}-1)",
                                "pre": f"=SUM({L}{R['eq']}:{L}{R['s4']})", "adj": f"={L}{R['pre']}*(Live_Capex-1)", "capex": f"={L}{R['pre']}+{L}{R['adj']}"}[k]
            sh.put(r, 4 + j, v, "calc", fmt, bold=bool(style), align="right" if k == "units" else None)
        if style == "sum":
            sh.total_line(r, 2, 6)
        if style == "out":
            sh.output(r, 2, 6)
    col = {"S4": 4, "S1": 5, "S2": 6}
    for o, c in col.items():
        g.name("Out_Capex_" + o, "Capital Cost", R["capex"], c)
    pick = lambda k: f"CHOOSE(Sel_No,$E${R[k]},$F${R[k]},$D${R[k]})"
    h0 = 29
    sh.section(h0, "Chart Data ($000)", 2, 13)
    steps = [("Exchangers", pick("hx"), "step"), ("WHRU coil", pick("cW"), "step"), ("Oil loop", f"{pick('cU')}+{pick('cP')}", "step"), ("Pipe, controls", f"{pick('allow')}+{pick('s4')}", "step"),
             ("Installation", pick("inst"), "step"), ("Contingency", pick("cont"), "step"), ("Factor", pick("adj"), "step"), ("Capital cost", pick("capex"), "total")]
    R["wf"] = waterfall_block(sh, h0 + 1, 2, steps, "k")
    fold(sh, h0 + 1, h0 + len(steps))
    sh.footnotes(20, ["AACE Class 5 estimate, −30 %/+50 %: good enough to rank options, not to approve spending.", "Exchangers already in the plant cost nothing while their area is large enough."],
                 "Turton et al. (2012), Appendix A, for equipment cost.", c2=6)
    sh.ws.freeze_panes = "B5"
    return {o: sh.ref(R["capex"], c) for o, c in col.items()}, {o: sh.ref(R["units"], c) for o, c in col.items()}, R


def capital_chart(d, R, w=20.4, h=11):
    r0, r1, cl, cp = R["wf"]
    return waterfall(ns(d).S["Capital Cost"].ws, r0, r1, cl, cp, "Capital Build-Up: Option Picked on Inputs ($000)", w, h)


# ====================================================================================== DCF
DCF_TOP = {"S2": 5, "S1": 90, "S4": 173}                  # heading row of each option on the one DCF tab; S1 and S4 are folded


def dcf(d, opt):
    g = ns(d)
    I, HO, NET, HX, A, srow = g.I, g.HO, g.NET, g.HX, g.A, g.srow
    n, last = g.YEARS, T0COL + g.YEARS
    cf, top = g.S["DCF"], DCF_TOP[opt]
    b0 = top + 2                                          # row of the three boxes
    if opt == "S1":                                       # built first
        frame(cf, n)
        cf.title("DCF Analysis", last_col=last, badge_col=T0COL + OPEN, units="$ in thousands, unless otherwise noted")
    bar(cf, top, 2, last, OPTN[opt], None if opt == "S2" else T0COL + 1)
    g.name("DCF_" + opt, "DCF", top, 2)
    # ---- basis: what the design tabs and the toggles hand over
    if opt == "S2":
        qh = f"='Exchanger Network'!{NET['S2']['heat'].split('!')[1]}+'Hot Oil Loop'!{HO['deficit']}"
        qc = f"={NET['S2']['cool']}"
    elif opt == "S1":
        qh, qc = f"={NET['S1']['heat']}", f"={NET['S1']['cool']}"
    else:
        cut = lambda s: f"MIN(0.4,Live_S4cut/100)*'Stream Table'!$K${srow(s)}*'Stream Table'!$J${srow(s)}"
        qh, qc = f"={g.BASE_QH}-{cut('C2')}", f"={g.BASE_QC}-{cut('H4')}"
    season = f"-(1-{A('inletPct')}/100)*{NET[opt]['c5rec']}" if opt in ("S1", "S2") else ""
    b1, b2 = T0COL + 1, T0COL + 9
    v1, v2 = CL(b1 + 6), CL(b2 + 6)
    pump = f"=Sw_Pump*('Hot Oil Loop'!{HO['pumpKw']}+{HX['S2']['dpkw']})" if opt == "S2" else f"=Sw_Pump*{HX['S1']['dpkw']}" if opt == "S1" else "=0"
    R_ = box(cf, b0, b1, b1 + 6, "Heat and Power Basis (kW)", [
        ("qhBase", "Fired heat today", f"={g.BASE_QH}", "n0"),
        ("qh", "Fired heat with the project", qh, "n0"),
        ("dqh", "Fired heat saved, yearly average (1)", f"={v1}{b0 + 1}-{v1}{b0 + 2}{season}", "n0"),
        ("qcBase", "Air cooling today", f"={g.BASE_QC}", "n0"),
        ("qc", "Air cooling with the project", qc, "n0"),
        ("dqc", "Air cooling saved, yearly average (1)", f"={v1}{b0 + 4}-{v1}{b0 + 5}{season}", "n0"),
        ("pump", "Pump and compression power added", pump, "n1")])
    R_.update(box(cf, b0, b2, b2 + 6, "Price and Finance Basis", [
        ("cap", "Capital cost", "=" + g.CAPEX[opt], "usdk"),
        ("disc", "Discount rate", "=Live_Disc", "pct"),
        ("tax", "Income tax rate", f"={I['tax']}*Sw_Tax", "pct"),
        ("life", "Project life, years", "=Live_Life", "n0"),
        ("gas", "Gas price, first year, $/GJ", "=Live_Gas", "usd2"),
        ("share", "Carbon price realized, share of TIER", "=Live_Carbon", "pct0"),
        ("dep", "Tax depreciation", "=SwIn_Dep", None)]))
    # ---- rows
    blocks = [("Operating Drivers", ["t", "phase", "util", "gj", "co2", "fan", "pumpMwh", "gas", "carbonPx", "carbon"]),
              ("Free Cash Flow ($000)", ["fuelSav", "carbonSav", "powerSav", "savings", "growth", "om", "pretax", "depNeg", "taxable", "taxpaid", "nopat", "depAdd", "capex", "cash", "cum"]),
              ("Present Value ($000)", ["dper", "df", "pv", "cumPv"]),
              ("Depreciation Schedule ($000)", ["ucc", "cca", "dep"]),
              ("Backup: Payback and Sensitivity Rows", ["opi", "flag", "pb", "dpb", "date", "cashAll", "pvFuel", "pvCarbon", "pvPower", "pvGJ", "pvCarbon100", "dfFlag", "pvDep"] + (["incr"] if opt == "S2" else []))]
    RR, BAR = {}, {}
    rr = b0 + 10
    for t_, keys in blocks:
        BAR[t_] = rr
        for k in keys:
            rr += 1
            RR[k] = rr
        rr += 2
    RR["year"] = BAR["Operating Drivers"]
    end = rr
    yr = lambda c: f"={I['startYear']}-1+{CL(c)}{RR['t']}"
    for i, (t_, keys) in enumerate(blocks):
        cf.years(BAR[t_], t_, T0COL, n, "Unit" if i == 0 else "", "Total" if i < 2 else None, yr=yr if i == 0 else lambda c: f"={CL(c)}${RR['year']}")
    lab = {"t": ("Period", ""), "phase": ("Phase", ""), "util": ("Utilization", "%"), "gj": ("Fuel gas saved", "GJ"), "co2": ("CO2e avoided", "t"), "fan": ("Cooling-fan power saved", "MWh"),
           "pumpMwh": ("Pump and compression power added", "MWh"), "gas": ("Gas price", "$/GJ"), "carbonPx": ("TIER carbon price", "$/t"), "carbon": ("Carbon value realized", "$/t"),
           "fuelSav": ("Fuel gas savings", ""), "carbonSav": ("Carbon savings", ""), "powerSav": ("Net electricity savings", ""), "savings": ("Total savings", ""), "growth": ("% growth", ""),
           "om": ("Less: operating and maintenance", ""), "pretax": ("EBITDA", ""), "depNeg": ("Less: depreciation", ""), "taxable": ("EBIT", ""), "taxpaid": ("Less: income tax (2)", ""),
           "nopat": ("NOPAT", ""), "depAdd": ("Plus: depreciation", ""), "capex": ("Less: capital cost", ""), "cash": ("Unlevered free cash flow (3)", ""), "cum": ("Cumulative free cash flow", ""),
           "dper": ("Discount period", "years"), "df": ("Discount factor", ""), "pv": ("Present value of free cash flow", ""), "cumPv": ("Cumulative present value", ""),
           "ucc": ("Tax pool (UCC), opening", ""), "cca": ("CCA at the Class 43.1 rate", ""), "dep": ("Depreciation claimed", ""),
           "opi": ("Operating year", ""), "flag": ("Operating flag", "1/0"), "pb": ("Payback marker", "years"), "dpb": ("Discounted payback marker", "years"), "date": ("Cash-flow date", ""),
           "cashAll": ("Free cash flow if still operating", "$000"), "pvFuel": ("PV of fuel savings", "$000"), "pvCarbon": ("PV of carbon savings", "$000"), "pvPower": ("PV of electricity savings", "$000"),
           "pvGJ": ("PV of fuel gas saved, per $1/GJ", "GJ"), "pvCarbon100": ("PV of carbon savings at the full TIER price", "$000"), "dfFlag": ("Discount factor while operating", ""),
           "pvDep": ("PV of depreciation, per $ of capital", ""), "incr": ("Free cash flow over S1", "$000")}
    usd = {"fuelSav", "savings", "pretax", "taxable", "nopat", "cash", "cum", "pv", "cumPv", "ucc", "dep"}
    strong = ("savings", "pretax", "taxable", "nopat", "cash", "pv")
    total = ("gj", "co2", "fan", "pumpMwh", "fuelSav", "carbonSav", "powerSav", "savings", "om", "pretax", "depNeg", "taxable", "taxpaid", "nopat", "depAdd", "capex", "cash", "pv", "dep")
    qty = ("gj", "co2", "fan", "pumpMwh")
    for k, rr in RR.items():
        if k == "year":
            continue
        cf.put(rr, 2, lab[k][0], "label", bold=k in strong, indent=0 if k in strong else 3 if k == "growth" else 1, italic=k in ("growth", "phase"))
        cf.put(rr, 3, lab[k][1], "note")
        if k in total:
            cf.put(rr, 4, f"=SUM({CL(T0COL)}{rr}:{CL(last)}{rr})", "calc", "n0" if k in qty else "usdk" if k in usd else "k", bold=k in strong)
    fm = {"t": "int", "phase": "gen", "flag": "flag", "util": "pct0", "gas": "usd2", "carbonPx": "usd", "carbon": "usd2", "gj": "n0", "co2": "n0", "fan": "n0", "pumpMwh": "n0", "growth": "pct", "dper": "n1",
          "df": "n4", "pb": "n2", "dpb": "n2", "pvGJ": "n0", "dfFlag": "n4", "pvDep": "n5", "opi": "int", "date": "mmm-yy"}
    T = R_["tax"]
    for t in range(n + 1):
        L_, P_ = CL(T0COL + t), CL(T0COL + t - 1)
        x = lambda k, col=L_: f"{col}{RR[k]}"
        ty, tp = f"'Assumptions'!$B${g.TIER_R0}:$B${g.TIER_R1}", f"'Assumptions'!$C${g.TIER_R0}:$C${g.TIER_R1}"
        y_ = x("year")
        m_ = f"MATCH({y_},{ty},1)"
        first, final = f"'Assumptions'!$C${g.TIER_R0}", f"'Assumptions'!$C${g.TIER_R1}"
        f = {
            "t": t,
            "phase": f'=IF({x("t")}=0,"Build",IF({x("flag")}=1,"Operate",IF({x("opi")}=0,"Delay","Closed")))',
            "util": f"=Live_Util*{x('flag')}",
            "gj": f"={R_['dqh']}/{I['heaterEff']}*{I['hours']}*{I['kwhGj']}*{x('util')}",
            "co2": f"={x('gj')}*{I['ef']}",
            "fan": f"={R_['dqc']}*{I['fanFactor']}*{I['hours']}/1000*{x('util')}",
            "pumpMwh": f"={R_['pump']}*{I['hours']}/1000*{x('util')}",
            "gas": f"=Live_Gas*(1+Live_Esc)^MAX(0,{x('t')}-1)*{x('flag')}",
            "carbonPx": (f"=IF(Sw_CarbonPath=2,{first},IF(Sw_CarbonPath=3,1+{I['carbonUplift']},1)*IF({y_}<='Assumptions'!$B${g.TIER_R0},{first},IF({y_}>='Assumptions'!$B${g.TIER_R1},{final},"
                         f"INDEX({tp},{m_})+(INDEX({tp},{m_}+1)-INDEX({tp},{m_}))*({y_}-INDEX({ty},{m_}))/(INDEX({ty},{m_}+1)-INDEX({ty},{m_})))))"),
            "carbon": f"={x('carbonPx')}*Live_Carbon*{x('flag')}",
            "fuelSav": f"={x('gj')}*{x('gas')}",
            "carbonSav": f"={x('co2')}*{x('carbon')}",
            "powerSav": f"=({x('fan')}-{x('pumpMwh')})*Live_Power",
            "savings": f"=SUM({x('fuelSav')}:{x('powerSav')})",
            "growth": "" if t < 2 else f'=IF(AND({x("flag")}=1,{x("flag", P_)}=1,{x("savings", P_)}>0),{x("savings")}/{x("savings", P_)}-1,"")',
            "om": f"=-{R_['cap']}*{I['om']}*{x('flag')}",
            "pretax": f"={x('savings')}+{x('om')}",
            "depNeg": f"=-{x('dep')}",
            "taxable": f"={x('pretax')}+{x('depNeg')}",
            "taxpaid": f"=-{x('taxable')}*{T}",
            "nopat": f"={x('taxable')}+{x('taxpaid')}",
            "depAdd": f"={x('dep')}",
            "capex": f"=-{R_['cap']}" if t == 0 else 0,
            "cash": f"=SUM({x('nopat')}:{x('capex')})",
            "cum": f"={x('cash')}" if t == 0 else f"={x('cum', P_)}+{x('cash')}",
            "dper": f"={x('t')}-IF({x('t')}>0,0.5*Sw_MidYear,0)",
            "df": f"=1/(1+Live_Disc)^{x('dper')}",
            "pv": f"={x('cash')}*{x('df')}",
            "cumPv": f"={x('pv')}" if t == 0 else f"={x('cumPv', P_)}+{x('pv')}",
            "ucc": f"={R_['cap']}" if t == 0 else f"={x('ucc', P_)}-{x('cca', P_)}",
            "cca": f"=IF({x('flag')}=1,{x('ucc')}*{I['ccaRate']}*IF({x('opi')}=1,0.5,1),0)",
            "dep": f"=IF(Sw_Dep=2,{x('cca')},IF(AND({x('opi')}>=1,{x('opi')}<={I['depYears']}),{R_['cap']}/MAX(1,{I['depYears']}),0)*{x('flag')})",
            "opi": f"=MAX(0,{x('t')}-Live_Delay)",
            "flag": f"=IF(AND({x('opi')}>=1,{x('opi')}<=Live_Life),1,0)",
            "pb": "" if t == 0 else f'=IF(AND({x("cum")}>=0,{x("cum", P_)}<0,{x("cash")}>0),{x("t")}-1+(-{x("cum", P_)})/{x("cash")},"")',
            "dpb": "" if t == 0 else f'=IF(AND({x("cumPv")}>=0,{x("cumPv", P_)}<0,{x("pv")}>0),{x("t")}-1+(-{x("cumPv", P_)})/{x("pv")},"")',
            "date": f"=DATE({y_},12,31)",
            "cashAll": "" if t == 0 else (f"=IF({x('flag')}=1,{x('cash')},IF({x('opi')}<1,0,({R_['dqh']}/{I['heaterEff']}*{I['hours']}*{I['kwhGj']}*Live_Util*(Live_Gas*(1+Live_Esc)^({x('t')}-1)+{I['ef']}*{x('carbonPx')}*Live_Carbon)"
                                          f"+({R_['dqc']}*{I['fanFactor']}-{R_['pump']})*{I['hours']}/1000*Live_Util*Live_Power-{R_['cap']}*{I['om']})*(1-{T})))"),
            "pvFuel": f"={x('fuelSav')}*{x('df')}",
            "pvCarbon": f"={x('carbonSav')}*{x('df')}",
            "pvPower": f"={x('powerSav')}*{x('df')}",
            "pvGJ": f"={x('gj')}*(1+Live_Esc)^MAX(0,{x('t')}-1)*{x('flag')}*{x('df')}",
            "pvCarbon100": f"={x('co2')}*{x('carbonPx')}*{x('flag')}*{x('df')}",
            "dfFlag": f"={x('df')}*{x('flag')}",
            "pvDep": f"=IF({R_['cap']}>0,{x('dep')}/{R_['cap']},0)*{x('df')}"}
        if opt == "S2":
            f["incr"] = f"={x('cash')}-{L_}{g.CF['S1']['rows']['cash']}"
        for k, rr in RR.items():
            if k == "year" or f[k] == "":
                continue
            cf.put(rr, T0COL + t, f[k], "calc", fm.get(k, "usdk" if k in usd else "k"), bold=k in strong, align="right" if k in ("t", "phase", "opi", "growth") else None, italic=k in ("phase", "growth"))
    for k in ("savings", "pretax", "taxable", "nopat"):
        cf.total_line(RR[k], 2, last)
    for k in ("cash", "pv"):
        cf.output(RR[k], 2, last)
    # ---- returns, and the results other tabs read
    rng = lambda k: f"${CL(T0COL)}${RR[k]}:${CL(last)}${RR[k]}"
    cap = R_["cap"]
    ret = box(cf, b0, 2, 4, "Returns", [
        ("npv", "After-tax NPV", f"=SUM({rng('pv')})", "usdk"),
        ("irr", "IRR", f'=IFERROR(IRR({rng("cash")},0.15),"n/a")', "pct"),
        ("payback", "Payback", f'=IF({cap}<=0,0,IF(COUNT({rng("pb")})=0,"n/a",MIN({rng("pb")})))', "yrs"),
        ("dpb", "Discounted payback", f'=IF({cap}<=0,0,IF(COUNT({rng("dpb")})=0,"n/a",MIN({rng("dpb")})))', "yrs"),
        ("moic", "Cash multiple (cash in / capital)", f"=IF({cap}>0,SUMIF({rng('cash')},\">0\")/{cap},\"n/a\")", "x"),
        ("low", "NPV at half gas and carbon prices", f"=$D${b0 + 1}-0.5*(1-{T})*(SUM({rng('pvFuel')})+SUM({rng('pvCarbon')}))", "usdk"),
        ("hurdle", '="Clears the "&TEXT(Hurdle,"0%")&" hurdle rate"', f'=IF(ISNUMBER($D${b0 + 2}),IF($D${b0 + 2}>=Hurdle,"Yes","No"),"n/a")', None)])
    for r in (b0 + 1, b0 + 2, b0 + 3):
        for c in (2, 4):
            cf.ws.cell(row=r, column=c).font = font(bold=True)
    cf.put(b0 + 8, 2, f'=IF(Live_Life+Live_Delay>{OPEN},"The project runs past year {OPEN}: open the + above the columns to see the later years.","")', "calc").font = font("C00000", True, 8)
    o0 = end + 1
    cf.section(o0 - 1, "Backup: Results Read by Other Tabs", 2, 4)
    outs = [("co2", "CO2e avoided, first operating year, t", f"=INDEX({rng('co2')},2+Live_Delay)", "n0"),
            ("savings", "Total savings, first operating year", f"=INDEX({rng('savings')},2+Live_Delay)", "usd"),
            ("pvfuel", "PV of fuel savings", f"=SUM({rng('pvFuel')})", "usd"),
            ("pvcarbon", "PV of carbon savings", f"=SUM({rng('pvCarbon')})", "usd"),
            ("pvpower", "PV of electricity savings", f"=SUM({rng('pvPower')})", "usd"),
            ("pvgj", "PV of fuel gas saved, per $1/GJ", f"=SUM({rng('pvGJ')})", "n0"),
            ("pvcarbon100", "PV of carbon savings at the full TIER price", f"=SUM({rng('pvCarbon100')})", "usd"),
            ("adf", "Sum of discount factors, operating years", f"=SUM({rng('dfFlag')})", "n4"),
            ("ddf", "PV of depreciation, per $ of capital", f"=SUM({rng('pvDep')})", "n4"),
            ("kcap", "NPV per $ of capital", f"=-1-(1-{T})*{I['om']}*D{o0 + 7}+{T}*D{o0 + 8}", "n4"),
            ("co2life", "CO2e avoided over the life, t", f"=SUM({rng('co2')})", "n0"),
            ("xnpv", "NPV on calendar dates (XNPV)", f"=IFERROR(XNPV(Live_Disc,{rng('cash')},{rng('date')}),\"n/a\")", "usd"),
            ("xirr", "IRR on calendar dates (XIRR)", f"=IFERROR(XIRR({rng('cash')},{rng('date')},0.15),\"n/a\")", "pct"),
            *([("iirr", "IRR on the capital S2 adds over S1", f'=IFERROR(IRR({rng("incr")},0.15),"n/a")', "pct")] if opt == "S2" else []),
            ("pi", "Profitability index (PV of inflows / capital)", f"=IF({cap}>0,($D${b0 + 1}+{cap})/{cap},\"n/a\")", "x")]
    out = {k: f"'{cf.name}'!{v}" for k, v in ret.items()}
    for i, (k, lab_, f_, fmt) in enumerate(outs):
        cf.put(o0 + i, 2, lab_, "label", indent=1)
        cf.put(o0 + i, 4, f_, "calc", fmt, align="right")
        out[k] = cf.ref(o0 + i, 4)
    notes = ["The inlet gas heater runs in the heating season only, so its share is averaged over the year.",
             "Tax losses are used by the owner in the year they arise.",
             "Constant dollars, no debt, no working capital, no salvage value. Year-end discounting unless Inputs is set to mid-year."]
    if opt == "S1":                                       # once only: openpyxl adds a pane every time this is set
        cf.ws.freeze_panes = f"{CL(T0COL)}5"
    stop = o0 + len(outs) - 1                             # last row of this option
    deep = 1
    if opt != "S2":
        cf.ws.row_dimensions.group(top + 1, stop, outline_level=1, hidden=True)
        deep = 2
    cf.ws.row_dimensions.group(BAR["Backup: Payback and Sensitivity Rows"] + 1, end - 2, outline_level=deep, hidden=True)
    cf.ws.row_dimensions.group(o0, stop, outline_level=deep, hidden=True)
    cf.ws.sheet_properties.outlinePr.summaryBelow = False
    after = {"S2": DCF_TOP["S1"], "S1": DCF_TOP["S4"]}.get(opt)
    assert after is None or stop == after - 2, (opt, stop, after)
    if opt == "S4":
        cf.footnotes(stop + 2, notes, "Exchanger Network, Hot Oil Loop and Capital Cost for the design; Inputs and Assumptions for prices.", c2=last)
    cf.ws.conditional_formatting.add(f"{CL(T0COL)}{RR['t']}:{CL(last)}{RR['dep']}", FormulaRule(formula=[f'{CL(T0COL)}${RR["phase"]}="Closed"'], font=Font(name="Arial", color="BFBFBF")))
    out.update({"rows": RR, "drv": R_, "first": T0COL, "last": last, "sheet": "DCF", "top": top, "stop": stop, "bar": BAR})
    return out


def picked(g):
    """Formula builders for the option picked on Inputs: one cell of each block of the DCF tab, chosen by Sel_No."""
    cell = lambda ref: "=CHOOSE(Sel_No," + ",".join(ref(o) for o in ("S1", "S2", "S4")) + ")"
    row = lambda k, L: cell(lambda o: f"'DCF'!{L}{g.CF[o]['rows'][k]}")
    drv = lambda k: cell(lambda o: f"'DCF'!{g.CF[o]['drv'][k]}")
    out = lambda k: cell(lambda o: g.CF[o][k])
    return row, drv, out


def fold(sh, r1, r2):
    """Closes rows that only back up the page; the + beside the heading above them opens them again, and the heading says so."""
    sh.ws.row_dimensions.group(r1, r2, outline_level=1, hidden=True)
    sh.ws.sheet_properties.outlinePr.summaryBelow = False
    end = max((c.column for c in sh.ws[r1 - 1] if c.fill.fill_type == "solid" and c.fill.start_color.rgb[-6:] == NAVY), default=0)
    x = sh.ws.cell(row=r1 - 1, column=end) if end > 4 else None
    if x is not None and x.value is None:
        x.value = "Press + in the left margin to open"
        x.font, x.alignment = font("D6DCE4", False, 8, italic=True), Alignment(horizontal="right", vertical="center")


def annual(sh, r, g, rows):
    """Writes annual rows: (key, label, unit, formula(L, P, t), style). style: "" plain and indented, "sum" subtotal (line above), "dbl" final total (double underline), "out" key line (tinted), "pct" italic. Returns their row numbers."""
    RR = {}
    for i, (k, *_rest) in enumerate(rows):
        RR[k] = r + i
    last = T0COL + g.YEARS
    for i, (k, lab, unit, fn, style) in enumerate(rows):
        rr = r + i
        fmt = "pct" if style == "pct" else "usdk" if style in ("sum", "dbl", "out") or i == 0 else "k"
        sh.put(rr, 2, lab, "label", bold=style in ("sum", "dbl", "out"), italic=style == "pct", indent=3 if style == "pct" else 0 if style else 1)
        sh.put(rr, 3, unit, "note")
        for t in range(g.YEARS + 1):
            f = fn(CL(T0COL + t), CL(T0COL + t - 1), t, RR)
            if f is not None:
                sh.put(rr, T0COL + t, f, "calc", fmt, italic=style == "pct", align="right" if style == "pct" else None)
        if style in ("sum", "dbl"):
            sh.total_line(rr, 2, last, final=style == "dbl")
        if style == "out":
            sh.output(rr, 2, last)
    return RR


def totals(sh, RR, keys, last):
    for k in keys:
        c = sh.put(RR[k], 4, f"=SUM({CL(T0COL)}{RR[k]}:{CL(last)}{RR[k]})", "calc", sh.ws.cell(row=RR[k], column=T0COL + 1).number_format)
        n = sh.ws.cell(row=RR[k], column=T0COL + 1)
        c.font, c.border, c.fill = n.font.copy(), n.border.copy(), n.fill.copy()


# ====================================================================================== the plant with and without the project
def benefit(d):
    g = ns(d)
    I, srow = g.I, g.srow
    sh = g.S["With vs Without"]
    n, last = g.YEARS, T0COL + g.YEARS
    frame(sh, n)
    row, drv, out = picked(g)
    sh.title("Plant With and Without the Project", last_col=last, badge_col=T0COL + OPEN, units="$ in thousands, unless otherwise noted")
    bar = 43                                     # first annual block; the table and the charts sit above it
    yr = lambda c: f"='DCF'!{CL(c)}${g.CF['S2']['rows']['year']}"
    com = lambda k, L: f"'DCF'!{L}{g.CF['S2']['rows'][k]}"          # utilization and prices are the same for every option
    c5 = f"'Stream Table'!$K${srow('C5')}*'Stream Table'!$J${srow('C5')}"
    # ---- first-year table
    sh.section(5, "First Operating Year", 2, 8)
    for c, t_ in ((4, "Without"), (6, "With"), (7, "Change"), (8, "%")):
        x = sh.ws.cell(row=5, column=c, value=t_)
        x.font, x.alignment = font(WHITE, True, 9), Alignment(horizontal="right", vertical="center")
    sh.put(6, 2, '="Option shown: "&Sel_Option&"  "&CHOOSE(Sel_No,"process heat recovery","exhaust heat with hot-oil loop","amine steam-ratio trim")', "calc", italic=True)
    gj = lambda u: f"*1000/{I['heaterEff']}*{I['hours']}*{I['kwhGj']}*{u}"
    mwh = lambda u: f"*{I['hours']}/1000*{u}"
    first = lambda k: f"INDEX(${CL(T0COL)}${k}:${CL(last)}${k},2+Live_Delay)"
    # annual rows first, so the table can point at them
    B1 = annual(sh, bar + 1, g, [
        ("fuel0", "Fuel gas", "", lambda L, P, t, R: f"=$D$8{gj(com('util', L))}*{com('gas', L)}", ""),
        ("co20", "Carbon (1)", "", lambda L, P, t, R: f"=$D$8{gj(com('util', L))}*{I['ef']}*{com('carbon', L)}", ""),
        ("pow0", "Electricity for cooling fans and pumps", "", lambda L, P, t, R: f"=$D$11*1000*{I['fanFactor']}{mwh(com('util', L))}*Live_Power", ""),
        ("tot0", "Operating cost without the project", "", lambda L, P, t, R: f"=SUM({L}{R['fuel0']}:{L}{R['pow0']})", "dbl")])
    b2 = B1["tot0"] + 2
    B2 = annual(sh, b2 + 1, g, [
        ("fuel1", "Fuel gas", "", lambda L, P, t, R: f"=$F$8{gj(com('util', L))}*{com('gas', L)}", ""),
        ("co21", "Carbon (1)", "", lambda L, P, t, R: f"=$F$8{gj(com('util', L))}*{I['ef']}*{com('carbon', L)}", ""),
        ("pow1", "Electricity for cooling fans and pumps", "", lambda L, P, t, R: f"=($F$11*1000*{I['fanFactor']}+{drv('pump')[1:]}){mwh(com('util', L))}*Live_Power", ""),
        ("om1", "Operating and maintenance of the new equipment", "", lambda L, P, t, R: f"=-{row('om', L)[1:]}", ""),
        ("tot1", "Operating cost with the project", "", lambda L, P, t, R: f"=SUM({L}{R['fuel1']}:{L}{R['om1']})", "dbl")])
    b3 = B2["tot1"] + 2
    B3 = annual(sh, b3 + 1, g, [
        ("save", "Operating cost saved (EBITDA)", "", lambda L, P, t, R: f"={L}{B1['tot0']}-{L}{B2['tot1']}", "sum"),
        ("pct", "% of the cost without the project", "", lambda L, P, t, R: f'=IF({L}{B1["tot0"]}>0,{L}{R["save"]}/{L}{B1["tot0"]},"")', "pct"),
        ("tax", "Less: income tax", "", lambda L, P, t, R: row("taxpaid", L), ""),
        ("cap", "Less: capital cost", "", lambda L, P, t, R: row("capex", L), ""),
        ("net", "Net benefit after tax", "", lambda L, P, t, R: f"={L}{R['save']}+{L}{R['tax']}+{L}{R['cap']}", "out"),
        ("cum", "Cumulative net benefit", "", lambda L, P, t, R: f"={L}{R['net']}" if t == 0 else f"={P}{R['cum']}+{L}{R['net']}", "")])
    for b, t_ in ((bar, "Without the Project ($000)"), (b2, "With the Project ($000)"), (b3, "Financial Benefit ($000)")):
        sh.years(b, t_, T0COL, n, "", "Total", yr=yr)
    totals(sh, B1, B1, last)
    totals(sh, B2, B2, last)
    totals(sh, B3, ("save", "tax", "cap", "net"), last)
    R = {**B1, **B2, **B3}
    # ---- the table
    base_q = f"=({g.BASE_QH}-(1-{g.A('inletPct')}/100)*{c5})/1000"
    tbl = [("Fired heat, yearly average, MW", base_q, f"=D8-{drv('dqh')[1:]}/1000", "n2", 0),
           ("Fuel gas burned, GJ", "=D8" + gj("Live_Util"), "=F8" + gj("Live_Util"), "n0", 0),
           ("CO2e from heating, t", f"=D9*{I['ef']}", f"=F9*{I['ef']}", "n0", 0),
           ("Heat sent to air coolers, yearly average, MW", f"=({g.BASE_QC})/1000", f"=D11-{drv('dqc')[1:]}/1000", "n2", 0),
           ("Fuel gas", "=" + first(R["fuel0"]), "=" + first(R["fuel1"]), "usdk", 1),
           ("Carbon (1)", "=" + first(R["co20"]), "=" + first(R["co21"]), "k", 1),
           ("Electricity for cooling fans and pumps", "=" + first(R["pow0"]), "=" + first(R["pow1"]), "k", 1),
           ("Operating and maintenance of the new equipment", "=0", "=" + first(R["om1"]), "k", 1),
           ("Total operating cost", "=SUM(D13:D16)", "=SUM(F13:F16)", "usdk", 2)]
    r = 7
    sh.put(r, 2, "Energy and Emissions", "label", bold=True)
    rows_ = {}
    for i, (lab, a, b, fmt, kind) in enumerate(tbl):
        r += 1
        if i == 4:
            sh.put(r, 2, "Operating Cost ($000)", "label", bold=True)
            r += 1
        rows_[i] = r
        sh.put(r, 2, lab, "label", indent=1 if kind < 2 else 0, bold=kind == 2)
        sh.put(r, 4, a, "calc", fmt)
        sh.put(r, 6, b, "calc", fmt)
        sh.put(r, 7, f"=F{r}-D{r}", "calc", fmt)
        sh.put(r, 8, f'=IF(ABS(D{r})>0.000001,G{r}/D{r},"–")', "calc", "pct0", align="right", italic=True)
    assert rows_[0] == 8 and rows_[3] == 11 and rows_[4] == 13 and rows_[8] == 17, rows_
    sh.output(17, 2, 8)
    sh.ws.cell(row=17, column=8).font = font(bold=True, italic=True)
    sh.put(19, 2, "Returns", "label", bold=True)
    for i, (lab, f, fmt) in enumerate([("Capital cost", drv("cap"), "usdk"), ("After-tax NPV", out("npv"), "usdk"), ("IRR", out("irr"), "pct"), ("Payback", out("payback"), "yrs")]):
        sh.put(20 + i, 2, lab, "label", indent=1)
        sh.put(20 + i, 6, f, "calc", fmt, align="right")
    # ---- helper cells for the charts
    h0 = b3 + 9
    sh.section(h0, "Chart Data ($000)", 2, T0COL + 9)
    sh.put(h0 + 1, 3, "Without", "label", bold=True)
    sh.put(h0 + 1, 4, "With", "label", bold=True, align="right")
    for i, (lab, rr) in enumerate((("Fuel gas", 13), ("Carbon", 14), ("Electricity", 15), ("O&M", 16))):
        sh.put(h0 + 2 + i, 2, lab, "label")
        sh.put(h0 + 2 + i, 3, f"=D{rr}/1000", "calc", "n0")
        sh.put(h0 + 2 + i, 4, f"=F{rr}/1000", "calc", "n0")
    for t in range(1, OPEN + 1):
        L = CL(T0COL + t)
        for i, (lab, ref) in enumerate((("Year", f"='DCF'!{L}${g.CF['S2']['rows']['year']}"), ("Without the project", f"={L}{R['tot0']}/1000"), ("With the project", f"={L}{R['tot1']}/1000"), ("Cumulative net benefit", f"={L}{R['cum']}/1000"))):
            if t == 1:
                sh.put(h0 + 7 + i, 2, lab, "label")
            sh.put(h0 + 7 + i, T0COL + t, ref, "calc", "0" if i == 0 else "n0")
    steps = [("Without", "D17", "total"), ("Fuel gas", "G13", "step"), ("Carbon", "G14", "step"), ("Electricity", "G15", "step"), ("O&M", "G16", "step"), ("With", "F17", "total")]
    wf = waterfall_block(sh, h0 + 13, 2, steps, "k")
    fold(sh, h0 + 1, h0 + 18)
    sh.footnotes(h0 + 20, ["Emissions are valued at the same price per tonne in both cases. What the plant pays today depends on its TIER benchmark; the difference between the cases does not."],
                 "DCF for the option picked on Inputs; Stream Table for the plant today.", c2=last)
    sh.ws.freeze_panes = f"{CL(T0COL)}5"
    return {"rows": R, "chart": h0, "wf": wf, "bars": (bar, b2, b3)}


def benefit_charts(d, BN):
    """The four charts of With vs Without. Returned as makers, so the Dashboard can show the same ones."""
    from openpyxl.chart import BarChart, Reference, Series
    from charts import style_chart, text_categories
    g = ns(d)
    ws, h0 = g.S["With vs Without"].ws, BN["chart"]

    def first_year(w=10.8, h=8.5):
        ch = BarChart()
        ch.type, ch.grouping, ch.overlap, ch.gapWidth = "col", "stacked", 100, 70
        for i, nm in enumerate(("Fuel gas", "Carbon", "Electricity", "O&M")):
            ch.series.append(Series(Reference(ws, min_col=3, max_col=4, min_row=h0 + 2 + i), title=nm))
        ch.set_categories(Reference(ws, min_col=3, max_col=4, min_row=h0 + 1))
        text_categories(ch)
        style_chart(ch, "Operating Cost in the First Year ($000)", w=w, h=h, legend="r")
        color_series(ch, ["1F3864", "8497B0", "D6DCE4", "7F7F7F"])
        ch.y_axis.numFmt = "$#,##0;($#,##0)"
        return ch

    def bridge(w=15.6, h=8.5):
        r0, r1, cl, cp = BN["wf"]
        return waterfall(ws, r0, r1, cl, cp, "What Changes in the First Year ($000)", w, h)

    def by_year(w=24.4, h=8.5):
        c1, c2 = T0COL + 1, T0COL + OPEN
        return columns(ws, (h0 + 7, c1, c2), [("Without the project", h0 + 8, c1, c2), ("With the project", h0 + 9, c1, c2)], f"Annual Operating Cost, First {OPEN} Years ($000)", ["A6A6A6", "1F3864"], "$#,##0;($#,##0)", w=w, h=h, gap=70, overlap=0, legend="t")

    def cumulative(w=20, h=8.5):
        c1, c2 = T0COL + 1, T0COL + OPEN
        ch = columns(ws, (h0 + 7, c1, c2), [("Cumulative net benefit", h0 + 10, c1, c2)], "Cumulative Net Benefit After Tax ($000)", ["8497B0"], "$#,##0;($#,##0)", w=w, h=h, gap=40)
        ch.legend = None
        return ch
    return first_year, bridge, by_year, cumulative


# ====================================================================================== accounting forecast
def forecast(d):
    g = ns(d)
    sh = g.S["Forecast"]
    n, last = g.YEARS, T0COL + g.YEARS
    frame(sh, n)
    row, drv, out = picked(g)
    sh.title("Accounting Forecast", last_col=last, badge_col=T0COL + OPEN, units="$ in thousands, unless otherwise noted")
    sh.put(5, 2, '="Option shown: "&Sel_Option&". The project is treated as a stand-alone business owned outright by the plant owner."', "calc", italic=True)
    yr = lambda c: f"='DCF'!{CL(c)}${g.CF['S2']['rows']['year']}"
    b1 = 7
    A1 = annual(sh, b1 + 1, g, [
        ("fuel", "Fuel gas savings", "", lambda L, P, t, R: row("fuelSav", L), ""),
        ("co2", "Carbon savings", "", lambda L, P, t, R: row("carbonSav", L), ""),
        ("pow", "Net electricity savings", "", lambda L, P, t, R: row("powerSav", L), ""),
        ("rev", "Total savings (stands in for revenue)", "", lambda L, P, t, R: f"=SUM({L}{R['fuel']}:{L}{R['pow']})", "sum"),
        ("om", "Operating and maintenance", "", lambda L, P, t, R: row("om", L), ""),
        ("ebitda", "EBITDA", "", lambda L, P, t, R: f"={L}{R['rev']}+{L}{R['om']}", "sum"),
        ("da", "Depreciation (1)", "", lambda L, P, t, R: row("depNeg", L), ""),
        ("ebit", "EBIT", "", lambda L, P, t, R: f"={L}{R['ebitda']}+{L}{R['da']}", "sum"),
        ("tax", "Income tax", "", lambda L, P, t, R: f"=-{L}{R['ebit']}*{drv('tax')[1:]}", ""),
        ("ni", "Net income", "", lambda L, P, t, R: f"={L}{R['ebit']}+{L}{R['tax']}", "out"),
        ("nim", "% of total savings", "", lambda L, P, t, R: f'=IF({L}{R["rev"]}>0,{L}{R["ni"]}/{L}{R["rev"]},"")', "pct")])
    b2 = A1["nim"] + 2
    A2 = annual(sh, b2 + 1, g, [
        ("ni2", "Net income", "", lambda L, P, t, R: f"={L}{A1['ni']}", ""),
        ("da2", "Plus: depreciation", "", lambda L, P, t, R: f"=-{L}{A1['da']}", ""),
        ("cfo", "Cash from operations", "", lambda L, P, t, R: f"={L}{R['ni2']}+{L}{R['da2']}", "sum"),
        ("cfi", "Capital cost", "", lambda L, P, t, R: row("capex", L), ""),
        ("cff", "Contribution from the owner", "", lambda L, P, t, R: f"=-{L}{R['cfi']}", ""),
        ("net", "Net change in cash", "", lambda L, P, t, R: f"={L}{R['cfo']}+{L}{R['cfi']}+{L}{R['cff']}", "sum"),
        ("open", "Cash, start of year", "", lambda L, P, t, R: "=0" if t == 0 else f"={P}{R['close']}", ""),
        ("close", "Cash, end of year", "", lambda L, P, t, R: f"={L}{R['open']}+{L}{R['net']}", "out")])
    b3 = A2["close"] + 2
    A3 = annual(sh, b3 + 1, g, [
        ("cash", "Cash (2)", "", lambda L, P, t, R: f"={L}{A2['close']}", ""),
        ("gross", "Plant and equipment, at cost", "", lambda L, P, t, R: f"=-{L}{A2['cfi']}" if t == 0 else f"={P}{R['gross']}-{L}{A2['cfi']}", ""),
        ("acc", "Less: accumulated depreciation", "", lambda L, P, t, R: f"={L}{A1['da']}" if t == 0 else f"={P}{R['acc']}+{L}{A1['da']}", ""),
        ("assets", "Total assets", "", lambda L, P, t, R: f"=SUM({L}{R['cash']}:{L}{R['acc']})", "dbl"),
        ("contrib", "Owner's contribution", "", lambda L, P, t, R: f"={L}{A2['cff']}" if t == 0 else f"={P}{R['contrib']}+{L}{A2['cff']}", ""),
        ("retained", "Retained earnings", "", lambda L, P, t, R: f"={L}{A1['ni']}" if t == 0 else f"={P}{R['retained']}+{L}{A1['ni']}", ""),
        ("equity", "Total equity", "", lambda L, P, t, R: f"={L}{R['contrib']}+{L}{R['retained']}", "dbl"),
        ("diff", "Assets less equity (must be zero)", "", lambda L, P, t, R: f"=ROUND({L}{R['assets']}-{L}{R['equity']},2)", "")])
    b4 = A3["diff"] + 2
    A4 = annual(sh, b4 + 1, g, [
        ("roc", "Return on capital cost (NOPAT / capital cost)", "", lambda L, P, t, R: None if t == 0 else f"=IF({drv('cap')[1:]}>0,{L}{A1['ni']}/{drv('cap')[1:]},0)", "pct"),
        ("recov", "Capital recovered (cumulative cash / capital cost)", "", lambda L, P, t, R: None if t == 0 else f"=IF({drv('cap')[1:]}>0,{L}{A2['close']}/{drv('cap')[1:]},0)", "pct")])
    for b, t_, tot in ((b1, "Income Statement ($000)", "Total"), (b2, "Cash Flow Statement ($000)", "Total"), (b3, "Balance Sheet, Year End ($000)", None), (b4, "Ratios", None)):
        sh.years(b, t_, T0COL, n, "", tot, yr=yr)
    totals(sh, A1, [k for k in A1 if k != "nim"], last)
    totals(sh, A2, ("ni2", "da2", "cfo", "cfi", "cff", "net"), last)
    R = {**A1, **A2, **A3, **A4}
    for k in ("recov",):
        for t in range(1, n + 1):
            sh.ws.cell(row=R[k], column=T0COL + t).number_format = '0%_);(0%);"–"_)'
    h0 = b4 + 4
    fr = h0 + 20
    sh.section(fr, "Chart Data ($000)", 2, last)
    for i, (lab, rr) in enumerate((("Year", None), ("Total savings", R["rev"]), ("EBITDA", R["ebitda"]), ("Net income", R["ni"]), ("Cash", R["cash"]), ("Plant and equipment, net", None))):
        sh.put(fr + 1 + i, 2, lab, "label")
        for t in range(1, OPEN + 1):
            L = CL(T0COL + t)
            sh.put(fr + 1 + i, T0COL + t, yr(T0COL + t) if i == 0 else f"=({L}{R['gross']}+{L}{R['acc']})/1000" if i == 5 else f"={L}{rr}/1000", "calc", "0" if i == 0 else "n0")
    c1, c2 = T0COL + 1, T0COL + OPEN
    ws = sh.ws
    a = columns(ws, (fr + 1, c1, c2), [("Total savings", fr + 2, c1, c2), ("EBITDA", fr + 3, c1, c2), ("Net income", fr + 4, c1, c2)], "Savings, EBITDA and Net Income ($000)", ["D6DCE4", "8497B0", "1F3864"], "$#,##0;($#,##0)", w=21.2, h=9, gap=60, legend="t")
    b = columns(ws, (fr + 1, c1, c2), [("Cash", fr + 5, c1, c2), ("Plant and equipment, net", fr + 6, c1, c2)], "Total Assets ($000)", ["8497B0", "1F3864"], "$#,##0;($#,##0)", stacked=True, w=23, h=9, gap=60, legend="t")
    ws.add_chart(a, f"B{h0}")
    ws.add_chart(b, f"{CL(T0COL + 6)}{h0}")
    fold(sh, fr + 1, fr + 6)
    sh.footnotes(fr + 8, ["Book depreciation equals tax depreciation, so there is no deferred tax.", "Cash is left in the project so the statement shows what it builds up. The DCF counts the same cash in the year it is earned.",
                          "The owner funds the capital cost in full: no debt and no interest. Receivables, payables and inventory are nil."], "DCF, for the option picked on Inputs.", c2=last)
    sh.ws.freeze_panes = f"{CL(T0COL)}5"
    return {"rows": R}


# ====================================================================================== NPV waterfall
def npv_steps(g, o):
    """The bridge from savings to NPV for one option, each line a formula on its DCF tab."""
    c = g.CF[o]
    T, cap = f"'DCF'!{c['drv']['tax']}", f"'DCF'!{c['drv']['cap']}"
    return {"fuel": c["pvfuel"], "co2": c["pvcarbon"], "pow": c["pvpower"], "om": f"-{cap}*{g.I['om']}*{c['adf']}", "taxr": T, "shield": f"{T}*{cap}*{c['ddf']}", "cap": f"-{cap}", "npv": c["npv"]}


def waterfall_tab(d):
    g = ns(d)
    sh = g.S["NPV Waterfall"]
    for c, w in zip("BCDEFGHIJKLMNOPQRS", [36, 12, 12, 12, 3, 13, 14, 3, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11]):
        sh.ws.column_dimensions[c].width = w
    LAST = 19
    sh.title("NPV Waterfall", last_col=LAST, units="Present value, $ in thousands")
    sh.section(5, "NPV Build", 2, 8)
    for c, t_ in ((3, "S4"), (4, "S1"), (5, "S2"), (7, '="Shown: "&Sel_Option'), (8, "% of savings")):
        x = sh.ws.cell(row=5, column=c, value=t_)
        x.font, x.alignment = font(WHITE, True, 9), Alignment(horizontal="right", vertical="center")
    st = {o: npv_steps(g, o) for o in ("S1", "S2", "S4")}
    rows = [("fuel", "Fuel gas saved", ""), ("co2", "Carbon saved", ""), ("pow", "Electricity, net", ""), ("sav", "PV of savings", "sum"), ("om", "Operating and maintenance", ""), ("tax", "Income tax", ""),
            ("shield", "Tax saved by depreciation", ""), ("pvcf", "PV of cash flows after tax", "sum"), ("cap", "Capital cost", ""), ("npv", "NPV", "out"), ("chk", "NPV on the DCF tab", ""), ("dif", "Difference", "")]
    R = {k: 6 + i for i, (k, _, _) in enumerate(rows)}
    for k, lab, style in rows:
        r = R[k]
        sh.put(r, 2, lab, "label", bold=bool(style), indent=0 if style else 1)
        for c, o in ((3, "S4"), (4, "S1"), (5, "S2"), (7, None)):
            L = CL(c)
            f = {"sav": f"=SUM({L}{R['fuel']}:{L}{R['pow']})", "pvcf": f"=SUM({L}{R['sav']}:{L}{R['shield']})", "npv": f"={L}{R['pvcf']}+{L}{R['cap']}", "dif": f"={L}{R['npv']}-{L}{R['chk']}"}.get(k)
            if f is None and o is None:
                f = f"=CHOOSE(Sel_No,D{r},E{r},C{r})"
            elif f is None:
                f = f"=-{st[o]['taxr']}*({L}{R['sav']}+{L}{R['om']})" if k == "tax" else "=" + st[o]["npv" if k == "chk" else k]
            sh.put(r, c, f, "calc", "usdk" if style or k == "fuel" else "k", bold=bool(style))
        if k not in ("chk", "dif"):
            sh.put(r, 8, f'=IF(G{R["sav"]}>0,G{r}/G{R["sav"]},"–")', "calc", "pct0", italic=True, align="right", bold=bool(style))
        if style == "sum":
            sh.total_line(r, 2, 8)
        if style == "out":
            sh.output(r, 2, 8)
    h0 = 31
    sh.section(h0, "Chart Data ($000)", 2, 13)
    steps = [("Fuel gas", f"G{R['fuel']}", "step"), ("Carbon", f"G{R['co2']}", "step"), ("Electricity", f"G{R['pow']}", "step"), ("O&M", f"G{R['om']}", "step"), ("Income tax", f"G{R['tax']}", "step"),
             ("Depreciation", f"G{R['shield']}", "step"), ("PV of cash", f"G{R['pvcf']}", "total"), ("Capital", f"G{R['cap']}", "step"), ("NPV", f"G{R['npv']}", "total")]
    wf = waterfall_block(sh, h0 + 1, 2, steps, "M")
    fold(sh, h0 + 1, h0 + len(steps))
    # what S2 adds over S1
    sh.section(20, "What S2 Adds over S1", 2, 8)
    for c, t_ in ((3, "S1"), (4, "S2"), (5, "Added")):
        x = sh.ws.cell(row=20, column=c, value=t_)
        x.font, x.alignment = font(WHITE, True, 9), Alignment(horizontal="right", vertical="center")
    inc = [("Capital cost", "=" + g.CAPEX["S1"], "=" + g.CAPEX["S2"], "usdk"), ("After-tax NPV", "=" + g.CF["S1"]["npv"], "=" + g.CF["S2"]["npv"], "usdk"), ("IRR", "=" + g.CF["S1"]["irr"], "=" + g.CF["S2"]["irr"], "pct")]
    for i, (lab, a, b, fmt) in enumerate(inc):
        r = 21 + i
        sh.put(r, 2, lab, "label", indent=1)
        sh.put(r, 3, a, "calc", fmt, align="right")
        sh.put(r, 4, b, "calc", fmt, align="right")
        if i < 2:
            sh.put(r, 5, f"=D{r}-C{r}", "calc", fmt, align="right")
    sh.put(23, 5, "=" + g.CF["S2"]["iirr"], "calc", "pct", align="right")
    sh.footnotes(25, ["Income tax is shown before the depreciation deduction, which has its own line.", "IRR in the Added column is the return on the extra capital that S2 needs over S1."], c2=8)
    sh.ws.freeze_panes = "B5"
    return {"rows": R, "wf": wf}


def npv_chart(d, WF, w=20, h=11.4):
    g = ns(d)
    r0, r1, cl, cp = WF["wf"]
    return waterfall(g.S["NPV Waterfall"].ws, r0, r1, cl, cp, "From Savings to NPV: Option Picked on Inputs ($000)", w, h)
