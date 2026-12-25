"""Builds the Heat Recovery Retrofit Excel model (template + default case).

python3 build_model.py case.json out.xlsx map.json
"""
import json, sys, datetime
from openpyxl import Workbook
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.utils import get_column_letter as CL
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.chart import BarChart, LineChart, ScatterChart, Reference, Series
from openpyxl.chart.series import SeriesLabel
from openpyxl.chart.layout import Layout, ManualLayout
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.formatting.rule import ColorScaleRule, FormulaRule
from openpyxl.comments import Comment
from xlkit import Sheet, F, font, fill, thick, thin, hair, NAVY, NAVY2, GOLD, BLUE, GREEN, LGREY, FILL_IN, FILL_APP, WHITE

CASE = json.load(open(sys.argv[1]))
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
HORET, HOSCALE = "'HotOil'!$D$8", "'HotOil'!$D$15"
GROUPS = [("Summary", "1F3864", ["Cover", "Dashboard", "Roll-Up"]),
          ("Inputs", "0000FF", ["Toggles", "Inputs"]),
          ("Drawings", "0F6FC6", ["Flow", "GA_Live", "Drawings"]),
          ("Process design", "2F5597", ["Streams", "Targets", "Matches", "Network", "HEN", "HX_Select", "HX_Trials", "HX_S1", "HX_S2", "HotOil", "Mech", "Piping"]),
          ("Operation", "8497B0", ["Operability", "Trip", "Exergy"]),
          ("Option economics", "A6A6A6", ["Capex", "CF_S1", "CF_S2", "CF_S4", "Sensitivity", "Sweep", "MC"]),
          ("Control", "595959", ["Checks", "App_Check", "GA_Data", "Nomenclature"])]
ORDER = [n for g in GROUPS for n in g[2]]
DESC = {
    "Cover": "Model status, contents, formatting key and macros",
    "Dashboard": "Key results and charts for the live case",
    "Roll-Up": "Options side by side, decision matrix, scenario and breakeven outputs",
    "Toggles": "Live case, scenario table for the plant and the prices, switches, macros",
    "Inputs": "Engineering and economic assumptions with sources",
    "Streams": "Stream table from the plant basis: temperatures, heat-capacity flows, film coefficients",
    "Targets": "Problem table algorithm: fired-heat and cooling targets and the pinch",
    "Matches": "Which streams are paired, and the most heat each pair can exchange",
    "HEN": "Heat by stream and temperature interval, and where each exchanger works",
    "HX_Select": "Cheapest standard shell that does each duty",
    "HX_Trials": "Every arrangement tried by HX_Select, with its ratings",
    "App_Check": "Side check against the Heat Recovery app; nothing in the model depends on it",
    "HX_S1": "Exchanger data sheets, S1: feasibility, area, shell, velocities, pressure drop",
    "HX_S2": "Exchanger data sheets, S2, including the hot-oil reboiler",
    "Network": "Exchanger networks S1 and S2: areas, existing-area credit and cost",
    "HotOil": "Hot-oil loop design: WHRU, reboiler, heat-flux limit, pump, loop cost and finned coil",
    "Mech": "Wall thickness, tubesheets, baffles, nozzles, outline and weight of the S2 exchangers",
    "Flow": "Flow diagram of S2 with the live temperatures, flows, pressures and duties",
    "GA_Live": "Exchanger and coil drawings that redraw with the case; AutoCAD export",
    "Sweep": "Any driver over a range, with a full redesign at every point",
    "Drawings": "The 13 CAD sheets and the 3D views, and whether they still match the live case",
    "GA_Data": "Coordinates behind GA_Live, read by the AutoCAD export",
    "Piping": "Line sizes, loop pressure drop, pump, tank, expansion and ducts (3D layout)",
    "Capex": "Capital build-up by option",
    "CF_S1": "Annual after-tax cash flow, S1 process heat recovery",
    "CF_S2": "Annual after-tax cash flow, S2 exhaust heat and hot-oil loop",
    "CF_S4": "Annual after-tax cash flow, S4 amine steam-ratio trim",
    "Sensitivity": "NPV grids, tornado and breakevens (closed form, live)",
    "Operability": "Off-design rating, bypass sizing, control structure, tube rupture, fouling",
    "Trip": "Turbine trip: hot-oil loop ride-through and backup reboiler response, 1-second steps",
    "Exergy": "Second-law analysis: exergy lost by place and option, efficiency ψ",
    "MC": "Monte Carlo NPV, 1,000 live runs",
    "Checks": "Integrity checks on every calculation step",
    "Nomenclature": "What every tag, stream ID, option and term means",
}
TABC = {n: col for _, col, names in GROUPS for n in names}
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


# ------------------------------------------------ live drivers (Toggles) by key
CV = D["inputs"]
LIVE_NAME = {"capacity": "Live_Size", "acidGasPct": "Live_Acid", "inletHeater": "Live_Heater", "inletPct": "Live_Season", "dTmin": "Live_DTmin", "stackT": "Live_Stack", "oilSupply": "Live_Oil", "s4CutPct": "Live_S4cut"}
AMAP = {"cells": {}, "results": []}


def A(key):
    return LIVE_NAME[key]


# ====================================================================================== Inputs
inp = S["Inputs"]
for c, w in zip("BCDEF", [44, 13, 17, 84, 10]):
    inp.ws.column_dimensions[c].width = w
inp.title("Inputs and assumptions", "Blue cells are assumptions you may change. Every one has a source or is marked as a model assumption.", 6, units="Units as listed")
I = {}
B, E, C = K["BASIS"], K["ECON"], K["COST"]
OPS, FOUL, PRESS = K["OPS"], K["FOUL"], K["PRESSURE"]
row = 5


def block(title, items):
    global row
    inp.section(row, title, 2, 5)
    inp.heads(row + 1, 2, ["Assumption", "Value", "Unit", "Source or basis"])
    row += 2
    for key, label, val, unit, src, fmt in items:
        inp.put(row, 2, label, "label")
        inp.put(row, 3, val, "input", fmt)
        inp.put(row, 4, unit, "note")
        inp.put(row, 5, src, "note")
        I[key] = inp.ref(row, 3)
        name("in_" + key.replace(".", "_"), "Inputs", row, 3)
        row += 1
    row += 1


TURTON = "Turton, Bailie, Whiting and Shaeiwitz, Analysis, Synthesis, and Design of Chemical Processes, 4th ed., Appendix A"
block("Plant basis", [
    ("gasCpMolar", "Gas molar heat capacity", B["gasCpMolar"], "kJ/kmol·K", "Lean natural gas near 6 to 8 MPa; model assumption checked against GPSA Engineering Data Book, Section 13", "n1"),
    ("scf", "Standard volume of one lb-mol", 379.49, "scf/lb-mol", "Ideal gas at 60 °F and 14.696 psia (GPSA)", "n2"),
    ("lb", "Kilograms per pound", 0.45359237, "kg/lb", "Exact conversion", "n5"),
    ("amineWtPct", "MDEA strength", B["amineWtPct"], "wt %", "Typical 40 to 50 wt % MDEA (Kohl and Nielsen, Gas Purification, 5th ed.)", "n1"),
    ("amineDensity", "Amine solution density", B["amineDensity"], "kg/m³", "45 wt % MDEA near 40 °C", "n0"),
    ("mwMdea", "MDEA molar mass", 119.16, "kg/kmol", "Methyldiethanolamine, C5H13NO2", "n2"),
    ("amineCp", "Amine solution heat capacity", B["amineCp"], "kJ/kg·K", "45 wt % MDEA, 3.5 to 3.7 kJ/kg·K", "n2"),
    ("acidPickup", "Acid gas loading pick-up", B["acidPickup"], "mol/mol", "Rich minus lean loading; model assumption", "n2"),
    ("steamRatio", "Reboiler steam ratio", B["steamRatio"], "kg/L", "About 1 lb/gal of lean amine (Addington and Ness, Bryan Research & Engineering)", "n3"),
    ("steamLatent", "Steam latent heat", B["steamLatent"], "kJ/kg", "Saturated steam near 120 °C", "n0"),
    ("condenserFraction", "Condenser duty, share of reboiler duty", B["condenserFraction"], "fraction", "Model assumption", "n2"),
    ("leanAmineT", "Lean amine from regenerator", B["leanAmineT"], "°C", "Regenerator bottoms", "n1"),
    ("absorberLeanT", "Lean amine to absorber", B["absorberLeanT"], "°C", "Project basis", "n1"),
    ("richAmineT", "Rich amine from absorber", B["richAmineT"], "°C", "Project basis", "n1"),
    ("richToStripperT", "Rich amine to regenerator", B["richToStripperT"], "°C", "Project basis", "n1"),
    ("c2In", "Amine reboiler, boiling start", 119, "°C", "Reboiler linearised over 2 °C", "n1"),
    ("c2Out", "Amine reboiler, boiling end", 121, "°C", "Reboiler linearised over 2 °C", "n1"),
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
block("Film coefficients, h", [("h_" + s, f"{s} film coefficient", H_DEF[s], "kW/m²·K", "Typical values for the service (Turton Table 11.11; Sinnott, Coulson & Richardson Vol. 6)", "n2") for s in STREAMS])
block("Economics", [
    ("startYear", "First operating year", E["startYear"], "year", "Project schedule; capital spent in the year before", "yr"),
    ("hours", "Operating hours", E["hours"], "h/yr", "Project basis", "n0"),
    ("heaterEff", "Fired heater efficiency", E["heaterEfficiency"], "fraction", "Project basis", "pct"),
    ("ef", "CO2e emission factor, natural gas", E["emissionFactor"], "t/GJ", "About 50 kg CO2/GJ; ECCC National Inventory Report, Annex 6", "n3"),
    ("tax", "Income tax rate", E["taxRate"], "fraction", "Federal 15 % plus Alberta 8 %", "pct"),
    ("depYears", "Depreciation, straight line", E["depreciationYears"], "years", "Model assumption", "n0"),
    ("ccaRate", "CCA rate, Class 43.1 (heat recovery equipment)", 0.30, "per yr", "Income Tax Regulations Sch. II, Class 43.1, declining balance; half-year rule applied (conservative)", "pct0"),
    ("carbonUplift", "Accelerated carbon path, uplift on the schedule", 0.25, "fraction", "Model assumption for the Accelerated toggle", "pct0"),
    ("om", "O&M, share of capital", E["omPct"], "per yr", "Model assumption", "pct"),
    ("fanFactor", "Air-cooler fan power, share of duty", E["fanFactor"], "fraction", "Model assumption", "pct"),
    ("power", "Electricity price", E["powerPrice"], "$/MWh", "Model assumption (Alberta pool, 2025 to 2026 average range)", "usd"),
    ("kwhGj", "GJ per kWh", 0.0036, "GJ/kWh", "Exact conversion", "n4"),
])
inp.section(row, "TIER carbon price schedule", 2, 5)
inp.heads(row + 1, 2, ["Year", "Price", "Unit", "Source or basis"])
row += 2
TIER_R0 = row
for y, p in K["TIER"].items():
    inp.put(row, 2, int(y), "input", "yr", align="left")
    inp.put(row, 3, p, "input", "usd")
    inp.put(row, 4, "$/t CO2e", "note")
    inp.put(row, 5, "Canada–Alberta implementation agreement, May 2026" if int(y) <= 2027 or int(y) in (2035, 2040) else "Model assumption between published points", "note")
    row += 1
TIER_R1 = row - 1
inp.put(row, 2, "Years between points are interpolated linearly; before the first and after the last year the end price holds.", "note")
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
KERN_ = "Kern, Process Heat Transfer (1950)"
block("Exchanger rating basis (film coefficients and pressure drop)", [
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
inp.section(row, "Standard shells: 3/4 in. tubes, 1 in. triangular pitch, 2 passes", 2, 5)
inp.heads(row + 1, 2, ["Shell inside diameter, in", "Tubes", "Unit", "Source or basis"])
row += 2
_k0 = row
for sid_, nt_ in K["KERN9"]:
    inp.put(row, 2, sid_, "input", "n2", align="left")
    inp.put(row, 3, nt_, "input", "n0")
    inp.put(row, 4, "count", "note")
    inp.put(row, 5, KERN_ + ", Table 9", "note")
    row += 1
KS, KT, KN = f"'Inputs'!$B${_k0}:$B${row - 1}", f"'Inputs'!$C${_k0}:$C${row - 1}", len(K["KERN9"])
row += 1
block("Hot-oil loop and operability", [
    ("fluxMax", "Amine reboiler heat-flux limit", OPS["heatFluxMax"], "kW/m²", "8,000 Btu/h·ft², the conservative limit most authorities recommend (Bryan Research & Engineering; Lieberman)", "n1"),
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
    ("co_g", "Design gas mass velocity, minimum free area", CO["gDesign"], "kg/m²·s", "Design choice; trade-off table on HotOil", "n1"),
    ("co_duct", "Duct, transition and diverter allowance", CO["ductKpa"], "kPa", "Model assumption; confirm with the WHRU vendor", "n2"),
    ("co_r", "Gas constant, flue gas", CO["R"], "J/kg·K", "Air value", "n0"),
    ("co_p", "Exhaust pressure", CO["pAtm"], "kPa", "Near atmospheric", "n1"),
    ("co_pr", "Flue-gas Prandtl number", 0.70, "", "Air near 400 °C", "n2"),
])
block("Volume units", [
    ("boeFactor", "Gas volume per barrel of oil equivalent", 6, "Mscf/boe", "6:1 energy-equivalence convention used in Canadian reserves reporting (NI 51-101)", "n1"),
])
block("Exergy", [
    ("x_t0", "Dead-state temperature", XDK["t0"], "°C", "15 °C and 101.3 kPa reference environment", "n1"),
    ("x_phi", "Chemical exergy of natural gas / LHV", XDK["phi"], "", "Szargut, Morris and Steward (1988); Kotas, The Exergy Method of Thermal Plant Analysis (1995)", "n3"),
])
inp.section(row, "Fouling resistances (design)", 2, 5)
inp.heads(row + 1, 2, ["Service", "R_f", "Unit", "Source or basis"])
row += 2
FOUL_R0 = row
FOUL_KEYS = list(FOUL.keys())
for k_ in FOUL_KEYS:
    inp.put(row, 2, K["SERVICE_NAME"][k_], "label")
    inp.put(row, 3, FOUL[k_], "input", "n3")
    inp.put(row, 4, "m²·K/kW", "note")
    inp.put(row, 5, "TEMA RGP-T-2.4 design fouling resistances" + (" (natural gas flue gas)" if k_ == "flue" else ""), "note")
    I["foul_" + k_] = inp.ref(row, 3)
    row += 1
FOUL_R1 = row - 1
row += 1
inp.section(row, "Stream service and pressure (gas density, pressure factor, metal thickness, tube-rupture screen)", 2, 5)
inp.heads(row + 1, 2, ["Stream", "Pressure", "Unit", "Service"])
row += 2
PR_R0 = row
SERV = K["SERVICE"]
for s in STREAMS + ["OIL"]:
    inp.put(row, 2, s if s != "OIL" else "OIL (hot-oil loop)", "label")
    inp.put(row, 3, PRESS[s], "input", "n0")
    inp.put(row, 4, "kPag", "note")
    inp.put(row, 5, K["SERVICE_NAME"][SERV[s]] + ("; inlet compressor suction, from its 30 to 130 °C rise to 7,000 kPag at 75 % efficiency" if s == "C5" else ("; operating pressure, screening value" if SERV[s] == "gas" else "; screening value, confirm against the P&IDs")), "note")
    I["p_" + s] = inp.ref(row, 3)
    I["serv_" + s] = SERV[s]
    row += 1
inp.put(row, 2, "Design margin, gas", "label")
inp.put(row, 3, K["GAS_MARGIN"], "input", "pct")
inp.put(row, 5, "On top of the operating pressure, so a relief valve does not simmer; liquids are at design already", "note")
I["gasMargin"] = inp.ref(row, 3)
row += 1
row += 1
inp.section(row, "Turbine-trip backup modes", 2, 5)
inp.heads(row + 1, 2, ["Mode", "Delay, s", "Ramp, %/min", "Standby, share of duty"])
row += 2
TRIP_R0 = row
for k_, md in K["TRIP_MODES"].items():
    inp.put(row, 2, md["label"], "label")
    inp.put(row, 3, md["delay"], "input", "n0")
    inp.put(row, 4, md["ramp"], "input", "pct0")
    inp.put(row, 5, md["standby"], "input", "pct")
    row += 1
TRIP_R1 = row - 1
inp.put(row, 2, "Delay is the time before the backup burner starts adding duty; ramp is the rate per minute as a share of full reboiler duty.", "note")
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
inp.ws.freeze_panes = "C5"

# ====================================================================================== Toggles
tg = S["Toggles"]
NC_ = 9                                  # number of cases
C_LIVE, C_NOTE, C_MAC = 4 + NC_ + 1, 4 + NC_ + 2, 4 + NC_ + 4
for c, w in [(2, 44), (3, 11)] + [(4 + j, 12.5) for j in range(NC_)] + [(4 + NC_, 2.5), (C_LIVE, 13), (C_NOTE, 40), (C_NOTE + 1, 2.5), (C_MAC, 24)]:
    tg.ws.column_dimensions[CL(c)].width = w
tg.title("Toggles and scenarios", "Pick the live case here. Every tab recalculates: streams, pinch, exchangers, hot-oil loop, capital and economics.", C_MAC, units="Drivers in the units shown")
tg.section(5, "Live case", 2, C_NOTE)
tg.put(6, 2, "Live case", "label", bold=True)
CASES = ["1 Base case", "2 Kick-off basis", "3 Low gas price", "4 High gas price", "5 No carbon credit", "6 Capital +50 %", "7 Combined downside", "8 Small sour plant", "9 Large lean plant"]
CLAST = CL(3 + NC_)
tg.put(6, 4, CASES[0], "input", bold=True)
tg.ws.merge_cells("D6:F6")
name("Live_Case_Name", "Toggles", 6, 4)
tg.put(7, 2, "Case number", "label")
tg.put(7, 4, f"=MATCH(Live_Case_Name,$D$10:${CLAST}$10,0)", "calc", "int", align="left")
name("Live_Case", "Toggles", 7, 4)
name("Case_First", "Toggles", 10, 4)
tg.put(6, 7, "Choose from the list. Edit column D for your own plant; columns E on are fixed test cases.", "note")
tg.section(9, "Scenario table", 2, C_NOTE, note="Live column = selected case, then overrides")
tg.heads(10, 2, ["Driver", "Unit"] + CASES + ["", "Live"], height=36)
tg.dv_list(["D6"], f"=$D$10:${CLAST}$10", "Select the case to run")
_c1 = lambda n_: [None] * n_
DRV = [
    ("gas", "Gas price, AECO", "$/GJ", [CV["gasPrice"], 2.73, 1.50, 4.50, "=D", "=D", 1.80, "=D", "=D"], "usd2", "gasPrice", 1),
    ("esc", "Gas price escalation", "%/yr", [0, 0, 0, 0.02, 0, 0, 0, 0, 0], "pct", None, 1),
    ("carbon", "Carbon value realised, share of TIER", "%", [CV["carbonPct"] / 100, 1.0, "=D", "=D", 0, "=D", 0.5, "=D", "=D"], "pct0", "carbonPct", 0.01),
    ("capex", "Capital estimate factor", "x", [CV["capexFactor"], 1.0, "=D", "=D", "=D", 1.5, 1.3, "=D", "=D"], "x", "capexFactor", 1),
    ("util", "Utilisation", "%", [CV["utilPct"] / 100, 0.9, "=D", "=D", "=D", "=D", 0.8, 0.85, 0.95], "pct0", "utilPct", 0.01),
    ("disc", "Discount rate", "%", [CV["discountPct"] / 100, 0.10, "=D", "=D", "=D", "=D", 0.12, "=D", "=D"], "pct", "discountPct", 0.01),
    ("life", "Project life", "yr", [CV["life"], 20, "=D", "=D", "=D", "=D", 15, "=D", "=D"], "n0", "life", 1),
    ("power", "Electricity price", "$/MWh", ["=" + I["power"]] * 6 + [100, "=" + I["power"], "=" + I["power"]], "usd", None, 1),
]
PLANT = [
    ("size", "Plant size", "MMscf/d", [CV["capacity"], 100, "=D", "=D", "=D", "=D", "=D", 40, 250], "n0", "capacity", 1),
    ("acid", "Acid gas, H2S + CO2", "%", [CV["acidGasPct"], 2, "=D", "=D", "=D", "=D", "=D", 6, 0.5], "n1", "acidGasPct", 1),
    ("heater", "Winter inlet heater (1 = on)", "1/0", [CV["inletHeater"], 1, "=D", "=D", "=D", "=D", "=D", 1, 1], "int", "inletHeater", 1),
    ("season", "Heating season, share of operating hours", "%", [CV["inletPct"], 58, "=D", "=D", "=D", "=D", "=D", "=D", "=D"], "n0", "inletPct", 1),
    ("dtmin", "Minimum approach, ΔTmin", "°C", [CV["dTmin"], 10, "=D", "=D", "=D", "=D", "=D", "=D", "=D"], "n1", "dTmin", 1),
    ("stack", "Exhaust stack limit", "°C", [CV["stackT"], 150, "=D", "=D", "=D", "=D", "=D", "=D", "=D"], "n0", "stackT", 1),
    ("oil", "Hot-oil supply temperature", "°C", [CV["oilSupply"], 165, "=D", "=D", "=D", "=D", "=D", "=D", "=D"], "n0", "oilSupply", 1),
    ("s4cut", "S4 cut in the amine steam ratio", "%", [CV["s4CutPct"], 15, "=D", "=D", "=D", "=D", "=D", "=D", "=D"], "n0", "s4CutPct", 1),
]
TOGR = {}
def drv_rows(rows_, r0):
    for i, (k_, lab, unit, vals, fmt, appk, mult) in enumerate(rows_):
        rr = r0 + i
        tg.put(rr, 2, lab, "label")
        tg.put(rr, 3, unit, "note")
        for j, v in enumerate(vals):
            if v == "=D":
                tg.put(rr, 4 + j, f"=$D{rr}", "calc", fmt)
            else:
                tg.put(rr, 4 + j, v, "link" if isinstance(v, str) else "input", fmt)
        if appk:
            AMAP["cells"][appk] = {"sheet": "Toggles", "ref": f"D{rr}", "mult": mult}
        TOGR[k_] = rr


for cc in range(2, C_NOTE + 1):
    for rr_ in (11, 20):
        tg.ws.cell(row=rr_, column=cc).border = Border(bottom=hair)
tg.put(11, 2, "Prices and economics", "label", bold=True)
drv_rows(DRV, 12)
tg.put(20, 2, "Plant and design", "label", bold=True)
drv_rows(PLANT, 21)
OF = 10                                  # everything below the scenario table
# overrides
tg.section(20 + OF, "Overrides (left blank in normal use; macros write here)", 2, C_NOTE)
OVR = [("Ovr_Gas", "Gas price override", "$/GJ", None, "usd2", "Used by the breakeven macro"),
       ("Ovr_Capex", "Capital factor override", "x", None, "x", "Used by the breakeven macro")]
for i, (nm, lab, unit, v, fmt, note) in enumerate(OVR):
    rr = 21 + OF + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 3, unit, "note")
    tg.put(rr, 4, v, "input", fmt)
    tg.put(rr, 5, note, "note")
    name(nm, "Toggles", rr, 4)
OF -= 4
# live column
LIVE = {}
for k_, lab, unit, vals, fmt, appk, mult in DRV + PLANT:
    rr = TOGR[k_]
    base = f"INDEX($D${rr}:${CLAST}${rr},Live_Case)"
    f_ = {"gas": f"=IF(ISNUMBER(Ovr_Gas),Ovr_Gas,{base})", "carbon": f"={base}*Sw_Carbon", "capex": f"=IF(ISNUMBER(Ovr_Capex),Ovr_Capex,{base})",
          "util": f"=MAX(0.05,MIN(1,{base}))", "life": f"=MAX(5,MIN({YEARS},ROUND({base},0)))"}.get(k_, "=" + base)
    swi = [q[0] for q in DRV + PLANT].index(k_) + 1
    f_ = f"=IF(AND(Swp_On={swi},ISNUMBER(Swp_Value)),Swp_Value,{f_[1:]})"
    tg.put(rr, C_LIVE, f_, "calc", fmt, bold=True)
    name({"dtmin": "Live_DTmin", "s4cut": "Live_S4cut"}.get(k_, "Live_" + k_.capitalize()), "Toggles", rr, C_LIVE)
    tg.ws.cell(row=rr, column=C_LIVE).fill = fill("D9E1F2")
# switches
tg.section(28 + OF, "Switches", 2, C_NOTE)
SWFORM = {}
SW = [("Sw_Carbon", "Carbon credits counted", "On", "Turns the carbon saving on or off in every cash flow"),
      ("Sw_Tax", "Income tax applied", "On", "Off shows pre-tax economics"),
      ("Sw_Fouling", "Fouling allowance in exchanger sizing", "On" if CV["fouling"] else "Off", "Off sizes every exchanger clean"),
      ("Sw_Pump", "Pump and compression power charged", "On", "Oil pumping and gas pressure drop offset the fan-power saving"),
      ("Sw_MidYear", "Mid-year discounting", "Off", "Off discounts at year end; On shifts cash flows half a year earlier")]
for i, (nm, lab, v, note) in enumerate(SW):
    rr = 29 + OF + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 4, v, "input" if not str(v).startswith("=") else "link", align="center")
    tg.put(rr, 5, f'=IF(D{rr}="On",1,0)', "calc", "flag", align="center")
    tg.put(rr, 6, note, "note")
    name(nm, "Toggles", rr, 5)
    name(nm.replace("Sw_", "SwIn_"), "Toggles", rr, 4)
    SWFORM[nm] = v
    tg.dv_list([f"D{rr}"], "On,Off")
    if nm == "Sw_Fouling":
        AMAP["cells"]["fouling"] = {"sheet": "Toggles", "ref": f"D{rr}", "map": {"1": "On", "0": "Off"}}
tg.section(35 + OF, "Selections", 2, C_NOTE)
SELS = [("Sel_Option", "Option shown on Sensitivity and run by Monte Carlo", "S2", "S1,S2,S4"),
        ("Sel_OpOption", "Option rated on Operability", "S2", "S1,S2"),
        ("Op_Throughput", "Operating case: throughput", 1.0, "1,0.75,0.5"),
        ("Op_Season", "Operating case: season", "Winter", "Winter,Summer"),
        ("Op_Condition", "Operating case: exchanger condition", "Fouled", "Clean,Fouled"),
        ("Trip_Mode", "Turbine trip: backup reboiler standby mode", K["TRIP_MODES"]["pilot"]["label"], ",".join(m_["label"] for m_ in K["TRIP_MODES"].values()))]
for i, (nm, lab, v, opts) in enumerate(SELS):
    rr = 36 + OF + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 4, v, "input", "pct0" if nm == "Op_Throughput" else None, align="center")
    name(nm, "Toggles", rr, 4)
    tg.dv_list([f"D{rr}"], opts)
tg.put(42 + OF, 2, "Volume units for per-unit metrics", "label")
tg.put(42 + OF, 4, "BOE" if CV["units"] else "Mscf", "input", None, align="center")
AMAP["cells"]["units"] = {"sheet": "Toggles", "ref": f"D{42 + OF}", "map": {"1": "BOE", "0": "Mscf"}}
name("Sel_Units", "Toggles", 42 + OF, 4)
tg.dv_list([f"D{42 + OF}"], "Mscf,BOE")
tg.put(42 + OF, 6, "Pick BOE to show Roll-Up unit economics per barrel of oil equivalent (6:1)", "note")
tg.put(36 + OF, 6, "S1 and S2 can be rated; S4 adds no exchangers", "note")
tg.put(41 + OF, 6, "Pilot lit is the recommended standby (see Trip)", "note")
for i, (nm, lab, v, opts, note) in enumerate([
        ("Sel_Pipe", "Pipe and valve sizes on Piping", "As drawn", "As drawn,Sized for live case", "Sized for live case picks the smallest standard size within each line's limit"),
        ("Sel_Loop", "Loop pressure drop, oil volume and metal", "Design values", "Design values,From the layout", "From the layout feeds the Piping results to the pump, the cash flows and the turbine trip")]):
    rr = 43 + OF + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 4, v, "input", None, align="center")
    tg.ws.merge_cells(start_row=rr, start_column=4, end_row=rr, end_column=5)
    tg.put(rr, 6, note, "note")
    name(nm, "Toggles", rr, 4)
    tg.dv_list([f"D{rr}"], opts)
OF += 2
tg.section(44 + OF, "Monte Carlo ranges", 2, C_NOTE)
tg.heads(45 + OF, 2, ["Variable", "Unit", "Low", "Most likely", "High", "Basis"])
MCV = [("gas", "Gas price multiplier", "x", 0.6, 1.0, 1.6, "Range around the AER ST98 forecast; assumption"),
       ("carbon", "Carbon value multiplier", "x", 0.2, 0.8, 1.0, "TIER credits have traded well below the headline price"),
       ("capex", "Capital multiplier", "x", 0.7, 1.0, 1.5, "AACE Class 5, −30 %/+50 %"),
       ("util", "Utilisation", "%", "=MAX(0.4,Live_Util-0.15)", "=Live_Util", "=MIN(1,Live_Util+0.05)", "Throughput decline or outages; assumption")]
for i, (k_, lab, unit, lo, ml, hi, basis) in enumerate(MCV):
    rr = 46 + OF + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 3, unit, "note")
    fmt = "pct0" if k_ == "util" else "x"
    for j, v in enumerate([lo, ml, hi]):
        tg.put(rr, 4 + j, v, "calc" if str(v).startswith("=") else "input", fmt)
        name(f"MC_{k_}_{['lo','ml','hi'][j]}", "Toggles", rr, 4 + j)
    tg.put(rr, 7, basis, "note")
tg.section(5, "Macros", C_MAC, C_MAC)
tg.section(52 + OF, "Commercial, tax and hurdle settings", 2, C_NOTE)
COMM = [("Sw_CarbonPath", "Carbon price path", "Legislated", "Legislated,Frozen,Accelerated", '=MATCH(D{r},{{"Legislated","Frozen","Accelerated"}},0)', "int",
         "Frozen holds the first-year TIER price; Accelerated lifts the schedule by the uplift on Inputs"),
        ("Live_Delay", "Commercial operation delay", 0, "0,1,2", "=D{r}", "int", "Years between capital spend and first operation; savings start later, capital does not move"),
        ("Sw_Dep", "Tax depreciation", "Straight line", "Straight line,CCA Class 43.1", '=IF(D{r}="Straight line",1,2)', "int",
         "CCA: 30 % declining balance with the half-year rule"),
        ("Hurdle", "IRR hurdle rate", 0.12, None, "=D{r}", "pct", "Flags on Roll-Up and the option tabs; Solve hurdle capital uses it")]
for i, (nm, lab, v, opts, f_, fmt, note) in enumerate(COMM):
    rr = 53 + OF + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 4, v, "input", "pct" if nm == "Hurdle" else None, align="center")
    tg.put(rr, 5, f_.format(r=rr), "calc", fmt, align="center")
    tg.put(rr, 6, note, "note")
    name(nm, "Toggles", rr, 5)
    name(nm.replace("Sw_", "SwIn_").replace("Live_", "In_").replace("Hurdle", "In_Hurdle"), "Toggles", rr, 4)
    if opts:
        tg.dv_list([f"D{rr}"], opts)
tg.put(57 + OF, 2, "Model lock", "label")
tg.put(57 + OF, 4, "Unlocked", "calc", align="center", bold=True)
tg.put(57 + OF, 6, "Written by the Lock model and Unlock model macros. Locked: only blue input cells can be edited; no password.", "note")
name("Model_Lock", "Toggles", 57 + OF, 4)
tg.put(59 + OF, 2, "Buttons on the right run the macros. Results land on Roll-Up and Operability; every macro restores the live case it found.", "note")
tg.ws.freeze_panes = "C5"

# ====================================================================================== Streams
st = S["Streams"]
for c, w in zip("BCDEFGHIJKLMNOPQRSTUVWXY", [30, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 14, 40, 10, 11, 12, 12]):
    st.ws.column_dimensions[c].width = w
st.title("Stream table", "Eleven streams built from the plant size, acid gas and basis on Toggles and Inputs.", 25, units="kW, kW/K, °C")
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
    st.put(rr, 4, f_, "link" if k_ == "cap" else "calc", "n3")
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
    st.put(rr, 22, SERV[s], "input")
    st.put(rr, 23, 1 if s in ("C2", "C4", "H4") else 0, "input", "flag")
    st.put(rr, 24, 1 if s == "C2" else 0, "input", "flag")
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
st.footnotes(SR1 + 6, ["The amine reboiler (C2) boils at its outlet temperature; the glycol reboiler keeps its temperature rise because the glycol heats as water leaves.",
                       "Shift = ΔTmin/2, plus the extra gas-film approach for the exhaust. Hot streams shift down, cold streams shift up."],
             "Plant basis, film coefficients, fouling, pressures and the design margin from Inputs; size, acid gas, inlet heater, stack limit and ΔTmin from Toggles.", c2=25)
st.ws.freeze_panes = "C7"

# ====================================================================================== Targets
tt = S["Targets"]
for c, w in zip("BCDEFGHIJKLMNOPQRSTU", [10, 11, 11, 11, 11, 11, 13, 13, 10, 10, 10, 11, 11, 11, 11, 11, 13, 13, 10, 10]):
    tt.ws.column_dimensions[c].width = w
tt.title("Pinch targets: problem table algorithm", "Linnhoff and Flower cascade on shifted temperatures; left: process streams (S1 basis), right: with turbine exhaust (S2 basis).", 21, units="kW, °C")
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
        tt.put(rr, c0 + 1, f"=IF('Streams'!${inc}${srow(s)}=1,'Streams'!${col}${srow(s)},\"\")", "link", "n2")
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
tt.section(CC0 - 1, "Composite curves, process streams", 2, 10)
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
tt.put(CC0 + NB + 1, 2, "Plot heat across and temperature up. The cold curve starts at the cooling target, so the curves come closest at the pinch.", "note")
# fired-heat target for a range of ΔTmin: the largest shortfall above any stream end
DT0 = CC0
DTL = [4, 6, 8, 10, 12, 15, 20, 25, 30, 35, 40]
tt.section(DT0 - 1, "Targets against ΔTmin, process streams", 12, 20)
tt.heads(DT0, 12, ["ΔTmin, °C", "Fired heat, kW", "Cooling, kW"])
HLP = CC0 + NB + 5
tt.section(HLP - 2, "Working: shortfall of heat above each stream end, kW, by ΔTmin", 2, 20)
tt.heads(HLP - 1, 2, ["Stream end"] + [""] * len(DTL))
for j, d_ in enumerate(DTL):
    tt.put(HLP - 1, 3 + j, f"=L{DT0 + 1 + j}", "calc", "n0", bold=True)
for i in range(NB):
    s_ = STREAMS[i // 2]
    rr = HLP + i
    tt.put(rr, 2, f"{s_} {'in' if i % 2 == 0 else 'out'}", "label")
    end = f"'Streams'!${'D' if i % 2 == 0 else 'E'}${srow(s_)}"
    for j in range(len(DTL)):
        hd = f"{CL(3 + j)}${HLP - 1}/2"
        T_ = f"({end}{'-' if s_[0] == 'H' else '+'}{hd})"
        above = lambda typ, sg: f'SUMPRODUCT(({SC["type"]}="{typ}")*({SC["inP"]}=1)*{SC["cp"]}*((({SC["warm"]}{sg}{hd})>{T_})*(({SC["warm"]}{sg}{hd})-IF(1,{T_})-(({SC["cool"]}{sg}{hd})>{T_})*(({SC["cool"]}{sg}{hd})-{T_}))))'
        tt.put(rr, 3 + j, f"=IF('Streams'!$O${srow(s_)}=1,{above('cold', '+')}-{above('hot', '-')},0)".replace(f"IF(1,{T_})", T_), "calc", "n0")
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
ma = S["Matches"]
MAH = ["Exchanger", "Hot stream", "Cold stream", "Through hot oil", "Duty cap, kW", "CP hot, kW/K", "CP cold, kW/K", "Hot in, °C", "Cold in, °C", "Boils at one T", "ΔT needed, °C",
       "Hot stream has, kW", "Cold stream needs, kW", "Hot-end limit, kW", "Cold-end limit, kW", "Exhaust limit, kW", "Most possible, kW", "Exists today", "Duty, kW", "Hot out, °C", "Cold out, °C", "What sets the duty", "Hot stream name", "Cold stream name", "Why this pair"]
for c, w in zip(range(2, 2 + len(MAH)), [11, 10, 10, 11, 11, 11, 11, 10, 10, 9, 10, 12, 12, 12, 12, 12, 12, 9, 12, 10, 10, 34, 40, 40, 94]):
    ma.ws.column_dimensions[CL(c)].width = w
ma.title("Stream matches", "Pick a hot and a cold stream for each exchanger. The duty is the smallest of the limits shown, so no approach is ever broken.", 1 + len(MAH), units="kW and °C")
ma.section(5, "Rules", 2, 9)
for i, (k_, lab_, v_, u_, fm_, nt_) in enumerate([("minDuty", "Smallest duty worth a new exchanger", K["MIN_DUTY"], "kW", "n0", "Below this the heat stays with the heaters and coolers"),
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
    ma.total_line(d1 + 1, 2, 1 + len(MAH))
    MT[opt] = {"d0": d0, "d1": d1, "n": n_, "total": ma.ref(d1 + 1, 20), "col": lambda L_, d0=d0, d1=d1: f"'Matches'!${L_}${d0}:${L_}${d1}"}
    mrow = d1 + 4
ma.footnotes(mrow, ["Duties are worked out from the top of each list down. Put the match that needs the hottest part of a hot stream first, and the match that starts a cold stream first.",
                    "Hot-end limit keeps hot in − cold out at the approach; cold-end limit keeps hot out − cold in at the approach. A stream that boils at one temperature has no hot-end limit once its approach is met.",
                    "The pairs come from the interval table on HEN: heat can only pass from an interval to the same one or a cooler one.",
                    "H6 to C4 stays below the smallest duty at 100 MMscf/d and switches on by itself in larger plants."],
             "Pairing after Linnhoff and Hindmarsh (1983); temperatures and heat-capacity flows from Streams.", c2=1 + len(MAH))
ma.ws.freeze_panes = "F5"
BASEQ = lambda key, sid: f"SUMIFS({MT['A']['col']('T')},{MT['A']['col']('C' if key == 'hot' else 'D')},\"{sid}\")"

# ====================================================================================== Network
nw = S["Network"]
NCOLS = ["ID", "Type", "Hot", "Cold", "Duty, kW", "Hot in", "Hot out", "Cold in", "Cold out", "Area clean, m²", "Boils at one T", "Exists today", "Loop",
         "h hot", "h cold", "U clean", "U clean, W/m²K", "R_f hot", "R_f cold", "U design", "ΔT hot end", "ΔT cold end", "Approach needed", "Approach met",
         "LMTD, °C", "F", "F ≥ min", "Area required, m²", "Area at rated U, m²", "Area needed, m²", "Shells", "Shell ID, in", "Tubes per shell", "Area installed, m²",
         "Installed ≥ required", "Pair", "Existing area, m²", "Credit used, m²", "Status", "Added area, m²", "Costed area, m²", "Costed shells", "F_BM", "Installed cost, $", "New unit"]
NW = [9, 10, 6, 6, 11, 9, 9, 9, 13, 11, 9, 9, 6, 7, 7, 8, 9, 8, 8, 8, 9, 9, 10, 9, 9, 8, 7, 11, 11, 11, 8, 9, 9, 11, 10, 8, 11, 11, 20, 10, 11, 8, 8, 13, 7]
for i, w in enumerate(NW):
    nw.ws.column_dimensions[CL(2 + i)].width = w
nw.title("Exchanger networks", "Recovery exchangers from Matches, sizes from HX_Select, then the heaters and coolers that finish each stream.", 1 + len(NCOLS), units="kW, °C, m², CAD $", badge_col=2 + NCOLS.index("Installed cost, $"))
NET = {}
NMX = 6
NBLK = NMX + 5 + 5
NC = {h: CL(2 + i) for i, h in enumerate(NCOLS)}
ATUBE = f"PI()*{I['tubeOd']}*{I['tubeL']}"
HEATN = {opt: 6 + b * (NBLK + 21) + 1 for b, opt in enumerate(["S1", "S2"])}
# HX_Select results live in one row per exchanger: columns fixed here so Network, HotOil and the data sheets can point at them
SELKEYS = [("S1", i) for i in range(NMX)] + [("S2", i) for i in range(NMX)] + [("A", i) for i in range(len(MLIST["A"]))]
SELROW = {k_: 8 + i for i, k_ in enumerate(SELKEYS)}
SELC = {}
for i, k_ in enumerate(["key", "hot", "cold", "oil", "coil", "q", "thi", "tho", "tci", "tco", "iso", "hh", "hc", "rf", "svh", "svc", "phh", "phc", "mh", "mc", "ph", "pc", "ht", "d1", "d2", "lm", "ud", "af", "R", "P"]
                       + [f"F{n}" for n in range(1, 8)] + ["n0", "hpd", "lpd", "fp", "fbm", "svT", "svS", "pT", "pS", "mT", "mS", "hdT", "hdS", "rhoT", "muT", "kT", "prT", "rhoS", "muS", "kS", "prS", "dpT", "vT", "dpS", "wall",
                          "best", "ns", "np", "sid", "nt", "bs", "F", "areq", "ar", "ainst", "cost", "ok"]):
    SELC[k_] = CL(2 + i)
sel = lambda key, col: f"'HX_Select'!${SELC[col]}${SELROW[key]}"
for b, opt in enumerate(["S1", "S2"]):
    d0 = HEATN[opt]
    r0 = d0 - 1
    nw.section(r0 - 1, f"{opt}: {'process heat recovery' if opt == 'S1' else 'exhaust heat with hot-oil loop, plus compressor heat'}", 2, 1 + len(NCOLS))
    nw.heads(r0, 2, NCOLS, height=36)
    md0 = MT[opt]["d0"]
    M_ = lambda L_, i: f"'Matches'!${L_}${md0 + i}"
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
        put("Existing area, m²", f"=IF({dz},SUMIFS('HX_Select'!${SELC['ainst']}${SELROW[('A', 0)]}:${SELC['ainst']}${SELROW[('A', 1)]},'HX_Select'!${SELC['hot']}${SELROW[('A', 0)]}:${SELC['hot']}${SELROW[('A', 1)]},D{rr},'HX_Select'!${SELC['cold']}${SELROW[('A', 0)]}:${SELC['cold']}${SELROW[('A', 1)]},E{rr}),0)", "n1")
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
        q_ = f"MAX(0,'Streams'!$K${sr}*'Streams'!$J${sr}-{doneq})"
        first = d0 + NMX + (0 if heat else 5)
        nw.put(rr, 2, f'=IF(F{rr}>=0.5,"{"F" if heat else "AC"}-"&TEXT(COUNTIF($F${first}:$F{rr},">=0.5"),"00"),"")', "calc")
        nw.put(rr, 3, f'=IF(F{rr}>=0.5,"{"heater" if heat else "cooler"}","")', "calc")
        nw.put(rr, 4, f'=IF(F{rr}>=0.5,"{"HU" if heat else s_}","")', "calc")
        nw.put(rr, 5, f'=IF(F{rr}>=0.5,"{s_ if heat else "CU"}","")', "calc")
        nw.put(rr, 6, f"={q_}", "calc", "n0")
        if heat:
            nw.put(rr, 9, f"=IF(F{rr}>=0.5,IF('Streams'!$X${sr}=1,'Streams'!$E${sr},'Streams'!$E${sr}-F{rr}/'Streams'!$F${sr}),\"\")", "calc", "n1")
            nw.put(rr, 10, f"=IF(F{rr}>=0.5,'Streams'!$E${sr},\"\")", "calc", "n1")
        else:
            nw.put(rr, 7, f"=IF(F{rr}>=0.5,'Streams'!$E${sr}+F{rr}/'Streams'!$F${sr},\"\")", "calc", "n1")
            nw.put(rr, 8, f"=IF(F{rr}>=0.5,'Streams'!$E${sr},\"\")", "calc", "n1")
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
             ("Exhaust heat left above the stack limit, kW", "=0" if opt == "S1" else f"='Streams'!$K${srow('H6')}*'Streams'!$J${srow('H6')}-SUMIFS(F{d0}:F{d1},D{d0}:D{d1},\"H6\")", "n0")]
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

# ====================================================================================== HotOil
ho = S["HotOil"]
for c, w in zip("BCDEFGHIJKLMNOP", [56, 12, 12, 12, 12, 12, 12, 12, 13, 12, 12, 12, 12, 12, 12]):
    ho.ws.column_dimensions[c].width = w
ho.title("Hot-oil loop", "Turbine exhaust heats oil in a WHRU; the oil heats the amine reboiler. Sized against the 8,000 Btu/h·ft² heat-flux limit.", 16, units="kW, °C, m², CAD $")
HO = {}
ho.section(5, "Design conditions", 2, 7)
n0 = S["Network"]
s2 = NET["S2"]
NETR = lambda col: f"'Network'!${col}${s2['d0']}:${col}${s2['d1']}"
items = [
    ("supply", "Oil supply temperature", "°C", "=" + A("oilSupply"), "link", "n1"),
    ("dTmin", "ΔTmin", "°C", "=" + A("dTmin"), "link", "n1"),
    ("ret", "Oil return temperature", "°C", None, "calc", "n1"),
    ("tin", "Exhaust in, after any direct coil", "°C", f"=IF(SUM({NETR('N')})>0,_xlfn.MAXIFS({NETR('G')},{NETR('N')},1),'Streams'!$D${srow('H6')})", "calc", "n1"),
    ("cpx", "Exhaust CP", "kW/K", f"='Streams'!$F${srow('H6')}", "link", "n3"),
    ("hx", "Exhaust film coefficient", "kW/m²K", f"='Streams'!$G${srow('H6')}", "link", "n3"),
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
ho.section(U0 - 2, "Loop exchangers (one per process stream; network matches merged)", 2, 16)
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
    ho.put(rr, 2, lab, "label", bold=k_ in ("total", "capital", "aW"))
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
    hs_ = lambda k_: f"'HX_Select'!${SELC[k_]}${SELROW[('S2', 0)]}:${SELC[k_]}${SELROW[('S2', NMX - 1)]}"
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
ho.section(5, "Why 165 °C: reboiler heat flux against oil supply", 9, 13)
ho.heads(FX0, 9, ["Oil supply, °C", "Peak flux, kW/m²", "Limit, kW/m²", "Within limit"])
for i in range(13):
    rr = FX0 + 1 + i
    ho.put(rr, 9, 140 + 5 * i, "input", "n0", align="left")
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
ho.section(CB0 - 1, "WHRU finned coil (Briggs and Young heat transfer, Robinson and Briggs pressure drop)", 2, 17)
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
    ho.put(rr, 6, G, "input", "n0", align="center")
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
ho.put(TG0 + len(CO["gList"]) + 2, 6, "Faster gas shrinks the coil but raises the pressure drop. Confirm the coil with the WHRU vendor and the exhaust limit with the turbine maker.", "note")
ho.ws.freeze_panes = "B5"

# ====================================================================================== HX_Select
# For each exchanger: trial arrangements (shells in series, parallel trains, the next few shell sizes), every one rated; the cheapest that passes wins.
hs = S["HX_Select"]
NPAR, NSER, NSTEP = [1, 2, 3, 4, 5, 6, 8], [0, 1], 9
NTRY = len(NPAR) * len(NSER) * NSTEP
LASTC = 1 + len(SELC)
for c in range(2, LASTC + 1):
    hs.ws.column_dimensions[CL(c)].width = 10
hs.ws.column_dimensions["B"].width = 12
hs.title("Exchanger selection", f"The cheapest of {NTRY} standard arrangements that passes every limit.", LASTC, units="SI units")
hs.section(5, "Exchangers to size, and the arrangement chosen", 2, LASTC)
HEADT = {"key": "Exchanger", "hot": "Hot", "cold": "Cold", "oil": "Hot oil", "coil": "Finned coil", "q": "Duty, kW", "thi": "Hot in", "tho": "Hot out", "tci": "Cold in", "tco": "Cold out", "iso": "Boils at one T", "hh": "h hot", "hc": "h cold", "rf": "R_f total",
         "svh": "Hot fluid", "svc": "Cold fluid", "phh": "Hot changes phase", "phc": "Cold changes phase", "mh": "Hot flow, kg/s", "mc": "Cold flow, kg/s", "ph": "Hot P, kPag", "pc": "Cold P, kPag", "ht": "Hot in tubes", "d1": "ΔT hot end", "d2": "ΔT cold end",
         "lm": "LMTD", "ud": "U design", "af": "Q/(U·LMTD), m²", "R": "R", "P": "P", "n0": "Fewest shells in series", "hpd": "Higher design P, kPag", "lpd": "Lower design P, kPag", "fp": "F_P", "fbm": "F_BM", "svT": "Tube fluid", "svS": "Shell fluid", "pT": "Tube phase change", "pS": "Shell phase change",
         "mT": "Tube flow, kg/s", "mS": "Shell flow, kg/s", "hdT": "h tube, design", "hdS": "h shell, design", "rhoT": "ρ tube", "muT": "μ tube", "kT": "k tube", "prT": "Pr tube", "rhoS": "ρ shell", "muS": "μ shell", "kS": "k shell", "prS": "Pr shell",
         "dpT": "ΔP limit, tube", "vT": "v limit, tube", "dpS": "ΔP limit, shell", "wall": "Tube wall R", "best": "Best try", "ns": "In series", "np": "Trains", "sid": "Shell ID, in", "nt": "Tubes", "bs": "Baffle ratio", "F": "F",
         "areq": "Area required", "ar": "Area at rated U", "ainst": "Area installed", "cost": "Cost if new, $", "ok": "Passes"}
hs.heads(7, 2, [HEADT.get(k_, f"F, {k_[1:]} in series") for k_ in SELC], height=48)
hs.put(6, 2, "Working columns are grouped; open the + above to see them.", "note")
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
    M_ = lambda L_: f"'Matches'!${L_}${m_}"
    act = f"{M_('T')}>=1"
    look = lambda rng_, k_: f"INDEX({SC[rng_]},MATCH({x(k_)},{SC['id']},0))"
    tb = T0C + e_ * NTRY
    te = tb + NTRY - 1
    TRIAL[key] = (tb, te)
    cst = f"'HX_Trials'!$AB${tb}:$AB${te}"
    pick = lambda col, alt: f"IF({x('best')}>0,INDEX('HX_Trials'!${col}${tb}:${col}${te},{x('best')}),{alt})"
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
hy = S["HX_Trials"]
for c in range(2, 2 + len(THD)):
    hy.ws.column_dimensions[CL(c)].width = 10
hy.ws.column_dimensions["B"].width = 12
hy.title("Exchanger trials", "Every arrangement tried, with its velocities, film coefficients and pressure drops. A blank cost means it fails a check or a smaller shell already passes.", 1 + len(THD), units="kW, °C, m², SI units")
hy.section(T0C - 2, "Trials", 2, 1 + len(THD))
hy.heads(T0C - 1, 2, THD, height=36)
BRAT = [0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0]
for e_, key in enumerate(SELKEYS):
    sr = SELROW[key]
    x = lambda k_: f"'HX_Select'!${SELC[k_]}${sr}"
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
                    (6, W(f"INDEX('HX_Select'!${SELC['F1']}${sr}:${SELC['F7']}${sr},$C{r_})"), "n3"), (7, W(f"IF($F{r_}>0,{x('af')}/$F{r_},1E9)"), "n1"),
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

# ====================================================================================== HEN
# Which streams exchange heat in which temperature interval, whether each match is feasible, and the exchanger it becomes.
hn = S["HEN"]
for c, w in zip("BCDEFGHIJKLMNOPQRSTU", [10.5, 9, 9.5] + [9.4] * 11 + [10, 10, 10, 10, 40, 38]):
    hn.ws.column_dimensions[c].width = w
hn.title("Heat exchanger network: temperature intervals", "Heat each stream gives up or takes in within every interval, and where each exchanger works.", 21, units="kW and °C, shifted temperatures in the interval tables")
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
    hn.section(hrow, f"{lab_}: heat by stream and temperature interval, kW (hot streams positive, cold streams negative)", 2, 21)
    hn.heads(hrow + 1, 2, ["Interval", "Upper, °C", "Lower, °C"] + STREAMS + ["Hot total", "Cold total", "Surplus", "Cascade", "Hot streams giving heat", "Cold streams taking heat"], height=24)
    r0 = hrow + 2
    for k in range(IVN):
        rr = r0 + k
        tr_ = a0 + k
        hn.put(rr, 2, f"=IF('Targets'!${CL(ac + 1)}${tr_}=\"\",\"\",'Targets'!${CL(ac)}${tr_})", "link", "int", align="center")
        hn.put(rr, 3, f"='Targets'!${CL(ac + 1)}${tr_}", "link", "n1")
        hn.put(rr, 4, f"='Targets'!${CL(ac + 2)}${tr_}", "link", "n1")
        for s_, cc in SCOL.items():
            sr = srow(s_)
            inc = "P" if incl == "inF" else "O"
            hn.put(rr, cc, f"=IF($C{rr}=\"\",\"\",IF(AND('Streams'!${inc}${sr}=1,'Streams'!$M${sr}>=$C{rr}-{TOL},'Streams'!$N${sr}<=$D{rr}+{TOL}),{'' if s_[0] == 'H' else '-'}'Streams'!$F${sr}*($C{rr}-$D{rr}),0))", "calc", "n0")
        h_, c_ = f"$E{rr}:$J{rr}", f"$K{rr}:$O{rr}"
        hn.put(rr, 16, f'=IF($C{rr}="","",SUM({h_}))', "calc", "n0")
        hn.put(rr, 17, f'=IF($C{rr}="","",SUM({c_}))', "calc", "n0")
        hn.put(rr, 18, f'=IF($C{rr}="","",P{rr}+Q{rr})', "calc", "n0")
        hn.put(rr, 19, f"='Targets'!${CL(ac + 7)}${tr_}", "link", "n0")
        hd_ = f"$E${hrow + 1}:$J${hrow + 1}", f"$K${hrow + 1}:$O${hrow + 1}"
        lst = lambda cols, sg: "&".join(f'IF({CL(SCOL[s_])}{rr}{sg}0,"{s_}  ","")' for s_ in cols)
        hn.put(rr, 20, f'=IF($C{rr}="","",IF(P{rr}=0,"none",{lst(HOTS, ">")}))', "calc", indent=1)
        hn.put(rr, 21, f'=IF($C{rr}="","",IF(Q{rr}=0,"none",{lst(COLDS, "<")}))', "calc", indent=1)
    r1 = r0 + IVN - 1
    hn.ws.conditional_formatting.add(f"B{r0}:U{r1}", FormulaRule(formula=[f'AND(ISNUMBER($S{r0}),ABS($S{r0})<0.01,$B{r0}<MAX($B${r0}:$B${r1}))'], border=Border(bottom=Side(style="medium", color="C00000"))))
    hn.ws.conditional_formatting.add(f"E{r0}:J{r1}", FormulaRule(formula=[f'N(E{r0})>0'], fill=fill("F8E1DC"), border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    hn.ws.conditional_formatting.add(f"K{r0}:O{r1}", FormulaRule(formula=[f'N(K{r0})<0'], fill=fill("DCE6F4"), border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    hn.ws.conditional_formatting.add(f"B{r0}:U{r1}", FormulaRule(formula=[f'$C{r0}<>""'], border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    tr0 = r1 + 1
    for j, (t_, fn) in enumerate([("Total over the intervals", lambda s_, L_: f"=SUM({L_}{r0}:{L_}{r1})"),
                                  ("Stream duty (Streams)", lambda s_, L_: f"={'' if s_[0] == 'H' else '-'}'Streams'!$K${srow(s_)}*'Streams'!${'P' if incl == 'inF' else 'O'}${srow(s_)}"),
                                  ("Difference", lambda s_, L_: f"={L_}{tr0}-{L_}{tr0 + 1}")]):
        hn.put(tr0 + j, 2, t_, "label", bold=j == 0)
        for s_, cc in SCOL.items():
            hn.put(tr0 + j, cc, fn(s_, CL(cc)), "link" if j == 1 else "calc", "n0" if j < 2 else "n3", bold=j == 0)
        if j == 0:
            for cc in (16, 17, 18):
                hn.put(tr0, cc, f"=SUM({CL(cc)}{r0}:{CL(cc)}{r1})", "calc", "n0", bold=True)
    hn.total_line(tr0, 2, 21)
    hn.put(tr0 + 3, 2, f'=IF(ISNUMBER({TG[opt]["pinchHot"]}),"The red line is the pinch: "&TEXT({TG[opt]["pinchHot"]},"0")&" °C on the hot side, "&TEXT({TG[opt]["pinchCold"]},"0")&" °C on the cold side. No heat should cross it.","No pinch in this case: the hot streams can supply every cold stream, so the fired-heat target is zero.")', "note")
    hn.put(tr0 + 4, 2, "Hot side of an interval = shifted temperature + ΔTmin/2; cold side = shifted temperature − ΔTmin/2. Streams in the same interval can therefore always exchange heat.", "note")
    # 2. where each exchanger works
    NX = NMX
    m0 = tr0 + 8
    md0 = MT[opt]["d0"]
    ML = lambda L_, pos: f"INDEX({MT[opt]['col'](L_)},{pos})"
    hn.section(m0 - 2, f"{lab_}: where each exchanger takes and gives its heat, kW by interval", 2, 21)
    hn.put(m0 - 1, 2, "Interval", "label", bold=True)
    hn.heads(m0, 2, ["", "Upper, °C", "Lower, °C"] + [""] * 12 + [""] * 5, height=15)
    posr = m0 + 1                                     # list position of the n-th exchanger on Matches
    hn.put(posr, 2, "Row on Matches", "note")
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
        if cu <= 21:
            hn.put(m0 - 1, cu, f'=IF({a},"","E-{n + 1:02d}")', "calc", bold=True, align="right")
            hn.put(m0, cu, f'=IF({a},"","cascade")', "calc", bold=True, align="right").fill = fill(LGREY)
        shift = lambda col, L_: f"INDEX('Streams'!$L${SR0}:$L${SR1},MATCH({ML(L_, pos)},{SC['id']},0))"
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
            if cu <= 21:
                hn.put(rr, cu, f"=SUM({CL(ch)}${u0}:{CL(ch)}{rr})-SUM({CL(cc_)}${u0}:{CL(cc_)}{rr})", "calc", "n0")
    pl = f"$B{u0}=\"\""
    for n in range(NX):
        H_ = CL(5 + 2 * n)
        fade(hn.ws, f"{H_}{posr}:{CL(6 + 2 * n)}{u1 + 4}", f"${H_}${posr}=0")
        if 17 + n <= 21:
            fade(hn.ws, f"{CL(17 + n)}{u0}:{CL(17 + n)}{u1}", f"${H_}${posr}=0")
    for a_, b_ in (("E", "P"), ("Q", "U")):
        hn.ws.conditional_formatting.add(f"{a_}{u0}:{b_}{u1}", FormulaRule(formula=[pl], font=Font(name="Arial", color="FFFFFF")))
    for n in range(NX):
        H_, C_ = CL(5 + 2 * n), CL(6 + 2 * n)
        hb_ = Border(bottom=Side(style="hair", color="BFBFBF"))
        hn.ws.conditional_formatting.add(f"{H_}{u0}:{H_}{u1}", FormulaRule(formula=[f"{H_}{u0}>0.5"], fill=fill("F8E1DC"), border=hb_))
        hn.ws.conditional_formatting.add(f"{C_}{u0}:{C_}{u1}", FormulaRule(formula=[f"{C_}{u0}>0.5"], fill=fill("DCE6F4"), border=hb_))
    hn.ws.conditional_formatting.add(f"B{u0}:U{u1}", FormulaRule(formula=[f'$C{u0}<>""'], border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    for j, (t_, fn, fm_) in enumerate([("Total", lambda L_: f"=SUM({L_}{u0}:{L_}{u1})", "n0"), ("", None, None), ("Enters at, shifted °C", None, None), ("Leaves at, shifted °C", None, None)]):
        hn.put(u1 + 1 + j, 2, t_, "label", bold=j == 0)
        if fn:
            for c_ in range(5, 17):
                hn.put(u1 + 1 + j, c_, fn(CL(c_)), "calc", fm_, bold=True)
    hn.total_line(u1 + 1, 2, 16)
    hn.put(u1 + 2, 2, "Lowest cascade", "label")
    for n in range(NX):
        cu = 17 + n
        if cu <= 21:
            hn.put(u1 + 2, cu, f"=MIN({CL(cu)}{u0}:{CL(cu)}{u1})", "calc", "n0", bold=True)
    hn.put(u1 + 5, 2, "Cascade = heat the hot side has released down to that interval less what the cold side has taken. It never goes negative, so heat only moves to the same interval or a cooler one.", "note")
    # 3. the exchangers
    p0 = u1 + 9
    hn.section(p0 - 1, f"{lab_}: exchangers and feasibility", 2, 21)
    hn.heads(p0, 2, ["Exchanger", "Hot", "Cold", "Duty, kW", "First hot interval", "Last hot interval", "First cold interval", "Last cold interval", "Hot in, °C", "Hot out, °C", "Cold in, °C", "Cold out, °C", "ΔT hot end, °C", "ΔT cold end, °C", "ΔT needed, °C", "Feasible", "", "", "Hot stream", "Cold stream"], height=36)
    lsup, lret = A("oilSupply"), HORET
    for n in range(NX):
        rr = p0 + 1 + n
        H_, C_ = CL(5 + 2 * n), CL(6 + 2 * n)
        pos = f"${H_}${posr}"
        w_ = lambda e, pos=pos: f'=IF({pos}=0,"",{e})'
        oil_ = f"{ML('E', pos)}=\"Yes\""
        hn.put(rr, 2, w_(f'"E-{n + 1:02d}"'), "calc", bold=True)
        hn.put(rr, 3, w_(ML("C", pos)), "calc", align="right")
        hn.put(rr, 4, w_(ML("D", pos)), "calc", align="right")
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
        low = f"{CL(17 + n)}${u1 + 2}" if 17 + n <= 21 else "0"
        hn.put(rr, 17, w_(f"IF(AND(J{rr}>K{rr},M{rr}>=L{rr},MIN(N{rr},O{rr})>=P{rr}-0.05,{low}>=-0.5,ABS({H_}{u1 + 1}-E{rr})<0.5,ABS({C_}{u1 + 1}-E{rr})<0.5),1,0)"), "calc", "flag", align="center")
        hn.put(rr, 20, w_(ML("X", pos)), "calc", indent=1)
        hn.put(rr, 21, w_(ML("Y", pos)), "calc", indent=1)
    p1 = p0 + NX
    hn.check_format(f"Q{p0 + 1}:Q{p1}")
    hn.ws.conditional_formatting.add(f"B{p0 + 1}:U{p1}", FormulaRule(formula=[f'$B{p0 + 1}<>""'], border=Border(bottom=Side(style="hair", color="BFBFBF"))))
    hn.put(p1 + 1, 2, "Total", "label", bold=True)
    hn.put(p1 + 1, 5, f"=SUM(E{p0 + 1}:E{p1})", "calc", "n0", bold=True)
    hn.total_line(p1 + 1, 2, 21)
    fn_ = ["Feasible means the hot side cools, the cold side warms or boils at one temperature, both ends keep the approach, and no heat runs uphill between intervals."]
    if opt == "S2":
        fn_.append("Temperatures for the reboiler are those of the hot oil. Its interval figures use the exhaust, which is where the heat comes from; HotOil checks the exhaust-to-oil coil.")
    hn.footnotes(p1 + 3, fn_, "Problem table after Linnhoff and Flower (1978); matches from Matches.", c2=21)
    HN[opt] = {"duty": f"MAX(ABS(MAX('HEN'!$E${tr0 + 2}:$O${tr0 + 2})),ABS(MIN('HEN'!$E${tr0 + 2}:$O${tr0 + 2})))", "feas": f"COUNTIF('HEN'!$Q${p0 + 1}:$Q${p1},0)", "pairs": (p0, p1)}
    hrow = p1 + 8
hn.ws.freeze_panes = "E5"

# ====================================================================================== exchanger data sheets
HX = {}
HXN = NMX
def hx_sheet(opt):
    hx = S["HX_" + opt]
    hx.ws.column_dimensions["B"].width = 50
    hx.ws.column_dimensions["C"].width = 9
    last = 3 + HXN + 1
    for c in range(4, 4 + HXN):
        hx.ws.column_dimensions[CL(c)].width = 14
    hx.ws.column_dimensions[CL(last)].width = 74
    hx.title(f"Exchanger data sheets, {opt}", "One column per exchanger. Recalculated here from the process data and compared with HX_Select at the bottom.", last, units="SI units as listed")
    X = {}
    nd0, nd1 = NET[opt]["d0"], NET[opt]["d1"]
    ncol = lambda h_: f"'Network'!${NC[h_]}${nd0}:${NC[h_]}${nd1}"
    # (kind, key, label, unit, formula(a, x), format, method). a(j) = value from Matches or HX_Select, x(k) = another row in the same column
    look = lambda x, rng_, key_: f"INDEX({rng_},MATCH({x(key_)},{SC['id']},0))"
    sw = lambda x, a_, b_: f"IF({x('ht')}=1,{a_},{b_})"
    na = lambda x, side_, e: f'IF(OR({x("coil")}=1,{x("ph" + side_)}=1),"n/a",{e})'
    F1 = lambda R_, p1: f'({p1}*SQRT(2)/(1-{p1}))/LN((2-{p1}*(2-SQRT(2)))/(2-{p1}*(2+SQRT(2))))'
    FN = lambda R_, p1: f'SQRT({R_}^2+1)*LN((1-{p1})/(1-{R_}*{p1}))/(({R_}-1)*LN((2-{p1}*({R_}+1-SQRT({R_}^2+1)))/(2-{p1}*({R_}+1+SQRT({R_}^2+1)))))'
    rows = [
        ("sec", "Service"),
        ("id", "Exchanger", "", None, None, "Tags count down the list on Matches"),
        ("pos", "Row on Matches", "", None, "int", ""),
        ("status", "Status", "", lambda a, x: a(16), None, "Existing exchangers get credit for their installed area"),
        ("hot", "Hot stream", "", lambda a, x: a(1), None, "For the hot-oil reboiler the heat starts in the turbine exhaust (H6)"),
        ("hotn", "", "", lambda a, x: f'IF({x("oil")}=1,"Hot oil",{look(x, SC["name"], "hot")})', None, ""),
        ("cold", "Cold stream", "", lambda a, x: a(2), None, ""),
        ("coldn", "", "", lambda a, x: look(x, SC["name"], "cold"), None, ""),
        ("oil", "Heated by hot oil (1 = yes)", "", lambda a, x: a(9), "int", ""),
        ("coil", "Finned exhaust coil (1 = yes)", "", lambda a, x: a(18), "int", "Finned coils are sized on HotOil, not here"),
        ("sec", "Duty and temperatures"),
        ("q", "Duty", "kW", lambda a, x: a(3), "n0", "Matches: the smallest of the stream and approach limits"),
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
        ("hh", "Hot film coefficient, design", "kW/m²·K", lambda a, x: f'IF({x("oil")}=1,{I["oilH"]},{look(x, SC["h"], "hot")})', "n3", "Inputs; typical values from Turton Table 11.11"),
        ("hc", "Cold film coefficient, design", "kW/m²·K", lambda a, x: look(x, SC["h"], "cold"), "n3", "Inputs"),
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
        ("rhoT", "Density", "kg/m³", lambda a, x: na(x, "T", rho_(x, "T")), "n1", "Gas: ρ = P·M / (Z·R·T) at the stream pressure on Inputs and mean temperature"),
        ("vT", "Velocity", "m/s", lambda a, x: na(x, "T", f'{x("mT")}/({x("rhoT")}*{x("nt")}/2*PI()/4*{I["tubeId"]}^2)'), "n2", "Half the tubes carry each pass"),
        ("reT", "Reynolds number", "", lambda a, x: na(x, "T", f'{x("rhoT")}*{x("vT")}*{I["tubeId"]}/{prop(x("svT"), "mu")}'), "n0", "ρ · v · ID / μ"),
        ("prT", "Prandtl number", "", lambda a, x: na(x, "T", f'{prop(x("svT"), "cp")}*1000*{prop(x("svT"), "mu")}/{prop(x("svT"), "k")}'), "n2", "cp · μ / k"),
        ("fT", "Friction factor (Darcy)", "", lambda a, x: na(x, "T", f'IF({x("reT")}>=2300,(0.79*LN({x("reT")})-1.64)^-2,64/{x("reT")})'), "n4", "Petukhov; 64/Re in laminar flow"),
        ("nuT", "Nusselt number", "", lambda a, x: na(x, "T", f'IF({x("reT")}>=2300,({x("fT")}/8)*({x("reT")}-1000)*{x("prT")}/(1+12.7*SQRT({x("fT")}/8)*({x("prT")}^(2/3)-1)),MAX(3.66,1.86*({x("reT")}*{x("prT")}*{I["tubeId"]}/{I["tubeL"]})^(1/3)))'), "n1", "Gnielinski (1976); Sieder and Tate (1936) in laminar flow"),
        ("hT", "Film coefficient on the outside area", "kW/m²·K", lambda a, x: f'IF({x("coil")}=1,"n/a",IF({x("phT")}=1,{sw(x, x("hh"), x("hc"))},{x("nuT")}*{prop(x("svT"), "k")}/{I["tubeOd"]}/1000))', "n3", "Nu · k / ID, moved to the outside area by ID/OD"),
        ("dpT", "Pressure drop", "kPa", lambda a, x: f'IF({x("coil")}=1,"n/a",IF({x("phT")}=1,0,({x("fT")}*2*{I["tubeL"]}/{I["tubeId"]}+8)*{x("rhoT")}*{x("vT")}^2/2/1000*{x("ns")}))', "n1", "Friction over two passes plus four velocity heads per pass"),
        ("okT", "Velocity and pressure drop within limits", "", lambda a, x: f'IF(OR({x("coil")}=1,{x("phT")}=1),1,IF(AND({x("dpT")}<=IF({x("svT")}="gas",{I["dpGas"]},{I["dpLiq"]}),{x("vT")}<=IF({x("svT")}="gas",{I["vGas"]},{I["vLiq"]})),1,0))', "chk", "Limits on Inputs"),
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
        ("hp", "Higher design pressure", "kPag", lambda a, x: f'MAX(IF({x("oil")}=1,{I["p_OIL"]},{look(x, SC["pd"], "hot")}),{look(x, SC["pd"], "cold")})', "n0", "Inputs"),
        ("lp", "Lower design pressure", "kPag", lambda a, x: f'MIN(IF({x("oil")}=1,{I["p_OIL"]},{look(x, SC["pd"], "hot")}),{look(x, SC["pd"], "cold")})', "n0", ""),
        ("fp", "Pressure factor", "", lambda a, x: f'IF({x("lp")}/100>{I["fpLim"]},10^({I["fpH1"]}+{I["fpH2"]}*LOG10({x("hp")}/100)+{I["fpH3"]}*LOG10({x("hp")}/100)^2),IF({x("hp")}/100>{I["fpLim"]},10^({I["fpT1"]}+{I["fpT2"]}*LOG10({x("hp")}/100)+{I["fpT3"]}*LOG10({x("hp")}/100)^2),1))', "n3", "Turton Table A.2"),
        ("aps", "Area per shell for the cost correlation", "m²", lambda a, x: f'MIN({I["aMax"]},MAX({I["aMin"]},{x("ainst")}/({x("ns")}*{x("np")})))', "n1", "Correlation holds from 10 to 1,000 m²"),
        ("cost", "Installed cost if bought new", "$", lambda a, x: f'IF({x("coil")}=1,{a(27)},10^({I["k1"]}+{I["k2"]}*LOG10({x("aps")})+{I["k3"]}*LOG10({x("aps")})^2)*({I["bmB1"]}+{I["bmB2"]}*{x("fp")})*{I["cepciNow"]}/{I["cepciBase"]}*{I["fx"]}*{x("ns")}*{x("np")})', "usd", "Turton floating-head correlation, CEPCI and exchange rate from Inputs"),
        ("chg", "Charged to this option", "$", lambda a, x: f'IF({x("oil")}=1,{x("cost")},INDEX({ncol("Installed cost, $")},{x("pos")}))', "usd", "Zero where the plant already has the exchanger; before installation and contingency"),
        ("dpkw", "Compression power for the added gas pressure drop", "kW", lambda a, x: f'IF(OR({x("coil")}=1,LEFT({x("status")},8)="Existing"),0,IF(AND({x("svT")}="gas",{x("phT")}=0),N({x("mT")})*{x("np")}/{x("rhoT")}*{x("dpT")}/{I["gasEff"]},0)+IF(AND({x("svS")}="gas",{x("phS")}=0),N({x("mS")})*{x("np")}/{x("rhoS")}*{x("dpS")}/{I["gasEff"]},0))', "n1", "Volume flow × pressure drop / compressor efficiency"),
        ("sec", "Comparison with HX_Select (difference)"),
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

    rr = 5
    for row_ in rows:
        if row_[0] == "sec":
            if rr > 5:
                rr += 1
            rr += 1
            continue
        X[row_[0]] = rr
        rr += 1
    end = rr - 1
    rr = 5
    for row_ in rows:
        if row_[0] == "sec":
            if rr > 5:
                rr += 1
            hx.section(rr, row_[1], 2, last, note="Method and reference" if rr == 5 else None)
            rr += 1
            continue
        k_, lab_, unit, fn, fmt, method = row_
        key = k_ in ("areq", "ainst", "chg", "feas", "okA", "id")
        hx.put(rr, 2, lab_, "label", bold=key)
        hx.put(rr, 3, unit, "note", align="center")
        hx.put(rr, last, method, "note", indent=1)
        for i in range(HXN):
            L_ = CL(4 + i)
            sr_ = lambda k_: f"'HX_Select'!${SELC[k_]}${SELROW[(opt, 0)]}:${SELC[k_]}${SELROW[(opt, NMX - 1)]}"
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
            ("diff", "Largest difference from HX_Select, all rows above", "", "=MAX(" + ",".join(f"MAX({rng_(k_)}),-MIN({rng_(k_)})" for k_ in ("x_F", "x_A", "x_R", "x_I", "x_C")) + ")", "n5")]
    out = {"rows": X, "last": last}
    for i, (k_, lab_, unit, f_, fmt) in enumerate(tots):
        hx.put(t0 + i, 2, lab_, "label", bold=True)
        hx.ws.cell(row=t0 + i, column=2).alignment = Alignment(wrap_text=False)
        hx.put(t0 + i, 3, "", "note")
        hx.put(t0 + i, 8, f_, "calc", fmt, bold=True)
        hx.put(t0 + i, 9, unit, "note")
        out[k_] = hx.ref(t0 + i, 8)
    hx.footnotes(t0 + 6, ["The reboiler is a horizontal thermosyphon with oil in the tubes; a kettle would cost more per square metre and needs a vendor quote.",
                          "Film coefficients on boiling and condensing sides are design values, because a boiling correlation needs vendor geometry.",
                          "Laminar glycol gives a low coefficient; a plate or double-pipe unit is common in this service, so confirm the plant's own data sheet."],
                 "Kern, Process Heat Transfer (1950); Bowman, Mueller and Nagle (1940); Gnielinski (1976); Sieder and Tate (1936); TEMA Standards; Turton et al., 4th ed., Appendix A.", c2=last)
    hx.ws.freeze_panes = f"D{X['id'] + 1}"
    hx.ws.row_dimensions.group(X["svh"], X["phc"], outline_level=1, hidden=False)
    HX[opt] = out


for o in ["S1", "S2"]:
    hx_sheet(o)

# ====================================================================================== Mech
# Metal for the S2 exchangers: pressures, thicknesses, tubesheet, bundle and nozzles. The CAD drawings use the same rules.
me = S["Mech"]
MC_, PT_ = K["MECH"], K["PIPE"]
ml_ = 4 + HXN                                    # notes column
for c, w in [(2, 50), (3, 12)] + [(4 + i, 14) for i in range(HXN)] + [(ml_, 84)]:
    me.ws.column_dimensions[CL(c)].width = w
me.title("Mechanical sizing, S2 exchangers", "Wall thickness, tubesheets, baffles and nozzles behind the equipment drawings. Preliminary: flanges and reinforcement are for the fabricator.", ml_, units="mm, kPag, °C")
MI = {}
me.section(5, "Design basis", 2, ml_)
for i, (k_, lab_, v_, u_, fm_, nt_) in enumerate([
        ("S", "Allowable stress", MC_["S"], "MPa", "n0", "SA-516 Gr. 70N to 260 °C, ASME BPVC II-D Table 1A (20 ksi)"), ("E", "Joint efficiency", MC_["E"], "", "n2", "Full radiography, usual for sour service"),
        ("CA", "Corrosion allowance", MC_["CA"], "mm", "n1", "TEMA class R, 1/8 in."), ("dT", "Added to the hottest operating temperature", MC_["dTdesign"], "°C", "n0", "50 °F; model assumption"),
        ("rup", "Low-pressure side, least share of the high-pressure side", MC_["rupture"], "", "n3", "10/13 rule, API 521 tube-rupture case"),
        ("rvL", "Nozzle ρv² limit, liquids", MC_["rv2Liquid"], "kg/m·s²", "n0", "TEMA RCB-4.61: no impingement plate needed below this"), ("rvB", "Nozzle ρv² limit, liquid at its boiling point", MC_["rv2Boiling"], "kg/m·s²", "n0", "TEMA RCB-4.61"),
        ("rvG", "Nozzle ρv² limit, gas", MC_["rv2Gas"], "kg/m·s²", "n0", "TEMA RCB-4.62 entrance limit, with an impingement plate on the shell inlet"), ("rvR", "Nozzle ρv² limit, vapour and liquid return", MC_["rv2Return"], "kg/m·s²", "n0", "Kept low so the thermosyphon circulates; design choice"),
        ("x", "Vapour leaving a thermosyphon reboiler, mass share", MC_["vapFrac"], "", "pct0", "Design choice; typical range 10 to 25 %"), ("lat", "Latent heat of water at 120 °C", MC_["latent"], "kJ/kg", "n0", "Steam tables, rounded"),
        ("rhoV", "Steam density at 121 °C, saturated", 1.13, "kg/m³", "n2", "Steam tables"), ("hotL", "Amine density at the boiling point over the density on Inputs", 0.94, "", "n2", "Water density ratio, 121 to 80 °C, rounded"),
        ("span", "Longest unsupported tube span", MC_["unsupported"], "mm", "n0", "TEMA R-4.52, 3/4 in. steel tubes")]):
    rr = 6 + i
    me.put(rr, 2, lab_, "label")
    me.put(rr, 3, u_, "note")
    me.put(rr, 4, v_, "input", fm_)
    me.put(rr, ml_, nt_, "note")
    MI[k_] = f"$D${rr}"
mr0 = 6 + 14 + 2
TUBE_ROWS, TUBE_COLS, GRID0 = 23, 41, 8                                   # half of the tube grid on GA_Data, big enough for a 39 in. shell
TUBE_R = f"'GA_Data'!$W${GRID0}:$W${GRID0 + TUBE_ROWS * TUBE_COLS - 1}"
# standard tables sit under the calculation; their rows are fixed first
HXR = HX["S2"]["rows"]
MROWS = []
_n = lambda *a: MROWS.append(a)
SVC_RHO = lambda sv, p_, t_: f'IF({sv}="gas",({p_}+101.3)*{I["gas_mw"]}/({I["gas_z"]}*8.314*({t_}+273.15)),{prop(sv, "rho")})'
_n("sec", "Design conditions")
_n("id", "Exchanger", "", None, None, "Tags from Matches")
_n("name", "Cold side", "", lambda h, x: h("coldn"), None, "")
_n("st", "Status", "", lambda h, x: h("status"), None, "Existing exchangers are shown for reference; only new ones are drawn")
_n("ID", "Shell inside diameter", "mm", lambda h, x: f'{h("sid")}*25.4', "n1", "HX_S2")
_n("nt", "Tubes per shell", "", lambda h, x: h("nt"), "int", "")
_n("boil", "Boiling on the shell side (1 = yes)", "", lambda h, x: h("boil"), "int", "")
_n("oT", "Tube side, operating pressure", "kPag", lambda h, x: f'IF({h("ht")}=1,IF({h("oil")}=1,{I["p_OIL"]},INDEX({SC["p"]},MATCH({h("hot")},{SC["id"]},0))),INDEX({SC["p"]},MATCH({h("cold")},{SC["id"]},0)))', "n0", "Streams. The higher pressure goes in the tubes")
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
_n("sp", "Baffle or support-plate spacing", "mm", lambda h, x: f'IF({x("boil")}=1,MIN({x("ID")},{MI["span"]}/2),{h("B")}*1000)', "n0", "Spacing from HX_S2; support plates every 762 mm or less where the shell side boils")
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
_n("otl", "Diameter over the tubes", "mm", lambda h, x: f"2*SMALL({TUBE_R},{x('nt')}/2)+{I['tubeOd']}*1000", "n0", "Tubes fill the triangular grid outwards from the centre, with a lane for the pass partition (GA_Data)")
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
        me.put(rr, c, v_, "input", fm_)
    me.put(rr, 7, f"=D{rr}-2*E{rr}", "calc", "n1")
    me.put(rr, 8, f"=D{rr}-2*F{rr}", "calc", "n1")
p1_ = tb0 + len(PT_)
TB.update(PO=f"$D${tb0 + 1}:$D${p1_}", PN=f"$C${tb0 + 1}:$C${p1_}", PS=f"$G${tb0 + 1}:$G${p1_}", PH=f"$H${tb0 + 1}:$H${p1_}")
fr0 = p1_ + 2
me.heads(fr0, 2, ["Flange rating, bar (ASME B16.5, Group 1.1)", "Class"] + [f"at {t_} °C" for t_ in K["RATING_T"][:6]])
RTc = K["RATING_T"][:6]                           # to 250 °C, above every design temperature here
for j, t_ in enumerate(RTc):
    me.put(fr0 + 1, 4 + j, t_, "input", "n0")
me.put(fr0 + 1, 2, "Temperature, °C", "label")
CLSN = sorted(int(c_) for c_ in K["RATING"])
for i, c_ in enumerate(CLSN):
    rr = fr0 + 2 + i
    me.put(rr, 3, c_, "input", "int")
    for j in range(len(RTc)):
        me.put(rr, 4 + j, K["RATING"][str(c_)][j], "input", "n1")
TB["RT"] = f"$D${fr0 + 1}:${CL(3 + len(RTc))}${fr0 + 1}"
pt0 = fr0 + 2 + len(CLSN) + 1
me.heads(pt0, 2, ["Standard plate", "mm"])
for i, v_ in enumerate(K["PLATE"]):
    me.put(pt0 + 1 + i, 3, v_, "input", "n1")
TB["PL"] = f"$C${pt0 + 1}:$C${pt0 + len(K['PLATE'])}"
me.heads(pt0, 5, ["Shell from, in", "TEMA min., mm"])
for i, (d_, t_) in enumerate(((0, 7.8), (10.01, 8.4), (13, 9.5), (30, 11.1), (40, 12.7))):
    me.put(pt0 + 1 + i, 5, d_, "input", "n1")
    me.put(pt0 + 1 + i, 6, t_, "input", "n1")
TB.update(TMd=f"$E${pt0 + 1}:$E${pt0 + 5}", TMt=f"$F${pt0 + 1}:$F${pt0 + 5}")
r_ = pt0 + 8
me.heads(r_, 5, ["Shell from, in", "Tie rods", "Diameter, mm"])
for i, v3 in enumerate(((0, 4, 9.5), (15.26, 6, 9.5), (28, 6, 12.7), (34, 8, 12.7))):
    for j, (v_, fm_) in enumerate(zip(v3, ("n2", "int", "n1"))):
        me.put(r_ + 1 + i, 5 + j, v_, "input", fm_)
TB.update(RDd=f"$E${r_ + 1}:$E${r_ + 4}", RDn=f"$F${r_ + 1}:$F${r_ + 4}", RDt=f"$G${r_ + 1}:$G${r_ + 4}")
r_ += 7
me.heads(r_, 5, ["Shell from, in", "Baffle, span to 610", "to 914 mm", "over 914 mm"], height=24)
for i, v4 in enumerate(((0, 4.8, 6.4, 9.5), (15, 6.4, 9.5, 9.5), (29, 7.9, 9.5, 12.7))):
    for j, v_ in enumerate(v4):
        me.put(r_ + 1 + i, 5 + j, v_, "input", "n1")
TB.update(BTd=f"$E${r_ + 1}:$E${r_ + 3}", BT=f"$F${r_ + 1}:$H${r_ + 3}")
r_ = max(r_ + 5, pt0 + len(K["PLATE"]) + 3)
FLC = sorted(int(c_) for c_ in K["FLANGE"])
for t_, (key_, lab_) in enumerate((("FO", "Weld-neck flange diameter, mm (ASME B16.5)"), ("FT", "Weld-neck flange thickness, mm"))):
    me.heads(r_, 2, [lab_, "NPS"] + [f"Class {c_}" for c_ in FLC])
    for j, c_ in enumerate(FLC):
        me.put(r_ + 1, 4 + j, c_, "input", "int")
    for i, (nps, *_r) in enumerate(PT_):
        me.put(r_ + 2 + i, 3, nps, "input", "int")
        for j, c_ in enumerate(FLC):
            me.put(r_ + 2 + i, 4 + j, K["FLANGE"][str(c_)][str(nps)][t_], "input", "n1")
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
        h = lambda k2: f"'HX_S2'!${c_}${HXR[k2]}"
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
_mr = lambda k_: f"'Mech'!$D${MX[k_]}:${CL(3 + HXN)}${MX[k_]}"
ME = {"bad": "+".join(f"COUNTIF({_mr(t_ + 'k')},0)" for t_ in ("S1", "S2", "S3", "T1", "T2")), "gap": f"MIN({_mr('eg')})"}
_mc = lambda cold_, k_: f"IFERROR(INDEX({_mr(k_)},MATCH(\"{cold_}\",'HX_S2'!$D${HXR['cold']}:${CL(3 + HXN)}${HXR['cold']},0)),0)"
ME["C2"], ME["C5"] = (lambda k_: _mc("C2", k_)), (lambda k_: _mc("C5", k_))

# ====================================================================================== Capex
cx = S["Capex"]
for c, w in zip("BCDEFG", [52, 10, 16, 16, 16, 62]):
    cx.ws.column_dimensions[c].width = w
cx.title("Capital build-up", "Exchangers from Network, the hot-oil loop from HotOil, the S4 controls package; then the live capital factor.", 7, units="CAD $")
cx.section(5, "Capital by option", 2, 7)
cx.heads(6, 2, ["Item", "Unit", "S1", "S2", "S4", "Notes"])
CXR = {}
cap_rows = [
    ("hx", "Exchangers, installed (Turton)", f"={NET['S1']['equip']}", f"={NET['S2']['equip']}", "0", "Network"),
    ("hxcap", "Exchangers incl. installation and contingency", f"={NET['S1']['capital']}", f"={NET['S2']['capital']}", "0", "×1.3 retrofit installation, ×1.2 contingency"),
    ("loop", "Hot-oil loop incl. installation and contingency", "0", f"='HotOil'!{HO['capital']}", "0", "WHRU, loop exchangers, pump, 25 % loop allowance"),
    ("s4", "Controls and instrumentation (S4)", "0", "0", f"={I['s4Base']}*({A('capacity')}/100)^{I['s4Exp']}", "Six-tenths rule on plant size"),
    ("pre", "Capital before the estimate factor", "=SUM(D9:D10)", "=SUM(E9:E10)", "=SUM(F10:F10)+F10*0+F10", ""),
    ("factor", "Capital estimate factor (live)", "=Live_Capex", "=Live_Capex", "=Live_Capex", "Toggles"),
    ("capex", "Capital, live case", "=D12*D13", "=E12*E13", "=F12*F13", ""),
    ("units", "New units", f"={NET['S1']['units']}", f"={NET['S2']['units']}+IF('HotOil'!{HO['q']}>0,1+COUNTIF('HotOil'!$F${U0}:$F${U1},\">0\"),0)", "0", "Loop: WHRU plus one exchanger per process stream"),
]
for i, (k_, lab, a, b, c, note) in enumerate(cap_rows):
    rr = 8 + i
    cx.put(rr, 2, lab, "label", bold=k_ in ("capex",))
    cx.put(rr, 3, "count" if k_ == "units" else ("x" if k_ == "factor" else "$"), "note")
    fmt = "int" if k_ == "units" else ("x" if k_ == "factor" else "usd")
    for j, v in enumerate([a, b, c]):
        cx.put(rr, 4 + j, v if str(v).startswith("=") else "=" + v, "calc", fmt, bold=k_ == "capex")
    cx.put(rr, 7, note, "note")
    CXR[k_] = rr
# fix the 'pre' row explicitly
cx.put(CXR["pre"], 4, f"=D{CXR['hxcap']}+D{CXR['loop']}+D{CXR['s4']}", "calc", "usd")
cx.put(CXR["pre"], 5, f"=E{CXR['hxcap']}+E{CXR['loop']}+E{CXR['s4']}", "calc", "usd")
cx.put(CXR["pre"], 6, f"=F{CXR['hxcap']}+F{CXR['loop']}+F{CXR['s4']}", "calc", "usd")
for j in range(3):
    c_ = CL(4 + j)
    cx.put(CXR["capex"], 4 + j, f"={c_}{CXR['pre']}*{c_}{CXR['factor']}", "calc", "usd", bold=True)
cx.output(CXR["capex"], 2, 6)
CAPEX = {"S1": cx.ref(CXR["capex"], 4), "S2": cx.ref(CXR["capex"], 5), "S4": cx.ref(CXR["capex"], 6)}
for j_, o_ in enumerate(["S1", "S2", "S4"]):
    name("Out_Capex_" + o_, "Capex", CXR["capex"], 4 + j_)
UNITS_X = {"S1": cx.ref(CXR["units"], 4), "S2": cx.ref(CXR["units"], 5), "S4": cx.ref(CXR["units"], 6)}
cx.section(CXR["units"] + 2, "S2 hot-oil loop, installed cost before installation and contingency", 2, 7)
for i, (lab, key) in enumerate([("WHRU", "cW"), ("Loop exchangers", "cU"), ("Oil pump", "cP"), ("Allowance", "allow"), ("Loop total before factors", "total")]):
    rr = CXR["units"] + 3 + i
    cx.put(rr, 2, lab, "label", indent=1)
    cx.put(rr, 5, f"='HotOil'!{HO[key]}", "link", "usd")
LOOPBRK = (CXR["units"] + 3, CXR["units"] + 7)
cx.total_line(LOOPBRK[1], 2, 6)
cx.footnotes(LOOPBRK[1] + 2, ["AACE Class 5 estimate, −30 %/+50 %. Use it to rank options, not to approve spending.",
                              "Exchangers already in the plant carry no cost while their installed area covers the area needed (Network)."],
             "Turton et al., 4th ed., Appendix A; quantities from Network and HotOil.", c2=7)
cx.ws.freeze_panes = "B5"

# ====================================================================================== Cash flows
CF = {}
T0COL = 6  # column F = year 0


USDROWS = {"fuelSav", "savings", "pretax", "ucc", "capex", "cash", "cum", "pv", "cumPv"}      # $ on the first and total rows only


def cf_sheet(opt):
    cf = S["CF_" + opt]
    cf.ws.column_dimensions["B"].width = 56
    cf.ws.column_dimensions["C"].width = 10
    cf.ws.column_dimensions["D"].width = 13
    cf.ws.column_dimensions["E"].width = 3
    for t in range(YEARS + 1):
        cf.ws.column_dimensions[CL(T0COL + t)].width = 9.5
    last = T0COL + YEARS
    names = {"S1": "S1 process heat recovery", "S2": "S2 exhaust heat and hot-oil loop", "S4": "S4 amine steam-ratio trim"}
    cf.title(f"Cash flow: {names[opt]}", "Annual, after tax, constant dollars. Year 0 is the construction year; columns are years of operation.", last, units="CAD $000 unless noted")
    DR0 = 11
    cf.section(DR0 - 1, "Option drivers", 2, 4)
    if opt == "S2":
        qh = f"='Network'!{NET['S2']['heat'].split('!')[1]}+'HotOil'!{HO['deficit']}"
        qc = f"={NET['S2']['cool']}"
    elif opt == "S1":
        qh = f"={NET['S1']['heat']}"
        qc = f"={NET['S1']['cool']}"
    else:
        qh = f"={BASE_QH}-MIN(0.4,Live_S4cut/100)*'Streams'!$K${srow('C2')}*'Streams'!$J${srow('C2')}"
        qc = f"={BASE_QC}-MIN(0.4,Live_S4cut/100)*'Streams'!$K${srow('H4')}*'Streams'!$J${srow('H4')}"
    c5adj = f"-(1-{A('inletPct')}/100)*{NET[opt]['c5rec']}" if opt in ("S1", "S2") else ""
    drv = [("cap", "Capital, live case", "$", "=" + CAPEX[opt], "usd"),
           ("qhBase", "Fired heat today", "kW", f"={BASE_QH}", "n0"),
           ("qh", "Fired heat with the option", "kW", qh, "n0"),
           ("dqh", "Fired heat saved, inlet heater counted in the heating season only", "kW", f"=D{DR0 + 1}-D{DR0 + 2}" + c5adj, "n0"),
           ("qcBase", "Air cooling today", "kW", f"={BASE_QC}", "n0"),
           ("qc", "Air cooling with the option", "kW", qc, "n0"),
           ("dqc", "Air cooling saved, same basis", "kW", f"=D{DR0 + 4}-D{DR0 + 5}" + c5adj, "n0"),
           ("pump", "Added pump and compression power", "kW", f"=Sw_Pump*('HotOil'!{HO['pumpKw']}+{HX['S2']['dpkw']})" if opt == "S2" else (f"=Sw_Pump*{HX['S1']['dpkw']}" if opt == "S1" else "=0"), "n1"),
           ("tax", "Tax rate applied", "", f"={I['tax']}*Sw_Tax", "pct")]
    R_ = {}
    for i, (k_, lab, unit, f_, fmt) in enumerate(drv):
        rr = DR0 + i
        cf.put(rr, 2, lab, "label")
        cf.put(rr, 3, unit, "note")
        cf.put(rr, 4, f_, "link" if "!" in f_ or "Live" in f_ else "calc", fmt)
        R_[k_] = f"$D${rr}"
    # timeline: the year header sits at the top and stays in view
    h0 = 6
    cf.section(h0 - 1, "Timeline", 2, last, note="E = estimate; year 0 is construction")
    blocks = [("Operating quantities", ["opi", "flag", "util", "gj", "co2", "fan", "pumpMwh"]),
              ("Prices", ["gas", "carbonPx", "carbon"]),
              ("Savings and operating cost", ["fuelSav", "carbonSav", "powerSav", "savings", "om", "pretax"]),
              ("Tax", ["ucc", "cca", "dep", "taxable", "taxpaid"]),
              ("Net cash flow", ["capex", "cash", "cum"]),
              ("Present value", ["df", "pv", "cumPv"]),
              ("Supporting rows for payback and sensitivities", ["pb", "dpb", "date", "cashAll", "pvFuel", "pvCarbon", "pvPower", "pvGJ", "pvCarbon100", "dfFlag", "pvDep"])]
    RR = {"t": h0, "year": h0 + 1, "phase": h0 + 2}
    rr = DR0 + len(drv) + 1
    for t_, keys in blocks:
        cf.section(rr, t_, 2, last)
        for k_ in keys:
            rr += 1
            RR[k_] = rr
        rr += 2
    rows = list(RR)
    lab = {"t": ("Period", ""), "year": ("Year", ""), "phase": ("Phase", ""), "opi": ("Operating year", "#"), "ucc": ("Tax pool (UCC), opening", "$000"), "cca": ("CCA claim", "$000"),
           "cumPv": ("Cumulative present value", "$000"), "dpb": ("Discounted payback marker", "yrs"), "date": ("Cash-flow date (XNPV / XIRR)", ""), "pvDep": ("PV of depreciation per $ of capital", ""), "flag": ("Operating flag", "1/0"), "util": ("Utilisation", "%"), "gas": ("Gas price", "$/GJ"),
           "carbonPx": ("TIER carbon price", "$/t"), "carbon": ("Carbon value realised", "$/t"), "gj": ("Fuel saved", "GJ"), "co2": ("CO2e avoided", "t"),
           "fan": ("Fan power saved", "MWh"), "pumpMwh": ("Pump and compression power added", "MWh"), "fuelSav": ("Fuel saving", "$000"), "carbonSav": ("Carbon saving", "$000"),
           "powerSav": ("Net power saving", "$000"), "savings": ("Total savings", "$000"), "om": ("O&M", "$000"), "pretax": ("Pre-tax cash flow", "$000"),
           "dep": ("Depreciation", "$000"), "taxable": ("Taxable income", "$000"), "taxpaid": ("Income tax (negative = shield)", "$000"), "capex": ("Capital", "$000"),
           "cash": ("Net cash flow", "$000"), "cum": ("Cumulative cash flow", "$000"), "df": ("Discount factor", ""), "pv": ("Present value", "$000"),
           "pb": ("Payback marker", "yrs"), "cashAll": ("Cash flow if still operating (life sensitivity)", "$000"), "pvFuel": ("PV of fuel saving", "$000"),
           "pvCarbon": ("PV of carbon saving", "$000"), "pvPower": ("PV of power saving", "$000"), "pvGJ": ("PV of fuel GJ × escalation (per $1/GJ)", "GJ"),
           "pvCarbon100": ("PV of carbon saving at 100 % realised", "$000"), "dfFlag": ("Discount factor × operating flag", ""), "dfDep": ("Discount factor × depreciation year", "")}
    for k_, rr in RR.items():
        cf.put(rr, 2, lab[k_][0], "label", bold=k_ in ("cash", "pv", "year", "savings", "pretax"))
        cf.put(rr, 3, lab[k_][1], "note")
        if k_ in ("gj", "co2", "fan", "pumpMwh", "fuelSav", "carbonSav", "powerSav", "savings", "om", "pretax", "dep", "taxable", "taxpaid", "capex", "cash", "pv"):
            cf.put(rr, 4, f"=SUM({CL(T0COL)}{rr}:{CL(last)}{rr})", "calc", "n0" if k_ in ("gj", "co2", "fan", "pumpMwh") else ("usdk" if k_ in USDROWS else "k"), bold=k_ in ("cash", "pv", "savings", "pretax"))
    cf.put(RR["year"], 4, "Total", "label", bold=True, align="right")
    for t in range(YEARS + 1):
        c = T0COL + t
        L_ = CL(c)
        P_ = CL(c - 1)
        f = {}
        f["t"] = t
        f["year"] = f"={I['startYear']}-1+{L_}{RR['t']}"
        f["opi"] = f"=MAX(0,{L_}{RR['t']}-Live_Delay)"
        f["flag"] = f"=IF(AND({L_}{RR['opi']}>=1,{L_}{RR['opi']}<=Live_Life),1,0)"
        f["phase"] = f'=IF({L_}{RR["t"]}=0,"Build",IF({L_}{RR["flag"]}=1,"Operate",IF({L_}{RR["opi"]}=0,"Delay","Closed")))'
        f["util"] = f"=Live_Util*{L_}{RR['flag']}"
        f["gas"] = f"=Live_Gas*(1+Live_Esc)^MAX(0,{L_}{RR['t']}-1)*{L_}{RR['flag']}"
        yr = f"{L_}{RR['year']}"
        ty = f"'Inputs'!$B${TIER_R0}:$B${TIER_R1}"
        tp = f"'Inputs'!$C${TIER_R0}:$C${TIER_R1}"
        m_ = f"MATCH({yr},{ty},1)"
        f["carbonPx"] = (f"=IF(Sw_CarbonPath=2,'Inputs'!$C${TIER_R0},IF(Sw_CarbonPath=3,1+{I['carbonUplift']},1)*IF({yr}<='Inputs'!$B${TIER_R0},'Inputs'!$C${TIER_R0},IF({yr}>='Inputs'!$B${TIER_R1},'Inputs'!$C${TIER_R1},"
                         f"INDEX({tp},{m_})+(INDEX({tp},{m_}+1)-INDEX({tp},{m_}))*({yr}-INDEX({ty},{m_}))/(INDEX({ty},{m_}+1)-INDEX({ty},{m_})))))")
        f["carbon"] = f"={L_}{RR['carbonPx']}*Live_Carbon*{L_}{RR['flag']}"
        f["gj"] = f"={R_['dqh']}/{I['heaterEff']}*{I['hours']}*{I['kwhGj']}*{L_}{RR['util']}"
        f["co2"] = f"={L_}{RR['gj']}*{I['ef']}"
        f["fan"] = f"={R_['dqc']}*{I['fanFactor']}*{I['hours']}/1000*{L_}{RR['util']}"
        f["pumpMwh"] = f"={R_['pump']}*{I['hours']}/1000*{L_}{RR['util']}"
        f["fuelSav"] = f"={L_}{RR['gj']}*{L_}{RR['gas']}"
        f["carbonSav"] = f"={L_}{RR['co2']}*{L_}{RR['carbon']}"
        f["powerSav"] = f"=({L_}{RR['fan']}-{L_}{RR['pumpMwh']})*Live_Power"
        f["savings"] = f"=SUM({L_}{RR['fuelSav']}:{L_}{RR['powerSav']})"
        f["om"] = f"=-{R_['cap']}*{I['om']}*{L_}{RR['flag']}"
        f["pretax"] = f"={L_}{RR['savings']}+{L_}{RR['om']}"
        f["ucc"] = f"={R_['cap']}" if t == 0 else f"={P_}{RR['ucc']}-{P_}{RR['cca']}"
        f["cca"] = f"=IF({L_}{RR['flag']}=1,{L_}{RR['ucc']}*{I['ccaRate']}*IF({L_}{RR['opi']}=1,0.5,1),0)"
        f["dep"] = (f"=IF(Sw_Dep=2,{L_}{RR['cca']},IF(AND({L_}{RR['opi']}>=1,{L_}{RR['opi']}<={I['depYears']}),{R_['cap']}/MAX(1,{I['depYears']}),0)*{L_}{RR['flag']})")
        f["taxable"] = f"={L_}{RR['pretax']}-{L_}{RR['dep']}"
        f["taxpaid"] = f"=-{L_}{RR['taxable']}*{R_['tax']}"
        f["capex"] = f"=-{R_['cap']}" if t == 0 else 0
        f["cash"] = f"={L_}{RR['pretax']}+{L_}{RR['taxpaid']}+{L_}{RR['capex']}"
        f["cum"] = f"={L_}{RR['cash']}" if t == 0 else f"={P_}{RR['cum']}+{L_}{RR['cash']}"
        f["df"] = f"=1/(1+Live_Disc)^({L_}{RR['t']}-IF({L_}{RR['t']}>0,0.5*Sw_MidYear,0))"
        f["pv"] = f"={L_}{RR['cash']}*{L_}{RR['df']}"
        f["cumPv"] = f"={L_}{RR['pv']}" if t == 0 else f"={P_}{RR['cumPv']}+{L_}{RR['pv']}"
        f["dpb"] = "" if t == 0 else f'=IF(AND({L_}{RR["cumPv"]}>=0,{P_}{RR["cumPv"]}<0,{L_}{RR["pv"]}>0),{L_}{RR["t"]}-1+(-{P_}{RR["cumPv"]})/{L_}{RR["pv"]},"")'
        f["date"] = f"=DATE({L_}{RR['year']},12,31)"
        f["pb"] = "" if t == 0 else f'=IF(AND({L_}{RR["cum"]}>=0,{P_}{RR["cum"]}<0,{L_}{RR["cash"]}>0),{L_}{RR["t"]}-1+(-{P_}{RR["cum"]})/{L_}{RR["cash"]},"")'
        ad = f"(1-{R_['tax']})"
        f["cashAll"] = "" if t == 0 else (f"=IF({L_}{RR['flag']}=1,{L_}{RR['cash']},IF({L_}{RR['opi']}<1,0,({R_['dqh']}/{I['heaterEff']}*{I['hours']}*{I['kwhGj']}*Live_Util*(Live_Gas*(1+Live_Esc)^({L_}{RR['t']}-1)+{I['ef']}*{L_}{RR['carbonPx']}*Live_Carbon)"
                                          f"+({R_['dqc']}*{I['fanFactor']}-{R_['pump']})*{I['hours']}/1000*Live_Util*Live_Power-{R_['cap']}*{I['om']})*{ad}))")
        f["pvFuel"] = f"={L_}{RR['fuelSav']}*{L_}{RR['df']}"
        f["pvCarbon"] = f"={L_}{RR['carbonSav']}*{L_}{RR['df']}"
        f["pvPower"] = f"={L_}{RR['powerSav']}*{L_}{RR['df']}"
        f["pvGJ"] = f"={L_}{RR['gj']}*(1+Live_Esc)^MAX(0,{L_}{RR['t']}-1)*{L_}{RR['flag']}*{L_}{RR['df']}"
        f["pvCarbon100"] = f"={L_}{RR['co2']}*{L_}{RR['carbonPx']}*{L_}{RR['flag']}*{L_}{RR['df']}"
        f["dfFlag"] = f"={L_}{RR['df']}*{L_}{RR['flag']}"
        f["pvDep"] = f"=IF({R_['cap']}>0,{L_}{RR['dep']}/{R_['cap']},0)*{L_}{RR['df']}"
        fm = {"t": "int", "year": '0"E"', "phase": "gen", "flag": "flag", "util": "pct0", "gas": "usd2", "carbonPx": "usd", "carbon": "usd2", "gj": "n0", "co2": "n0", "fan": "n0", "pumpMwh": "n0",
              "df": "n4", "pb": "n2", "dpb": "n2", "pvGJ": "n0", "dfFlag": "n4", "pvDep": "n5", "opi": "int", "date": "mmm-yy"}
        for k_, rr in RR.items():
            v = f.get(k_)
            if v == "":
                continue
            cf.put(rr, c, v, "calc", fm.get(k_, "usdk" if k_ in USDROWS else "k"), bold=k_ in ("cash", "year", "savings", "pretax", "pv"), align="right" if k_ in ("t", "year", "phase", "opi") else None, italic=k_ == "phase")
        cf.ws.cell(row=RR["year"], column=c).border = Border(bottom=thick)
    for k_ in ("savings", "pretax"):
        cf.total_line(RR[k_], 2, last)
    for k_ in ("cash", "pv"):
        cf.output(RR[k_], 2, last)
    for cc in (2, 3, 4, 5):
        cf.ws.cell(row=RR["year"], column=cc).border = Border(bottom=thick)
    cf.ws.freeze_panes = f"{CL(T0COL)}{h0 + 3}"
    # group the detail rows
    for a_, b_ in [(RR["ucc"], RR["cca"]), (RR["pb"], RR["pvDep"])]:
        cf.ws.row_dimensions.group(a_, b_, outline_level=1, hidden=False)
    # outputs block
    o0 = RR["pvDep"] + 3
    rng = lambda k_: f"${CL(T0COL)}${RR[k_]}:${CL(last)}${RR[k_]}"
    cf.section(o0 - 1, "Outputs", 2, 4)
    outs = [("npv", "After-tax NPV", f"=SUM({rng('pv')})", "usd"),
            ("irr", "IRR", f'=IFERROR(IRR({rng("cash")},0.15),"n/a")', "pct"),
            ("payback", "Payback", f'=IF({R_["cap"]}<=0,0,IF(COUNT({rng("pb")})=0,"n/a",MIN({rng("pb")})))', "yrs"),
            ("co2", "CO2e avoided, first operating year", f"=INDEX({rng('co2')},2+Live_Delay)", "n0"),
            ("savings", "Savings, first operating year", f"=INDEX({rng('savings')},2+Live_Delay)", "usd"),
            ("low", "NPV at half gas and half carbon price", f"=D{o0}-0.5*(1-{R_['tax']})*(SUM({rng('pvFuel')})+SUM({rng('pvCarbon')}))", "usd"),
            ("pvgj", "PV of fuel GJ per $1/GJ", f"=SUM({rng('pvGJ')})", "n0"),
            ("pvcarbon", "PV of carbon saving (live)", f"=SUM({rng('pvCarbon')})", "usd"),
            ("pvcarbon100", "PV of carbon saving at 100 % realised", f"=SUM({rng('pvCarbon100')})", "usd"),
            ("pvpower", "PV of power saving", f"=SUM({rng('pvPower')})", "usd"),
            ("adf", "Σ discount factor, operating years", f"=SUM({rng('dfFlag')})", "n4"),
            ("ddf", "PV of depreciation per $ of capital", f"=SUM({rng('pvDep')})", "n4"),
            ("kcap", "NPV per $ of capital", f"=-1-(1-{R_['tax']})*{I['om']}*D{o0 + 10}+{R_['tax']}*D{o0 + 11}", "n4"),
            ("co2life", "CO2e avoided over the life", f"=SUM({rng('co2')})", "n0"),
            ("xnpv", "XNPV (dated cash flows)", f"=IFERROR(XNPV(Live_Disc,{rng('cash')},{rng('date')}),\"n/a\")", "usd"),
            ("xirr", "XIRR (dated cash flows)", f"=IFERROR(XIRR({rng('cash')},{rng('date')},0.15),\"n/a\")", "pct"),
            ("moic", "Cash-on-cash multiple (MOIC)", f"=IF({R_['cap']}>0,SUMIF({rng('cash')},\">0\")/{R_['cap']},\"n/a\")", "x"),
            ("pi", "Profitability index (PV inflows / capital)", f"=IF({R_['cap']}>0,(D{o0}+{R_['cap']})/{R_['cap']},\"n/a\")", "x"),
            ("dpb", "Discounted payback", f'=IF({R_["cap"]}<=0,0,IF(COUNT({rng("dpb")})=0,"n/a",MIN({rng("dpb")})))', "yrs"),
            ("hurdle", "Clears the IRR hurdle", f'=IF(ISNUMBER(D{o0 + 1}),IF(D{o0 + 1}>=Hurdle,"Yes","No"),"n/a")', None)]
    out = {}
    for i, (k_, lab_, f_, fmt) in enumerate(outs):
        rr = o0 + i
        cf.put(rr, 2, lab_, "label", bold=i < 3)
        cf.put(rr, 4, f_, "calc", fmt, bold=i < 3, align="right")
        out[k_] = cf.ref(rr, 4)
    # headline results beside the drivers
    cf.section(DR0 - 1, "Results", T0COL + 1, T0COL + 5)
    for i, (k_, lab_, fmt) in enumerate([("npv", "After-tax NPV", "usdm"), ("irr", "IRR", "pct"), ("payback", "Payback", "yrs"), ("low", "NPV at half gas and carbon price", "usdm"), ("co2", "CO2e avoided, first year, t", "n0"), ("savings", "Savings, first year", "usdm")]):
        cf.put(DR0 + i, T0COL + 1, lab_, "label", bold=i == 0)
        cf.put(DR0 + i, T0COL + 5, "=" + out[k_].split("!")[1], "calc", fmt, bold=i == 0, align="right")
    cf.footnotes(o0 + len(outs) + 1, ["Constant dollars, after tax, year-end discounting unless the mid-year switch is on. Used to compare the options; it is not a financing case.",
                                      "Tax losses are used by the owner in the year they arise, so the tax line can be positive."],
                 "Fired heat and power from Network, HotOil and the data sheets; prices from Toggles and Inputs.", c2=last)
    out.update({"rows": RR, "drv": R_, "first": T0COL, "last": last, "sheet": "CF_" + opt})
    CF[opt] = out


for o in ["S1", "S2", "S4"]:
    cf_sheet(o)
for o in ["S1", "S2", "S4"]:
    for k_, nmk in [("npv", "NPV"), ("irr", "IRR"), ("payback", "PB")]:
        sh, cell = CF[o][k_].split("!")
        rr_, cc_ = int(cell.split("$")[2]), 4
        name(f"Out_{nmk}_{o}", "CF_" + o, rr_, cc_)

# ====================================================================================== Sensitivity
se = S["Sensitivity"]
for c, w in zip("BCDEFGHIJKLMNO", [42, 12, 12, 12, 12, 12, 12, 3, 44, 13, 13, 14, 14, 14]):
    se.ws.column_dimensions[c].width = w
se.title("Sensitivity", "NPV is linear in gas price, carbon value, utilisation and capital, so these grids are exact closed forms of the cash-flow tabs, not approximations.", 15, units="CAD $, except where noted")
se.section(5, "Option and components", 2, 8)
pick = lambda k_: f"=CHOOSE(MATCH(Sel_Option,{{\"S1\",\"S2\",\"S4\"}},0),{CF['S1'][k_]},{CF['S2'][k_]},{CF['S4'][k_]})"
comp = [("opt", "Option", "=Sel_Option", None), ("npv", "NPV, live case", pick("npv"), "usd"), ("pvgj", "PV of fuel GJ per $1/GJ", pick("pvgj"), "n0"),
        ("pvc100", "PV of carbon saving at 100 % realised", pick("pvcarbon100"), "usd"), ("pvp", "PV of power saving", pick("pvpower"), "usd"),
        ("kcap", "NPV per $ of capital", pick("kcap"), "n4"), ("cap", "Capital, live case", f"=CHOOSE(MATCH(Sel_Option,{{\"S1\",\"S2\",\"S4\"}},0),{CAPEX['S1']},{CAPEX['S2']},{CAPEX['S4']})", "usd"),
        ("tax", "Tax rate applied", f"={I['tax']}*Sw_Tax", "pct"), ("gas", "Gas price, live", "=Live_Gas", "usd2"), ("carbon", "Carbon realised, live", "=Live_Carbon", "pct0"),
        ("util", "Utilisation, live", "=Live_Util", "pct0"), ("closed", "NPV rebuilt in closed form", None, "usd"), ("diff", "Difference", None, "usd")]
SE = {}
for i, (k_, lab, f_, fmt) in enumerate(comp):
    rr = 6 + i
    se.put(rr, 2, lab, "label", bold=k_ in ("npv", "closed"))
    SE[k_] = f"$C${rr}"
    if f_:
        se.put(rr, 3, f_, "link" if "!" in f_ or "Live" in f_ or "Sel" in f_ else "calc", fmt)


def npv_cf(g, c, u, k):
    """NPV for gas price g, carbon share c, utilisation u, capital multiplier k (closed form)."""
    return (f"(1-{SE['tax']})*({u}/{SE['util']})*({g}*{SE['pvgj']}+{c}*Sw_Carbon*{SE['pvc100']}+{SE['pvp']})+{SE['cap']}*{k}*{SE['kcap']}"
            )


se.put(6 + 11, 3, "=" + npv_cf(SE["gas"], SE["carbon"] + "/MAX(Sw_Carbon,1E-9)", SE["util"], "1"), "calc", "usd", bold=True)
se.put(6 + 12, 3, f"={SE['closed']}-{SE['npv']}", "calc", "usd")
# carbon in the closed form: Live_Carbon already includes the switch; divide it back out so the grid can show realised shares directly
# grids are 5 x 5 around the live case, with the live case marked
def grid(r0, c0, title, rowlab, collab, rows_, cols_, rfmt, cfmt, fn, live_r, live_c, c2):
    se.section(r0 - 1, title, c0, c2)
    se.put(r0, c0, f"{rowlab} (down), {collab} (across)", "note")
    for j, v in enumerate(cols_):
        se.put(r0, c0 + 1 + j, v, "input" if not str(v).startswith("=") else "calc", cfmt, bold=True, align="right").border = Border(bottom=thick)
    for i, v in enumerate(rows_):
        rr = r0 + 1 + i
        se.put(rr, c0, v, "input" if not str(v).startswith("=") else "calc", rfmt, bold=True, align="right").border = Border(right=thick)
        for j in range(len(cols_)):
            se.put(rr, c0 + 1 + j, "=" + fn(f"${CL(c0)}{rr}", f"{CL(c0 + 1 + j)}${r0}"), "calc", "usdm")
    a_ = f"{CL(c0 + 1)}{r0 + 1}"
    se.ws.conditional_formatting.add(f"{a_}:{CL(c0 + len(cols_))}{r0 + len(rows_)}", FormulaRule(
        formula=[f"AND(ABS(${CL(c0)}{r0 + 1}-{live_r})<0.00001,ABS({CL(c0 + 1)}${r0}-{live_c})<0.00001)"], font=Font(name="Arial", bold=True, color="000000"), fill=fill("BDD7EE"),
        border=Border(left=thick, right=thick, top=thick, bottom=thick)))


se.section(20, "Grid steps", 2, 8)
se.heads(21, 2, ["Step between grid lines", "Gas, $/GJ", "Capital, x", "Utilisation", "Discount", "Life, yr"], height=15)
se.put(22, 2, "Change these to widen or tighten the grids", "label")
for j, (v, fmt) in enumerate([(0.5, "usd2"), (0.15, "x"), (0.05, "pct0"), (0.01, "pct"), (2, "int")]):
    se.put(22, 3 + j, v, "input", fmt)
STP = dict(gas="$C$22", cap="$D$22", util="$E$22", disc="$F$22", life="$G$22")
axis = lambda live, st_: [f"={live}{'+' if k_ >= 0 else '-'}{abs(k_)}*{st_}" for k_ in (-2, -1, 0, 1, 2)]
CL_ = f"{SE['carbon']}/MAX(Sw_Carbon,1E-9)"
g0 = 26
grid(g0, 2, "S-1  NPV: gas price against capital estimate factor", "Gas price, $/GJ", "capital factor", axis(SE["gas"], STP["gas"]), axis("Live_Capex", STP["cap"]), "usd2", "x",
     lambda r_, c_: npv_cf(r_, CL_, SE["util"], f"({c_}/Live_Capex)"), SE["gas"], "Live_Capex", 8)
grid(g0, 10, "S-2  NPV: share of the carbon price realised against utilisation", "Carbon realised", "utilisation", [0.0, 0.25, 0.5, 0.75, 1.0], axis(SE["util"], STP["util"]), "0%", "pct0",
     lambda r_, c_: npv_cf(SE["gas"], r_, c_, "1"), CL_, SE["util"], 15)
g1 = g0 + 9
# Tornado
tn0 = 6
se.section(5, "Tornado: NPV change from the live case, $", 10, 15)
se.heads(tn0, 10, ["Driver", "Low input value", "High input value", "Low input", "High input"], height=24)
cfp = lambda k_: f"CHOOSE(MATCH(Sel_Option,{{\"S1\",\"S2\",\"S4\"}},0),{k_('S1')},{k_('S2')},{k_('S4')})"
cash_rng = lambda o: f"'CF_{o}'!${CL(T0COL + 1)}${CF[o]['rows']['cash']}:${CL(T0COL + YEARS)}${CF[o]['rows']['cash']}"
cash0 = lambda o: f"'CF_{o}'!${CL(T0COL)}${CF[o]['rows']['cash']}"
cashall = lambda o: f"'CF_{o}'!${CL(T0COL + 1)}${CF[o]['rows']['cashAll']}:${CL(T0COL + YEARS)}${CF[o]['rows']['cashAll']}"
dfr = lambda o: f"'CF_{o}'!${CL(T0COL + 1)}${CF[o]['rows']['df']}:${CL(T0COL + YEARS)}${CF[o]['rows']['df']}"
trow = lambda o: f"'CF_{o}'!${CL(T0COL + 1)}${CF[o]['rows']['opi']}:${CL(T0COL + YEARS)}${CF[o]['rows']['opi']}"
carbon_live = f"{SE['carbon']}/MAX(Sw_Carbon,1E-9)"
torn = [("Gas price (×0.6 / ×1.6)", f"={SE['gas']}*0.6", f"={SE['gas']}*1.6", lambda v: npv_cf(v, carbon_live, SE["util"], "1"), "usd2"),
        ("Carbon realised (20 % / 100 %)", "=0.2", "=1", lambda v: npv_cf(SE["gas"], v, SE["util"], "1"), "pct0"),
        ("Capital (−30 % / +50 %)", "=0.7", "=1.5", lambda v: npv_cf(SE["gas"], carbon_live, SE["util"], v), "x"),
        ("Utilisation (−15 / +5 points)", f"=MAX(0.05,{SE['util']}-0.15)", f"=MIN(1,{SE['util']}+0.05)", lambda v: npv_cf(SE["gas"], carbon_live, v, "1"), "pct0"),
        ("Discount rate (−2 / +2 points)", "=Live_Disc-0.02", "=Live_Disc+0.02", lambda v: cfp(lambda o: f"({cash0(o)}+NPV({v},{cash_rng(o)}))"), "pct"),
        ("Project life (−5 / +5 years)", "=MAX(5,Live_Life-5)", f"=MIN({YEARS},Live_Life+5)", lambda v: cfp(lambda o: f"({cash0(o)}+SUMPRODUCT(({trow(o)}<={v})*{dfr(o)}*{cashall(o)}))"), "n0")]
for i, (lab, lo, hi, fn, fmt) in enumerate(torn):
    rr = tn0 + 1 + i
    se.put(rr, 10, lab, "label")
    se.put(rr, 11, lo, "calc", fmt)
    se.put(rr, 12, hi, "calc", fmt)
    se.put(rr, 13, "=" + fn(f"K{rr}") + f"-{SE['npv']}", "calc", "usd")
    se.put(rr, 14, "=" + fn(f"L{rr}") + f"-{SE['npv']}", "calc", "usd")
TORN = (tn0 + 1, tn0 + len(torn))
per_ = lambda o: f"'CF_{o}'!${CL(T0COL + 1)}${CF[o]['rows']['t']}:${CL(T0COL + YEARS)}${CF[o]['rows']['t']}"
grid(g1, 2, "S-3  NPV: discount rate against project life", "Discount rate", "life, years", axis("Live_Disc", STP["disc"]), axis("Live_Life", STP["life"]), "pct", "int",
     lambda r_, c_: cfp(lambda o: f"({cash0(o)}+SUMPRODUCT(({trow(o)}<={c_})*(1+{r_})^-({per_(o)}-0.5*Sw_MidYear)*{cashall(o)}))"), "Live_Disc", "Live_Life", 8)
# what the minimum approach does to the energy target
se.section(g1 - 1, "S-4  Minimum approach: targets and running cost, process streams", 10, 15)
se.heads(g1, 10, ["ΔTmin, °C", "Fired heat, kW", "Cooling, kW", "Fuel, $k/yr", "Carbon, $k/yr", "Total, $k/yr"])
_y1 = f"'CF_S2'!${CL(T0COL + 1)}${CF['S2']['rows']['carbonPx']}"
for i in range(len(DTL)):
    rr = g1 + 1 + i
    tr_ = DTSW[0] + i
    se.put(rr, 10, f"='Targets'!$L${tr_}", "link", "n0", align="right")
    se.put(rr, 11, f"='Targets'!$M${tr_}", "link", "n0")
    se.put(rr, 12, f"='Targets'!$N${tr_}", "link", "n0")
    se.put(rr, 13, f"=K{rr}/{I['heaterEff']}*{I['hours']}*{I['kwhGj']}*Live_Util*Live_Gas", "calc", "k")
    se.put(rr, 14, f"=K{rr}/{I['heaterEff']}*{I['hours']}*{I['kwhGj']}*Live_Util*{I['ef']}*{_y1}*Live_Carbon", "calc", "k")
    se.put(rr, 15, f"=M{rr}+N{rr}", "calc", "k")
se.ws.conditional_formatting.add(f"J{g1 + 1}:O{g1 + len(DTL)}", FormulaRule(formula=[f"$J{g1 + 1}={A('dTmin')}"], font=Font(name="Arial", bold=True), fill=fill("BDD7EE")))
se.footnotes(g1 + 8, ["The marked cell is the live case and equals the NPV on the option tab.", "Grids follow the option picked on Toggles.",
                      "S-4 marks the live ΔTmin. A smaller approach saves fuel but needs larger exchangers.", "Carbon runs from none to the full TIER price, since credits cannot sell above it."], c2=8)
# breakevens
b0 = tn0 + len(torn) + 3
se.section(b0 - 1, "Breakevens (NPV = 0), formula", 10, 15)
be = [("Gas price, $/GJ", f"={SE['gas']}-{SE['npv']}/((1-{SE['tax']})*{SE['pvgj']})", "usd2"),
      ("Capital, $", f"={SE['cap']}-{SE['npv']}/{SE['kcap']}", "usd"),
      ("Capital headroom over the live estimate", f"=M{b0 + 1}/{SE['cap']}-1", "pct"),
      ("Carbon realised, share of TIER (at live gas)", f"=IFERROR(({SE['carbon']}/MAX(Sw_Carbon,1E-9))-{SE['npv']}/((1-{SE['tax']})*{SE['pvc100']}*Sw_Carbon),\"n/a\")", "pct0")]
BE = {}
for i, (lab, f_, fmt) in enumerate(be):
    rr = b0 + i
    se.put(rr, 10, lab, "label")
    se.put(rr, 13, f_, "calc", fmt, bold=True)
    BE[i] = se.ref(rr, 13)
se.put(b0 + 5, 10, "The Solve breakevens macro finds the same values with Goal Seek and writes them on Roll-Up.", "note")
se.ws.freeze_panes = "B5"

# ====================================================================================== Operability
op = S["Operability"]
op.title("Operability: off-design rating, control and safety", "Each exchanger is rated against its design point with effectiveness-NTU (counter-current), films scaled with flow^0.8. Pick the case on Toggles.", 34, units="kW, °C")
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
op.section(12, "Exchangers (recovery, excluding loop exchangers)", 2, 34)
op.heads(13, 2, OPC, height=36)
OR0 = 14
for i in range(NBLK):
    rr = OR0 + i
    nr = f"{NET['S1']['d0'] + i}"
    for j, col in enumerate("BCDEFGHIJ"):
        op.put(rr, 2 + j, f"=OFFSET('Network'!{col}{nr},{OP['blk']},0)" + ('&""' if j < 4 else ""), "link", ["gen", "gen", "gen", "gen", "n0", "n1", "n1", "n1", "n1"][j])
    op.put(rr, 11, f"=OFFSET('Network'!N{nr},{OP['blk']},0)", "link", "flag")
    ok = f'AND($C{rr}="recovery",$K{rr}=0)'
    op.put(rr, 12, f"=IF({ok},OFFSET('Network'!O{nr},{OP['blk']},0),\"\")", "link", "n2")
    op.put(rr, 13, f"=IF({ok},OFFSET('Network'!P{nr},{OP['blk']},0),\"\")", "link", "n2")
    op.put(rr, 14, f"=IF({ok},Sw_Fouling*(OFFSET('Network'!S{nr},{OP['blk']},0)+OFFSET('Network'!T{nr},{OP['blk']},0)),\"\")", "calc", "n3")
    op.put(rr, 15, f"=IF({ok},OFFSET('Network'!S{nr},{OP['blk']},0)+OFFSET('Network'!T{nr},{OP['blk']},0),\"\")", "calc", "n3")
    op.put(rr, 16, f"=IF({ok},OFFSET('Network'!K{nr},{OP['blk']},0),\"\")", "link", "n1")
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
op.section(L0 - 1, "Hot-oil loop at this case (S2 only): oil pump at constant speed, supply held at set point", 2, 20)
op.heads(L0, 2, ["Cold stream", "Duty, kW", "Cold in", "Cold out", "h cold", "R_f design", "R_f full", "LMTD", "C oil share", "C cold", "U", "U design", "UA", "ε", "Capability, kW", "Required, kW", "3-way bypass", "Shortfall, kW", "Peak flux", "Delivered, kW"], height=30)
isS2 = f"AND(Sel_OpOption=\"S2\",'HotOil'!{HO['q']}>0)"
COIL = f"('HotOil'!{HO['mOil']}*{I['oilCp']})"
for i in range(len(COLD)):
    rr = L0 + 1 + i
    hr = U0 + i
    act = f"AND({isS2},'HotOil'!$F${hr}>0)"
    op.put(rr, 2, COLD[i], "label", bold=True)
    op.put(rr, 3, f"=IF({act},'HotOil'!$F${hr},0)", "link", "n0")
    op.put(rr, 4, f"=IF({act},'HotOil'!$D${hr},\"\")", "link", "n1")
    op.put(rr, 5, f"=IF({act},'HotOil'!$E${hr},\"\")", "link", "n1")
    op.put(rr, 6, f"=IF({act},'HotOil'!$G${hr},\"\")", "link", "n2")
    op.put(rr, 7, f"=IF({act},'HotOil'!$I${hr},\"\")", "link", "n3")
    op.put(rr, 8, f"=IF({act},{I['foul_oil']}+INDEX({SC['rf']},MATCH(B{rr},{SC['id']},0)),\"\")", "calc", "n3")
    op.put(rr, 9, f"=IF({act},'HotOil'!$M${hr},\"\")", "link", "n2")
    op.put(rr, 10, f"=IF({act},{COIL}*C{rr}/'HotOil'!{HO['q']},\"\")", "calc", "n2")
    op.put(rr, 11, f"=IF({act},{OP['f']}*C{rr}/MAX(E{rr}-D{rr},0.000001),\"\")", "calc", '[>=1000000]"boils"_);#,##0.0_)')
    op.put(rr, 12, f"=IF({act},1/(1/{I['oilH']}+{OP['f']}^(-{I['exponent']})/F{rr}+IF({OP['clean']}=1,0,H{rr})),\"\")", "calc", "n4")
    op.put(rr, 13, f"=IF({act},1/(1/{I['oilH']}+1/F{rr}+G{rr}),\"\")", "calc", "n4")
    op.put(rr, 14, f"=IF({act},C{rr}/I{rr}*L{rr}/M{rr},\"\")", "calc", "n1")
    cmin, cmax = f"MIN(J{rr},K{rr})", f"MAX(J{rr},K{rr})"
    ntu, cr = f"(N{rr}/{cmin})", f"({cmin}/{cmax})"
    op.put(rr, 15, f"=IF({act},IF(ABS(1-{cr})<0.000001,{ntu}/(1+{ntu}),(1-EXP(-{ntu}*(1-{cr})))/(1-{cr}*EXP(-{ntu}*(1-{cr})))),\"\")", "calc", "n4")
    op.put(rr, 16, f"=IF({act},O{rr}*{cmin}*('HotOil'!{HO['supply']}-D{rr}),\"\")", "calc", "n0")
    op.put(rr, 17, f"=IF({act},{OP['f']}*C{rr},\"\")", "calc", "n0")
    op.put(rr, 18, f"=IF({act},IF(P{rr}>0,MAX(0,1-Q{rr}/P{rr}),0),\"\")", "calc", "pct")
    op.put(rr, 19, f"=IF({act},IF(Q{rr}-P{rr}>{I['rateTol']}*Q{rr},Q{rr}-P{rr},0),\"\")", "calc", "n0")
    op.put(rr, 20, f"=IF({act},L{rr}*('HotOil'!{HO['supply']}-E{rr}),\"\")", "calc", "n1")
    op.put(rr, 21, f"=IF({act},MIN(P{rr},Q{rr}),0)", "calc", "n0")
LU1 = L0 + len(COLD)
w0 = LU1 + 2
DLV = f"SUM(U{L0 + 1}:U{LU1})"
WR = {k_: w0 + i for i, k_ in enumerate(["ret", "ch", "uw", "uwd", "uaw", "cmin", "cmax", "eps", "cap", "req", "div", "short"])}
g_ = lambda k_: f"$F${WR[k_]}"
wl = [("ret", "Oil return at this case, °C", f"=IF({isS2},'HotOil'!{HO['supply']}-{DLV}/{COIL},\"\")", "n1"),
      ("ch", "Exhaust C at this case, kW/K", f"=IF({isS2},{OP['f']}*'HotOil'!{HO['cpx']},\"\")", "n2"),
      ("uw", "WHRU U at this case", f"=IF({isS2},1/({OP['f']}^(-{I['exponent']})/'HotOil'!{HO['hx']}+1/{I['oilH']}+IF({OP['clean']}=1,0,{I['foul_flue']}+{I['foul_oil']})),\"\")", "n4"),
      ("uwd", "WHRU U design", f"=IF({isS2},'HotOil'!{HO['uWf']},\"\")", "n4"),
      ("uaw", "WHRU UA", f"=IF({isS2},'HotOil'!{HO['q']}/'HotOil'!{HO['lmW']}*{g_('uw')}/{g_('uwd')},\"\")", "n1"),
      ("cmin", "C min", f"=IF({isS2},MIN({g_('ch')},{COIL}),\"\")", "n2"),
      ("cmax", "C max", f"=IF({isS2},MAX({g_('ch')},{COIL}),\"\")", "n2"),
      ("eps", "WHRU effectiveness", "", "n4"),
      ("cap", "WHRU capability, kW", f"=IF({isS2},{g_('eps')}*{g_('cmin')}*('HotOil'!{HO['tin']}-{g_('ret')}),\"\")", "n0"),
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
op.section(s0 - 1, "Result at this case", 2, 12)
blk = lambda col: f"OFFSET('Network'!${col}${NET['S1']['d0']}:${col}${NET['S1']['d1']},{OP['blk']},0)"
sm = [("fired", "Fired heat, kW", f"={OP['f']}*(SUMIFS({blk('F')},{blk('C')},\"heater\")-{OP['summer']}*SUMIFS({blk('F')},{blk('C')},\"heater\",{blk('E')},\"C5\"))"
                                   f"+IF({isS2},{OP['f']}*'HotOil'!{HO['deficit']},0)+SUM(AG{OR0}:AG{OR1})+IF({isS2},SUM(S{L0 + 1}:S{LU1})+{OP['short']},0)", "n0"),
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
op.section(mx0 - 1, "All twelve cases (values written by the Run operating cases macro)", 2, 20)
op.heads(mx0, 2, ["Season", "Throughput", "Condition", "Fired, kW", "Cooling, kW", "Largest bypass", "Exhaust diverted", "Peak flux, kW/m²", "Every duty met"], height=30)
PRE = json.load(open(PREF)) if (PREF := __import__("pathlib").Path(__file__).with_name("prefill.json")).exists() else {}
for i in range(12):
    rr = mx0 + 1 + i
    op.put(rr, 2, "Winter" if i < 6 else "Summer", "label")
    op.put(rr, 3, [1, 1, 0.75, 0.75, 0.5, 0.5][i % 6], "input", "pct0")
    op.put(rr, 4, ["Fouled", "Clean"][i % 2], "label")
    for j in range(6):
        op.put(rr, 5 + j, (PRE.get("op") or [[None] * 6] * 12)[i][j], "input", ["n0", "n0", "pct", "pct", "n1", "flag"][j])
OPMX = mx0 + 1
name("Op_Matrix", "Operability", OPMX, 2)
op.put(mx0 + 13, 2, "Largest bypass needed, with control margin", "label", bold=True)
op.put(mx0 + 13, 7, f"=IF(COUNT(G{mx0 + 1}:G{mx0 + 12})=0,0,CEILING(MAX(G{mx0 + 1}:G{mx0 + 12})+{I['bypassMargin']},0.05))", "calc", "pct0", bold=True)
op.put(mx0 + 14, 2, f'=IF(OR(COUNT(E{mx0 + 1})=0,Op_Throughput<>1,Op_Season<>"Winter",Op_Condition<>"Fouled"),"Press Run operating cases on Toggles after changing the plant.",IF(ABS(E{mx0 + 1}-{OP["r_fired"].split("!")[1]})<1,"Table matches the live plant.","The plant has changed since this table was run: press Run operating cases on Toggles."))', "note")
# bypass sizing, control, tube rupture
cs0 = mx0 + 17
op.section(cs0 - 1, "Control structure (one handle per controlled variable)", 2, 20)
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
    pres = f"'Streams'!$J${srow(s_)}=1"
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
op.section(tr0 - 1, "Tube-rupture screen, API 521 10/13 rule (Excel, from the design pressures on Streams)", 2, 20)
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
op.put(tr0 + NBLK + 1, 12, "Not a pressure case: oil leaking into hot exhaust is a fire case. Needs leak detection, WHRU isolation and a fire-rated duct.", "note")
op.put(tr0 + NBLK + 2, 2, "Credible tube-rupture cases", "label", bold=True)
op.put(tr0 + NBLK + 2, 6, f"=SUM(I{tr0 + 1}:I{tr0 + NBLK})", "calc", "int", bold=True)
OP["rupture"] = op.ref(tr0 + NBLK + 2, 6)
op.put(tr0 + NBLK + 4, 2, "Where a case is credible, give the low-pressure side a design pressure of at least 10/13 of the high-pressure side, or a relief path.", "note")
op.ws.freeze_panes = "C14"

# ====================================================================================== Piping (layout_tabs.py)
import layout_tabs
layout_tabs.piping(globals())

# ====================================================================================== Trip
tp = S["Trip"]
for c, w in zip("BCDEFGHIJKLMN", [40, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12]):
    tp.ws.column_dimensions[c].width = w
tp.title("Turbine trip: reboiler duty after the exhaust heat is lost", "Lumped loop model: oil and metal give up heat to the reboiler (UA), the fired backup ramps after its delay. Euler steps of 1 s.", 14, units="kW, s, °C")
tp.section(5, "Set-up", 2, 4)
tset = [("Qdem", "Amine reboiler demand", "kW", f"='Streams'!$K${srow('C2')}", "n0"),
        ("loopQ", "Reboiler duty from the loop", "kW", f"=IF('HotOil'!$F${U0 + 1}>0,'HotOil'!$F${U0 + 1},0)", "n0"),
        ("compQ", "Reboiler duty from compressor heat (lost)", "kW", f"=SUMIFS({NETR('F')},{NETR('C')},\"recovery\",{NETR('E')},\"C2\",{NETR('D')},\"H1\")+SUMIFS({NETR('F')},{NETR('C')},\"recovery\",{NETR('E')},\"C2\",{NETR('D')},\"H2\")", "n0"),
        ("firedQ", "Reboiler duty fired at design", "kW", f"=SUMIFS({NETR('F')},{NETR('C')},\"heater\",{NETR('E')},\"C2\")", "n0"),
        ("otherQ", "Other duty that survives the trip", "kW", "=MAX(0,D6-D7-D8-D9)", "n0"),
        ("tm0", "Mean oil temperature at the trip", "°C", f"=('HotOil'!{HO['supply']}+'HotOil'!{HO['ret']})/2", "n1"),
        ("ua", "Reboiler UA", "kW/K", f"=D7/MAX(D11-{I['reboilerT']},1)", "n1"),
        ("cap", "Loop heat capacity (oil and metal)", "kJ/K", f"=Loop_Oil*{I['oilRho']}*{I['oilCp']}*Loop_Metal", "n0"),
        ("tau", "Loop time constant", "s", "=D13/MAX(D12,0.000001)", "n0"),
        ("mode", "Backup standby mode", "", "=Trip_Mode", None),
        ("delay", "Delay before the burner adds duty", "s", f"=INDEX('Inputs'!$C${TRIP_R0}:$C${TRIP_R1},MATCH(Trip_Mode,'Inputs'!$B${TRIP_R0}:$B${TRIP_R1},0))", "n0"),
        ("ramp", "Ramp, share of full duty per minute", "", f"=INDEX('Inputs'!$D${TRIP_R0}:$D${TRIP_R1},MATCH(Trip_Mode,'Inputs'!$B${TRIP_R0}:$B${TRIP_R1},0))", "pct0"),
        ("standby", "Standby firing, share of duty", "", f"=INDEX('Inputs'!$E${TRIP_R0}:$E${TRIP_R1},MATCH(Trip_Mode,'Inputs'!$B${TRIP_R0}:$B${TRIP_R1},0))", "pct"),
        ("step", "Burner step per second", "kW", "=D17*D6/60", "n1"),
        ("q0", "Burner duty at the trip", "kW", "=MAX(D9,D18*D6)", "n0")]
TP = {}
for i, (k_, lab, unit, f_, fmt) in enumerate(tset):
    rr = 6 + i
    tp.put(rr, 2, lab, "label")
    tp.put(rr, 3, unit, "note")
    tp.put(rr, 4, f_, "link" if "!" in f_ or "Trip_Mode" in f_ else "calc", fmt)
    TP[k_] = f"$D${rr}"
# results
tp.section(5, "Results", 6, 9)
N_T = 1800
T0 = 30
T1 = T0 + N_T
tres = [("min", "Lowest reboiler duty", f"=MIN(G{T0}:G{T1})", "pct"),
        ("below", "Seconds below 95 %", f'=COUNTIF(G{T0}:G{T1},"<0.95")', "n0"),
        ("recover", "Back to 99 % after", f'=IFERROR(_xlfn.MINIFS(B{T0}:B{T1},G{T0}:G{T1},">=0.99",I{T0}:I{T1},"<0.99",B{T0}:B{T1},">0"),"n/a")', "n0"),
        ("gj", "Heat not delivered", f"=SUM(H{T0}:H{T1})/1000000", "n2"),
        ("m3", "Amine under-stripped", f"=H9*1000000/({I['steamRatio']}*{I['steamLatent']})/1000", "n1"),
        ("min_", "Minutes of amine circulation", f"=IF('Streams'!{Q['amineM3H'].split('!')[1]}>0,H10/'Streams'!{Q['amineM3H'].split('!')[1]}*60,\"n/a\")", "n1"),
        ("cost", "Standby fuel and carbon cost", f"={TP['standby']}*{TP['Qdem']}*{I['hours']}*{I['kwhGj']}/{I['heaterEff']}*(Live_Gas+{I['ef']}*'Inputs'!$C${TIER_R0 + 1}*Live_Carbon)", "usd")]
for i, (k_, lab, f_, fmt) in enumerate(tres):
    rr = 6 + i
    tp.put(rr, 6, lab, "label")
    tp.put(rr, 8, f_, "calc", fmt, bold=True)
    TP["r_" + k_] = tp.ref(rr, 8)
tp.section(T0 - 2, "Time series (1-second steps, 30 minutes)", 2, 9)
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
tp.ws.freeze_panes = f"C{T0}"

# ====================================================================================== MC
mc = S["MC"]
for c, w in zip("BCDEFGHIJKLMNOP", [8, 11, 11, 11, 11, 14, 11, 11, 11, 11, 3, 34, 14, 10, 10]):
    mc.ws.column_dimensions[c].width = w
mc.title("Monte Carlo", "1,000 live runs: each row turns four random numbers into prices, capital and utilisation, then prices the option picked on Toggles.", 16, units="CAD $")
MCN = 1000
mc.section(5, "Runs", 2, 11)
mc.heads(6, 2, ["Run", "Gas ×", "Carbon ×", "Capital ×", "Utilisation", "NPV, $", "Draw, gas", "Draw, carbon", "Draw, capital", "Draw, util."])
MC0 = 7
MC1 = MC0 + MCN - 1
_rnd = __import__("random").Random(482)
tri_ = lambda u, k_: f"IF({k_}_hi<={k_}_lo,{k_}_ml,IF({u}<({k_}_ml-{k_}_lo)/({k_}_hi-{k_}_lo),{k_}_lo+SQRT({u}*({k_}_hi-{k_}_lo)*({k_}_ml-{k_}_lo)),{k_}_hi-SQRT((1-{u})*({k_}_hi-{k_}_lo)*({k_}_hi-{k_}_ml))))"
S_ = lambda k_: f"'Sensitivity'!{SE[k_]}"
for i in range(MCN):
    rr = MC0 + i
    vals = [(2, i + 1, "0"), (3, "=" + tri_(f"H{rr}", "MC_gas"), "0.000"), (4, "=" + tri_(f"I{rr}", "MC_carbon"), "0.000"), (5, "=" + tri_(f"J{rr}", "MC_capex"), "0.000"), (6, "=" + tri_(f"K{rr}", "MC_util"), "0.0%"),
            (7, f"=(1-{S_('tax')})*(F{rr}/{S_('util')})*(C{rr}*{S_('gas')}*{S_('pvgj')}+D{rr}*{S_('carbon')}*{S_('pvc100')}+{S_('pvp')})+{S_('cap')}*E{rr}*{S_('kcap')}", '$#,##0_);($#,##0)')]
    vals += [(8 + j, round(_rnd.random(), 6), "0.0000") for j in range(4)]
    for cc, v_, fm_ in vals:
        c = mc.ws.cell(row=rr, column=cc, value=v_)
        c.font = font(BLUE if cc >= 8 or cc == 2 else "000000", size=8)
        c.number_format = fm_
NPVR = f"$G${MC0}:$G${MC1}"
name("MC_Draws", "MC", MC0, 8)
mc.section(5, "Summary", 13, 16)
mstat = [("opt", "Option", "=Sel_Option", None), ("n", "Runs", f"=COUNT({NPVR})", "n0"),
         ("p10", "P10", f"=SMALL({NPVR},ROUND(0.1*(N7-1),0)+1)", "usd"), ("p50", "P50", f"=SMALL({NPVR},ROUND(0.5*(N7-1),0)+1)", "usd"), ("p90", "P90", f"=SMALL({NPVR},ROUND(0.9*(N7-1),0)+1)", "usd"),
         ("mean", "Mean", f"=AVERAGE({NPVR})", "usd"), ("loss", "Chance of a loss", f"=COUNTIF({NPVR},\"<0\")/N7", "pct"), ("live", "NPV, live case", f"={S_('npv')}", "usd")]
MCS = {}
for i, (k_, lab, f_, fmt) in enumerate(mstat):
    rr = 6 + i
    mc.put(rr, 13, lab, "label", bold=k_ in ("p50",))
    mc.put(rr, 14, f_, "calc", fmt, bold=k_ in ("p50",))
    MCS[k_] = mc.ref(rr, 14)
mc.section(17, "Histogram", 13, 16)
mc.heads(18, 13, ["Bin, upper ($M)", "Count", "Share"])
NBIN = 24
for i in range(NBIN):
    rr = 19 + i
    mc.put(rr, 13, f"=(MIN({NPVR})+(MAX({NPVR})-MIN({NPVR}))/{NBIN}*{i + 1})/1000000", "calc", "n2", align="right")
    mc.put(rr, 14, f'=COUNTIFS({NPVR},"<="&M{rr}*1000000)' + ("" if i == 0 else f'-SUM(N19:N{rr - 1})') if i < NBIN - 1 else f"=$N$7-SUM(N19:N{rr - 1})", "calc", "n0")
    mc.put(rr, 15, f"=N{rr}/$N$7", "calc", "pct")
HIST = (19, 19 + NBIN - 1)
mc.footnotes(19 + NBIN + 1, ["Triangular ranges are on Toggles. NPV uses the closed form on Sensitivity, which matches the option tab exactly.", "New Monte Carlo draw on Toggles replaces the blue random numbers."], c=13, c2=16)
mc.ws.freeze_panes = "B7"

# ====================================================================================== Roll-Up
ru = S["Roll-Up"]
for c, w in zip("BCDEFGHIJKLMNO", [44, 10, 14, 14, 14, 14, 3, 14, 14, 14, 14, 14, 18, 14]):
    ru.ws.column_dimensions[c].width = w
ru.title("Roll-up: options side by side", "Every figure flows from the option tabs for the live case on Toggles.", 15, units="CAD $M unless noted")
ru.section(5, "Results by option", 2, 7)
OPTS = ["A", "S4", "S1", "S2"]
ru.heads(6, 2, ["", "Unit", "A  Do nothing", "S4  Steam-ratio trim", "S1  Process heat recovery", "S2  Exhaust heat + hot-oil loop"], height=30)
cfv = lambda o, k_: ("0" if o == "A" else CF[o][k_])
RU = {}
rows_ru = [
    ("qh", "Fired heat", "MW", lambda o: f"=({BASE_QH})/1000" if o == "A" else f"='CF_{o}'!{CF[o]['drv']['qh']}/1000", "n2"),
    ("dqh", "Fired heat saved", "MW", lambda o: "=0" if o == "A" else f"='CF_{o}'!{CF[o]['drv']['dqh']}/1000", "n2"),
    ("rec", "Heat recovered between streams", "MW", lambda o: f"={MT['A']['total']}/1000" if o in ("A", "S4") else f"={NET[o]['rec']}/1000", "n2"),
    ("cut", "Fired heat cut at design rate", "%", lambda o: "=0" if o == "A" else f"=1-{CL(4 + OPTS.index(o))}7/$D$7", "pct"),
    ("cutYr", "Fired heat cut, average over the year", "%", lambda o: "=0" if o == "A" else f"='CF_{o}'!{CF[o]['drv']['dqh']}/'CF_{o}'!{CF[o]['drv']['qhBase']}", "pct"),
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
    ru.put(rr, 2, lab, "label", bold=k_ in ("npv",))
    ru.put(rr, 3, unit, "note")
    for j, o in enumerate(OPTS):
        ru.put(rr, 4 + j, fn(o), "link", fmt, bold=k_ in ("npv",), align="right")
    RU[k_] = rr
# unit economics in the selected volume unit
ue0 = 7 + len(rows_ru) + 2
ru.section(ue0 - 1, "Unit economics (per Mscf or per boe; pick the unit on Toggles)", 2, 7)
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
    ru.put(rr, 2, lab, "label")
    ru.put(rr, 3, unit, "calc")
    for j, o in enumerate(OPTS):
        ru.put(rr, 4 + j, fn(CL(4 + j), o), "calc", fmt, align="right")
    RU[k_] = rr
ru.put(ue0 + len(ru_u), 2, f'=IF(Sel_Units="BOE","Barrels of oil equivalent at "&TEXT({I["boeFactor"]},"0")&" Mscf per boe (6:1, NI 51-101). ","")&"Per-unit figures use the live utilization; flowing units are the design rate."', "note")
# decision matrix
dm0 = ue0 + len(ru_u) + 3
ru.section(dm0 - 1, "Decision matrix (min–max scores, 1 = worst, 5 = best)", 2, 15)
ru.heads(dm0, 2, ["Criterion", "Weight", "A", "S4", "S1", "S2", "", "Score A", "Score S4", "Score S1", "Score S2", "Better when"], height=24)
crit = [("npv", "After-tax NPV", "w_npv", True), ("co2", "CO2e avoided", "w_co2", True), ("capex", "Capital", "w_capex", False), ("payback", "Payback", "w_payback", False),
        ("units", "New units", "w_units", False), ("low", "NPV at half prices", "w_robust", True)]
for i, (k_, lab, w, hib) in enumerate(crit):
    rr = dm0 + 1 + i
    ru.put(rr, 2, lab, "label")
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
ru.total_line(dmT, 9, 12)
ru.put(dmT + 1, 2, "Rank", "label", bold=True)
for j in range(4):
    c_ = CL(9 + j)
    ru.put(dmT + 1, 9 + j, f"=RANK({c_}{dmT},$I${dmT}:$L${dmT},0)", "calc", "int", bold=True, align="center")
ru.put(dmT + 4, 2, "Recommended option", "label", bold=True)
ru.put(dmT + 4, 4, f'=INDEX($I${dm0}:$L${dm0},MATCH(1,$I${dmT + 1}:$L${dmT + 1},0))', "calc", bold=True)
ru.ws.cell(row=dm0, column=9).value = "A"
ru.ws.cell(row=dm0, column=10).value = "S4"
ru.ws.cell(row=dm0, column=11).value = "S1"
ru.ws.cell(row=dm0, column=12).value = "S2"
for j in range(4):
    ru.ws.cell(row=dm0, column=9 + j).font = font(bold=True, size=8)
name("Recommended", "Roll-Up", dmT + 4, 4)
RU["rank"] = dmT + 1
# scenario outputs (macro)
sc0 = dmT + 7
ru.section(sc0 - 1, "Scenario outputs (values written by the Run scenarios macro)", 2, 15)
ru.heads(sc0, 2, ["Case", "", "S1 NPV, $M", "S2 NPV, $M", "S4 NPV, $M", "S2 IRR", "", "S2 payback, yrs", "Recommended", "Gas, $/GJ", "Carbon realised", "Capital ×", "Run at"], height=24)
for i, cname in enumerate(CASES):
    rr = sc0 + 1 + i
    ru.put(rr, 2, cname, "label")
    _pv = (PRE.get("scn") or [None] * NC_)[i]
    for j, fmt in zip(range(4, 15), ["usdm", "usdm", "usdm", "pct", None, "n1", None, "usd2", "pct0", "x", "yyyy-mm-dd hh:mm"]):
        if j == 8:
            continue
        ru.put(rr, j, _pv[j - 4] if _pv else None, "input", fmt, align="right" if j == 10 else None)
SCN0 = sc0 + 1
name("Scn_Out", "Roll-Up", SCN0, 2)
ru.put(sc0 + NC_ + 1, 2, f'=IF(COUNT(E{sc0 + 1})=0,"Press Run scenarios on Toggles to fill this table.",IF(Live_Case<>1,"Values from the last Run scenarios. The macro sets each case, recalculates everything, copies the results and restores the live case.",IF(ABS(E{sc0 + 1}-{CF["S2"]["npv"]})<1,"Up to date with the base case on Toggles.","The base case has changed since this was run: press Run scenarios on Toggles.")))', "note")
# breakevens (macro)
bk0 = sc0 + NC_ + 5
ru.section(bk0 - 1, "Breakevens for the option on Toggles (Goal Seek, Solve breakevens macro)", 2, 15)
ru.heads(bk0, 2, ["Breakeven", "", "Goal Seek", "Formula", "Difference"])
for i, (lab, ref_) in enumerate([("Gas price for zero NPV, $/GJ", BE[0]), ("Capital for zero NPV, $", BE[1]), ("Capital at the IRR hurdle, $", None)]):
    rr = bk0 + 1 + i
    ru.put(rr, 2, lab, "label")
    ru.put(rr, 4, (PRE.get("be") or [None] * 3)[i], "input", "usd2" if i == 0 else "usd")
    if ref_:
        ru.put(rr, 5, "=" + ref_, "link", "usd2" if i == 0 else "usd")
        ru.put(rr, 6, f'=IF(ISNUMBER(D{rr}),D{rr}-E{rr},"")', "calc", "usd2" if i == 0 else "usd")
    else:
        ru.put(rr, 5, "No closed form; Goal Seek on IRR", "note")
name("BE_Out", "Roll-Up", bk0 + 1, 4)
# output log (macro)
lg0 = bk0 + 6
ru.section(lg0 - 1, "Output log (values written by the Snapshot outputs macro, newest at the bottom)", 2, 15)
ru.heads(lg0, 2, ["Live case", "", "S1 NPV, $M", "S2 NPV, $M", "S4 NPV, $M", "S2 IRR", "", "S2 payback, yrs", "Recommended", "Carbon path", "Delay, yrs", "Tax depreciation", "Taken at"], height=24)
LOGN = 15
for i in range(LOGN):
    rr = lg0 + 1 + i
    ru.put(rr, 2, None, "calc")
    for j, fmt in zip(range(4, 15), ["usdm", "usdm", "usdm", "pct", None, "n1", None, None, "int", None, "yyyy-mm-dd hh:mm"]):
        if j == 8:
            continue
        ru.put(rr, j, None, "calc", fmt)
    for cc in range(2, 15):
        ru.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
name("Log_Out", "Roll-Up", lg0 + 1, 2)
ru.put(lg0 + LOGN + 1, 2, f"Snapshot outputs on Toggles or the Dashboard adds a row; after {LOGN} rows the oldest drops off. Clear log empties the table.", "note")
ru.ws.conditional_formatting.add(f"D{RU['hurdle']}:G{RU['hurdle']}", FormulaRule(formula=[f'D{RU["hurdle"]}="No"'], font=Font(name="Arial", color="9C0006", bold=True)))
ru.ws.conditional_formatting.add(f"D{RU['hurdle']}:G{RU['hurdle']}", FormulaRule(formula=[f'D{RU["hurdle"]}="Yes"'], font=Font(name="Arial", color="006100", bold=True)))
ru.ws.freeze_panes = "D7"

# ====================================================================================== Exergy
xg = S["Exergy"]
xg.title("Exergy", "Second-law view of the heating and cooling system: where useful work potential is lost in each option.", 16, units="kW, °C, K")
for c, w in zip("BCDEFGHIJKLMNOPQR", [10, 9, 10, 10, 11, 10, 10, 10, 10, 9, 11, 11, 12, 12, 12, 12, 11]):
    xg.ws.column_dimensions[c].width = w
T0K = f"({I['x_t0']}+273.15)"
XROWS = []
_st = lambda col, s_: f"'Streams'!${col}${srow(s_)}"
for o in ("A", "S4"):
    for i in range(MT["A"]["n"]):
        m_ = MT["A"]["d0"] + i
        XROWS.append((o, "rec", f"='Matches'!$B${m_}", "exchange", f"='Matches'!$T${m_}", *[f"='Matches'!${c_}${m_}" for c_ in "IUJV"], None))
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
    N_ = lambda c_, r_: f"'Network'!${c_}${r_}"
    for i in range(NMX):
        r_ = d0 + i
        XROWS.append((o, "rec", f"={N_('B', r_)}", "exchange", f"={N_('F', r_)}*(1-{N_('N', r_)})", *[f"={N_(c_, r_)}" for c_ in "GHIJ"], None))
    for i in range(5):
        r_ = d0 + NMX + i
        XROWS.append((o, "fired", f"={N_('B', r_)}", "heater", f"={N_('F', r_)}", None, None, f"={N_('I', r_)}", f"={N_('J', r_)}", None))
    for i in range(5):
        r_ = d0 + NMX + 5 + i
        XROWS.append((o, "air", f"={N_('B', r_)}", "cooler", f"={N_('F', r_)}", f"={N_('G', r_)}", f"={N_('H', r_)}", None, None, None))
    XROWS.append((o, "rec", "Gas pressure drop", "power", f"=SUM('HX_{o}'!$D${HX[o]['rows']['dpkw']}:${CL(3 + NMX)}${HX[o]['rows']['dpkw']})", None, None, None, None, None))
    if o == "S2":
        H_ = lambda k_: f"'HotOil'!{HO[k_]}"
        XROWS.append((o, "loop", "WHRU", "exchange", f"={H_('q')}", f"={H_('tin')}", f"={H_('tout')}", f"={H_('ret')}", f"={H_('supply')}", None))
        for i in range(5):
            XROWS.append((o, "loop", f"Oil to C{i + 1}", "exchange", f"='HotOil'!$F${U0 + i}", f"={H_('supply')}", f"={H_('ret')}", f"='HotOil'!$D${U0 + i}", f"='HotOil'!$E${U0 + i}", None))
        XROWS.append((o, "loop", "Oil pump", "power", f"={H_('pumpKw')}", None, None, None, None, None))
    ts_ = _st("D", "H6") if o == "S1" else f"({_st('D', 'H6')}-('HotOil'!{HO['q']}+SUMIFS('Network'!$F${d0}:$F${d0 + NMX - 1},'Network'!$D${d0}:$D${d0 + NMX - 1},\"H6\",'Network'!$N${d0}:$N${d0 + NMX - 1},0))/{_st('F', 'H6')})"
    XROWS.append((o, "stack", "Stack", "stack", f"={_st('F', 'H6')}*({ts_}-{I['x_t0']})", f"={ts_}", f"={I['x_t0']}", None, None, f"={_st('F', 'H6')}"))
XS0 = 8
xn = len(XROWS)
XS1 = XS0 + xn - 1
xg.section(XS0 - 2, "Exergy lost by unit", 2, 16)
xg.heads(XS0 - 1, 2, ["Option", "Place", "Unit", "Kind", "Heat or power, kW", "Hot in, °C", "Hot out, °C", "Cold in, °C", "Cold out, °C", "CP, kW/K",
                      "Tm hot, K", "Tm cold, K", "Fuel exergy, kW", "Electricity, kW", "Exergy lost, kW"], height=30)
xg.ws.column_dimensions["D"].width = 16
for i, (o, pl_, un_, kd_, q_, hi_, ho_, ci_, co_, cp_) in enumerate(XROWS):
    rr = XS0 + i
    for j, v_ in enumerate([o, pl_, un_, kd_]):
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
XST = lambda s_: f"$P${XT0 + 1 + STREAMS.index(s_)}"
XR = lambda col: f"${col}${XS0}:${col}${XS1}"
fade(xg.ws, f"B{XS0}:P{XS1}", f'$D{XS0}=""')
XB0 = XT0 + len(STREAMS) + 5
xg.section(XB0 - 2, "Exergy balance by option", 2, 10)
xg.heads(XB0 - 1, 2, ["Item", "", "", "", "Unit", "Today", "S4", "S1", "S2"])
XC0 = 7                                          # first option column of the balance
XOPTS = ["A", "S4", "S1", "S2"]
XPL = [("fired", "Fired heaters"), ("stack", "Exhaust to stack"), ("air", "Air coolers and fans"), ("rec", "Recovery exchangers"), ("loop", "Hot-oil loop")]
XG = {}
rr = XB0
for k_, lab in XPL:
    xg.put(rr, 2, lab, "label")
    xg.put(rr, 6, "kW lost", "note")
    for j, o in enumerate(XOPTS):
        xg.put(rr, XC0 + j, f'=SUMIFS({XR("P")},{XR("B")},"{o}",{XR("C")},"{k_}")', "calc", "n0")
    XG[k_] = rr
    rr += 1
rows_x = [("lost", "Exergy lost", "kW", lambda c, o: f"=SUM({c}{XB0}:{c}{XB0 + len(XPL) - 1})", "n0", True),
          ("fuel", "Fuel exergy burned", "kW", lambda c, o: f'=SUMIFS({XR("N")},{XR("B")},"{o}")', "n0", False),
          ("elec", "Electricity (fans, oil pump)", "kW", lambda c, o: f'=SUMIFS({XR("O")},{XR("B")},"{o}")', "n0", False),
          ("hotIn", "Released by process hot streams", "kW", lambda c, o: "=" + "+".join(XST(s_) + ("*(1-MIN(0.4,Live_S4cut/100))" if o == "S4" and s_ == "H4" else "") for s_ in ["H1", "H2", "H3", "H4", "H5"]), "n0", False),
          ("exhIn", "Turbine exhaust exergy", "kW", lambda c, o: "=" + XST("H6"), "n0", False),
          ("out", "Taken up by the process", "kW", lambda c, o: "=" + "+".join(XST(s_) + ("*(1-MIN(0.4,Live_S4cut/100))" if o == "S4" and s_ == "C2" else "") for s_ in ["C1", "C2", "C3", "C4", "C5"]), "n0", False),
          ("input", "Exergy supplied", "kW", None, "n0", False),
          ("psi", "Second-law efficiency ψ", "", None, "pct", True),
          ("res", "Balance closure (supplied − taken up − lost)", "kW", None, "n0", False)]
for k_, lab, unit, fn, fmt, bold in rows_x:
    XG[k_] = rr
    rr += 1
for k_, lab, unit, fn, fmt, bold in rows_x:
    r_ = XG[k_]
    xg.put(r_, 2, lab, "label", bold=bold)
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
xg.put(rr + 1, 2, "Losses are against a 15 °C dead state; fuel exergy is 1.04 × LHV. Fired heaters lose most because flame-temperature energy ends up as 120 to 200 °C process heat; the stack loses the exhaust's remaining exergy.", "note")
pass
XG_CHART_ROW = rr + 4

# ====================================================================================== Checks
ck = S["Checks"]
for c, w in zip("BCDEFGHI", [60, 16, 16, 14, 12, 9, 64, 3]):
    ck.ws.column_dimensions[c].width = w
ck.title("Checks", "Every check applies to every case. A failure turns the badge on each tab red.", 9, units="As listed")
ck.heads(7, 2, ["Check", "Value", "Target", "Difference", "Tolerance", "OK", "Note"])
CK = []


def chk(lab, xl, app, tol, kind="abs", note="", fmt="n2"):
    CK.append((lab, xl, app, tol, kind, note, fmt))


for o_, lab_ in (("S1", "S1"), ("S2", "S2")):
    chk(f"{o_} heat balance on the cold streams, kW", "=" + NET[o_]["balance"], "=0", 0.5, note="Recovery plus heaters equals every cold duty", fmt="n3")
    chk(f"{o_} heat balance on the hot streams, kW", "=" + NET[o_]["hotbal"], "=0", 0.5, note="Recovery plus coolers plus stack equals every hot duty", fmt="n3")
    chk(f"{o_} fired heat is not below its pinch target, kW", "=" + TG[o_]["qh"], "=" + NET[o_]["heat"], 0.5, kind="le", note="No design can beat the target", fmt="n1")
    chk(f"{o_} interval heat adds up to every stream duty, kW", "=" + HN[o_]["duty"], "=0", 0.01, note="HEN against Streams", fmt="n3")
    chk(f"{o_} exchangers that are not feasible, or push heat uphill (count)", "=" + HN[o_]["feas"], "=0", 0, note="Second law, interval by interval", fmt="int")
    chk(f"{o_} exchangers below the approach they need (count)", "=" + NET[o_]["approach"], "=0", 0, fmt="int")
    chk(f"{o_} exchangers with F below 0.8 (count)", "=" + NET[o_]["fmin"], "=0", 0, fmt="int")
    chk(f"{o_} exchangers whose shells are smaller than the area needed (count)", "=" + NET[o_]["short"], "=0", 0, fmt="int")
    chk(f"{o_} data sheets: failures of area, velocity or pressure drop (count)", "=" + HX[o_]["fail"], "=0", 0, fmt="int")
    chk(f"{o_} data sheets: largest heat-balance gap, kW", "=" + HX[o_]["bal"], "=0", 1, fmt="n3")
    chk(f"{o_} data sheets agree with HX_Select (largest difference)", "=" + HX[o_]["diff"], "=0", 0.001, note="Two separate calculations of the same exchanger", fmt="n5")
chk("Hot-oil loop passes every design check (1 = yes)", f"='HotOil'!{HO['ok']}", "=1", 0, fmt="int")
chk("Heat into the oil equals heat out of it, kW", f"='HotOil'!$F${U1 + 1}", f"='HotOil'!{HO['q']}", 0.5, fmt="n1")
for j_, o_ in enumerate(["A", "S4", "S1", "S2"]):
    chk(f"{'Today' if o_ == 'A' else o_} exergy balance closes, share of the exergy supplied", f"='Exergy'!{CL(XC0 + j_)}{XG['res']}/'Exergy'!{CL(XC0 + j_)}{XG['input']}", "=0", 0.000001, note="Supplied less taken up less lost, amine boiling at 121 °C throughout", fmt="pct2")
for o in ["S1", "S2", "S4"]:
    rw = CF[o]["rows"]
    chk(f"{o} NPV by a second route (Excel NPV function), $", "=" + CF[o]["npv"], f"=IF(Sw_MidYear=1,{CF[o]['npv']},'CF_{o}'!${CL(T0COL)}${rw['cash']}+NPV(Live_Disc,'CF_{o}'!${CL(T0COL + 1)}${rw['cash']}:${CL(T0COL + YEARS)}${rw['cash']}))", 1, fmt="usd")
chk("Sensitivity closed form reproduces the live NPV, $", f"='Sensitivity'!{SE['closed']}", f"='Sensitivity'!{SE['npv']}", 1, fmt="usd")
chk("Operability: at 100 %, winter, fouled, fired heat equals the design, kW", "=" + OP["r_fired"], f"=IF(AND(Op_Throughput=1,Op_Season=\"Winter\",Op_Condition=\"Fouled\",Sw_Fouling=1),IF(Sel_OpOption=\"S1\",{NET['S1']['heat']},{NET['S2']['heat']}+'HotOil'!{HO['deficit']}),{OP['r_fired']})", 1, fmt="n1")
chk("Operability: every controlled variable has its own handle (1 = yes)", "=" + OP["dof"], "=1", 0, fmt="int")
chk("Mechanical: nozzles over their momentum limit (count)", "=" + ME["bad"], "=0", 0, note="S2 exchangers, Mech", fmt="int")
chk("Piping: pressures round the hot-oil loop close, kPa", f"='Piping'!{PIPING['p_err']}", "=0", 0.001, note="Every loss and level counted once", fmt="n3")
chk("Piping: layout checks that fail when the live case is the drawn one (count)", "=IF(AND(Sel_Pipe=\"As drawn\",SUM('Drawings'!$E$8:$E$12)=5),Layout_Fails,0)", "=0", 0, note="The 15 checks of drawing HR-LST-01", fmt="int")
chk("GA_Live: tubes drawn in the section against tubes in the exchanger", "=GA_TubesDrawn", "=GA_Tubes", 0, fmt="int")
chk("Decision weights add up to 100", f"=SUM('Roll-Up'!$C${dm0 + 1}:$C${dmT - 1})", "=100", 0.001, fmt="n0")
chk("Timeline long enough for the project life plus any delay", "=Live_Life+Live_Delay", f"={YEARS}", 0, kind="le", fmt="int")
CK0 = 8
for i, (lab, xl, app, tol, kind, note, fmt) in enumerate(CK):
    rr = CK0 + i
    ck.put(rr, 2, lab, "label")
    ck.put(rr, 3, xl, "link", fmt)
    ck.put(rr, 4, app, "link", fmt)
    ck.put(rr, 5, f'=IFERROR(C{rr}-D{rr},IF(C{rr}=D{rr},0,""))', "calc", fmt)
    ck.put(rr, 6, tol, "input", "sci" if tol and tol < 0.001 else "n2")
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
ck.section(sx0 - 1, "Simulator cross-check (information; enter HYSYS, Aspen or DWSIM duties in blue)", 2, 9)
ck.heads(sx0, 2, ["Stream", "Model duty, kW", "Simulator duty, kW", "Difference", "Target", "Within 5 %", "Note"])
for i, s in enumerate(STREAMS):
    rr = sx0 + 1 + i
    ck.put(rr, 2, f"=\"{s}  \"&'Streams'!$U${srow(s)}", "calc")
    ck.put(rr, 3, f"='Streams'!$K${srow(s)}", "link", "n0")
    ck.put(rr, 4, None, "input", "n0")
    AMAP.setdefault("sim", {})[s] = {"sheet": "Checks", "ref": f"D{rr}"}
    ck.put(rr, 5, f'=IF(AND(ISNUMBER(D{rr}),C{rr}>0),D{rr}/C{rr}-1,"")', "calc", "pct")
    ck.put(rr, 6, 0.05, "input", "pct0")
    ck.put(rr, 7, f'=IF(ISNUMBER(E{rr}),IF(ABS(E{rr})<=F{rr},1,0),"")', "calc", "flag", align="center")
ck.check_format(f"G{sx0 + 1}:G{sx0 + len(STREAMS)}")
ck.ws.freeze_panes = "B8"

# ====================================================================================== App_Check
apc = S["App_Check"]
for c, w in zip("BCDEFGH", [48, 12, 16, 16, 13, 12, 60]):
    apc.ws.column_dimensions[c].width = w
apc.title("Side check against the app", "The app solves the same plant with its own code. Blue cells are written when the app exports this workbook; no formula elsewhere reads them.", 8, units="Units as listed")
apc.section(5, "Inputs the app used", 2, 8)
apc.heads(6, 2, ["Input", "Unit", "Live here", "App", "Same"])
ACI = [("capacity", "Plant size", "MMscf/d", "Live_Size", "n1"), ("acidGasPct", "Acid gas", "%", "Live_Acid", "n1"), ("inletHeater", "Winter inlet heater", "1/0", "Live_Heater", "int"), ("inletPct", "Heating season", "%", "Live_Season", "n0"),
       ("dTmin", "ΔTmin", "°C", "Live_DTmin", "n1"), ("stackT", "Exhaust stack limit", "°C", "Live_Stack", "n0"), ("oilSupply", "Hot-oil supply", "°C", "Live_Oil", "n0"), ("gasPrice", "Gas price", "$/GJ", "Live_Gas", "usd2"), ("carbonPct", "Carbon realised", "%", "Live_Carbon*100", "n0"),
       ("utilPct", "Utilisation", "%", "Live_Util*100", "n0"), ("discountPct", "Discount rate", "%", "Live_Disc*100", "n1"), ("life", "Project life", "yr", "Live_Life", "n0"), ("capexFactor", "Capital factor", "x", "Live_Capex", "x"), ("s4CutPct", "S4 steam cut", "%", "Live_S4cut", "n0"), ("fouling", "Fouling allowance", "1/0", "Sw_Fouling", "int")]
for i, (k_, lab_, u_, f_, fm_) in enumerate(ACI):
    rr = 7 + i
    apc.put(rr, 2, lab_, "label")
    apc.put(rr, 3, u_, "note")
    apc.put(rr, 4, "=" + f_, "calc", fm_)
    apc.put(rr, 5, CV[k_], "app", fm_)
    apc.put(rr, 6, f"=IF(ABS(D{rr}-E{rr})<0.0001,1,0)", "calc", "flag", align="center")
    AMAP["results"].append({"key": "in." + k_, "ref": f"E{rr}"})
ai1 = 7 + len(ACI) - 1
apc.check_format(f"F7:F{ai1}")
apc.put(ai1 + 1, 2, "Same inputs and default switches", "label", bold=True)
apc.put(ai1 + 1, 6, f"=IF(AND(MIN(F7:F{ai1})=1,Sw_Tax=1,Sw_MidYear=0,Sw_Pump=1,Sw_CarbonPath=1,Live_Delay=0,Sw_Dep=1,Live_Esc=0),1,0)", "calc", "flag", bold=True, align="center")
SAME = f"$F${ai1 + 1}"
RES = D["results"]
ar0 = ai1 + 5
apc.section(ar0 - 2, "Results", 2, 8)
apc.heads(ar0 - 1, 2, ["Result", "Unit", "This workbook", "App", "Difference", "Within 1 %", "Note"])
ACR = [("S1.qhMin", "Fired-heat target, process streams", "kW", "=" + TG["S1"]["qh"], "n0"), ("S1.pinchHot", "Pinch, hot side", "°C", "=" + TG["S1"]["pinchHot"], "n1"), ("S2.qhMin", "Fired-heat target with exhaust", "kW", "=" + TG["S2"]["qh"], "n0"),
       ("base.qh", "Fired heat today", "kW", f"={BASE_QH}", "n0")]
for o in ("S1", "S2", "S4"):
    ACR += [(f"{o}.qh", f"{o} fired heat", "kW", f"='CF_{o}'!{CF[o]['drv']['qh']}", "n0"), (f"{o}.capex", f"{o} capital", "$", "=" + CAPEX[o], "usd"), (f"{o}.npv", f"{o} after-tax NPV", "$", "=" + CF[o]["npv"], "usd"),
            (f"{o}.irr", f"{o} IRR", "%", "=" + CF[o]["irr"], "pct"), (f"{o}.co2", f"{o} CO2e avoided, year 1", "t", "=" + CF[o]["co2"], "n0"), (f"{o}.score", f"{o} decision score", "", f"='Roll-Up'!{CL(9 + OPTS.index(o))}{dmT}", "n2")]
ACR += [(f"mech.{c_}.{k_}", f"{lab_}: {what}", "mm" if k_ != "S1n" else "in", "=" + ME[c_](k_), "n1") for c_, lab_ in (("C2", "Amine reboiler"), ("C5", "Inlet gas exchanger")) for k_, what in (("sh", "shell plate"), ("ts", "tubesheet"), ("S1n", "shell inlet nozzle"))]
ACR += [("loop.aW", "WHRU area", "m²", f"='HotOil'!{HO['aW']}", "n1"), ("loop.pumpKw", "Oil pump power", "kW", f"='HotOil'!{HO['pumpKw']}", "n1"), ("coil.dp", "WHRU gas-side pressure drop", "kPa", f"='HotOil'!{HO['c_dp']}", "n3"), ("X.S2.psi", "S2 second-law efficiency", "%", f"='Exergy'!{CL(XC0 + 3)}{XG['psi']}", "pct"),
        ("trip.minPct", "Turbine trip, lowest reboiler duty", "%", "=" + TP["r_min"], "pct")]
for i, (k_, lab_, u_, f_, fm_) in enumerate(ACR):
    rr = ar0 + i
    v_ = RES.get(k_, "")
    apc.put(rr, 2, lab_, "label")
    apc.put(rr, 3, u_, "note")
    apc.put(rr, 4, f_, "calc", fm_)
    apc.put(rr, 5, v_ if v_ != "" else None, "app", fm_)
    apc.put(rr, 6, f'=IF(AND(ISNUMBER(D{rr}),ISNUMBER(E{rr})),D{rr}-E{rr},"")', "calc", fm_ if fm_ != "pct" else "pct2")
    apc.put(rr, 7, f'=IF({SAME}=0,"n/a",IF(AND(ISNUMBER(D{rr}),ISNUMBER(E{rr})),IF(ABS(D{rr}-E{rr})<=0.01*MAX(ABS(E{rr}),0.01),1,0),IF(ISNUMBER(E{rr}),0,"n/a")))', "calc", "flag", align="center")
    AMAP["results"].append({"key": k_, "ref": f"E{rr}"})
ar1 = ar0 + len(ACR) - 1
apc.check_format(f"G{ar0}:G{ar1}")
apc.put(ar1 + 1, 2, "Results outside 1 %", "label", bold=True)
apc.put(ar1 + 1, 7, f"=COUNTIF(G{ar0}:G{ar1},0)", "calc", "int", bold=True, align="center")
name("App_Differences", "App_Check", ar1 + 1, 7)
apc.footnotes(ar1 + 3, ["Information only: it does not feed the model checks badge.", "The app builds its network by a search over the interval table, this workbook from the list on Matches. For plants far from the base case the two can pick different exchangers, so small differences are expected there."], c2=8)
apc.ws.freeze_panes = "B5"

# ====================================================================================== Dashboard
db = S["Dashboard"]
for c in range(2, 26):
    db.ws.column_dimensions[CL(c)].width = 10
db.ws.column_dimensions["Z"].width = 2
db.title("Dashboard", "Live case results. Step through cases with the buttons; every figure recalculates from Toggles.", 25, units="CAD $")
db.ws.row_dimensions[5].height = 28
db.ws.freeze_panes = "A6"
db.put(5, 2, "Live case", "label", bold=True)
lc = db.put(5, 4, "=Live_Case_Name", "link", bold=True, size=10)
db.ws.merge_cells("D5:G5")
lc.alignment = Alignment(horizontal="left", vertical="center")
db.ws.cell(row=5, column=2).alignment = Alignment(vertical="center")
DB_BTN = {"row": 5, "col0": 8}
# KPI strip
kp = [("Recommended option", "=Recommended", None), ("Fired heat today", f"='Roll-Up'!D{RU['qh']}", '0.00" MW"'),
      ("Pinch target, process", f"={TG['S1']['qh']}/1000", '0.00" MW"'), ("Fired heat with S2", f"='Roll-Up'!G{RU['qh']}", '0.00" MW"'),
      ("Fired heat cut with S2", f"='Roll-Up'!G{RU['cut']}", "pct0"), ("CO2e avoided, year 1", f"={CF['S2']['co2']}/1000", '0.0" kt"'),
      ("S2 capital", "=" + CAPEX["S2"], "usdm"), ("S2 after-tax NPV", "=" + CF["S2"]["npv"], "usdm")]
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
            f_ = f"='Roll-Up'!{CL(9 + j_)}{dmT}"
        elif k_ == "rank":
            f_ = f"='Roll-Up'!{CL(9 + j_)}{dmT + 1}"
        else:
            f_ = f"='Roll-Up'!{CL(4 + j_)}{RU[k_]}"
        cell = db.put(rr, c, f_, "link", fmt)
        cell.alignment = Alignment(horizontal="right", vertical="center")
    for cc in range(2, 26):
        db.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    db.ws.row_dimensions[rr].height = 17
    code_cell = f'"{code}"'
    db.ws.conditional_formatting.add(f"B{rr}:Y{rr}", FormulaRule(formula=[f"$B$8={code_cell}"], font=Font(name="Arial", color=NAVY, bold=True), fill=fill("E7ECF5")))
db.put(16, 2, "Shaded row: recommended option. Scores use the decision matrix on Roll-Up.", "note")


from openpyxl.chart.text import RichText, Text
from openpyxl.chart.title import Title
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import Paragraph, ParagraphProperties, CharacterProperties, Font as DFont, RegularTextRun


def _cp(size, bold=False, color="404040"):
    return CharacterProperties(sz=size, b=bold, solidFill=color, latin=DFont(typeface="Arial"), cs=DFont(typeface="Arial"))


def _rich(size, bold=False, color="595959"):
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=_cp(size, bold, color)), endParaRPr=_cp(size, bold, color))])


def _title(text, size=1100, bold=True, color="1F3864"):
    cp = _cp(size, bold, color)
    return Title(tx=Text(rich=RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=cp), r=[RegularTextRun(rPr=cp, t=text)])])), overlay=False)


def _noline():
    return GraphicalProperties(ln=LineProperties(noFill=True))


def style_chart(ch, title, ytitle=None, xtitle=None, w=22.6, h=7.3, legend="t"):
    """Bank-style chart: no gridlines, no frame, light axis line, 9 pt grey labels, navy title."""
    ch.title = _title(title)
    ch.style = 2
    ch.height, ch.width = h, w
    ch.roundedCorners = False
    ch.graphical_properties = _noline()
    ch.plot_area.graphicalProperties = GraphicalProperties(noFill=True, ln=LineProperties(noFill=True))
    if ch.legend is not None:
        ch.legend.position = legend
        ch.legend.overlay = False
        ch.legend.txPr = _rich(900)
    for ax_, t_, line_ in ((ch.x_axis, xtitle, True), (ch.y_axis, ytitle, False)):
        ax_.delete = False
        ax_.majorGridlines = None
        ax_.minorGridlines = None
        ax_.majorTickMark = "none"
        ax_.minorTickMark = "none"
        ax_.txPr = _rich(900)
        ax_.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill="BFBFBF", w=9525)) if line_ else _noline()
        if t_:
            ax_.title = _title(t_, 900, False, "595959")
    return ch


COLORS = ["1F3864", "8497B0", "A6A6A6", "D6DCE4", "595959", "BFBFBF"]


def color_series(ch, cols=COLORS, line=False, width=28575):
    for i, s in enumerate(ch.series):
        c = cols[i % len(cols)]
        s.graphicalProperties.line.solidFill = c
        if line:
            s.graphicalProperties.line.width = width
            s.smooth = False
        else:
            s.graphicalProperties.solidFill = c


def labels(ch, fmt, size=900, pos=None):
    ch.dataLabels = DataLabelList()
    for k_ in ("showSerName", "showCatName", "showLegendKey", "showPercent"):
        setattr(ch.dataLabels, k_, False)
    ch.dataLabels.showVal = True
    ch.dataLabels.numFmt = fmt
    ch.dataLabels.txPr = _rich(size, True, "404040")
    if pos:
        ch.dataLabels.position = pos


BAND = [(18, "Process design"), (35, "Operation"), (52, "Option economics"), (69, "What drives the answer"), (86, "Equipment and hot-oil loop")]
for r_, t_ in BAND:
    db.section(r_, t_, 2, 25)
CH_ROW = {k_: r_ + 1 for k_, r_ in zip(("proc", "op", "econ", "drive"), (18, 35, 52, 69))}
CHART_ROWS = 15
# 1 NPV by option
c1 = BarChart()
c1.type = "col"
c1.gapWidth = 80
c1.add_data(Reference(ru.ws, min_col=4, max_col=7, min_row=RU["npv"]), from_rows=True, titles_from_data=False)
c1.set_categories(Reference(ru.ws, min_col=9, max_col=12, min_row=dm0))
style_chart(c1, "After-tax NPV by option, $M")
labels(c1, '$#,##0.0,,"M"', pos="outEnd")
c1.legend = None
c1.y_axis.numFmt = '$#,##0,,"M"'
c1.y_axis.delete = True
color_series(c1, ["8497B0"])
db.ws.add_chart(c1, f"B{CH_ROW['econ']}")
# 2 cumulative cash (scatter on calendar years so the axis reads cleanly)
c2 = ScatterChart()
c2.scatterStyle = "lineMarker"
yr_ref = Reference(S["CF_S2"].ws, min_col=T0COL, max_col=T0COL + YEARS, min_row=CF["S2"]["rows"]["year"])
for o in ["S1", "S2", "S4"]:
    rr = CF[o]["rows"]["cum"]
    s = Series(Reference(S["CF_" + o].ws, min_col=T0COL, max_col=T0COL + YEARS, min_row=rr), yr_ref, title=o)
    s.marker.symbol = "none"
    c2.series.append(s)
style_chart(c2, "Cumulative after-tax cash flow, $M")
c2.x_axis.numFmt = "0"
c2.x_axis.majorUnit = 5
c2.x_axis.scaling.min = int(E["startYear"]) - 1
c2.x_axis.scaling.max = int(E["startYear"]) - 1 + YEARS
c2.x_axis.tickLblPos = "low"
c2.y_axis.numFmt = '$#,##0,,"M"'
color_series(c2, ["8497B0", "1F3864", "A6A6A6"], line=True)
db.ws.add_chart(c2, f"N{CH_ROW['econ']}")
# 3 tornado
c4 = BarChart()
c4.type = "bar"
c4.grouping = "clustered"
c4.overlap = 100
c4.gapWidth = 40
c4.add_data(Reference(se.ws, min_col=13, max_col=14, min_row=tn0, max_row=TORN[1]), titles_from_data=True)
c4.set_categories(Reference(se.ws, min_col=10, min_row=TORN[0], max_row=TORN[1]))
style_chart(c4, "What moves NPV (option on Toggles), change from live, $M")
c4.x_axis.tickLblPos = "low"
c4.y_axis.numFmt = '$#,##0.0,,"M"'
c4.x_axis.numFmt = '$#,##0.0,,"M"'
color_series(c4, ["A6A6A6", "1F3864"])
db.ws.add_chart(c4, f"B{CH_ROW['drive']}")
# 4 MC
c8 = BarChart()
c8.type = "col"
c8.gapWidth = 15
c8.add_data(Reference(mc.ws, min_col=14, min_row=HIST[0], max_row=HIST[1]), titles_from_data=False)
c8.set_categories(Reference(mc.ws, min_col=13, min_row=HIST[0], max_row=HIST[1]))
style_chart(c8, "Monte Carlo NPV distribution, runs per bin", None, "NPV, $M (upper edge of bin)")
c8.legend = None
c8.x_axis.numFmt = "0.0"
c8.x_axis.tickLblSkip = 3
c8.y_axis.numFmt = "0"
color_series(c8, ["8497B0"])
db.ws.add_chart(c8, f"N{CH_ROW['drive']}")
# 5 composite curves
c3 = ScatterChart()
c3.scatterStyle = "lineMarker"
for cx_, lab in [(4, "Hot composite"), (6, "Cold composite")]:
    xs = Reference(tt.ws, min_col=cx_, min_row=COMPO[0], max_row=COMPO[1])
    ys = Reference(tt.ws, min_col=cx_ + 1, min_row=COMPO[0], max_row=COMPO[1])
    s = Series(ys, xs, title=lab)
    s.marker.symbol = "none"
    c3.series.append(s)
style_chart(c3, "Composite curves, process streams", "°C", "Enthalpy, kW")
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
style_chart(c7, "Pinch targets against ΔTmin, MW", None, "ΔTmin, °C")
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
style_chart(c5, "Turbine trip: amine reboiler duty delivered, share of demand", None, "Seconds after the trip")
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
# 8 heat flux
c6 = ScatterChart()
c6.scatterStyle = "lineMarker"
for col_, lab_ in [(10, "Peak flux"), (11, "Limit, 8,000 Btu/h·ft²")]:
    s6 = Series(Reference(ho.ws, min_col=col_, min_row=HO_FLUX[0], max_row=HO_FLUX[1]), Reference(ho.ws, min_col=9, min_row=HO_FLUX[0], max_row=HO_FLUX[1]), title=lab_)
    s6.marker.symbol = "none"
    c6.series.append(s6)
style_chart(c6, "Amine reboiler heat flux against oil supply, kW/m²", None, "Oil supply, °C")
c6.x_axis.scaling.min = 140
c6.x_axis.scaling.max = 200
c6.x_axis.majorUnit = 10
color_series(c6, ["1F3864", "C00000"], line=True)
c6.series[1].graphicalProperties.line.dashStyle = "dash"
c6.series[1].graphicalProperties.line.width = 15875
db.ws.add_chart(c6, f"N{CH_ROW['op']}")
for r_ in range(17, 103):
    if db.ws.row_dimensions[r_].height is None:
        db.ws.row_dimensions[r_].height = 15
for r_, _ in BAND:
    db.ws.row_dimensions[r_].height = 16
    db.ws.row_dimensions[r_ - 1].height = 8
db.print_setup("A1:Z102")
db.ws.sheet_properties.pageSetUpPr.fitToPage = False   # Excel ignores manual breaks under fit-to-page
db.ws.page_setup.scale = 56
db.ws.row_breaks.append(__import__("openpyxl").worksheet.pagebreak.Break(id=50))

# second copies on the working tabs
for ch_fn, ws_, anchor in [(lambda: None, None, None)]:
    pass

# exergy chart
cx = BarChart()
cx.type = "bar"
cx.grouping = "stacked"
cx.overlap = 100
cx.gapWidth = 60
cx.add_data(Reference(xg.ws, min_col=XC0, max_col=XC0 + 3, min_row=XG["fired"], max_row=XG["loop"]), from_rows=True, titles_from_data=False)
cx.set_categories(Reference(xg.ws, min_col=XC0, max_col=XC0 + 3, min_row=XB0 - 1))
for i_, (k_, lab) in enumerate(XPL):
    cx.series[i_].tx = SeriesLabel(v=lab)
style_chart(cx, "Exergy lost by place, kW", w=22.6, h=8.5, legend="b")
color_series(cx, ["1F3864", "BFBFBF", "8497B0", "D6DCE4", "595959", "A6A6A6"])
cx.y_axis.numFmt = "#,##0"
cx.x_axis.delete = False
cx.y_axis.delete = False
xg.ws.add_chart(cx, f"B{XG_CHART_ROW}")

# ====================================================================================== live drawings, flow diagram, CAD set (layout_tabs.py)
layout_tabs.ga(globals())
layout_tabs.flow(globals())
layout_tabs.drawings(globals())
layout_tabs.sweep(globals())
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
t_ = cv.put(3, 4, "Process design, operability and option economics model  |  CHE 482 Individual Project, University of Waterloo", "white", size=9)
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
        ("Fired heat, today to S2", f'=TEXT(({BASE_QH})/1000,"0.00")&" to "&TEXT(\'Roll-Up\'!G{RU["qh"]},"0.00")&" MW"', False),
        ("S2 after-tax NPV, live case", "=" + CF["S2"]["npv"], False),
        ("Prepared by", "Trevor van den Heuvel", False),
        ("Course", "CHE 482, University of Waterloo", False),
        ("Calculation", "Every figure is calculated in this workbook", False),
        ("Side check", '=IF(App_Differences=0,"Agrees with the Heat Recovery app","Differs from the app: see App_Check")', False)]
for i, (lab_, f_, b_) in enumerate(summ):
    rr = 8 + i
    cv.put(rr, 3, lab_, "label", bold=True)
    c_ = cv.put(rr, 4, f_, "calc", "usdm" if "NPV" in lab_ else None, bold=b_)
    c_.alignment = Alignment(horizontal="left")
    for cc in (3, 4):
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=thin)
cv.ws.conditional_formatting.add("D10", FormulaRule(formula=['LEFT($D$10,2)="OK"'], font=Font(name="Arial", color="006100", bold=True)))
cv.ws.conditional_formatting.add("D10", FormulaRule(formula=['LEFT($D$10,2)<>"OK"'], font=Font(name="Arial", color="9C0006", bold=True)))
cv.section(7, "Formatting key", 6, 8)
key = [("Input", "1,234", "input", "Assumption you may change (Toggles, Inputs)"), ("From the app", "1,234", "app", "Written by the app for the side check only"),
       ("Formula", "1,234", "calc", "Calculated on the same tab"), ("Link", "1,234", "link", "Read from another tab"), ("Check, good", "OK", "check", "The check passes"), ("Check, bad", "ERROR", "check0", "The check fails")]
for i, (nm0, v, role, txt) in enumerate(key):
    rr = 8 + i
    c = cv.put(rr, 7, v, {"check": "calc", "check0": "calc"}.get(role, role), align="center")
    if role == "check":
        c.fill, c.font = fill("C6EFCE"), font("006100", True)
    if role == "check0":
        c.fill, c.font = fill("FFC7CE"), font("9C0006", True)
    cv.put(rr, 6, nm0, "label", bold=True)
    cv.put(rr, 8, txt, "note")
    for cc in (6, 7, 8):
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
cv.section(20, "Contents", 3, 4)
rr = 21
for gname, gcol, names_ in GROUPS:
    for cc in (3, 4):
        cv.ws.cell(row=rr, column=cc).fill = fill(LGREY)
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=thin)
    c = cv.put(rr, 3, gname, "label", bold=True)
    c.border = Border(bottom=thin, left=Side(style="thick", color=gcol))
    rr += 1
    for n in names_:
        if n == "Cover":
            continue
        c = cv.put(rr, 3, f'=HYPERLINK("#\'{n}\'!A1","{n}")', "label")
        c.font = font("1F3864", False, 9, underline="single")
        c.alignment = Alignment(indent=1)
        cv.put(rr, 4, DESC[n], "note")
        for cc in (3, 4):
            cv.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
        rr += 1
COVER_END = rr
cv.section(15, "Macros (buttons on the tabs)", 6, 8)
macros = [("Run scenarios", "Cases 1 to 9; NPV, IRR and payback to Roll-Up"), ("New Monte Carlo draw", "Fresh random numbers for the 1,000 live runs"),
          ("Run operating cases", "All 12 operating cases to Operability"), ("Solve breakevens", "Gas price and capital for zero NPV (Goal Seek)"),
          ("Solve hurdle capital", "Capital at which IRR equals the hurdle"), ("Snapshot outputs", "Adds the live results to the log on Roll-Up"),
          ("Next / previous case", "Steps the live case through cases 1 to 9"), ("Expand / collapse", "Opens or closes the grouped detail rows"),
          ("Lock / unlock model", "Protects formulas; blue inputs stay editable"), ("Check model", "Recalculates; jumps to the first failing check"),
          ("Reset toggles", "Case 1, default switches, overrides cleared"), ("Export PDF pack", "Cover, Dashboard, Roll-Up, Sensitivity, Checks"),
          ("Run sweep", "Any driver over a range, one full redesign per point"), ("Export DXF", "The live equipment drawing as an AutoCAD file"),
          ("Next exchanger", "Steps GA_Live through the exchangers of S2"), ("Drawing buttons", "Next, previous, zoom and PDF of a CAD sheet"),
          ("Switch pipe sizes", "As drawn, or resized for the live case"), ("Switch loop values", "Pump, oil and metal: design values or the layout"),
          ("Export line list", "Piping as a .csv file")]
for i, (m_, txt) in enumerate(macros):
    rr = 16 + i
    cv.put(rr, 6, m_, "label", bold=True)
    cv.put(rr, 8, txt, "note")
    for cc in (6, 7, 8):
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
cv.section(17 + len(macros), "Go to", 6, 8)
COVER_BTN_ROW = 18 + len(macros)
cv.section(COVER_END + 1, "Notes", 3, 8)
notes = ["Capital is an AACE Class 5 estimate (−30 %/+50 %): use it to rank options, not to sanction spend.",
         "Every number is a blue input (Toggles, Inputs, Matches) or a formula. Pick a case on Toggles and the whole design follows: streams, pinch, exchangers, loop, capital and economics.",
         "Macros: choose Enable Content (Windows) or Enable Macros (Mac). If Windows blocks a downloaded copy: right-click the file, Properties, tick Unblock.",
         "Figures are screening estimates for a representative plant, not a specific facility."]
for i, t in enumerate(notes):
    rr = COVER_END + 2 + i
    c = cv.put(rr, 3, t, "note")
    cv.ws.merge_cells(start_row=rr, start_column=3, end_row=rr, end_column=8)
    cv.ws.row_dimensions[rr].height = 14
cv.ws.sheet_view.zoomScale = 100
cv.print_setup(f"A1:I{COVER_END + 6}", landscape=True, titles=False)
cv.ws.page_setup.fitToHeight = 1

# print areas and sheet order
for n in ORDER:
    if n not in ("Dashboard", "Cover"):
        S[n].print_setup()
mc.print_setup("L1:P46")
tp.print_setup(f"A1:{CL(tp.ws.max_column)}{T0 + 40}")
S["HX_Trials"].print_setup("A1:AB60")
for n_, k_ in (("HX_S1", "S1"), ("HX_S2", "S2")):
    S[n_].ws.page_setup.fitToHeight = 2
for o_ in ("S1", "S2", "S4"):
    S["CF_" + o_].ws.page_setup.fitToHeight = 1
ru.print_setup(f"A1:P{lg0 - 2}")   # the output log is left off the printout
ru.ws.page_setup.fitToHeight = 1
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
nm_.title("Nomenclature", "Equipment tags, stream IDs, options and terms used in the app and in this model.", 7)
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
nm_.section(r_, "Process streams (H = must be cooled, C = must be heated)", 2, 7)
nm_.heads(r_ + 1, 2, ["ID", "Stream", "Supply → target, °C", "", "Duty, kW", "Type"])
for i, sid in enumerate(STREAMS):
    rr = r_ + 2 + i
    sr = SR0 + i
    nm_.put(rr, 2, sid, "label", bold=True)
    nm_.put(rr, 3, f"='Streams'!U{sr}", "link")
    nm_.put(rr, 4, f"=TEXT('Streams'!D{sr},\"0\")&\" → \"&TEXT('Streams'!E{sr},\"0\")", "link")
    nm_.put(rr, 6, f"='Streams'!K{sr}", "link", "n0")
    nm_.put(rr, 7, f"='Streams'!C{sr}", "link")
    for cc in range(2, 8):
        nm_.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
r_ = r_ + 2 + len(STREAMS) + 1
nom_block("Options", NOM["options"], ("Code", "Name", "What it does"))
nom_block("Process and design terms", NOM["terms"], ("Term", "Name", "Meaning"))
nom_block("Economic terms", NOM["money"], ("Term", "Name", "Meaning"))
nm_.put(r_, 2, "Tags count down the list on Matches, so E-01 in S1 and E-01 in S2 can be different exchangers. Network lists each one.", "note")
NOM_LAST = r_
nm_.print_setup(f"A1:H{NOM_LAST}", landscape=False)

# hide everything outside each model area
EXTENT = {"Dashboard": (102, 26), "Cover": (COVER_END + 6, 9)}
for n in ORDER:
    S[n].finish(*EXTENT.get(n, (None, None)))
# code names for VBA
for i, n in enumerate(ORDER):
    S[n].ws.sheet_properties.codeName = "sh" + n.replace("-", "").replace("_", "")
wb.properties.creator = wb.properties.lastModifiedBy = "Trevor van den Heuvel"
wb.properties.title = "Heat Recovery Retrofit: Sour-Gas Plant"
wb.properties.subject = "CHE 482 Individual Project, University of Waterloo"
wb.save(OUT)
AMAP["sheets"] = ORDER
AMAP["names"] = NAMES
AMAP["scn"] = {"row": SCN0, "cases": CASES}
AMAP["op"] = {"matrixRow": OPMX}
AMAP["swform"] = SWFORM
AMAP["coverBtnRow"] = COVER_BTN_ROW
AMAP["tripDefault"] = K["TRIP_MODES"]["pilot"]["label"]
json.dump(AMAP, open(MAPOUT, "w"), indent=1)
print("built", OUT)
