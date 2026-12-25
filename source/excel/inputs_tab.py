"""The Inputs tab, and the key assumptions at the top of Assumptions.

Inputs is the page the reader works on: pick a case, change prices and switches, and read the results on the same page.
build() writes the inputs, because every other tab reads them. results() adds the live strip, the results and the chart once the rest of
the model exists. Rows 1 to 7 stay on screen, so every change shows straight away.
"""
from types import SimpleNamespace

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.series import DataPoint
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter as CL

from charts import color_series, labels, style_chart, text_categories
from xlkit import NAVY, WHITE, fill, font, hair

NCASE = 9
CASES = ["1 Base case", "2 Kick-off basis", "3 Low gas price", "4 High gas price", "5 No carbon credit", "6 Capital +50%", "7 Combined downside", "8 Small sour plant", "9 Large lean plant"]
C_LIVE, C_CASE, C_GAP, C_NOTE = 4, 5, 5 + NCASE, 6 + NCASE          # D live, E to M the cases, N gap, O notes
FIRST, LAST = CL(C_CASE), CL(C_CASE + NCASE - 1)
SNAPS = 6                                                            # rows of the snapshot table
STRIP, PICK, RES, DRIVE = 5, 8, 12, 25                              # first rows of the blocks at the top
HEAD = DRIVE + 1                                                     # case names
NAVYLINE = Side(style="medium", color=NAVY)

# stored result of every case: (label, unit, format, name of the live cell). The macro and prefill.py read the same list from map.json.
CASE_OUT = [("Capital cost", "$M", "usdm", "Out_Capex_S2"), ("After-tax NPV", "$M", "usdm", "Out_NPV_S2"), ("IRR", "%", "pct", "Out_IRR_S2"), ("Payback", "years", "yrs", "Out_PB_S2"),
            ("Fired heat", "MW", "n2", "Out_FH_S2"), ("CO2e avoided, year 1", "kt", "n1", "Out_CO2_S2"), ("After-tax NPV of S1", "$M", "usdm", "Out_NPV_S1"), ("After-tax NPV of S4", "$M", "usdm", "Out_NPV_S4"),
            ("Best option", "", None, "Recommended")]


def ns(d):
    return SimpleNamespace(**{k: v for k, v in d.items() if not k.startswith("__")})


def build(d):
    g = ns(d)
    tg, name, I, CV, K, A, YEARS = g.S["Inputs"], g.name, g.I, g.CV, g.K, g.AMAP, g.YEARS
    ws = tg.ws
    for c, w in [(2, 37), (3, 9), (C_LIVE, 12.5)] + [(C_CASE + j, 11.5) for j in range(NCASE)] + [(C_GAP, 1.5), (C_NOTE, 52)]:
        ws.column_dimensions[CL(c)].width = w
    tg.title("Inputs", last_col=C_NOTE, badge_col=C_CASE + NCASE - 1, units="Units as listed")
    d.update(NC_=NCASE, CASES=CASES)

    # ---------------------------------------------------------------- case and option
    tg.section(PICK, "Pick a Case and an Option", 2, C_NOTE)
    r = PICK + 1
    tg.put(r, 2, "Case", "label", bold=True)
    tg.put(r, C_LIVE, CASES[0], "input", bold=True)
    ws.merge_cells(start_row=r, start_column=C_LIVE, end_row=r, end_column=C_LIVE + 2)
    tg.put(r, C_LIVE + 3, "Case 1 is yours to edit. Cases 2 to 9 are ready-made tests.", "note")
    name("Live_Case_Name", "Inputs", r, C_LIVE)
    name("Case_First", "Inputs", HEAD, C_CASE)
    tg.dv_list([f"D{r}"], f"=${FIRST}${HEAD}:${LAST}${HEAD}", "Pick the case to run")
    r += 1
    tg.put(r, 2, "Option shown on the financial tabs", "label", bold=True)
    tg.put(r, C_LIVE, "S2", "input", bold=True)
    ws.merge_cells(start_row=r, start_column=C_LIVE, end_row=r, end_column=C_LIVE + 2)
    tg.put(r, C_LIVE + 3, "S1 process heat recovery, S2 exhaust heat with a hot-oil loop, or S4 amine steam-ratio trim", "note")
    name("Sel_Option", "Inputs", r, C_LIVE)
    tg.dv_list([f"D{r}"], "S1,S2,S4", "Pick the option to show")

    # ---------------------------------------------------------------- inputs by case
    tg.section(DRIVE, "Inputs and Results by Case", 2, C_NOTE, note="Live is the case picked above")
    tg.heads(HEAD, 2, ["Input", "Unit", "Live"] + CASES + ["", "Where the base case comes from"], height=28)
    ws.cell(row=HEAD, column=C_NOTE).alignment = Alignment(horizontal="left", vertical="bottom", indent=1)
    base = f"=${FIRST}"                                              # same as the base case
    S = lambda *v: list(v)
    DRV = [
        ("gas", "Gas price, AECO", "$/GJ", S(CV["gasPrice"], 2.73, 1.50, 4.50, base, base, 1.80, base, base), "usd2", "gasPrice", 1),
        ("esc", "Gas price escalation", "%/yr", S(0, 0, 0, 0.02, 0, 0, 0, 0, 0), "pct", None, 1),
        ("carbon", "Carbon value realized, share of TIER", "%", S(CV["carbonPct"] / 100, 1.0, base, base, 0, base, 0.5, base, base), "pct0", "carbonPct", 0.01),
        ("capex", "Capital estimate factor", "x", S(CV["capexFactor"], 1.0, base, base, base, 1.5, 1.3, base, base), "x", "capexFactor", 1),
        ("util", "Utilization", "%", S(CV["utilPct"] / 100, 0.9, base, base, base, base, 0.8, 0.85, 0.95), "pct0", "utilPct", 0.01),
        ("disc", "Discount rate", "%", S(CV["discountPct"] / 100, 0.10, base, base, base, base, 0.12, base, base), "pct", "discountPct", 0.01),
        ("life", "Project life", "yr", S(CV["life"], 20, base, base, base, base, 15, base, base), "n0", "life", 1),
        ("power", "Electricity price", "$/MWh", ["=" + I["power"]] * 6 + [100, "=" + I["power"], "=" + I["power"]], "usd", None, 1)]
    PLANT = [
        ("size", "Plant size", "MMscf/d", S(CV["capacity"], 100, base, base, base, base, base, 40, 250), "n0", "capacity", 1),
        ("acid", "Acid gas, H2S + CO2", "%", S(CV["acidGasPct"], 2, base, base, base, base, base, 6, 0.5), "n1", "acidGasPct", 1),
        ("heater", "Winter inlet heater (1 = on)", "1/0", S(CV["inletHeater"], 1, base, base, base, base, base, 1, 1), "int", "inletHeater", 1),
        ("season", "Heating season, share of operating hours", "%", S(CV["inletPct"], 58, base, base, base, base, base, base, base), "n0", "inletPct", 1),
        ("dtmin", "Minimum approach, ΔTmin", "°C", S(CV["dTmin"], 10, base, base, base, base, base, base, base), "n1", "dTmin", 1),
        ("stack", "Exhaust stack limit", "°C", S(CV["stackT"], 150, base, base, base, base, base, base, base), "n0", "stackT", 1),
        ("oil", "Hot-oil supply temperature", "°C", S(CV["oilSupply"], 165, base, base, base, base, base, base, base), "n0", "oilSupply", 1),
        ("s4cut", "S4 cut in the amine steam ratio", "%", S(CV["s4CutPct"], 15, base, base, base, base, base, base, base), "n0", "s4CutPct", 1)]
    WHY = {"gas": "AER Alberta Energy Outlook (ST98), September 2026", "esc": "Flat price in constant dollars", "carbon": "100% = full TIER price. Credits have traded below it", "capex": "1.00x = the estimate. AACE Class 5, −30%/+50%",
           "util": "Assumption: share of the 8,400 operating hours", "disc": "Set in the problem statement", "life": "Assumption", "power": "Assumptions: Alberta pool, 2025 to 2026 average range",
           "size": "Representative Western Canadian sour-gas plant", "acid": "Assumption for Montney raw gas", "heater": "Heats raw gas in winter so hydrates do not form", "season": "October to April",
           "dtmin": "Project constraint; exhaust matches get 20 °C more", "stack": "Project constraint on the gas leaving the exhaust coil", "oil": "Hottest oil that keeps the reboiler heat flux in its limit", "s4cut": "Assumption: S4 runs the amine with less steam"}
    ROWS, order = {}, [q[0] for q in DRV + PLANT]
    rr = HEAD + 1
    for title, group in (("Prices and Economics", DRV), ("Plant and Design", PLANT)):
        tg.put(rr, 2, title, "label", bold=True)
        for cc in range(2, C_NOTE + 1):
            ws.cell(row=rr, column=cc).border = Border(bottom=hair)
        for k, lab, unit, vals, fmt, appk, mult in group:
            rr += 1
            ROWS[k] = rr
            tg.put(rr, 2, lab, "label", indent=1)
            tg.put(rr, 3, unit, "note")
            for j, v in enumerate(vals):
                if v == base:
                    tg.put(rr, C_CASE + j, f"{base}{rr}", "calc", fmt)
                else:
                    tg.put(rr, C_CASE + j, v, "link" if isinstance(v, str) else "input", fmt)
            tg.put(rr, C_NOTE, WHY[k], "note")
            if appk:
                A["cells"][appk] = {"sheet": "Inputs", "ref": f"{FIRST}{rr}", "mult": mult}
            row = f"INDEX(${FIRST}${rr}:${LAST}${rr},Live_Case)"
            f = {"gas": f"IF(ISNUMBER(Ovr_Gas),Ovr_Gas,{row})", "carbon": f"{row}*Sw_Carbon", "capex": f"IF(ISNUMBER(Ovr_Capex),Ovr_Capex,{row})",
                 "util": f"MAX(0.05,MIN(1,{row}))", "life": f"MAX(5,MIN({YEARS},ROUND({row},0)))"}.get(k, row)
            tg.put(rr, C_LIVE, f"=IF(AND(Swp_On={order.index(k) + 1},ISNUMBER(Swp_Value)),Swp_Value,{f})", "calc", fmt, bold=True).fill = fill("D9E1F2")
            name({"dtmin": "Live_DTmin", "s4cut": "Live_S4cut"}.get(k, "Live_" + k.capitalize()), "Inputs", rr, C_LIVE)
        rr += 1
    d.update(DRV=DRV, PLANT=PLANT)
    # the case that is live stands out in the headings
    ws.conditional_formatting.add(f"{FIRST}{HEAD}:{LAST}{HEAD}", FormulaRule(formula=[f"{FIRST}${HEAD}=$D${PICK + 1}"], font=Font(name="Arial", color=WHITE, bold=True), fill=fill(NAVY)))
    R = {"out": rr + 1}                                              # stored results start here
    rr += len(CASE_OUT) + 1
    R.update(status=rr, stamp=rr + 1, keyrun=rr + 2, key=rr + 3)
    a, b = ROWS["gas"], ROWS["power"]
    p, q = ROWS["size"], ROWS["s4cut"]
    for j in range(NCASE):                                           # one number that changes when any input or switch of a case changes
        L = CL(C_CASE + j)
        tg.put(R["key"], C_CASE + j, f"=ROUND(SUMPRODUCT({L}{a}:{L}{b},ROW({L}{a}:{L}{b})^2)+SUMPRODUCT({L}{p}:{L}{q},ROW({L}{p}:{L}{q})^2)+1009*Sw_Carbon+1013*Sw_Tax+1019*Sw_Fouling+1021*Sw_Pump"
                                     f"+1031*Sw_MidYear+1033*Sw_CarbonPath+1039*Live_Delay+1049*Sw_Dep,4)", "calc", "n2")
    tg.put(R["key"], 2, "Fingerprint of the inputs now", "note")
    tg.put(R["keyrun"], 2, "Fingerprint at the last run", "note")
    tg.put(R["stamp"], 2, "Time of the last run", "note")
    name("Case_Key", "Inputs", R["key"], C_CASE)
    name("Scn_Out", "Inputs", R["out"], C_CASE)
    r = R["key"] + 2

    # ---------------------------------------------------------------- snapshots
    tg.section(r, "Snapshots", 2, C_NOTE, note=f"Press Snapshot to keep the live result. The table holds {SNAPS}; the oldest drops off")
    tg.heads(r + 1, 2, ["Case", "", "Option", "Gas, $/GJ", "Carbon", "Capital, x", "Size, MMscf/d", "Capital, $M", "NPV, $M", "IRR", "Payback", "Best option", "", "Switches and time"], height=15)
    ws.cell(row=r + 1, column=C_NOTE).alignment = Alignment(horizontal="left", vertical="bottom", indent=1)
    for i in range(SNAPS):
        for cc, fmt in zip(range(2, C_NOTE + 1), (None, None, None, "usd2", "pct0", "x", "n0", "usdm", "usdm", "pct", "yrs", None, None, None)):
            tg.put(r + 2 + i, cc, None, "macro", fmt, align="right" if cc in (4, 13) else None)
            ws.cell(row=r + 2 + i, column=cc).border = Border(bottom=hair)
        ws.cell(row=r + 2 + i, column=C_NOTE).alignment = Alignment(horizontal="left", indent=1)
    name("Log_Out", "Inputs", r + 2, 2)
    A["snaps"] = SNAPS
    r += SNAPS + 3

    # ---------------------------------------------------------------- switches; the less used macros sit beside them
    tg.section(r, "Switches", 2, 8)
    tg.section(r, "More Macros", C_CASE + 5, C_NOTE)
    A["inputsBtn"] = {"row": r + 1, "col": C_CASE + 5}
    SW = [("Sw_Carbon", "Carbon credits counted", "On", "Off = no value for avoided CO2e"),
          ("Sw_Tax", "Income tax applied", "On", "Off = pre-tax returns"),
          ("Sw_Fouling", "Fouling allowance in exchanger sizing", "On" if CV["fouling"] else "Off", "Off = clean exchangers"),
          ("Sw_Pump", "Pump and compression power charged", "On", "Off = pumping and pressure drop are free"),
          ("Sw_MidYear", "Mid-year discounting", "Off", "Off = year-end discounting")]
    SWFORM = {}
    for i, (nm, lab, v, note) in enumerate(SW):
        rr = r + 1 + i
        tg.put(rr, 2, lab, "label", indent=1)
        tg.put(rr, C_LIVE, v, "input", align="center")
        tg.put(rr, C_CASE, f'=IF(D{rr}="On",1,0)', "calc", "flag", align="center")
        tg.put(rr, C_CASE + 1, note, "note")
        name(nm, "Inputs", rr, C_CASE)
        name(nm.replace("Sw_", "SwIn_"), "Inputs", rr, C_LIVE)
        SWFORM[nm] = v
        tg.dv_list([f"D{rr}"], "On,Off")
        if nm == "Sw_Fouling":
            A["cells"]["fouling"] = {"sheet": "Inputs", "ref": f"D{rr}", "map": {"1": "On", "0": "Off"}}
    d["SWFORM"] = SWFORM
    r += len(SW) + 2
    tg.section(r, "Carbon, Tax and Timing", 2, 8)
    COMM = [("Sw_CarbonPath", "Carbon price path", "Legislated", "Legislated,Frozen,Accelerated", '=MATCH(D{r},{{"Legislated","Frozen","Accelerated"}},0)', "int", "Frozen = first-year price. Accelerated = 25% above the schedule"),
            ("Live_Delay", "Delay before operation, years", 0, "0,1,2", "=D{r}", "int", "Years between construction and first operation"),
            ("Sw_Dep", "Tax depreciation", "Straight line", "Straight line,CCA Class 43.1", '=IF(D{r}="Straight line",1,2)', "int", "CCA = 30% declining balance, half-year rule"),
            ("Hurdle", "IRR hurdle rate", 0.12, None, "=D{r}", "pct", "Return the project has to beat")]
    for i, (nm, lab, v, opts, f, fmt, note) in enumerate(COMM):
        rr = r + 1 + i
        tg.put(rr, 2, lab, "label", indent=1)
        tg.put(rr, C_LIVE, v, "input", "pct" if nm == "Hurdle" else None, align="center")
        tg.put(rr, C_CASE, f.format(r=rr), "calc", fmt, align="center")
        tg.put(rr, C_CASE + 1, note, "note")
        name(nm, "Inputs", rr, C_CASE)
        name(nm.replace("Sw_", "SwIn_").replace("Live_", "In_").replace("Hurdle", "In_Hurdle"), "Inputs", rr, C_LIVE)
        if opts:
            tg.dv_list([f"D{rr}"], opts)
    ws.cell(row=r + 1, column=C_CASE + 1).value = f'="Frozen = 2027 price. Accelerated = +"&TEXT({I["carbonUplift"]},"0%")'
    r += len(COMM) + 2

    # ---------------------------------------------------------------- operation, piping and units
    tg.section(r, "Operation, Pipe Sizes and Units", 2, C_NOTE)
    SELS = [("Sel_OpOption", "Option rated on Operability", "S2", "S1,S2", "S4 adds no exchangers, so there is nothing to rate"),
            ("Op_Throughput", "Throughput", 1.0, "1,0.75,0.5", "Share of the design rate"),
            ("Op_Season", "Season", "Winter", "Winter,Summer", "The inlet heater is off in summer"),
            ("Op_Condition", "Exchanger condition", "Fouled", "Clean,Fouled", "Fouled = end of run"),
            ("Trip_Mode", "Backup reboiler in a turbine trip", K["TRIP_MODES"]["pilot"]["label"], ",".join(m["label"] for m in K["TRIP_MODES"].values()), "Pilot lit is the recommended standby"),
            ("Sel_Pipe", "Pipe and valve sizes", "As drawn", "As drawn,Sized for live case", "As drawn, or the smallest standard size that fits the live case"),
            ("Sel_Loop", "Loop pressure drop, oil volume and metal", "Design values", "Design values,From the layout", "Values on Assumptions, or the results on Piping"),
            ("Sel_Units", "Volume units", "BOE" if CV["units"] else "Mscf", "Mscf,BOE", "One barrel of oil equivalent is 6 Mscf")]
    for i, (nm, lab, v, opts, note) in enumerate(SELS):
        rr = r + 1 + i
        tg.put(rr, 2, lab, "label", indent=1)
        tg.put(rr, C_LIVE, v, "input", "pct0" if nm == "Op_Throughput" else None, align="center")
        ws.merge_cells(start_row=rr, start_column=C_LIVE, end_row=rr, end_column=C_LIVE + 1)
        tg.put(rr, C_CASE + 1, note, "note")
        name(nm, "Inputs", rr, C_LIVE)
        tg.dv_list([f"D{rr}"], opts)
        if nm == "Sel_Units":
            A["cells"]["units"] = {"sheet": "Inputs", "ref": f"D{rr}", "map": {"1": "BOE", "0": "Mscf"}}
    r += len(SELS) + 2

    # ---------------------------------------------------------------- Monte Carlo ranges
    tg.section(r, "Monte Carlo Ranges", 2, C_NOTE)
    tg.heads(r + 1, 2, ["Variable", "Unit", "Low", "Most likely", "High", "Basis"])
    MCV = [("gas", "Gas price multiplier", "x", 0.6, 1.0, 1.6, "Range around the AER ST98 forecast; assumption"),
           ("carbon", "Carbon value multiplier", "x", 0.2, 0.8, 1.0, "TIER credits have traded well below the headline price"),
           ("capex", "Capital multiplier", "x", 0.7, 1.0, 1.5, "AACE Class 5, −30%/+50%"),
           ("util", "Utilization", "%", "=MAX(0.4,Live_Util-0.15)", "=Live_Util", "=MIN(1,Live_Util+0.05)", "Throughput decline or outages; assumption")]
    for i, (k, lab, unit, lo, ml, hi, basis) in enumerate(MCV):
        rr = r + 2 + i
        tg.put(rr, 2, lab, "label", indent=1)
        tg.put(rr, 3, unit, "note")
        for j, v in enumerate((lo, ml, hi)):
            tg.put(rr, C_LIVE + j, v, "calc" if str(v).startswith("=") else "input", "pct0" if k == "util" else "x")
            name(f"MC_{k}_{('lo', 'ml', 'hi')[j]}", "Inputs", rr, C_LIVE + j)
        tg.put(rr, C_LIVE + 3, basis, "note")
    r += len(MCV) + 3

    # ---------------------------------------------------------------- cells the macros use
    tg.section(r, "Used by the Macros", 2, 8)
    rows = [("Live_Case", "Case number", f"=MATCH(Live_Case_Name,${FIRST}${HEAD}:${LAST}${HEAD},0)", "calc", "int", ""),
            ("Sel_No", "Option number", '=MATCH(Sel_Option,{"S1","S2","S4"},0)', "calc", "int", ""),
            ("Ovr_Gas", "Gas price override, $/GJ", None, "macro", "usd2", "Goal Seek changes this cell, then clears it"),
            ("Ovr_Capex", "Capital factor override, x", None, "macro", "x", "Goal Seek changes this cell, then clears it"),
            ("Model_Lock", "Model lock", "Unlocked", "macro", None, "Locked = only yellow cells can be edited. No password"),
            ("Switch_Text", "Switches in words", '=IF(AND(Sw_Carbon=1,Sw_Tax=1,Sw_Fouling=1,Sw_Pump=1,Sw_MidYear=0,Sw_CarbonPath=1,Live_Delay=0,Sw_Dep=1),"Default switches",'
             'IF(Sw_Carbon=0,"No carbon value. ","")&IF(Sw_Tax=0,"Before tax. ","")&IF(Sw_Fouling=0,"Clean exchangers. ","")&IF(Sw_Pump=0,"No power charged. ","")&IF(Sw_MidYear=1,"Mid-year. ","")'
             '&IF(Sw_CarbonPath>1,SwIn_CarbonPath&" carbon path. ","")&IF(Live_Delay>0,"Delay "&Live_Delay&" yr. ","")&IF(Sw_Dep=2,"CCA. ",""))', "calc", None, "")]
    for i, (nm, lab, v, role, fmt, note) in enumerate(rows):
        rr = r + 1 + i
        tg.put(rr, 2, lab, "label", indent=1)
        tg.put(rr, C_LIVE, v, role, fmt, align="left" if nm == "Switch_Text" else "right")
        tg.put(rr, C_CASE, note, "note")
        name(nm, "Inputs", rr, C_LIVE)
    g.fin_tabs.fold(tg, r + 1, r + len(rows))
    g.fin_tabs.fold(tg, R["stamp"], R["key"])
    R["end"] = r + len(rows)
    ws.freeze_panes = f"D{STRIP + 3}"
    d["INP"] = R


def results(d):
    """Live strip in rows 5 and 6, the four options side by side, the stored results of every case and the chart."""
    g = ns(d)
    tg, name, RU, R, A = g.S["Inputs"], g.name, g.RU, g.INP, g.AMAP
    ws = tg.ws
    opt = lambda k, c: f"'Options Summary'!{c}{RU[k]}"              # columns: D today, E S4, F S1, G S2
    pick = lambda k: f"=CHOOSE(Sel_No,{opt(k, 'F')},{opt(k, 'G')},{opt(k, 'E')})"
    r0 = R["out"]
    # ---------------------------------------------------------------- strip that stays on screen
    items = [(2, "Option shown", '=Sel_Option&"  "&CHOOSE(Sel_No,"Process heat recovery","Exhaust heat, hot-oil loop","Steam-ratio trim")', None, None),
             (4, "After-tax NPV", pick("npv"), "usdm", "Show_NPV"), (5, "IRR", pick("irr"), "pct", "Show_IRR"), (6, "Payback", pick("payback"), "yrs", "Show_PB"), (7, "Capital", pick("capex"), "usdm", "Show_Capital"),
             (8, "Fired heat", pick("qh"), '0.00" MW"', None), (9, "CO2e avoided", pick("co2"), '0.0" kt"', None),
             (10, "NPV vs base", f'=IF(COUNT($E${r0 + 1})=0,"n/a",Show_NPV-CHOOSE(Sel_No,$E${r0 + 6},$E${r0 + 1},$E${r0 + 7}))', "usdm", None), (11, "Best option", "=Recommended", None, None),
             (12, "Case", '=Live_Case&" of ' + str(NCASE) + '"', None, None), (C_NOTE, "Switches", "=Switch_Text", None, None)]
    for c in range(1, C_NOTE + 1):
        for r in (STRIP, STRIP + 1):
            ws.cell(row=r, column=c).fill = fill("F2F2F2")
        ws.cell(row=STRIP, column=c).border = Border(top=NAVYLINE)
        ws.cell(row=STRIP + 1, column=c).border = Border(bottom=Side(style="thin", color="BFBFBF"))
    for r, h in ((STRIP, 14), (STRIP + 1, 21), (STRIP + 2, 5)):
        ws.row_dimensions[r].height = h
    for c, lab, f, fmt, nm in items:
        x = tg.put(STRIP, c, lab, "note", size=8)
        x.font, x.alignment = font("595959", False, 8), Alignment(horizontal="left" if c in (2, C_NOTE) else "right", vertical="bottom", indent=1 if c == C_NOTE else 0)
        x = tg.put(STRIP + 1, c, f, "calc", fmt)
        x.font, x.alignment = font(NAVY, True, 9 if c == C_NOTE else 11), Alignment(horizontal="left" if c in (2, C_NOTE) else "right", vertical="center", indent=1 if c == C_NOTE else 0)
        if nm:
            name(nm, "Inputs", STRIP + 1, c)
    ws.conditional_formatting.add(f"{CL(C_NOTE)}{STRIP + 1}", FormulaRule(formula=['Switch_Text<>"Default switches"'], font=Font(name="Arial", color="9C5700", bold=True), fill=fill("FFEB9C")))
    # ---------------------------------------------------------------- live results by option
    tg.section(RES, "Live Results by Option", 2, C_NOTE)
    tg.heads(RES + 1, 2, ["Result", "Unit", "Today", "S4  Steam-ratio trim", "S1  Process heat recovery", "S2  Exhaust heat, oil loop", "S2, base case at last run", "Change in S2"], height=38)
    rows = [("Capital cost", "$M", "capex", "usdm", 0), ("After-tax NPV", "$M", "npv", "usdm", 1), ("IRR", "%", "irr", "pct", 2), ("Payback", "years", "payback", "yrs", 3), ("Fired heat", "MW", "qh", "n2", 4),
            ("CO2e avoided, year 1", "kt", "co2", "n1", 5), ("Weighted score, out of 5", "", None, "n2", None), ("Rank", "", None, "int", None)]
    dmT = g.dmT
    for i, (lab, unit, k, fmt, j) in enumerate(rows):
        r = RES + 2 + i
        key = lab == "After-tax NPV"
        tg.put(r, 2, lab, "label", indent=1, bold=key)
        tg.put(r, 3, unit, "note")
        for c, L in ((4, "D"), (5, "E"), (6, "F"), (7, "G")):
            s = CL(9 + "DEFG".index(L))                              # scores sit in I to L of Options Summary
            tg.put(r, c, "=" + (opt(k, L) if k else f"'Options Summary'!{s}{dmT + (i == 7)}"), "link", fmt, bold=key, align="right")
        if j is not None:
            tg.put(r, 8, f'=IF(ISBLANK(${FIRST}${r0 + j}),"n/a",${FIRST}${r0 + j})', "calc", fmt, align="right")
            tg.put(r, 9, f'=IF(AND(ISNUMBER(G{r}),ISNUMBER(H{r})),G{r}-H{r},"n/a")', "calc", {"yrs": '0.0" yrs"_);(0.0" yrs");"–"_)'}.get(fmt, fmt), align="right")
        for c in range(2, 10):
            ws.cell(row=r, column=c).border = Border(bottom=hair)
    last = RES + 1 + len(rows)
    ws.conditional_formatting.add(f"D{RES + 1}:G{last}", FormulaRule(formula=[f"D${last}=1"], font=Font(name="Arial", bold=True, color=NAVY), fill=fill("D9E1F2")))
    tg.put(last + 1, 2, "The best option is shaded. Its score comes from the decision matrix on Options Summary.", "note")
    for r in range(RES + 2, last + 1):
        ws.row_dimensions[r].height = 16
    # ---------------------------------------------------------------- results of every case
    tg.put(r0 - 1, 2, "Results of S2 in Each Case", "label", bold=True)
    for cc in range(2, C_NOTE + 1):
        ws.cell(row=r0 - 1, column=cc).border = Border(bottom=hair)
    pre = g.PRE.get("cases") or []
    for i, (lab, unit, fmt, nm) in enumerate(CASE_OUT):
        r = r0 + i
        tg.put(r, 2, lab, "label", indent=1, bold=i == 1)
        tg.put(r, 3, unit, "note")
        tg.put(r, C_LIVE, "=" + nm, "calc", fmt, bold=True, align="right").fill = fill("D9E1F2")
        for j in range(NCASE):
            tg.put(r, C_CASE + j, pre[j]["out"][i] if j < len(pre) else None, "macro", fmt, bold=i == 1, align="right")
    for j in range(NCASE):
        tg.put(R["stamp"], C_CASE + j, pre[j]["stamp"] if j < len(pre) else None, "macro", "yyyy-mm-dd hh:mm", align="right", size=7)
        tg.put(R["keyrun"], C_CASE + j, pre[j]["key"] if j < len(pre) else None, "macro", "n2")
    npv = r0 + 1
    span = lambda r: f"${FIRST}${r}:${LAST}${r}"
    stale = f"SUMPRODUCT(--(ABS({span(R['keyrun'])}-{span(R['key'])})>0.01))>0"
    tg.put(R["status"], 2, f'=IF(COUNT({span(npv)})=0,"Press Run all cases to fill this table.",IF({stale},"Inputs have changed since the last run. Press Run all cases to refresh the grey columns.",'
                           f'IF(ABS($D${npv}-INDEX({span(npv)},Live_Case))>1,"The model has changed since the last run. Press Run all cases.","Up to date. Last run "&IF(ISNUMBER($E${R["stamp"]}),TEXT($E${R["stamp"]},"yyyy-mm-dd hh:mm"),$E${R["stamp"]})&".")))', "calc", italic=True)
    ws.conditional_formatting.add(f"{FIRST}{r0}:{LAST}{r0 + len(CASE_OUT) - 1}", FormulaRule(formula=[f"ABS({FIRST}${R['keyrun']}-{FIRST}${R['key']})>0.01"], font=Font(name="Arial", color="BFBFBF")))
    ws.conditional_formatting.add(f"B{R['status']}", FormulaRule(formula=[f'LEFT($B${R["status"]},2)<>"Up"'], font=Font(name="Arial", color="9C5700", bold=True), fill=fill("FFEB9C")))
    A["caseOut"] = [q[3] for q in CASE_OUT]
    # ---------------------------------------------------------------- chart: live case against the nine cases
    ch = BarChart()
    ch.type, ch.gapWidth = "col", 45
    ch.add_data(Reference(ws, min_col=C_LIVE, max_col=C_CASE + NCASE - 1, min_row=npv), from_rows=True, titles_from_data=False)
    ch.set_categories(Reference(ws, min_col=C_LIVE, max_col=C_CASE + NCASE - 1, min_row=HEAD))
    text_categories(ch)
    style_chart(ch, "After-Tax NPV of S2: Live Case and the Nine Cases ($M)", w=17.6, h=6.5)
    labels(ch, '$#,##0.0,,;($#,##0.0,,)', size=800, pos="outEnd")
    ch.legend = None
    ch.y_axis.delete = True
    ch.x_axis.tickLblPos = "low"
    color_series(ch, ["8497B0"])
    pt = DataPoint(idx=0)
    pt.graphicalProperties.solidFill = NAVY
    pt.graphicalProperties.line.solidFill = NAVY
    ch.series[0].data_points = [pt]
    ws.add_chart(ch, f"J{RES + 1}")
    tg.print_setup(f"A1:{CL(C_NOTE)}{R['end']}")


# ====================================================================================== key assumptions
KEY_ROWS = 20


def key_assumptions(d, r):
    """The numbers that matter most, at the top of Assumptions: live value, where it comes from, how firm it is."""
    g = ns(d)
    inp, I = g.S["Assumptions"], g.I
    row = lambda k: "=" + I[k].split("!")[1]                         # the cell further down this tab
    tier = lambda k: f"=$C${g.TIER_R0 + k}"
    items = [
        ("Plant", None, None, None, None, None),
        ("Plant size", "=Live_Size", "MMscf/d", "n0", "A representative Western Canadian sour-gas plant, not one real site. Set on Inputs", "Assumed"),
        ("Acid gas in the raw gas, H2S + CO2", "=Live_Acid", "%", "n1", "Sets the amine flow and so the reboiler duty. Set on Inputs", "Assumed"),
        ("Compression power", row("compression"), "kW per MMscf/d", "n0", "Inlet plus sales compression. Discharge temperatures point to 10.5 MW, not 7.5 MW", "To confirm in HYSYS"),
        ("Turbine exhaust flow", row("exhaustKgPerSPerMw"), "kg/s per MW", "n2", "Industrial gas turbine, 3 to 4 kg/s per MW. The two turbines are taken to share it equally", "Typical value"),
        ("Turbine exhaust temperature", row("exhaustT"), "°C", "n0", "Industrial gas turbine, 450 to 520 °C", "Typical value"),
        ("Reboiler steam ratio", row("steamRatio"), "kg/L of amine", "n3", "About 1 lb/gal of lean amine (Addington and Ness, Bryan Research)", "Published"),
        ("Fired heater efficiency", row("heaterEff"), "", "pct0", "Turns heat saved into gas saved", "Assumed"),
        ("Design", None, None, None, None, None),
        ("Minimum approach, ΔTmin", "=Live_DTmin", "°C", "n0", "Project constraint. Exhaust matches need 20 °C more because gas films are weak", "Project constraint"),
        ("Hot-oil supply temperature", "=Live_Oil", "°C", "n0", "Hottest oil that keeps the reboiler heat flux under 8,000 Btu/h·ft²", "Calculated"),
        ("Exhaust stack limit", "=Live_Stack", "°C", "n0", "Project constraint on the gas leaving the exhaust coil", "Project constraint"),
        ("Exchangers already in the plant", "No cost", "", None, "They stay where they are and cost nothing while their area is large enough", "Assumed"),
        ("Prices and finance", None, None, None, None, None),
        ("Gas price, AECO", "=Live_Gas", "$/GJ", "usd2", "AER Alberta Energy Outlook (ST98), September 2026", "Published"),
        ("Carbon price in 2027, and by 2040", f'=TEXT($C${g.TIER_R0 + 1},"$0")&" to "&TEXT($C${g.TIER_R1},"$0")', "$/t CO2e", None, "Canada–Alberta agreement, May 2026. Counted in full; credits have traded lower", "Published"),
        ("Electricity price", row("power"), "$/MWh", "usd", "Alberta pool, 2025 to 2026 average range", "Assumed"),
        ("Discount rate, after tax, constant dollars", "=Live_Disc", "", "pct", "Set in the problem statement", "Project basis"),
        ("Income tax rate", row("tax"), "", "pct", "Federal 15% plus Alberta 8%", "Published"),
        ("Installation and contingency", f'=TEXT({I["install"].split("!")[1]},"0.00")&"x and "&TEXT({I["contingency"].split("!")[1]},"0.00")&"x"', "", None, "On equipment cost from Turton. AACE Class 5 estimate, −30%/+50%", "Assumed")]
    assert len(items) == KEY_ROWS, len(items)
    inp.section(r, "Key Assumptions", 2, 6, note="Everything else is listed below")
    inp.heads(r + 1, 2, ["Assumption", "Value", "Unit", "Basis", "Status"])
    inp.ws.cell(row=r + 1, column=4).alignment = Alignment(horizontal="left", vertical="bottom", indent=1)
    for i, (lab, v, unit, fmt, why, status) in enumerate(items):
        rr = r + 2 + i
        if v is None:
            inp.put(rr, 2, lab, "label", bold=True)
            continue
        inp.put(rr, 2, lab, "label", indent=1)
        inp.put(rr, 3, v, "calc", fmt, align="right")
        inp.put(rr, 4, unit, "note", indent=1)
        inp.put(rr, 5, why, "note")
        inp.put(rr, 6, status, "label", indent=1)
        for c in range(2, 7):
            inp.ws.cell(row=rr, column=c).border = Border(bottom=hair)
