"""Builds the Heat Recovery Retrofit Excel model (template + default case).

python3 build_model.py case.json out.xlsx map.json
"""
import json, pathlib, re, sys, datetime
from openpyxl import Workbook
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.utils import get_column_letter as CL
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.chart import BarChart, LineChart, ScatterChart, Reference, Series
from openpyxl.chart.series import SeriesLabel
from openpyxl.chart.layout import Layout, ManualLayout
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import RichTextProperties
from openpyxl.formatting.rule import ColorScaleRule, FormulaRule
from openpyxl.comments import Comment
from openpyxl.worksheet.pagebreak import Break
import xlkit
from xlkit import Sheet, F, code_name, font, fill, thick, thin, hair, NAVY, NAVY2, GOLD, BLUE, GREEN, LGREY, FILL_IN, FILL_APP, WHITE
from charts import style_chart, text_categories, color_series, labels, rich as _rich, title as _title, noline as _noline
import fin_tabs, inputs_tab, map_tabs

CASE = json.load(open(sys.argv[1]))
_pre = pathlib.Path(__file__).with_name("prefill.json")
PRE = json.load(open(_pre)) if _pre.exists() else {}        # results the macros write, so the tables are full when the file is first opened
OUT, MAPOUT = sys.argv[2], sys.argv[3]
D, K = CASE["data"], CASE["constants"]
STREAMS = ["H1", "H2", "H3", "H4", "H5", "H6", "C1", "C2", "C3", "C4", "C5"]
YEARS = 30                     # operating years on the timeline
TOL = 1e-6

wb = Workbook()
wb.remove(wb.active)
try:
    wb._named_styles['Normal'].font = Font(name='Arial', size=9)
except Exception:
    pass
HORET, HOSCALE = "'Hot Oil Loop'!$D$8", "'Hot Oil Loop'!$D$15"
# Sections of the workbook in reading order: (divider tab, tab colour, what the section answers, tabs). The first section needs no divider.
SECTIONS = [(None, "1F3864", "Where to start", ["Cover", "Model Map"]),
            ("Inputs >>", "FFD966", "What you can change, and what it does to the results", ["Inputs", "Assumptions"]),
            ("Results >>", "1F3864", "Which option is best, and how sure that is", ["Dashboard", "Options Summary", "Sensitivity", "Monte Carlo"]),
            ("Process Design >>", "2F5597", "How much heat can be recovered, and between which streams", ["Stream Table", "Pinch Targets", "Stream Matches", "Heat by Interval"]),
            ("Equipment >>", "8497B0", "What has to be built", ["Exchanger Sizing", "Exchanger Network", "Hot Oil Loop", "Data Sheets", "Mechanical", "Piping"]),
            ("Financials >>", "1F3864", "What it costs and what it earns", ["Capital Cost", "DCF", "NPV Waterfall", "With vs Without", "Forecast"]),
            ("Operation >>", "8497B0", "Whether it runs safely away from the design point", ["Operability", "Turbine Trip", "Exergy"]),
            ("Backup >>", "595959", "Drawings, checks, definitions and raw data", ["Drawings", "Checks", "Nomenclature", "Sizing Trials"])]
ORDER = [n for dv, _, _, names in SECTIONS for n in ([dv] if dv else []) + names]
DIVIDERS = [q[0] for q in SECTIONS if q[0]]
DESC = {                                                        # one line per tab: header of the tab, Cover, dividers and Model Map
    "Cover": "Status, contents, colour key and macros",
    "Model Map": "How the tabs connect and how the numbers roll up to NPV",
    "Inputs": "Pick a case, change prices and switches, and read the results on the same page",
    "Assumptions": "The key assumptions first, then every engineering and price number with its source",
    "Dashboard": "Key results and charts for the live case",
    "Options Summary": "The four options side by side, and the decision matrix",
    "Sensitivity": "What moves NPV, where it breaks even, and the plant redesigned over a range",
    "Monte Carlo": "1,000 runs with random prices, capital and utilization",
    "Stream Table": "The 11 process streams: temperatures, heat-capacity flows and duties",
    "Pinch Targets": "Least fired heat and cooling the process could run on",
    "Stream Matches": "Which hot stream heats which cold stream, and how much heat fits",
    "Heat by Interval": "Second-law check of every match, one temperature interval at a time",
    "Exchanger Sizing": "Cheapest standard shell that does each duty",
    "Exchanger Network": "Heat recovered, heaters and coolers left over, area and cost",
    "Hot Oil Loop": "Exhaust coil, reboiler duty, oil pump and loop cost",
    "Data Sheets": "Sizing of every exchanger, step by step: S2 first, S1 folded below it",
    "Mechanical": "Wall thickness, tubesheets, nozzles and weight of the S2 exchangers",
    "Piping": "Line sizes, loop pressure drop, pump, expansion tank and ducts",
    "Capital Cost": "From equipment cost to total capital, by option",
    "DCF": "Free cash flow, NPV and IRR: S2 first, S1 and S4 folded below it",
    "NPV Waterfall": "What builds NPV and what takes away from it",
    "With vs Without": "Operating cost of the plant today and with the project",
    "Forecast": "Income statement, cash flow statement and balance sheet",
    "Operability": "Part load, summer, fouling, bypasses, control and tube rupture",
    "Turbine Trip": "Reboiler duty in the 30 minutes after the exhaust heat is lost",
    "Exergy": "Where useful work is lost in each option",
    "Drawings": "Pictures of the 13 CAD sheets and the 3D model",
    "Checks": "Balances and limits that must hold in every case, and the comparison with the app",
    "Nomenclature": "Equipment tags, stream IDs, options and terms",
    "Sizing Trials": "Every shell arrangement tried for each exchanger",
}
xlkit.TABS.update(DESC)
TABC = {n: col for dv, col, _, names in SECTIONS for n in ([dv] if dv else []) + names}
S = {}
for n in ORDER:
    S[n] = Sheet(wb, n, tab=TABC[n])
NAMES = {}


def name(nm, sheet, r, c):
    NAMES[nm] = f"'{sheet}'!${CL(c)}${r}"
    wb.defined_names[nm] = DefinedName(nm, attr_text=NAMES[nm])
    return nm


def link(ref):
    return "=" + ref


def fade(ws, rng, cond):
    """White text for rows or columns not in use, so an empty exchanger slot looks empty."""
    ws.conditional_formatting.add(rng, FormulaRule(formula=[cond], font=Font(name="Arial", color="FFFFFF")))


# ------------------------------------------------ live drivers (Inputs) by key
CV = D["inputs"]
LIVE_NAME = {"capacity": "Live_Size", "acidGasPct": "Live_Acid", "inletHeater": "Live_Heater", "inletPct": "Live_Season", "dTmin": "Live_DTmin", "stackT": "Live_Stack", "oilSupply": "Live_Oil", "s4CutPct": "Live_S4cut"}
AMAP = {"cells": {}, "results": []}


def A(key):
    return LIVE_NAME[key]


# ====================================================================================== Assumptions
inp = S["Assumptions"]
for c, w in zip("BCDEFGHI", [46, 13, 17, 82, 19, 3, 34, 9]):
    inp.ws.column_dimensions[c].width = w
inp.title("Assumptions", None, 9, units="Units as listed")
for c_, t_, col_, bg_ in ((3, "Input", BLUE, FILL_IN), (4, "Constant", BLUE, WHITE)):
    x_ = inp.ws.cell(row=4, column=c_, value=t_)
    x_.font, x_.fill, x_.alignment = font(col_, True, 8), fill(bg_), Alignment(horizontal="center", vertical="center")
    x_.border = Border(left=thin, right=thin, top=thin, bottom=thin)
I = {}
B, E, C = K["BASIS"], K["ECON"], K["COST"]
OPS, FOUL, PRESS = K["OPS"], K["FOUL"], K["PRESSURE"]
row = 5 + inputs_tab.KEY_ROWS + 3                       # the key assumptions go on top, once the prices are known


def status(src):
    """How firm a number is, read from the words of its source."""
    t = src.lower()
    has = lambda *w: any(q in t for q in w)
    return ("To confirm" if has("confirm", "check against the chosen") else "Typical value" if t.startswith("typical") else "Assumed" if has("assumption", "project basis", "project schedule", "screening value", "design choice") else "Project constraint" if has("kick-off", "above process inlet", "added to the", "counts as met")
            else "From the layout" if has("3d layout") else "Definition" if has("exact", "equivalence", "pitch less", "reference environment", "ideal gas", "linearized")
            else "Published" if has("turton", "kern", "gpsa", "kohl", "bryan", "tema", "eccc", "regulations", "federal", "agreement", "bank of canada", "cost index", "aace", "szargut", "dittus", "six-tenths", "steam near", "c5h13no2", "ganapathy") else "Typical value")


def block(title, items):
    global row
    inp.section(row, title, 2, 6)
    inp.heads(row + 1, 2, ["Assumption", "Value", "Unit", "Source or basis", "Status"])
    row += 2
    for key, label, val, unit, src, fmt in items:
        inp.put(row, 2, label, "label")
        inp.put(row, 3, val, "input", fmt)
        inp.put(row, 4, unit, "note")
        inp.put(row, 5, src, "note")
        inp.put(row, 6, status(src), "label")
        I[key] = inp.ref(row, 3)
        name("in_" + key.replace(".", "_"), "Assumptions", row, 3)
        row += 1
    row += 1


TURTON = "Turton et al. (2012), App. A"
block("Plant basis", [
    ("gasCpMolar", "Gas molar heat capacity", B["gasCpMolar"], "kJ/kmol·K", "Lean natural gas near 6 to 8 MPa; checked against GPSA Section 13", "n1"),
    ("scf", "Standard volume of one lb-mol", 379.49, "scf/lb-mol", "Ideal gas at 60 °F and 14.696 psia (GPSA)", "n2"),
    ("lb", "Kilograms per pound", 0.45359237, "kg/lb", "Exact conversion", "n5"),
    ("amineWtPct", "MDEA strength", B["amineWtPct"], "wt %", "Typical 40 to 50 wt % (Kohl and Nielsen, 1997)", "n1"),
    ("amineDensity", "Amine solution density", B["amineDensity"], "kg/m³", "45 wt % MDEA near 40 °C", "n0"),
    ("mwMdea", "MDEA molar mass", 119.16, "kg/kmol", "Methyldiethanolamine, C5H13NO2", "n2"),
    ("amineCp", "Amine solution heat capacity", B["amineCp"], "kJ/kg·K", "45 wt % MDEA, 3.5 to 3.7 kJ/kg·K", "n2"),
    ("acidPickup", "Acid gas loading pick-up", B["acidPickup"], "mol/mol", "Rich minus lean loading; model assumption", "n2"),
    ("steamRatio", "Reboiler steam ratio", B["steamRatio"], "kg/L", "About 1 lb/gal of lean amine (Addington and Ness, Bryan Research)", "n3"),
    ("steamLatent", "Steam latent heat", B["steamLatent"], "kJ/kg", "Saturated steam near 120 °C", "n0"),
    ("condenserFraction", "Condenser duty, share of reboiler duty", B["condenserFraction"], "fraction", "Model assumption", "n2"),
    ("leanAmineT", "Lean amine from regenerator", B["leanAmineT"], "°C", "Regenerator bottoms", "n1"),
    ("absorberLeanT", "Lean amine to absorber", B["absorberLeanT"], "°C", "Project basis", "n1"),
    ("richAmineT", "Rich amine from absorber", B["richAmineT"], "°C", "Project basis", "n1"),
    ("richToStripperT", "Rich amine to regenerator", B["richToStripperT"], "°C", "Project basis", "n1"),
    ("c2In", "Amine reboiler, boiling start", 119, "°C", "Reboiler linearized over 2 °C", "n1"),
    ("c2Out", "Amine reboiler, boiling end", 121, "°C", "Reboiler linearized over 2 °C", "n1"),
    ("h4In", "Regenerator overhead in", 102, "°C", "Project basis", "n1"),
    ("h4Out", "Regenerator overhead out", 50, "°C", "Project basis", "n1"),
    ("waterRemoved", "Water removed by TEG", B["waterRemoved"], "lb/MMscf", "Project basis", "n1"),
    ("tegRatio", "TEG circulation", B["tegRatio"], "gal TEG/lb water", "GPSA rule of thumb, 2 to 5 gal/lb", "n1"),
    ("galL", "Litres per US gallon", 3.78541, "L/gal", "Exact conversion", "n5"),
    ("tegDensity", "TEG density", 1.12, "kg/L", "Triethylene glycol", "n2"),
    ("tegCp", "TEG heat capacity", B["tegCp"], "kJ/kg·K", "Lean TEG near 100 °C", "n2"),
    ("tegReboilerT", "TEG reboiler temperature", B["tegReboilerT"], "°C", "GPSA, 204 °C maximum for TEG", "n1"),
    ("tegFeedT", "Rich TEG to still", B["tegFeedT"], "°C", "Project basis", "n1"),
    ("tegLeanOut", "Lean TEG cooled to", 60, "°C", "Project basis", "n1"),
    ("c3In", "Rich TEG from contactor", 50, "°C", "Project basis", "n1"),
    ("waterLatent", "Water latent heat", 2257, "kJ/kg", "At 100 °C", "n0"),
    ("tegReflux", "Still reflux", B["tegReflux"], "fraction", "Model assumption", "n2"),
    ("compression", "Compression power", B["compressionKwPerMmscfd"], "kW per MMscf/d", "Inlet plus sales compression; model assumption", "n0"),
    ("exhaustKgPerSPerMw", "Turbine exhaust flow", B["exhaustKgPerSPerMw"], "kg/s per MW", "Industrial gas turbine, 3 to 4 kg/s per MW", "n2"),
    ("exhaustCp", "Exhaust heat capacity", B["exhaustCp"], "kJ/kg·K", "Flue gas, 400 to 500 °C", "n2"),
    ("exhaustT", "Exhaust temperature", B["exhaustT"], "°C", "Industrial gas turbine, 450 to 520 °C", "n0"),
    ("exhaustExtraDt", "Extra approach on exhaust matches", B["exhaustExtraDt"], "°C", "Kick-off constraint C1 (gas-side film)", "n0"),
    ("compDischargeT", "Compressor discharge", B["compDischargeT"], "°C", "Project basis", "n0"),
    ("gasCoolT", "Gas cooled to", B["gasCoolT"], "°C", "Project basis", "n0"),
    ("winterInletT", "Winter inlet gas", B["winterInletT"], "°C", "Project basis", "n0"),
    ("inletHeatToT", "Inlet gas heated to", B["inletHeatToT"], "°C", "Hydrate margin; project basis", "n0"),
])
H_DEF = {"H1": 0.35, "H2": 0.35, "H3": 1.2, "H4": 1.5, "H5": 0.6, "H6": 0.06, "C1": 1.2, "C2": 2.0, "C3": 0.6, "C4": 1.0, "C5": 0.35}
block("Film coefficients, h", [("h_" + s, f"{s} film coefficient", H_DEF[s], "kW/m²·K", "Typical for the service (Turton Table 11.11; Coulson and Richardson Vol. 6)", "n2") for s in STREAMS])
block("Economics", [
    ("startYear", "First operating year", E["startYear"], "year", "Project schedule; capital spent in the year before", "yr"),
    ("hours", "Operating hours", E["hours"], "h/yr", "Project basis", "n0"),
    ("heaterEff", "Fired heater efficiency", E["heaterEfficiency"], "fraction", "Project basis", "pct"),
    ("ef", "CO2e emission factor, natural gas", E["emissionFactor"], "t/GJ", "About 50 kg CO2/GJ; ECCC National Inventory Report, Annex 6", "n3"),
    ("tax", "Income tax rate", E["taxRate"], "fraction", "Federal 15 % plus Alberta 8 %", "pct"),
    ("depYears", "Depreciation, straight line", E["depreciationYears"], "years", "Model assumption", "n0"),
    ("ccaRate", "CCA rate, Class 43.1 (heat recovery equipment)", 0.30, "per yr", "Income Tax Regulations, Sch. II; declining balance, half-year rule", "pct0"),
    ("carbonUplift", "Accelerated carbon path, uplift on the schedule", 0.25, "fraction", "Model assumption for the Accelerated toggle", "pct0"),
    ("om", "O&M, share of capital", E["omPct"], "per yr", "Model assumption", "pct"),
    ("fanFactor", "Air-cooler fan power, share of duty", E["fanFactor"], "fraction", "Model assumption", "pct"),
    ("power", "Electricity price", E["powerPrice"], "$/MWh", "Model assumption (Alberta pool, 2025 to 2026 average range)", "usd"),
    ("kwhGj", "GJ per kWh", 0.0036, "GJ/kWh", "Exact conversion", "n4"),
])
inp.section(row, "TIER carbon price schedule", 2, 6)
inp.heads(row + 1, 2, ["Year", "Price", "Unit", "Source or basis", "Status"])
row += 2
TIER_R0 = row
for y, p in K["TIER"].items():
    inp.put(row, 2, int(y), "input", "yr", align="left")
    inp.put(row, 3, p, "input", "usd")
    inp.put(row, 4, "$/t CO2e", "note")
    inp.put(row, 5, "Canada–Alberta implementation agreement, May 2026" if int(y) <= 2027 or int(y) in (2035, 2040) else "Model assumption between published points", "note")
    inp.put(row, 6, status(inp.ws.cell(row=row, column=5).value), "label")
    row += 1
TIER_R1 = row - 1
inp.put(row, 2, "Straight line between the years listed; the last price holds after that.", "note")
row += 2
block("Capital cost", [
    ("k1", "Turton K1, heat exchanger", C["k1"], "", TURTON + ", floating head", "n4"),
    ("k2", "Turton K2, heat exchanger", C["k2"], "", TURTON, "n4"),
    ("k3", "Turton K3, heat exchanger", C["k3"], "", TURTON, "n4"),
    ("aMin", "Correlation minimum area", C["aMin"], "m²", TURTON, "n0"),
    ("aMax", "Largest shell", C["aMax"], "m²", TURTON + "; larger duties use parallel shells", "n0"),
    ("fbm", "Bare-module factor, WHRU coil", C["fbm"], "", TURTON + ", carbon steel, moderate pressure; shell-and-tube units use B1 + B2·F_P below", "n2"),
    ("cepciBase", "CEPCI, correlation basis", C["cepciBase"], "", "Turton (2001 = 397)", "n0"),
    ("cepciNow", "CEPCI, estimate basis", C["cepciNow"], "", "Chemical Engineering Plant Cost Index, 2025 to 2026 level", "n0"),
    ("fx", "CAD per USD", C["fx"], "", "Bank of Canada, 2026 average", "n2"),
    ("install", "Retrofit installation factor", 1.3, "x", "Model assumption for tie-ins and demolition", "x"),
    ("contingency", "Contingency", 1.2, "x", "AACE Class 5 practice", "x"),
    ("s4Base", "S4 controls and instrumentation, at 100 MMscf/d", 250000, "$", "Model assumption", "usd"),
    ("s4Exp", "S4 scale exponent", 0.6, "", "Six-tenths rule", "n2"),
    ("pk1", "Turton K1, centrifugal pump", K["PUMP"]["k1"], "", TURTON, "n4"),
    ("pk2", "Turton K2, centrifugal pump", K["PUMP"]["k2"], "", TURTON, "n4"),
    ("pk3", "Turton K3, centrifugal pump", K["PUMP"]["k3"], "", TURTON, "n4"),
    ("pfbm", "Bare-module factor, pump", K["PUMP"]["fbm"], "", TURTON, "n2"),
])
block("Shell-and-tube design basis", [
    ("tubeOd", "Tube outside diameter", 0.01905, "m", "3/4 in. OD, 14 BWG; Kern (1950) Table 9", "n5"),
    ("tubeL", "Tube length", 6.096, "m", "20 ft standard length", "n3"),
    ("fMin", "Lowest F correction accepted", 0.8, "", "Kern (1950); below this, add shells in series", "n2"),
    ("fpLim", "Pressure factor applies above", 5, "barg", TURTON + ", Table A.2", "n0"),
    ("fpH1", "Pressure factor C1, both sides above the limit", 0.03881, "", TURTON + ", Table A.2", "n5"),
    ("fpH2", "Pressure factor C2, both sides above the limit", -0.11272, "", TURTON + ", Table A.2", "n5"),
    ("fpH3", "Pressure factor C3, both sides above the limit", 0.08183, "", TURTON + ", Table A.2", "n5"),
    ("fpT1", "Pressure factor C1, tube side only", -0.00164, "", TURTON + ", Table A.2; high-pressure fluid in the tubes", "n5"),
    ("fpT2", "Pressure factor C2, tube side only", -0.00627, "", TURTON + ", Table A.2", "n5"),
    ("fpT3", "Pressure factor C3, tube side only", 0.0123, "", TURTON + ", Table A.2", "n5"),
    ("bmB1", "Bare-module B1, shell and tube", 1.63, "", TURTON + ", Table A.4", "n2"),
    ("bmB2", "Bare-module B2, shell and tube", 1.66, "", TURTON + ", Table A.4, carbon steel (F_M = 1)", "n2"),
])
PR_, DPM, VM = K["PROPS"], K["DP_MAX"], K["V_MAX"]
KERN_ = "Kern (1950)"
block("Exchanger rating basis", [
    ("tubeId", "Tube inside diameter", K["TUBE_ID"], "m", "3/4 in. OD, 14 BWG; " + KERN_ + ", Table 10", "n5"),
    ("tubeK", "Tube wall thermal conductivity", K["TUBE_K"], "W/m·K", "Carbon steel", "n0"),
    ("pitchT", "Tube pitch, triangular", K["PITCH"]["pt"], "m", "1 in. triangular pitch; " + KERN_ + ", Table 9", "n4"),
    ("pitchG", "Clearance between tubes", K["PITCH"]["gap"], "m", "Pitch less outside diameter", "n5"),
    ("pitchDe", "Shell-side equivalent diameter", K["PITCH"]["de"], "m", "0.73 in. for 3/4 in. tubes on 1 in. triangular pitch; " + KERN_ + ", Fig. 28", "n4"),
    ("dpGas", "Allowable pressure drop, gas side", DPM["gas"], "kPa", "Model assumption; 0.2 to 0.7 bar is usual for high-pressure gas", "n0"),
    ("dpLiq", "Allowable pressure drop, liquid side", DPM["liquid"], "kPa", "10 psi per side, " + KERN_, "n0"),
    ("vGas", "Highest tube velocity, gas", VM["gas"], "m/s", "Model assumption, vibration and noise", "n0"),
    ("vLiq", "Highest tube velocity, liquid", VM["liquid"], "m/s", "Carbon steel erosion and corrosion limit; model assumption", "n0"),
    ("gasEff", "Compressor efficiency, for the power lost to pressure drop", K["GAS_EFF"], "fraction", "Model assumption", "pct0"),
])
FL_ = [("gas", "Natural gas"), ("amine", "Amine solution, 45 wt % MDEA"), ("glycol", "TEG solution"), ("oil", "Hot oil")]
FSRC = {"gas": "Lean gas near 7 MPa and 50 to 130 °C", "amine": "45 wt % MDEA near 80 °C", "glycol": "Lean TEG near 110 °C", "oil": "Synthetic heat-transfer fluid near 150 °C"}
_fp = []
for k_, lab_ in FL_:
    p_ = PR_[k_]
    _fp.append((k_ + "_cp", lab_ + ": heat capacity", p_["cp"], "kJ/kg·K", FSRC[k_] + ("; 40 kJ/kmol·K over 18 kg/kmol" if k_ == "gas" else ""), "n3"))
    if k_ == "gas":
        _fp += [("gas_mw", lab_ + ": molar mass", p_["mw"], "kg/kmol", "Lean Montney sales-type gas; model assumption", "n1"), ("gas_z", lab_ + ": compressibility factor", p_["z"], "", "Near 7 to 9.5 MPa and 70 to 130 °C; model assumption", "n2")]
    else:
        _fp.append((k_ + "_rho", lab_ + ": density", p_["rho"], "kg/m³", FSRC[k_], "n0"))
    _fp += [(k_ + "_mu", lab_ + ": viscosity", p_["mu"], "Pa·s", FSRC[k_] + "; confirm with the process simulation", '0.0000000'), (k_ + "_k", lab_ + ": thermal conductivity", p_["k"], "W/m·K", FSRC[k_] + "; confirm with the process simulation", "n3")]
block("Fluid properties for the exchanger rating", _fp)
inp.section(row, "Standard shells", 2, 6)
inp.heads(row + 1, 2, ["Shell inside diameter, in", "Tubes", "Unit", "Source or basis", "Status"])
row += 2
_k0 = row
for sid_, nt_ in K["KERN9"]:
    inp.put(row, 2, sid_, "const", "n2", align="left")
    inp.put(row, 3, nt_, "const", "n0")
    inp.put(row, 4, "count", "note")
    inp.put(row, 5, KERN_ + ", Table 9: 3/4 in. tubes, 1 in. triangular pitch, 2 passes", "note")
    inp.put(row, 6, "Published", "label")
    row += 1
KS, KT, KN = f"'Assumptions'!$B${_k0}:$B${row - 1}", f"'Assumptions'!$C${_k0}:$C${row - 1}", len(K["KERN9"])
row += 1
block("Hot-oil loop and operability", [
    ("fluxMax", "Amine reboiler heat-flux limit", OPS["heatFluxMax"], "kW/m²", "8,000 Btu/h·ft², conservative limit (Bryan Research; Lieberman)", "n1"),
    ("skinMax", "Amine-side wall temperature limit", OPS["amineSkinMax"], "°C", "300 °F, conservative end of the 300 to 325 °F range for MDEA", "n0"),
    ("oilCp", "Hot-oil heat capacity", OPS["oilCp"], "kJ/kg·K", "Synthetic heat-transfer fluid near 150 °C (supplier data sheets)", "n2"),
    ("oilRho", "Hot-oil density", OPS["oilRho"], "kg/m³", "Supplier data sheets", "n0"),
    ("oilH", "Hot-oil film coefficient", OPS["oilH"], "kW/m²·K", "Turbulent organic liquid in tubes", "n2"),
    ("filmMax", "Hot-oil film temperature limit", OPS["oilFilmMax"], "°C", "Check against the chosen fluid's data sheet", "n0"),
    ("loopDp", "Loop pressure drop the pump is rated for", OPS["loopDp"], "kPa", "3D layout: 186 kPa calculated on Piping plus about a third", "n0"),
    ("pumpEff", "Pump efficiency", OPS["pumpEff"], "fraction", "Model assumption", "pct"),
    ("allowance", "Loop allowance (piping, expansion tank, oil, controls)", OPS["loopAllowance"], "of equipment", "Model assumption", "pct"),
    ("inventory", "Oil in circulation", OPS["oilInventory"], "m³", "3D layout: pipes, coil and reboiler tubes, on Piping", "n0"),
    ("metal", "Heat capacity multiplier for metal", OPS["metalFactor"], "x", "3D layout: steel that follows the oil temperature, on Piping", "x"),
    ("whruDt", "WHRU extra approach", OPS["whruExtraDt"], "°C", "Kick-off constraint C1", "n0"),
    ("retMargin", "Oil return margin", OPS["returnMargin"], "°C", "Above process inlet plus ΔTmin, then rounded up to 5 °C", "n0"),
    ("reboilerT", "Amine boiling temperature", OPS["reboilerT"], "°C", "Regenerator bottoms", "n0"),
    ("exponent", "Film coefficient exponent on flow", OPS["exponent"], "", "Dittus–Boelter, h ∝ Re^0.8", "n2"),
    ("bypassMargin", "Bypass control margin", OPS["bypassMargin"], "", "Added to the largest bypass found", "pct"),
    ("rateTol", "Rating tolerance", OPS["rateTol"], "", "A duty within 1 % counts as met", "pct"),
])
CO, XDK = K["COIL"], K["XD"]
block("WHRU finned coil", [
    ("co_do", "Coil tube outside diameter", CO["dOut"], "m", "2.0 in boiler tube", "n4"),
    ("co_di", "Coil tube inside diameter", CO["dIn"], "m", "0.12 in wall", "n4"),
    ("co_fh", "Fin height", CO["finH"], "m", "0.75 in solid helical fin", "n4"),
    ("co_ft", "Fin thickness", CO["finT"], "m", "0.05 in", "n5"),
    ("co_fn", "Fin density", CO["finN"], "fins/m", "4 fins/in; low density suits the low oil-side coefficient (Ganapathy)", "n1"),
    ("co_pt", "Tube pitch, equilateral triangle", CO["pitch"], "m", "4.0 in", "n4"),
    ("co_kf", "Fin thermal conductivity", CO["kFin"], "W/m·K", "Carbon steel near 400 °C", "n0"),
    ("co_kw", "Tube wall thermal conductivity", CO["kWall"], "W/m·K", "Carbon steel", "n0"),
    ("co_g", "Design gas mass velocity, minimum free area", CO["gDesign"], "kg/m²·s", "Design choice; trade-off table on Hot Oil Loop", "n1"),
    ("co_duct", "Duct, transition and diverter allowance", CO["ductKpa"], "kPa", "Model assumption; confirm with the WHRU vendor", "n2"),
    ("co_r", "Gas constant, flue gas", CO["R"], "J/kg·K", "Air value", "n0"),
    ("co_p", "Exhaust pressure", CO["pAtm"], "kPa", "Near atmospheric", "n1"),
    ("co_pr", "Flue-gas Prandtl number", 0.70, "", "Air near 400 °C", "n2"),
])
block("Volume units", [
    ("boeFactor", "Gas volume per barrel of oil equivalent", 6, "Mscf/boe", "6:1 energy equivalence, NI 51-101", "n1"),
])
block("Exergy", [
    ("x_t0", "Dead-state temperature", XDK["t0"], "°C", "15 °C and 101.3 kPa reference environment", "n1"),
    ("x_phi", "Chemical exergy of natural gas / LHV", XDK["phi"], "", "Szargut et al. (1988); Kotas (1995)", "n3"),
])
inp.section(row, "Fouling resistances (design)", 2, 6)
inp.heads(row + 1, 2, ["Service", "R_f", "Unit", "Source or basis", "Status"])
row += 2
FOUL_R0 = row
FOUL_KEYS = list(FOUL.keys())
for k_ in FOUL_KEYS:
    inp.put(row, 2, K["SERVICE_NAME"][k_], "label")
    inp.put(row, 3, FOUL[k_], "input", "n3")
    inp.put(row, 4, "m²·K/kW", "note")
    inp.put(row, 5, "TEMA RGP-T-2.4 design fouling resistances" + (" (natural gas flue gas)" if k_ == "flue" else ""), "note")
    inp.put(row, 6, "Published", "label")
    I["foul_" + k_] = inp.ref(row, 3)
    row += 1
FOUL_R1 = row - 1
row += 1
inp.section(row, "Stream service and pressure", 2, 6)
inp.heads(row + 1, 2, ["Stream", "Pressure", "Unit", "Service", "Status"])
row += 2
PR_R0 = row
SERV = K["SERVICE"]
for s in STREAMS + ["OIL"]:
    inp.put(row, 2, s if s != "OIL" else "OIL (hot-oil loop)", "label")
    inp.put(row, 3, PRESS[s], "input", "n0")
    inp.put(row, 4, "kPag", "note")
    inp.put(row, 5, K["SERVICE_NAME"][SERV[s]] + ("; suction of the inlet compressor, 30 to 130 °C to 7,000 kPag at 75 %" if s == "C5" else ("; operating pressure, screening value" if SERV[s] == "gas" else "; screening value, confirm against the P&IDs")), "note")
    inp.put(row, 6, status(inp.ws.cell(row=row, column=5).value) if s != "C5" else "Assumed", "label")
    I["p_" + s] = inp.ref(row, 3)
    I["serv_" + s] = SERV[s]
    row += 1
inp.put(row, 2, "Design margin, gas", "label")
inp.put(row, 3, K["GAS_MARGIN"], "input", "pct")
inp.put(row, 5, "Added to the operating pressure of the gas streams; liquids are already at design", "note")
inp.put(row, 6, "Assumed", "label")
I["gasMargin"] = inp.ref(row, 3)
row += 1
row += 1
inp.section(row, "Turbine-trip backup modes", 2, 6)
inp.heads(row + 1, 2, ["Mode", "Delay, s", "Ramp, %/min", "Standby, share of duty", "Status"])
row += 2
TRIP_R0 = row
for k_, md in K["TRIP_MODES"].items():
    inp.put(row, 2, md["label"], "label")
    inp.put(row, 3, md["delay"], "input", "n0")
    inp.put(row, 4, md["ramp"], "input", "pct0")
    inp.put(row, 5, md["standby"], "input", "pct", align="right")
    inp.put(row, 6, "Assumed", "label")
    row += 1
TRIP_R1 = row - 1
inp.put(row, 2, "Delay = time until the backup burner adds duty. Ramp = share of full reboiler duty per minute.", "note")
row += 2
W = K["WEIGHTS"]
block("Decision matrix weights", [
    ("w_npv", "After-tax NPV", W["npv"], "points", "Kick-off criteria weighting", "n0"),
    ("w_co2", "CO2e avoided", W["co2"], "points", "Kick-off criteria weighting", "n0"),
    ("w_capex", "Capital cost", W["capex"], "points", "Kick-off criteria weighting", "n0"),
    ("w_payback", "Payback", W["payback"], "points", "Kick-off criteria weighting", "n0"),
    ("w_units", "New units (complexity)", W["units"], "points", "Kick-off criteria weighting", "n0"),
    ("w_robust", "NPV at half gas and carbon prices", W["robust"], "points", "Kick-off criteria weighting", "n0"),
])
inp.section(row, "References", 2, 6)
for t_ in ["Bryan Research & Engineering: Addington and Ness, An Evaluation of General Rules of Thumb in Amine Sweetening Unit Design and Operation.",
           "GPSA, Engineering Data Book, 14th ed.", "Kern, D. Q. (1950). Process Heat Transfer. McGraw-Hill.", "Kohl, A. and Nielsen, R. (1997). Gas Purification, 5th ed. Gulf.",
           "Kotas, T. J. (1995). The Exergy Method of Thermal Plant Analysis. Krieger.", "Sinnott, R. K. Coulson and Richardson's Chemical Engineering, Vol. 6. Elsevier.",
           "Szargut, J., Morris, D. and Steward, F. (1988). Exergy Analysis of Thermal, Chemical, and Metallurgical Processes. Hemisphere.",
           "Turton, R., Bailie, R., Whiting, W. and Shaeiwitz, J. (2012). Analysis, Synthesis, and Design of Chemical Processes, 4th ed. Prentice Hall."]:
    row += 1
    inp.put(row, 2, t_, "label", size=8)
for r_ in range(5, row + 1):                      # units and status stand clear of the column before them
    for c_ in (4, 6):
        x_ = inp.ws.cell(row=r_, column=c_)
        if isinstance(x_.value, str) and x_.fill.start_color.rgb[-6:] not in (NAVY, FILL_IN):
            x_.alignment = Alignment(horizontal="left", vertical="bottom" if x_.font.b else "center", indent=1)
JUMP = [(r_, inp.ws.cell(row=r_, column=2).value) for r_ in range(5, row) if inp.ws.cell(row=r_, column=1).value == "x"]
inp.section(5, "Jump To", 8, 9)
for i, (r_, t_) in enumerate(JUMP):
    x_ = inp.put(6 + i, 8, f"=HYPERLINK(\"#'Assumptions'!B{r_}\",\"{t_}\")", "label")
    x_.font = font("1F3864", False, 9, underline="single")
_n0 = 5 + inputs_tab.KEY_ROWS + 3
inp.section(_n0, "How Firm Are the Numbers", 8, 9)
_st = ["Published", "Definition", "Typical value", "Project constraint", "From the layout", "Assumed", "To confirm"]
for i, t_ in enumerate(_st):
    inp.put(_n0 + 1 + i, 8, t_, "label")
    inp.put(_n0 + 1 + i, 9, f'=COUNTIF($F${_n0}:$F${row},H{_n0 + 1 + i})', "calc", "int", align="right")
inp.put(_n0 + 1 + len(_st), 8, "Numbers on this tab", "label", bold=True)
inp.put(_n0 + 1 + len(_st), 9, f"=SUM(I{_n0 + 1}:I{_n0 + len(_st)})", "calc", "int", bold=True, align="right")
inp.total_line(_n0 + 1 + len(_st), 8, 9)
ASSUME_N = inp.ref(_n0 + 1 + len(_st), 9)
inp.ws.freeze_panes = "C5"

# ====================================================================================== Inputs (inputs_tab.py)
inputs_tab.build(globals())
inputs_tab.key_assumptions(globals(), 5)

# ====================================================================================== Streams
st = S["Stream Table"]
for c, w in zip("BCDEFGHIJKLMNOPQRSTUVWXY", [30, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 14, 40, 10, 11, 12, 12]):
    st.ws.column_dimensions[c].width = w
st.title("Stream Table", None, 25, units="kW, kW/K, °C")
st.section(5, "Plant quantities", 2, 4)
st.heads(6, 2, ["Quantity", "Unit", "Value"])
Q = {}
DER = [
    ("cap", "Plant size", "MMscf/d", "=" + A("capacity"), None),
    ("gasKmolH", "Gas molar flow", "kmol/h", "=D7*1000000/" + I["scf"] + "*" + I["lb"] + "/24", "gasKmolH"),
    ("cpGas", "Gas CP", "kW/K", "=D8*" + I["gasCpMolar"] + "/3600", "cpGas"),
    ("acidKmolH", "Acid gas", "kmol/h", "=D8*" + A("acidGasPct") + "/100", "acidKmolH"),
    ("molarity", "MDEA molarity", "kmol/m³", "=" + I["amineWtPct"] + "/100*" + I["amineDensity"] + "/" + I["mwMdea"], None),
    ("amineM3H", "Amine circulation", "m³/h", "=D10/MAX(" + I["acidPickup"] + "*D11,1E-9)", "amineM3H"),
    ("amineKgS", "Amine mass flow", "kg/s", "=D12*" + I["amineDensity"] + "/3600", None),
    ("cpAmine", "Amine CP", "kW/K", "=D13*" + I["amineCp"], "cpAmine"),
    ("reboilerKw", "Amine reboiler duty", "kW", "=D12*" + I["steamRatio"] + "*1000*" + I["steamLatent"] + "/3600", "reboilerKw"),
    ("condenserKw", "Regenerator condenser duty", "kW", "=D15*" + I["condenserFraction"], "condenserKw"),
    ("waterKgS", "Water removed", "kg/s", "=D7*" + I["waterRemoved"] + "*" + I["lb"] + "/86400", None),
    ("tegKgS", "TEG circulation", "kg/s", "=D17*" + I["tegRatio"] + "*" + I["galL"] + "/" + I["lb"] + "*" + I["tegDensity"], "tegKgS"),
    ("cpTeg", "TEG CP", "kW/K", "=D18*" + I["tegCp"], None),
    ("tegReboilerKw", "TEG reboiler duty", "kW", "=D19*(" + I["tegReboilerT"] + "-" + I["tegFeedT"] + ")+D17*" + I["waterLatent"] + "*(1+" + I["tegReflux"] + ")", "tegReboilerKw"),
    ("compKw", "Compression power", "kW", "=D7*" + I["compression"], "compKw"),
    ("exhaustKgS", "Turbine exhaust", "kg/s", "=D21/1000*" + I["exhaustKgPerSPerMw"], "exhaustKgS"),
    ("cpExh", "Exhaust CP", "kW/K", "=D22*" + I["exhaustCp"], None),
]
for i, (k_, lab, unit, f_, appk) in enumerate(DER):
    rr = 7 + i
    st.put(rr, 2, lab, "label")
    st.put(rr, 3, unit, "note")
    st.put(rr, 4, f_, "link" if k_ == "cap" else "calc", "n3" if "ater" in lab else {"kW": "n0", "MMscf/d": "n0", "kmol/h": "n0", "m³/h": "n1", "kW/K": "n1"}.get(unit, "n2"))
    Q[k_] = st.ref(rr, 4)
SR0 = 28
st.section(SR0 - 2, "Streams", 2, 25, note="Shifted temperatures use ΔTmin/2 plus any extra approach")
st.heads(SR0 - 1, 2, ["ID", "Type", "Supply, °C", "Target, °C", "CP, kW/K", "h, kW/m²K", "Extra ΔT, °C", "Exhaust", "Present", "Duty, kW",
                      "Shift, °C", "Shifted hi, °C", "Shifted lo, °C", "In process table", "In full table", "Warmest, °C", "Coolest, °C", "R_f, m²K/kW", "Pressure, kPag", "Name", "Service", "Boils or condenses", "At one temperature", "Design, kPag"], height=36)
SDEF = {
    "H1": ("hot", I["compDischargeT"], I["gasCoolT"], Q["cpGas"]),
    "H2": ("hot", I["compDischargeT"] + "+5", I["gasCoolT"], Q["cpGas"]),
    "H3": ("hot", I["leanAmineT"], I["absorberLeanT"], Q["cpAmine"]),
    "H4": ("hot", I["h4In"], I["h4Out"], Q["condenserKw"] + "/(" + I["h4In"] + "-" + I["h4Out"] + ")"),
    "H5": ("hot", I["tegReboilerT"], I["tegLeanOut"], Q["cpTeg"]),
    "H6": ("hot", I["exhaustT"], A("stackT"), Q["cpExh"]),
    "C1": ("cold", I["richAmineT"], I["richToStripperT"], Q["cpAmine"] + "*1.02"),
    "C2": ("cold", I["c2In"], I["c2Out"], Q["reboilerKw"] + "/(" + I["c2Out"] + "-" + I["c2In"] + ")"),
    "C3": ("cold", I["c3In"], I["tegFeedT"], Q["cpTeg"] + "*1.02"),
    "C4": ("cold", I["tegFeedT"], I["tegReboilerT"], Q["tegReboilerKw"] + "/MAX(" + I["tegReboilerT"] + "-" + I["tegFeedT"] + ",1)"),
    "C5": ("cold", I["winterInletT"], I["inletHeatToT"], Q["cpGas"] + "*" + A("inletHeater")),
}
FOUL_RANGE_NAMES = {k_: i for i, k_ in enumerate(FOUL_KEYS)}
for i, s in enumerate(STREAMS):
    rr = SR0 + i
    typ, ts, tt, cp = SDEF[s]
    st.put(rr, 2, s, "label", bold=True)
    st.put(rr, 3, typ, "calc")
    st.put(rr, 4, "=" + ts, "link", "t")
    st.put(rr, 5, "=" + tt, "link", "t")
    st.put(rr, 6, "=" + cp, "calc", "n3")
    st.put(rr, 7, "=" + I["h_" + s], "link", "n2")
    st.put(rr, 8, "=" + I["exhaustExtraDt"] if s == "H6" else 0, "link" if s == "H6" else "calc", "n0")
    st.put(rr, 9, 1 if s == "H6" else 0, "calc", "flag")
    st.put(rr, 10, f"=IF(AND(F{rr}>0.000001,D{rr}<>E{rr}),1,0)", "calc", "flag")
    st.put(rr, 11, f"=F{rr}*ABS(D{rr}-E{rr})", "calc", "n0")
    st.put(rr, 12, f"={A('dTmin')}/2+H{rr}", "calc", "n1")
    if typ == "hot":
        st.put(rr, 13, f"=D{rr}-L{rr}", "calc", "n1")
        st.put(rr, 14, f"=E{rr}-L{rr}", "calc", "n1")
    else:
        st.put(rr, 13, f"=E{rr}+L{rr}", "calc", "n1")
        st.put(rr, 14, f"=D{rr}+L{rr}", "calc", "n1")
    st.put(rr, 15, f"=IF(AND(J{rr}=1,I{rr}=0),1,0)", "calc", "flag")
    st.put(rr, 16, f"=J{rr}", "calc", "flag")
    st.put(rr, 17, f"=MAX(D{rr},E{rr})", "calc", "n1")
    st.put(rr, 18, f"=MIN(D{rr},E{rr})", "calc", "n1")
    st.put(rr, 19, "=" + I["foul_" + SERV[s]], "link", "n3")
    st.put(rr, 20, "=" + I["p_" + s], "link", "n0")
    st.put(rr, 21, D["names"].get(s) or {"C5": "Inlet gas heater (winter hydrate control)"}.get(s, s), "label", indent=1)
    st.put(rr, 22, SERV[s], "const")
    st.put(rr, 23, 1 if s in ("C2", "C4", "H4") else 0, "const", "flag")
    st.put(rr, 24, 1 if s == "C2" else 0, "const", "flag")
    st.put(rr, 25, f'=T{rr}*IF(V{rr}="gas",1+{I["gasMargin"]},1)', "calc", "n0")
SR1 = SR0 + len(STREAMS) - 1
SC = {k_: st.rng(SR0, c, SR1, c) for k_, c in [("id", 2), ("type", 3), ("ts", 4), ("tt", 5), ("cp", 6), ("h", 7), ("soft", 9), ("present", 10), ("duty", 11),
                                                 ("hi", 13), ("lo", 14), ("inP", 15), ("inF", 16), ("rf", 19), ("p", 20), ("name", 21), ("warm", 17), ("cool", 18), ("svc", 22), ("ph", 23), ("iso", 24), ("pd", 25)]}


def srow(s):
    return SR0 + STREAMS.index(s)


st.put(SR1 + 3, 2, "Total hot duty, kW", "label")
st.put(SR1 + 3, 6, f'=SUMIFS(K{SR0}:K{SR1},C{SR0}:C{SR1},"hot",J{SR0}:J{SR1},1)', "calc", "n0")
st.put(SR1 + 4, 2, "Total cold duty, kW", "label")
st.put(SR1 + 4, 6, f'=SUMIFS(K{SR0}:K{SR1},C{SR0}:C{SR1},"cold",J{SR0}:J{SR1},1)', "calc", "n0")
COLD_TOTAL = st.ref(SR1 + 4, 6)
st.footnotes(SR1 + 6, ["The amine reboiler (C2) boils at its outlet temperature. The glycol reboiler (C4) warms up as water leaves.",
                       "Shift = ΔTmin/2, plus the extra approach for the exhaust. Hot streams shift down, cold streams shift up."],
             "Plant basis, film coefficients, fouling, pressures and the design margin from Assumptions; size, acid gas, inlet heater, stack limit and ΔTmin from Inputs.", c2=25)
st.ws.freeze_panes = "C7"

# ====================================================================================== Targets
tt = S["Pinch Targets"]
for c, w in zip("BCDEFGHIJKLMNOPQRSTU", [10, 11, 11, 11, 11, 11, 13, 13, 10, 10, 10, 11, 11, 11, 11, 11, 13, 13, 10, 10]):
    tt.ws.column_dimensions[c].width = w
tt.title("Pinch Targets: Problem Table Algorithm", None, 21, units="kW, °C")
TG = {}
NB = 2 * len(STREAMS)
for side, (c0, incl, label, appq) in enumerate([(2, "inP", "Process streams (S1)", "S1"), (12, "inF", "All streams incl. exhaust (S2)", "S2")]):
    tt.section(5, label, c0, c0 + 8)
    tt.put(6, c0, "Shifted boundaries (every stream end)", "note")
    tt.heads(7, c0, ["Stream end", "Shifted T"])
    for i in range(NB):
        s = STREAMS[i // 2]
        rr = 8 + i
        col = "M" if i % 2 == 0 else "N"
        inc = "O" if incl == "inP" else "P"
        tt.put(rr, c0, f"{s} {'hi' if i % 2 == 0 else 'lo'}", "label")
        tt.put(rr, c0 + 1, f"=IF('Stream Table'!${inc}${srow(s)}=1,'Stream Table'!${col}${srow(s)},\"\")", "link", "n2")
    LST = f"${CL(c0 + 1)}$8:${CL(c0 + 1)}${7 + NB}"
    # distinct descending
    tt.put(6, c0 + 3, "Distinct, descending", "note")
    tt.heads(7, c0 + 3, ["k", "T_k"])
    for k in range(NB):
        rr = 8 + k
        tt.put(rr, c0 + 3, k + 1, "calc", "int")
        if k == 0:
            tt.put(rr, c0 + 4, f"=MAX({LST})", "calc", "n2")
        else:
            p = f"{CL(c0 + 4)}{rr - 1}"
            tt.put(rr, c0 + 4, f'=IF({p}="","",IF(COUNTIF({LST},"<"&({p}-{TOL}))=0,"",_xlfn.MAXIFS({LST},{LST},"<"&({p}-{TOL}))))', "calc", "n2")
    # intervals
    R0 = 8 + NB + 2
    tt.heads(R0 - 1, c0, ["Interval", "Hi, °C", "Lo, °C", "ΣCP hot", "ΣCP cold", "Surplus, kW", "Cascade, kW", "Feasible, kW", "Pinch"], height=24)
    BK = f"${CL(c0 + 4)}$8:${CL(c0 + 4)}${7 + NB}"
    for k in range(NB - 1):
        rr = R0 + k
        hi, lo = f"{CL(c0 + 4)}{8 + k}", f"{CL(c0 + 4)}{9 + k}"
        tt.put(rr, c0, k + 1, "calc", "int")
        tt.put(rr, c0 + 1, f'=IF(AND(ISNUMBER({hi}),ISNUMBER({lo})),{hi},"")', "calc", "n2")
        tt.put(rr, c0 + 2, f'=IF(AND(ISNUMBER({hi}),ISNUMBER({lo})),{lo},"")', "calc", "n2")
        H_, L_ = f"{CL(c0 + 1)}{rr}", f"{CL(c0 + 2)}{rr}"
        for j, typ in enumerate(["hot", "cold"]):
            tt.put(rr, c0 + 3 + j, f'=IF({H_}="","",SUMPRODUCT(({SC["type"]}="{typ}")*({SC[incl]}=1)*({SC["hi"]}>={H_}-{TOL})*({SC["lo"]}<={L_}+{TOL})*{SC["cp"]}))', "calc", "n2")
        tt.put(rr, c0 + 5, f'=IF({H_}="","",({CL(c0 + 3)}{rr}-{CL(c0 + 4)}{rr})*({H_}-{L_}))', "calc", "n0")
        prev = "0" if k == 0 else f"{CL(c0 + 6)}{rr - 1}"
        tt.put(rr, c0 + 6, f'=IF({H_}="","",{prev}+{CL(c0 + 5)}{rr})' if k else f'=IF({H_}="","",{CL(c0 + 5)}{rr})', "calc", "n0")
    R1 = R0 + NB - 2
    CAS = f"${CL(c0 + 6)}${R0}:${CL(c0 + 6)}${R1}"
    S_ = R1 + 2
    tt.put(S_, c0, "Intervals", "label")
    tt.put(S_, c0 + 3, f"=COUNT(${CL(c0 + 2)}${R0}:${CL(c0 + 2)}${R1})", "calc", "int")
    tt.put(S_ + 1, c0, "Fired heat target, Q_H,min (kW)", "label", bold=True)
    tt.put(S_ + 1, c0 + 3, f"=MAX(0,-MIN(0,MIN({CAS})))", "calc", "n0", bold=True)
    QH = f"${CL(c0 + 3)}${S_ + 1}"
    for k in range(NB - 1):
        rr = R0 + k
        tt.put(rr, c0 + 7, f'=IF({CL(c0 + 6)}{rr}="","",{QH}+{CL(c0 + 6)}{rr})', "calc", "n0")
        tt.put(rr, c0 + 8, f'=IF({CL(c0 + 7)}{rr}="","",IF(AND({CL(c0)}{rr}<${CL(c0 + 3)}${S_},ABS({CL(c0 + 7)}{rr})<=${CL(c0 + 3)}${S_ + 4}),1,0))', "calc", "flag")
    FEAS = f"${CL(c0 + 7)}${R0}:${CL(c0 + 7)}${R1}"
    tt.put(S_ + 2, c0, "Cooling target, Q_C,min (kW)", "label", bold=True)
    tt.put(S_ + 2, c0 + 3, f"={QH}+SUM(${CL(c0 + 5)}${R0}:${CL(c0 + 5)}${R1})", "calc", "n0", bold=True)
    tt.put(S_ + 3, c0, "Pinch interval (first zero)", "label")
    tt.put(S_ + 3, c0 + 3, f'=IFERROR(MATCH(1,${CL(c0 + 8)}${R0}:${CL(c0 + 8)}${R1},0),"none")', "calc", "int")
    tt.put(S_ + 4, c0, "Zero tolerance (kW)", "label")
    tt.put(S_ + 4, c0 + 3, f"=0.0000001*MAX(1,SUMPRODUCT({SC[incl]}*{SC['duty']}))", "calc", "sci")
    tt.put(S_ + 5, c0, "Pinch, shifted (°C)", "label")
    tt.put(S_ + 5, c0 + 3, f'=IF(ISNUMBER(${CL(c0 + 3)}${S_ + 3}),INDEX(${CL(c0 + 2)}${R0}:${CL(c0 + 2)}${R1},${CL(c0 + 3)}${S_ + 3}),"none")', "calc", "n1")
    tt.put(S_ + 6, c0, "Pinch, hot side (°C)", "label", bold=True)
    tt.put(S_ + 6, c0 + 3, f'=IF(ISNUMBER(${CL(c0 + 3)}${S_ + 5}),${CL(c0 + 3)}${S_ + 5}+{A("dTmin")}/2,"none")', "calc", "n1", bold=True)
    tt.put(S_ + 7, c0, "Pinch, cold side (°C)", "label", bold=True)
    tt.put(S_ + 7, c0 + 3, f'=IF(ISNUMBER(${CL(c0 + 3)}${S_ + 5}),${CL(c0 + 3)}${S_ + 5}-{A("dTmin")}/2,"none")', "calc", "n1", bold=True)
    TG[appq] = {"qh": tt.ref(S_ + 1, c0 + 3), "qc": tt.ref(S_ + 2, c0 + 3), "pinchHot": tt.ref(S_ + 6, c0 + 3), "pinchCold": tt.ref(S_ + 7, c0 + 3),
                "intervals": (R0, R1, c0), "temps": (8, 7 + NB, c0 + 4)}
# composite curves, process streams: heat below each boundary temperature
CC0 = S_ + 10
tt.section(CC0 - 1, "Composite Curves, Process Streams (°C)", 2, 10)
tt.heads(CC0, 2, ["Boundary", "Shifted, °C", "Hot heat, kW", "Hot T, °C", "Cold heat, kW", "Cold T, °C"])
_r0, _r1, _c = TG["S1"]["temps"]
below = lambda typ, T_: f'SUMPRODUCT(({SC["type"]}="{typ}")*({SC["inP"]}=1)*{SC["cp"]}*(({T_}>={SC["hi"]})*({SC["hi"]}-{SC["lo"]})+({T_}<{SC["hi"]})*({T_}>{SC["lo"]})*({T_}-{SC["lo"]})))'
for k in range(NB):
    rr = CC0 + 1 + k
    src = f"{CL(_c)}{_r0 + k}"
    tt.put(rr, 2, k + 1, "calc", "int")
    tt.put(rr, 3, f'=IF({src}="",C{rr - 1},{src})' if k else f"={src}", "calc", "n2")
    tt.put(rr, 4, "=" + below("hot", f"$C{rr}"), "calc", "n0")
    tt.put(rr, 5, f"=C{rr}+{A('dTmin')}/2", "calc", "n1")
    tt.put(rr, 6, f"={TG['S1']['qc']}+" + below("cold", f"$C{rr}"), "calc", "n0")
    tt.put(rr, 7, f"=C{rr}-{A('dTmin')}/2", "calc", "n1")
COMPO = (CC0 + 1, CC0 + NB)
tt.put(CC0 + NB + 1, 2, "The cold curve starts at the cooling target. The curves are closest at the pinch.", "note")
# fired-heat target for a range of ΔTmin: the largest shortfall above any stream end
DT0 = CC0
DTL = [4, 6, 8, 10, 12, 15, 20, 25, 30, 35, 40]
tt.section(DT0 - 1, "Targets against ΔTmin, process streams", 12, 20)
tt.heads(DT0, 12, ["ΔTmin, °C", "Fired heat, kW", "Cooling, kW"])
HLP = CC0 + NB + 5
tt.section(HLP - 2, "Working: heat shortfall above each stream end by ΔTmin (kW)", 2, 20)
tt.heads(HLP - 1, 2, ["Stream end"] + [""] * len(DTL))
for j, d_ in enumerate(DTL):
    tt.put(HLP - 1, 3 + j, f"=L{DT0 + 1 + j}", "calc", "n0", bold=True)
for i in range(NB):
    s_ = STREAMS[i // 2]
    rr = HLP + i
    tt.put(rr, 2, f"{s_} {'in' if i % 2 == 0 else 'out'}", "label")
    end = f"'Stream Table'!${'D' if i % 2 == 0 else 'E'}${srow(s_)}"
    for j in range(len(DTL)):
        hd = f"{CL(3 + j)}${HLP - 1}/2"
        T_ = f"({end}{'-' if s_[0] == 'H' else '+'}{hd})"
        above = lambda typ, sg: f'SUMPRODUCT(({SC["type"]}="{typ}")*({SC["inP"]}=1)*{SC["cp"]}*((({SC["warm"]}{sg}{hd})>{T_})*(({SC["warm"]}{sg}{hd})-IF(1,{T_})-(({SC["cool"]}{sg}{hd})>{T_})*(({SC["cool"]}{sg}{hd})-{T_}))))'
        tt.put(rr, 3 + j, f"=IF('Stream Table'!$O${srow(s_)}=1,{above('cold', '+')}-{above('hot', '-')},0)".replace(f"IF(1,{T_})", T_), "calc", "n0")
for j, d_ in enumerate(DTL):
    rr = DT0 + 1 + j
    L_ = CL(3 + j)
    tt.put(rr, 12, d_, "input", "n0")
    tt.put(rr, 13, f"=MAX(0,MAX({L_}{HLP}:{L_}{HLP + NB - 1}))", "calc", "n0")
    tt.put(rr, 14, f"=M{rr}+SUMPRODUCT(({SC['type']}=\"hot\")*{SC['inP']}*{SC['duty']})-SUMPRODUCT(({SC['type']}=\"cold\")*{SC['inP']}*{SC['duty']})", "calc", "n0")
DTSW = (DT0 + 1, DT0 + len(DTL))
tt.ws.row_dimensions.group(HLP, HLP + NB - 1, outline_level=1, hidden=False)
tt.ws.freeze_panes = "B8"

# ====================================================================================== Matches
# Stream pairs chosen from the interval table, and the most heat each can exchange. Duties are worked out in list order.
ma = S["Stream Matches"]
MAH = ["Exchanger", "Hot stream", "Cold stream", "Through hot oil", "Duty cap, kW", "CP hot, kW/K", "CP cold, kW/K", "Hot in, °C", "Cold in, °C", "Boils at one T", "ΔT needed, °C",
       "Hot stream has, kW", "Cold stream needs, kW", "Hot-end limit, kW", "Cold-end limit, kW", "Exhaust limit, kW", "Most possible, kW", "Exists today", "Duty, kW", "Hot out, °C", "Cold out, °C", "What sets the duty", "Hot stream name", "Cold stream name", "Why this pair"]
for c, w in zip(range(2, 2 + len(MAH)), [11, 10, 10, 11, 11, 11, 11, 10, 10, 9, 10, 12, 12, 12, 12, 12, 12, 9, 12, 10, 10, 34, 40, 40, 94]):
    ma.ws.column_dimensions[CL(c)].width = w
ma.title("Stream Matches", None, 1 + len(MAH), units="kW and °C", badge_col=2 + MAH.index("Cold out, °C"))
ma.section(5, "Rules", 2, 9)
for i, (k_, lab_, v_, u_, fm_, nt_) in enumerate([("minDuty", "Smallest duty worth a new exchanger", K["MIN_DUTY"], "kW", "n0", "Smaller matches do not justify an exchanger"),
                                                   ("baseDt", "Approach in today's exchangers", 10, "°C", "n0", "Used for today's plant only")]):
    ma.put(6 + i, 2, lab_, "label")
    ma.put(6 + i, 6, v_, "input", fm_)
    ma.put(6 + i, 7, u_, "note")
    ma.put(6 + i, 8, nt_, "note")
    I[k_] = ma.ref(6 + i, 6)
_ml = lambda L: [(p_[0], p_[1], "Yes" if len(p_) > 2 and p_[2] else "No", p_[3] if len(p_) > 3 else "Already in the plant") for p_ in L]
MLIST = {"A": _ml(K["BASE_MATCHES"]), **{o: _ml(K["MATCHES"][o]) + [(None, None, "No", None)] * (6 - len(K["MATCHES"][o])) for o in ("S1", "S2")}}
MT = {}
mrow = 10
BIG = "1000000000"
for opt, ttl in [("A", "Today's plant"), ("S1", "S1, process heat recovery"), ("S2", "S2, exhaust heat with a hot-oil loop")]:
    ma.section(mrow, ttl, 2, 1 + len(MAH))
    ma.heads(mrow + 1, 2, MAH, height=36)
    d0 = mrow + 2
    n_ = len(MLIST[opt])
    d1 = d0 + n_ - 1
    for i, (h_, c_, oil_, why_) in enumerate(MLIST[opt]):
        rr = d0 + i
        P = lambda c: f"${c}{rr}"
        on = f'$C{rr}=""'
        lk = lambda key, col: f"INDEX({SC[key]},MATCH(${col}{rr},{SC['id']},0))"
        w_ = lambda e, z='""': f"=IF(OR({on},$D{rr}=\"\"),{z},{e})"
        above = lambda col: f"SUMIFS($T${d0 - 1}:$T{rr - 1},${col}${d0 - 1}:${col}{rr - 1},${col}{rr})"
        ma.put(rr, 2, f'=IF(N(T{rr})>=1,"{"X" if opt == "A" else "E"}-"&TEXT(COUNTIF($T${d0}:$T{rr},">=1"),"00"),"")', "calc", bold=True)
        ma.put(rr, 3, h_, "input", align="center")
        ma.put(rr, 4, c_, "input", align="center")
        ma.put(rr, 5, oil_, "input", align="center")
        ma.put(rr, 6, None, "input", "n0")
        ma.put(rr, 7, w_(lk("cp", "C")), "calc", "n2")
        ma.put(rr, 8, w_(lk("cp", "D")), "calc", "n2")
        ma.put(rr, 9, w_(f"{lk('ts', 'C')}-IF(G{rr}>0,{above('C')}/G{rr},0)"), "calc", "n1")
        ma.put(rr, 11, w_(lk("iso", "D")), "calc", "flag")
        ma.put(rr, 10, w_(f"IF(K{rr}=1,{lk('tt', 'D')},{lk('ts', 'D')}+IF(H{rr}>0,{above('D')}/H{rr},0))"), "calc", "n1")
        ma.put(rr, 12, w_(I["baseDt"] if opt == "A" else f"{A('dTmin')}+IF({lk('soft', 'C')}=1,{I['whruDt']},0)"), "calc", "n1")
        ma.put(rr, 13, w_(f"MAX(0,G{rr}*(I{rr}-{lk('tt', 'C')}))", "0"), "calc", "n0")
        ma.put(rr, 14, w_(f"MAX(0,{lk('duty', 'D')}*{lk('present', 'D')}-{above('D')})", "0"), "calc", "n0")
        ma.put(rr, 15, w_(f"IF(E{rr}=\"Yes\",IF({A('oilSupply')}-{A('dTmin')}>={lk('tt', 'D')},{BIG},H{rr}*MAX(0,{A('oilSupply')}-{A('dTmin')}-J{rr})),IF(K{rr}=1,IF(I{rr}-J{rr}>=L{rr},{BIG},0),H{rr}*MAX(0,I{rr}-L{rr}-J{rr})))", "0"), "calc", '[>=1000000000]"none"_);#,##0_);"–"_)')
        ma.put(rr, 16, w_(f"IF(E{rr}=\"Yes\",{BIG},G{rr}*MAX(0,I{rr}-J{rr}-L{rr}))", "0"), "calc", '[>=1000000000]"none"_);#,##0_);"–"_)')
        ma.put(rr, 17, w_(f"IF(E{rr}=\"Yes\",G{rr}*MAX(0,I{rr}-(CEILING(J{rr}+{A('dTmin')}+{I['retMargin']},5)+L{rr})),{BIG})", "0"), "calc", '[>=1000000000]"none"_);#,##0_);"–"_)')
        ma.put(rr, 18, w_(f"MAX(0,MIN(M{rr}:Q{rr},IF(ISNUMBER(F{rr}),F{rr},{BIG})))", "0"), "calc", "n0")
        ma.put(rr, 19, w_("1" if opt == "A" else f"IF(COUNTIFS($C${MT['A']['d0']}:$C${MT['A']['d1']},C{rr},$D${MT['A']['d0']}:$D${MT['A']['d1']},D{rr})>0,1,0)"), "calc", "flag")
        ma.put(rr, 20, w_(f"IF(AND(R{rr}<{I['minDuty']},S{rr}=0),0,IF(R{rr}<1,0,R{rr}))", "0"), "calc", "n0", bold=True)
        ma.put(rr, 21, w_(f"I{rr}-IF(G{rr}>0,T{rr}/G{rr},0)"), "calc", "n1")
        ma.put(rr, 22, w_(f"IF(K{rr}=1,J{rr},J{rr}+IF(H{rr}>0,T{rr}/H{rr},0))"), "calc", "n1")
        ma.put(rr, 23, w_(f'IF(T{rr}=0,IF(R{rr}>=1,"Under the smallest duty, not built","No heat to exchange"),IF(T{rr}>=N{rr}-0.01,"Cold stream finished",IF(T{rr}>=M{rr}-0.01,"Hot stream used up",IF(T{rr}>=O{rr}-0.01,"Approach at the hot end",IF(T{rr}>=P{rr}-0.01,"Approach at the cold end",IF(T{rr}>=Q{rr}-0.01,"Exhaust limit","Duty cap"))))))'), "calc", indent=1)
        ma.put(rr, 24, w_(lk("name", "C")), "calc", indent=1)
        ma.put(rr, 25, w_(lk("name", "D")), "calc", indent=1)
        ma.put(rr, 26, why_, "note", indent=1)
        for cc in range(2, 2 + len(MAH)):
            ma.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
        for cc in (20,):
            ma.ws.cell(row=rr, column=cc).fill = fill("D9E1F2")
    ma.dv_list([f"C{d0 + i}" for i in range(n_)], "H1,H2,H3,H4,H5,H6" if opt == "S2" else "H1,H2,H3,H4,H5")
    ma.dv_list([f"D{d0 + i}" for i in range(n_)], "C1,C2,C3,C4,C5")
    ma.dv_list([f"E{d0 + i}" for i in range(n_)], "Yes,No")
    ma.put(d1 + 1, 2, "Total", "label", bold=True)
    ma.put(d1 + 1, 20, f"=SUM(T{d0}:T{d1})", "calc", "n0", bold=True)
    ma.total_line(d1 + 1, 2, 1 + len(MAH), final=True)
    MT[opt] = {"d0": d0, "d1": d1, "n": n_, "total": ma.ref(d1 + 1, 20), "col": lambda L_, d0=d0, d1=d1: f"'Stream Matches'!${L_}${d0}:${L_}${d1}"}
    mrow = d1 + 4
ma.footnotes(mrow, ["Duties are filled from the top of each list down, so order matters: list first the match that needs the hottest part of a hot stream.",
                    "The hot-end and cold-end limits keep the approach at both ends. A stream that boils at one temperature has no hot-end limit.",
                    "Pairs were chosen with Heat by Interval: heat can pass only to the same interval or a cooler one.",
                    "H6 to C4 is below the smallest duty at 100 MMscf/d. It switches on in larger plants."],
             "Pairing after Linnhoff and Hindmarsh (1983); temperatures and heat-capacity flows from Stream Table.", c2=1 + len(MAH))
ma.ws.freeze_panes = "F5"
BASEQ = lambda key, sid: f"SUMIFS({MT['A']['col']('T')},{MT['A']['col']('C' if key == 'hot' else 'D')},\"{sid}\")"

# ====================================================================================== Network
nw = S["Exchanger Network"]
NCOLS = ["ID", "Type", "Hot", "Cold", "Duty, kW", "Hot in", "Hot out", "Cold in", "Cold out", "Area clean, m²", "Boils at one T", "Exists today", "Loop",
         "h hot", "h cold", "U clean", "U clean, W/m²K", "R_f hot", "R_f cold", "U design", "ΔT hot end", "ΔT cold end", "Approach needed", "Approach met",
         "LMTD, °C", "F", "F ≥ min", "Area required, m²", "Area at rated U, m²", "Area needed, m²", "Shells", "Shell ID, in", "Tubes per shell", "Area installed, m²",
         "Installed ≥ required", "Pair", "Existing area, m²", "Credit used, m²", "Status", "Added area, m²", "Costed area, m²", "Costed shells", "F_BM", "Installed cost, $", "New unit"]
NW = [9, 10, 6, 6, 11, 9, 9, 9, 13, 11, 9, 9, 6, 7, 7, 8, 9, 8, 8, 8, 9, 9, 10, 9, 9, 8, 7, 11, 11, 11, 8, 9, 9, 11, 10, 8, 11, 11, 20, 10, 11, 8, 8, 13, 7]
for i, w in enumerate(NW):
    nw.ws.column_dimensions[CL(2 + i)].width = w
nw.title("Exchanger Networks", None, 1 + len(NCOLS), units="kW, °C, m², CAD $", badge_col=2 + NCOLS.index("Installed cost, $"))
NET = {}
NMX = 6
NBLK = NMX + 5 + 5
NC = {h: CL(2 + i) for i, h in enumerate(NCOLS)}
ATUBE = f"PI()*{I['tubeOd']}*{I['tubeL']}"
HEATN = {opt: 6 + b * (NBLK + 21) + 1 for b, opt in enumerate(["S1", "S2"])}
# Exchanger Sizing results live in one row per exchanger: columns fixed here so Network, Hot Oil Loop and the data sheets can point at them
SELKEYS = [("S1", i) for i in range(NMX)] + [("S2", i) for i in range(NMX)] + [("A", i) for i in range(len(MLIST["A"]))]
SELROW = {k_: 8 + i for i, k_ in enumerate(SELKEYS)}
SELC = {}
for i, k_ in enumerate(["key", "hot", "cold", "oil", "coil", "q", "thi", "tho", "tci", "tco", "iso", "hh", "hc", "rf", "svh", "svc", "phh", "phc", "mh", "mc", "ph", "pc", "ht", "d1", "d2", "lm", "ud", "af", "R", "P"]
                       + [f"F{n}" for n in range(1, 8)] + ["n0", "hpd", "lpd", "fp", "fbm", "svT", "svS", "pT", "pS", "mT", "mS", "hdT", "hdS", "rhoT", "muT", "kT", "prT", "rhoS", "muS", "kS", "prS", "dpT", "vT", "dpS", "wall",
                          "best", "ns", "np", "sid", "nt", "bs", "F", "areq", "ar", "ainst", "cost", "ok"]):
    SELC[k_] = CL(2 + i)
sel = lambda key, col: f"'Exchanger Sizing'!${SELC[col]}${SELROW[key]}"
for b, opt in enumerate(["S1", "S2"]):
    d0 = HEATN[opt]
    r0 = d0 - 1
    nw.section(r0 - 1, f"{opt}: {'process heat recovery' if opt == 'S1' else 'exhaust heat with hot-oil loop, plus compressor heat'}", 2, 1 + len(NCOLS))
    nw.heads(r0, 2, NCOLS, height=36)
    md0 = MT[opt]["d0"]
    M_ = lambda L_, i: f"'Stream Matches'!${L_}${md0 + i}"
    for i in range(NMX):
        rr = d0 + i
        put = lambda h, f_, fmt, role="calc": nw.put(rr, 2 + NCOLS.index(h), f_, role, fmt)
        act = f"{M_('T', i)}>=1"
        rec = f'$C{rr}="recovery"'
        dz = f'AND($C{rr}="recovery",$N{rr}=0)'
        put("ID", f"={M_('B', i)}", None)
        put("Type", f'=IF({act},"recovery","")', None)
        put("Hot", f'=IF({act},{M_("C", i)},"")', None)
        put("Cold", f'=IF({act},{M_("D", i)},"")', None)
        put("Duty, kW", f"=IF({act},{M_('T', i)},0)", "n0")
        for h_, L_ in [("Hot in", "I"), ("Hot out", "U"), ("Cold in", "J"), ("Cold out", "V")]:
            put(h_, f'=IF({act},{M_(L_, i)},"")', "n1")
        put("Boils at one T", f'=IF({act},{M_("K", i)},0)', "flag")
        put("Exists today", f'=IF({act},{M_("S", i)},0)', "flag")
        put("Loop", f'=IF({act},IF({M_("E", i)}="Yes",1,0),0)', "flag")
        c = NC
        X = lambda h: f"{c[h]}{rr}"
        sl = lambda col: sel((opt, i), col)
        put("h hot", f'=IF({rec},INDEX({SC["h"]},MATCH($D{rr},{SC["id"]},0)),"")', "n2")
        put("h cold", f'=IF({rec},INDEX({SC["h"]},MATCH($E{rr},{SC["id"]},0)),"")', "n2")
        put("U clean", f'=IF({rec},1/(1/O{rr}+1/P{rr}),"")', "n4")
        put("U clean, W/m²K", f'=IF({rec},Q{rr}*1000,"")', "n0")
        put("R_f hot", f'=IF({rec},INDEX({SC["rf"]},MATCH($D{rr},{SC["id"]},0)),"")', "n3")
        put("R_f cold", f'=IF({rec},INDEX({SC["rf"]},MATCH($E{rr},{SC["id"]},0)),"")', "n3")
        put("U design", f'=IF({rec},1/(1/Q{rr}+Sw_Fouling*(S{rr}+T{rr})),"")', "n4")
        put("ΔT hot end", f'=IF({rec},G{rr}-J{rr},"")', "n1")
        put("ΔT cold end", f'=IF({rec},H{rr}-I{rr},"")', "n1")
        put("Approach needed", f'=IF({rec},{M_("L", i)},"")', "n1")
        put("Approach met", f'=IF({rec},IF(MIN({X("ΔT hot end")},{X("ΔT cold end")})>={X("Approach needed")}-0.05,1,0),"")', "flag")
        V_, W_ = X("ΔT hot end"), X("ΔT cold end")
        put("LMTD, °C", f'=IF({rec},IF(ABS({V_}-{W_})<0.000001,{V_},({V_}-{W_})/LN({V_}/{W_})),"")', "n2")
        put("F", f'=IF({dz},{sl("F")},"")', "n4", "link")
        put("Area clean, m²", f'=IF({dz},F{rr}/(Q{rr}*{X("F")}*{X("LMTD, °C")}),"")', "n1")
        put("F ≥ min", f'=IF({dz},IF(OR(L{rr}=1,{X("F")}>={I["fMin"]}-0.0005),1,0),"")', "flag")
        put("Area required, m²", f'=IF({dz},F{rr}/(U{rr}*{X("F")}*{X("LMTD, °C")}),"")', "n1")
        put("Area at rated U, m²", f'=IF({dz},N({sl("ar")}),"")', "n1", "link")
        put("Area needed, m²", f'=IF({dz},MAX({X("Area required, m²")},{X("Area at rated U, m²")}),"")', "n1")
        put("Shells", f'=IF({dz},{sl("ns")}*{sl("np")},"")', "int")
        put("Shell ID, in", f'=IF({dz},{sl("sid")},"")', "n2", "link")
        put("Tubes per shell", f'=IF({dz},{sl("nt")},"")', "int", "link")
        put("Area installed, m²", f'=IF({dz},{X("Shells")}*{X("Tubes per shell")}*{ATUBE},"")', "n1")
        AN, AI = X("Area needed, m²"), X("Area installed, m²")
        put("Installed ≥ required", f'=IF({dz},IF({AI}>={AN}-0.05,1,0),"")', "flag")
        put("Pair", f'=IF({rec},D{rr}&"|"&E{rr},"")', None)
        put("Existing area, m²", f"=IF({dz},SUMIFS('Exchanger Sizing'!${SELC['ainst']}${SELROW[('A', 0)]}:${SELC['ainst']}${SELROW[('A', 1)]},'Exchanger Sizing'!${SELC['hot']}${SELROW[('A', 0)]}:${SELC['hot']}${SELROW[('A', 1)]},D{rr},'Exchanger Sizing'!${SELC['cold']}${SELROW[('A', 0)]}:${SELC['cold']}${SELROW[('A', 1)]},E{rr}),0)", "n1")
        PR, EX, CR = c["Pair"], c["Existing area, m²"], c["Credit used, m²"]
        put("Credit used, m²", f'=IF(AND({dz},{EX}{rr}>0),MAX(0,MIN({AN},{EX}{rr}-SUMIFS({CR}${r0}:{CR}{rr - 1},{PR}${r0}:{PR}{rr - 1},{PR}{rr}))),0)', "n1")
        put("Status", f'=IF({rec},IF(N{rr}=1,"New (hot-oil loop)",IF({EX}{rr}>0,IF({AN}-{CR}{rr}>MAX(1,0.05*{AN}),"Existing, enlarged","Existing"),"New")),"")', None)
        ST = X("Status")
        add = f"({AN}-{CR}{rr})"
        nadd = f"ROUNDUP({add}/(MAX({KT})*{ATUBE}),0)"
        put("Added area, m²", f'=IF({ST}="Existing, enlarged",{nadd}*INDEX({KT},MIN({KN},1+COUNTIF({KT},"<"&({add}/({nadd}*{ATUBE})-0.000001))))*{ATUBE},0)', "n1")
        put("Costed area, m²", f'=IF({ST}="New",{AI},{X("Added area, m²")})', "n1")
        put("Costed shells", f'=IF({ST}="New",{X("Shells")},IF({ST}="Existing, enlarged",{nadd},0))', "int")
        put("F_BM", f'=IF({dz},{sl("fbm")},"")', "n3", "link")
        CA, CS = X("Costed area, m²"), X("Costed shells")
        aps = f"MIN({I['aMax']},MAX({I['aMin']},{CA}/{CS}))"
        put("Installed cost, $", f'=IF(N({CS})>0,10^({I["k1"]}+{I["k2"]}*LOG10({aps})+{I["k3"]}*LOG10({aps})^2)*{X("F_BM")}*{I["cepciNow"]}/{I["cepciBase"]}*{I["fx"]}*{CS},0)', "usd")
        put("New unit", f'=IF(N({CS})>0,1,0)', "flag")
    # heaters finish the cold streams, coolers finish the hot streams
    COL_ = ["C1", "C2", "C3", "C4", "C5"]
    HOT_ = ["H1", "H2", "H3", "H4", "H5"]
    mx0, mx1 = d0, d0 + NMX - 1
    for i, s_ in enumerate(COL_ + HOT_):
        rr = d0 + NMX + i
        heat = s_[0] == "C"
        sr = srow(s_)
        side_ = "E" if heat else "D"
        doneq = f"SUMIFS($F${mx0}:$F${mx1},${side_}${mx0}:${side_}${mx1},\"{s_}\")"
        q_ = f"MAX(0,'Stream Table'!$K${sr}*'Stream Table'!$J${sr}-{doneq})"
        first = d0 + NMX + (0 if heat else 5)
        nw.put(rr, 2, f'=IF(F{rr}>=0.5,"{"F" if heat else "AC"}-"&TEXT(COUNTIF($F${first}:$F{rr},">=0.5"),"00"),"")', "calc")
        nw.put(rr, 3, f'=IF(F{rr}>=0.5,"{"heater" if heat else "cooler"}","")', "calc")
        nw.put(rr, 4, f'=IF(F{rr}>=0.5,"{"HU" if heat else s_}","")', "calc")
        nw.put(rr, 5, f'=IF(F{rr}>=0.5,"{s_ if heat else "CU"}","")', "calc")
        nw.put(rr, 6, f"={q_}", "calc", "n0")
        if heat:
            nw.put(rr, 9, f"=IF(F{rr}>=0.5,IF('Stream Table'!$X${sr}=1,'Stream Table'!$E${sr},'Stream Table'!$E${sr}-F{rr}/'Stream Table'!$F${sr}),\"\")", "calc", "n1")
            nw.put(rr, 10, f"=IF(F{rr}>=0.5,'Stream Table'!$E${sr},\"\")", "calc", "n1")
        else:
            nw.put(rr, 7, f"=IF(F{rr}>=0.5,'Stream Table'!$E${sr}+F{rr}/'Stream Table'!$F${sr},\"\")", "calc", "n1")
            nw.put(rr, 8, f"=IF(F{rr}>=0.5,'Stream Table'!$E${sr},\"\")", "calc", "n1")
        nw.put(rr, 14, 0, "input", "flag")
        nw.ws.cell(row=rr, column=14).value = "=0"
    d1 = d0 + NBLK - 1
    fade(nw.ws, f"B{d0}:{CL(1 + len(NCOLS))}{d1}", f'$B{d0}=""')
    for rr in range(d0, d1 + 1):
        for cc in range(2, 2 + len(NCOLS)):
            nw.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    t0 = d1 + 3
    nw.section(t0 - 1, f"{opt} totals and checks", 2, 10)
    rngc = lambda h: f"{NC[h]}{d0}:{NC[h]}{d1}"
    inc_ = "inP" if opt == "S1" else "inF"
    rows_ = [("Recovery duty, kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"recovery")', "n0"),
             ("Fired heat (heaters), kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"heater")', "n0"),
             ("Air cooling (coolers), kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"cooler")', "n0"),
             ("Fired heat on C5 (winter only), kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"heater",E{d0}:E{d1},"C5")', "n0"),
             ("Exchanger equipment, installed, $", f"=SUM({rngc('Installed cost, $')})", "usd"),
             ("Exchanger capital incl. installation and contingency, $", f"=J{t0 + 4}*{I['install']}*{I['contingency']}", "usd"),
             ("New or enlarged exchangers (excl. loop)", f"=SUM({rngc('New unit')})", "int"),
             ("Cold-side heat balance: recovery + heaters − cold duties, kW", f"=J{t0}+J{t0 + 1}-SUMPRODUCT({SC[inc_]}*({SC['type']}=\"cold\")*{SC['duty']})", "n3"),
             ("Hot-side heat balance: recovery + coolers + exhaust to stack − hot duties, kW", f"=J{t0}+J{t0 + 2}+J{t0 + 13}-SUMPRODUCT({SC[inc_]}*({SC['type']}=\"hot\")*{SC['duty']})", "n3"),
             ("Recovery into the inlet heater (C5), kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"recovery",E{d0}:E{d1},"C5")', "n0"),
             ("Exchangers below the approach they need", f'=COUNTIF({rngc("Approach met")},0)', "int"),
             ("Exchangers with F below the minimum", f'=COUNTIF({rngc("F ≥ min")},0)', "int"),
             ("Exchangers whose shells are smaller than the area needed", f'=COUNTIF({rngc("Installed ≥ required")},0)', "int"),
             ("Exhaust heat left above the stack limit, kW", "=0" if opt == "S1" else f"='Stream Table'!$K${srow('H6')}*'Stream Table'!$J${srow('H6')}-SUMIFS(F{d0}:F{d1},D{d0}:D{d1},\"H6\")", "n0")]
    for i, (lab, f_, fmt) in enumerate(rows_):
        nw.put(t0 + i, 2, lab, "label", bold=i in (4, 5))
        nw.put(t0 + i, 10, f_, "calc", fmt, bold=i in (4, 5))
    NET[opt] = {"d0": d0, "d1": d1, "rec": nw.ref(t0, 10), "heat": nw.ref(t0 + 1, 10), "cool": nw.ref(t0 + 2, 10), "c5heat": nw.ref(t0 + 3, 10),
                "equip": nw.ref(t0 + 4, 10), "capital": nw.ref(t0 + 5, 10), "units": nw.ref(t0 + 6, 10), "balance": nw.ref(t0 + 7, 10), "hotbal": nw.ref(t0 + 8, 10),
                "c5rec": nw.ref(t0 + 9, 10), "approach": nw.ref(t0 + 10, 10), "fmin": nw.ref(t0 + 11, 10), "short": nw.ref(t0 + 12, 10), "vent": nw.ref(t0 + 13, 10)}
nw.ws.freeze_panes = "C5"
_show = {"ID", "Type", "Hot", "Cold", "Duty, kW", "Hot in", "Hot out", "Cold in", "Cold out", "ΔT hot end", "ΔT cold end", "Approach needed", "Approach met", "LMTD, °C", "F", "U design",
         "Area needed, m²", "Shells", "Shell ID, in", "Tubes per shell", "Area installed, m²", "Status", "Installed cost, $"}
for h_ in NCOLS:
    if h_ not in _show:
        d_ = nw.ws.column_dimensions[NC[h_]]
        d_.outlineLevel, d_.hidden = 1, True
nw.ws.sheet_properties.outlinePr.summaryRight = True
_lb = nw.ws.cell(row=1, column=2 + NCOLS.index("Status"), value="Model checks")
_lb.font, _lb.alignment = font("C9D3E6", True, 8), Alignment(horizontal="right", vertical="center")
# today's plant: fired heat and cooling without any project
BASE_QH = f"SUMPRODUCT({SC['inP']}*({SC['type']}=\"cold\")*{SC['duty']})-{MT['A']['total']}"
BASE_QC = f"SUMPRODUCT({SC['inP']}*({SC['type']}=\"hot\")*{SC['duty']})-{MT['A']['total']}"

# ====================================================================================== Hot Oil Loop
ho = S["Hot Oil Loop"]
for c, w in zip("BCDEFGHIJKLMNOP", [56, 12, 12, 12, 12, 12, 12, 12, 13, 12, 12, 12, 12, 12, 12]):
    ho.ws.column_dimensions[c].width = w
ho.title("Hot-Oil Loop", None, 24, units="kW, °C, m², CAD $")
HO = {}
ho.section(5, "Design conditions", 2, 7)
n0 = S["Exchanger Network"]
s2 = NET["S2"]
NETR = lambda col: f"'Exchanger Network'!${col}${s2['d0']}:${col}${s2['d1']}"
items = [
    ("supply", "Oil supply temperature", "°C", "=" + A("oilSupply"), "link", "n1"),
    ("dTmin", "ΔTmin", "°C", "=" + A("dTmin"), "link", "n1"),
    ("ret", "Oil return temperature", "°C", None, "calc", "n1"),
    ("tin", "Exhaust in, after any direct coil", "°C", f"=IF(SUM({NETR('N')})>0,_xlfn.MAXIFS({NETR('G')},{NETR('N')},1),'Stream Table'!$D${srow('H6')})", "calc", "n1"),
    ("cpx", "Exhaust CP", "kW/K", f"='Stream Table'!$F${srow('H6')}", "link", "n3"),
    ("hx", "Exhaust film coefficient", "kW/m²K", f"='Stream Table'!$G${srow('H6')}", "link", "n3"),
    ("qnet", "Exhaust duty the network sent to the loop", "kW", None, "calc", "n0"),
    ("qmax", "Largest duty the WHRU can give (cold-end approach)", "kW", None, "calc", "n0"),
    ("q", "Loop duty", "kW", None, "calc", "n0"),
    ("scale", "Share of network duty carried", "", None, "calc", "pct"),
    ("deficit", "Duty returned to the fired heaters", "kW", None, "calc", "n0"),
    ("tout", "Exhaust leaving the WHRU", "°C", None, "calc", "n1"),
]
for i, (k_, lab, unit, f_, role, fmt) in enumerate(items):
    rr = 6 + i
    ho.put(rr, 2, lab, "label")
    ho.put(rr, 3, unit, "note")
    HO[k_] = f"$D${rr}"
    if f_:
        ho.put(rr, 4, f_, role, fmt)
# users by cold stream
U0 = 24
ho.section(U0 - 2, "Loop exchangers", 2, 24)
ho.heads(U0 - 1, 2, ["Cold stream", "Network duty, kW", "Cold in, °C", "Cold out, °C", "Duty, kW", "h cold", "U clean", "R_f", "U design", "ΔT hot end", "ΔT cold end", "LMTD", "Area, m²", "Area clean, m²", "Peak flux, kW/m²"], height=30)
COLD = ["C1", "C2", "C3", "C4", "C5"]
for i, cs in enumerate(COLD):
    rr = U0 + i
    ho.put(rr, 2, cs, "label", bold=True)
    ho.put(rr, 3, f'=SUMIFS({NETR("F")},{NETR("N")},1,{NETR("E")},B{rr})', "calc", "n0")
    ho.put(rr, 4, f'=IF(C{rr}>0,_xlfn.MINIFS({NETR("I")},{NETR("N")},1,{NETR("E")},B{rr}),"")', "calc", "n1")
    ho.put(rr, 5, f'=IF(C{rr}>0,_xlfn.MAXIFS({NETR("J")},{NETR("N")},1,{NETR("E")},B{rr}),"")', "calc", "n1")
    ho.put(rr, 6, f"=C{rr}*{HO['scale']}", "calc", "n0")
    ho.put(rr, 7, f"=INDEX({SC['h']},MATCH(B{rr},{SC['id']},0))", "calc", "n2")
    ho.put(rr, 8, f'=IF(F{rr}>0,1/(1/{I["oilH"]}+1/G{rr}),"")', "calc", "n4")
    ho.put(rr, 9, f'=IF(F{rr}>0,Sw_Fouling*({I["foul_oil"]}+INDEX({SC["rf"]},MATCH(B{rr},{SC["id"]},0))),"")', "calc", "n3")
    ho.put(rr, 10, f'=IF(F{rr}>0,1/(1/H{rr}+I{rr}),"")', "calc", "n4")
    ho.put(rr, 11, f'=IF(F{rr}>0,{HO["supply"]}-E{rr},"")', "calc", "n1")
    ho.put(rr, 12, f'=IF(F{rr}>0,{HO["ret"]}-D{rr},"")', "calc", "n1")
    ho.put(rr, 13, f'=IF(F{rr}>0,IF(ABS(K{rr}-L{rr})<0.000001,K{rr},(K{rr}-L{rr})/LN(K{rr}/L{rr})),"")', "calc", "n2")
    ho.put(rr, 14, f'=IF(F{rr}>0,F{rr}/(J{rr}*M{rr}),0)', "calc", "n1")
    ho.put(rr, 15, f'=IF(F{rr}>0,F{rr}/(H{rr}*M{rr}),0)', "calc", "n1")
    ho.put(rr, 16, f'=IF(F{rr}>0,H{rr}*K{rr},"")', "calc", "n2")
U1 = U0 + len(COLD) - 1
ho.put(U1 + 1, 2, "Total", "label", bold=True)
ho.put(U1 + 1, 3, f"=SUM(C{U0}:C{U1})", "calc", "n0", bold=True)
ho.put(U1 + 1, 6, f"=SUM(F{U0}:F{U1})", "calc", "n0", bold=True)
ho.put(U1 + 1, 14, f"=SUM(N{U0}:N{U1})", "calc", "n1", bold=True)
# fill the design-condition formulas now that users exist
ho.put(8, 4, f'=IF(COUNTIF(C{U0}:C{U1},">0")=0,{HO["supply"]}-25,CEILING(_xlfn.MAXIFS(D{U0}:D{U1},C{U0}:C{U1},">0")+{HO["dTmin"]}+{I["retMargin"]},5))', "calc", "n1")
ho.put(12, 4, f"=C{U1 + 1}", "calc", "n0")
ho.put(13, 4, f'=IF({HO["qnet"]}=0,0,MAX(0,{HO["cpx"]}*({HO["tin"]}-({HO["ret"]}+{HO["dTmin"]}+{I["whruDt"]}))))', "calc", "n0")
ho.put(14, 4, f"=MIN({HO['qnet']},{HO['qmax']})", "calc", "n0", bold=True)
ho.put(15, 4, f"=IF({HO['qnet']}>0,{HO['q']}/{HO['qnet']},0)", "calc", "pct")
ho.put(16, 4, f"={HO['qnet']}-{HO['q']}", "calc", "n0")
ho.put(17, 4, f"={HO['tin']}-{HO['q']}/{HO['cpx']}", "calc", "n1")
# WHRU and oil
W0 = U1 + 4
ho.section(W0 - 1, "WHRU, oil circulation and cost", 2, 7)
wr = [("uW", "WHRU U clean", "kW/m²K", f"=1/(1/{HO['hx']}+1/{I['oilH']})", "n4"),
      ("rfW", "WHRU fouling (flue gas plus oil)", "m²K/kW", f"=Sw_Fouling*({I['foul_flue']}+{I['foul_oil']})", "n3"),
      ("uWf", "WHRU U design", "kW/m²K", "=1/(1/D{a}+D{b})", "n4"),
      ("dW1", "Hot-end approach (exhaust in − oil supply)", "°C", f"={HO['tin']}-{HO['supply']}", "n1"),
      ("dW2", "Cold-end approach (exhaust out − oil return)", "°C", f"={HO['tout']}-{HO['ret']}", "n1"),
      ("lmW", "WHRU LMTD", "°C", "=IF(ABS(D{d1}-D{d2})<0.000001,D{d1},(D{d1}-D{d2})/LN(D{d1}/D{d2}))", "n2"),
      ("aW", "WHRU area, design", "m²", "=IF({q}>0,{q}/(D{uwf}*D{lm}),0)", "n1"),
      ("aWc", "WHRU area, clean", "m²", "=IF({q}>0,{q}/(D{uw}*D{lm}),0)", "n1"),
      ("film", "Oil film temperature at the hot end, finned coil", "°C", "", "n1"),
      ("mOil", "Oil mass flow", "kg/s", f"=IF({HO['q']}>0,{HO['q']}/({I['oilCp']}*MAX({HO['supply']}-{HO['ret']},0.000001)),0)", "n2"),
      ("m3h", "Oil circulation", "m³/h", f"=D{{m}}/{I['oilRho']}*3600", "n1"),
      ("pumpKw", "Pump power", "kW", f"=D{{m}}/{I['oilRho']}*Loop_Dp/{I['pumpEff']}", "n1"),
      ("cW", "WHRU installed cost", "$", "", "usd"),
      ("cU", "Loop exchangers installed cost", "$", "", "usd"),
      ("cP", "Oil pump installed cost", "$", "", "usd"),
      ("equip", "Loop equipment", "$", "", "usd"),
      ("allow", "Loop allowance", "$", "", "usd"),
      ("total", "Loop cost before installation and contingency factors", "$", "", "usd"),
      ("capital", "Loop capital incl. installation and contingency", "$", "", "usd")]
pos = {}
for i, (k_, lab, unit, f_, fmt) in enumerate(wr):
    pos[k_] = W0 + i
for i, (k_, lab, unit, f_, fmt) in enumerate(wr):
    rr = W0 + i
    ho.put(rr, 2, lab, "label", bold=k_ in ("equip", "total", "capital", "aW"), indent=1 if k_ in ("cW", "cU", "cP", "allow") else 0)
    ho.put(rr, 3, unit, "note")
    f_ = f_.format(a=pos["uW"], b=pos["rfW"], d1=pos["dW1"], d2=pos["dW2"], q=HO["q"], uwf=pos["uWf"], lm=pos["lmW"], uw=pos["uW"], m=pos["mOil"])
    HO[k_] = f"$D${rr}"
    if f_:
        ho.put(rr, 4, f_, "calc", fmt, bold=k_ in ("total", "capital", "aW"))
turton = lambda a: f"10^({I['k1']}+{I['k2']}*LOG10({a})+{I['k3']}*LOG10({a})^2)*{I['fbm']}*{I['cepciNow']}/{I['cepciBase']}*{I['fx']}"
shellcost = lambda area: f"IF({area}>0,ROUNDUP({area}/{I['aMax']},0)*{turton(f"MAX({area}/ROUNDUP({area}/{I['aMax']},0),{I['aMin']})")},0)"
ho.put(pos["cW"], 4, "=" + shellcost(HO["aW"]), "calc", "usd")
# per user cost column
ho.heads(U0 - 1, 17, ["Installed cost, $", "Wall, °C", "Shells", "Shell ID, in", "Tubes per shell", "Area installed, m²", "Installed ≥ required", "F_P"], height=30)
for c_, w_ in zip("QRSTUVWX", [13, 10, 8, 9, 9, 10, 9, 8]):
    ho.ws.column_dimensions[c_].width = w_
for i in range(len(COLD)):
    rr = U0 + i
    hs_ = lambda k_: f"'Exchanger Sizing'!${SELC[k_]}${SELROW[('S2', 0)]}:${SELC[k_]}${SELROW[('S2', NMX - 1)]}"
    lu = lambda k_: f"SUMIFS({hs_(k_)},{hs_('cold')},B{rr},{hs_('oil')},1)"
    ho.put(rr, 19, f'=IF(F{rr}>0,SUMPRODUCT(({hs_("cold")}=B{rr})*({hs_("oil")}=1)*{hs_("ns")}*{hs_("np")}),0)', "calc", "int")
    ho.put(rr, 20, f'=IF(F{rr}>0,{lu("sid")},"")', "link", "n2")
    ho.put(rr, 21, f'=IF(F{rr}>0,{lu("nt")},"")', "link", "int")
    ho.put(rr, 22, f'=IF(F{rr}>0,S{rr}*U{rr}*PI()*{I["tubeOd"]}*{I["tubeL"]},0)', "calc", "n1")
    ho.put(rr, 23, f'=IF(F{rr}>0,IF(V{rr}>=N{rr}-0.05,1,0),1)', "calc", "flag")
    pc = f"INDEX({SC['pd']},MATCH(B{rr},{SC['id']},0))"
    hp_, lp_ = f"MAX({I['p_OIL']},{pc})/100", f"MIN({I['p_OIL']},{pc})/100"
    ho.put(rr, 24, f'=IF(F{rr}>0,IF({lp_}>{I["fpLim"]},10^({I["fpH1"]}+{I["fpH2"]}*LOG10({hp_})+{I["fpH3"]}*LOG10({hp_})^2),IF({hp_}>{I["fpLim"]},10^({I["fpT1"]}+{I["fpT2"]}*LOG10({hp_})+{I["fpT3"]}*LOG10({hp_})^2),1)),"")', "calc", "n4")
    aps = f"MIN({I['aMax']},MAX({I['aMin']},V{rr}/S{rr}))"
    ho.put(rr, 17, f'=IF(S{rr}>0,S{rr}*10^({I["k1"]}+{I["k2"]}*LOG10({aps})+{I["k3"]}*LOG10({aps})^2)*({I["bmB1"]}+{I["bmB2"]}*X{rr})*{I["cepciNow"]}/{I["cepciBase"]}*{I["fx"]},0)', "calc", "usd")
    ho.put(rr, 18, f'=IF(F{rr}>0,E{rr}+P{rr}/G{rr},"")', "calc", "n1")
ho.put(U1 + 1, 17, f"=SUM(Q{U0}:Q{U1})", "calc", "usd", bold=True)
ho.put(pos["cU"], 4, f"=Q{U1 + 1}", "calc", "usd")
pw = f"MIN(300,MAX(1,{HO['pumpKw']}))"
ho.put(pos["cP"], 4, f"=IF({HO['q']}>0,10^({I['pk1']}+{I['pk2']}*LOG10({pw})+{I['pk3']}*LOG10({pw})^2)*{I['pfbm']}*{I['cepciNow']}/{I['cepciBase']}*{I['fx']},0)", "calc", "usd")
ho.put(pos["equip"], 4, f"={HO['cW']}+{HO['cU']}+{HO['cP']}", "calc", "usd")
ho.put(pos["allow"], 4, f"={HO['equip']}*{I['allowance']}", "calc", "usd")
ho.put(pos["total"], 4, f"={HO['equip']}+{HO['allow']}", "calc", "usd", bold=True)
ho.put(pos["capital"], 4, f"={HO['total']}*{I['install']}*{I['contingency']}", "calc", "usd", bold=True)
ho.total_line(U1 + 1, 2, 24, final=True)
for k_ in ("equip", "total", "capital"):
    ho.total_line(pos[k_], 2, 4, final=k_ == "capital")
# checks
C0 = W0 + len(wr) + 2
ho.section(C0 - 1, "Design checks", 2, 7)
ho.heads(C0, 2, ["Check", "Value", "Limit", "Pass"])
chk = [("WHRU cold-end approach at least ΔTmin + 20 °C", f"=MIN({HO['dW1']},{HO['dW2']})", f"={HO['dTmin']}+{I['whruDt']}", ">=", 0.5),
       ("Oil film temperature at or below the fluid limit, °C", f"={HO['film']}", f"={I['filmMax']}", "<=", 0),
       ("Loop ΔT (supply − return) at least 10 °C", f"={HO['supply']}-{HO['ret']}", "=10", ">=", 0),
       ("Oil at least ΔTmin above every loop exchanger, °C", f'=IF(COUNTIF(F{U0}:F{U1},">0")=0,"",MIN(MIN(K{U0}:K{U1}),MIN(L{U0}:L{U1})))', f"={HO['dTmin']}", ">=", 0.5),
       ("Amine reboiler (C2) peak heat flux, kW/m²", f'=IF(F{U0 + 1}>0,P{U0 + 1},0)', f"={I['fluxMax']}", "<=", 0.05),
       ("TEG reboiler (C4) peak heat flux, kW/m²", f'=IF(F{U0 + 3}>0,P{U0 + 3},0)', f"={I['fluxMax']}", "<=", 0.05),
       ("Amine-side wall temperature, C1 and C2, °C", f'=MAX(IF(F{U0}>0,R{U0},0),IF(F{U0 + 1}>0,R{U0 + 1},0))', f"={I['skinMax']}", "<=", 0.05),
       ("Loop exchangers: standard shells cover the required area (1 = yes)", f"=MIN(W{U0}:W{U1})", "=1", ">=", 0)]
for i, (lab, v, lim, op, tol) in enumerate(chk):
    rr = C0 + 1 + i
    ho.put(rr, 2, lab, "label")
    ho.put(rr, 3, v, "calc", "n1")
    ho.put(rr, 4, lim, "calc", "n1")
    cond = f"C{rr}>=D{rr}-{tol}" if op == ">=" else f"C{rr}<=D{rr}+{tol}"
    ho.put(rr, 5, f'=IF(OR({HO["q"]}=0,C{rr}=""),1,IF({cond},1,0))', "calc", "flag", align="center")
ho.check_format(f"E{C0 + 1}:E{C0 + len(chk)}")
ho.put(C0 + len(chk) + 1, 2, "All loop checks pass", "label", bold=True)
ho.put(C0 + len(chk) + 1, 5, f"=MIN(E{C0 + 1}:E{C0 + len(chk)})", "calc", "flag", bold=True, align="center")
ho.check_format(f"E{C0 + len(chk) + 1}")
HO["ok"] = f"$E${C0 + len(chk) + 1}"
# flux vs supply
FX0 = 6
ho.section(5, "Reboiler heat flux against oil supply", 9, 13)
ho.heads(FX0, 9, ["Oil supply, °C", "Flux, kW/m²", "Limit, kW/m²", "Within limit"])
for i in range(13):
    rr = FX0 + 1 + i
    ho.put(rr, 9, 140 + 5 * i, "const", "n0", align="left")
    ho.put(rr, 10, f"=1/(1/{I['oilH']}+1/{I['h_C2']})*(I{rr}-{I['c2Out']})", "calc", "n1")
    ho.put(rr, 11, f"={I['fluxMax']}", "calc", "n1")
    ho.put(rr, 12, f'=IF(J{rr}<=K{rr}+0.05,1,0)', "calc", "flag", align="center")
ho.check_format(f"L{FX0 + 1}:L{FX0 + 13}")
ho.put(FX0 + 15, 9, "Highest supply within the limit, °C", "label", bold=True)
ho.put(FX0 + 15, 12, f"={I['c2Out']}+{I['fluxMax']}*(1/{I['oilH']}+1/{I['h_C2']})", "calc", "n1", bold=True)
HO["maxSupply"] = f"$L${FX0 + 15}"
HO_FLUX = (FX0 + 1, FX0 + 13)
# WHRU finned coil (S2)
CB0 = C0 + len(chk) + 4
ho.section(CB0 - 1, "WHRU finned coil", 2, 17)
ii = lambda k: I[k]
CR = [("tm", "Mean exhaust temperature in the coil", "°C", f"=({HO['tin']}+{HO['tout']})/2", "n1"),
      ("tk", "Mean exhaust temperature", "K", "={tm}+273.15", "n2"),
      ("rho", "Exhaust density", "kg/m³", f"={ii('co_p')}*1000/({ii('co_r')}*{{tk}})", "n4"),
      ("mu", "Exhaust viscosity (Sutherland, air)", "Pa·s", "=1.716E-05*({tk}/273.15)^1.5*(273.15+110.4)/({tk}+110.4)", "0.000E+00"),
      ("kg", "Exhaust thermal conductivity", "W/m·K", "=0.0241*({tk}/273.15)^0.81", "n4"),
      ("mg", "Exhaust mass flow", "kg/s", "=" + Q["exhaustKgS"], "n2"),
      ("re", "Reynolds number (root diameter, G)", "", f"={ii('co_g')}*{ii('co_do')}/{{mu}}", "n0"),
      ("sp", "Fin spacing", "m", f"=1/{ii('co_fn')}-{ii('co_ft')}", "n5"),
      ("nu", "Nusselt number, Briggs and Young", "", f"=0.134*{{re}}^0.681*{ii('co_pr')}^(1/3)*({{sp}}/{ii('co_fh')})^0.2*({{sp}}/{ii('co_ft')})^0.1134", "n2"),
      ("ho", "Gas-side film coefficient", "W/m²·K", f"={{nu}}*{{kg}}/{ii('co_do')}", "n2"),
      ("afin", "Fin surface per m of tube", "m²/m", f"=2*{ii('co_fn')}*PI()/4*(({ii('co_do')}+2*{ii('co_fh')})^2-{ii('co_do')}^2)+{ii('co_fn')}*PI()*({ii('co_do')}+2*{ii('co_fh')})*{ii('co_ft')}", "n4"),
      ("ao", "Outside surface per m of tube", "m²/m", f"={{afin}}+PI()*{ii('co_do')}*(1-{ii('co_fn')}*{ii('co_ft')})", "n4"),
      ("ai", "Inside surface per m of tube", "m²/m", f"=PI()*{ii('co_di')}", "n4"),
      ("mf", "Fin parameter m", "1/m", f"=SQRT(2*{{ho}}/({ii('co_kf')}*{ii('co_ft')}))", "n3"),
      ("ph", "Schmidt factor φ", "", f"=(({ii('co_do')}/2+{ii('co_fh')}+{ii('co_ft')}/2)/({ii('co_do')}/2)-1)*(1+0.35*LN(({ii('co_do')}/2+{ii('co_fh')}+{ii('co_ft')}/2)/({ii('co_do')}/2)))", "n4"),
      ("ef", "Fin efficiency", "", f"=TANH({{mf}}*{ii('co_do')}/2*{{ph}})/({{mf}}*{ii('co_do')}/2*{{ph}})", "pct"),
      ("eo", "Surface efficiency", "", "=1-{afin}/{ao}*(1-{ef})", "pct"),
      ("uo", "Overall U on the finned surface", "W/m²·K", f"=1/(1/({{eo}}*{{ho}})+{ii('foul_flue')}/1000+{{ao}}/{{ai}}*(1/({ii('oilH')}*1000)+{ii('foul_oil')}/1000)+{{ao}}*LN({ii('co_do')}/{ii('co_di')})/(2*PI()*{ii('co_kw')}))", "n2"),
      ("areq", "Finned surface needed", "m²", f"=IF({HO['q']}>0,{HO['q']}*1000/({{uo}}*{HO['lmW']}),0)", "n1"),
      ("fr", "Free flow width per tube per m", "m", f"={ii('co_pt')}-{ii('co_do')}-2*{ii('co_fh')}*{ii('co_ft')}*{ii('co_fn')}", "n5"),
      ("amin", "Minimum free flow area", "m²", f"={{mg}}/{ii('co_g')}", "n3"),
      ("nt", "Tubes per row", "", f"=MAX(2,ROUND(SQRT({{amin}}/({{fr}}/{ii('co_pt')}))/{ii('co_pt')},0))", "n0"),
      ("lt", "Tube length (duct height)", "m", "={amin}/({nt}*{fr})", "n3"),
      ("rows", "Tube rows", "", f"=MAX(2,ROUNDUP({{areq}}/({{nt}}*{{lt}}*{{ao}})-1E-09,0))", "n0"),
      ("area", "Finned surface installed", "m²", "={rows}*{nt}*{lt}*{ao}", "n1"),
      ("fric", "Friction factor, Robinson and Briggs", "", f"=18.93*{{re}}^-0.316*({ii('co_pt')}/{ii('co_do')})^-0.927", "n4"),
      ("dpc", "Coil gas-side pressure drop", "kPa", f"={{fric}}*{{rows}}*{ii('co_g')}^2/{{rho}}/1000", "n3"),
      ("dp", "Gas-side pressure drop, coil plus ducts", "kPa", f"={{dpc}}+{ii('co_duct')}", "n3"),
      ("inh2o", "Gas-side pressure drop", "in. H2O", "={dp}/0.24909", "n2")]
cpos = {k_: CB0 + 1 + i for i, (k_, *_r) in enumerate(CR)}
for i, (k_, lab, unit, f_, fmt) in enumerate(CR):
    rr = CB0 + 1 + i
    ho.put(rr, 2, lab, "label", bold=k_ in ("dp", "rows"))
    ho.put(rr, 3, unit, "note")
    f_ = f_.format(**{k: f"D{v}" for k, v in cpos.items()})
    ho.put(rr, 4, f_, "link" if k_ == "mg" else "calc", fmt, bold=k_ in ("dp", "rows"))
    HO["c_" + k_] = f"$D${rr}"
# oil film at the hottest tube: flux on the finned surface carried to the inside of the tube
ho.put(pos["film"], 4, f"={HO['supply']}+{HO['c_uo']}*{HO['dW1']}*{HO['c_ao']}/{HO['c_ai']}/({I['oilH']}*1000)", "calc", "n1")
# trade-off across gas mass velocity
TG0 = CB0 + 1
ho.heads(TG0, 6, ["G, kg/m²·s", "Re", "h, W/m²K", "Fin eff.", "U, W/m²K", "Needed, m²", "Tubes/row", "Length, m", "Rows", "Surface, m²", "ΔP, kPa", "ΔP, in. H2O"], height=30)
for i, G in enumerate(CO["gList"]):
    rr = TG0 + 1 + i
    D_ = lambda k: HO["c_" + k]
    ho.put(rr, 6, G, "const", "n0", align="center")
    ho.put(rr, 7, f"=F{rr}*{ii('co_do')}/{D_('mu')}", "calc", "n0")
    ho.put(rr, 8, f"=0.134*G{rr}^0.681*{ii('co_pr')}^(1/3)*({D_('sp')}/{ii('co_fh')})^0.2*({D_('sp')}/{ii('co_ft')})^0.1134*{D_('kg')}/{ii('co_do')}", "calc", "n1")
    mfx = f"SQRT(2*H{rr}/({ii('co_kf')}*{ii('co_ft')}))*{ii('co_do')}/2*{D_('ph')}"
    ho.put(rr, 9, f"=TANH({mfx})/({mfx})", "calc", "pct")
    ho.put(rr, 10, f"=1/(1/((1-{D_('afin')}/{D_('ao')}*(1-I{rr}))*H{rr})+{ii('foul_flue')}/1000+{D_('ao')}/{D_('ai')}*(1/({ii('oilH')}*1000)+{ii('foul_oil')}/1000)+{D_('ao')}*LN({ii('co_do')}/{ii('co_di')})/(2*PI()*{ii('co_kw')}))", "calc", "n1")
    ho.put(rr, 11, f"=IF({HO['q']}>0,{HO['q']}*1000/(J{rr}*{HO['lmW']}),0)", "calc", "n0")
    ho.put(rr, 12, f"=MAX(2,ROUND(SQRT({D_('mg')}/F{rr}/({D_('fr')}/{ii('co_pt')}))/{ii('co_pt')},0))", "calc", "n0")
    ho.put(rr, 13, f"={D_('mg')}/F{rr}/(L{rr}*{D_('fr')})", "calc", "n2")
    ho.put(rr, 14, f"=MAX(2,ROUNDUP(K{rr}/(L{rr}*M{rr}*{D_('ao')})-1E-09,0))", "calc", "n0")
    ho.put(rr, 15, f"=N{rr}*L{rr}*M{rr}*{D_('ao')}", "calc", "n0")
    ho.put(rr, 16, f"=18.93*G{rr}^-0.316*({ii('co_pt')}/{ii('co_do')})^-0.927*N{rr}*F{rr}^2/{D_('rho')}/1000+{ii('co_duct')}", "calc", "n2")
    ho.put(rr, 17, f"=P{rr}/0.24909", "calc", "n2")
ho.put(TG0 + len(CO["gList"]) + 2, 6, "Faster gas gives a smaller coil and more pressure drop. To be confirmed by the WHRU vendor and the turbine maker.", "note")
ho.ws.freeze_panes = "B5"

# ====================================================================================== Exchanger Sizing
# For each exchanger: trial arrangements (shells in series, parallel trains, the next few shell sizes), every one rated; the cheapest that passes wins.
hs = S["Exchanger Sizing"]
NPAR, NSER, NSTEP = [1, 2, 3, 4, 5, 6, 8], [0, 1], 9
NTRY = len(NPAR) * len(NSER) * NSTEP
LASTC = 1 + len(SELC)
for c in range(2, LASTC + 1):
    hs.ws.column_dimensions[CL(c)].width = 10
hs.ws.column_dimensions["B"].width = 12
hs.title("Exchanger Sizing", None, LASTC, units="SI units")
hs.section(5, "Exchangers and the shell chosen", 2, LASTC)
HEADT = {"key": "Exchanger", "hot": "Hot", "cold": "Cold", "oil": "Hot oil", "coil": "Finned coil", "q": "Duty, kW", "thi": "Hot in", "tho": "Hot out", "tci": "Cold in", "tco": "Cold out", "iso": "Boils at one T", "hh": "h hot", "hc": "h cold", "rf": "R_f total",
         "svh": "Hot fluid", "svc": "Cold fluid", "phh": "Hot changes phase", "phc": "Cold changes phase", "mh": "Hot flow, kg/s", "mc": "Cold flow, kg/s", "ph": "Hot P, kPag", "pc": "Cold P, kPag", "ht": "Hot in tubes", "d1": "ΔT hot end", "d2": "ΔT cold end",
         "lm": "LMTD", "ud": "U design", "af": "Q/(U·LMTD), m²", "R": "R", "P": "P", "n0": "Fewest shells in series", "hpd": "Higher design P, kPag", "lpd": "Lower design P, kPag", "fp": "F_P", "fbm": "F_BM", "svT": "Tube fluid", "svS": "Shell fluid", "pT": "Tube phase change", "pS": "Shell phase change",
         "mT": "Tube flow, kg/s", "mS": "Shell flow, kg/s", "hdT": "h tube, design", "hdS": "h shell, design", "rhoT": "ρ tube", "muT": "μ tube", "kT": "k tube", "prT": "Pr tube", "rhoS": "ρ shell", "muS": "μ shell", "kS": "k shell", "prS": "Pr shell",
         "dpT": "ΔP limit, tube", "vT": "v limit, tube", "dpS": "ΔP limit, shell", "wall": "Tube wall R", "best": "Best try", "ns": "In series", "np": "Trains", "sid": "Shell ID, in", "nt": "Tubes", "bs": "Baffle ratio", "F": "F",
         "areq": "Area required", "ar": "Area at rated U", "ainst": "Area installed", "cost": "Cost if new, $", "ok": "Passes"}
hs.heads(7, 2, [HEADT.get(k_, f"F, {k_[1:]} in series") for k_ in SELC], height=48)
hs.put(6, 2, "Working columns are grouped under the + above.", "note")
T0C = 7                                          # first trial row
FMTS = {"q": "n0", "thi": "n1", "tho": "n1", "tci": "n1", "tco": "n1", "hh": "n2", "hc": "n2", "rf": "n3", "mh": "n2", "mc": "n2", "ph": "n0", "pc": "n0", "d1": "n1", "d2": "n1", "lm": "n2", "ud": "n4", "af": "n1", "R": "n3", "P": "n3", "hpd": "n0", "lpd": "n0", "fp": "n3", "fbm": "n3",
        "mT": "n2", "mS": "n2", "hdT": "n2", "hdS": "n2", "rhoT": "n1", "muT": "0.0E+00", "kT": "n3", "prT": "n2", "rhoS": "n1", "muS": "0.0E+00", "kS": "n3", "prS": "n2", "dpT": "n0", "vT": "n0", "dpS": "n0", "wall": "n4", "sid": "n2", "bs": "n1", "F": "n3",
        "areq": "n1", "ar": "n1", "ainst": "n1", "cost": "usd", **{f"F{n}": "n3" for n in range(1, 8)}}
FLK = '{"gas","amine","glycol","oil"}'


def prop(svc, p_):
    """Fluid property for a service key; gas has no fixed density."""
    refs = [I.get(f"{k_}_{p_}", "0") for k_, _ in FL_]
    return f"CHOOSE(MATCH({svc},{FLK},0),{','.join(refs)})"


def f_corr(R_, P_, n):
    """F for n shells in series, 2 tube passes each (Bowman, Mueller and Nagle)."""
    z = f"((1-{P_}*{R_})/(1-{P_}))^(1/{n})"
    p1 = f"IF(ABS({R_}-1)<0.000001,{P_}/({n}-({n}-1)*{P_}),({z}-1)/({z}-{R_}))"
    f1 = f"({p1}*SQRT(2)/(1-{p1}))/LN((2-{p1}*(2-SQRT(2)))/(2-{p1}*(2+SQRT(2))))"
    fn = f"SQRT({R_}^2+1)*LN((1-{p1})/(1-{R_}*{p1}))/(({R_}-1)*LN((2-{p1}*({R_}+1-SQRT({R_}^2+1)))/(2-{p1}*({R_}+1+SQRT({R_}^2+1)))))"
    return f"IFERROR(MAX(0,IF(ABS({R_}-1)<0.000001,{f1},{fn})),0)"


def turton_shell(area_each):
    return f"10^({I['k1']}+{I['k2']}*LOG10({area_each})+{I['k3']}*LOG10({area_each})^2)"


TRIAL = {}
for e_, key in enumerate(SELKEYS):
    opt, i = key
    rr = SELROW[key]
    m_ = MT[opt]["d0"] + i
    x = lambda k_: f"${SELC[k_]}${rr}"
    M_ = lambda L_: f"'Stream Matches'!${L_}${m_}"
    act = f"{M_('T')}>=1"
    look = lambda rng_, k_: f"INDEX({SC[rng_]},MATCH({x(k_)},{SC['id']},0))"
    tb = T0C + e_ * NTRY
    te = tb + NTRY - 1
    TRIAL[key] = (tb, te)
    cst = f"'Sizing Trials'!$AB${tb}:$AB${te}"
    pick = lambda col, alt: f"IF({x('best')}>0,INDEX('Sizing Trials'!${col}${tb}:${col}${te},{x('best')}),{alt})"
    fb_ns = x("n0")
    fb_a = f"({x('af')}/IF({x('iso')}=1,1,INDEX(${SELC['F1']}${rr}:${SELC['F7']}${rr},{fb_ns})))"
    fb_np = f"ROUNDUP({fb_a}/({fb_ns}*MAX({KT})*{ATUBE}),0)"
    fb_ix = f"MIN({KN},1+COUNTIF({KT},\"<\"&({fb_a}/({fb_ns}*{fb_np}*{ATUBE})-0.000001)))"
    gasrho = lambda p_, t_: f"({p_}+101.3)*{I['gas_mw']}/({I['gas_z']}*8.314*({t_}+273.15))"
    fT = lambda a, b: f"IF({x('ht')}=1,{a},{b})"
    f = {
        "key": f'IF({act},"{opt if opt != "A" else "Today"} "&{M_("B")},"")',
        "hot": M_("C"), "cold": M_("D"), "oil": f'IF({M_("E")}="Yes",1,0)', "coil": f"IF(AND({look('soft', 'hot')}=1,{x('oil')}=0),1,0)",
        "q": f"IF({x('oil')}=1,{M_('T')}*{HOSCALE},{M_('T')})", "thi": f"IF({x('oil')}=1,{A('oilSupply')},{M_('I')})", "tho": f"IF({x('oil')}=1,{HORET},{M_('U')})", "tci": M_("J"), "tco": M_("V"), "iso": M_("K"),
        "hh": f"IF({x('oil')}=1,{I['oilH']},{look('h', 'hot')})", "hc": look("h", "cold"), "rf": f"Sw_Fouling*(IF({x('oil')}=1,{I['foul_oil']},{look('rf', 'hot')})+{look('rf', 'cold')})",
        "svh": f'IF({x("oil")}=1,"oil",{look("svc", "hot")})', "svc": look("svc", "cold"), "phh": f"IF({x('oil')}=1,0,{look('ph', 'hot')})", "phc": f"IF({x('iso')}=1,1,{look('ph', 'cold')})",
        "mh": f"IF({x('oil')}=1,{x('q')}/({I['oil_cp']}*MAX(1,{x('thi')}-{x('tho')})),IF({x('phh')}+{x('coil')}>0,0,{look('cp', 'hot')}/{prop(x('svh'), 'cp')}))", "mc": f"IF({x('phc')}=1,0,{look('cp', 'cold')}/{prop(x('svc'), 'cp')})",
        "ph": f"IF({x('oil')}=1,{I['p_OIL']},{look('p', 'hot')})", "pc": look("p", "cold"), "ht": f"IF({x('ph')}>{x('pc')},1,0)", "d1": f"{x('thi')}-{x('tco')}", "d2": f"{x('tho')}-{x('tci')}",
        "lm": f"IF(ABS({x('d1')}-{x('d2')})<0.000001,{x('d1')},({x('d1')}-{x('d2')})/LN({x('d1')}/{x('d2')}))", "ud": f"1/(1/{x('hh')}+1/{x('hc')}+{x('rf')})", "af": f"{x('q')}/({x('ud')}*{x('lm')})",
        "R": f"IF({x('iso')}=1,0,({x('thi')}-{x('tho')})/({x('tco')}-{x('tci')}))", "P": f"IF({x('iso')}=1,0,({x('tco')}-{x('tci')})/({x('thi')}-{x('tci')}))",
        **{f"F{n}": f"IF({x('iso')}=1,1,{f_corr(x('R'), x('P'), n)})" for n in range(1, 8)},
        "n0": f"IF({x('iso')}=1,1,MIN(6," + "+".join(["1"] + [f"IF(MAX(${SELC['F1']}${rr}:${SELC[f'F{n}']}${rr})<{I['fMin']},1,0)" for n in range(1, 6)]) + "))",
        "hpd": f"MAX(IF({x('oil')}=1,{I['p_OIL']},{look('pd', 'hot')}),{look('pd', 'cold')})", "lpd": f"MIN(IF({x('oil')}=1,{I['p_OIL']},{look('pd', 'hot')}),{look('pd', 'cold')})",
        "fp": f"IF({x('lpd')}/100>{I['fpLim']},10^({I['fpH1']}+{I['fpH2']}*LOG10({x('hpd')}/100)+{I['fpH3']}*LOG10({x('hpd')}/100)^2),IF({x('hpd')}/100>{I['fpLim']},10^({I['fpT1']}+{I['fpT2']}*LOG10({x('hpd')}/100)+{I['fpT3']}*LOG10({x('hpd')}/100)^2),1))",
        "fbm": f"{I['bmB1']}+{I['bmB2']}*{x('fp')}",
        "svT": fT(x("svh"), x("svc")), "svS": fT(x("svc"), x("svh")), "pT": fT(x("phh"), x("phc")), "pS": fT(x("phc"), x("phh")), "mT": fT(x("mh"), x("mc")), "mS": fT(x("mc"), x("mh")), "hdT": fT(x("hh"), x("hc")), "hdS": fT(x("hc"), x("hh")),
    }
    for sd, pr_, tm in [("T", fT(x("ph"), x("pc")), fT(f"({x('thi')}+{x('tho')})/2", f"({x('tci')}+{x('tco')})/2")), ("S", fT(x("pc"), x("ph")), fT(f"({x('tci')}+{x('tco')})/2", f"({x('thi')}+{x('tho')})/2"))]:
        sv, nof = x("sv" + sd), f"{x('p' + sd)}+{x('coil')}>0"
        f["rho" + sd] = f"IF({nof},0,IF({sv}=\"gas\",{gasrho(pr_, tm)},{prop(sv, 'rho')}))"
        f["mu" + sd] = f"IF({nof},0,{prop(sv, 'mu')})"
        f["k" + sd] = f"IF({nof},0,{prop(sv, 'k')})"
        f["pr" + sd] = f"IF({nof},0,{prop(sv, 'cp')}*1000*{x('mu' + sd)}/{x('k' + sd)})"
    f.update({
        "dpT": f"IF({x('svT')}=\"gas\",{I['dpGas']},{I['dpLiq']})", "vT": f"IF({x('svT')}=\"gas\",{I['vGas']},{I['vLiq']})", "dpS": f"IF({x('svS')}=\"gas\",{I['dpGas']},{I['dpLiq']})",
        "wall": f"{I['tubeOd']}*LN({I['tubeOd']}/{I['tubeId']})/(2*{I['tubeK']})*1000",
        "best": f"IF({x('coil')}=1,0,IF(COUNT({cst})=0,0,MATCH(MIN({cst}),{cst},0)))",
        "ns": pick("C", fb_ns), "np": pick("D", fb_np), "sid": pick("I", f"INDEX({KS},{fb_ix})"), "nt": pick("J", f"INDEX({KT},{fb_ix})"), "bs": pick("X", "0"), "F": pick("F", f"IF({x('iso')}=1,1,INDEX(${SELC['F1']}${rr}:${SELC['F7']}${rr},{fb_ns}))"),
        "areq": f"{x('af')}/{x('F')}", "ar": pick("Z", "0"), "ainst": f"{x('ns')}*{x('np')}*{x('nt')}*{ATUBE}",
        "cost": f"{turton_shell('MIN(' + I['aMax'] + ',MAX(' + I['aMin'] + ',' + x('ainst') + '/(' + x('ns') + '*' + x('np') + ')))')}*{x('fbm')}*{I['cepciNow']}/{I['cepciBase']}*{I['fx']}*{x('ns')}*{x('np')}",
        "ok": f"IF({x('coil')}=1,1,IF({x('best')}>0,1,0))"})
    for k_, col in SELC.items():
        c_ = hs.ws[f"{col}{rr}"].column
        num0 = k_ in ("ainst", "cost", "q", "ns", "np", "nt", "sid", "ar", "areq")
        hs.put(rr, c_, "=" + f[k_] if k_ == "key" else f'=IF({act},{f[k_]},{"0" if num0 else chr(34) * 2})' if k_ not in ("hot", "cold") else f'={f[k_]}&""', "calc", FMTS.get(k_), bold=k_ in ("key", "ainst", "cost"))
hs.check_format(f"{SELC['ok']}{8}:{SELC['ok']}{7 + len(SELKEYS)}")
fade(hs.ws, f"B8:{SELC['ok']}{7 + len(SELKEYS)}", '$B8=""')
_keep = {"key", "hot", "cold", "q", "thi", "tho", "tci", "tco", "lm", "ns", "np", "sid", "nt", "bs", "F", "areq", "ar", "ainst", "cost", "ok"}
# trials
THD = ["Exchanger", "In series", "Trains", "Size step", "F", "Area required", "Size no.", "Shell ID, in", "Tubes", "Area, m²", "Tube v, m/s", "Tube Re", "Friction", "h tube", "ΔP tube"] + [f"ΔP shell, B/D {b_}" for b_ in (0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0)] + ["Baffle ratio", "h shell", "Area at rated U", "Passes", "Cost, $"]
hy = S["Sizing Trials"]
for c in range(2, 2 + len(THD)):
    hy.ws.column_dimensions[CL(c)].width = 10
hy.ws.column_dimensions["B"].width = 12
hy.title("Sizing Trials", None, 1 + len(THD), units="kW, °C, m², SI units")
hy.section(T0C - 2, "Trials", 2, 1 + len(THD))
hy.heads(T0C - 1, 2, THD, height=36)
BRAT = [0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0]
for e_, key in enumerate(SELKEYS):
    sr = SELROW[key]
    x = lambda k_: f"'Exchanger Sizing'!${SELC[k_]}${sr}"
    tb, te = TRIAL[key]
    q_ = 0
    for so in NSER:
        for np_ in NPAR:
            for st_ in range(NSTEP):
                r_ = tb + q_
                q_ += 1
                on = f"AND({x('q')}>0,{x('coil')}=0)"
                W = lambda e: f'=IF({on},{e},"")'
                rowv = [
                    (2, f"={x('key')}", None), (3, W(f"{x('n0')}+{so}"), "int"), (4, np_, "int"), (5, st_, "int"),
                    (6, W(f"INDEX('Exchanger Sizing'!${SELC['F1']}${sr}:${SELC['F7']}${sr},$C{r_})"), "n3"), (7, W(f"IF($F{r_}>0,{x('af')}/$F{r_},1E9)"), "n1"),
                    (8, W(f"1+COUNTIF({KT},\"<\"&($G{r_}/($C{r_}*$D{r_}*{ATUBE})-0.000001))+$E{r_}"), "int"),
                    (9, W(f"IF($H{r_}>{KN},0,INDEX({KS},$H{r_}))"), "n2"), (10, W(f"IF($H{r_}>{KN},0,INDEX({KT},$H{r_}))"), "int"), (11, W(f"$C{r_}*$D{r_}*$J{r_}*{ATUBE}"), "n1"),
                    (12, W(f"IF(OR({x('pT')}=1,$J{r_}=0),0,{x('mT')}/$D{r_}/({x('rhoT')}*$J{r_}/2*PI()/4*{I['tubeId']}^2))"), "n2"),
                    (13, W(f"IF($L{r_}=0,0,{x('rhoT')}*$L{r_}*{I['tubeId']}/{x('muT')})"), "n0"),
                    (14, W(f"IF($M{r_}=0,0,IF($M{r_}>=2300,(0.79*LN($M{r_})-1.64)^-2,64/$M{r_}))"), "n4"),
                    (15, W(f"IF($M{r_}=0,{x('hdT')},IF($M{r_}>=2300,($N{r_}/8)*($M{r_}-1000)*{x('prT')}/(1+12.7*SQRT($N{r_}/8)*({x('prT')}^(2/3)-1)),MAX(3.66,1.86*($M{r_}*{x('prT')}*{I['tubeId']}/{I['tubeL']})^(1/3)))*{x('kT')}/{I['tubeOd']}/1000)"), "n3"),
                    (16, W(f"IF($M{r_}=0,0,($N{r_}*2*{I['tubeL']}/{I['tubeId']}+8)*{x('rhoT')}*$L{r_}^2/2/1000*$C{r_})"), "n1")]
                for b_i, br in enumerate(BRAT):
                    Bm = f"({br}*$I{r_}*0.0254)"
                    G_ = f"({x('mS')}/$D{r_}/($I{r_}*0.0254*{I['pitchG']}*{Bm}/{I['pitchT']}))"
                    rowv.append((17 + b_i, W(f"IF(OR({x('pS')}=1,$I{r_}=0),0,EXP(0.576-0.19*LN({G_}*{I['pitchDe']}/{x('muS')}))*{G_}^2*MAX(1,ROUND({I['tubeL']}/{Bm},0))*$I{r_}*0.0254/(2*{x('rhoS')}*{I['pitchDe']})/1000*$C{r_})"), "n1"))
                rowv += [
                    (24, W("IF({p}=1,0,".format(p=x("pS")) + "".join(f"IF({CL(17 + b_i)}{r_}<={x('dpS')},{br}," for b_i, br in enumerate(BRAT)) + "-1" + ")" * len(BRAT) + ")"), "n1"),
                    (25, W(f"IF({x('pS')}=1,{x('hdS')},IF(OR($X{r_}<=0,$I{r_}=0),0,0.36*({x('mS')}/$D{r_}/($I{r_}*0.0254*{I['pitchG']}*($X{r_}*$I{r_}*0.0254)/{I['pitchT']})*{I['pitchDe']}/{x('muS')})^0.55*{x('prS')}^(1/3)*{x('kS')}/{I['pitchDe']}/1000))"), "n3"),
                    (26, W(f"IF(OR($Y{r_}<=0,$O{r_}<=0,$F{r_}<=0),1E9,{x('q')}*(1/$O{r_}+1/$Y{r_}+{x('wall')}+{x('rf')})/($F{r_}*{x('lm')}))"), "n1"),
                    (27, W(f"IF(AND($J{r_}>0,$F{r_}>={I['fMin']}-0.0000001,$P{r_}<={x('dpT')},$L{r_}<={x('vT')},$X{r_}>=0,$K{r_}>=$Z{r_},$K{r_}>=$G{r_}-0.000001),1,0)"), "flag"),
                    # the smallest shell that passes in each arrangement: under about 20 m² the cost curve turns back up, and a bigger shell would look cheaper
                    (28, W((f"IF($AA{r_}=1," if st_ == 0 else f"IF(AND($AA{r_}=1,SUM($AA{r_ - st_}:$AA{r_ - 1})=0),") + f"{turton_shell('MIN(' + I['aMax'] + ',MAX(' + I['aMin'] + f',$K{r_}/($C{r_}*$D{r_})))')}*{x('fbm')}*{I['cepciNow']}/{I['cepciBase']}*{I['fx']}*$C{r_}*$D{r_},\"\")"), "usd")]
                for cc, v, fmt in rowv:
                    cell = hy.ws.cell(row=r_, column=cc, value=v)
                    cell.font = font(BLUE if not isinstance(v, str) else "000000", size=8)
                    if fmt:
                        cell.number_format = F.get(fmt, fmt)
TRIAL_END = T0C + len(SELKEYS) * NTRY - 1
for k_, col in SELC.items():
    if k_ not in _keep:
        d_ = hs.ws.column_dimensions[col]
        d_.outlineLevel, d_.hidden = 1, True
hy.ws.freeze_panes = "F7"
hs.ws.freeze_panes = "C8"

# ====================================================================================== Heat by Interval
# Which streams exchange heat in which temperature interval, whether each match is feasible, and the exchanger it becomes.
hn = S["Heat by Interval"]
for c, w in zip("BCDEFGHIJKLMNOPQRSTUVWX", [10.5, 9, 9.5] + [9.4] * 11 + [10] * 8 + [34]):
    hn.ws.column_dimensions[c].width = w
hn.title("Heat by Temperature Interval", None, 24, units="kW and °C, shifted temperatures in the interval tables")
HN = {}
hrow = 5
IVN = NB - 1
HOTS, COLDS = [s_ for s_ in STREAMS if s_[0] == "H"], [s_ for s_ in STREAMS if s_[0] == "C"]
SCOL = {s_: 5 + i for i, s_ in enumerate(STREAMS)}      # stream columns E..O
for opt in ["S2", "S1"]:
    incl = "inF" if opt == "S2" else "inP"
    a0, a1, ac = TG[opt]["intervals"]
    lab_ = "S2, turbine exhaust included" if opt == "S2" else "S1, process streams only"
    # 1. interval table
    hn.section(hrow, f"{lab_}: heat by stream and interval (kW)", 2, 24)
    hn.heads(hrow + 1, 2, ["Interval", "Upper, °C", "Lower, °C"] + STREAMS + ["Hot total", "Cold total", "Surplus", "Cascade", "Hot streams giving heat", "", "", "", "Cold streams taking heat"], height=24)
    hn.ws.cell(row=hrow + 1, column=20).alignment = Alignment(horizontal="left", vertical="bottom", indent=1)
    r0 = hrow + 2
    for k in range(IVN):
        rr = r0 + k
        tr_ = a0 + k
        hn.put(rr, 2, f"=IF('Pinch Targets'!${CL(ac + 1)}${tr_}=\"\",\"\",'Pinch Targets'!${CL(ac)}${tr_})", "link", "int", align="center")
        hn.put(rr, 3, f"='Pinch Targets'!${CL(ac + 1)}${tr_}", "link", "n1")
        hn.put(rr, 4, f"='Pinch Targets'!${CL(ac + 2)}${tr_}", "link", "n1")
        for s_, cc in SCOL.items():
            sr = srow(s_)
            inc = "P" if incl == "inF" else "O"
            hn.put(rr, cc, f"=IF($C{rr}=\"\",\"\",IF(AND('Stream Table'!${inc}${sr}=1,'Stream Table'!$M${sr}>=$C{rr}-{TOL},'Stream Table'!$N${sr}<=$D{rr}+{TOL}),{'' if s_[0] == 'H' else '-'}'Stream Table'!$F${sr}*($C{rr}-$D{rr}),0))", "calc", "n0")
        h_, c_ = f"$E{rr}:$J{rr}", f"$K{rr}:$O{rr}"
        hn.put(rr, 16, f'=IF($C{rr}="","",SUM({h_}))', "calc", "n0")
        hn.put(rr, 17, f'=IF($C{rr}="","",SUM({c_}))', "calc", "n0")
        hn.put(rr, 18, f'=IF($C{rr}="","",P{rr}+Q{rr})', "calc", "n0")
        hn.put(rr, 19, f"='Pinch Targets'!${CL(ac + 7)}${tr_}", "link", "n0")
        hd_ = f"$E${hrow + 1}:$J${hrow + 1}", f"$K${hrow + 1}:$O${hrow + 1}"
        lst = lambda cols, sg: "&".join(f'IF({CL(SCOL[s_])}{rr}{sg}0,"{s_}  ","")' for s_ in cols)
        hn.put(rr, 20, f'=IF($C{rr}="","",IF(P{rr}=0,"none",{lst(HOTS, ">")}))', "calc", indent=1)
        hn.put(rr, 24, f'=IF($C{rr}="","",IF(Q{rr}=0,"none",{lst(COLDS, "<")}))', "calc", indent=1)
    r1 = r0 + IVN - 1
    hn.ws.conditional_formatting.add(f"B{r0}:X{r1}", FormulaRule(formula=[f'AND(ISNUMBER($S{r0}),ABS($S{r0})<0.01,$B{r0}<MAX($B${r0}:$B${r1}))'], border=Border(bottom=Side(style="medium", color="C00000"))))
    hn.ws.conditional_formatting.add(f"E{r0}:J{r1}", FormulaRule(formula=[f'N(E{r0})>0'], fill=fill("F8E1DC"), border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    hn.ws.conditional_formatting.add(f"K{r0}:O{r1}", FormulaRule(formula=[f'N(K{r0})<0'], fill=fill("DCE6F4"), border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    hn.ws.conditional_formatting.add(f"B{r0}:X{r1}", FormulaRule(formula=[f'$C{r0}<>""'], border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    tr0 = r1 + 1
    for j, (t_, fn) in enumerate([("Total over the intervals", lambda s_, L_: f"=SUM({L_}{r0}:{L_}{r1})"),
                                  ("Stream duty (Stream Table)", lambda s_, L_: f"={'' if s_[0] == 'H' else '-'}'Stream Table'!$K${srow(s_)}*'Stream Table'!${'P' if incl == 'inF' else 'O'}${srow(s_)}"),
                                  ("Difference", lambda s_, L_: f"={L_}{tr0}-{L_}{tr0 + 1}")]):
        hn.put(tr0 + j, 2, t_, "label", bold=j == 0)
        for s_, cc in SCOL.items():
            hn.put(tr0 + j, cc, fn(s_, CL(cc)), "link" if j == 1 else "calc", "n0" if j < 2 else "n3", bold=j == 0)
        if j == 0:
            for cc in (16, 17, 18):
                hn.put(tr0, cc, f"=SUM({CL(cc)}{r0}:{CL(cc)}{r1})", "calc", "n0", bold=True)
    hn.total_line(tr0, 2, 24, final=True)
    hn.put(tr0 + 3, 2, f'=IF(ISNUMBER({TG[opt]["pinchHot"]}),"The red line is the pinch: "&TEXT({TG[opt]["pinchHot"]},"0")&" °C on the hot side, "&TEXT({TG[opt]["pinchCold"]},"0")&" °C on the cold side. No heat should cross it.","No pinch in this case: the hot streams can supply every cold stream, so the fired-heat target is zero.")', "note")
    hn.put(tr0 + 4, 2, "Hot side = shifted temperature + ΔTmin/2; cold side = shifted temperature − ΔTmin/2.", "note")
    # 2. where each exchanger works
    NX = NMX
    m0 = tr0 + 8
    md0 = MT[opt]["d0"]
    ML = lambda L_, pos: f"INDEX({MT[opt]['col'](L_)},{pos})"
    hn.section(m0 - 2, f"{lab_}: heat by exchanger and interval (kW)", 2, 24)
    hn.put(m0 - 1, 2, "Interval", "label", bold=True)
    hn.heads(m0, 2, ["", "Upper, °C", "Lower, °C"] + [""] * 12 + [""] * 8, height=15)
    posr = m0 + 1                                     # list position of the n-th exchanger on Matches
    hn.put(posr, 2, "Row on Stream Matches", "note")
    u0 = m0 + 2
    u1 = u0 + IVN - 1
    for n in range(NX):
        ch, cc_, cu = 5 + 2 * n, 6 + 2 * n, 17 + n
        H_, C_, U_ = CL(ch), CL(cc_), CL(cu)
        pos = f"${H_}${posr}"
        hn.put(posr, ch, f'=IFERROR(MATCH("E-{n + 1:02d}",{MT[opt]["col"]("B")},0),0)', "calc", "int")
        a = f"{pos}=0"
        hn.put(m0 - 1, ch, f'=IF({a},"","E-{n + 1:02d}")', "calc", bold=True, align="right")
        hn.put(m0, ch, f'=IF({a},"",{ML("C", pos)}&" gives")', "calc", bold=True, align="right").fill = fill(LGREY)
        hn.put(m0, cc_, f'=IF({a},"",{ML("D", pos)}&" takes")', "calc", bold=True, align="right").fill = fill(LGREY)
        if cu <= 22:
            hn.put(m0 - 1, cu, f'=IF({a},"","E-{n + 1:02d}")', "calc", bold=True, align="right")
            hn.put(m0, cu, f'=IF({a},"","cascade")', "calc", bold=True, align="right").fill = fill(LGREY)
        shift = lambda col, L_: f"INDEX('Stream Table'!$L${SR0}:$L${SR1},MATCH({ML(L_, pos)},{SC['id']},0))"
        for c_ in (ch, cc_):
            hn.ws.cell(row=m0, column=c_).border = Border(bottom=thick)
        # shifted range of each side, kept on two rows under the table
        hn.put(u1 + 3, ch, f"=IF({a},0,{ML('I', pos)}-{shift('', 'C')})", "calc", "n1")
        hn.put(u1 + 4, ch, f"=IF({a},0,{ML('U', pos)}-{shift('', 'C')})", "calc", "n1")
        tcl = f"(INDEX({SC['ts']},MATCH({ML('D', pos)},{SC['id']},0))+(INDEX({SC['duty']},MATCH({ML('D', pos)},{SC['id']},0))-{ML('N', pos)})/{ML('H', pos)})"
        hn.put(u1 + 4, cc_, f"=IF({a},0,{tcl}+{shift('', 'D')})", "calc", "n1")
        hn.put(u1 + 3, cc_, f"=IF({a},0,{CL(cc_)}{u1 + 4}+{ML('T', pos)}/{ML('H', pos)})", "calc", "n1")
    for k in range(IVN):
        rr = u0 + k
        src = r0 + k
        for c_ in (2, 3, 4):
            hn.put(rr, c_, f"={CL(c_)}{src}", "calc", "int" if c_ == 2 else "n1", align="center" if c_ == 2 else None)
        for n in range(NX):
            ch, cc_, cu = 5 + 2 * n, 6 + 2 * n, 17 + n
            pos = f"${CL(ch)}${posr}"
            for c_, cp in ((ch, "G"), (cc_, "H")):
                L_ = CL(c_)
                hn.put(rr, c_, f'=IF(OR({pos}=0,$C{rr}=""),0,MAX(0,MIN({L_}${u1 + 3},$C{rr})-MAX({L_}${u1 + 4},$D{rr}))*{ML(cp, pos)})', "calc", "n0")
            if cu <= 22:
                hn.put(rr, cu, f"=SUM({CL(ch)}${u0}:{CL(ch)}{rr})-SUM({CL(cc_)}${u0}:{CL(cc_)}{rr})", "calc", "n0")
    pl = f"$B{u0}=\"\""
    for n in range(NX):
        H_ = CL(5 + 2 * n)
        fade(hn.ws, f"{H_}{posr}:{CL(6 + 2 * n)}{u1 + 4}", f"${H_}${posr}=0")
        if 17 + n <= 22:
            fade(hn.ws, f"{CL(17 + n)}{u0}:{CL(17 + n)}{u1}", f"${H_}${posr}=0")
    for a_, b_ in (("E", "P"), ("Q", "V")):
        hn.ws.conditional_formatting.add(f"{a_}{u0}:{b_}{u1}", FormulaRule(formula=[pl], font=Font(name="Arial", color="FFFFFF")))
    for n in range(NX):
        H_, C_ = CL(5 + 2 * n), CL(6 + 2 * n)
        hb_ = Border(bottom=Side(style="hair", color="BFBFBF"))
        hn.ws.conditional_formatting.add(f"{H_}{u0}:{H_}{u1}", FormulaRule(formula=[f"{H_}{u0}>0.5"], fill=fill("F8E1DC"), border=hb_))
        hn.ws.conditional_formatting.add(f"{C_}{u0}:{C_}{u1}", FormulaRule(formula=[f"{C_}{u0}>0.5"], fill=fill("DCE6F4"), border=hb_))
    hn.ws.conditional_formatting.add(f"B{u0}:V{u1}", FormulaRule(formula=[f'$C{u0}<>""'], border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    for j, (t_, fn, fm_) in enumerate([("Total", lambda L_: f"=SUM({L_}{u0}:{L_}{u1})", "n0"), ("", None, None), ("Enters at, shifted °C", None, None), ("Leaves at, shifted °C", None, None)]):
        hn.put(u1 + 1 + j, 2, t_, "label", bold=j == 0)
        if fn:
            for c_ in range(5, 17):
                hn.put(u1 + 1 + j, c_, fn(CL(c_)), "calc", fm_, bold=True)
    hn.total_line(u1 + 1, 2, 16, final=True)
    hn.put(u1 + 2, 2, "Lowest cascade", "label")
    for n in range(NX):
        cu = 17 + n
        if cu <= 22:
            hn.put(u1 + 2, cu, f"=MIN({CL(cu)}{u0}:{CL(cu)}{u1})", "calc", "n0", bold=True)
    hn.put(u1 + 5, 2, "Cascade = heat released by the hot side less heat taken by the cold side, down to that interval. It must never go negative.", "note")
    # 3. the exchangers
    p0 = u1 + 9
    hn.section(p0 - 1, f"{lab_}: feasibility of each exchanger", 2, 24)
    hn.heads(p0, 2, ["Exchanger", "Hot", "Cold", "Duty, kW", "First hot interval", "Last hot interval", "First cold interval", "Last cold interval", "Hot in, °C", "Hot out, °C", "Cold in, °C", "Cold out, °C", "ΔT hot end, °C", "ΔT cold end, °C", "ΔT needed, °C", "Feasible", "", "", "Hot stream", "", "", "", "Cold stream"], height=36)
    hn.ws.cell(row=p0, column=20).alignment = Alignment(horizontal="left", vertical="bottom", indent=1)
    lsup, lret = A("oilSupply"), HORET
    for n in range(NX):
        rr = p0 + 1 + n
        H_, C_ = CL(5 + 2 * n), CL(6 + 2 * n)
        pos = f"${H_}${posr}"
        w_ = lambda e, pos=pos: f'=IF({pos}=0,"",{e})'
        oil_ = f"{ML('E', pos)}=\"Yes\""
        hn.put(rr, 2, w_(f'"E-{n + 1:02d}"'), "calc", bold=True)
        hn.put(rr, 3, w_(ML("C", pos)), "calc", align="left")
        hn.put(rr, 4, w_(ML("D", pos)), "calc", align="left")
        hn.put(rr, 5, w_(ML("T", pos)), "calc", "n0")
        idx = f"$B${u0}:$B${u1}"
        for j, L_ in enumerate((H_, C_)):
            hn.put(rr, 6 + 2 * j, w_(f"MATCH(TRUE,INDEX({L_}${u0}:{L_}${u1}>0.5,0),0)"), "calc", "int")
            hn.put(rr, 7 + 2 * j, w_(f"LOOKUP(2,1/({L_}${u0}:{L_}${u1}>0.5),{idx})"), "calc", "int")
        hn.put(rr, 10, w_(f"IF({oil_},{lsup},{ML('I', pos)})"), "calc", "n1")
        hn.put(rr, 11, w_(f"IF({oil_},{lret},{ML('U', pos)})"), "calc", "n1")
        hn.put(rr, 12, w_(ML("J", pos)), "calc", "n1")
        hn.put(rr, 13, w_(ML("V", pos)), "calc", "n1")
        hn.put(rr, 14, w_(f"J{rr}-M{rr}"), "calc", "n1")
        hn.put(rr, 15, w_(f"K{rr}-L{rr}"), "calc", "n1")
        hn.put(rr, 16, w_(f"IF({oil_},{A('dTmin')},{ML('L', pos)})"), "calc", "n1")
        low = f"{CL(17 + n)}${u1 + 2}" if 17 + n <= 22 else "0"
        hn.put(rr, 17, w_(f"IF(AND(J{rr}>K{rr},M{rr}>=L{rr},MIN(N{rr},O{rr})>=P{rr}-0.05,{low}>=-0.5,ABS({H_}{u1 + 1}-E{rr})<0.5,ABS({C_}{u1 + 1}-E{rr})<0.5),1,0)"), "calc", "flag", align="center")
        hn.put(rr, 20, w_(ML("X", pos)), "calc", indent=1)
        hn.put(rr, 24, w_(ML("Y", pos)), "calc", indent=1)
    p1 = p0 + NX
    hn.check_format(f"Q{p0 + 1}:Q{p1}")
    hn.ws.conditional_formatting.add(f"B{p0 + 1}:X{p1}", FormulaRule(formula=[f'$B{p0 + 1}<>""'], border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    hn.put(p1 + 1, 2, "Total", "label", bold=True)
    hn.put(p1 + 1, 5, f"=SUM(E{p0 + 1}:E{p1})", "calc", "n0", bold=True)
    hn.total_line(p1 + 1, 2, 24, final=True)
    fn_ = ["Feasible = the hot side cools, the cold side warms or boils, both ends keep the approach and no heat flows to a hotter interval."]
    if opt == "S2":
        fn_.append("The reboiler is shown at hot-oil temperatures; its interval figures use the exhaust. Hot Oil Loop checks the coil.")
    hn.footnotes(p1 + 3, fn_, "Problem table after Linnhoff and Flower (1978); matches from Stream Matches.", c2=24)
    HN[opt] = {"duty": f"MAX(ABS(MAX('Heat by Interval'!$E${tr0 + 2}:$O${tr0 + 2})),ABS(MIN('Heat by Interval'!$E${tr0 + 2}:$O${tr0 + 2})))", "feas": f"COUNTIF('Heat by Interval'!$Q${p0 + 1}:$Q${p1},0)", "pairs": (p0, p1)}
    hrow = p1 + 8
hn.ws.freeze_panes = "E5"

# ====================================================================================== exchanger data sheets
HX = {}
HXN = NMX
HX_TOP = {"S2": 5, "S1": 119}                    # heading row of each option; S1 is folded


def hx_sheet(opt):
    hx = S["Data Sheets"]
    top, base = HX_TOP[opt], HX_TOP[opt] + 2
    hx.ws.column_dimensions["B"].width = 50
    hx.ws.column_dimensions["C"].width = 9
    last = 3 + HXN + 1
    for c in range(4, 4 + HXN):
        hx.ws.column_dimensions[CL(c)].width = 14
    hx.ws.column_dimensions[CL(last)].width = 74
    if opt == "S1":                              # built first
        hx.title("Exchanger Data Sheets", None, last, units="SI units as listed")
    fin_tabs.bar(hx, top, 2, last, fin_tabs.OPTN[opt], None if opt == "S2" else 6)
    X = {}
    nd0, nd1 = NET[opt]["d0"], NET[opt]["d1"]
    ncol = lambda h_: f"'Exchanger Network'!${NC[h_]}${nd0}:${NC[h_]}${nd1}"
    # (kind, key, label, unit, formula(a, x), format, method). a(j) = value from Matches or Exchanger Sizing, x(k) = another row in the same column
    look = lambda x, rng_, key_: f"INDEX({rng_},MATCH({x(key_)},{SC['id']},0))"
    sw = lambda x, a_, b_: f"IF({x('ht')}=1,{a_},{b_})"
    na = lambda x, side_, e: f'IF(OR({x("coil")}=1,{x("ph" + side_)}=1),"n/a",{e})'
    F1 = lambda R_, p1: f'({p1}*SQRT(2)/(1-{p1}))/LN((2-{p1}*(2-SQRT(2)))/(2-{p1}*(2+SQRT(2))))'
    FN = lambda R_, p1: f'SQRT({R_}^2+1)*LN((1-{p1})/(1-{R_}*{p1}))/(({R_}-1)*LN((2-{p1}*({R_}+1-SQRT({R_}^2+1)))/(2-{p1}*({R_}+1+SQRT({R_}^2+1)))))'
    rows = [
        ("sec", "Service"),
        ("id", "Exchanger", "", None, None, "Tags follow the list on Stream Matches"),
        ("pos", "Row on Stream Matches", "", None, "int", ""),
        ("status", "Status", "", lambda a, x: a(16), None, "Existing exchangers get credit for their installed area"),
        ("hot", "Hot stream", "", lambda a, x: a(1), None, "For the hot-oil reboiler the heat starts in the turbine exhaust (H6)"),
        ("hotn", "", "", lambda a, x: f'IF({x("oil")}=1,"Hot oil",{look(x, SC["name"], "hot")})', None, ""),
        ("cold", "Cold stream", "", lambda a, x: a(2), None, ""),
        ("coldn", "", "", lambda a, x: look(x, SC["name"], "cold"), None, ""),
        ("oil", "Heated by hot oil (1 = yes)", "", lambda a, x: a(9), "int", ""),
        ("coil", "Finned exhaust coil (1 = yes)", "", lambda a, x: a(18), "int", "Finned coils are sized on Hot Oil Loop, not here"),
        ("sec", "Duty and temperatures"),
        ("q", "Duty", "kW", lambda a, x: a(3), "n0", "Stream Matches: the smallest of the stream and approach limits"),
        ("thi", "Hot side in", "°C", lambda a, x: a(4), "n1", ""),
        ("tho", "Hot side out", "°C", lambda a, x: a(5), "n1", ""),
        ("tci", "Cold side in", "°C", lambda a, x: a(6), "n1", "Amine reboiler boils at one temperature"),
        ("tco", "Cold side out", "°C", lambda a, x: a(7), "n1", ""),
        ("boil", "Cold side boils (1 = yes)", "", lambda a, x: a(8), "int", ""),
        ("mh", "Hot side flow", "kg/s", lambda a, x: f'IF({x("coil")}=1,"n/a",IF({x("oil")}=1,{x("q")}/({I["oil_cp"]}*MAX(1,{x("thi")}-{x("tho")})),IF({x("phh")}=1,"n/a",{look(x, SC["cp"], "hot")}/{prop(x("svh"), "cp")})))', "n2", "Heat capacity flow over heat capacity; oil flow from its own duty and temperature drop"),
        ("mc", "Cold side flow", "kg/s", lambda a, x: f'IF({x("phc")}=1,"n/a",{look(x, SC["cp"], "cold")}/{prop(x("svc"), "cp")})', "n2", ""),
        ("balh", "Heat given up less duty", "kW", lambda a, x: f'IF({x("coil")}=1,0,IF({x("oil")}=1,{x("mh")}*{I["oil_cp"]},{look(x, SC["cp"], "hot")})*({x("thi")}-{x("tho")})-{x("q")})', "n1", "Zero: the hot stream cools by exactly the duty"),
        ("balc", "Heat taken in less duty", "kW", lambda a, x: f'IF({x("boil")}=1,0,IF({x("oil")}=1,MIN(0,{look(x, SC["cp"], "cold")}*({x("tco")}-{x("tci")})-{x("q")}),{look(x, SC["cp"], "cold")}*({x("tco")}-{x("tci")})-{x("q")}))', "n1", "Zero: the cold stream warms by exactly the duty (latent heat if it boils; fired trim covers any loop shortfall)"),
        ("sec", "Thermodynamic feasibility"),
        ("d1", "ΔT at the hot end", "°C", lambda a, x: f'{x("thi")}-{x("tco")}', "n1", "Hot in less cold out"),
        ("d2", "ΔT at the cold end", "°C", lambda a, x: f'{x("tho")}-{x("tci")}', "n1", "Hot out less cold in"),
        ("dreq", "Smallest approach allowed", "°C", lambda a, x: f'IF({x("oil")}=1,{A("dTmin")},{a(17)})', "n1", "ΔTmin, plus the extra gas-film approach on exhaust coils"),
        ("feas", "Feasible", "", lambda a, x: f'IF(AND({x("thi")}>{x("tho")},{x("tco")}>={x("tci")},MIN({x("d1")},{x("d2")})>={x("dreq")}-0.05),1,0)', "chk", "Hot side cools, cold side does not, and both ends keep the approach"),
        ("sec", "Area from design coefficients"),
        ("lm", "Log mean temperature difference", "°C", lambda a, x: f'IF(ABS({x("d1")}-{x("d2")})<0.000001,{x("d1")},({x("d1")}-{x("d2")})/LN({x("d1")}/{x("d2")}))', "n2", "LMTD = (ΔT1 − ΔT2) / ln(ΔT1/ΔT2)"),
        ("ns", "Shells in series", "", lambda a, x: a(11), "int", "Enough shells to keep F at 0.8 or more; extra ones only where the higher velocity lowers the cost"),
        ("R", "R", "", lambda a, x: f'IF({x("boil")}=1,"n/a",({x("thi")}-{x("tho")})/({x("tco")}-{x("tci")}))', "n3", "(T1 − T2) / (t2 − t1)"),
        ("P", "P", "", lambda a, x: f'IF({x("boil")}=1,"n/a",({x("tco")}-{x("tci")})/({x("thi")}-{x("tci")}))', "n3", "(t2 − t1) / (T1 − t1)"),
        ("P1", "P for one shell", "", lambda a, x: f'IF({x("boil")}=1,"n/a",IF(ABS({x("R")}-1)<0.000001,{x("P")}/({x("ns")}-({x("ns")}-1)*{x("P")}),((((1-{x("P")}*{x("R")})/(1-{x("P")}))^(1/{x("ns")}))-1)/((((1-{x("P")}*{x("R")})/(1-{x("P")}))^(1/{x("ns")}))-{x("R")})))', "n3", "Bowman, Mueller and Nagle (1940)"),
        ("F", "F correction, 1 shell pass / 2 tube passes", "", lambda a, x: f'IF({x("boil")}=1,1,IFERROR(MAX(0,IF(ABS({x("R")}-1)<0.000001,{F1(x("R"), x("P1"))},{FN(x("R"), x("P1"))})),1))', "n3", "Bowman, Mueller and Nagle (1940); 1.0 for isothermal boiling"),
        ("hh", "Hot film coefficient, design", "kW/m²·K", lambda a, x: f'IF({x("oil")}=1,{I["oilH"]},{look(x, SC["h"], "hot")})', "n3", "Assumptions; typical values from Turton Table 11.11"),
        ("hc", "Cold film coefficient, design", "kW/m²·K", lambda a, x: look(x, SC["h"], "cold"), "n3", "Assumptions"),
        ("rf", "Fouling resistance, both sides", "m²·K/kW", lambda a, x: f'Sw_Fouling*(IF({x("oil")}=1,{I["foul_oil"]},{look(x, SC["rf"], "hot")})+{look(x, SC["rf"], "cold")})', "n3", "TEMA RGP-T-2.4"),
        ("ud", "U design, fouled", "kW/m²·K", lambda a, x: f'1/(1/{x("hh")}+1/{x("hc")}+{x("rf")})', "n4", "1/U = 1/h hot + 1/h cold + fouling"),
        ("areq", "Area required", "m²", lambda a, x: f'{x("q")}/({x("ud")}*{x("F")}*{x("lm")})', "n1", "A = Q / (U · F · LMTD)"),
        ("sec", "Standard shell and tube selected"),
        ("np", "Parallel trains", "", lambda a, x: a(12), "int", "Cheapest arrangement that passes every check below"),
        ("sid", "Shell inside diameter", "in", lambda a, x: f'IF({x("coil")}=1,"n/a",{a(13)})', "n2", "Kern Table 9, 3/4 in. tubes on 1 in. triangular pitch, 2 passes, 20 ft"),
        ("nt", "Tubes per shell", "", lambda a, x: f'IF({x("coil")}=1,"n/a",{a(14)})', "int", "Kern Table 9"),
        ("ainst", "Area installed", "m²", lambda a, x: f'IF({x("coil")}=1,{a(26)},{x("ns")}*{x("np")}*{x("nt")}*{ATUBE})', "n1", "Shells × tubes × π · OD · length"),
        ("marg", "Margin on the area required", "%", lambda a, x: f'{x("ainst")}/{x("areq")}-1', "pct0", ""),
        ("sec", "Tube side: velocity, film coefficient and pressure drop"),
        ("ht", "Hot fluid in the tubes (1 = yes)", "", lambda a, x: a(10), "int", "Higher-pressure fluid goes in the tubes"),
        ("svh", "Hot side service", "", lambda a, x: f'IF({x("oil")}=1,"oil",{look(x, SC["svc"], "hot")})', None, ""),
        ("svc", "Cold side service", "", lambda a, x: look(x, SC["svc"], "cold"), None, ""),
        ("phh", "Hot side changes phase (1 = yes)", "", lambda a, x: f'IF({x("oil")}=1,0,{look(x, SC["ph"], "hot")})', "int", ""),
        ("phc", "Cold side changes phase (1 = yes)", "", lambda a, x: f'IF({x("boil")}=1,1,{look(x, SC["ph"], "cold")})', "int", ""),
        ("svT", "Fluid", "", lambda a, x: sw(x, x("svh"), x("svc")), None, ""),
        ("phT", "Changes phase (1 = yes)", "", lambda a, x: sw(x, x("phh"), x("phc")), "int", "Design coefficient kept where the fluid boils or condenses"),
        ("mT", "Flow through each train", "kg/s", lambda a, x: na(x, "T", f'{sw(x, x("mh"), x("mc"))}/{x("np")}'), "n2", ""),
        ("rhoT", "Density", "kg/m³", lambda a, x: na(x, "T", rho_(x, "T")), "n1", "Gas: ρ = P·M / (Z·R·T) at the stream pressure on Assumptions and mean temperature"),
        ("vT", "Velocity", "m/s", lambda a, x: na(x, "T", f'{x("mT")}/({x("rhoT")}*{x("nt")}/2*PI()/4*{I["tubeId"]}^2)'), "n2", "Half the tubes carry each pass"),
        ("reT", "Reynolds number", "", lambda a, x: na(x, "T", f'{x("rhoT")}*{x("vT")}*{I["tubeId"]}/{prop(x("svT"), "mu")}'), "n0", "ρ · v · ID / μ"),
        ("prT", "Prandtl number", "", lambda a, x: na(x, "T", f'{prop(x("svT"), "cp")}*1000*{prop(x("svT"), "mu")}/{prop(x("svT"), "k")}'), "n2", "cp · μ / k"),
        ("fT", "Friction factor (Darcy)", "", lambda a, x: na(x, "T", f'IF({x("reT")}>=2300,(0.79*LN({x("reT")})-1.64)^-2,64/{x("reT")})'), "n4", "Petukhov; 64/Re in laminar flow"),
        ("nuT", "Nusselt number", "", lambda a, x: na(x, "T", f'IF({x("reT")}>=2300,({x("fT")}/8)*({x("reT")}-1000)*{x("prT")}/(1+12.7*SQRT({x("fT")}/8)*({x("prT")}^(2/3)-1)),MAX(3.66,1.86*({x("reT")}*{x("prT")}*{I["tubeId"]}/{I["tubeL"]})^(1/3)))'), "n1", "Gnielinski (1976); Sieder and Tate (1936) in laminar flow"),
        ("hT", "Film coefficient on the outside area", "kW/m²·K", lambda a, x: f'IF({x("coil")}=1,"n/a",IF({x("phT")}=1,{sw(x, x("hh"), x("hc"))},{x("nuT")}*{prop(x("svT"), "k")}/{I["tubeOd"]}/1000))', "n3", "Nu · k / ID, moved to the outside area by ID/OD"),
        ("dpT", "Pressure drop", "kPa", lambda a, x: f'IF({x("coil")}=1,"n/a",IF({x("phT")}=1,0,({x("fT")}*2*{I["tubeL"]}/{I["tubeId"]}+8)*{x("rhoT")}*{x("vT")}^2/2/1000*{x("ns")}))', "n1", "Friction over two passes plus four velocity heads per pass"),
        ("okT", "Velocity and pressure drop within limits", "", lambda a, x: f'IF(OR({x("coil")}=1,{x("phT")}=1),1,IF(AND({x("dpT")}<=IF({x("svT")}="gas",{I["dpGas"]},{I["dpLiq"]}),{x("vT")}<=IF({x("svT")}="gas",{I["vGas"]},{I["vLiq"]})),1,0))', "chk", "Limits on Assumptions"),
        ("sec", "Shell side: velocity, film coefficient and pressure drop"),
        ("svS", "Fluid", "", lambda a, x: sw(x, x("svc"), x("svh")), None, ""),
        ("phS", "Changes phase (1 = yes)", "", lambda a, x: sw(x, x("phc"), x("phh")), "int", ""),
        ("mS", "Flow through each train", "kg/s", lambda a, x: na(x, "S", f'{sw(x, x("mc"), x("mh"))}/{x("np")}'), "n2", ""),
        ("rhoS", "Density", "kg/m³", lambda a, x: na(x, "S", rho_(x, "S")), "n1", ""),
        ("bs", "Baffle spacing over shell diameter", "", lambda a, x: na(x, "S", a(15)), "n2", "TEMA range 0.2 to 1.0; the spacing with the highest U that keeps the pressure drop"),
        ("B", "Baffle spacing", "m", lambda a, x: na(x, "S", f'{x("bs")}*{x("sid")}*0.0254'), "n3", ""),
        ("as", "Cross-flow area", "m²", lambda a, x: na(x, "S", f'{x("sid")}*0.0254*{I["pitchG"]}*{x("B")}/{I["pitchT"]}'), "n4", "Shell ID × clearance × spacing / pitch"),
        ("vS", "Velocity", "m/s", lambda a, x: na(x, "S", f'{x("mS")}/{x("as")}/{x("rhoS")}'), "n2", ""),
        ("reS", "Reynolds number", "", lambda a, x: na(x, "S", f'{x("mS")}/{x("as")}*{I["pitchDe"]}/{prop(x("svS"), "mu")}'), "n0", "G · De / μ"),
        ("prS", "Prandtl number", "", lambda a, x: na(x, "S", f'{prop(x("svS"), "cp")}*1000*{prop(x("svS"), "mu")}/{prop(x("svS"), "k")}'), "n2", ""),
        ("hS", "Film coefficient", "kW/m²·K", lambda a, x: f'IF({x("coil")}=1,"n/a",IF({x("phS")}=1,{sw(x, x("hc"), x("hh"))},0.36*{x("reS")}^0.55*{x("prS")}^(1/3)*{prop(x("svS"), "k")}/{I["pitchDe"]}/1000))', "n3", "Kern: Nu = 0.36 Re^0.55 Pr^(1/3)"),
        ("nb", "Tube-bundle crossings", "", lambda a, x: na(x, "S", f'MAX(1,ROUND({I["tubeL"]}/{x("B")},0))'), "int", "Tube length over baffle spacing"),
        ("dpS", "Pressure drop", "kPa", lambda a, x: f'IF({x("coil")}=1,"n/a",IF({x("phS")}=1,0,EXP(0.576-0.19*LN({x("reS")}))*({x("mS")}/{x("as")})^2*{x("nb")}*{x("sid")}*0.0254/(2*{x("rhoS")}*{I["pitchDe"]})/1000*{x("ns")}))', "n1", "Kern: f · G² · crossings · Ds / (2 · ρ · De), f = exp(0.576 − 0.19 ln Re)"),
        ("okS", "Pressure drop within the limit", "", lambda a, x: f'IF(OR({x("coil")}=1,{x("phS")}=1),1,IF({x("dpS")}<=IF({x("svS")}="gas",{I["dpGas"]},{I["dpLiq"]}),1,0))', "chk", ""),
        ("sec", "Does the selected exchanger do the duty"),
        ("wall", "Tube wall resistance", "m²·K/kW", lambda a, x: f'IF({x("coil")}=1,"n/a",{I["tubeOd"]}*LN({I["tubeOd"]}/{I["tubeId"]})/(2*{I["tubeK"]})*1000)', "n4", "OD · ln(OD/ID) / 2k"),
        ("ur", "U from the calculated coefficients, fouled", "kW/m²·K", lambda a, x: f'IF({x("coil")}=1,"n/a",1/(1/{x("hT")}+1/{x("hS")}+{x("wall")}+{x("rf")}))', "n4", "1/U = 1/h tube + 1/h shell + wall + fouling"),
        ("ar", "Area needed at that U", "m²", lambda a, x: f'IF({x("coil")}=1,"n/a",{x("q")}/({x("ur")}*{x("F")}*{x("lm")}))', "n1", ""),
        ("okA", "Installed area covers both areas", "", lambda a, x: f'IF({x("ainst")}>=MAX({x("areq")},N({x("ar")}))-0.05,1,0)', "chk", "The larger of the two areas governs"),
        ("sec", "Cost and pumping"),
        ("hp", "Higher design pressure", "kPag", lambda a, x: f'MAX(IF({x("oil")}=1,{I["p_OIL"]},{look(x, SC["pd"], "hot")}),{look(x, SC["pd"], "cold")})', "n0", "Assumptions"),
        ("lp", "Lower design pressure", "kPag", lambda a, x: f'MIN(IF({x("oil")}=1,{I["p_OIL"]},{look(x, SC["pd"], "hot")}),{look(x, SC["pd"], "cold")})', "n0", ""),
        ("fp", "Pressure factor", "", lambda a, x: f'IF({x("lp")}/100>{I["fpLim"]},10^({I["fpH1"]}+{I["fpH2"]}*LOG10({x("hp")}/100)+{I["fpH3"]}*LOG10({x("hp")}/100)^2),IF({x("hp")}/100>{I["fpLim"]},10^({I["fpT1"]}+{I["fpT2"]}*LOG10({x("hp")}/100)+{I["fpT3"]}*LOG10({x("hp")}/100)^2),1))', "n3", "Turton Table A.2"),
        ("aps", "Area per shell for the cost correlation", "m²", lambda a, x: f'MIN({I["aMax"]},MAX({I["aMin"]},{x("ainst")}/({x("ns")}*{x("np")})))', "n1", "Correlation holds from 10 to 1,000 m²"),
        ("cost", "Installed cost if bought new", "$", lambda a, x: f'IF({x("coil")}=1,{a(27)},10^({I["k1"]}+{I["k2"]}*LOG10({x("aps")})+{I["k3"]}*LOG10({x("aps")})^2)*({I["bmB1"]}+{I["bmB2"]}*{x("fp")})*{I["cepciNow"]}/{I["cepciBase"]}*{I["fx"]}*{x("ns")}*{x("np")})', "usd", "Turton floating-head correlation, CEPCI and exchange rate from Assumptions"),
        ("chg", "Charged to this option", "$", lambda a, x: f'IF({x("oil")}=1,{x("cost")},INDEX({ncol("Installed cost, $")},{x("pos")}))', "usd", "Zero where the plant already has the exchanger; before installation and contingency"),
        ("dpkw", "Compression power for the added gas pressure drop", "kW", lambda a, x: f'IF(OR({x("coil")}=1,LEFT({x("status")},8)="Existing"),0,IF(AND({x("svT")}="gas",{x("phT")}=0),N({x("mT")})*{x("np")}/{x("rhoT")}*{x("dpT")}/{I["gasEff"]},0)+IF(AND({x("svS")}="gas",{x("phS")}=0),N({x("mS")})*{x("np")}/{x("rhoS")}*{x("dpS")}/{I["gasEff"]},0))', "n1", "Volume flow × pressure drop / compressor efficiency"),
        ("sec", "Comparison with Exchanger Sizing (difference)"),
        ("x_F", "F correction", "", lambda a, x: f'{x("F")}-{a(19)}', "n5", ""),
        ("x_A", "Area required", "m²", lambda a, x: f'{x("areq")}-{a(20)}', "n5", ""),
        ("x_R", "Area at the calculated U", "m²", lambda a, x: f'IF({x("coil")}=1,0,{x("ar")}-{a(21)})', "n5", ""),
        ("x_I", "Area installed", "m²", lambda a, x: f'{x("ainst")}-{a(26)}', "n5", ""),
        ("x_C", "Cost if bought new", "$", lambda a, x: f'{x("cost")}-{a(27)}', "n2", ""),
    ]

    def rho_(x, sd):
        hot_ = f'{x("ht")}=1' if sd == "T" else f'{x("ht")}=0'
        t_ = f'IF({hot_},({x("thi")}+{x("tho")})/2,({x("tci")}+{x("tco")})/2)'
        p_ = f'IF({hot_},IF({x("oil")}=1,{I["p_OIL"]},{look(x, SC["p"], "hot")}),{look(x, SC["p"], "cold")})'
        return f'IF({x("sv" + sd)}="gas",({p_}+101.3)*{I["gas_mw"]}/({I["gas_z"]}*8.314*({t_}+273.15)),{prop(x("sv" + sd), "rho")})'

    rr = base
    for row_ in rows:
        if row_[0] == "sec":
            if rr > base:
                rr += 1
            rr += 1
            continue
        X[row_[0]] = rr
        rr += 1
    end = rr - 1
    rr = base
    for row_ in rows:
        if row_[0] == "sec":
            if rr > base:
                rr += 1
            hx.section(rr, row_[1], 2, last, note="Method and reference" if rr == base else None)
            rr += 1
            continue
        k_, lab_, unit, fn, fmt, method = row_
        key = k_ in ("areq", "ainst", "chg", "feas", "okA", "id")
        hx.put(rr, 2, lab_, "label", bold=key)
        hx.put(rr, 3, unit, "note", align="center")
        hx.put(rr, last, method, "note", indent=1)
        for i in range(HXN):
            L_ = CL(4 + i)
            sr_ = lambda k_: f"'Exchanger Sizing'!${SELC[k_]}${SELROW[(opt, 0)]}:${SELC[k_]}${SELROW[(opt, NMX - 1)]}"
            SRC = {1: "hot", 2: "cold", 3: "q", 4: "thi", 5: "tho", 6: "tci", 7: "tco", 8: "iso", 9: "oil", 10: "ht", 11: "ns", 12: "np", 13: "sid", 14: "nt", 15: "bs", 18: "coil", 19: "F", 20: "areq", 21: "ar", 26: "ainst", 27: "cost"}
            pos_ = f"{L_}${X['pos']}"
            a = lambda j, pos_=pos_: (f"INDEX({ncol('Status')},{pos_})" if j == 16 else f"INDEX({MT[opt]['col']('L')},{pos_})" if j == 17 else f"INDEX({sr_(SRC[j])},{pos_})")
            x = lambda q_, L_=L_: f"{L_}${X[q_]}"
            if k_ == "id":
                f_ = f'=IF({x("pos")}=0,"","E-{i + 1:02d}")'
            elif k_ == "pos":
                f_ = f'=IFERROR(MATCH("E-{i + 1:02d}",{MT[opt]["col"]("B")},0),0)'
            else:
                f_ = f'=IF({x("id")}="","",{fn(a, x)})'
            link_ = False
            c_ = hx.put(rr, 4 + i, f_, "link" if link_ else "calc", "flag" if fmt == "chk" else fmt, bold=key, align="center" if fmt == "chk" else "right")
            if k_ in ("hotn", "coldn", "status"):
                c_.alignment = Alignment(horizontal="right", vertical="top", wrap_text=True)
        if k_ in ("hotn", "coldn"):
            hx.ws.row_dimensions[rr].height = 38
        if k_ == "status":
            hx.ws.row_dimensions[rr].height = 26
        for cc in range(2, last + 1):
            hx.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
        if fmt == "chk":
            hx.check_format(f"D{rr}:{CL(3 + HXN)}{rr}")
        rr += 1
    for k_ in ("id",):
        for cc in range(2, last):
            c = hx.ws.cell(row=X[k_], column=cc)
            c.fill = fill(LGREY)
            c.border = Border(bottom=thick)
    for k_ in ("areq", "ainst", "chg"):
        for cc in range(2, last):
            hx.ws.cell(row=X[k_], column=cc).fill = fill("D9E1F2")
    rng_ = lambda k_: f"$D${X[k_]}:${CL(3 + HXN)}${X[k_]}"
    fade(hx.ws, f"D{X['pos']}:{CL(3 + HXN)}{X['pos']}", f"D${X['pos']}=0")
    t0 = end + 3
    hx.section(t0 - 1, "Totals and checks", 2, last)
    share = f"{A('inletPct')}/100"
    tots = [("dpkw", "Compression power charged, winter heater duty counted for its season only", "kW", f'=SUMIFS({rng_("dpkw")},{rng_("cold")},"<>C5")+SUMIFS({rng_("dpkw")},{rng_("cold")},"C5")*{share}', "n1"),
            ("fail", "Exchangers failing any check", "count", f'=COUNTIF({rng_("feas")},0)+COUNTIF({rng_("okT")},0)+COUNTIF({rng_("okS")},0)+COUNTIF({rng_("okA")},0)', "int"),
            ("bal", "Largest heat-balance gap, either side", "kW", "=MAX(" + ",".join(f"MAX({rng_(k_)}),-MIN({rng_(k_)})" for k_ in ("balh", "balc")) + ")", "n3"),
            ("diff", "Largest difference from Exchanger Sizing, all rows above", "", "=MAX(" + ",".join(f"MAX({rng_(k_)}),-MIN({rng_(k_)})" for k_ in ("x_F", "x_A", "x_R", "x_I", "x_C")) + ")", "n5")]
    out = {"rows": X, "last": last}
    for i, (k_, lab_, unit, f_, fmt) in enumerate(tots):
        hx.put(t0 + i, 2, lab_, "label", bold=True)
        hx.ws.cell(row=t0 + i, column=2).alignment = Alignment(wrap_text=False)
        hx.put(t0 + i, 3, "", "note")
        hx.put(t0 + i, 8, f_, "calc", fmt, bold=True)
        hx.put(t0 + i, 9, unit, "note")
        out[k_] = hx.ref(t0 + i, 8)
    stop = t0 + len(tots) - 1
    if opt == "S1":
        hx.ws.row_dimensions.group(top + 1, stop, outline_level=1, hidden=True)
        hx.ws.sheet_properties.outlinePr.summaryBelow = False
        hx.footnotes(stop + 2, ["The reboiler is a horizontal thermosyphon with oil in the tubes.",
                                "Film coefficients on boiling and condensing sides are design values.",
                                "Glycol flow is laminar, so its coefficient is low. A plate or double-pipe unit is common in this service."],
                     "Kern, Process Heat Transfer (1950); Bowman, Mueller and Nagle (1940); Gnielinski (1976); Sieder and Tate (1936); TEMA Standards; Turton et al., 4th ed., Appendix A.", c2=last)
    else:
        assert stop == HX_TOP["S1"] - 2, stop
    out["top"], out["stop"] = top, stop
    if opt == "S1":
        hx.ws.freeze_panes = "D5"
    HX[opt] = out


for o in ["S1", "S2"]:
    hx_sheet(o)

# ====================================================================================== Mech
# Metal for the S2 exchangers: pressures, thicknesses, tubesheet, bundle and nozzles. The CAD drawings use the same rules.
me = S["Mechanical"]
MC_, PT_ = K["MECH"], K["PIPE"]
ml_ = 4 + HXN                                    # notes column
for c, w in [(2, 50), (3, 12)] + [(4 + i, 14) for i in range(HXN)] + [(ml_, 84)]:
    me.ws.column_dimensions[CL(c)].width = w
me.title("Mechanical Sizing, S2 Exchangers", None, ml_, units="mm, kPag, °C")
MI = {}
me.section(5, "Design basis", 2, ml_)
for i, (k_, lab_, v_, u_, fm_, nt_) in enumerate([
        ("S", "Allowable stress", MC_["S"], "MPa", "n0", "SA-516 Gr. 70N to 260 °C, ASME BPVC II-D Table 1A (20 ksi)"), ("E", "Joint efficiency", MC_["E"], "", "n2", "Full radiography, usual for sour service"),
        ("CA", "Corrosion allowance", MC_["CA"], "mm", "n1", "TEMA class R, 1/8 in."), ("dT", "Added to the hottest operating temperature", MC_["dTdesign"], "°C", "n0", "50 °F; model assumption"),
        ("rup", "Low-pressure side, least share of the high-pressure side", MC_["rupture"], "", "n3", "10/13 rule, API 521 tube-rupture case"),
        ("rvL", "Nozzle ρv² limit, liquids", MC_["rv2Liquid"], "kg/m·s²", "n0", "TEMA RCB-4.61: no impingement plate needed below this"), ("rvB", "Nozzle ρv² limit, liquid at its boiling point", MC_["rv2Boiling"], "kg/m·s²", "n0", "TEMA RCB-4.61"),
        ("rvG", "Nozzle ρv² limit, gas", MC_["rv2Gas"], "kg/m·s²", "n0", "TEMA RCB-4.62 entrance limit, with an impingement plate on the shell inlet"), ("rvR", "Nozzle ρv² limit, vapour and liquid return", MC_["rv2Return"], "kg/m·s²", "n0", "Kept low so the thermosyphon circulates; design choice"),
        ("x", "Vapour leaving a thermosyphon reboiler, mass share", MC_["vapFrac"], "", "pct0", "Design choice; typical range 10 to 25 %"), ("lat", "Latent heat of water at 120 °C", MC_["latent"], "kJ/kg", "n0", "Steam tables, rounded"),
        ("rhoV", "Steam density at 121 °C, saturated", 1.13, "kg/m³", "n2", "Steam tables"), ("hotL", "Amine density at the boiling point over the density on Assumptions", 0.94, "", "n2", "Water density ratio, 121 to 80 °C, rounded"),
        ("span", "Longest unsupported tube span", MC_["unsupported"], "mm", "n0", "TEMA R-4.52, 3/4 in. steel tubes")]):
    rr = 6 + i
    me.put(rr, 2, lab_, "label")
    me.put(rr, 3, u_, "note")
    me.put(rr, 4, v_, "input", fm_)
    me.put(rr, ml_, nt_, "note")
    MI[k_] = f"$D${rr}"
mr0 = 6 + 14 + 2
TUBE_ROWS, TUBE_COLS, GRID0 = 23, 41, 8                                   # half of the tube grid, big enough for a 39 in. shell: raw data beside the sizing trials
hy.section(GRID0 - 2, "Tube positions (mm)", 30, 32)
hy.heads(GRID0 - 1, 30, ["Across", "Up", "From the centre"], num=True)
hy.ws.column_dimensions["AC"].width = 3
hy.ws.column_dimensions["AF"].width = 14
for j in range(TUBE_ROWS):
    for k in range(TUBE_COLS):
        rr = GRID0 + j * TUBE_COLS + k
        for c, f_, fm in ((30, f"={k - TUBE_COLS // 2 + (0.5 if j % 2 else 0)}*{I['pitchT']}*1000", "0.0"), (31, f"=({I['tubeOd']}*1000+16)/2+{j}*{I['pitchT']}*1000*SQRT(3)/2", "0.0"), (32, f"=SQRT(AD{rr}^2+AE{rr}^2)+ROW()*10^-7", "0.0000")):
            x_ = hy.ws.cell(row=rr, column=c, value=f_)
            x_.number_format, x_.font = fm, font(size=8)
TUBE_R = f"'Sizing Trials'!$AF${GRID0}:$AF${GRID0 + TUBE_ROWS * TUBE_COLS - 1}"
# standard tables sit under the calculation; their rows are fixed first
HXR = HX["S2"]["rows"]
MROWS = []
_n = lambda *a: MROWS.append(a)
SVC_RHO = lambda sv, p_, t_: f'IF({sv}="gas",({p_}+101.3)*{I["gas_mw"]}/({I["gas_z"]}*8.314*({t_}+273.15)),{prop(sv, "rho")})'
_n("sec", "Design conditions")
_n("id", "Exchanger", "", None, None, "Tags from Stream Matches")
_n("name", "Cold side", "", lambda h, x: h("coldn"), None, "")
_n("st", "Status", "", lambda h, x: h("status"), None, "Existing exchangers are shown for reference; only new ones are drawn")
_n("ID", "Shell inside diameter", "mm", lambda h, x: f'{h("sid")}*25.4', "n1", "Data Sheets")
_n("nt", "Tubes per shell", "", lambda h, x: h("nt"), "int", "")
_n("boil", "Boiling on the shell side (1 = yes)", "", lambda h, x: h("boil"), "int", "")
_n("oT", "Tube side, operating pressure", "kPag", lambda h, x: f'IF({h("ht")}=1,IF({h("oil")}=1,{I["p_OIL"]},INDEX({SC["p"]},MATCH({h("hot")},{SC["id"]},0))),INDEX({SC["p"]},MATCH({h("cold")},{SC["id"]},0)))', "n0", "Stream Table; the higher pressure goes in the tubes")
_n("oS", "Shell side, operating pressure", "kPag", lambda h, x: f'IF({h("ht")}=1,INDEX({SC["p"]},MATCH({h("cold")},{SC["id"]},0)),IF({h("oil")}=1,{I["p_OIL"]},INDEX({SC["p"]},MATCH({h("hot")},{SC["id"]},0))))', "n0", "Sets the gas density at the nozzles")
_n("pT0", "Tube side, process design pressure", "kPag", lambda h, x: f'IF({h("ht")}=1,IF({h("oil")}=1,{I["p_OIL"]},INDEX({SC["pd"]},MATCH({h("hot")},{SC["id"]},0))),INDEX({SC["pd"]},MATCH({h("cold")},{SC["id"]},0)))', "n0", "Operating pressure plus the margin on gas")
_n("pS0", "Shell side, process design pressure", "kPag", lambda h, x: f'IF({h("ht")}=1,INDEX({SC["pd"]},MATCH({h("cold")},{SC["id"]},0)),IF({h("oil")}=1,{I["p_OIL"]},INDEX({SC["pd"]},MATCH({h("hot")},{SC["id"]},0))))', "n0", "")
_n("pT", "Tube side, design pressure used", "kPag", lambda h, x: f'CEILING(MAX({x("pT0")},{MI["rup"]}*{x("pS0")})-0.000001,10)', "n0", "Raised to 10/13 of the other side where that is higher")
_n("pS", "Shell side, design pressure used", "kPag", lambda h, x: f'CEILING(MAX({x("pS0")},{MI["rup"]}*{x("pT0")})-0.000001,10)', "n0", "")
_n("tD", "Design temperature", "°C", lambda h, x: f'CEILING(MAX({h("thi")},{h("tho")},{h("tci")},{h("tco")})+{MI["dT"]}-0.000001,5)', "n0", "Hottest stream temperature plus the margin")
_n("k", "Position in the flange rating table", "", lambda h, x: f'MATCH({x("tD")},{{RT}},1)', "int", "")
_n("cT", "Flange class, tube side", "", lambda h, x: "{CLS:pT}", "int", "Lowest ASME B16.5 class (Group 1.1) that holds the design pressure at the design temperature")
_n("cS", "Flange class, shell side", "", lambda h, x: "{CLS:pS}", "int", "")
_n("sec", "Shell, channel and heads")
_n("tmin", "TEMA minimum thickness", "mm", lambda h, x: f'INDEX({{TMt}},MATCH({h("sid")},{{TMd}},1))', "n1", "TEMA Table R-3.13, carbon steel")
for k_, lab_, p_ in (("sh", "Shell", "pS"), ("ch", "Channel", "pT")):
    _n(k_ + "c", lab_ + ", calculated", "mm", lambda h, x, p_=p_: f'{x(p_)}/1000*({x("ID")}/2+{MI["CA"]})/({MI["S"]}*{MI["E"]}-0.6*{x(p_)}/1000)', "n2", "UG-27(c)(1): t = P R / (S E − 0.6 P), corroded radius" if k_ == "sh" else "")
    _n(k_, lab_ + ", plate used", "mm", lambda h, x, k_=k_: f'INDEX({{PL}},1+COUNTIF({{PL}},"<"&(MAX({x(k_ + "c")}+{MI["CA"]},{x("tmin")})-0.000001)))', "n1", "Next standard plate over the calculated thickness plus corrosion" if k_ == "sh" else "")
for k_, lab_, p_ in (("cv", "Shell cover head", "pS"), ("bh", "Bonnet head", "pT")):
    _n(k_ + "c", lab_ + ", calculated", "mm", lambda h, x, p_=p_: f'{x(p_)}/1000*({x("ID")}+2*{MI["CA"]})/(2*{MI["S"]}*{MI["E"]}-0.2*{x(p_)}/1000)', "n2", "UG-32, 2:1 ellipsoidal: t = P D / (2 S E − 0.2 P)" if k_ == "cv" else "")
    _n(k_, lab_ + ", plate used", "mm", lambda h, x, k_=k_: f'INDEX({{PL}},1+COUNTIF({{PL}},"<"&(MAX({x(k_ + "c")}+{MI["CA"]},{x("tmin")})-0.000001)))', "n1", "")
_n("sec", "Tubesheet")
_n("eta", "Ligament efficiency", "", lambda h, x: f'1-0.907/({I["pitchT"]}/{I["tubeOd"]})^2', "n3", "TEMA RCB-7.132, triangular pitch")
_n("tsc", "Thickness in bending", "mm", lambda h, x: f'({x("ID")}+25)/3*SQRT(MAX({x("pT")},{x("pS")})/1000/({x("eta")}*{MI["S"]}))', "n1", "T = F G / 3 · √(P / (η S)), F = 1, gasket diameter = shell ID + 25 mm")
_n("ts", "Tubesheet used", "mm", lambda h, x: f'CEILING(MAX({x("tsc")},{I["tubeOd"]}*1000)+2*{MI["CA"]}-0.000001,5)', "n0", "Corrosion allowance on both faces, rounded up to 5 mm")
_n("sec", "Bundle")
_n("sp", "Baffle or support-plate spacing", "mm", lambda h, x: f'IF({x("boil")}=1,MIN({x("ID")},{MI["span"]}/2),{h("B")}*1000)', "n0", "Spacing from Data Sheets; support plates every 762 mm or less where the shell side boils")
_n("nb", "Baffles or support plates", "", lambda h, x: f'MAX(1,ROUND({I["tubeL"]}*1000/{x("sp")},0)-1)', "int", "")
_n("eg", "Gap from each tubesheet to the first baffle", "mm", lambda h, x: f'({I["tubeL"]}*1000-2*{x("ts")}-({x("nb")}-1)*{x("sp")})/2', "n0", "")
_n("bt", "Baffle thickness", "mm", lambda h, x: f'INDEX({{BT}},MATCH({h("sid")},{{BTd}},1),IF({x("sp")}<=610,1,IF({x("sp")}<=914,2,3)))', "n1", "After TEMA Table R-4.41")
_n("rn", "Tie rods", "", lambda h, x: f'INDEX({{RDn}},MATCH({h("sid")},{{RDd}},1))', "int", "TEMA Table R-4.71")
_n("rd", "Tie rod diameter", "mm", lambda h, x: f'INDEX({{RDt}},MATCH({h("sid")},{{RDd}},1))', "n1", "")
sv_ = lambda h, side_: h("sv" + side_)
tio = lambda h, side_, io: f'IF({h("ht")}={1 if side_ == "T" else 0},{h("thi" if io == "in" else "tho")},{h("tci" if io == "in" else "tco")})'
flow_ = lambda h, x, side_: f'IF(AND({x("boil")}=1,"{side_}"="S"),{h("q")}/{MI["lat"]}/{MI["x"]}/{h("np")},{h("m" + side_)})'
for tag_, side_, io, lab_ in (("S1", "S", "in", "Shell in"), ("S2", "S", "out", "Shell out"), ("S3", "S", "out", "Shell out, second return (boiling only)"), ("T1", "T", "in", "Tubes in"), ("T2", "T", "out", "Tubes out")):
    P_ = "p" + side_
    _n("sec", f"Nozzle {tag_}: {lab_.lower()}")
    only = (lambda e, tag_=tag_: (lambda h, x: f'IF({x("boil")}=1,{e(h, x)},"")')) if tag_ == "S3" else (lambda e: e)
    _n(tag_ + "m", "Flow", "kg/s", only(lambda h, x, side_=side_, tag_=tag_: flow_(h, x, side_) if tag_ not in ("S2", "S3") else f'{flow_(h, x, side_)}/IF({x("boil")}=1,2,1)'), "n2", "Per shell. A boiling side carries steam made / vapour share" if tag_ == "S1" else "")
    _n(tag_ + "r", "Density", "kg/m³", only(lambda h, x, side_=side_, io=io, P_=P_: f'IF(AND({x("boil")}=1,"{side_}"="S"),' + (f'{I["amine_rho"]}*{MI["hotL"]}' if io == "in" else f'1/({MI["x"]}/{MI["rhoV"]}+(1-{MI["x"]})/({I["amine_rho"]}*{MI["hotL"]}))') + f',{SVC_RHO(sv_(h, side_), x("o" + side_), tio(h, side_, io))})'), "n1", "")
    _n(tag_ + "l", "ρv² limit", "kg/m·s²", only(lambda h, x, side_=side_, io=io: f'IF(AND({x("boil")}=1,"{side_}"="S"),{MI["rvB"] if io == "in" else MI["rvR"]},IF({sv_(h, side_)}="gas",{MI["rvG"]},{MI["rvL"]}))'), "n0", "")
    _n(tag_ + "i", "Bore needed", "mm", only(lambda h, x, t=tag_: f'SQRT(4*{x(t + "m")}/(PI()*SQRT({x(t + "l")}*{x(t + "r")})))*1000'), "n0", "From ṁ = ρ v A with v at the limit" if tag_ == "S1" else "")
    _n(tag_ + "n", "Nominal pipe size", "in", only(lambda h, x, t=tag_, P_=P_: f'INDEX({{PN}},MIN({len(PT_)},1+IF({x(P_)}>2000,COUNTIF({{PH}},"<"&{x(t + "i")}),COUNTIF({{PS}},"<"&{x(t + "i")}))))'), "int", "Standard wall to 2,000 kPag, schedule 80 above (ASME B36.10M)" if tag_ == "S1" else "")
    _n(tag_ + "v", "Velocity", "m/s", only(lambda h, x, t=tag_, P_=P_: f'{x(t + "m")}/({x(t + "r")}*PI()/4*(IF({x(P_)}>2000,INDEX({{PH}},MATCH({x(t + "n")},{{PN}},0)),INDEX({{PS}},MATCH({x(t + "n")},{{PN}},0)))/1000)^2)'), "n1", "")
    _n(tag_ + "k", "Within the limit", "", only(lambda h, x, t=tag_: f'IF({x(t + "r")}*{x(t + "v")}^2<={x(t + "l")}*1.001,1,0)'), "chk", "")
_n("sec", "Outline and weight, for the drawings")
_up = lambda e, k_: f"CEILING({e}-0.000001,{k_})"
_n("otl", "Diameter over the tubes", "mm", lambda h, x: f"2*SMALL({TUBE_R},{x('nt')}/2)+{I['tubeOd']}*1000", "n0", "Tubes fill the triangular grid outwards from the centre, with a lane for the pass partition (Sizing Trials)")
for s_, p_, lab_ in (("S", "pS", "Shell"), ("T", "pT", "Channel")):
    _n("f" + s_ + "t", lab_ + " body flange, thickness", "mm", lambda h, x, p_=p_: _up(f"MAX(45,0.8*{x('ID')}*SQRT({x(p_)}/1000/{MI['S']}))", 5), "n0", "Outline proportion, not a flange design" if s_ == "S" else "")
    _n("f" + s_ + "w", lab_ + " body flange, width", "mm", lambda h, x, p_=p_: _up(f"55+0.035*{x('ID')}+18*SQRT({x(p_)}/1000)", 5), "n0", "")
for t_ in ("S1", "S2", "S3", "T1", "T2"):
    only = (lambda e: (lambda h, x: f'IF({x("boil")}=1,{e(h, x)},0)')) if t_ == "S3" else (lambda e: e)
    _n(t_ + "o", f"Nozzle {t_}, outside diameter", "mm", only(lambda h, x, t_=t_: f"INDEX({{PO}},MATCH({x(t_ + 'n')},{{PN}},0))"), "n1", "ASME B36.10M" if t_ == "S1" else "")
    c_ = "cT" if t_[0] == "T" else "cS"
    _n(t_ + "F", f"Nozzle {t_}, flange diameter", "mm", only(lambda h, x, t_=t_, c_=c_: f"INDEX({{FO}},MATCH({x(t_ + 'n')},{{FN}},0),MATCH(MIN(1500,{x(c_)}),{{FC}},0))"), "n0", "ASME B16.5 weld neck" if t_ == "S1" else "")
    _n(t_ + "G", f"Nozzle {t_}, flange thickness", "mm", only(lambda h, x, t_=t_, c_=c_: f"INDEX({{FT}},MATCH({x(t_ + 'n')},{{FN}},0),MATCH(MIN(1500,{x(c_)}),{{FC}},0))"), "n1", "")
_n("chL", "Channel length", "mm", lambda h, x: _up(f"MAX({x('T1o')},{x('T2o')})+220+{x('fTt')}", 10), "n0", "Room for the nozzles and the body flange")
_n("rev", "Shell cover, straight length", "mm", lambda h, x: _up(f"0.45*{x('ID')}+60", 10), "n0", "")
_n("cov", "Shell cover inside diameter", "mm", lambda h, x: f"{x('ID')}+1.1*{x('fSw')}", "n0", "Clears the floating head")
_n("xR", "Tubesheet face to the end of the shell", "mm", lambda h, x: f"{I['tubeL']}*1000+40", "n0", "")
_n("x0", "Left end of the drawing", "mm", lambda h, x: f"-{x('chL')}-{x('ID')}/4-38-{x('bh')}", "n0", "Measured from the face of the fixed tubesheet")
_n("x1", "Right end of the drawing", "mm", lambda h, x: f"{x('xR')}+{x('rev')}+{x('cov')}/4+{x('cv')}", "n0", "")
_n("len", "Overall length", "mm", lambda h, x: f"{x('x1')}-{x('x0')}", "n0", "")
_n("prj", "Nozzle projection from the shell", "mm", lambda h, x: _up(f"MAX({x('S1o')},{x('S2o')},{x('S3o')},{x('T1o')},{x('T2o')})*0.35+230", 10), "n0", "")
_n("sda", "Tubesheet to the first saddle", "mm", lambda h, x: _up(f"0.2*{I['tubeL']}*1000", 50), "n0", "")
_n("sdh", "Centre line to the saddle base", "mm", lambda h, x: _up(f"({x('ID')}+2*{x('sh')})/2+{x('prj')}+75", 25), "n0", "")
_n("sdl", "Saddle width across the shell", "mm", lambda h, x: _up(f"0.87*({x('ID')}+2*{x('sh')})", 10), "n0", "")
_KG = "7850/10^9"
_n("kT", "Weight: tubes", "kg", lambda h, x: f"{x('nt')}*PI()*({I['tubeOd']}*1000-{MC_['tubeWall']})*{MC_['tubeWall']}*{I['tubeL']}*1000*{_KG}", "n0", "Steel at 7,850 kg/m³")
_n("kS", "Weight: shell", "kg", lambda h, x: f"PI()*({x('ID')}+{x('sh')})*{x('sh')}*{x('xR')}*{_KG}", "n0", "")
_n("kC", "Weight: channel and bonnet head", "kg", lambda h, x: f"(PI()*({x('ID')}+{x('ch')})*{x('ch')}*{x('chL')}+1.084*{x('ID')}^2*{x('bh')})*{_KG}", "n0", "")
_n("kV", "Weight: shell cover", "kg", lambda h, x: f"(PI()*({x('cov')}+{x('cv')})*{x('cv')}*{x('rev')}+1.084*{x('cov')}^2*{x('cv')})*{_KG}", "n0", "")
_n("kP", "Weight: tubesheets", "kg", lambda h, x: f"PI()/2*({x('ID')}+60)^2*{x('ts')}*(1-0.9*{x('nt')}*({I['tubeOd']}*1000)^2/{x('otl')}^2)*{_KG}", "n0", "")
_n("kB", "Weight: baffles or support plates", "kg", lambda h, x: f"{x('nb')}*PI()/4*{x('ID')}^2*0.75*{x('bt')}*(1-{x('nt')}*({I['tubeOd']}*1000)^2/{x('otl')}^2)*{_KG}", "n0", "")
_n("kF", "Weight: body flanges", "kg", lambda h, x: f"PI()/2*((({x('ID')}+2*{x('sh')}+2*{x('fSw')})^2-{x('ID')}^2)*{x('fSt')}+(({x('ID')}+2*{x('ch')}+2*{x('fTw')})^2-{x('ID')}^2)*{x('fTt')})*{_KG}", "n0", "")
_n("dry", "Weight empty, one shell", "kg", lambda h, x: "1.12*(" + "+".join(x(k_) for k_ in ("kT", "kS", "kC", "kV", "kP", "kB", "kF")) + ")", "n0", "12 % added for nozzles, saddles, bolts and the floating head")
_n("wet", "Weight full of water, one shell", "kg", lambda h, x: f"{x('dry')}+1000*((PI()/4*{x('ID')}^2*({x('xR')}+{x('chL')})+PI()/4*{x('cov')}^2*{x('rev')}+0.1309*({x('ID')}^3+{x('cov')}^3))/10^9-({x('kT')}+{x('kP')}+{x('kB')})/7850)", "n0", "For the foundation")
# row numbers, then tables under them
MX, rr = {}, mr0
for row_ in MROWS:
    if row_[0] == "sec":
        rr += 1 if rr > mr0 else 0
        rr += 1
        continue
    MX[row_[0]] = rr
    rr += 1
tb0 = rr + 3
TB = {}
me.section(tb0 - 1, "Standard tables", 2, ml_)
me.heads(tb0, 2, ["Pipe (ASME B36.10M)", "NPS", "OD, mm", "STD wall", "Sch. 80 wall", "STD bore", "Sch. 80 bore"])
for i, (nps, od_, w1, w2) in enumerate(PT_):
    rr = tb0 + 1 + i
    for c, v_, fm_ in ((3, nps, "int"), (4, od_, "n1"), (5, w1, "n2"), (6, w2, "n2")):
        me.put(rr, c, v_, "const", fm_)
    me.put(rr, 7, f"=D{rr}-2*E{rr}", "calc", "n1")
    me.put(rr, 8, f"=D{rr}-2*F{rr}", "calc", "n1")
p1_ = tb0 + len(PT_)
TB.update(PO=f"$D${tb0 + 1}:$D${p1_}", PN=f"$C${tb0 + 1}:$C${p1_}", PS=f"$G${tb0 + 1}:$G${p1_}", PH=f"$H${tb0 + 1}:$H${p1_}")
fr0 = p1_ + 2
me.heads(fr0, 2, ["Flange rating, bar (ASME B16.5, Group 1.1)", "Class"] + [f"at {t_} °C" for t_ in K["RATING_T"][:6]])
RTc = K["RATING_T"][:6]                           # to 250 °C, above every design temperature here
for j, t_ in enumerate(RTc):
    me.put(fr0 + 1, 4 + j, t_, "const", "n0")
me.put(fr0 + 1, 2, "Temperature, °C", "label")
CLSN = sorted(int(c_) for c_ in K["RATING"])
for i, c_ in enumerate(CLSN):
    rr = fr0 + 2 + i
    me.put(rr, 3, c_, "const", "int")
    for j in range(len(RTc)):
        me.put(rr, 4 + j, K["RATING"][str(c_)][j], "const", "n1")
TB["RT"] = f"$D${fr0 + 1}:${CL(3 + len(RTc))}${fr0 + 1}"
pt0 = fr0 + 2 + len(CLSN) + 1
me.heads(pt0, 2, ["Standard plate", "mm"])
for i, v_ in enumerate(K["PLATE"]):
    me.put(pt0 + 1 + i, 3, v_, "const", "n1")
TB["PL"] = f"$C${pt0 + 1}:$C${pt0 + len(K['PLATE'])}"
me.heads(pt0, 5, ["Shell from, in", "TEMA min., mm"])
for i, (d_, t_) in enumerate(((0, 7.8), (10.01, 8.4), (13, 9.5), (30, 11.1), (40, 12.7))):
    me.put(pt0 + 1 + i, 5, d_, "const", "n1")
    me.put(pt0 + 1 + i, 6, t_, "const", "n1")
TB.update(TMd=f"$E${pt0 + 1}:$E${pt0 + 5}", TMt=f"$F${pt0 + 1}:$F${pt0 + 5}")
r_ = pt0 + 8
me.heads(r_, 5, ["Shell from, in", "Tie rods", "Diameter, mm"])
for i, v3 in enumerate(((0, 4, 9.5), (15.26, 6, 9.5), (28, 6, 12.7), (34, 8, 12.7))):
    for j, (v_, fm_) in enumerate(zip(v3, ("n2", "int", "n1"))):
        me.put(r_ + 1 + i, 5 + j, v_, "const", fm_)
TB.update(RDd=f"$E${r_ + 1}:$E${r_ + 4}", RDn=f"$F${r_ + 1}:$F${r_ + 4}", RDt=f"$G${r_ + 1}:$G${r_ + 4}")
r_ += 7
me.heads(r_, 5, ["Shell from, in", "Baffle, span to 610", "to 914 mm", "over 914 mm"], height=24)
for i, v4 in enumerate(((0, 4.8, 6.4, 9.5), (15, 6.4, 9.5, 9.5), (29, 7.9, 9.5, 12.7))):
    for j, v_ in enumerate(v4):
        me.put(r_ + 1 + i, 5 + j, v_, "const", "n1")
TB.update(BTd=f"$E${r_ + 1}:$E${r_ + 3}", BT=f"$F${r_ + 1}:$H${r_ + 3}")
r_ = max(r_ + 5, pt0 + len(K["PLATE"]) + 3)
FLC = sorted(int(c_) for c_ in K["FLANGE"])
for t_, (key_, lab_) in enumerate((("FO", "Weld-neck flange diameter, mm (ASME B16.5)"), ("FT", "Weld-neck flange thickness, mm"))):
    me.heads(r_, 2, [lab_, "NPS"] + [f"Class {c_}" for c_ in FLC])
    for j, c_ in enumerate(FLC):
        me.put(r_ + 1, 4 + j, c_, "const", "int")
    for i, (nps, *_r) in enumerate(PT_):
        me.put(r_ + 2 + i, 3, nps, "const", "int")
        for j, c_ in enumerate(FLC):
            me.put(r_ + 2 + i, 4 + j, K["FLANGE"][str(c_)][str(nps)][t_], "const", "n1")
    TB[key_] = f"$D${r_ + 2}:${CL(3 + len(FLC))}${r_ + 1 + len(PT_)}"
    TB["FC"], TB["FN"] = f"$D${r_ + 1}:${CL(3 + len(FLC))}${r_ + 1}", f"$C${r_ + 2}:$C${r_ + 1 + len(PT_)}"
    r_ += len(PT_) + 3
# the calculation
rr = mr0
sect = 0
for row_ in MROWS:
    if row_[0] == "sec":
        rr += 1 if rr > mr0 else 0
        me.section(rr, row_[1], 2, ml_)
        rr += 1
        continue
    k_, lab_, unit, fn, fmt, note_ = row_
    me.put(rr, 2, lab_, "label", bold=k_ in ("id", "sh", "ts", "ch"))
    me.put(rr, 3, unit, "note")
    for i in range(HXN):
        c_ = CL(4 + i)
        h = lambda k2: f"'Data Sheets'!${c_}${HXR[k2]}"
        x = lambda k2: f"{c_}${MX[k2]}"
        if k_ == "id":
            f_ = f"=IF({h('id')}=\"\",\"\",IF({h('coil')}=1,\"\",{h('id')}))"
        else:
            e_ = fn(h, x)
            if e_.startswith("{CLS:"):
                p_ = x(e_[5:-1])
                bar = lambda n_: f"(INDEX($D${fr0 + 2 + n_}:$I${fr0 + 2 + n_},{x('k')})+(INDEX($D${fr0 + 2 + n_}:$I${fr0 + 2 + n_},MIN(6,{x('k')}+1))-INDEX($D${fr0 + 2 + n_}:$I${fr0 + 2 + n_},{x('k')}))*({x('tD')}-INDEX({TB['RT']},{x('k')}))/MAX(1,INDEX({TB['RT']},MIN(6,{x('k')}+1))-INDEX({TB['RT']},{x('k')})))"
                e_ = "".join(f"IF({bar(n_)}*100>={p_},{cl_}," for n_, cl_ in enumerate(CLSN)) + "2500" + ")" * len(CLSN)
            for t_, a_ in TB.items():
                e_ = e_.replace("{" + t_ + "}", a_)
            f_ = f"=IF({x('id')}=\"\",\"\",{e_})"
        me.put(rr, 4 + i, f_, "calc", "flag" if fmt == "chk" else fmt, bold=k_ in ("id", "sh", "ts", "ch"), align="center" if fmt == "chk" else "right", wrap=k_ in ("name", "st"))
    if k_ in ("name", "st"):
        me.ws.row_dimensions[rr].height = 38
    if note_:
        me.put(rr, ml_, note_, "note")
    for cc in range(2, ml_ + 1):
        me.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    if fmt == "chk":
        me.check_format(f"D{rr}:{CL(3 + HXN)}{rr}")
    rr += 1
for k_ in ("sh", "ch", "ts"):
    for cc in range(2, ml_):
        me.ws.cell(row=MX[k_], column=cc).fill = fill("D9E1F2")
for k_ in ("id",):
    for cc in range(2, ml_):
        me.ws.cell(row=MX[k_], column=cc).fill = fill(LGREY)
me.ws.freeze_panes = f"D{5}"
_mr = lambda k_: f"'Mechanical'!$D${MX[k_]}:${CL(3 + HXN)}${MX[k_]}"
ME = {"bad": "+".join(f"COUNTIF({_mr(t_ + 'k')},0)" for t_ in ("S1", "S2", "S3", "T1", "T2")), "gap": f"MIN({_mr('eg')})"}
_mc = lambda cold_, k_: f"IFERROR(INDEX({_mr(k_)},MATCH(\"{cold_}\",'Data Sheets'!$D${HXR['cold']}:${CL(3 + HXN)}${HXR['cold']},0)),0)"
ME["C2"], ME["C5"] = (lambda k_: _mc("C2", k_)), (lambda k_: _mc("C5", k_))

# ====================================================================================== Capex
cx = S["Capital Cost"]
CAPEX, UNITS_X, CXR = fin_tabs.capital(globals())

# ====================================================================================== Cash flows
CF = {}
T0COL = fin_tabs.T0COL                 # column F = year 0
for o in ["S1", "S2", "S4"]:
    CF[o] = fin_tabs.dcf(globals(), o)
for o in ["S1", "S2", "S4"]:
    for k_, nmk in [("npv", "NPV"), ("irr", "IRR"), ("payback", "PB")]:
        sh, cell = CF[o][k_].split("!")
        rr_, cc_ = int(cell.split("$")[2]), 4
        name(f"Out_{nmk}_{o}", "DCF", rr_, cc_)

# ====================================================================================== Sensitivity
se = S["Sensitivity"]
for c, w in zip("BCDEFGHIJKLMNO", [42, 12, 12, 12, 12, 12, 12, 3, 44, 13, 13, 14, 14, 14]):
    se.ws.column_dimensions[c].width = w
se.title("Sensitivity Analysis", None, 15, units="CAD $, except where noted")
se.section(5, "NPV components", 2, 8)
pick = lambda k_: f"=CHOOSE(MATCH(Sel_Option,{{\"S1\",\"S2\",\"S4\"}},0),{CF['S1'][k_]},{CF['S2'][k_]},{CF['S4'][k_]})"
comp = [("opt", "Option", "=Sel_Option", None), ("npv", "NPV, live case", pick("npv"), "usd"), ("pvgj", "PV of fuel GJ per $1/GJ", pick("pvgj"), "n0"),
        ("pvc100", "PV of carbon saving at 100 % realized", pick("pvcarbon100"), "usd"), ("pvp", "PV of power saving", pick("pvpower"), "usd"),
        ("kcap", "NPV per $ of capital", pick("kcap"), "n4"), ("cap", "Capital, live case", f"=CHOOSE(MATCH(Sel_Option,{{\"S1\",\"S2\",\"S4\"}},0),{CAPEX['S1']},{CAPEX['S2']},{CAPEX['S4']})", "usd"),
        ("tax", "Tax rate applied", f"={I['tax']}*Sw_Tax", "pct"), ("gas", "Gas price, live", "=Live_Gas", "usd2"), ("carbon", "Carbon realized, live", "=Live_Carbon", "pct0"),
        ("util", "Utilization, live", "=Live_Util", "pct0"), ("closed", "NPV rebuilt in closed form", None, "usd"), ("diff", "Difference", None, "usd")]
SE = {}
for i, (k_, lab, f_, fmt) in enumerate(comp):
    rr = 6 + i
    se.put(rr, 2, lab, "label", bold=k_ in ("npv", "closed"))
    SE[k_] = f"$C${rr}"
    if f_:
        se.put(rr, 3, f_, "link" if "!" in f_ or "Live" in f_ or "Sel" in f_ else "calc", fmt)


def npv_cf(g, c, u, k):
    """NPV for gas price g, carbon share c, utilization u, capital multiplier k (closed form)."""
    return (f"(1-{SE['tax']})*({u}/{SE['util']})*({g}*{SE['pvgj']}+{c}*Sw_Carbon*{SE['pvc100']}+{SE['pvp']})+{SE['cap']}*{k}*{SE['kcap']}"
            )


se.put(6 + 11, 3, "=" + npv_cf(SE["gas"], SE["carbon"] + "/MAX(Sw_Carbon,1E-9)", SE["util"], "1"), "calc", "usd", bold=True)
se.put(6 + 12, 3, f"={SE['closed']}-{SE['npv']}", "calc", "usd")
# carbon in the closed form: Live_Carbon already includes the switch; divide it back out so the grid can show realized shares directly
# grids are 5 x 5 around the live case, with the live case marked
def grid(r0, c0, title, rowlab, collab, rows_, cols_, rfmt, cfmt, fn, live_r, live_c, c2):
    se.section(r0 - 1, title, c0, c2)
    se.put(r0, c0, f"{rowlab} (down), {collab} (across)", "note")
    for j, v in enumerate(cols_):
        se.put(r0, c0 + 1 + j, v, "const" if not str(v).startswith("=") else "calc", cfmt, bold=True, align="right").border = Border(bottom=thick)
    for i, v in enumerate(rows_):
        rr = r0 + 1 + i
        se.put(rr, c0, v, "const" if not str(v).startswith("=") else "calc", rfmt, bold=True, align="right").border = Border(right=thick)
        for j in range(len(cols_)):
            se.put(rr, c0 + 1 + j, "=" + fn(f"${CL(c0)}{rr}", f"{CL(c0 + 1 + j)}${r0}"), "calc", "m2")
    a_ = f"{CL(c0 + 1)}{r0 + 1}"
    se.ws.conditional_formatting.add(f"{a_}:{CL(c0 + len(cols_))}{r0 + len(rows_)}", FormulaRule(
        formula=[f"AND(ABS(${CL(c0)}{r0 + 1}-{live_r})<0.00001,ABS({CL(c0 + 1)}${r0}-{live_c})<0.00001)"], font=Font(name="Arial", bold=True, color="000000"), fill=fill("BDD7EE"),
        border=Border(left=thick, right=thick, top=thick, bottom=thick)))


se.section(20, "Grid steps", 2, 8)
se.heads(21, 2, ["Step between grid lines", "Gas, $/GJ", "Capital, x", "Utilization", "Discount", "Life, yr"], height=15)
se.put(22, 2, "Change these to widen or tighten the grids", "label")
for j, (v, fmt) in enumerate([(0.5, "usd2"), (0.15, "x"), (0.05, "pct0"), (0.01, "pct"), (2, "int")]):
    se.put(22, 3 + j, v, "input", fmt)
STP = dict(gas="$C$22", cap="$D$22", util="$E$22", disc="$F$22", life="$G$22")
axis = lambda live, st_: [f"={live}{'+' if k_ >= 0 else '-'}{abs(k_)}*{st_}" for k_ in (-2, -1, 0, 1, 2)]
CL_ = f"{SE['carbon']}/MAX(Sw_Carbon,1E-9)"
g0 = 26
grid(g0, 2, "NPV ($M): gas price and capital factor", "Gas price, $/GJ", "capital factor", axis(SE["gas"], STP["gas"]), axis("Live_Capex", STP["cap"]), "usd2", "x",
     lambda r_, c_: npv_cf(r_, CL_, SE["util"], f"({c_}/Live_Capex)"), SE["gas"], "Live_Capex", 8)
grid(g0, 10, "NPV ($M): carbon price realized and utilization", "Carbon realized", "utilization", [0.0, 0.25, 0.5, 0.75, 1.0], axis(SE["util"], STP["util"]), "0%", "pct0",
     lambda r_, c_: npv_cf(SE["gas"], r_, c_, "1"), CL_, SE["util"], 15)
g1 = g0 + 9
# Tornado
tn0 = 6
se.section(5, "Tornado: change in NPV from the live case ($)", 10, 15)
se.heads(tn0, 10, ["Driver", "Low value", "High value", "Low input", "High input", "Swing"], height=24)
cfp = lambda k_: f"CHOOSE(MATCH(Sel_Option,{{\"S1\",\"S2\",\"S4\"}},0),{k_('S1')},{k_('S2')},{k_('S4')})"
cash_rng = lambda o: f"'DCF'!${CL(T0COL + 1)}${CF[o]['rows']['cash']}:${CL(T0COL + YEARS)}${CF[o]['rows']['cash']}"
cash0 = lambda o: f"'DCF'!${CL(T0COL)}${CF[o]['rows']['cash']}"
cashall = lambda o: f"'DCF'!${CL(T0COL + 1)}${CF[o]['rows']['cashAll']}:${CL(T0COL + YEARS)}${CF[o]['rows']['cashAll']}"
dfr = lambda o: f"'DCF'!${CL(T0COL + 1)}${CF[o]['rows']['df']}:${CL(T0COL + YEARS)}${CF[o]['rows']['df']}"
trow = lambda o: f"'DCF'!${CL(T0COL + 1)}${CF[o]['rows']['opi']}:${CL(T0COL + YEARS)}${CF[o]['rows']['opi']}"
carbon_live = f"{SE['carbon']}/MAX(Sw_Carbon,1E-9)"
torn = [("Gas price (×0.6 / ×1.6)", f"={SE['gas']}*0.6", f"={SE['gas']}*1.6", lambda v: npv_cf(v, carbon_live, SE["util"], "1"), "usd2"),
        ("Carbon realized (20 % / 100 %)", "=0.2", "=1", lambda v: npv_cf(SE["gas"], v, SE["util"], "1"), "pct0"),
        ("Capital (−30 % / +50 %)", "=0.7", "=1.5", lambda v: npv_cf(SE["gas"], carbon_live, SE["util"], v), "x"),
        ("Utilization (−15 / +5 points)", f"=MAX(0.05,{SE['util']}-0.15)", f"=MIN(1,{SE['util']}+0.05)", lambda v: npv_cf(SE["gas"], carbon_live, v, "1"), "pct0"),
        ("Discount rate (−2 / +2 points)", "=Live_Disc-0.02", "=Live_Disc+0.02", lambda v: cfp(lambda o: f"({cash0(o)}+NPV({v},{cash_rng(o)}))"), "pct"),
        ("Project life (−5 / +5 years)", "=MAX(5,Live_Life-5)", f"=MIN({YEARS},Live_Life+5)", lambda v: cfp(lambda o: f"({cash0(o)}+SUMPRODUCT(({trow(o)}<={v})*{dfr(o)}*{cashall(o)}))"), "n0")]
for i, (lab, lo, hi, fn, fmt) in enumerate(torn):
    rr = tn0 + 1 + i
    se.put(rr, 10, lab, "label")
    se.put(rr, 11, lo, "calc", fmt)
    se.put(rr, 12, hi, "calc", fmt)
    se.put(rr, 13, "=" + fn(f"K{rr}") + f"-{SE['npv']}", "calc", "usd")
    se.put(rr, 14, "=" + fn(f"L{rr}") + f"-{SE['npv']}", "calc", "usd")
    se.put(rr, 15, f"=MAX(0,M{rr},N{rr})-MIN(0,M{rr},N{rr})", "calc", "usd")
TORN = (tn0 + 1, tn0 + len(torn))
# the chart reads the same six drivers in order of swing; a bar chart draws the first row at the bottom, so the smallest comes first
TORD = g1 + 15
se.section(TORD, "Chart Data: Drivers in Order of Swing", 10, 15)
se.heads(TORD + 1, 10, ["Driver", "Place in table order", "Table row", "Low input", "High input"], height=24)
o0, o1 = TORD + 2, TORD + 1 + len(torn)
for i in range(len(torn)):
    rr, rt = o0 + i, TORN[0] + i
    se.put(rr, 11, f"=RANK(O{rt},$O${TORN[0]}:$O${TORN[1]},1)+COUNTIF($O${TORN[0]}:O{rt},O{rt})-1", "calc", "int")
    se.put(rr, 12, f"=MATCH(ROWS(L${o0}:L{rr}),$K${o0}:$K${o1},0)", "calc", "int")
    se.put(rr, 10, f"=INDEX($J${TORN[0]}:$J${TORN[1]},L{rr})", "calc")
    se.put(rr, 13, f"=INDEX($M${TORN[0]}:$M${TORN[1]},L{rr})", "calc", "usd")
    se.put(rr, 14, f"=INDEX($N${TORN[0]}:$N${TORN[1]},L{rr})", "calc", "usd")
fin_tabs.fold(se, TORD + 1, TORD + 1 + len(torn))
per_ = lambda o: f"'DCF'!${CL(T0COL + 1)}${CF[o]['rows']['t']}:${CL(T0COL + YEARS)}${CF[o]['rows']['t']}"
grid(g1, 2, "NPV ($M): discount rate and project life", "Discount rate", "life, years", axis("Live_Disc", STP["disc"]), axis("Live_Life", STP["life"]), "pct", "int",
     lambda r_, c_: cfp(lambda o: f"({cash0(o)}+SUMPRODUCT(({trow(o)}<={c_})*(1+{r_})^-({per_(o)}-0.5*Sw_MidYear)*{cashall(o)}))"), "Live_Disc", "Live_Life", 8)
# what the minimum approach does to the energy target
se.section(g1 - 1, "Fired heat, cooling and running cost by ΔTmin", 10, 15)
se.heads(g1, 10, ["ΔTmin, °C", "Fired heat, kW", "Cooling, kW", "Fuel, $k/yr", "Carbon, $k/yr", "Total, $k/yr"])
_y1 = f"'DCF'!${CL(T0COL + 1)}${CF['S2']['rows']['carbonPx']}"
for i in range(len(DTL)):
    rr = g1 + 1 + i
    tr_ = DTSW[0] + i
    se.put(rr, 10, f"='Pinch Targets'!$L${tr_}", "link", "n0", align="right")
    se.put(rr, 11, f"='Pinch Targets'!$M${tr_}", "link", "n0")
    se.put(rr, 12, f"='Pinch Targets'!$N${tr_}", "link", "n0")
    se.put(rr, 13, f"=K{rr}/{I['heaterEff']}*{I['hours']}*{I['kwhGj']}*Live_Util*Live_Gas", "calc", "k")
    se.put(rr, 14, f"=K{rr}/{I['heaterEff']}*{I['hours']}*{I['kwhGj']}*Live_Util*{I['ef']}*{_y1}*Live_Carbon", "calc", "k")
    se.put(rr, 15, f"=M{rr}+N{rr}", "calc", "k")
se.ws.conditional_formatting.add(f"J{g1 + 1}:O{g1 + len(DTL)}", FormulaRule(formula=[f"$J{g1 + 1}={A('dTmin')}"], font=Font(name="Arial", bold=True), fill=fill("BDD7EE")))
se.footnotes(g1 + 8, ["The marked cell is the live case.", "Grids follow the option picked on Inputs.",
                      "A smaller ΔTmin saves fuel but needs larger exchangers.", "Carbon runs from nothing to the full TIER price."], c2=8)
# breakevens: by formula, and by Goal Seek (macro)
b0 = tn0 + len(torn) + 3
se.section(b0 - 1, "Breakevens (NPV = 0)", 10, 15)
for c_, t_ in ((13, "Formula"), (14, "Goal Seek"), (15, "Difference")):
    x_ = se.ws.cell(row=b0 - 1, column=c_, value=t_)
    x_.font, x_.alignment = font(WHITE, True, 9), Alignment(horizontal="right", vertical="center")
_be = PRE.get("be") or [None] * 3
be = [("Gas price, $/GJ", f"={SE['gas']}-{SE['npv']}/((1-{SE['tax']})*{SE['pvgj']})", "usd2", 0),
      ("Capital cost, $", f"={SE['cap']}-{SE['npv']}/{SE['kcap']}", "usd", 1),
      ("Capital cost that earns the IRR hurdle, $", None, "usd", 2),
      ("Capital headroom over the live estimate", f"=M{b0 + 1}/{SE['cap']}-1", "pct", None),
      ("Carbon realized, share of TIER (at live gas)", f"=IFERROR(({SE['carbon']}/MAX(Sw_Carbon,1E-9))-{SE['npv']}/((1-{SE['tax']})*{SE['pvc100']}*Sw_Carbon),\"n/a\")", "pct0", None)]
BE = {}
for i, (lab, f_, fmt, k_) in enumerate(be):
    rr = b0 + i
    se.put(rr, 10, lab, "label")
    if f_:
        se.put(rr, 13, f_, "calc", fmt, bold=True, align="right")
        BE[i] = se.ref(rr, 13)
    if k_ is not None:
        se.put(rr, 14, _be[k_], "macro", fmt, align="right")
    if f_ and k_ is not None:
        se.put(rr, 15, f'=IF(ISNUMBER(N{rr}),M{rr}-N{rr},"")', "calc", fmt)
name("BE_Out", "Sensitivity", b0, 14)
se.put(b0 + 5, 10, "Solve breakevens and Solve hurdle capital fill the Goal Seek column.", "note")
se.ws.freeze_panes = "B5"

# ====================================================================================== Operability
op = S["Operability"]
op.title("Operability, Control and Safety", None, 34, units="kW, °C")
OPC = ["ID", "Type", "Hot", "Cold", "Duty, kW", "Hot in", "Hot out", "Cold in", "Cold out", "Loop", "h hot", "h cold", "R_f design", "R_f full", "Area clean",
       "C hot", "C cold", "ΔT1", "ΔT2", "LMTD", "U(f, cond)", "U design", "UA", "C min", "C max", "NTU", "Cr", "ε", "Capability, kW", "Required, kW", "Bypass", "Shortfall, kW", "Rated"]
for i, w in enumerate([11, 11, 10, 9, 10, 8, 11.5, 9, 9, 9, 9, 7, 8, 8, 9, 9, 9, 7, 7, 7, 8, 8, 9, 9, 9, 8, 7, 7, 11, 11, 8, 10, 6]):
    op.ws.column_dimensions[CL(2 + i)].width = w
op.section(5, "Live operating case", 2, 12)
oc = [("f", "Throughput", "=Op_Throughput", "pct0"), ("summer", "Summer (inlet heater off)", '=IF(Op_Season="Summer",1,0)', "flag"),
      ("clean", "Clean exchangers", '=IF(Op_Condition="Clean",1,0)', "flag"), ("opt", "Option rated", "=Sel_OpOption", None),
      ("blk", "Network block offset", f"=IF(Sel_OpOption=\"S1\",0,{NET['S2']['d0'] - NET['S1']['d0']})", "int")]
OP = {}
for i, (k_, lab, f_, fmt) in enumerate(oc):
    rr = 6 + i
    op.put(rr, 2, lab, "label")
    op.put(rr, 6, f_, "link", fmt)
    OP[k_] = f"$F${rr}"
op.section(12, "Process exchangers", 2, 34)
op.heads(13, 2, OPC, height=36)
OR0 = 14
for i in range(NBLK):
    rr = OR0 + i
    nr = f"{NET['S1']['d0'] + i}"
    for j, col in enumerate("BCDEFGHIJ"):
        op.put(rr, 2 + j, f"=OFFSET('Exchanger Network'!{col}{nr},{OP['blk']},0)" + ('&""' if j < 4 else ""), "link", ["gen", "gen", "gen", "gen", "n0", "n1", "n1", "n1", "n1"][j])
    op.put(rr, 11, f"=OFFSET('Exchanger Network'!N{nr},{OP['blk']},0)", "link", "flag")
    ok = f'AND($C{rr}="recovery",$K{rr}=0)'
    op.put(rr, 12, f"=IF({ok},OFFSET('Exchanger Network'!O{nr},{OP['blk']},0),\"\")", "link", "n2")
    op.put(rr, 13, f"=IF({ok},OFFSET('Exchanger Network'!P{nr},{OP['blk']},0),\"\")", "link", "n2")
    op.put(rr, 14, f"=IF({ok},Sw_Fouling*(OFFSET('Exchanger Network'!S{nr},{OP['blk']},0)+OFFSET('Exchanger Network'!T{nr},{OP['blk']},0)),\"\")", "calc", "n3")
    op.put(rr, 15, f"=IF({ok},OFFSET('Exchanger Network'!S{nr},{OP['blk']},0)+OFFSET('Exchanger Network'!T{nr},{OP['blk']},0),\"\")", "calc", "n3")
    op.put(rr, 16, f"=IF({ok},OFFSET('Exchanger Network'!K{nr},{OP['blk']},0),\"\")", "link", "n1")
    f_ = OP["f"]
    op.put(rr, 17, f"=IF({ok},{f_}*F{rr}/MAX(G{rr}-H{rr},0.000001),\"\")", "calc", "n2")
    op.put(rr, 18, f"=IF({ok},{f_}*F{rr}/MAX(J{rr}-I{rr},0.000001),\"\")", "calc", "n2")
    op.put(rr, 19, f"=IF({ok},G{rr}-J{rr},\"\")", "calc", "n1")
    op.put(rr, 20, f"=IF({ok},H{rr}-I{rr},\"\")", "calc", "n1")
    op.put(rr, 21, f"=IF({ok},IF(AND(S{rr}>0.01,T{rr}>0.01),IF(ABS(S{rr}-T{rr})<0.000001,S{rr},(S{rr}-T{rr})/LN(S{rr}/T{rr})),F{rr}/(1/(1/L{rr}+1/M{rr})*P{rr})),\"\")", "calc", "n2")
    op.put(rr, 22, f"=IF({ok},1/((1/L{rr}+1/M{rr})*{f_}^(-{I['exponent']})+IF({OP['clean']}=1,0,O{rr})),\"\")", "calc", "n4")
    op.put(rr, 23, f"=IF({ok},1/((1/L{rr}+1/M{rr})+N{rr}),\"\")", "calc", "n4")
    op.put(rr, 24, f"=IF({ok},F{rr}/U{rr}*V{rr}/W{rr},\"\")", "calc", "n1")
    op.put(rr, 25, f"=IF({ok},MIN(Q{rr},R{rr}),\"\")", "calc", "n2")
    op.put(rr, 26, f"=IF({ok},MAX(Q{rr},R{rr}),\"\")", "calc", "n2")
    op.put(rr, 27, f"=IF({ok},X{rr}/Y{rr},\"\")", "calc", "n3")
    op.put(rr, 28, f"=IF({ok},Y{rr}/Z{rr},\"\")", "calc", "n3")
    op.put(rr, 29, f"=IF({ok},IF(AA{rr}<=0,0,IF(AB{rr}<0.000000001,1-EXP(-AA{rr}),IF(ABS(1-AB{rr})<0.000001,AA{rr}/(1+AA{rr}),(1-EXP(-AA{rr}*(1-AB{rr})))/(1-AB{rr}*EXP(-AA{rr}*(1-AB{rr})))))),\"\")", "calc", "n4")
    op.put(rr, 30, f"=IF({ok},AC{rr}*Y{rr}*(G{rr}-I{rr}),\"\")", "calc", "n0")
    op.put(rr, 31, f"=IF({ok},IF(AND({OP['summer']}=1,E{rr}=\"C5\"),0,{f_}*F{rr}),\"\")", "calc", "n0")
    op.put(rr, 32, f"=IF({ok},IF(AE{rr}>1,IF(AD{rr}>0,MAX(0,1-AE{rr}/AD{rr}),0),1),\"\")", "calc", "pct")
    op.put(rr, 33, f"=IF({ok},IF(AE{rr}-AD{rr}>{I['rateTol']}*AE{rr},AE{rr}-AD{rr},0),\"\")", "calc", "n0")
    op.put(rr, 34, f"=IF({ok},1,0)", "calc", "flag")
OR1 = OR0 + NBLK - 1
fade(op.ws, f"B{OR0}:AI{OR1}", f'$B{OR0}=""')
# loop rating
L0 = OR1 + 3
op.section(L0 - 1, "Hot-oil loop (S2)", 2, 20)
op.heads(L0, 2, ["Cold stream", "Duty, kW", "Cold in", "Cold out", "h cold", "R_f design", "R_f full", "LMTD", "C oil share", "C cold", "U", "U design", "UA", "ε", "Capability, kW", "Required, kW", "3-way bypass", "Shortfall, kW", "Peak flux", "Delivered, kW"], height=30)
isS2 = f"AND(Sel_OpOption=\"S2\",'Hot Oil Loop'!{HO['q']}>0)"
COIL = f"('Hot Oil Loop'!{HO['mOil']}*{I['oilCp']})"
for i in range(len(COLD)):
    rr = L0 + 1 + i
    hr = U0 + i
    act = f"AND({isS2},'Hot Oil Loop'!$F${hr}>0)"
    op.put(rr, 2, COLD[i], "label", bold=True)
    op.put(rr, 3, f"=IF({act},'Hot Oil Loop'!$F${hr},0)", "link", "n0")
    op.put(rr, 4, f"=IF({act},'Hot Oil Loop'!$D${hr},\"\")", "link", "n1")
    op.put(rr, 5, f"=IF({act},'Hot Oil Loop'!$E${hr},\"\")", "link", "n1")
    op.put(rr, 6, f"=IF({act},'Hot Oil Loop'!$G${hr},\"\")", "link", "n2")
    op.put(rr, 7, f"=IF({act},'Hot Oil Loop'!$I${hr},\"\")", "link", "n3")
    op.put(rr, 8, f"=IF({act},{I['foul_oil']}+INDEX({SC['rf']},MATCH(B{rr},{SC['id']},0)),\"\")", "calc", "n3")
    op.put(rr, 9, f"=IF({act},'Hot Oil Loop'!$M${hr},\"\")", "link", "n2")
    op.put(rr, 10, f"=IF({act},{COIL}*C{rr}/'Hot Oil Loop'!{HO['q']},\"\")", "calc", "n2")
    op.put(rr, 11, f"=IF({act},{OP['f']}*C{rr}/MAX(E{rr}-D{rr},0.000001),\"\")", "calc", '[>=1000000]"boils"_);#,##0.0_)')
    op.put(rr, 12, f"=IF({act},1/(1/{I['oilH']}+{OP['f']}^(-{I['exponent']})/F{rr}+IF({OP['clean']}=1,0,H{rr})),\"\")", "calc", "n4")
    op.put(rr, 13, f"=IF({act},1/(1/{I['oilH']}+1/F{rr}+G{rr}),\"\")", "calc", "n4")
    op.put(rr, 14, f"=IF({act},C{rr}/I{rr}*L{rr}/M{rr},\"\")", "calc", "n1")
    cmin, cmax = f"MIN(J{rr},K{rr})", f"MAX(J{rr},K{rr})"
    ntu, cr = f"(N{rr}/{cmin})", f"({cmin}/{cmax})"
    op.put(rr, 15, f"=IF({act},IF(ABS(1-{cr})<0.000001,{ntu}/(1+{ntu}),(1-EXP(-{ntu}*(1-{cr})))/(1-{cr}*EXP(-{ntu}*(1-{cr})))),\"\")", "calc", "n4")
    op.put(rr, 16, f"=IF({act},O{rr}*{cmin}*('Hot Oil Loop'!{HO['supply']}-D{rr}),\"\")", "calc", "n0")
    op.put(rr, 17, f"=IF({act},{OP['f']}*C{rr},\"\")", "calc", "n0")
    op.put(rr, 18, f"=IF({act},IF(P{rr}>0,MAX(0,1-Q{rr}/P{rr}),0),\"\")", "calc", "pct")
    op.put(rr, 19, f"=IF({act},IF(Q{rr}-P{rr}>{I['rateTol']}*Q{rr},Q{rr}-P{rr},0),\"\")", "calc", "n0")
    op.put(rr, 20, f"=IF({act},L{rr}*('Hot Oil Loop'!{HO['supply']}-E{rr}),\"\")", "calc", "n1")
    op.put(rr, 21, f"=IF({act},MIN(P{rr},Q{rr}),0)", "calc", "n0")
LU1 = L0 + len(COLD)
w0 = LU1 + 2
DLV = f"SUM(U{L0 + 1}:U{LU1})"
WR = {k_: w0 + i for i, k_ in enumerate(["ret", "ch", "uw", "uwd", "uaw", "cmin", "cmax", "eps", "cap", "req", "div", "short"])}
g_ = lambda k_: f"$F${WR[k_]}"
wl = [("ret", "Oil return at this case, °C", f"=IF({isS2},'Hot Oil Loop'!{HO['supply']}-{DLV}/{COIL},\"\")", "n1"),
      ("ch", "Exhaust C at this case, kW/K", f"=IF({isS2},{OP['f']}*'Hot Oil Loop'!{HO['cpx']},\"\")", "n2"),
      ("uw", "WHRU U at this case", f"=IF({isS2},1/({OP['f']}^(-{I['exponent']})/'Hot Oil Loop'!{HO['hx']}+1/{I['oilH']}+IF({OP['clean']}=1,0,{I['foul_flue']}+{I['foul_oil']})),\"\")", "n4"),
      ("uwd", "WHRU U design", f"=IF({isS2},'Hot Oil Loop'!{HO['uWf']},\"\")", "n4"),
      ("uaw", "WHRU UA", f"=IF({isS2},'Hot Oil Loop'!{HO['q']}/'Hot Oil Loop'!{HO['lmW']}*{g_('uw')}/{g_('uwd')},\"\")", "n1"),
      ("cmin", "C min", f"=IF({isS2},MIN({g_('ch')},{COIL}),\"\")", "n2"),
      ("cmax", "C max", f"=IF({isS2},MAX({g_('ch')},{COIL}),\"\")", "n2"),
      ("eps", "WHRU effectiveness", "", "n4"),
      ("cap", "WHRU capability, kW", f"=IF({isS2},{g_('eps')}*{g_('cmin')}*('Hot Oil Loop'!{HO['tin']}-{g_('ret')}),\"\")", "n0"),
      ("req", "WHRU duty required, kW", f"=IF({isS2},{DLV},\"\")", "n0"),
      ("div", "Exhaust diverted around the WHRU", f"=IF({isS2},IF({g_('cap')}>0,MAX(0,1-{g_('req')}/{g_('cap')}),0),\"\")", "pct"),
      ("short", "WHRU shortfall, kW", f"=IF({isS2},IF({g_('req')}-{g_('cap')}>{I['rateTol']}*{g_('req')},{g_('req')}-{g_('cap')},0),\"\")", "n0")]
ntu_, cr_ = f"({g_('uaw')}/{g_('cmin')})", f"({g_('cmin')}/{g_('cmax')})"
wl[7] = ("eps", "WHRU effectiveness", f"=IF({isS2},IF(ABS(1-{cr_})<0.000001,{ntu_}/(1+{ntu_}),(1-EXP(-{ntu_}*(1-{cr_})))/(1-{cr_}*EXP(-{ntu_}*(1-{cr_})))),\"\")", "n4")
for i, (k_, lab, f_, fmt) in enumerate(wl):
    rr = w0 + i
    op.put(rr, 2, lab, "label")
    op.put(rr, 6, f_, "calc", fmt)
OP.update({k_: g_(k_) for k_ in WR})
# summary
s0 = w0 + len(wl) + 2
op.section(s0 - 1, "Results, live operating case", 2, 12)
blk = lambda col: f"OFFSET('Exchanger Network'!${col}${NET['S1']['d0']}:${col}${NET['S1']['d1']},{OP['blk']},0)"
sm = [("fired", "Fired heat, kW", f"={OP['f']}*(SUMIFS({blk('F')},{blk('C')},\"heater\")-{OP['summer']}*SUMIFS({blk('F')},{blk('C')},\"heater\",{blk('E')},\"C5\"))"
                                   f"+IF({isS2},{OP['f']}*'Hot Oil Loop'!{HO['deficit']},0)+SUM(AG{OR0}:AG{OR1})+IF({isS2},SUM(S{L0 + 1}:S{LU1})+{OP['short']},0)", "n0"),
      ("cool", "Air cooling, kW", f"={OP['f']}*SUMIFS({blk('F')},{blk('C')},\"cooler\")+{OP['summer']}*{OP['f']}*SUMIFS(F{OR0}:F{OR1},E{OR0}:E{OR1},\"C5\",AH{OR0}:AH{OR1},1)", "n0"),
      ("bypass", "Largest bypass on a process exchanger", f'=_xlfn.MAXIFS(AF{OR0}:AF{OR1},AE{OR0}:AE{OR1},">1",AH{OR0}:AH{OR1},1)', "pct"),
      ("divert", "Exhaust diverted around the WHRU", f"=IF({isS2},{OP['div']},\"\")", "pct"),
      ("flux", "Peak reboiler heat flux, kW/m²", f'=IF({isS2},MAX(T{L0 + 1}:T{LU1}),"")', "n1"),
      ("met", "Every duty met (1/0)", f"=IF(SUM(AG{OR0}:AG{OR1})+IF({isS2},SUM(S{L0 + 1}:S{LU1})+{OP['short']},0)<1,1,0)", "flag")]
for i, (k_, lab, f_, fmt) in enumerate(sm):
    rr = s0 + i
    op.put(rr, 2, lab, "label", bold=True)
    op.put(rr, 6, f_, "calc", fmt, bold=True)
    OP["r_" + k_] = op.ref(rr, 6)
    name("Out_Op_" + k_, "Operability", rr, 6)
# matrix filled by the macro
mx0 = s0 + len(sm) + 3
op.section(mx0 - 1, "All twelve operating cases (macro output)", 2, 20)
op.heads(mx0, 2, ["Season", "Throughput", "Condition", "Fired, kW", "Cooling, kW", "Largest bypass", "Exhaust diverted", "Peak flux, kW/m²", "Every duty met"], height=30)
for i in range(12):
    rr = mx0 + 1 + i
    op.put(rr, 2, "Winter" if i < 6 else "Summer", "label")
    op.put(rr, 3, [1, 1, 0.75, 0.75, 0.5, 0.5][i % 6], "macro", "pct0")
    op.put(rr, 4, ["Fouled", "Clean"][i % 2], "label")
    for j in range(6):
        op.put(rr, 5 + j, (PRE.get("op") or [[None] * 6] * 12)[i][j], "macro", ["n0", "n0", "pct", "pct", "n1", "flag"][j])
OPMX = mx0 + 1
name("Op_Matrix", "Operability", OPMX, 2)
op.put(mx0 + 13, 2, "Largest bypass needed, with control margin", "label", bold=True)
op.put(mx0 + 13, 7, f"=IF(COUNT(G{mx0 + 1}:G{mx0 + 12})=0,0,CEILING(MAX(G{mx0 + 1}:G{mx0 + 12})+{I['bypassMargin']},0.05))", "calc", "pct0", bold=True)
op.put(mx0 + 14, 2, f'=IF(OR(COUNT(E{mx0 + 1})=0,Op_Throughput<>1,Op_Season<>"Winter",Op_Condition<>"Fouled"),"Press Run operating cases on Inputs after changing the plant.",IF(ABS(E{mx0 + 1}-{OP["r_fired"].split("!")[1]})<1,"Table matches the live plant.","The plant has changed since this table was run: press Run operating cases on Inputs."))', "note")
# bypass sizing, control, tube rupture
cs0 = mx0 + 17
op.section(cs0 - 1, "Control structure", 2, 20)
op.heads(cs0, 2, ["Controlled variable", "", "", "", "Handle", "", "", "", "Type", "Bypass size", "Reason"])
def _tag(kind_, s_):
    """Tag of the unit of one kind on a stream, for the option rated."""
    col_ = "E" if s_[0] == "C" else "D"
    k_ = f'({blk("C")}="{kind_}")*({blk(col_)}="{s_}")'
    return f'IFERROR(INDEX({blk("B")},MATCH(1,INDEX({k_},0),0)),"")'


_rows = [("Hot-oil supply temperature", f'=IF({isS2},"WHRU exhaust diverter damper","")', f'=IF({isS2},"Damper","")', f"=IF({isS2},CEILING(MAX(H{mx0 + 1}:H{mx0 + 12})+{I['bypassMargin']},0.05),\"\")", "Keeps the oil below the heat-flux limit at every load"),
         ("Hot-oil loop pressure", f'=IF({isS2},"Expansion tank nitrogen blanket","")', f'=IF({isS2},"Pressure","")', None, "Holds the loop above the oil's vapour pressure")]
for s_ in ["H1", "H2", "H3", "H4", "H5", "C1", "C2", "C3", "C4", "C5"]:
    ut, rx = _tag("cooler" if s_[0] == "H" else "heater", s_), _tag("recovery", s_)
    how = " fan speed or louvres" if s_[0] == "H" else " fuel valve"
    oil = f'AND({isS2},SUMIFS({blk("N")},{blk("E")},"{s_}")>0)' if s_[0] == "C" else "FALSE"
    pres = f"'Stream Table'!$J${srow(s_)}=1"
    hnd = f'=IF({pres},IF({ut}<>"",{ut}&"{how}",IF({oil},"Hot-oil 3-way valve at the reboiler","Bypass around "&{rx})),"")'
    typ = f'=IF({pres},IF({ut}<>"","Utility",IF({oil},"3-way valve","Bypass")),"")'
    why = f'=IF({pres},IF({ut}<>"","The heater or cooler sits last on the stream and takes up disturbances",IF({oil},"Follows the stripping steam from the reboiler","No heater or cooler on this stream, so the bypass is the handle")),"")'
    _rows.append(("Regenerator overhead temperature" if s_ == "C2" else f"{s_} outlet temperature", hnd, typ, None, why))
for i, (cv_, hnd, typ, size_, why) in enumerate(_rows):
    rr = cs0 + 1 + i
    op.put(rr, 2, f'=IF(F{rr}="","","{cv_}")', "calc")
    op.put(rr, 6, hnd, "calc")
    op.put(rr, 10, typ, "calc")
    op.put(rr, 11, size_ or f'=IF(J{rr}="Bypass",$G${mx0 + 13},"")', "calc", "pct0")
    op.put(rr, 12, why, "calc" if why.startswith("=") else "note", indent=1)
op.put(cs0 + 18, 2, "Controlled variables", "label")
op.put(cs0 + 18, 6, f'=COUNTIF(B{cs0 + 1}:B{cs0 + 16},"?*")', "calc", "int")
op.put(cs0 + 19, 2, "Independent handles", "label")
op.put(cs0 + 19, 6, f'=SUMPRODUCT((F{cs0 + 1}:F{cs0 + 16}<>"")/COUNTIF(F{cs0 + 1}:F{cs0 + 16},F{cs0 + 1}:F{cs0 + 16}&""))', "calc", "int")
op.put(cs0 + 20, 2, "Degrees of freedom satisfied (1/0)", "label", bold=True)
op.put(cs0 + 20, 6, f"=IF(F{cs0 + 19}>=F{cs0 + 18},1,0)", "calc", "flag", bold=True)
op.check_format(f"F{cs0 + 20}")
OP["dof"] = op.ref(cs0 + 20, 6)
tr0 = cs0 + 24
op.section(tr0 - 1, "Tube-rupture screen, API 521 10/13 rule", 2, 20)
op.heads(tr0, 2, ["Unit", "Hot", "Cold", "", "HP side, kPag", "LP side, kPag", "LP/HP", "Credible", "LP design needed, kPag"], height=36)
for i in range(NBLK):
    rr = tr0 + 1 + i
    orr = OR0 + i
    ok = f'AND($C{orr}="recovery")'
    op.put(rr, 2, f"=IF({ok},B{orr},\"\")", "calc")
    op.put(rr, 3, f"=IF({ok},IF(K{orr}=1,\"OIL\",D{orr}),\"\")", "calc")
    op.put(rr, 4, f"=IF({ok},E{orr},\"\")", "calc")
    pr = lambda s_: f"INDEX({SC['pd']},MATCH({s_},{SC['id']},0))"
    pv = f"IF(C{rr}=\"OIL\",{I['p_OIL']},{pr(f'C{rr}')})"
    op.put(rr, 6, f"=IF({ok},MAX({pv},{pr(f'D{rr}')}),\"\")", "calc", "n0")
    op.put(rr, 7, f"=IF({ok},MIN({pv},{pr(f'D{rr}')}),\"\")", "calc", "n0")
    op.put(rr, 8, f"=IF({ok},G{rr}/F{rr},\"\")", "calc", "n3")
    op.put(rr, 9, f"=IF({ok},IF(H{rr}<10/13-0.000000001,1,0),\"\")", "calc", "flag")
    op.put(rr, 10, f"=IF({ok},CEILING(F{rr}*10/13,10),\"\")", "calc", "n0")
op.put(tr0 + NBLK + 1, 2, "WHRU (exhaust against hot oil)", "label")
op.put(tr0 + NBLK + 1, 6, f"={I['p_OIL']}", "calc", "n0")
op.put(tr0 + NBLK + 1, 7, f"={I['p_H6']}", "calc", "n0")
op.put(tr0 + NBLK + 1, 12, "A fire case, not a pressure case: leak detection, WHRU isolation and a fire-rated duct.", "note")
op.put(tr0 + NBLK + 2, 2, "Credible tube-rupture cases", "label", bold=True)
op.put(tr0 + NBLK + 2, 6, f"=SUM(I{tr0 + 1}:I{tr0 + NBLK})", "calc", "int", bold=True)
OP["rupture"] = op.ref(tr0 + NBLK + 2, 6)
op.put(tr0 + NBLK + 4, 2, "Where a rupture is credible, design the low-pressure side for 10/13 of the high-pressure side or give it a relief path.", "note")
op.ws.freeze_panes = "C14"

# ====================================================================================== Piping (layout_tabs.py)
import layout_tabs
layout_tabs.piping(globals())

# ====================================================================================== Trip
tp = S["Turbine Trip"]
for c, w in zip("BCDEFGHIJKLMN", [40, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12]):
    tp.ws.column_dimensions[c].width = w
tp.title("Turbine Trip", None, 14, units="kW, s, °C")
tp.section(5, "Set-up", 2, 4)
tset = [("Qdem", "Amine reboiler demand", "kW", f"='Stream Table'!$K${srow('C2')}", "n0"),
        ("loopQ", "Reboiler duty from the loop", "kW", f"=IF('Hot Oil Loop'!$F${U0 + 1}>0,'Hot Oil Loop'!$F${U0 + 1},0)", "n0"),
        ("compQ", "Reboiler duty from compressor heat (lost)", "kW", f"=SUMIFS({NETR('F')},{NETR('C')},\"recovery\",{NETR('E')},\"C2\",{NETR('D')},\"H1\")+SUMIFS({NETR('F')},{NETR('C')},\"recovery\",{NETR('E')},\"C2\",{NETR('D')},\"H2\")", "n0"),
        ("firedQ", "Reboiler duty fired at design", "kW", f"=SUMIFS({NETR('F')},{NETR('C')},\"heater\",{NETR('E')},\"C2\")", "n0"),
        ("otherQ", "Other duty that survives the trip", "kW", "=MAX(0,D6-D7-D8-D9)", "n0"),
        ("tm0", "Mean oil temperature at the trip", "°C", f"=('Hot Oil Loop'!{HO['supply']}+'Hot Oil Loop'!{HO['ret']})/2", "n1"),
        ("ua", "Reboiler UA", "kW/K", f"=D7/MAX(D11-{I['reboilerT']},1)", "n1"),
        ("cap", "Loop heat capacity (oil and metal)", "kJ/K", f"=Loop_Oil*{I['oilRho']}*{I['oilCp']}*Loop_Metal", "n0"),
        ("tau", "Loop time constant", "s", "=D13/MAX(D12,0.000001)", "n0"),
        ("mode", "Backup standby mode", "", "=Trip_Mode", None),
        ("delay", "Delay before the burner adds duty", "s", f"=INDEX('Assumptions'!$C${TRIP_R0}:$C${TRIP_R1},MATCH(Trip_Mode,'Assumptions'!$B${TRIP_R0}:$B${TRIP_R1},0))", "n0"),
        ("ramp", "Ramp, share of full duty per minute", "", f"=INDEX('Assumptions'!$D${TRIP_R0}:$D${TRIP_R1},MATCH(Trip_Mode,'Assumptions'!$B${TRIP_R0}:$B${TRIP_R1},0))", "pct0"),
        ("standby", "Standby firing, share of duty", "", f"=INDEX('Assumptions'!$E${TRIP_R0}:$E${TRIP_R1},MATCH(Trip_Mode,'Assumptions'!$B${TRIP_R0}:$B${TRIP_R1},0))", "pct"),
        ("step", "Burner step per second", "kW", "=D17*D6/60", "n1"),
        ("q0", "Burner duty at the trip", "kW", "=MAX(D9,D18*D6)", "n0")]
TP = {}
for i, (k_, lab, unit, f_, fmt) in enumerate(tset):
    rr = 6 + i
    tp.put(rr, 2, lab, "label")
    tp.put(rr, 3, unit, "note")
    tp.put(rr, 4, f_, "link" if "!" in f_ or "Trip_Mode" in f_ else "calc", fmt, align="right")
    TP[k_] = f"$D${rr}"
# results
tp.section(5, "Results", 6, 9)
N_T = 1800
T0 = 30
T1 = T0 + N_T
tres = [("min", "Lowest reboiler duty", f"=MIN(G{T0}:G{T1})", "pct"),
        ("below", "Time below 95 %", f'=COUNTIF(G{T0}:G{T1},"<0.95")', "n0"),
        ("recover", "Back to 99 % after", f'=IFERROR(_xlfn.MINIFS(B{T0}:B{T1},G{T0}:G{T1},">=0.99",I{T0}:I{T1},"<0.99",B{T0}:B{T1},">0"),"n/a")', "n0"),
        ("gj", "Heat not delivered", f"=SUM(H{T0}:H{T1})/1000000", "n2"),
        ("m3", "Amine under-stripped", f"=H9*1000000/({I['steamRatio']}*{I['steamLatent']})/1000", "n1"),
        ("min_", "Same, in time of circulation", f"=IF('Stream Table'!{Q['amineM3H'].split('!')[1]}>0,H10/'Stream Table'!{Q['amineM3H'].split('!')[1]}*60,\"n/a\")", "n1"),
        ("cost", "Standby fuel and carbon cost", f"={TP['standby']}*{TP['Qdem']}*{I['hours']}*{I['kwhGj']}/{I['heaterEff']}*(Live_Gas+{I['ef']}*'Assumptions'!$C${TIER_R0 + 1}*Live_Carbon)", "usd")]
for i, (k_, lab, f_, fmt) in enumerate(tres):
    rr = 6 + i
    tp.put(rr, 6, lab, "label")
    tp.put(rr, 8, f_, "calc", fmt, bold=True)
    tp.put(rr, 9, {"min": "of demand", "below": "s", "recover": "s", "gj": "GJ", "m3": "m³", "min_": "min", "cost": "$ a year"}[k_], "note")
    TP["r_" + k_] = tp.ref(rr, 8)
tp.section(T0 - 2, "Time series (1-second steps)", 2, 9)
tp.heads(T0 - 1, 2, ["t, s", "Oil mean T, °C", "Loop to reboiler, kW", "Still needed, kW", "Backup burner, kW", "Delivered, share", "Shortfall, kJ", "Lowest so far"])
for i in range(N_T + 1):
    rr = T0 + i
    tp.ws.cell(row=rr, column=2, value=i).number_format = "0"
    if i == 0:
        tp.ws.cell(row=rr, column=3, value=f"={TP['tm0']}")
        qb_prev = TP["q0"]
    else:
        tp.ws.cell(row=rr, column=3, value=f"=C{rr - 1}-D{rr - 1}/{TP['cap']}")
        qb_prev = f"F{rr - 1}"
    tp.ws.cell(row=rr, column=4, value=f"=MAX(0,{TP['ua']}*(C{rr}-{I['reboilerT']}))")
    tp.ws.cell(row=rr, column=5, value=f"=MAX(0,{TP['Qdem']}-D{rr}-{TP['otherQ']})")
    tp.ws.cell(row=rr, column=6, value=f"=MIN({TP['Qdem']},IF(B{rr}>={TP['delay']},IF({qb_prev}<E{rr},MIN(E{rr},{qb_prev}+{TP['step']}),MAX(E{rr},{qb_prev}-{TP['step']})),{qb_prev}))")
    tp.ws.cell(row=rr, column=7, value=f"=MIN(1,(D{rr}+{TP['otherQ']}+F{rr})/{TP['Qdem']})")
    tp.ws.cell(row=rr, column=8, value=f"=MAX(0,{TP['Qdem']}-D{rr}-{TP['otherQ']}-F{rr})")
    tp.ws.cell(row=rr, column=9, value=f"=G{rr}" if i == 0 else f"=MIN(I{rr - 1},G{rr})")
    for c, fm in zip(range(3, 10), ["0.0", "#,##0", "#,##0", "#,##0", "0.0%", "#,##0", "0.0%"]):
        cell = tp.ws.cell(row=rr, column=c)
        cell.number_format = fm
        cell.font = font()
    tp.ws.cell(row=rr, column=2).font = font()
fin_tabs.fold(tp, T0 - 1, T1)                       # 1,801 rows of seconds: the chart shows them
tp.ws.freeze_panes = "B5"

# ====================================================================================== MC
mc = S["Monte Carlo"]
MR = 16                                             # first column of the runs; the answer sits to the left of them
for c, w in zip([CL(i) for i in range(2, MR + 10)], [30, 13, 10, 10, 3] + [10.5] * 8 + [3] + [7, 10, 10, 10, 10, 13, 10, 11, 11, 10]):
    mc.ws.column_dimensions[c].width = w
mc.title("Monte Carlo", None, MR + 9, units="CAD $")
MCN = 1000
mc.section(5, "Runs", MR, MR + 9)
mc.heads(6, MR, ["Run", "Gas ×", "Carbon ×", "Capital ×", "Utilization", "NPV, $", "Draw, gas", "Draw, carbon", "Draw, capital", "Draw, util."], num=True)
MC0 = 7
MC1 = MC0 + MCN - 1
_rnd = __import__("random").Random(482)
tri_ = lambda u, k_: f"IF({k_}_hi<={k_}_lo,{k_}_ml,IF({u}<({k_}_ml-{k_}_lo)/({k_}_hi-{k_}_lo),{k_}_lo+SQRT({u}*({k_}_hi-{k_}_lo)*({k_}_ml-{k_}_lo)),{k_}_hi-SQRT((1-{u})*({k_}_hi-{k_}_lo)*({k_}_hi-{k_}_ml))))"
S_ = lambda k_: f"'Sensitivity'!{SE[k_]}"
mL = [CL(MR + j) for j in range(10)]                # run, four multipliers, NPV, four draws
for i in range(MCN):
    rr = MC0 + i
    vals = [(0, i + 1, "0")] + [(1 + j, "=" + tri_(f"{mL[6 + j]}{rr}", "MC_" + k_), fm_) for j, (k_, fm_) in enumerate([("gas", "0.000"), ("carbon", "0.000"), ("capex", "0.000"), ("util", "0.0%")])]
    vals += [(5, f"=(1-{S_('tax')})*({mL[4]}{rr}/{S_('util')})*({mL[1]}{rr}*{S_('gas')}*{S_('pvgj')}+{mL[2]}{rr}*{S_('carbon')}*{S_('pvc100')}+{S_('pvp')})+{S_('cap')}*{mL[3]}{rr}*{S_('kcap')}", '$#,##0_);($#,##0)')]
    vals += [(6 + j, round(_rnd.random(), 6), "0.0000") for j in range(4)]
    for j, v_, fm_ in vals:
        c = mc.ws.cell(row=rr, column=MR + j, value=v_)
        c.font = font(BLUE if j >= 6 or j == 0 else "000000", size=8)
        c.number_format = fm_
NPVR = f"${mL[5]}${MC0}:${mL[5]}${MC1}"
name("MC_Draws", "Monte Carlo", MC0, MR + 6)
mc.section(5, "Summary", 2, 5)
mstat = [("opt", "Option", "=Sel_Option", None), ("n", "Runs", f"=COUNT({NPVR})", "n0"),
         ("p10", "P10", f"=SMALL({NPVR},ROUND(0.1*(C7-1),0)+1)", "usd"), ("p50", "P50", f"=SMALL({NPVR},ROUND(0.5*(C7-1),0)+1)", "usd"), ("p90", "P90", f"=SMALL({NPVR},ROUND(0.9*(C7-1),0)+1)", "usd"),
         ("mean", "Mean", f"=AVERAGE({NPVR})", "usd"), ("loss", "Chance of a loss", f"=COUNTIF({NPVR},\"<0\")/C7", "pct"), ("live", "NPV, live case", f"={S_('npv')}", "usd")]
MCS = {}
for i, (k_, lab, f_, fmt) in enumerate(mstat):
    rr = 6 + i
    mc.put(rr, 2, lab, "label", bold=k_ in ("p50",), indent=1)
    mc.put(rr, 3, f_, "calc", fmt, bold=k_ in ("p50",), align="right")
    MCS[k_] = mc.ref(rr, 3)
mc.section(16, "Histogram", 2, 5)
mc.heads(17, 2, ["Bin, upper edge ($M)", "", "Runs", "Share"])
NBIN = 24
HIST = (18, 18 + NBIN - 1)
for i in range(NBIN):
    rr = HIST[0] + i
    mc.put(rr, 3, f"=(MIN({NPVR})+(MAX({NPVR})-MIN({NPVR}))/{NBIN}*{i + 1})/1000000", "calc", "n2", align="right")
    mc.put(rr, 4, f'=COUNTIFS({NPVR},"<="&C{rr}*1000000)' + ("" if i == 0 else f'-SUM(D{HIST[0]}:D{rr - 1})') if i < NBIN - 1 else f"=$C$7-SUM(D{HIST[0]}:D{rr - 1})", "calc", "n0")
    mc.put(rr, 5, f"=D{rr}/$C$7", "calc", "pct")
mc.section(27, "Input ranges", 7, 14, note="Set on Inputs")
mc.heads(28, 7, ["Variable", "", "", "Low", "Most likely", "High"])
for i, (k_, lab, fm_) in enumerate([("gas", "Gas price multiplier", "x"), ("carbon", "Carbon value multiplier", "x"), ("capex", "Capital multiplier", "x"), ("util", "Utilization", "pct0")]):
    mc.put(29 + i, 7, lab, "label", indent=1)
    for j, e_ in enumerate(("lo", "ml", "hi")):
        mc.put(29 + i, 10 + j, f"=MC_{k_}_{e_}", "link", fm_)
mc.footnotes(HIST[1] + 2, ["P10 means one run in ten came out lower. Triangular ranges are on Inputs.", "NPV uses the formula on Sensitivity, which matches the DCF tab.", "New Monte Carlo draw on Inputs replaces the random numbers."], c=2, c2=5)
mc.ws.freeze_panes = "B5"

# ====================================================================================== Options Summary
ru = S["Options Summary"]
for c, w in zip("BCDEFGHIJKLMNO", [44, 10, 14, 14, 14, 14, 3, 14, 14, 14, 14, 14, 18, 14]):
    ru.ws.column_dimensions[c].width = w
ru.title("Options Summary", None, 15, units="CAD $M unless noted")
ru.section(5, "Results by option", 2, 7)
OPTS = ["A", "S4", "S1", "S2"]
ru.heads(6, 2, ["", "Unit", "A  Do nothing", "S4  Steam-ratio trim", "S1  Process heat recovery", "S2  Exhaust heat + hot-oil loop"], height=30)
cfv = lambda o, k_: ("0" if o == "A" else CF[o][k_])
RU = {}
rows_ru = [
    ("qh", "Fired heat", "MW", lambda o: f"=({BASE_QH})/1000" if o == "A" else f"='DCF'!{CF[o]['drv']['qh']}/1000", "n2"),
    ("dqh", "Fired heat saved", "MW", lambda o: "=0" if o == "A" else f"='DCF'!{CF[o]['drv']['dqh']}/1000", "n2"),
    ("rec", "Heat recovered between streams", "MW", lambda o: f"={MT['A']['total']}/1000" if o in ("A", "S4") else f"={NET[o]['rec']}/1000", "n2"),
    ("cut", "Fired heat cut at design rate", "%", lambda o: "=0" if o == "A" else f"=1-{CL(4 + OPTS.index(o))}7/$D$7", "pct"),
    ("cutYr", "Fired heat cut, average over the year", "%", lambda o: "=0" if o == "A" else f"='DCF'!{CF[o]['drv']['dqh']}/'DCF'!{CF[o]['drv']['qhBase']}", "pct"),
    ("co2", "CO2e avoided, year 1", "kt/yr", lambda o: "=0" if o == "A" else f"={CF[o]['co2']}/1000", "n1"),
    ("capex", "Capital", "$M", lambda o: "=0" if o == "A" else f"={CAPEX[o]}", "usdm"),
    ("sav", "Savings, year 1", "$M/yr", lambda o: "=0" if o == "A" else f"={CF[o]['savings']}", "usdm"),
    ("npv", "After-tax NPV", "$M", lambda o: "=0" if o == "A" else f"={CF[o]['npv']}", "usdm"),
    ("irr", "IRR", "%", lambda o: '="n/a"' if o == "A" else f"={CF[o]['irr']}", "pct"),
    ("payback", "Payback", "years", lambda o: '="n/a"' if o == "A" else f"={CF[o]['payback']}", "yrs"),
    ("low", "NPV at half gas and carbon price", "$M", lambda o: "=0" if o == "A" else f"={CF[o]['low']}", "usdm"),
    ("hurdle", "Clears the IRR hurdle", "", lambda o: '="n/a"' if o == "A" else f"={CF[o]['hurdle']}", None),
    ("units", "New units", "count", lambda o: "=0" if o == "A" else f"={UNITS_X[o]}", "int"),
]
for i, (k_, lab, unit, fn, fmt) in enumerate(rows_ru):
    rr = 7 + i
    ru.put(rr, 2, lab, "label", bold=k_ in ("npv",), indent=1)
    ru.put(rr, 3, unit, "note")
    for j, o in enumerate(OPTS):
        ru.put(rr, 4 + j, fn(o), "link", fmt, bold=k_ in ("npv",), align="right")
    RU[k_] = rr
# unit economics in the selected volume unit
ue0 = 7 + len(rows_ru) + 2
ru.section(ue0 - 1, "Unit economics", 2, 7)
UCONV = f'IF(Sel_Units="BOE",{I["boeFactor"]},1)'
UDAY = f"({Q['cap']}*1000/{UCONV})"
UYR = f"({UDAY}*365*Live_Util)"
ul = lambda a, b: f'=IF(Sel_Units="BOE","{b}","{a}")'
ru_u = [("uthr", "Throughput", ul("Mscf/d", "boe/d"), lambda c, o: f"={UDAY}", "n0"),
        ("ufuel", "Fuel burned for process heat", ul("GJ/Mscf", "GJ/boe"), lambda c, o: f"={c}{RU['qh']}*1000/{I['heaterEff']}*0.0036*24/{UDAY}", "n4"),
        ("usav", "Savings, year 1", ul("$/Mscf", "$/boe"), lambda c, o: '="–"' if o == "A" else f"={c}{RU['sav']}/{UYR}", '$#,##0.000_);($#,##0.000);"–"_)'),
        ("uco2", "CO2e avoided, year 1", ul("kg/Mscf", "kg/boe"), lambda c, o: '="–"' if o == "A" else f"={c}{RU['co2']}*1000000/{UYR}", "n2"),
        ("ucap", "Capital per flowing unit", ul("$ per Mscf/d", "$ per boe/d"), lambda c, o: '="–"' if o == "A" else f"={c}{RU['capex']}/{UDAY}", "usd"),
        ("unpv", "After-tax NPV per flowing unit", ul("$ per Mscf/d", "$ per boe/d"), lambda c, o: '="–"' if o == "A" else f"={c}{RU['npv']}/{UDAY}", "usd")]
for i, (k_, lab, unit, fn, fmt) in enumerate(ru_u):
    rr = ue0 + i
    ru.put(rr, 2, lab, "label", indent=1)
    ru.put(rr, 3, unit, "calc")
    for j, o in enumerate(OPTS):
        ru.put(rr, 4 + j, fn(CL(4 + j), o), "calc", fmt, align="right")
    RU[k_] = rr
ru.put(ue0 + len(ru_u), 2, f'=IF(Sel_Units="BOE","Barrels of oil equivalent at "&TEXT({I["boeFactor"]},"0")&" Mscf per boe (6:1, NI 51-101). ","")&"Per-unit figures use the live utilization; flowing units are the design rate."', "note")
# decision matrix
dm0 = ue0 + len(ru_u) + 3
ru.section(dm0 - 1, "Decision matrix (scores 1 to 5)", 2, 15)
ru.heads(dm0, 2, ["Criterion", "Weight", "A", "S4", "S1", "S2", "", "Score A", "Score S4", "Score S1", "Score S2", "Better when"], height=24)
for c_, t_ in ((4, "Values"), (9, "Scores")):
    x_ = ru.ws.cell(row=dm0 - 1, column=c_, value=t_)
    x_.font, x_.alignment = font(WHITE, True, 9), Alignment(horizontal="right", vertical="center")
crit = [("npv", "After-tax NPV", "w_npv", True), ("co2", "CO2e avoided", "w_co2", True), ("capex", "Capital", "w_capex", False), ("payback", "Payback", "w_payback", False),
        ("units", "New units", "w_units", False), ("low", "NPV at half prices", "w_robust", True)]
for i, (k_, lab, w, hib) in enumerate(crit):
    rr = dm0 + 1 + i
    ru.put(rr, 2, lab, "label", indent=1)
    ru.put(rr, 3, "=" + I[w], "link", "n0")
    for j in range(4):
        src = f"{CL(4 + j)}{RU[k_]}"
        ru.put(rr, 4 + j, f"={src}", "calc", {"npv": "usdm", "co2": "n1", "capex": "usdm", "payback": "yrs", "units": "int", "low": "usdm"}[k_], align="right")
    for j in range(4):
        v = f"{CL(4 + j)}{rr}"
        lo, hi = f"MIN($D{rr}:$G{rr})", f"MAX($D{rr}:$G{rr})"
        frac = f"({v}-{lo})/({hi}-{lo})"
        sc = frac if hib else f"(1-{frac})"
        ru.put(rr, 9 + j, f"=IF(ISNUMBER({v}),IF({hi}-{lo}<0.000000000001,3,1+4*{sc}),1)", "calc", "n2")
    ru.put(rr, 13, "Higher" if hib else "Lower", "note")
dmT = dm0 + 1 + len(crit)
ru.put(dmT, 2, "Weighted score", "label", bold=True)
for j in range(4):
    c_ = CL(9 + j)
    ru.put(dmT, 9 + j, f"=SUMPRODUCT($C{dm0 + 1}:$C{dmT - 1},{c_}{dm0 + 1}:{c_}{dmT - 1})/SUM($C{dm0 + 1}:$C{dmT - 1})", "calc", "n2", bold=True)
ru.total_line(dmT, 9, 12, final=True)
ru.put(dmT + 1, 2, "Rank", "label", bold=True)
for j in range(4):
    c_ = CL(9 + j)
    ru.put(dmT + 1, 9 + j, f"=RANK({c_}{dmT},$I${dmT}:$L${dmT},0)", "calc", "int", bold=True, align="right")
ru.put(dmT + 2, 2, "Recommended option", "label", bold=True)
ru.put(dmT + 2, 9, f'=INDEX($I${dm0}:$L${dm0},MATCH(1,$I${dmT + 1}:$L${dmT + 1},0))', "calc", bold=True, align="right")
ru.output(dmT + 2, 2, 12)
ru.ws.cell(row=dm0, column=9).value = "A"
ru.ws.cell(row=dm0, column=10).value = "S4"
ru.ws.cell(row=dm0, column=11).value = "S1"
ru.ws.cell(row=dm0, column=12).value = "S2"
for j in range(4):
    ru.ws.cell(row=dm0, column=9 + j).font = font(bold=True, size=8)
name("Recommended", "Options Summary", dmT + 2, 9)
RU["rank"] = dmT + 1
for nm_x, k_x, c_x in (("Out_FH_A", "qh", 4), ("Out_FH_S2", "qh", 7), ("Out_CO2_S2", "co2", 7)):
    name(nm_x, "Options Summary", RU[k_x], c_x)
inputs_tab.results(globals())
ru.ws.conditional_formatting.add(f"D{RU['hurdle']}:G{RU['hurdle']}", FormulaRule(formula=[f'D{RU["hurdle"]}="No"'], font=Font(name="Arial", color="9C0006", bold=True)))
ru.ws.conditional_formatting.add(f"D{RU['hurdle']}:G{RU['hurdle']}", FormulaRule(formula=[f'D{RU["hurdle"]}="Yes"'], font=Font(name="Arial", color="006100", bold=True)))
ru.ws.freeze_panes = "D7"

# ====================================================================================== Exergy
xg = S["Exergy"]
xg.title("Exergy Analysis", None, 16, units="kW, °C, K")
for c, w in zip("BCDEFGHIJKLMNOPQR", [10, 20, 10, 10, 11, 10, 10, 10, 10, 9, 11, 11, 12, 12, 12, 12, 11]):
    xg.ws.column_dimensions[c].width = w
T0K = f"({I['x_t0']}+273.15)"
XROWS = []
XPL = [("fired", "Fired heaters"), ("stack", "Exhaust to stack"), ("air", "Air coolers and fans"), ("rec", "Recovery exchangers"), ("loop", "Hot-oil loop")]
_st = lambda col, s_: f"'Stream Table'!${col}${srow(s_)}"
for o in ("A", "S4"):
    for i in range(MT["A"]["n"]):
        m_ = MT["A"]["d0"] + i
        XROWS.append((o, "rec", f"='Stream Matches'!$B${m_}", "exchange", f"='Stream Matches'!$T${m_}", *[f"='Stream Matches'!${c_}${m_}" for c_ in "IUJV"], None))
    for s_ in ["C1", "C2", "C3", "C4", "C5"]:
        k_ = f"*(1-MIN(0.4,Live_S4cut/100))" if (o == "S4" and s_ == "C2") else ""
        q_ = f"({_st('K', s_)}*{_st('J', s_)}{k_}-{BASEQ('cold', s_)})"
        XROWS.append((o, "fired", f"Heater {s_}", "heater", f"=MAX(0,{q_})", None, None, f"={_st('E', s_)}" if s_ == "C2" else f"={_st('E', s_)}-{q_}/MAX({_st('F', s_)}{k_},0.000001)", f"={_st('E', s_)}", None))
    for s_ in ["H1", "H2", "H3", "H4", "H5"]:
        k_ = f"*(1-MIN(0.4,Live_S4cut/100))" if (o == "S4" and s_ == "H4") else ""
        q_ = f"({_st('K', s_)}*{_st('J', s_)}{k_}-{BASEQ('hot', s_)})"
        XROWS.append((o, "air", f"Cooler {s_}", "cooler", f"=MAX(0,{q_})", f"={_st('E', s_)}+{q_}/MAX({_st('F', s_)}{k_},0.000001)", f"={_st('E', s_)}", None, None, None))
    XROWS.append((o, "stack", "Stack", "stack", f"={_st('F', 'H6')}*({_st('D', 'H6')}-{I['x_t0']})", f"={_st('D', 'H6')}", f"={I['x_t0']}", None, None, f"={_st('F', 'H6')}"))
for o in ("S1", "S2"):
    d0 = NET[o]["d0"]
    N_ = lambda c_, r_: f"'Exchanger Network'!${c_}${r_}"
    for i in range(NMX):
        r_ = d0 + i
        XROWS.append((o, "rec", f"={N_('B', r_)}", "exchange", f"={N_('F', r_)}*(1-{N_('N', r_)})", *[f"={N_(c_, r_)}" for c_ in "GHIJ"], None))
    for i in range(5):
        r_ = d0 + NMX + i
        XROWS.append((o, "fired", f"={N_('B', r_)}", "heater", f"={N_('F', r_)}", None, None, f"={N_('I', r_)}", f"={N_('J', r_)}", None))
    for i in range(5):
        r_ = d0 + NMX + 5 + i
        XROWS.append((o, "air", f"={N_('B', r_)}", "cooler", f"={N_('F', r_)}", f"={N_('G', r_)}", f"={N_('H', r_)}", None, None, None))
    XROWS.append((o, "rec", "Gas pressure drop", "power", f"=SUM('Data Sheets'!$D${HX[o]['rows']['dpkw']}:${CL(3 + NMX)}${HX[o]['rows']['dpkw']})", None, None, None, None, None))
    if o == "S2":
        H_ = lambda k_: f"'Hot Oil Loop'!{HO[k_]}"
        XROWS.append((o, "loop", "WHRU", "exchange", f"={H_('q')}", f"={H_('tin')}", f"={H_('tout')}", f"={H_('ret')}", f"={H_('supply')}", None))
        for i in range(5):
            XROWS.append((o, "loop", f"Oil to C{i + 1}", "exchange", f"='Hot Oil Loop'!$F${U0 + i}", f"={H_('supply')}", f"={H_('ret')}", f"='Hot Oil Loop'!$D${U0 + i}", f"='Hot Oil Loop'!$E${U0 + i}", None))
        XROWS.append((o, "loop", "Oil pump", "power", f"={H_('pumpKw')}", None, None, None, None, None))
    ts_ = _st("D", "H6") if o == "S1" else f"({_st('D', 'H6')}-('Hot Oil Loop'!{HO['q']}+SUMIFS('Exchanger Network'!$F${d0}:$F${d0 + NMX - 1},'Exchanger Network'!$D${d0}:$D${d0 + NMX - 1},\"H6\",'Exchanger Network'!$N${d0}:$N${d0 + NMX - 1},0))/{_st('F', 'H6')})"
    XROWS.append((o, "stack", "Stack", "stack", f"={_st('F', 'H6')}*({ts_}-{I['x_t0']})", f"={ts_}", f"={I['x_t0']}", None, None, f"={_st('F', 'H6')}"))
XB0 = 7                                             # the balance comes first, the lists it adds up sit under it
XS0 = XB0 + 22
xn = len(XROWS)
XS1 = XS0 + xn - 1
xg.section(XS0 - 2, "Exergy lost by unit", 2, 16)
xg.heads(XS0 - 1, 2, ["Option", "Place", "Unit", "Kind", "Heat or power, kW", "Hot in, °C", "Hot out, °C", "Cold in, °C", "Cold out, °C", "CP, kW/K",
                      "Tm hot, K", "Tm cold, K", "Fuel exergy, kW", "Electricity, kW", "Exergy lost, kW"], height=30)
xg.ws.column_dimensions["D"].width = 16
for i, (o, pl_, un_, kd_, q_, hi_, ho_, ci_, co_, cp_) in enumerate(XROWS):
    rr = XS0 + i
    for j, v_ in enumerate([o, dict(XPL)[pl_], un_, kd_]):
        xg.put(rr, 2 + j, v_, "calc" if str(v_).startswith("=") else "label")
    xg.put(rr, 6, q_, "calc", "n1")
    for j, v_ in enumerate([hi_, ho_, ci_, co_, cp_]):
        if v_ is not None:
            xg.put(rr, 7 + j, f'=IF(F{rr}<0.5,"",{v_[1:]})', "calc", "n1")
    tm = lambda a, b: f'=IF(OR({a}{rr}="",{b}{rr}=""),"",IF(ABS({a}{rr}-{b}{rr})<0.000001,{a}{rr}+273.15,({a}{rr}-{b}{rr})/LN(({a}{rr}+273.15)/({b}{rr}+273.15))))'
    xg.put(rr, 12, tm("G", "H"), "calc", "n2")
    xg.put(rr, 13, tm("I", "J"), "calc", "n2")
    xg.put(rr, 14, f"=F{rr}/{I['heaterEff']}*{I['x_phi']}" if kd_ == "heater" else "=0", "calc", "n1")
    xg.put(rr, 15, f"=F{rr}*{I['fanFactor']}" if kd_ == "cooler" else (f"=F{rr}" if kd_ == "power" else "=0"), "calc", "n1")
    lo_ = {"heater": f"N{rr}-F{rr}*(1-{T0K}/M{rr})", "cooler": f"F{rr}*(1-{T0K}/L{rr})+O{rr}", "exchange": f"{T0K}*F{rr}*(1/M{rr}-1/L{rr})", "power": f"F{rr}",
           "stack": f"K{rr}*((G{rr}+273.15-{T0K})-{T0K}*LN((G{rr}+273.15)/{T0K}))"}[kd_]
    xg.put(rr, 16, f"=IF(F{rr}<0.5,0,{lo_})", "calc", "n1")
# exergy carried by each stream
XT0 = XS1 + 3
xg.section(XT0 - 1, "Exergy given up or taken in by each stream", 2, 16)
xg.heads(XT0, 2, ["Stream", "Type", "", "", "Duty, kW", "In, °C", "Out, °C", "", "", "", "Tm, K", "", "", "", "Exergy, kW"])
for i, s_ in enumerate(STREAMS):
    rr = XT0 + 1 + i
    xg.put(rr, 2, s_, "label", bold=True)
    xg.put(rr, 3, f"={_st('C', s_)}", "calc")
    xg.put(rr, 6, f"={_st('K', s_)}*{_st('J', s_)}", "calc", "n1")
    xg.put(rr, 7, f"={_st('E' if s_ == 'C2' else 'D', s_)}", "calc", "n1")      # the amine boils at its target temperature
    xg.put(rr, 8, f"={_st('E', s_)}", "calc", "n1")
    xg.put(rr, 12, f"=IF(ABS(G{rr}-H{rr})<0.000001,G{rr}+273.15,(G{rr}-H{rr})/LN((G{rr}+273.15)/(H{rr}+273.15)))", "calc", "n2")
    xg.put(rr, 16, f"={_st('F', 'H6')}*((G{rr}+273.15-{T0K})-{T0K}*LN((G{rr}+273.15)/{T0K}))" if s_ == "H6" else f"=F{rr}*(1-{T0K}/L{rr})", "calc", "n1")
fin_tabs.fold(xg, XS0 - 1, XS1)                    # the two lists are folded: the balance and its chart come first
fin_tabs.fold(xg, XT0, XT0 + len(STREAMS))
XST = lambda s_: f"$P${XT0 + 1 + STREAMS.index(s_)}"
XR = lambda col: f"${col}${XS0}:${col}${XS1}"
fade(xg.ws, f"B{XS0}:P{XS1}", f'$D{XS0}=""')
xg.section(XB0 - 2, "Exergy balance by option", 2, 10)
xg.heads(XB0 - 1, 2, ["Item", "", "", "", "Unit", "Today", "S4", "S1", "S2"])
XC0 = 7                                          # first option column of the balance
XOPTS = ["A", "S4", "S1", "S2"]
XG = {}
rr = XB0
for k_, lab in XPL:
    xg.put(rr, 2, lab, "label", indent=1)
    xg.put(rr, 6, "kW lost", "note")
    for j, o in enumerate(XOPTS):
        xg.put(rr, XC0 + j, f'=SUMIFS({XR("P")},{XR("B")},"{o}",{XR("C")},"{lab}")', "calc", "n0")
    XG[k_] = rr
    rr += 1
rows_x = [("lost", "Exergy lost", "kW", lambda c, o: f"=SUM({c}{XB0}:{c}{XB0 + len(XPL) - 1})", "n0", True),
          ("fuel", "Fuel exergy burned", "kW", lambda c, o: f'=SUMIFS({XR("N")},{XR("B")},"{o}")', "n0", False),
          ("elec", "Electricity (fans, oil pump)", "kW", lambda c, o: f'=SUMIFS({XR("O")},{XR("B")},"{o}")', "n0", False),
          ("hotIn", "Released by process hot streams", "kW", lambda c, o: "=" + "+".join(XST(s_) + ("*(1-MIN(0.4,Live_S4cut/100))" if o == "S4" and s_ == "H4" else "") for s_ in ["H1", "H2", "H3", "H4", "H5"]), "n0", False),
          ("exhIn", "Turbine exhaust exergy", "kW", lambda c, o: "=" + XST("H6"), "n0", False),
          ("input", "Exergy supplied", "kW", None, "n0", True),
          ("out", "Taken up by the process", "kW", lambda c, o: "=" + "+".join(XST(s_) + ("*(1-MIN(0.4,Live_S4cut/100))" if o == "S4" and s_ == "C2" else "") for s_ in ["C1", "C2", "C3", "C4", "C5"]), "n0", False),
          ("psi", "Second-law efficiency ψ", "", None, "pct", True),
          ("res", "Balance closure (supplied − taken up − lost)", "kW", None, "n0", False)]
for k_, lab, unit, fn, fmt, bold in rows_x:
    XG[k_] = rr
    rr += 1
for k_, lab, unit, fn, fmt, bold in rows_x:
    r_ = XG[k_]
    xg.put(r_, 2, lab, "label", bold=bold, indent=1 if k_ in ("fuel", "elec", "hotIn", "exhIn", "out") else 0)
    xg.put(r_, 6, unit, "note")
    for j, o in enumerate(XOPTS):
        c = CL(XC0 + j)
        if k_ == "input":
            f_ = f"={c}{XG['fuel']}+{c}{XG['elec']}+{c}{XG['hotIn']}+{c}{XG['exhIn']}"
        elif k_ == "psi":
            f_ = f"=IF({c}{XG['input']}>0,{c}{XG['out']}/{c}{XG['input']},0)"
        elif k_ == "res":
            f_ = f"={c}{XG['input']}-{c}{XG['out']}-{c}{XG['lost']}"
        else:
            f_ = fn(c, o)
        xg.put(r_, XC0 + j, f_, "calc", fmt, bold=bold)
for k_ in ("lost", "input"):
    xg.total_line(XG[k_], 2, XC0 + 3, final=True)
xg.put(rr + 1, 2, "Dead state 15 °C; fuel exergy 1.04 × LHV. Today the fired heaters lose the most: a flame ends up as heat at 120 to 200 °C.", "note")

# ====================================================================================== with and without the project, forecast, NPV waterfall
BN = fin_tabs.benefit(globals())
FC = fin_tabs.forecast(globals())
WF = fin_tabs.waterfall_tab(globals())
first_year, bridge, by_year, cumulative = fin_tabs.benefit_charts(globals(), BN)
_w = S["With vs Without"].ws
_w.add_chart(first_year(), "J5")
_w.add_chart(bridge(), "Q5")
_w.add_chart(by_year(), "B24")
_w.add_chart(cumulative(), "N24")
S["NPV Waterfall"].ws.add_chart(fin_tabs.npv_chart(globals(), WF), "J5")
cx.ws.add_chart(fin_tabs.capital_chart(globals(), CXR), "H5")
# what each stream has to give up or take in, beside the plant quantities
from openpyxl.chart.marker import DataPoint
_c = BarChart()
_c.type, _c.gapWidth = "col", 50
_c.series.append(Series(Reference(st.ws, min_col=11, min_row=SR0, max_row=SR1), title="Duty"))
_c.set_categories(Reference(st.ws, min_col=2, min_row=SR0, max_row=SR1))
text_categories(_c)
style_chart(_c, "Heat to Remove (H) and Heat Needed (C) by Stream (kW)", w=26, h=9.4)
_c.legend = None
labels(_c, "#,##0", pos="outEnd")
_c.y_axis.delete = True
for i_, s_ in enumerate(STREAMS):
    pt_ = DataPoint(idx=i_)
    pt_.graphicalProperties.solidFill = pt_.graphicalProperties.line.solidFill = "8497B0" if s_[0] == "H" else NAVY
    _c.series[0].dPt.append(pt_)
st.ws.add_chart(_c, "F5")
# options side by side: capital against NPV, and the score
_c = BarChart()
_c.type, _c.grouping, _c.overlap, _c.gapWidth = "col", "clustered", 0, 70
for k_, t_ in (("capex", "Capital cost"), ("npv", "After-tax NPV")):
    _c.series.append(Series(Reference(ru.ws, min_col=4, max_col=7, min_row=RU[k_]), title=t_))
_c.set_categories(Reference(ru.ws, min_col=9, max_col=12, min_row=dm0))
text_categories(_c)
style_chart(_c, "Capital Cost and After-Tax NPV ($M)", w=17.6, h=6.7)
color_series(_c, ["BFBFBF", "1F3864"])
labels(_c, '$#,##0.0,,', pos="outEnd")
_c.y_axis.delete = True
ru.ws.add_chart(_c, "I5")
_c = BarChart()
_c.type, _c.gapWidth = "col", 90
_c.series.append(Series(Reference(ru.ws, min_col=9, max_col=12, min_row=dmT), title="Weighted score"))
_c.set_categories(Reference(ru.ws, min_col=9, max_col=12, min_row=dm0))
text_categories(_c)
style_chart(_c, "Weighted Score (out of 5)", w=17.6, h=5.4)
_c.legend = None
color_series(_c, ["8497B0"])
labels(_c, "0.00", pos="outEnd")
_c.y_axis.delete = True
_c.y_axis.scaling.min = 0
ru.ws.add_chart(_c, "I19")

# ====================================================================================== Checks
ck = S["Checks"]
for c, w in zip("BCDEFGHI", [60, 16, 16, 14, 12, 9, 64, 3]):
    ck.ws.column_dimensions[c].width = w
ck.title("Model Checks", None, 9, units="As listed")
ck.heads(7, 2, ["Check", "Value", "Target", "Difference", "Tolerance", "OK", "Note"])
CK = []


def chk(lab, xl, app, tol, kind="abs", note="", fmt="n2"):
    CK.append((lab, xl, app, tol, kind, note, fmt))


for o_, lab_ in (("S1", "S1"), ("S2", "S2")):
    chk(f"{o_} heat balance on the cold streams, kW", "=" + NET[o_]["balance"], "=0", 0.5, note="Recovery plus heaters equals every cold duty", fmt="n3")
    chk(f"{o_} heat balance on the hot streams, kW", "=" + NET[o_]["hotbal"], "=0", 0.5, note="Recovery plus coolers plus stack equals every hot duty", fmt="n3")
    chk(f"{o_} fired heat is not below its pinch target, kW", "=" + TG[o_]["qh"], "=" + NET[o_]["heat"], 0.5, kind="le", note="No design can beat the target", fmt="n1")
    chk(f"{o_} interval heat adds up to every stream duty, kW", "=" + HN[o_]["duty"], "=0", 0.01, note="Heat by Interval against Stream Table", fmt="n3")
    chk(f"{o_} exchangers that are not feasible, or push heat uphill (count)", "=" + HN[o_]["feas"], "=0", 0, note="Second law, interval by interval", fmt="int")
    chk(f"{o_} exchangers below the approach they need (count)", "=" + NET[o_]["approach"], "=0", 0, fmt="int")
    chk(f"{o_} exchangers with F below 0.8 (count)", "=" + NET[o_]["fmin"], "=0", 0, fmt="int")
    chk(f"{o_} exchangers whose shells are smaller than the area needed (count)", "=" + NET[o_]["short"], "=0", 0, fmt="int")
    chk(f"{o_} data sheets: failures of area, velocity or pressure drop (count)", "=" + HX[o_]["fail"], "=0", 0, fmt="int")
    chk(f"{o_} data sheets: largest heat-balance gap, kW", "=" + HX[o_]["bal"], "=0", 1, fmt="n3")
    chk(f"{o_} data sheets agree with Exchanger Sizing (largest difference)", "=" + HX[o_]["diff"], "=0", 0.001, note="Two separate calculations of the same exchanger", fmt="n5")
chk("Hot-oil loop passes every design check (1 = yes)", f"='Hot Oil Loop'!{HO['ok']}", "=1", 0, fmt="int")
chk("Heat into the oil equals heat out of it, kW", f"='Hot Oil Loop'!$F${U1 + 1}", f"='Hot Oil Loop'!{HO['q']}", 0.5, fmt="n1")
for j_, o_ in enumerate(["A", "S4", "S1", "S2"]):
    chk(f"{'Today' if o_ == 'A' else o_} exergy balance closes, share of the exergy supplied", f"='Exergy'!{CL(XC0 + j_)}{XG['res']}/'Exergy'!{CL(XC0 + j_)}{XG['input']}", "=0", 0.000001, note="Supplied less taken up less lost, amine boiling at 121 °C throughout", fmt="pct2")
for o in ["S1", "S2", "S4"]:
    rw = CF[o]["rows"]
    chk(f"{o} NPV by a second route (Excel NPV function), $", "=" + CF[o]["npv"], f"=IF(Sw_MidYear=1,{CF[o]['npv']},'DCF'!${CL(T0COL)}${rw['cash']}+NPV(Live_Disc,'DCF'!${CL(T0COL + 1)}${rw['cash']}:${CL(T0COL + YEARS)}${rw['cash']}))", 1, fmt="usd")
_yr = lambda rr: f"${CL(T0COL)}${rr}:${CL(T0COL + YEARS)}${rr}"
_fr, _bn, _wf = FC["rows"], BN["rows"], WF["rows"]
_pick = lambda k_: "=CHOOSE(Sel_No," + ",".join(f"SUM('DCF'!{_yr(CF[o]['rows'][k_])})" for o in ("S1", "S2", "S4")) + ")"
chk("Capital Cost: S2 equals network plus hot-oil loop capital, $", f"='Capital Cost'!$F${CXR['pre']}", f"={NET['S2']['capital']}+'Hot Oil Loop'!{HO['capital']}", 1, note="Built up by item against the totals on the design tabs", fmt="usd")
chk("With vs Without: heat to the air coolers today equals the DCF basis, kW", "='With vs Without'!$D$11*1000", f"='DCF'!{CF['S2']['drv']['qcBase']}", 0.5, fmt="n0")
chk("With vs Without: fired heat with the project is not negative, MW", "=0", "='With vs Without'!$F$8", 0.001, kind="le", fmt="n2")
chk("With vs Without: cost saved equals EBITDA on the DCF tab, $", f"=SUM('With vs Without'!{_yr(_bn['save'])})", _pick("pretax"), 1, note="Two routes: whole-plant cost against project savings", fmt="usd")
chk("With vs Without: net benefit equals free cash flow, $", f"=SUM('With vs Without'!{_yr(_bn['net'])})", _pick("cash"), 1, fmt="usd")
chk("Forecast: balance sheet balances in every year, $", f"=SUMPRODUCT(ABS('Forecast'!{_yr(_fr['diff'])}))", "=0", 1, fmt="usd")
chk("Forecast: cash at the end equals cash earned over the life, $", f"='Forecast'!${CL(T0COL + YEARS)}${_fr['close']}", _pick("cash") + f"+SUM('Forecast'!{_yr(_fr['cff'])})", 1, fmt="usd")
chk("NPV Waterfall: steps add up to NPV for every option, $", f"=SUMPRODUCT(ABS('NPV Waterfall'!$C${_wf['dif']}:$E${_wf['dif']}))", "=0", 1, fmt="usd")
chk("Sensitivity closed form reproduces the live NPV, $", f"='Sensitivity'!{SE['closed']}", f"='Sensitivity'!{SE['npv']}", 1, fmt="usd")
chk("Operability: at 100 %, winter, fouled, fired heat equals the design, kW", "=" + OP["r_fired"], f"=IF(AND(Op_Throughput=1,Op_Season=\"Winter\",Op_Condition=\"Fouled\",Sw_Fouling=1),IF(Sel_OpOption=\"S1\",{NET['S1']['heat']},{NET['S2']['heat']}+'Hot Oil Loop'!{HO['deficit']}),{OP['r_fired']})", 1, fmt="n1")
chk("Operability: every controlled variable has its own handle (1 = yes)", "=" + OP["dof"], "=1", 0, fmt="int")
chk("Mechanical: nozzles over their momentum limit (count)", "=" + ME["bad"], "=0", 0, note="S2 exchangers", fmt="int")
chk("Piping: pressures round the hot-oil loop close, kPa", f"='Piping'!{PIPING['p_err']}", "=0", 0.001, note="Every loss and level counted once", fmt="n3")
chk("Piping: layout checks that fail when the live case is the drawn one (count)", f"=IF(AND(Sel_Pipe=\"As drawn\",SUM('Drawings'!$E${layout_tabs.DRAWN[0]}:$E${layout_tabs.DRAWN[1]})=5),Layout_Fails,0)", "=0", 0, note="The 15 checks of drawing HR-LST-01", fmt="int")
chk("Decision weights add up to 100", f"=SUM('Options Summary'!$C${dm0 + 1}:$C${dmT - 1})", "=100", 0.001, fmt="n0")
chk("Timeline long enough for the project life plus any delay", "=Live_Life+Live_Delay", f"={YEARS}", 0, kind="le", fmt="int")
CK0 = 8
for i, (lab, xl, app, tol, kind, note, fmt) in enumerate(CK):
    rr = CK0 + i
    ck.put(rr, 2, lab, "label")
    ck.put(rr, 3, xl, "link", fmt)
    ck.put(rr, 4, app, "link", fmt)
    ck.put(rr, 5, f'=IFERROR(C{rr}-D{rr},IF(C{rr}=D{rr},0,""))', "calc", fmt)
    ck.put(rr, 6, tol, "const", "sci" if tol and tol < 0.001 else "n2")
    test = f"C{rr}<=D{rr}+{tol}" if kind == "le" else f"ABS(C{rr}-D{rr})<=F{rr}"
    ck.put(rr, 7, f'=IF(AND(ISNUMBER(C{rr}),ISNUMBER(D{rr})),IF({test},1,0),0)', "calc", "flag", align="center")
    ck.put(rr, 8, note, "note")
CK1 = CK0 + len(CK) - 1
ck.check_format(f"G{CK0}:G{CK1}")
ck.put(CK1 + 2, 2, "Checks failing", "label", bold=True)
ck.put(CK1 + 2, 7, f"=COUNTIF(G{CK0}:G{CK1},0)", "calc", "int", bold=True, align="center")
name("Checks_Failing", "Checks", CK1 + 2, 7)
ck.put(CK1 + 3, 2, "Model status", "label", bold=True)
ck.put(CK1 + 3, 7, '=IF(Checks_Failing=0,"OK","ERROR")', "calc", bold=True, align="center")
name("Model_Status", "Checks", CK1 + 3, 7)
# simulator cross-check (information)
sx0 = CK1 + 7
ck.section(sx0 - 1, "Simulator cross-check", 2, 9)
ck.heads(sx0, 2, ["Stream", "Model duty, kW", "Simulator duty, kW", "Difference", "Target", "Within 5 %", "Note"])
for i, s in enumerate(STREAMS):
    rr = sx0 + 1 + i
    ck.put(rr, 2, f"=\"{s}  \"&'Stream Table'!$U${srow(s)}", "calc")
    ck.put(rr, 3, f"='Stream Table'!$K${srow(s)}", "link", "n0")
    ck.put(rr, 4, None, "input", "n0")
    AMAP.setdefault("sim", {})[s] = {"sheet": "Checks", "ref": f"D{rr}"}
    ck.put(rr, 5, f'=IF(AND(ISNUMBER(D{rr}),C{rr}>0),D{rr}/C{rr}-1,"")', "calc", "pct")
    ck.put(rr, 6, 0.05, "const", "pct0")
    ck.put(rr, 7, f'=IF(ISNUMBER(E{rr}),IF(ABS(E{rr})<=F{rr},1,0),"")', "calc", "flag", align="center")
ck.check_format(f"G{sx0 + 1}:G{sx0 + len(STREAMS)}")
ck.ws.freeze_panes = "B8"

# ====================================================================================== the same case solved by the app, below the checks
ax0 = sx0 + len(STREAMS) + 3
ck.section(ax0, "Comparison with the Heat Recovery app: inputs", 2, 9)
ck.heads(ax0 + 1, 2, ["Input", "This workbook", "App", "Difference", "", "Same", "Unit"])
ACI = [("capacity", "Plant size", "MMscf/d", "Live_Size", "n1"), ("acidGasPct", "Acid gas", "%", "Live_Acid", "n1"), ("inletHeater", "Winter inlet heater", "1/0", "Live_Heater", "int"), ("inletPct", "Heating season", "%", "Live_Season", "n0"),
       ("dTmin", "ΔTmin", "°C", "Live_DTmin", "n1"), ("stackT", "Exhaust stack limit", "°C", "Live_Stack", "n0"), ("oilSupply", "Hot-oil supply", "°C", "Live_Oil", "n0"), ("gasPrice", "Gas price", "$/GJ", "Live_Gas", "usd2"), ("carbonPct", "Carbon realized", "%", "Live_Carbon*100", "n0"),
       ("utilPct", "Utilization", "%", "Live_Util*100", "n0"), ("discountPct", "Discount rate", "%", "Live_Disc*100", "n1"), ("life", "Project life", "yr", "Live_Life", "n0"), ("capexFactor", "Capital factor", "x", "Live_Capex", "x"), ("s4CutPct", "S4 steam cut", "%", "Live_S4cut", "n0"), ("fouling", "Fouling allowance", "1/0", "Sw_Fouling", "int")]
for i, (k_, lab_, u_, f_, fm_) in enumerate(ACI):
    rr = ax0 + 2 + i
    ck.put(rr, 2, lab_, "label")
    ck.put(rr, 3, "=" + f_, "calc", fm_)
    ck.put(rr, 4, CV[k_], "app", fm_)
    ck.put(rr, 5, f"=C{rr}-D{rr}", "calc", fm_ if fm_ not in ("int", "x") else "n2")
    ck.put(rr, 7, f"=IF(ABS(E{rr})<0.0001,1,0)", "calc", "flag", align="center")
    ck.put(rr, 8, u_, "note")
    AMAP["results"].append({"key": "in." + k_, "ref": f"D{rr}"})
ai0, ai1 = ax0 + 2, ax0 + 1 + len(ACI)
ck.check_format(f"G{ai0}:G{ai1}")
ck.put(ai1 + 1, 2, "Same inputs and default switches", "label", bold=True)
ck.put(ai1 + 1, 7, f"=IF(AND(MIN(G{ai0}:G{ai1})=1,Sw_Tax=1,Sw_MidYear=0,Sw_Pump=1,Sw_CarbonPath=1,Live_Delay=0,Sw_Dep=1,Live_Esc=0),1,0)", "calc", "flag", bold=True, align="center")
SAME = f"$G${ai1 + 1}"
RES = D["results"]
ar0 = ai1 + 5
ck.section(ar0 - 2, "Comparison with the Heat Recovery app: results", 2, 9)
ck.heads(ar0 - 1, 2, ["Result", "This workbook", "App", "Difference", "Tolerance", "Within 1 %", "Unit"])
ACR = [("S1.qhMin", "Fired-heat target, process streams", "kW", "=" + TG["S1"]["qh"], "n0"), ("S1.pinchHot", "Pinch, hot side", "°C", "=" + TG["S1"]["pinchHot"], "n1"), ("S2.qhMin", "Fired-heat target with exhaust", "kW", "=" + TG["S2"]["qh"], "n0"),
       ("base.qh", "Fired heat today", "kW", f"={BASE_QH}", "n0")]
for o in ("S1", "S2", "S4"):
    ACR += [(f"{o}.qh", f"{o} fired heat", "kW", f"='DCF'!{CF[o]['drv']['qh']}", "n0"), (f"{o}.capex", f"{o} capital", "$", "=" + CAPEX[o], "usd"), (f"{o}.npv", f"{o} after-tax NPV", "$", "=" + CF[o]["npv"], "usd"),
            (f"{o}.irr", f"{o} IRR", "%", "=" + CF[o]["irr"], "pct"), (f"{o}.co2", f"{o} CO2e avoided, year 1", "t", "=" + CF[o]["co2"], "n0"), (f"{o}.score", f"{o} decision score", "", f"='Options Summary'!{CL(9 + OPTS.index(o))}{dmT}", "n2")]
ACR += [(f"mech.{c_}.{k_}", f"{lab_}: {what}", "mm" if k_ != "S1n" else "in", "=" + ME[c_](k_), "n1") for c_, lab_ in (("C2", "Amine reboiler"), ("C5", "Inlet gas exchanger")) for k_, what in (("sh", "shell plate"), ("ts", "tubesheet"), ("S1n", "shell inlet nozzle"))]
ACR += [("loop.aW", "WHRU area", "m²", f"='Hot Oil Loop'!{HO['aW']}", "n1"), ("loop.pumpKw", "Oil pump power", "kW", f"='Hot Oil Loop'!{HO['pumpKw']}", "n1"), ("coil.dp", "WHRU gas-side pressure drop", "kPa", f"='Hot Oil Loop'!{HO['c_dp']}", "n3"), ("X.S2.psi", "S2 second-law efficiency", "%", f"='Exergy'!{CL(XC0 + 3)}{XG['psi']}", "pct"),
        ("trip.minPct", "Turbine trip, lowest reboiler duty", "%", "=" + TP["r_min"], "pct")]
for i, (k_, lab_, u_, f_, fm_) in enumerate(ACR):
    rr = ar0 + i
    v_ = RES.get(k_, "")
    ck.put(rr, 2, lab_, "label")
    ck.put(rr, 3, f_, "calc", fm_)
    ck.put(rr, 4, v_ if v_ != "" else None, "app", fm_)
    ck.put(rr, 5, f'=IF(AND(ISNUMBER(C{rr}),ISNUMBER(D{rr})),C{rr}-D{rr},"")', "calc", fm_ if fm_ != "pct" else "pct2")
    ck.put(rr, 6, 0.01, "const", "pct0")
    ck.put(rr, 7, f'=IF({SAME}=0,"n/a",IF(AND(ISNUMBER(C{rr}),ISNUMBER(D{rr})),IF(ABS(E{rr})<=F{rr}*MAX(ABS(D{rr}),0.01),1,0),IF(ISNUMBER(D{rr}),0,"n/a")))', "calc", "flag", align="center")
    ck.put(rr, 8, u_, "note")
    AMAP["results"].append({"key": k_, "ref": f"D{rr}"})
ar1 = ar0 + len(ACR) - 1
ck.check_format(f"G{ar0}:G{ar1}")
ck.put(ar1 + 1, 2, "Results outside 1 %", "label", bold=True)
ck.put(ar1 + 1, 7, f"=COUNTIF(G{ar0}:G{ar1},0)", "calc", "int", bold=True, align="center")
name("App_Differences", "Checks", ar1 + 1, 7)
ck.footnotes(ar1 + 3, ["The comparison with the app is for information: it does not feed the check badge.", "The app searches for its network; this workbook uses the list on Stream Matches. Far from the base case the two can pick different exchangers."], c2=8)

# ====================================================================================== Dashboard
db = S["Dashboard"]
for c in range(2, 26):
    db.ws.column_dimensions[CL(c)].width = 10
db.ws.column_dimensions["Z"].width = 2
db.title("Dashboard", None, 25, units="CAD $")
db.ws.row_dimensions[5].height = 28
db.ws.freeze_panes = "A6"
db.put(5, 2, "Live case", "label", bold=True)
lc = db.put(5, 4, "=Live_Case_Name", "link", bold=True, size=10)
db.ws.merge_cells("D5:G5")
lc.alignment = Alignment(horizontal="left", vertical="center")
db.ws.cell(row=5, column=2).alignment = Alignment(vertical="center")
DB_BTN = {"row": 5, "col0": 8}
# KPI strip
kp = [("Recommended option", "=Recommended", None), ("Fired heat today", f"='Options Summary'!D{RU['qh']}", '0.00" MW"'),
      ("Fired heat with S2", f"='Options Summary'!G{RU['qh']}", '0.00" MW"'), ("Fired heat cut with S2", f"='Options Summary'!G{RU['cut']}", "pct0"),
      ("CO2e avoided, year 1", f"={CF['S2']['co2']}/1000", '0.0" kt"'), ("S2 capital cost", "=" + CAPEX["S2"], "usdm"),
      ("S2 after-tax NPV", "=" + CF["S2"]["npv"], "usdm"), ("S2 IRR", "=" + CF["S2"]["irr"], "pct")]
db.ws.row_dimensions[6].height = 6
for i, (lab, f_, fmt) in enumerate(kp):
    c = 2 + i * 3
    db.ws.merge_cells(start_row=7, start_column=c, end_row=7, end_column=c + 1)
    db.ws.merge_cells(start_row=8, start_column=c, end_row=8, end_column=c + 1)
    l = db.put(7, c, lab, "note", size=8)
    l.font = font("595959", False, 8)
    l.alignment = Alignment(horizontal="left", vertical="bottom", indent=1)
    v = db.put(8, c, f_, "calc", fmt, bold=True, size=15)
    v.font = font(NAVY, True, 15)
    v.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for rr in (7, 8):
        for cc in (c, c + 1):
            cell = db.ws.cell(row=rr, column=cc)
            cell.fill = fill("F2F2F2")
            if rr == 7:
                cell.border = Border(top=Side(style="medium", color=NAVY))
db.ws.row_dimensions[7].height = 18
db.ws.row_dimensions[8].height = 28
# options at a glance
db.ws.row_dimensions[9].height = 8
db.section(10, "Options at a glance, live case", 2, 25)
GL = [("Fired heat, MW", "qh", "n2"), ("Fired heat cut", "cut", "pct0"), ("CO2e avoided, yr 1", "co2", '0.0" kt"'), ("New units", "units", "int"), ("Capital", "capex", "usdm"),
      ("After-tax NPV", "npv", "usdm"), ("IRR", "irr", "pct"), ("Payback", "payback", "yrs"), ("Weighted score", "score", "n2"), ("Rank", "rank", "int")]
OPTN = [("A", "A  Do nothing"), ("S4", "S4  Steam-ratio trim"), ("S1", "S1  Process heat recovery"), ("S2", "S2  Exhaust heat + hot-oil loop")]
db.ws.merge_cells(start_row=11, start_column=2, end_row=11, end_column=5)
db.put(11, 2, "Option", "label", bold=True).alignment = Alignment(horizontal="left", vertical="bottom")
for j, (lab, k_, fmt) in enumerate(GL):
    c = 6 + j * 2
    db.ws.merge_cells(start_row=11, start_column=c, end_row=11, end_column=c + 1)
    h = db.put(11, c, lab, "label", bold=True)
    h.alignment = Alignment(horizontal="right", vertical="bottom", wrap_text=True)
for cc in range(2, 26):
    db.ws.cell(row=11, column=cc).border = Border(bottom=Side(style="thin", color=NAVY))
db.ws.row_dimensions[11].height = 26
for i, (code, lab) in enumerate(OPTN):
    rr = 12 + i
    j_ = ["A", "S4", "S1", "S2"].index(code)
    db.ws.merge_cells(start_row=rr, start_column=2, end_row=rr, end_column=5)
    db.put(rr, 2, lab, "label")
    for j, (_, k_, fmt) in enumerate(GL):
        c = 6 + j * 2
        db.ws.merge_cells(start_row=rr, start_column=c, end_row=rr, end_column=c + 1)
        if k_ == "score":
            f_ = f"='Options Summary'!{CL(9 + j_)}{dmT}"
        elif k_ == "rank":
            f_ = f"='Options Summary'!{CL(9 + j_)}{dmT + 1}"
        else:
            f_ = f"='Options Summary'!{CL(4 + j_)}{RU[k_]}"
        cell = db.put(rr, c, f_, "link", fmt)
        cell.alignment = Alignment(horizontal="right", vertical="center")
    for cc in range(2, 26):
        db.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    db.ws.row_dimensions[rr].height = 17
    code_cell = f'"{code}"'
    db.ws.conditional_formatting.add(f"B{rr}:Y{rr}", FormulaRule(formula=[f"$B$8={code_cell}"], font=Font(name="Arial", color=NAVY, bold=True), fill=fill("E7ECF5")))
db.put(16, 2, "Shaded row = recommended option.", "note")


BAND = [(18, "Financial Benefit of the Option Picked on Inputs"), (35, "Option Economics"), (52, "What Moves NPV"), (69, "Process Design"), (86, "Operation"), (103, "Process Flow and Hot-Oil Loop")]
for r_, t_ in BAND:
    db.section(r_, t_, 2, 25)
CH_ROW = {k_: r_ + 1 for k_, r_ in zip(("ben", "econ", "drive", "proc", "op"), (18, 35, 52, 69, 86))}
db.ws.add_chart(first_year(12.2, 7.3), f"B{CH_ROW['ben']}")
db.ws.add_chart(fin_tabs.npv_chart(globals(), WF, 29.6, 7.3), f"I{CH_ROW['ben']}")
CHART_ROWS = 15
# 1 NPV by option
c1 = BarChart()
c1.type = "col"
c1.gapWidth = 80
c1.add_data(Reference(ru.ws, min_col=4, max_col=7, min_row=RU["npv"]), from_rows=True, titles_from_data=False)
c1.set_categories(Reference(ru.ws, min_col=9, max_col=12, min_row=dm0))
text_categories(c1)
style_chart(c1, "After-Tax NPV by Option ($M)")
labels(c1, '$#,##0.0,,"M"', pos="outEnd")
c1.legend = None
c1.y_axis.numFmt = '$#,##0,,"M";($#,##0,,"M")'
c1.y_axis.delete = True
color_series(c1, ["8497B0"])
db.ws.add_chart(c1, f"B{CH_ROW['econ']}")
# 2 cumulative cash (scatter on calendar years so the axis reads cleanly)
c2 = ScatterChart()
c2.scatterStyle = "lineMarker"
yr_ref = Reference(S["DCF"].ws, min_col=T0COL, max_col=T0COL + fin_tabs.OPEN, min_row=CF["S2"]["rows"]["year"])
for o in ["S1", "S2", "S4"]:
    rr = CF[o]["rows"]["cum"]
    s = Series(Reference(S["DCF"].ws, min_col=T0COL, max_col=T0COL + fin_tabs.OPEN, min_row=rr), yr_ref, title=o)
    s.marker.symbol = "none"
    c2.series.append(s)
style_chart(c2, "Cumulative After-Tax Cash Flow ($M)")
c2.x_axis.numFmt = "0"
c2.x_axis.majorUnit = 5
c2.x_axis.scaling.min = int(E["startYear"]) - 1
c2.x_axis.scaling.max = int(E["startYear"]) - 1 + fin_tabs.OPEN
c2.x_axis.tickLblPos = "low"
c2.y_axis.numFmt = '$#,##0,,"M";($#,##0,,"M")'
color_series(c2, ["8497B0", "1F3864", "A6A6A6"], line=True)
db.ws.add_chart(c2, f"N{CH_ROW['econ']}")
# 3 tornado
c4 = BarChart()
c4.type = "bar"
c4.grouping = "clustered"
c4.overlap = 100
c4.gapWidth = 40
c4.add_data(Reference(se.ws, min_col=13, max_col=14, min_row=TORD + 1, max_row=TORD + 1 + len(torn)), titles_from_data=True)
c4.set_categories(Reference(se.ws, min_col=10, min_row=TORD + 2, max_row=TORD + 1 + len(torn)))
text_categories(c4)
style_chart(c4, "Change in NPV from the Live Case ($M)")
c4.x_axis.tickLblPos = "low"
c4.y_axis.numFmt = '$#,##0,,"M";($#,##0,,"M")'
c4.x_axis.numFmt = '$#,##0,,"M";($#,##0,,"M")'
color_series(c4, ["A6A6A6", "1F3864"])
db.ws.add_chart(c4, f"B{CH_ROW['drive']}")
c4b = BarChart()
c4b.type, c4b.grouping, c4b.overlap, c4b.gapWidth = "bar", "clustered", 100, 40
c4b.add_data(Reference(se.ws, min_col=13, max_col=14, min_row=TORD + 1, max_row=TORD + 1 + len(torn)), titles_from_data=True)
c4b.set_categories(Reference(se.ws, min_col=10, min_row=TORD + 2, max_row=TORD + 1 + len(torn)))
text_categories(c4b)
style_chart(c4b, "Change in NPV from the Live Case ($M)", w=10.2, h=6.8)
c4b.x_axis.tickLblPos = "low"
c4b.y_axis.numFmt = '$#,##0,,;($#,##0,,)'
c4b.y_axis.txPr.bodyPr = RichTextProperties(rot=0, vert="horz")
color_series(c4b, ["A6A6A6", "1F3864"])
se.ws.add_chart(c4b, "D6")
# 4 MC
c8 = BarChart()
c8.type = "col"
c8.gapWidth = 15
c8.add_data(Reference(mc.ws, min_col=4, min_row=HIST[0], max_row=HIST[1]), titles_from_data=False)
c8.set_categories(Reference(mc.ws, min_col=3, min_row=HIST[0], max_row=HIST[1]))
style_chart(c8, "Monte Carlo: Spread of NPV (Runs per Bin)", None, "NPV, $M (upper edge of bin)")
c8.legend = None
c8.x_axis.numFmt = "0.0"
c8.x_axis.tickLblSkip = 3
c8.y_axis.numFmt = "0"
color_series(c8, ["8497B0"])
db.ws.add_chart(c8, f"N{CH_ROW['drive']}")
c8b = BarChart()
c8b.type, c8b.gapWidth = "col", 15
c8b.add_data(Reference(mc.ws, min_col=4, min_row=HIST[0], max_row=HIST[1]), titles_from_data=False)
c8b.set_categories(Reference(mc.ws, min_col=3, min_row=HIST[0], max_row=HIST[1]))
style_chart(c8b, "Spread of NPV over 1,000 Runs (Runs per Bin)", None, "NPV, $M (upper edge of bin)", w=14.9, h=9.4)
c8b.legend = None
c8b.x_axis.numFmt = "0.0"
c8b.x_axis.tickLblSkip = 3
c8b.y_axis.numFmt = "0"
color_series(c8b, ["8497B0"])
mc.ws.add_chart(c8b, "G5")
# 5 composite curves
c3 = ScatterChart()
c3.scatterStyle = "lineMarker"
for cx_, lab in [(4, "Hot composite"), (6, "Cold composite")]:
    xs = Reference(tt.ws, min_col=cx_, min_row=COMPO[0], max_row=COMPO[1])
    ys = Reference(tt.ws, min_col=cx_ + 1, min_row=COMPO[0], max_row=COMPO[1])
    s = Series(ys, xs, title=lab)
    s.marker.symbol = "none"
    c3.series.append(s)
style_chart(c3, "Composite Curves, Process Streams (°C)", None, "Enthalpy, kW")
color_series(c3, ["C00000", "1F3864"], line=True)
c3.x_axis.numFmt = "#,##0"
c3.y_axis.numFmt = "0"
db.ws.add_chart(c3, f"B{CH_ROW['proc']}")
# 6 TAC
c7 = ScatterChart()
c7.scatterStyle = "lineMarker"
for col_, lab in [(13, "Fired-heat target"), (14, "Cooling target")]:
    s7 = Series(Reference(tt.ws, min_col=col_, min_row=DTSW[0], max_row=DTSW[1]), Reference(tt.ws, min_col=12, min_row=DTSW[0], max_row=DTSW[1]), title=lab)
    s7.marker.symbol = "none"
    c7.series.append(s7)
style_chart(c7, "Pinch Targets by ΔTmin (MW)", None, "ΔTmin, °C")
c7.y_axis.numFmt = '0.0,'
c7.x_axis.scaling.min = 0
c7.x_axis.scaling.max = 40
c7.x_axis.majorUnit = 5
c7.x_axis.numFmt = "0"
color_series(c7, ["C00000", "1F3864"], line=True)
db.ws.add_chart(c7, f"N{CH_ROW['proc']}")
# 7 trip
c5 = ScatterChart()
c5.scatterStyle = "lineMarker"
s5 = Series(Reference(tp.ws, min_col=7, min_row=T0, max_row=T1), Reference(tp.ws, min_col=2, min_row=T0, max_row=T1), title="Delivered")
s5.marker.symbol = "none"
c5.series.append(s5)
style_chart(c5, "Turbine Trip: Reboiler Duty Delivered (% of Demand)", None, "Seconds after the trip")
c5.legend = None
c5.y_axis.numFmt = "0%"
c5.y_axis.scaling.min = 0
c5.y_axis.scaling.max = 1.05
c5.y_axis.majorUnit = 0.25
c5.x_axis.scaling.min = 0
c5.x_axis.scaling.max = 1800
c5.x_axis.majorUnit = 300
color_series(c5, ["1F3864"], line=True)
db.ws.add_chart(c5, f"B{CH_ROW['op']}")
c5b = ScatterChart()
c5b.scatterStyle = "lineMarker"
for col_, lab_ in [(4, "From the oil loop"), (6, "From the backup burner")]:
    s5 = Series(Reference(tp.ws, min_col=col_, min_row=T0, max_row=T1), Reference(tp.ws, min_col=2, min_row=T0, max_row=T1), title=lab_)
    s5.marker.symbol = "none"
    c5b.series.append(s5)
s5 = Series(Reference(tp.ws, min_col=8, min_row=T0, max_row=T1), Reference(tp.ws, min_col=2, min_row=T0, max_row=T1), title="Not delivered")
s5.marker.symbol = "none"
c5b.series.append(s5)
style_chart(c5b, "Heat to the Amine Reboiler after a Turbine Trip (kW)", None, "Seconds after the trip", w=17.5, h=6.9)
c5b.y_axis.numFmt = "#,##0"
c5b.y_axis.scaling.min = 0
c5b.x_axis.scaling.min = 0
c5b.x_axis.scaling.max = 1800
c5b.x_axis.majorUnit = 300
color_series(c5b, ["1F3864", "8497B0", "C00000"], line=True)
tp.ws.add_chart(c5b, "F14")
# 8 heat flux
c6 = ScatterChart()
c6.scatterStyle = "lineMarker"
for col_, lab_ in [(10, "Peak flux"), (11, "Limit, 8,000 Btu/h·ft²")]:
    s6 = Series(Reference(ho.ws, min_col=col_, min_row=HO_FLUX[0], max_row=HO_FLUX[1]), Reference(ho.ws, min_col=9, min_row=HO_FLUX[0], max_row=HO_FLUX[1]), title=lab_)
    s6.marker.symbol = "none"
    c6.series.append(s6)
style_chart(c6, "Amine Reboiler Heat Flux by Oil Supply Temperature (kW/m²)", None, "Oil supply, °C")
c6.x_axis.scaling.min = 140
c6.x_axis.scaling.max = 200
c6.x_axis.majorUnit = 10
color_series(c6, ["1F3864", "C00000"], line=True)
c6.series[1].graphicalProperties.line.dashStyle = "dash"
c6.series[1].graphicalProperties.line.width = 15875
db.ws.add_chart(c6, f"N{CH_ROW['op']}")
for r_ in range(17, 128):
    if db.ws.row_dimensions[r_].height is None:
        db.ws.row_dimensions[r_].height = 15
for r_, _ in BAND:
    db.ws.row_dimensions[r_].height = 16
    db.ws.row_dimensions[r_ - 1].height = 8
db.print_setup("A1:Z127")
db.ws.sheet_properties.pageSetUpPr.fitToPage = False   # Excel ignores manual breaks under fit-to-page
db.ws.page_setup.scale = 56
for r_ in (51, 102):
    db.ws.row_breaks.append(Break(id=r_))

# exergy chart
cx = BarChart()
cx.type = "bar"
cx.grouping = "stacked"
cx.overlap = 100
cx.gapWidth = 60
cx.add_data(Reference(xg.ws, min_col=XC0, max_col=XC0 + 3, min_row=XG["fired"], max_row=XG["loop"]), from_rows=True, titles_from_data=False)
cx.set_categories(Reference(xg.ws, min_col=XC0, max_col=XC0 + 3, min_row=XB0 - 1))
text_categories(cx)
for i_, (k_, lab) in enumerate(XPL):
    cx.series[i_].tx = SeriesLabel(v=lab)
style_chart(cx, "Exergy Lost by Place (kW)", w=11.7, h=8.0, legend="b")
color_series(cx, ["1F3864", "BFBFBF", "8497B0", "D6DCE4", "595959", "A6A6A6"])
cx.y_axis.numFmt = "#,##0"
cx.x_axis.scaling.orientation = "maxMin"            # today at the top
cx.y_axis.crosses = "max"
cx.x_axis.delete = False
cx.y_axis.delete = False
xg.ws.add_chart(cx, f"K{XB0 - 2}")

# ====================================================================================== drawings, redesign sweep, last band of the dashboard (layout_tabs.py)
layout_tabs.drawings(globals())
layout_tabs.sweep(globals(), TORD + len(torn) + 3)
layout_tabs.dashboard(globals())

# ====================================================================================== Cover
from openpyxl.drawing.image import Image as XLImage
from zoneinfo import ZoneInfo
cv = S["Cover"]
cv.ws.sheet_view.showGridLines = False
for c, w in zip("ABCDEFGHI", [2.5, 3, 30, 68, 4, 24, 20, 48, 3]):
    cv.ws.column_dimensions[c].width = w
for r_, h in {1: 6, 2: 26, 3: 18, 4: 6, 5: 3, 6: 10}.items():
    cv.ws.row_dimensions[r_].height = h
for c in range(1, 10):
    for r_ in range(1, 5):
        cv.ws.cell(row=r_, column=c).fill = fill(NAVY)
    cv.ws.cell(row=5, column=c).fill = fill("D9D9D9")
logo = XLImage(str(__import__("pathlib").Path(__file__).with_name("uw_logo_white.png")))
logo.height = 40
logo.width = int(40 * 676 / 156)
from openpyxl.drawing.spreadsheet_drawing import OneCellAnchor, AnchorMarker
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.utils.units import pixels_to_EMU
logo.anchor = OneCellAnchor(_from=AnchorMarker(col=2, colOff=0, row=1, rowOff=pixels_to_EMU(3)), ext=XDRPositiveSize2D(pixels_to_EMU(logo.width), pixels_to_EMU(logo.height)))
cv.ws.add_image(logo)
t_ = cv.put(2, 4, "Heat Recovery Retrofit: Sour-Gas Plant", "white", bold=True, size=16)
t_.alignment = Alignment(vertical="bottom")
t_ = cv.put(3, 4, "Engineering and Economic Model  |  CHE 482 Individual Project, University of Waterloo", "white", size=9)
t_.font = font("D6DCE4", False, 9)
t_.alignment = Alignment(vertical="center")
lab = cv.put(2, 7, "Model checks", "white", size=9)
lab.font = font("C9D3E6", True, 9)
lab.alignment = Alignment(horizontal="right", vertical="center")
bd = cv.put(2, 8, '=IF(Checks_Failing=0,"OK: all checks pass","ERROR: "&Checks_Failing&" failing")', "white", bold=True, size=9)
bd.alignment = Alignment(horizontal="center", vertical="center")
cv.ws.conditional_formatting.add("H2", FormulaRule(formula=['LEFT($H$2,2)="OK"'], font=Font(name="Arial", color="006100", bold=True), fill=fill("C6EFCE")))
cv.ws.conditional_formatting.add("H2", FormulaRule(formula=['LEFT($H$2,2)<>"OK"'], font=Font(name="Arial", color="9C0006", bold=True), fill=fill("FFC7CE")))
TEMPLATE_DATE, UPDATED = "27 Nov 2026", "24 Dec 2026"
cv.section(7, "Model summary", 3, 4)
summ = [("Last updated", UPDATED, True),
        ("Template dated", TEMPLATE_DATE, False),
        ("Status", '=IF(Checks_Failing=0,"OK: all checks pass","ERROR: "&Checks_Failing&" checks failing")', True),
        ("Live case", "=Live_Case_Name", False),
        ("Recommended option", "=Recommended", True),
        ("Fired heat, today to S2", f'=TEXT(({BASE_QH})/1000,"0.00")&" to "&TEXT(\'Options Summary\'!G{RU["qh"]},"0.00")&" MW"', False),
        ("S2 capital cost", "=" + CAPEX["S2"], False),
        ("S2 after-tax NPV", "=" + CF["S2"]["npv"], False),
        ("S2 IRR", "=" + CF["S2"]["irr"], False),
        ("Side check", '=IF(App_Differences=0,"Agrees with the Heat Recovery app","Differs from the app: see Checks")', False),
        ("Prepared by", "Trevor van den Heuvel", False)]
for i, (lab_, f_, b_) in enumerate(summ):
    rr = 8 + i
    cv.put(rr, 3, lab_, "label", bold=True)
    c_ = cv.put(rr, 4, f_, "calc", "usdm" if "NPV" in lab_ or "capital" in lab_ else "pct" if "IRR" in lab_ else None, bold=b_)
    c_.alignment = Alignment(horizontal="left", vertical="center")
    for cc in (3, 4):
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=thin)
cv.ws.conditional_formatting.add("D10", FormulaRule(formula=['LEFT($D$10,2)="OK"'], font=Font(name="Arial", color="006100", bold=True)))
cv.ws.conditional_formatting.add("D10", FormulaRule(formula=['LEFT($D$10,2)<>"OK"'], font=Font(name="Arial", color="9C0006", bold=True)))
cv.section(7, "Colour key", 6, 8)
key = [("Input", "1,234", "input", "Yours to change"), ("Constant", "1,234", "const", "Fixed value from a standard, a drawing or a data sheet"),
       ("Formula", "1,234", "calc", "Calculated on the same tab"), ("Link", "1,234", "link", "Read from another tab"),
       ("Macro output", "1,234", "macro", "Written by a macro; do not type over it"), ("From the app", "1,234", "app", "Written by the app for the side check"),
       ("Check, good", "OK", "check", ""), ("Check, bad", "ERROR", "check0", "")]
for i, (nm0, v, role, txt) in enumerate(key):
    rr = 8 + i
    c = cv.put(rr, 7, v, {"check": "calc", "check0": "calc"}.get(role, role), align="center")
    if role == "check":
        c.fill, c.font = fill("C6EFCE"), font("006100", True)
    if role == "check0":
        c.fill, c.font = fill("FFC7CE"), font("9C0006", True)
    cv.put(rr, 6, nm0, "label", bold=True)
    cv.put(rr, 8, txt or None, "note")
    for cc in (6, 7, 8):
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
cv.section(20, "Contents", 3, 4)
rr = 21
for dv_, gcol, line_, names_ in SECTIONS:
    for cc in (3, 4):
        cv.ws.cell(row=rr, column=cc).fill = fill(LGREY)
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=thin)
    c = cv.put(rr, 3, f'=HYPERLINK("#\'{dv_}\'!A1","{dv_[:-3]}")' if dv_ else "Start Here", "label", bold=True)
    c.border = Border(bottom=thin, left=Side(style="thick", color=gcol))
    cv.put(rr, 4, line_, "label", bold=True)
    rr += 1
    for n in names_:
        if n == "Cover":
            continue
        c = cv.put(rr, 3, f'=HYPERLINK("#\'{n}\'!A1","{n}")', "label")
        c.font = font("1F3864", False, 9, underline="single")
        c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        cv.put(rr, 4, DESC[n], "label")
        for cc in (3, 4):
            cv.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
        rr += 1
COVER_END = rr
cv.section(17, "Macros", 6, 8)
macros = [("Run all cases", "Fills the case table on Inputs"), ("Next / previous case", "Steps the live case"), ("Switch option", "Steps the option shown on the financial tabs"),
          ("Snapshot", "Keeps the live result in a table on Inputs"), ("Reset", "Case 1, default switches, no overrides"), ("Run operating cases", "All 12 operating cases to Operability"),
          ("New Monte Carlo draw", "Fresh random numbers"), ("Solve breakevens", "Gas price and capital at zero NPV"), ("Solve hurdle capital", "Capital at which IRR equals the hurdle"), ("Run sweep", "One input over a range, on Sensitivity"),
          ("Check model", "Recalculates and jumps to the first failing check"), ("Lock / unlock model", "Protects the formulas"), ("Expand / collapse all", "Opens or closes the folded rows and columns"),
          ("Drawing buttons", "Next, previous, zoom and PDF of a drawing"), ("Switch pipe sizes", "As drawn, or resized for the live case"), ("Switch loop values", "Design values, or the layout"),
          ("Export line list", "Piping as a .csv file"), ("Export PDF pack", "The main tabs as one PDF")]
for i, (m_, txt) in enumerate(macros):
    rr = 18 + i
    cv.put(rr, 6, m_, "label", bold=True)
    cv.put(rr, 8, txt, "note")
    for cc in (6, 7, 8):
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
cv.section(19 + len(macros), "Go to", 6, 8)
COVER_BTN_ROW = 20 + len(macros)
cv.section(COVER_END + 1, "Notes", 3, 8)
notes = ["All dollar figures are Canadian. Capital is an AACE Class 5 estimate (−30 %/+50 %) for ranking options, not for approving spending.",
         "Screening study of a representative sour-gas plant, not of a specific facility.",
         "To use the buttons: Enable Content (Windows) or Enable Macros (Mac). If Windows blocks a downloaded copy, right-click the file, Properties, Unblock."]
for i, t in enumerate(notes):
    rr = COVER_END + 2 + i
    c = cv.put(rr, 3, f"({i + 1})  {t}", "note")
    cv.ws.merge_cells(start_row=rr, start_column=3, end_row=rr, end_column=8)
    cv.ws.row_dimensions[rr].height = 14
cv.ws.sheet_view.zoomScale = 100
cv.print_setup(f"A1:I{COVER_END + 6}", landscape=True, titles=False)
cv.ws.page_setup.fitToHeight = 1

# print areas and sheet order
for n in ORDER:
    if n not in ("Dashboard", "Cover", "Model Map") and n not in DIVIDERS:
        S[n].print_setup()
mc.print_setup(f"A1:N{HIST[1] + 5}")
tp.print_setup(f"A1:N{T0 - 2}")
S["Sizing Trials"].print_setup("A1:AB60")
wb.active = 0
for n in ORDER:
    S[n].ws.sheet_view.tabSelected = n == "Cover"
wb.calculation.fullCalcOnLoad = True

# ====================================================================================== Nomenclature
import json as _json
NOM = _json.loads((__import__("pathlib").Path(__file__).resolve().parent.parent / "src" / "nomenclature.json").read_text(encoding="utf-8"))
nm_ = S["Nomenclature"]
for c, w in zip("BCDEFG", [18, 42, 70, 12, 12, 12]):
    nm_.ws.column_dimensions[c].width = w
nm_.title("Nomenclature", None, 7)
r_ = 5
def nom_block(title, rows, heads=("Tag", "Meaning", "What it is")):
    global r_
    nm_.section(r_, title, 2, 7)
    nm_.heads(r_ + 1, 2, list(heads))
    for i, row in enumerate(rows):
        rr = r_ + 2 + i
        nm_.put(rr, 2, row[0], "label", bold=True)
        nm_.put(rr, 3, row[1], "label")
        c = nm_.put(rr, 4, row[2], "note", wrap=True)
        nm_.ws.merge_cells(start_row=rr, start_column=4, end_row=rr, end_column=7)
        nm_.ws.row_dimensions[rr].height = 13.5 if len(row[2]) <= 112 else 25
        c.alignment = Alignment(vertical="center", wrap_text=True)
        for cc in range(2, 8):
            nm_.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    r_ = r_ + 2 + len(rows) + 1
nom_block("Equipment tags", NOM["tags"])
# streams, linked to the stream table so names follow the case
nm_.section(r_, "Process streams (H = hot, C = cold)", 2, 7)
nm_.heads(r_ + 1, 2, ["ID", "Stream", "Supply → target, °C", "", "Duty, kW", "Type"])
for i, sid in enumerate(STREAMS):
    rr = r_ + 2 + i
    sr = SR0 + i
    nm_.put(rr, 2, sid, "label", bold=True)
    nm_.put(rr, 3, f"='Stream Table'!U{sr}", "link")
    nm_.put(rr, 4, f"=TEXT('Stream Table'!D{sr},\"0\")&\" → \"&TEXT('Stream Table'!E{sr},\"0\")", "link")
    nm_.put(rr, 6, f"='Stream Table'!K{sr}", "link", "n0")
    nm_.put(rr, 7, f"='Stream Table'!C{sr}", "link")
    for cc in range(2, 8):
        nm_.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
r_ = r_ + 2 + len(STREAMS) + 1
nom_block("Options", NOM["options"], ("Code", "Name", "What it does"))
nom_block("Process and design terms", NOM["terms"], ("Term", "Name", "Meaning"))
nom_block("Economic terms", NOM["money"], ("Term", "Name", "Meaning"))
nm_.put(r_, 2, "Tags follow the list on Stream Matches, so E-01 can be a different exchanger in S1 and in S2.", "note")
NOM_LAST = r_
nm_.print_setup(f"A1:H{NOM_LAST}", landscape=False)

# ====================================================================================== map, dividers, and what each tab reads and feeds
CKR = f"'Checks'!$G${CK0}:$G${CK1}"
for n in ORDER:                                   # a name for the top of every tab: what the shapes on the map link to
    name("Go_" + code_name(n), n, 1, 1)
FIG = map_tabs.model_map(globals())
map_tabs.dividers(globals(), FIG)
map_tabs.strips(globals())

# percentages in text look like the ones in number cells: 30%, not 30 %
for n in ORDER:
    ws_ = S[n].ws
    for row in ws_.iter_rows():
        for c in row:
            if isinstance(c.value, str) and " %" in c.value:
                c.value = re.sub(r"(\d) %", r"\1%", c.value)
            if c.comment and " %" in c.comment.text:
                c.comment.text = re.sub(r"(\d) %", r"\1%", c.comment.text)
    for v_ in ws_.data_validations.dataValidation:
        if v_.formula1:
            v_.formula1 = re.sub(r"(\d) %", r"\1%", v_.formula1)

# hide everything outside each model area
EXTENT = {"Dashboard": (127, 26), "Inputs": (INP["end"], 15), "Sensitivity": (None, 15), "Cover": (COVER_END + 6, 9), "Model Map": MAP_END, **{n: (v, 6) for n, v in DIV_END.items()}}
PAGES = {}
for n in ORDER:
    end = S[n].finish(*EXTENT.get(n, (None, None)))
    if n not in ("Dashboard", "Cover", "Model Map") and n not in DIVIDERS:       # these three set their own page
        PAGES[n] = S[n].paginate(*end)
# code names for VBA
for i, n in enumerate(ORDER):
    S[n].ws.sheet_properties.codeName = code_name(n)
wb.properties.creator = wb.properties.lastModifiedBy = "Trevor van den Heuvel"
wb.properties.title = "Heat Recovery Retrofit: Sour-Gas Plant"
wb.properties.subject = "CHE 482 Individual Project, University of Waterloo"
wb.save(OUT)
AMAP["sheets"] = ORDER
AMAP["codes"] = {n: code_name(n) for n in ORDER}
AMAP["topPx"] = sum(xlkit.TOP) * 96 / 72
AMAP["appSheet"] = "Checks"
AMAP["names"] = NAMES
AMAP["cases"] = CASES
AMAP["op"] = {"matrixRow": OPMX}
AMAP["swform"] = SWFORM
AMAP["coverBtnRow"] = COVER_BTN_ROW
AMAP["tripDefault"] = K["TRIP_MODES"]["pilot"]["label"]
json.dump(AMAP, open(MAPOUT, "w"), indent=1)
print("pages:", ", ".join(f"{k} {v}" for k, v in PAGES.items() if v > 1))
print("built", OUT)
