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
SEC = {s["key"]: s for s in D["sections"]}
STREAMS = ["H1", "H2", "H3", "H4", "H5", "H6", "C1", "C2", "C3", "C4", "C5"]
YEARS = 30                     # operating years on the timeline
TOL = 1e-6

wb = Workbook()
wb.remove(wb.active)
try:
    wb._named_styles['Normal'].font = Font(name='Arial', size=9)
except Exception:
    pass
ORDER = ["Cover", "Dashboard", "Roll-Up", "Toggles", "Inputs", "AppData", "Streams", "Targets", "Network", "HotOil", "Capex",
         "CF_S1", "CF_S2", "CF_S4", "Sensitivity", "Operability", "Trip", "Exergy", "MC", "Checks", "Nomenclature"]
DESC = {
    "Cover": "Model status, contents, formatting key and macros",
    "Dashboard": "Key results and charts for the live case",
    "Roll-Up": "Options side by side, decision matrix, scenario and breakeven outputs",
    "Toggles": "Live case, scenario table, switches, operating case and Monte Carlo settings",
    "Inputs": "Engineering and economic assumptions with sources",
    "AppData": "Case imported from the app; change it in the app and export again",
    "Streams": "Stream table rebuilt from the plant basis, checked against the app",
    "Targets": "Problem table algorithm: fired-heat and cooling targets and the pinch",
    "Network": "Exchanger networks S1 and S2: fouled design area, existing-area credit and installed cost",
    "HotOil": "Hot-oil loop design: WHRU, reboiler, heat-flux limit, pump, loop cost and finned coil",
    "Capex": "Capital build-up by option",
    "CF_S1": "Annual after-tax cash flow, S1 process heat recovery",
    "CF_S2": "Annual after-tax cash flow, S2 exhaust heat and hot-oil loop",
    "CF_S4": "Annual after-tax cash flow, S4 amine steam-ratio trim",
    "Sensitivity": "NPV grids, tornado and breakevens (closed form, live)",
    "Operability": "Off-design rating, bypass sizing, control structure, tube rupture, fouling",
    "Trip": "Turbine trip: hot-oil loop ride-through and backup reboiler response, 1-second steps",
    "Exergy": "Second-law analysis: exergy lost by place and option, efficiency ψ",
    "MC": "Monte Carlo NPV (app runs; the macro reruns it in Excel)",
    "Checks": "Reconciliation to the app and integrity checks",
    "Nomenclature": "What every tag, stream ID, option and term means",
}
TABC = {"Cover": NAVY, "Dashboard": NAVY, "Roll-Up": NAVY, "Toggles": "8497B0", "Inputs": "8497B0", "AppData": "8497B0",
        "Checks": "595959", "MC": "BFBFBF", "Nomenclature": NAVY}
S = {}
for n in ORDER:
    S[n] = Sheet(wb, n, tab=TABC.get(n, "A6A6A6"))
NAMES = {}


def name(nm, sheet, r, c):
    NAMES[nm] = f"'{sheet}'!${CL(c)}${r}"
    wb.defined_names[nm] = DefinedName(nm, attr_text=NAMES[nm])
    return nm


def link(ref):
    return "=" + ref


# ====================================================================================== AppData
ap = S["AppData"]
ap.ws.column_dimensions["B"].width = 30
for c, w in zip("CDEFGHIJKLMNOP", [14, 12, 14, 12, 12, 12, 12, 12, 12, 12, 14, 12, 12, 12]):
    ap.ws.column_dimensions[c].width = w
ap.title("App data import", "Values exported by the Heat Recovery app. Change the case in the app and export again; every other tab recalculates from here.", 16, units="Units as listed")
AMAP = {"sections": {}}
r = 6
APOS = {}
for sec in D["sections"]:
    ap.section(r, sec["title"], 2, 16)
    if sec["kind"] == "kv":
        ap.heads(r + 1, 2, ["Item", "Value", "Unit", "Key"])
        for i, row in enumerate(sec["rows"]):
            rr = r + 2 + i
            ap.put(rr, 2, row[0], "label")
            v = row[1]
            fmt = "n4" if isinstance(v, (int, float)) and not isinstance(v, bool) else None
            if row[2] in ("$", "$/yr"):
                fmt = "usd"
            elif row[2] in ("%",):
                fmt = "n2"
            ap.put(rr, 3, v if v != "" else None, "app", fmt)
            if v == "" or v is None:
                ap.ws.cell(row=rr, column=3).value = ""
            ap.put(rr, 4, row[2], "note")
            ap.put(rr, 5, row[3], "note")
            APOS[(sec["key"], row[3])] = (rr, 3)
        AMAP["sections"][sec["key"]] = {"row": r + 2, "col": 2}
        r = r + 2 + len(sec["rows"]) + 1
    else:
        ap.heads(r + 1, 2, sec["cols"], height=24)
        for i, row in enumerate(sec["rows"]):
            for j, v in enumerate(row):
                cell = ap.put(r + 2 + i, 2 + j, v if v != "" else "", "app", "n4" if isinstance(v, (int, float)) and not isinstance(v, bool) else None)
        AMAP["sections"][sec["key"]] = {"row": r + 2, "col": 2, "n": len(sec["rows"]), "w": len(sec["cols"])}
        r = r + 2 + len(sec["rows"]) + 1
ap.ws.freeze_panes = "C6"


def A(key, sec="case"):
    rr, cc = APOS[(sec, key)]
    return f"'AppData'!${CL(cc)}${rr}"


def R(key):
    return A(key, "results")


def AT(sec, i, j):
    s = AMAP["sections"][sec]
    return f"'AppData'!${CL(s['col'] + j)}${s['row'] + i}"


def ATcol(sec, j):
    s = AMAP["sections"][sec]
    return f"'AppData'!${CL(s['col'] + j)}${s['row']}:${CL(s['col'] + j)}${s['row'] + s['n'] - 1}"


# ====================================================================================== Inputs
inp = S["Inputs"]
for c, w in zip("BCDEF", [44, 13, 12, 84, 10]):
    inp.ws.column_dimensions[c].width = w
inp.title("Inputs and assumptions", "Blue on yellow cells are assumptions you may change. Every one has a source or is marked as a model assumption.", 6, units="Units as listed", badge_col=6)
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
block("Hot-oil loop and operability", [
    ("fluxMax", "Amine reboiler heat-flux limit", OPS["heatFluxMax"], "kW/m²", "8,000 Btu/h·ft², the conservative limit most authorities recommend (Bryan Research & Engineering; Lieberman)", "n1"),
    ("skinMax", "Amine-side wall temperature limit", OPS["amineSkinMax"], "°C", "300 °F, conservative end of the 300 to 325 °F range for MDEA", "n0"),
    ("oilCp", "Hot-oil heat capacity", OPS["oilCp"], "kJ/kg·K", "Synthetic heat-transfer fluid near 150 °C (supplier data sheets)", "n2"),
    ("oilRho", "Hot-oil density", OPS["oilRho"], "kg/m³", "Supplier data sheets", "n0"),
    ("oilH", "Hot-oil film coefficient", OPS["oilH"], "kW/m²·K", "Turbulent organic liquid in tubes", "n2"),
    ("filmMax", "Hot-oil film temperature limit", OPS["oilFilmMax"], "°C", "Check against the chosen fluid's data sheet", "n0"),
    ("loopDp", "Loop pressure drop", OPS["loopDp"], "kPa", "Model assumption", "n0"),
    ("pumpEff", "Pump efficiency", OPS["pumpEff"], "fraction", "Model assumption", "pct"),
    ("allowance", "Loop allowance (piping, expansion tank, oil, controls)", OPS["loopAllowance"], "of equipment", "Model assumption", "pct"),
    ("inventory", "Oil inventory", OPS["oilInventory"], "m³", "Model assumption", "n0"),
    ("metal", "Heat capacity multiplier for metal", OPS["metalFactor"], "x", "Model assumption", "x"),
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
inp.section(row, "Stream service and design pressure (tube-rupture screen)", 2, 5)
inp.heads(row + 1, 2, ["Stream", "Design pressure", "Unit", "Service"])
row += 2
PR_R0 = row
SERV = K["SERVICE"]
for s in STREAMS + ["OIL"]:
    inp.put(row, 2, s if s != "OIL" else "OIL (hot-oil loop)", "label")
    inp.put(row, 3, PRESS[s], "input", "n0")
    inp.put(row, 4, "kPag", "note")
    inp.put(row, 5, K["SERVICE_NAME"][SERV[s]] + "; screening value, confirm against the P&IDs", "note")
    I["p_" + s] = inp.ref(row, 3)
    I["serv_" + s] = SERV[s]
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
for c, w in zip("BCDEFGHIJKLM", [38, 11, 13, 13, 13, 13, 13, 13, 13, 3, 13, 40]):
    tg.ws.column_dimensions[c].width = w
tg.title("Toggles and scenarios", "Pick the live case and switches here. Every output in the model follows these cells.", 15, units="Drivers in the units shown", badge_col=12)
tg.section(5, "Live case", 2, 13)
tg.put(6, 2, "Live case", "label", bold=True)
CASES = ["1 App case (as exported)", "2 Kick-off basis", "3 Low gas price", "4 High gas price", "5 No carbon credit", "6 Capital +50 %", "7 Combined downside"]
tg.put(6, 4, CASES[0], "input", bold=True)
tg.ws.merge_cells("D6:F6")
name("Live_Case_Name", "Toggles", 6, 4)
tg.put(7, 2, "Case number", "label")
tg.put(7, 4, "=MATCH(Live_Case_Name,$D$10:$J$10,0)", "calc", "int", align="left")
name("Live_Case", "Toggles", 7, 4)
name("Case_First", "Toggles", 10, 4)
tg.put(6, 13, "Choose from the list. Case 1 reproduces the app exactly (see Checks).", "note")
tg.section(9, "Scenario table", 2, 13, note="Live column = selected case, then overrides")
tg.heads(10, 2, ["Driver", "Unit"] + CASES + ["", "Live"], height=36)
tg.dv_list(["D6"], "=$D$10:$J$10", "Select the case to run")
DRV = [
    ("gas", "Gas price, AECO", "$/GJ", [link(A("gasPrice")), 2.73, 1.50, 4.50, link(A("gasPrice")), link(A("gasPrice")), 1.80], "usd2"),
    ("esc", "Gas price escalation", "%/yr", [0, 0, 0, 0.02, 0, 0, 0], "pct"),
    ("carbon", "Carbon value realised, share of TIER", "%", ["=" + A("carbonPct") + "/100", 1.0, "=" + A("carbonPct") + "/100", "=" + A("carbonPct") + "/100", 0, "=" + A("carbonPct") + "/100", 0.5], "pct0"),
    ("capex", "Capital estimate factor", "x", [link(A("capexFactor")), 1.0, link(A("capexFactor")), link(A("capexFactor")), link(A("capexFactor")), 1.5, 1.3], "x"),
    ("util", "Utilisation", "%", ["=" + A("utilPct") + "/100", 0.9, "=" + A("utilPct") + "/100", "=" + A("utilPct") + "/100", "=" + A("utilPct") + "/100", "=" + A("utilPct") + "/100", 0.8], "pct0"),
    ("disc", "Discount rate", "%", ["=" + A("discountPct") + "/100", 0.10, "=" + A("discountPct") + "/100", "=" + A("discountPct") + "/100", "=" + A("discountPct") + "/100", "=" + A("discountPct") + "/100", 0.12], "pct"),
    ("life", "Project life", "yr", [link(A("life")), 20, link(A("life")), link(A("life")), link(A("life")), link(A("life")), 15], "n0"),
    ("power", "Electricity price", "$/MWh", ["=" + I["power"]] * 6 + [100], "usd"),
]
TOGR = {}
for i, (k_, lab, unit, vals, fmt) in enumerate(DRV):
    rr = 11 + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 3, unit, "note")
    for j, v in enumerate(vals):
        role = "link" if isinstance(v, str) and v.startswith("=") else "input"
        tg.put(rr, 4 + j, v, role, fmt)
    TOGR[k_] = rr
# overrides
tg.section(20, "Overrides (left blank in normal use; macros write here)", 2, 13)
OVR = [("Ovr_Gas", "Gas price override", "$/GJ", None, "usd2", "Used by the breakeven macro"),
       ("Ovr_Capex", "Capital factor override", "x", None, "x", "Used by the breakeven macro"),
       ("MC_Gas", "Monte Carlo gas multiplier", "x", 1, "x", "1.00 in normal use"),
       ("MC_Carbon", "Monte Carlo carbon multiplier", "x", 1, "x", "1.00 in normal use"),
       ("MC_Capex", "Monte Carlo capital multiplier", "x", 1, "x", "1.00 in normal use"),
       ("MC_Util", "Monte Carlo utilisation override", "%", None, "pct0", "Blank in normal use")]
for i, (nm, lab, unit, v, fmt, note) in enumerate(OVR):
    rr = 21 + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 3, unit, "note")
    tg.put(rr, 4, v, "input", fmt)
    tg.put(rr, 5, note, "note")
    name(nm, "Toggles", rr, 4)
# live column
LIVE = {}
for k_, lab, unit, vals, fmt in DRV:
    rr = TOGR[k_]
    base = f"INDEX($D${rr}:$J${rr},Live_Case)"
    f_ = {"gas": f"=IF(ISNUMBER(Ovr_Gas),Ovr_Gas,{base})*MC_Gas",
          "carbon": f"={base}*MC_Carbon*Sw_Carbon",
          "capex": f"=IF(ISNUMBER(Ovr_Capex),Ovr_Capex,{base})*MC_Capex",
          "util": f"=MAX(0.05,MIN(1,IF(ISNUMBER(MC_Util),MC_Util,{base})))",
          "life": f"=MAX(5,MIN({YEARS},ROUND({base},0)))"}.get(k_, "=" + base)
    tg.put(rr, 12, f_, "calc", fmt, bold=True)
    name("Live_" + k_.capitalize(), "Toggles", rr, 12)
    tg.ws.cell(row=rr, column=12).fill = fill("D6DCE4")
# switches
tg.section(28, "Switches", 2, 13)
SWFORM = {}
SW = [("Sw_Carbon", "Carbon credits counted", "On", "Turns the carbon saving on or off in every cash flow"),
      ("Sw_Tax", "Income tax applied", "On", "Off shows pre-tax economics"),
      ("Sw_Fouling", "Fouling allowance in exchanger sizing", "=IF(" + A("fouling") + "=1,\"On\",\"Off\")", "Follows the app unless you overwrite it"),
      ("Sw_Pump", "Hot-oil pump power charged to S2", "On", "Pump electricity offsets the fan-power saving"),
      ("Sw_MidYear", "Mid-year discounting", "Off", "The app discounts at year end; On shifts cash flows half a year earlier")]
for i, (nm, lab, v, note) in enumerate(SW):
    rr = 29 + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 4, v, "input" if not str(v).startswith("=") else "link", align="center")
    tg.put(rr, 5, f'=IF(D{rr}="On",1,0)', "calc", "flag", align="center")
    tg.put(rr, 6, note, "note")
    name(nm, "Toggles", rr, 5)
    name(nm.replace("Sw_", "SwIn_"), "Toggles", rr, 4)
    SWFORM[nm] = v
    tg.dv_list([f"D{rr}"], "On,Off")
tg.section(35, "Selections", 2, 13)
SELS = [("Sel_Option", "Option shown on Sensitivity and run by Monte Carlo", "=" + A("selected") if False else "S2", "S1,S2,S4"),
        ("Sel_OpOption", "Option rated on Operability", "S2", "S1,S2"),
        ("Op_Throughput", "Operating case: throughput", 1.0, "1,0.75,0.5"),
        ("Op_Season", "Operating case: season", "Winter", "Winter,Summer"),
        ("Op_Condition", "Operating case: exchanger condition", "Fouled", "Clean,Fouled"),
        ("Trip_Mode", "Turbine trip: backup reboiler standby mode", K["TRIP_MODES"]["pilot"]["label"], ",".join(m_["label"] for m_ in K["TRIP_MODES"].values()))]
for i, (nm, lab, v, opts) in enumerate(SELS):
    rr = 36 + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 4, v, "input", "pct0" if nm == "Op_Throughput" else None, align="center")
    name(nm, "Toggles", rr, 4)
    tg.dv_list([f"D{rr}"], opts)
tg.put(42, 2, "Volume units for per-unit metrics", "label")
tg.put(42, 4, "=IF(" + A("units") + "=1,\"BOE\",\"Mscf\")", "link", None, align="center")
name("Sel_Units", "Toggles", 42, 4)
tg.dv_list(["D42"], "Mscf,BOE")
tg.put(42, 6, "Follows the app; pick BOE to show Roll-Up unit economics per barrel of oil equivalent (6:1)", "note")
tg.put(36, 6, "S1 and S2 can be rated; S4 adds no exchangers", "note")
tg.put(41, 6, "Pilot lit is the recommended standby (see Trip)", "note")
tg.section(43, "Monte Carlo settings", 2, 13)
tg.heads(44, 2, ["Variable", "Unit", "Low", "Most likely", "High", "Basis"])
MCV = [("gas", "Gas price multiplier", "x", 0.6, 1.0, 1.6, "Range around the AER ST98 forecast; assumption"),
       ("carbon", "Carbon value multiplier", "x", 0.2, 0.8, 1.0, "TIER credits have traded well below the headline price"),
       ("capex", "Capital multiplier", "x", 0.7, 1.0, 1.5, "AACE Class 5, −30 %/+50 %"),
       ("util", "Utilisation", "%", "=MAX(0.4,Live_Util-0.15)", "=Live_Util", "=MIN(1,Live_Util+0.05)", "Throughput decline or outages; assumption")]
for i, (k_, lab, unit, lo, ml, hi, basis) in enumerate(MCV):
    rr = 45 + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 3, unit, "note")
    fmt = "pct0" if k_ == "util" else "x"
    for j, v in enumerate([lo, ml, hi]):
        tg.put(rr, 4 + j, v, "calc" if str(v).startswith("=") else "input", fmt)
        name(f"MC_{k_}_{['lo','ml','hi'][j]}", "Toggles", rr, 4 + j)
    tg.put(rr, 7, basis, "note")
tg.put(49, 2, "Runs", "label")
tg.put(49, 4, 1000, "input", "n0")
name("MC_Runs", "Toggles", 49, 4)
tg.put(50, 2, "Random seed (0 = new each run)", "label")
tg.put(50, 4, 482, "input", "n0")
name("MC_Seed", "Toggles", 50, 4)
tg.ws.column_dimensions["N"].width = 3
tg.ws.column_dimensions["O"].width = 24
tg.section(5, "Macros", 15, 15)
tg.section(52, "Commercial, tax and hurdle settings", 2, 13)
COMM = [("Sw_CarbonPath", "Carbon price path", "Legislated", "Legislated,Frozen,Accelerated", '=MATCH(D{r},{{"Legislated","Frozen","Accelerated"}},0)', "int",
         "Frozen holds the first-year TIER price; Accelerated lifts the schedule by the uplift on Inputs"),
        ("Live_Delay", "Commercial operation delay", 0, "0,1,2", "=D{r}", "int", "Years between capital spend and first operation; savings start later, capital does not move"),
        ("Sw_Dep", "Tax depreciation", "Straight line", "Straight line,CCA Class 43.1", '=IF(D{r}="Straight line",1,2)', "int",
         "CCA: 30 % declining balance with the half-year rule; the app uses straight line"),
        ("Hurdle", "IRR hurdle rate", 0.12, None, "=D{r}", "pct", "Flags on Roll-Up and the option tabs; Solve hurdle capital uses it")]
for i, (nm, lab, v, opts, f_, fmt, note) in enumerate(COMM):
    rr = 53 + i
    tg.put(rr, 2, lab, "label")
    tg.put(rr, 4, v, "input", "pct" if nm == "Hurdle" else None, align="center")
    tg.put(rr, 5, f_.format(r=rr), "calc", fmt, align="center")
    tg.put(rr, 6, note, "note")
    name(nm, "Toggles", rr, 5)
    name(nm.replace("Sw_", "SwIn_").replace("Live_", "In_").replace("Hurdle", "In_Hurdle"), "Toggles", rr, 4)
    if opts:
        tg.dv_list([f"D{rr}"], opts)
tg.put(57, 2, "Model lock", "label")
tg.put(57, 4, "Unlocked", "calc", align="center", bold=True)
tg.put(57, 6, "Written by the Lock model and Unlock model macros. Locked: only blue input cells can be edited; no password.", "note")
name("Model_Lock", "Toggles", 57, 4)
tg.put(59, 2, "Buttons in column O run the macros. Results land on Roll-Up, MC and Operability; every macro restores the live case it found.", "note")
tg.ws.freeze_panes = "C5"

# ====================================================================================== Streams
st = S["Streams"]
for c, w in zip("BCDEFGHIJKLMNOPQRSTU", [30, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12]):
    st.ws.column_dimensions[c].width = w
st.title("Stream table", "Rebuilt from the plant basis on Inputs and the case on AppData; compared with the app stream by stream.", 21, units="kW, kW/K, °C")
st.section(5, "Plant quantities", 2, 7)
st.heads(6, 2, ["Quantity", "Unit", "Excel", "App", "Difference"])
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
    if appk:
        st.put(rr, 5, "=" + A(appk, "derived"), "link", "n3")
        st.put(rr, 6, f"=D{rr}-E{rr}", "calc", "n5")
    Q[k_] = st.ref(rr, 4)
SR0 = 28
st.section(SR0 - 2, "Streams", 2, 21, note="Shifted temperatures use ΔTmin/2 plus any extra approach")
st.heads(SR0 - 1, 2, ["ID", "Type", "Supply, °C", "Target, °C", "CP, kW/K", "h, kW/m²K", "Extra ΔT, °C", "Exhaust", "Present", "Duty, kW",
                      "Shift, °C", "Shifted hi, °C", "Shifted lo, °C", "In process table", "In full table", "App CP, kW/K", "CP difference", "R_f, m²K/kW", "Design, kPag", "Name"], height=36)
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
    st.put(rr, 17, "=" + AT("streams", i, 5), "link", "n3")
    st.put(rr, 18, f"=F{rr}-Q{rr}", "calc", "n5")
    st.put(rr, 19, "=" + I["foul_" + SERV[s]], "link", "n3")
    st.put(rr, 20, "=" + I["p_" + s], "link", "n0")
    st.put(rr, 21, "=" + AT("streams", i, 1), "link")
SR1 = SR0 + len(STREAMS) - 1
SC = {k_: st.rng(SR0, c, SR1, c) for k_, c in [("id", 2), ("type", 3), ("ts", 4), ("tt", 5), ("cp", 6), ("h", 7), ("soft", 9), ("present", 10), ("duty", 11),
                                                 ("hi", 13), ("lo", 14), ("inP", 15), ("inF", 16), ("rf", 19), ("p", 20)]}


def srow(s):
    return SR0 + STREAMS.index(s)


st.put(SR1 + 2, 2, "Largest CP difference against the app", "label", bold=True)
st.put(SR1 + 2, 6, f"=MAX(ABS(MAX(R{SR0}:R{SR1})),ABS(MIN(R{SR0}:R{SR1})))", "calc", "n5", bold=True)
CHK_STREAM = st.ref(SR1 + 2, 6)
st.put(SR1 + 3, 2, "Total hot duty, kW", "label")
st.put(SR1 + 3, 6, f'=SUMIFS(K{SR0}:K{SR1},C{SR0}:C{SR1},"hot",J{SR0}:J{SR1},1)', "calc", "n0")
st.put(SR1 + 4, 2, "Total cold duty, kW", "label")
st.put(SR1 + 4, 6, f'=SUMIFS(K{SR0}:K{SR1},C{SR0}:C{SR1},"cold",J{SR0}:J{SR1},1)', "calc", "n0")
COLD_TOTAL = st.ref(SR1 + 4, 6)
st.ws.freeze_panes = "C7"

# ====================================================================================== Targets
tt = S["Targets"]
for c, w in zip("BCDEFGHIJKLMNOPQRSTU", [10, 11, 11, 11, 11, 11, 13, 13, 10, 3, 10, 11, 11, 11, 11, 11, 13, 13, 10, 10]):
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
    tt.put(S_ + 8, c0, "App Q_H,min (kW)", "label")
    tt.put(S_ + 8, c0 + 3, "=" + R(f"{appq}.qhMin"), "link", "n0")
    tt.put(S_ + 9, c0, "App Q_C,min (kW)", "label")
    tt.put(S_ + 9, c0 + 3, "=" + R(f"{appq}.qcMin"), "link", "n0")
    TG[appq] = {"qh": tt.ref(S_ + 1, c0 + 3), "qc": tt.ref(S_ + 2, c0 + 3), "pinchHot": tt.ref(S_ + 6, c0 + 3), "pinchCold": tt.ref(S_ + 7, c0 + 3),
                "appqh": tt.ref(S_ + 8, c0 + 3), "appqc": tt.ref(S_ + 9, c0 + 3), "intervals": (R0, R1, c0)}
tt.ws.freeze_panes = "B8"

# ====================================================================================== Network
nw = S["Network"]
NCOLS = ["ID", "Type", "Hot", "Cold", "Duty, kW", "Hot in", "Hot out", "Cold in", "Cold out", "Area clean (app), m²", "U (app)", "Status (app)", "Loop",
         "h hot", "h cold", "U clean", "U − app", "R_f hot", "R_f cold", "U design", "ΔT hot end", "ΔT cold end", "Approach needed", "Approach met",
         "LMTD, °C", "Shells in series (app)", "R", "P", "P per shell", "F", "F ≥ min", "Area required, m²", "Area required (app)", "Shells (app)",
         "Shell ID, in (app)", "Tubes per shell (app)", "Area installed, m²", "Installed ≥ required", "Pair", "Existing area, m²", "Credit used, m²",
         "Status (Excel)", "Costed area, m²", "Costed shells", "HP side, kPag", "LP side, kPag", "F_P", "F_BM", "Area per shell, m²", "Installed cost, $",
         "Cost (app), $", "New unit", "Status matches", "Cost matches"]
NW = [8, 9, 6, 6, 10, 8, 8, 8, 8, 11, 8, 15, 6, 7, 7, 8, 8, 8, 8, 8, 8, 8, 9, 8, 8, 9, 7, 7, 8, 7, 7, 10, 10, 8, 9, 9, 10, 9, 8, 10, 10, 15, 10, 8, 9, 9, 7, 7, 10, 12, 12, 7, 8, 8]
for i, w in enumerate(NW):
    nw.ws.column_dimensions[CL(2 + i)].width = w
nw.title("Exchanger networks", "Units as synthesised by the app. Excel rebuilds each one: approach at both ends, F correction, required area, standard shells, pressure factor and Turton cost.", 1 + len(NCOLS), units="kW, °C, m², CAD $")
NET = {}
NBLK = 24
NC = {h: CL(2 + i) for i, h in enumerate(NCOLS)}
ATUBE = f"PI()*{I['tubeOd']}*{I['tubeL']}"
for b, opt in enumerate(["S1", "S2"]):
    r0 = 6 + b * (NBLK + 22)
    nw.section(r0 - 1, f"{opt}: {'process heat recovery' if opt == 'S1' else 'exhaust heat with hot-oil loop, plus compressor heat'}", 2, 1 + len(NCOLS))
    nw.heads(r0, 2, NCOLS, height=48)
    d0 = r0 + 1
    for i in range(NBLK):
        rr = d0 + i
        for j in range(13):
            nw.put(rr, 2 + j, "=" + AT("net" + opt, i, j) + ("&\"\"" if j in (0, 1, 2, 3, 11) else ""), "link", ["gen", "gen", "gen", "gen", "n0", "n1", "n1", "n1", "n1", "n1", "n4", "gen", "flag"][j])
        rec = f'$C{rr}="recovery"'
        dz = f'AND($C{rr}="recovery",$N{rr}=0)'
        app = lambda j: AT("net" + opt, i, j)
        X = lambda col: f"{col}{rr}"
        put = lambda h, f_, fmt, role="calc": nw.put(rr, 2 + NCOLS.index(h), f_, role, fmt)
        put("h hot", f'=IF({rec},INDEX({SC["h"]},MATCH($D{rr},{SC["id"]},0)),"")', "n2")
        put("h cold", f'=IF({rec},INDEX({SC["h"]},MATCH($E{rr},{SC["id"]},0)),"")', "n2")
        put("U clean", f'=IF({rec},1/(1/O{rr}+1/P{rr}),"")', "n4")
        put("U − app", f'=IF({rec},Q{rr}-L{rr},"")', "n5")
        put("R_f hot", f'=IF({rec},INDEX({SC["rf"]},MATCH($D{rr},{SC["id"]},0)),"")', "n3")
        put("R_f cold", f'=IF({rec},INDEX({SC["rf"]},MATCH($E{rr},{SC["id"]},0)),"")', "n3")
        put("U design", f'=IF({rec},1/(1/Q{rr}+Sw_Fouling*(S{rr}+T{rr})),"")', "n4")
        put("ΔT hot end", f'=IF({rec},G{rr}-J{rr},"")', "n1")
        put("ΔT cold end", f'=IF({rec},H{rr}-I{rr},"")', "n1")
        put("Approach needed", f'=IF({rec},' + A("dTmin") + f'+IF(INDEX({SC["soft"]},MATCH($D{rr},{SC["id"]},0))=1,{I["whruDt"]},0),"")', "n1")
        c = NC
        put("Approach met", f'=IF({rec},IF(MIN({c["ΔT hot end"]}{rr},{c["ΔT cold end"]}{rr})>={c["Approach needed"]}{rr}-0.05,1,0),"")', "flag")
        V_, W_ = f'{c["ΔT hot end"]}{rr}', f'{c["ΔT cold end"]}{rr}'
        put("LMTD, °C", f'=IF({rec},IFERROR(IF(ABS({V_}-{W_})<0.000001,{V_},({V_}-{W_})/LN({V_}/{W_})),""),"")', "n2")
        put("Shells in series (app)", f'=IF({dz},{app(16)},"")', "int", "link")
        put("R", f'=IF(AND({dz},{app(15)}=0),IFERROR((G{rr}-H{rr})/(J{rr}-I{rr}),""),"")', "n4")
        put("P", f'=IF(AND({dz},{app(15)}=0),IFERROR((J{rr}-I{rr})/(G{rr}-I{rr}),""),"")', "n4")
        R_, P_, n_ = f'{c["R"]}{rr}', f'{c["P"]}{rr}', f'{c["Shells in series (app)"]}{rr}'
        put("P per shell", f'=IF(ISNUMBER({P_}),IFERROR(IF(ABS({R_}-1)<0.000001,{P_}/({n_}-({n_}-1)*{P_}),((((1-{P_}*{R_})/(1-{P_}))^(1/{n_}))-1)/((((1-{P_}*{R_})/(1-{P_}))^(1/{n_}))-{R_})),""),"")', "n4")
        p1 = f'{c["P per shell"]}{rr}'
        fR1 = f'({p1}*SQRT(2)/(1-{p1}))/LN((2-{p1}*(2-SQRT(2)))/(2-{p1}*(2+SQRT(2))))'
        fRn = f'SQRT({R_}^2+1)*LN((1-{p1})/(1-{R_}*{p1}))/(({R_}-1)*LN((2-{p1}*({R_}+1-SQRT({R_}^2+1)))/(2-{p1}*({R_}+1+SQRT({R_}^2+1)))))'
        put("F", f'=IF({dz},IF(ISNUMBER({p1}),IFERROR(MAX(0,IF(ABS({R_}-1)<0.000001,{fR1},{fRn})),1),1),"")', "n4")
        F_ = f'{c["F"]}{rr}'
        put("F ≥ min", f'=IF({dz},IF(OR({app(15)}=1,{F_}>={I["fMin"]}-0.0005),1,0),"")', "flag")
        put("Area required, m²", f'=IF({dz},F{rr}/(U{rr}*{F_}*{c["LMTD, °C"]}{rr}),"")', "n1")
        put("Area required (app)", f'=IF({dz},{app(21)},"")', "n1", "link")
        put("Shells (app)", f'=IF({dz},{app(17)},"")', "int", "link")
        put("Shell ID, in (app)", f'=IF({dz},{app(18)},"")', "n2", "link")
        put("Tubes per shell (app)", f'=IF({dz},{app(19)},"")', "int", "link")
        put("Area installed, m²", f'=IF({dz},{c["Shells (app)"]}{rr}*{c["Tubes per shell (app)"]}{rr}*{ATUBE},"")', "n1")
        AREQ, AINST = f'{c["Area required, m²"]}{rr}', f'{c["Area installed, m²"]}{rr}'
        put("Installed ≥ required", f'=IF({dz},IF({AINST}>={AREQ}-0.05,1,0),"")', "flag")
        put("Pair", f'=IF({rec},D{rr}&"|"&E{rr},"")', None)
        put("Existing area, m²", f'=IF({dz},SUMIFS({ATcol("base", 4)},{ATcol("base", 0)},D{rr},{ATcol("base", 1)},E{rr}),0)', "n1")
        PR, EX, CR = c["Pair"], c["Existing area, m²"], c["Credit used, m²"]
        put("Credit used, m²", f'=IF(AND({dz},{EX}{rr}>0),MAX(0,MIN({AREQ},{EX}{rr}-SUMIFS({CR}${r0}:{CR}{rr - 1},{PR}${r0}:{PR}{rr - 1},{PR}{rr}))),0)', "n1")
        put("Status (Excel)", f'=IF({rec},IF(N{rr}=1,"New (hot-oil loop)",IF({EX}{rr}>0,IF({AREQ}-{CR}{rr}>MAX(1,0.05*{AREQ}),"Existing, enlarged","Existing"),"New")),"")', None)
        ST = f'{c["Status (Excel)"]}{rr}'
        put("Costed area, m²", f'=IF({ST}="New",{AINST},IF({ST}="Existing, enlarged",{app(14)},0))', "n1")
        put("Costed shells", f'=IF({ST}="New",{c["Shells (app)"]}{rr},IF({ST}="Existing, enlarged",{app(23)},0))', "int")
        pr_ = lambda s_: f"INDEX({SC['p']},MATCH({s_},{SC['id']},0))"
        put("HP side, kPag", f'=IF({dz},MAX({pr_(f"$D{rr}")},{pr_(f"$E{rr}")}),"")', "n0")
        put("LP side, kPag", f'=IF({dz},MIN({pr_(f"$D{rr}")},{pr_(f"$E{rr}")}),"")', "n0")
        hp, lp = f'{c["HP side, kPag"]}{rr}/100', f'{c["LP side, kPag"]}{rr}/100'
        put("F_P", f'=IF({dz},IF({lp}>{I["fpLim"]},10^({I["fpH1"]}+{I["fpH2"]}*LOG10({hp})+{I["fpH3"]}*LOG10({hp})^2),IF({hp}>{I["fpLim"]},10^({I["fpT1"]}+{I["fpT2"]}*LOG10({hp})+{I["fpT3"]}*LOG10({hp})^2),1)),"")', "n4")
        put("F_BM", f'=IF({dz},{I["bmB1"]}+{I["bmB2"]}*{c["F_P"]}{rr},"")', "n3")
        CA, CS = f'{c["Costed area, m²"]}{rr}', f'{c["Costed shells"]}{rr}'
        put("Area per shell, m²", f'=IF(N({CS})>0,MIN({I["aMax"]},MAX({I["aMin"]},{CA}/{CS})),"")', "n1")
        APS = f'{c["Area per shell, m²"]}{rr}'
        put("Installed cost, $", f'=IF(N({CS})>0,10^({I["k1"]}+{I["k2"]}*LOG10({APS})+{I["k3"]}*LOG10({APS})^2)*{c["F_BM"]}{rr}*{I["cepciNow"]}/{I["cepciBase"]}*{I["fx"]}*{CS},0)', "usd")
        put("Cost (app), $", f'=IF({dz},N({app(24)}),0)', "usd", "link")
        put("New unit", f'=IF(N({CS})>0,1,0)', "flag")
        put("Status matches", f'=IF({rec},IF({ST}=M{rr},1,0),"")', "flag")
        put("Cost matches", f'=IF({dz},IF(ABS({c["Installed cost, $"]}{rr}-{c["Cost (app), $"]}{rr})<=MAX(1,0.000001*{c["Cost (app), $"]}{rr}),1,0),"")', "flag")
    d1 = d0 + NBLK - 1
    t0 = d1 + 2
    rngc = lambda h: f"{NC[h]}{d0}:{NC[h]}{d1}"
    rows_ = [("Recovery duty, kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"recovery")', "n0"),
             ("Fired heat (heaters), kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"heater")', "n0"),
             ("Air cooling (coolers), kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"cooler")', "n0"),
             ("Fired heat on C5 (winter only), kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"heater",E{d0}:E{d1},"C5")', "n0"),
             ("Exchanger equipment, installed, $", f"=SUM({rngc('Installed cost, $')})", "usd"),
             ("Exchanger capital incl. installation and contingency, $", f"=F{t0 + 4}*{I['install']}*{I['contingency']}", "usd"),
             ("New or enlarged exchangers (excl. loop)", f"=SUM({rngc('New unit')})", "int"),
             ("Heat balance: recovery + heaters − cold-stream duty, kW", f"=F{t0}+F{t0 + 1}-" + (f"SUMPRODUCT({SC['inP']}*({SC['type']}=\"cold\")*{SC['duty']})" if opt == "S1" else f"SUMPRODUCT({SC['inF']}*({SC['type']}=\"cold\")*{SC['duty']})"), "n3"),
             ("Largest U difference against the app", f"=MAX(ABS(MAX(R{d0}:R{d1})),ABS(MIN(R{d0}:R{d1})))", "n5"),
             ("Status rows that differ from the app", f'=COUNTIF({rngc("Status matches")},0)', "int"),
             ("Recovery into the inlet heater (C5), kW", f'=SUMIFS(F{d0}:F{d1},C{d0}:C{d1},"recovery",E{d0}:E{d1},"C5")', "n0"),
             ("Exchangers below the approach they need", f'=COUNTIF({rngc("Approach met")},0)', "int"),
             ("Exchangers with F below the minimum", f'=COUNTIF({rngc("F ≥ min")},0)', "int"),
             ("Exchangers whose shells are smaller than the required area", f'=COUNTIF({rngc("Installed ≥ required")},0)', "int"),
             ("Cost rows that differ from the app", f'=COUNTIF({rngc("Cost matches")},0)', "int")]
    for i, (lab, f_, fmt) in enumerate(rows_):
        nw.put(t0 + i, 2, lab, "label", bold=i in (4, 5))
        nw.put(t0 + i, 6, f_, "calc", fmt, bold=i in (4, 5))
    NET[opt] = {"d0": d0, "d1": d1, "rec": nw.ref(t0, 6), "heat": nw.ref(t0 + 1, 6), "cool": nw.ref(t0 + 2, 6), "c5heat": nw.ref(t0 + 3, 6),
                "equip": nw.ref(t0 + 4, 6), "capital": nw.ref(t0 + 5, 6), "units": nw.ref(t0 + 6, 6), "balance": nw.ref(t0 + 7, 6), "udiff": nw.ref(t0 + 8, 6), "status": nw.ref(t0 + 9, 6),
                "c5rec": nw.ref(t0 + 10, 6), "approach": nw.ref(t0 + 11, 6), "fmin": nw.ref(t0 + 12, 6), "short": nw.ref(t0 + 13, 6), "cost": nw.ref(t0 + 14, 6)}
nw.ws.freeze_panes = "C7"

# ====================================================================================== HotOil
ho = S["HotOil"]
for c, w in zip("BCDEFGHIJKLMNOP", [42, 12, 12, 12, 12, 12, 12, 3, 30, 12, 12, 12, 12, 12, 12]):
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
    ("tin", "Exhaust in", "°C", f"='Streams'!$D${srow('H6')}", "link", "n1"),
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
ho.put(8, 4, f'=IF(COUNTIF(C{U0}:C{U1},">0")=0,"",CEILING(_xlfn.MAXIFS(D{U0}:D{U1},C{U0}:C{U1},">0")+{HO["dTmin"]}+{I["retMargin"]},5))', "calc", "n1")
ho.put(12, 4, f"=C{U1 + 1}", "calc", "n0")
ho.put(13, 4, f'=IF({HO["ret"]}="",0,MAX(0,{HO["cpx"]}*({HO["tin"]}-({HO["ret"]}+{HO["dTmin"]}+{I["whruDt"]}))))', "calc", "n0")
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
      ("film", "Oil film temperature at the hot end", "°C", f"={HO['supply']}+D{{uw}}*D{{d1}}/{I['oilH']}", "n1"),
      ("mOil", "Oil mass flow", "kg/s", f"=IF({HO['q']}>0,{HO['q']}/({I['oilCp']}*MAX({HO['supply']}-{HO['ret']},0.000001)),0)", "n2"),
      ("m3h", "Oil circulation", "m³/h", f"=D{{m}}/{I['oilRho']}*3600", "n1"),
      ("pumpKw", "Pump power", "kW", f"=D{{m}}/{I['oilRho']}*{I['loopDp']}/{I['pumpEff']}", "n1"),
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
ho.heads(U0 - 1, 17, ["Installed cost, $", "Wall, °C", "Shells (app)", "Shell ID, in (app)", "Tubes per shell (app)", "Area installed, m²", "Installed ≥ required", "F_P", "Cost (app), $"], height=30)
for c_, w_ in zip("QRSTUVWXY", [13, 10, 8, 9, 9, 10, 9, 8, 12]):
    ho.ws.column_dimensions[c_].width = w_
for i in range(len(COLD)):
    rr = U0 + i
    lu = lambda j: f"SUMIFS({ATcol('loopUsers', j)},{ATcol('loopUsers', 1)},B{rr})"
    ho.put(rr, 19, f'=IF(F{rr}>0,{lu(12)},0)', "link", "int")
    ho.put(rr, 20, f'=IF(F{rr}>0,{lu(13)},"")', "link", "n2")
    ho.put(rr, 21, f'=IF(F{rr}>0,{lu(14)},"")', "link", "int")
    ho.put(rr, 22, f'=IF(F{rr}>0,S{rr}*U{rr}*PI()*{I["tubeOd"]}*{I["tubeL"]},0)', "calc", "n1")
    ho.put(rr, 23, f'=IF(F{rr}>0,IF(V{rr}>=N{rr}-0.05,1,0),1)', "calc", "flag")
    pc = f"INDEX({SC['p']},MATCH(B{rr},{SC['id']},0))"
    hp_, lp_ = f"MAX({I['p_OIL']},{pc})/100", f"MIN({I['p_OIL']},{pc})/100"
    ho.put(rr, 24, f'=IF(F{rr}>0,IF({lp_}>{I["fpLim"]},10^({I["fpH1"]}+{I["fpH2"]}*LOG10({hp_})+{I["fpH3"]}*LOG10({hp_})^2),IF({hp_}>{I["fpLim"]},10^({I["fpT1"]}+{I["fpT2"]}*LOG10({hp_})+{I["fpT3"]}*LOG10({hp_})^2),1)),"")', "calc", "n4")
    aps = f"MIN({I['aMax']},MAX({I['aMin']},V{rr}/S{rr}))"
    ho.put(rr, 17, f'=IF(S{rr}>0,S{rr}*10^({I["k1"]}+{I["k2"]}*LOG10({aps})+{I["k3"]}*LOG10({aps})^2)*({I["bmB1"]}+{I["bmB2"]}*X{rr})*{I["cepciNow"]}/{I["cepciBase"]}*{I["fx"]},0)', "calc", "usd")
    ho.put(rr, 18, f'=IF(F{rr}>0,E{rr}+P{rr}/G{rr},"")', "calc", "n1")
    ho.put(rr, 25, f'=IF(F{rr}>0,{lu(16)},0)', "link", "usd")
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

# ====================================================================================== Capex
cx = S["Capex"]
for c, w in zip("BCDEFGH", [52, 10, 16, 16, 16, 16, 40]):
    cx.ws.column_dimensions[c].width = w
cx.title("Capital build-up", "Exchangers from Network, the hot-oil loop from HotOil, the S4 controls package; then the live capital factor.", 8, units="CAD $", badge_col=7)
cx.section(5, "Capital by option ($)", 2, 8)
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
    ("app", "Capital in the app", "=" + R("S1.capex"), "=" + R("S2.capex"), "=" + R("S4.capex"), "AppData"),
    ("units", "New units", f"={NET['S1']['units']}", f"={NET['S2']['units']}+IF('HotOil'!{HO['q']}>0,1+COUNTIF('HotOil'!$F${U0}:$F${U1},\">0\"),0)", "0", "Loop: WHRU plus one exchanger per process stream"),
]
for i, (k_, lab, a, b, c, note) in enumerate(cap_rows):
    rr = 8 + i
    cx.put(rr, 2, lab, "label", bold=k_ in ("capex",))
    cx.put(rr, 3, "count" if k_ == "units" else ("x" if k_ == "factor" else "$"), "note")
    fmt = "int" if k_ == "units" else ("x" if k_ == "factor" else "usd")
    for j, v in enumerate([a, b, c]):
        cx.put(rr, 4 + j, v if str(v).startswith("=") else "=" + v, "link" if ("Network" in str(v) or "HotOil" in str(v) or "AppData" in str(v) or "Live" in str(v)) else "calc", fmt, bold=k_ == "capex")
    cx.put(rr, 7, note, "note")
    CXR[k_] = rr
# fix the 'pre' row explicitly
cx.put(CXR["pre"], 4, f"=D{CXR['hxcap']}+D{CXR['loop']}+D{CXR['s4']}", "calc", "usd")
cx.put(CXR["pre"], 5, f"=E{CXR['hxcap']}+E{CXR['loop']}+E{CXR['s4']}", "calc", "usd")
cx.put(CXR["pre"], 6, f"=F{CXR['hxcap']}+F{CXR['loop']}+F{CXR['s4']}", "calc", "usd")
for j in range(3):
    c_ = CL(4 + j)
    cx.put(CXR["capex"], 4 + j, f"={c_}{CXR['pre']}*{c_}{CXR['factor']}", "calc", "usd", bold=True)
cx.total_line(CXR["capex"], 2, 6)
CAPEX = {"S1": cx.ref(CXR["capex"], 4), "S2": cx.ref(CXR["capex"], 5), "S4": cx.ref(CXR["capex"], 6)}
for j_, o_ in enumerate(["S1", "S2", "S4"]):
    name("Out_Capex_" + o_, "Capex", CXR["capex"], 4 + j_)
UNITS_X = {"S1": cx.ref(CXR["units"], 4), "S2": cx.ref(CXR["units"], 5), "S4": cx.ref(CXR["units"], 6)}
cx.put(CXR["units"] + 2, 2, "S2 hot-oil loop breakdown ($)", "label", bold=True)
for i, (lab, key) in enumerate([("WHRU", "cW"), ("Loop exchangers", "cU"), ("Oil pump", "cP"), ("Allowance", "allow"), ("Loop total before factors", "total")]):
    rr = CXR["units"] + 3 + i
    cx.put(rr, 2, lab, "label", indent=1)
    cx.put(rr, 5, f"='HotOil'!{HO[key]}", "link", "usd")
LOOPBRK = (CXR["units"] + 3, CXR["units"] + 7)
cx.ws.freeze_panes = "B5"

# ====================================================================================== Cash flows
CF = {}
T0COL = 6  # column F = year 0


def cf_sheet(opt):
    cf = S["CF_" + opt]
    cf.ws.column_dimensions["B"].width = 40
    cf.ws.column_dimensions["C"].width = 10
    cf.ws.column_dimensions["D"].width = 13
    cf.ws.column_dimensions["E"].width = 3
    for t in range(YEARS + 1):
        cf.ws.column_dimensions[CL(T0COL + t)].width = 9.5
    last = T0COL + YEARS
    names = {"S1": "S1 process heat recovery", "S2": "S2 exhaust heat and hot-oil loop", "S4": "S4 amine steam-ratio trim"}
    cf.title(f"Cash flow: {names[opt]}", "Annual, after tax, constant dollars. Year 0 is the construction year; columns are years of operation.", last, units="CAD $000 unless noted")
    cf.section(5, "Option drivers", 2, 4)
    if opt == "S2":
        qh = f"='Network'!{NET['S2']['heat'].split('!')[1]}+'HotOil'!{HO['deficit']}"
        qc = f"={NET['S2']['cool']}"
    elif opt == "S1":
        qh = f"={NET['S1']['heat']}"
        qc = f"={NET['S1']['cool']}"
    else:
        qh = "=" + R("S4.qh")
        qc = "=" + R("S4.qc")
    c5adj = f"-(1-{A('inletPct')}/100)*{NET[opt]['c5rec']}" if opt in ("S1", "S2") else ""
    drv = [("cap", "Capital, live case", "$", "=" + CAPEX[opt], "usd"),
           ("qhBase", "Fired heat today", "kW", "=" + R("base.qh"), "n0"),
           ("qh", "Fired heat with the option", "kW", qh, "n0"),
           ("dqh", "Fired heat saved, inlet heater counted in the heating season only", "kW", "=D7-D8" + c5adj, "n0"),
           ("qcBase", "Air cooling today", "kW", "=" + R("base.qc"), "n0"),
           ("qc", "Air cooling with the option", "kW", qc, "n0"),
           ("dqc", "Air cooling saved, same basis", "kW", "=D10-D11" + c5adj, "n0"),
           ("pump", "Added pump power", "kW", f"=Sw_Pump*'HotOil'!{HO['pumpKw']}" if opt == "S2" else "=0", "n1"),
           ("tax", "Tax rate applied", "", f"={I['tax']}*Sw_Tax", "pct")]
    R_ = {}
    for i, (k_, lab, unit, f_, fmt) in enumerate(drv):
        rr = 6 + i
        cf.put(rr, 2, lab, "label")
        cf.put(rr, 3, unit, "note")
        cf.put(rr, 4, f_, "link" if "!" in f_ or "Live" in f_ else "calc", fmt)
        R_[k_] = f"$D${rr}"
    # timeline
    h0 = 17
    cf.section(h0 - 1, "Timeline", 2, last)
    rows = ["t", "year", "phase", "opi", "flag", "util", "gas", "carbonPx", "carbon", "gj", "co2", "fan", "pumpMwh", "fuelSav", "carbonSav", "powerSav", "savings", "om", "pretax",
            "ucc", "cca", "dep", "taxable", "taxpaid", "capex", "cash", "cum", "df", "pv", "cumPv", "pb", "dpb", "date", "cashAll", "pvFuel", "pvCarbon", "pvPower", "pvGJ", "pvCarbon100", "dfFlag", "pvDep"]
    RR = {k_: h0 + i for i, k_ in enumerate(rows)}
    lab = {"t": ("Period", ""), "year": ("Year", ""), "phase": ("Phase", ""), "opi": ("Operating year", "#"), "ucc": ("Tax pool (UCC), opening", "$000"), "cca": ("CCA claim", "$000"),
           "cumPv": ("Cumulative present value", "$000"), "dpb": ("Discounted payback marker", "yrs"), "date": ("Cash-flow date (XNPV / XIRR)", ""), "pvDep": ("PV of depreciation per $ of capital", ""), "flag": ("Operating flag", "1/0"), "util": ("Utilisation", "%"), "gas": ("Gas price", "$/GJ"),
           "carbonPx": ("TIER carbon price", "$/t"), "carbon": ("Carbon value realised", "$/t"), "gj": ("Fuel saved", "GJ"), "co2": ("CO2e avoided", "t"),
           "fan": ("Fan power saved", "MWh"), "pumpMwh": ("Pump power added", "MWh"), "fuelSav": ("Fuel saving", "$000"), "carbonSav": ("Carbon saving", "$000"),
           "powerSav": ("Net power saving", "$000"), "savings": ("Total savings", "$000"), "om": ("O&M", "$000"), "pretax": ("Pre-tax cash flow", "$000"),
           "dep": ("Depreciation", "$000"), "taxable": ("Taxable income", "$000"), "taxpaid": ("Income tax (negative = shield)", "$000"), "capex": ("Capital", "$000"),
           "cash": ("Net cash flow", "$000"), "cum": ("Cumulative cash flow", "$000"), "df": ("Discount factor", ""), "pv": ("Present value", "$000"),
           "pb": ("Payback marker", "yrs"), "cashAll": ("Cash flow if still operating (life sensitivity)", "$000"), "pvFuel": ("PV of fuel saving", "$000"),
           "pvCarbon": ("PV of carbon saving", "$000"), "pvPower": ("PV of power saving", "$000"), "pvGJ": ("PV of fuel GJ × escalation (per $1/GJ)", "GJ"),
           "pvCarbon100": ("PV of carbon saving at 100 % realised", "$000"), "dfFlag": ("Discount factor × operating flag", ""), "dfDep": ("Discount factor × depreciation year", "")}
    for k_, rr in RR.items():
        cf.put(rr, 2, lab[k_][0], "label", bold=k_ in ("cash", "pv", "year"))
        cf.put(rr, 3, lab[k_][1], "note")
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
            cf.put(rr, c, v, "calc", fm.get(k_, "usdk"), bold=k_ in ("cash", "year"), align="right" if k_ in ("t", "year", "phase", "opi") else None, italic=k_ == "phase")
        cf.ws.cell(row=RR["year"], column=c).border = Border(bottom=thick)
    for k_ in ("cash", "pv"):
        cf.total_line(RR[k_], 2, last)
    cf.ws.cell(row=RR["year"], column=2).border = Border(bottom=thick)
    cf.ws.freeze_panes = f"{CL(T0COL)}{h0 + 3}"
    # group the detail rows
    for a_, b_ in [(RR["gj"], RR["pumpMwh"]), (RR["ucc"], RR["cca"]), (RR["cumPv"], RR["pvDep"])]:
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
for c, w in zip("BCDEFGHIJKLMN", [36, 12, 12, 12, 12, 12, 12, 3, 32, 13, 13, 14, 14]):
    se.ws.column_dimensions[c].width = w
se.title("Sensitivity", "NPV is linear in gas price, carbon value, utilisation and capital, so these grids are exact closed forms of the cash-flow tabs, not approximations.", 14, units="CAD $")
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
# Grid 1: gas x capital
g0 = 22
se.section(g0 - 1, "NPV ($M): gas price against capital estimate", 2, 8)
se.put(g0, 2, "Gas price, $/GJ  ↓     Capital factor →", "note")
caps = [0.7, 0.85, 1.0, 1.15, 1.3, 1.5]
gases = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5]
for j, k_ in enumerate(caps):
    se.put(g0, 3 + j, k_, "input", "x", bold=True, align="center")
for i, g in enumerate(gases):
    rr = g0 + 1 + i
    se.put(rr, 2, g, "input", "usd2", bold=True, align="right")
    for j in range(len(caps)):
        kk = f"{CL(3 + j)}${g0}/Live_Capex"
        se.put(rr, 3 + j, "=" + npv_cf(f"$B{rr}", f"{SE['carbon']}/MAX(Sw_Carbon,1E-9)", SE["util"], kk), "calc", "usdm")
se.ws.conditional_formatting.add(f"C{g0 + 1}:{CL(2 + len(caps))}{g0 + len(gases)}", ColorScaleRule(start_type="min", start_color="BFBFBF", mid_type="num", mid_value=0, mid_color="FFFFFF", end_type="max", end_color="8EA9DB"))
# Grid 2: carbon x utilisation
g1 = g0 + len(gases) + 4
se.section(g1 - 1, "NPV ($M): carbon value realised against utilisation", 2, 8)
se.put(g1, 2, "Carbon realised  ↓     Utilisation →", "note")
utils = [0.6, 0.7, 0.8, 0.9, 1.0]
carbs = [0.0, 0.25, 0.5, 0.75, 1.0, 1.25]
for j, u in enumerate(utils):
    se.put(g1, 3 + j, u, "input", "pct0", bold=True, align="center")
for i, c in enumerate(carbs):
    rr = g1 + 1 + i
    se.put(rr, 2, c, "input", "pct0", bold=True, align="right")
    for j in range(len(utils)):
        se.put(rr, 3 + j, "=" + npv_cf(SE["gas"], f"$B{rr}", f"{CL(3 + j)}${g1}", "1"), "calc", "usdm")
se.ws.conditional_formatting.add(f"C{g1 + 1}:{CL(2 + len(utils))}{g1 + len(carbs)}", ColorScaleRule(start_type="min", start_color="BFBFBF", mid_type="num", mid_value=0, mid_color="FFFFFF", end_type="max", end_color="8EA9DB"))
# Tornado
tn0 = 6
se.section(5, "Tornado: NPV change from the live case ($)", 10, 14)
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
# breakevens
b0 = tn0 + len(torn) + 3
se.section(b0 - 1, "Breakevens (NPV = 0), formula", 10, 14)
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
for i, w in enumerate([8, 9, 6, 6, 10, 8, 8, 8, 8, 6, 7, 7, 8, 8, 9, 9, 9, 7, 7, 7, 8, 8, 9, 9, 9, 8, 7, 7, 11, 11, 8, 10, 6]):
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
# loop rating
L0 = OR1 + 3
op.section(L0 - 1, "Hot-oil loop at this case (S2 only): oil pump at constant speed, supply held at set point", 2, 20)
op.heads(L0, 2, ["Cold stream", "Duty, kW", "Cold in", "Cold out", "h cold", "R_f design", "R_f full", "LMTD", "C oil share", "C cold", "U", "U design", "UA", "ε", "Capability, kW", "Required, kW", "3-way bypass", "Shortfall, kW", "Peak flux", "Delivered, kW"], height=30)
isS2 = 'Sel_OpOption="S2"'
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
    op.put(rr, 11, f"=IF({act},{OP['f']}*C{rr}/MAX(E{rr}-D{rr},0.000001),\"\")", "calc", "n1")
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
op.put(s0, 8, "App, same case", "note")
# app value for the same case: the app lists cases as season x throughput x condition (fouled first)
APPIDX = '(Op_Season="Summer")*6+(MATCH(Op_Throughput,{1,0.75,0.5},0)-1)*2+IF(Op_Condition="Clean",2,1)'
for i, (k_, col) in enumerate([("fired", 3), ("cool", 4), ("bypass", 5), ("divert", 6), ("flux", 7), ("met", 8)]):
    rr = s0 + i
    f_ = f"=IFERROR(IF(Sel_OpOption=\"S1\",INDEX({ATcol('rangeS1', col)},{APPIDX}),INDEX({ATcol('rangeS2', col)},{APPIDX})),\"\")"
    op.put(rr, 9, f_, "link", {"fired": "n0", "cool": "n0", "bypass": "pct", "divert": "pct", "flux": "n1", "met": "flag"}[k_])
    OP["a_" + k_] = op.ref(rr, 9)
# matrix filled by the macro
mx0 = s0 + len(sm) + 3
op.section(mx0 - 1, "All twelve cases: Excel (Run operating cases macro) beside the app", 2, 20)
op.heads(mx0, 2, ["Season", "Throughput", "Condition", "Fired, kW (Excel)", "Cooling, kW (Excel)", "Bypass (Excel)", "Diversion (Excel)", "Flux (Excel)", "Met (Excel)", "",
                  "Fired, kW (app)", "Cooling, kW (app)", "Bypass (app)", "Diversion (app)", "Flux (app)", "Met (app)"], height=30)
for i in range(12):
    rr = mx0 + 1 + i
    for j in range(3):
        op.put(rr, 2 + j, f"=IF(Sel_OpOption=\"S1\",{AT('rangeS1', i, j)},{AT('rangeS2', i, j)})", "link", "pct0" if j == 1 else None)
    for j in range(6):
        op.put(rr, 12 + j, f"=IF(Sel_OpOption=\"S1\",{AT('rangeS1', i, 3 + j)},{AT('rangeS2', i, 3 + j)})", "link", ["n0", "n0", "pct", "pct", "n1", "flag"][j])
    for j in range(6):
        op.put(rr, 5 + j, None, "calc", ["n0", "n0", "pct", "pct", "n1", "flag"][j])
OPMX = mx0 + 1
name("Op_Matrix", "Operability", OPMX, 2)
op.put(mx0 + 14, 2, "The Excel columns are values written by the macro; press Run operating cases on Toggles after changing the case.", "note")
# bypass sizing, control, tube rupture
cs0 = mx0 + 17
op.section(cs0 - 1, "Control structure (one handle per controlled variable)", 2, 20)
op.heads(cs0, 2, ["Controlled variable", "", "", "", "Handle", "", "", "", "Type", "Bypass size", "Reason"])
for i in range(16):
    rr = cs0 + 1 + i
    for j, col in [(0, 2), (1, 6), (2, 10), (3, 11), (4, 12)]:
        op.put(rr, col, f"=IF(Sel_OpOption=\"S1\",{AT('controlS1', i, j)},{AT('controlS2', i, j)})&\"\"" if j != 3 else f"=IF(Sel_OpOption=\"S1\",{AT('controlS1', i, j)},{AT('controlS2', i, j)})", "link", "pct0" if j == 3 else None)
op.put(cs0 + 18, 2, "Controlled variables", "label")
op.put(cs0 + 18, 6, f'=COUNTIF(B{cs0 + 1}:B{cs0 + 16},"?*")', "calc", "int")
op.put(cs0 + 19, 2, "Independent handles", "label")
op.put(cs0 + 19, 6, f'=SUMPRODUCT((F{cs0 + 1}:F{cs0 + 16}<>"")/COUNTIF(F{cs0 + 1}:F{cs0 + 16},F{cs0 + 1}:F{cs0 + 16}&""))', "calc", "int")
op.put(cs0 + 20, 2, "Degrees of freedom satisfied (1/0)", "label", bold=True)
op.put(cs0 + 20, 6, f"=IF(F{cs0 + 19}>=F{cs0 + 18},1,0)", "calc", "flag", bold=True)
op.check_format(f"F{cs0 + 20}")
OP["dof"] = op.ref(cs0 + 20, 6)
tr0 = cs0 + 24
op.section(tr0 - 1, "Tube-rupture screen, API 521 10/13 rule (Excel, from the design pressures on Inputs)", 2, 20)
op.heads(tr0, 2, ["Unit", "Hot", "Cold", "", "HP side, kPag", "LP side, kPag", "LP/HP", "Credible", "LP design needed, kPag", "", "App: credible"], height=24)
for i in range(NBLK):
    rr = tr0 + 1 + i
    orr = OR0 + i
    ok = f'AND($C{orr}="recovery")'
    op.put(rr, 2, f"=IF({ok},B{orr},\"\")", "calc")
    op.put(rr, 3, f"=IF({ok},IF(K{orr}=1,\"OIL\",D{orr}),\"\")", "calc")
    op.put(rr, 4, f"=IF({ok},E{orr},\"\")", "calc")
    pr = lambda s_: f"INDEX({SC['p']},MATCH({s_},{SC['id']},0))"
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
op.put(tr0 + NBLK + 2, 2, "Credible tube-rupture cases (process exchangers)", "label", bold=True)
op.put(tr0 + NBLK + 2, 6, f"=SUM(I{tr0 + 1}:I{tr0 + NBLK})", "calc", "int", bold=True)
OP["rupture"] = op.ref(tr0 + NBLK + 2, 6)
op.put(tr0 + NBLK + 3, 2, "App: credible cases listed", "label")
op.put(tr0 + NBLK + 3, 6, f"=IF(Sel_OpOption=\"S1\",SUM({ATcol('ruptureS1', 6)}),SUM({ATcol('ruptureS2', 6)}))", "link", "int")
OP["ruptureApp"] = op.ref(tr0 + NBLK + 3, 6)
op.put(tr0 + NBLK + 4, 2, "The app also lists the hot-oil reboiler side (oil against C2), which the 10/13 rule flags; set the reboiler shell design at or above 10/13 of the oil design pressure or add relief.", "note")
op.ws.freeze_panes = "C14"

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
        ("cap", "Loop heat capacity (oil and metal)", "kJ/K", f"={I['inventory']}*{I['oilRho']}*{I['oilCp']}*{I['metal']}", "n0"),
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
        ("cost", "Standby fuel and carbon cost", f"={TP['standby']}*{TP['Qdem']}*{I['hours']}*{I['kwhGj']}/{I['heaterEff']}*(" + A("gasPrice") + f"+{I['ef']}*'Inputs'!$C${TIER_R0 + 1}*" + A("carbonPct") + "/100)", "usd")]
for i, (k_, lab, f_, fmt) in enumerate(tres):
    rr = 6 + i
    tp.put(rr, 6, lab, "label")
    tp.put(rr, 8, f_, "calc", fmt, bold=True)
    TP["r_" + k_] = tp.ref(rr, 8)
tp.put(13, 6, "App, same mode", "label", bold=True)
tm = AMAP["sections"]["trip"]
mrow = f"MATCH(Trip_Mode,{ATcol('trip', 1)},0)"
for i, (k_, j, fmt) in enumerate([("min", 5, "pct"), ("below", 6, "n0"), ("recover", 7, "n0"), ("m3", 8, "n1"), ("min_", 9, "n1"), ("cost", 10, "usd")]):
    rr = 14 + i
    tp.put(rr, 6, {"min": "Lowest duty", "below": "Seconds below 95 %", "recover": "Back to 99 % after, s", "m3": "Under-stripped, m³", "min_": "Minutes of circulation", "cost": "Standby cost, $/yr"}[k_], "label")
    tp.put(rr, 8, f"=IFERROR(INDEX({ATcol('trip', j)},{mrow}),\"\")", "link", fmt)
    TP["a_" + k_] = tp.ref(rr, 8)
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
for c, w in zip("BCDEFGHIJKLMN", [8, 12, 12, 12, 12, 14, 3, 30, 14, 3, 14, 10, 10]):
    mc.ws.column_dimensions[c].width = w
mc.title("Monte Carlo", "Rows hold the app's 2,000 runs until the Run Monte Carlo macro replaces them with an Excel run (triangular draws, same ranges).", 14, units="CAD $")
mc.section(5, "Runs", 2, 7)
mc.heads(6, 2, ["Run", "Gas ×", "Carbon ×", "Capital ×", "Utilisation", "NPV, $"])
MC0 = 7
for i, row_ in enumerate(D["mc"]):
    rr = MC0 + i
    for j, v in enumerate(row_):
        c = mc.ws.cell(row=rr, column=2 + j, value=v if v != "" else None)
        c.font = font(BLUE)
        c.number_format = ["0", "0.000", "0.000", "0.000", "0.0%", '$#,##0_);($#,##0)'][j]
MC1 = MC0 + len(D["mc"]) - 1
AMAP["mc"] = {"row": MC0, "col": 2}
NPVR = f"$G${MC0}:$G${MC1}"
mc.section(5, "Summary", 9, 10)
mstat = [("src", "Source of the runs", "app", None),
         ("opt", "Option", "=" + R("mc.id") + "&\"\"", None),
         ("n", "Runs", f"=COUNT({NPVR})", "n0"),
         ("p10", "P10", f"=IF(J8>0,SMALL({NPVR},ROUND(0.1*(J8-1),0)+1),\"\")", "usd"),
         ("p50", "P50", f"=IF(J8>0,SMALL({NPVR},ROUND(0.5*(J8-1),0)+1),\"\")", "usd"),
         ("p90", "P90", f"=IF(J8>0,SMALL({NPVR},ROUND(0.9*(J8-1),0)+1),\"\")", "usd"),
         ("mean", "Mean", f"=IF(J8>0,AVERAGE({NPVR}),\"\")", "usd"),
         ("loss", "Chance of a loss", f"=IF(J8>0,COUNTIF({NPVR},\"<0\")/J8,\"\")", "pct"),
         ("app50", "App P50", "=" + R("mc.p50"), "usd")]
MCS = {}
for i, (k_, lab, f_, fmt) in enumerate(mstat):
    rr = 6 + i
    mc.put(rr, 9, lab, "label", bold=k_ in ("p50",))
    mc.put(rr, 10, f_, "input" if k_ == "src" else ("link" if "AppData" in str(f_) else "calc"), fmt, bold=k_ in ("p50",))
    MCS[k_] = mc.ref(rr, 10)
name("MC_Source", "MC", 6, 10)
name("MC_OptionRun", "MC", 7, 10)
mc.section(17, "Histogram", 9, 12)
mc.heads(18, 9, ["Bin, upper ($M)", "Count", "Share"])
NBIN = 24
for i in range(NBIN):
    rr = 19 + i
    lo_ = f"MIN({NPVR})"
    wd = f"(MAX({NPVR})-MIN({NPVR}))/{NBIN}"
    mc.put(rr, 9, f"=({lo_}+{wd}*{i + 1})/1000000", "calc", "n2")
    if i == 0:
        mc.put(rr, 10, f'=COUNTIFS({NPVR},"<="&I{rr}*1000000)', "calc", "n0")
    elif i == NBIN - 1:
        mc.put(rr, 10, f'=COUNTIFS({NPVR},">"&I{rr - 1}*1000000)', "calc", "n0")
    else:
        mc.put(rr, 10, f'=COUNTIFS({NPVR},">"&I{rr - 1}*1000000,{NPVR},"<="&I{rr}*1000000)', "calc", "n0")
    mc.put(rr, 11, f"=IF($J$8>0,J{rr}/$J$8,0)", "calc", "pct")
HIST = (19, 19 + NBIN - 1)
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
    ("qh", "Fired heat", "MW", lambda o: "=" + R("base.qh") + "/1000" if o == "A" else f"='CF_{o}'!{CF[o]['drv']['qh']}/1000", "n2"),
    ("dqh", "Fired heat saved", "MW", lambda o: "=0" if o == "A" else f"='CF_{o}'!{CF[o]['drv']['dqh']}/1000", "n2"),
    ("cut", "Fired heat cut", "%", lambda o: "=0" if o == "A" else f"='CF_{o}'!{CF[o]['drv']['dqh']}/'CF_{o}'!{CF[o]['drv']['qhBase']}", "pct"),
    ("co2", "CO2e avoided, year 1", "kt/yr", lambda o: "=0" if o == "A" else f"={CF[o]['co2']}/1000", "n1"),
    ("capex", "Capital", "$M", lambda o: "=0" if o == "A" else f"={CAPEX[o]}", "usdm"),
    ("sav", "Savings, year 1", "$M/yr", lambda o: "=0" if o == "A" else f"={CF[o]['savings']}", "usdm"),
    ("npv", "After-tax NPV", "$M", lambda o: "=0" if o == "A" else f"={CF[o]['npv']}", "usdm"),
    ("irr", "IRR", "%", lambda o: '="n/a"' if o == "A" else f"={CF[o]['irr']}", "pct"),
    ("payback", "Payback", "years", lambda o: '="n/a"' if o == "A" else f"={CF[o]['payback']}", "yrs"),
    ("low", "NPV at half gas and carbon price", "$M", lambda o: "=0" if o == "A" else f"={CF[o]['low']}", "usdm"),
    ("dpb", "Discounted payback", "years", lambda o: '="n/a"' if o == "A" else f"={CF[o]['dpb']}", "yrs"),
    ("xirr", "XIRR, dated cash flows", "%", lambda o: '="n/a"' if o == "A" else f"={CF[o]['xirr']}", "pct"),
    ("moic", "Cash-on-cash multiple", "x", lambda o: '="n/a"' if o == "A" else f"={CF[o]['moic']}", "x"),
    ("pi", "Profitability index", "x", lambda o: '="n/a"' if o == "A" else f"={CF[o]['pi']}", "x"),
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
ru.put(dmT + 2, 2, "Rank in the app", "label")
for j, o in enumerate(OPTS):
    ru.put(dmT + 2, 9 + j, "=" + R(f"{o}.rank"), "link", "int", align="center")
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
RU["rankApp"] = dmT + 2
# scenario outputs (macro)
sc0 = dmT + 7
ru.section(sc0 - 1, "Scenario outputs (values written by the Run scenarios macro)", 2, 15)
ru.heads(sc0, 2, ["Case", "", "S1 NPV, $M", "S2 NPV, $M", "S4 NPV, $M", "S2 IRR", "", "S2 payback, yrs", "Recommended", "Gas, $/GJ", "Carbon realised", "Capital ×", "Run at"], height=24)
for i, cname in enumerate(CASES):
    rr = sc0 + 1 + i
    ru.put(rr, 2, cname, "label")
    for j, fmt in zip(range(4, 15), ["usdm", "usdm", "usdm", "pct", None, "n1", None, "usd2", "pct0", "x", "yyyy-mm-dd hh:mm"]):
        if j == 8:
            continue
        ru.put(rr, j, None, "calc", fmt)
SCN0 = sc0 + 1
name("Scn_Out", "Roll-Up", SCN0, 2)
ru.put(sc0 + 9, 2, "Press Run scenarios on Toggles to fill this table. The macro sets each case, recalculates, copies the results as values and restores the live case.", "note")
# breakevens (macro)
bk0 = sc0 + 12
ru.section(bk0 - 1, "Breakevens for the option on Toggles (Goal Seek, Solve breakevens macro)", 2, 15)
ru.heads(bk0, 2, ["Breakeven", "", "Goal Seek", "Formula", "Difference"])
for i, (lab, ref_) in enumerate([("Gas price for zero NPV, $/GJ", BE[0]), ("Capital for zero NPV, $", BE[1]), ("Capital at the IRR hurdle, $", None)]):
    rr = bk0 + 1 + i
    ru.put(rr, 2, lab, "label")
    ru.put(rr, 4, None, "calc", "usd2" if i == 0 else "usd")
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
xg.title("Exergy", "Second-law view of the heating and cooling system: where useful work potential is lost in each option.", 18, units="kW, °C, K")
for c, w in zip("BCDEFGHIJKLMNOPQR", [10, 9, 10, 10, 11, 10, 10, 10, 10, 9, 11, 11, 12, 12, 12, 12, 11]):
    xg.ws.column_dimensions[c].width = w
XS0 = 8
xn = AMAP["sections"]["exergy"]["n"]
XS1 = XS0 + xn - 1
xg.section(XS0 - 2, "Exergy by unit: units, duties and temperatures from the app; losses recalculated here", 2, 18)
xg.heads(XS0 - 1, 2, ["Option", "Place", "Unit", "Kind", "Heat or power, kW", "Hot in, °C", "Hot out, °C", "Cold in, °C", "Cold out, °C", "CP, kW/K",
                      "Tm hot, K", "Tm cold, K", "Fuel exergy, kW", "Electricity, kW", "Exergy lost, kW", "App, kW", "Difference"], height=30)
T0K = f"({I['x_t0']}+273.15)"
for i in range(xn):
    rr = XS0 + i
    for j in range(10):
        xg.put(rr, 2 + j, f'=IF({AT("exergy", i, j)}="","",{AT("exergy", i, j)})', "link", "n1" if j >= 4 else None)
    tm = lambda a, b: f'=IF(OR({a}{rr}="",{b}{rr}=""),"",IF(ABS({a}{rr}-{b}{rr})<0.000001,{a}{rr}+273.15,({a}{rr}-{b}{rr})/LN(({a}{rr}+273.15)/({b}{rr}+273.15))))'
    xg.put(rr, 12, tm("G", "H"), "calc", "n2")
    xg.put(rr, 13, tm("I", "J"), "calc", "n2")
    xg.put(rr, 14, f'=IF(B{rr}="","",IF(E{rr}="heater",F{rr}/{I["heaterEff"]}*{I["x_phi"]},IF(E{rr}="fuel",F{rr}*{I["x_phi"]},0)))', "calc", "n1")
    xg.put(rr, 15, f'=IF(B{rr}="","",IF(E{rr}="cooler",F{rr}*{I["fanFactor"]},IF(E{rr}="power",F{rr},0)))', "calc", "n1")
    xg.put(rr, 16, (f'=IF(B{rr}="","",IF(E{rr}="heater",N{rr}-F{rr}*(1-{T0K}/M{rr}),IF(E{rr}="cooler",F{rr}*(1-{T0K}/L{rr})+O{rr},'
                    f'IF(E{rr}="exchange",{T0K}*F{rr}*(1/M{rr}-1/L{rr}),IF(E{rr}="power",F{rr},IF(E{rr}="fuel",N{rr},'
                    f'IF(E{rr}="stack",K{rr}*((G{rr}+273.15-{T0K})-{T0K}*LN((G{rr}+273.15)/{T0K})),0)))))))'), "calc", "n1")
    xg.put(rr, 17, f'=IF({AT("exergy", i, 10)}="","",{AT("exergy", i, 10)})', "link", "n1")
    xg.put(rr, 18, f'=IF(B{rr}="","",P{rr}-Q{rr})', "calc", "n4")
XR = lambda col: f"${col}${XS0}:${col}${XS1}"
XB0 = XS1 + 4
xg.section(XB0 - 2, "Exergy balance by option", 2, 7)
xg.heads(XB0 - 1, 2, ["Item", "", "Today", "S4", "S1", "S2"])
XOPTS = ["A", "S4", "S1", "S2"]
XPL = [("fired", "Fired heaters"), ("stack", "Exhaust to stack"), ("air", "Air coolers and fans"), ("rec", "Recovery exchangers"), ("loop", "Hot-oil loop")]
XG = {}
rr = XB0
for k_, lab in XPL:
    xg.put(rr, 2, lab, "label")
    xg.put(rr, 3, "kW lost", "note")
    for j, o in enumerate(XOPTS):
        xg.put(rr, 4 + j, f'=SUMIFS({XR("P")},{XR("B")},"{o}",{XR("C")},"{k_}")', "calc", "n0")
    XG[k_] = rr
    rr += 1
rows_x = [("lost", "Exergy lost", "kW", lambda c, o: f"=SUM({c}{XB0}:{c}{XB0 + len(XPL) - 1})", "n0", True),
          ("fuel", "Fuel exergy burned", "kW", lambda c, o: f'=SUMIFS({XR("N")},{XR("B")},"{o}")', "n0", False),
          ("elec", "Electricity (fans, oil pump)", "kW", lambda c, o: f'=SUMIFS({XR("O")},{XR("B")},"{o}")', "n0", False),
          ("hotIn", "Released by process hot streams (app)", "kW", lambda c, o: "=" + R(f"X.{o}.hotIn"), "n0", False),
          ("exhIn", "Turbine exhaust exergy (app)", "kW", lambda c, o: "=" + R(f"X.{o}.exhIn"), "n0", False),
          ("out", "Taken up by the process (app)", "kW", lambda c, o: "=" + R(f"X.{o}.out"), "n0", False),
          ("input", "Exergy supplied", "kW", None, "n0", False),
          ("psi", "Second-law efficiency ψ", "", None, "pct", True),
          ("res", "Balance closure (supplied − taken up − lost)", "kW", None, "n0", False),
          ("appPsi", "App ψ", "", lambda c, o: "=" + R(f"X.{o}.psi"), "pct", False)]
for k_, lab, unit, fn, fmt, bold in rows_x:
    XG[k_] = rr
    rr += 1
for k_, lab, unit, fn, fmt, bold in rows_x:
    r_ = XG[k_]
    xg.put(r_, 2, lab, "label", bold=bold)
    xg.put(r_, 3, unit, "note")
    for j, o in enumerate(XOPTS):
        c = CL(4 + j)
        if k_ == "input":
            f_ = f"={c}{XG['fuel']}+{c}{XG['elec']}+{c}{XG['hotIn']}+{c}{XG['exhIn']}"
        elif k_ == "psi":
            f_ = f"=IF({c}{XG['input']}>0,{c}{XG['out']}/{c}{XG['input']},0)"
        elif k_ == "res":
            f_ = f"={c}{XG['input']}-{c}{XG['out']}-{c}{XG['lost']}"
        else:
            f_ = fn(c, o)
        xg.put(r_, 4 + j, f_, "link" if "AppData" in f_ else "calc", fmt, bold=bold)
xg.put(rr + 1, 2, "Losses are against a 15 °C dead state; fuel exergy is 1.04 × LHV. Fired heaters lose most because flame-temperature energy ends up as 120 to 200 °C process heat; the stack loses the exhaust's remaining exergy.", "note")
xg.put(rr + 2, 2, "The small closure gap in S1 and S2 comes from stream splits in the synthesised networks, where branch temperatures stand in for the mixed stream.", "note")
XG_CHART_ROW = rr + 4

# ====================================================================================== Checks
ck = S["Checks"]
for c, w in zip("BCDEFGHI", [60, 16, 16, 14, 12, 9, 46, 3]):
    ck.ws.column_dimensions[c].width = w
ck.title("Checks", "Integrity checks always apply. Reconciliation to the app applies when the live case is the app case with default switches.", 9, units="As listed", badge_col=7)
ck.put(5, 2, "App case active (case 1, default switches, no overrides)", "label", bold=True)
ck.put(5, 6, f'=IF(AND(Live_Case=1,Sw_Carbon=1,Sw_Tax=1,Sw_MidYear=0,Sw_Pump=1,Sw_CarbonPath=1,Live_Delay=0,Sw_Dep=1,Sw_Fouling={A("fouling")},MC_Gas=1,MC_Carbon=1,MC_Capex=1,NOT(ISNUMBER(MC_Util)),NOT(ISNUMBER(Ovr_Gas)),NOT(ISNUMBER(Ovr_Capex))),1,0)', "calc", "flag", bold=True, align="center")
APPCASE = "$F$5"
ck.heads(7, 2, ["Check", "Excel", "App or target", "Difference", "Tolerance", "OK", "Note"])
CK = []


def chk(lab, xl, app, tol, kind="abs", recon=True, note="", fmt="n2"):
    CK.append((lab, xl, app, tol, kind, recon, note, fmt))


chk("Stream CPs rebuilt from the basis match the app (largest difference, kW/K)", "=" + CHK_STREAM, "=0", 1e-6, fmt="n5", recon=False)
chk("Process fired-heat target Q_H,min, kW", "=" + TG["S1"]["qh"], "=" + TG["S1"]["appqh"], 0.01, recon=False)
chk("Process cooling target Q_C,min, kW", "=" + TG["S1"]["qc"], "=" + TG["S1"]["appqc"], 0.01, recon=False)
chk("Process pinch, hot side, °C", "=" + TG["S1"]["pinchHot"], "=" + R("S1.pinchHot"), 0.001, recon=False)
chk("Fired-heat target with exhaust, kW", "=" + TG["S2"]["qh"], "=" + TG["S2"]["appqh"], 0.01, recon=False)
chk("S1 network heat balance on the cold side, kW", "=" + NET["S1"]["balance"], "=0", 0.5, recon=False)
chk("S2 network heat balance on the cold side, kW", "=" + NET["S2"]["balance"], "=0", 0.5, recon=False)
chk("Exchanger U from film coefficients matches the app (S1 and S2)", f"=MAX({NET['S1']['udiff']},{NET['S2']['udiff']})", "=0", 1e-6, fmt="n5", recon=False)
chk("Exchanger status matches the app (rows that differ)", f"={NET['S1']['status']}+{NET['S2']['status']}", "=0", 0, fmt="int", recon=True)
chk("Every exchanger meets its approach at both ends, boiling taken as isothermal (rows below)", f"={NET['S1']['approach']}+{NET['S2']['approach']}", "=0", 0, fmt="int", recon=False)
chk("Every multi-pass exchanger has F of at least 0.8 (rows below)", f"={NET['S1']['fmin']}+{NET['S2']['fmin']}", "=0", 0, fmt="int", recon=False)
chk("Standard shells cover the required area (rows short)", f"={NET['S1']['short']}+{NET['S2']['short']}", "=0", 0, fmt="int", recon=False)
chk("Exchanger cost by unit matches the app (rows that differ)", f"={NET['S1']['cost']}+{NET['S2']['cost']}", "=0", 0, fmt="int", recon=True)
chk("S1 exchanger capital, $", f"={NET['S1']['capital']}*" + A("capexFactor"), "=" + R("S1.capexHx"), 1, fmt="usd", recon=True)
chk("S2 exchanger capital (excl. loop), $", f"={NET['S2']['capital']}*" + A("capexFactor"), "=" + R("S2.capexHx"), 1, fmt="usd", recon=True)
chk("S2 hot-oil loop capital, $", f"='HotOil'!{HO['capital']}*" + A("capexFactor"), "=" + R("S2.capexLoop"), 1, fmt="usd", recon=True)
chk("Hot-oil return temperature, °C", f"='HotOil'!{HO['ret']}", "=" + R("loop.ret"), 0.001, recon=True)
chk("Hot-oil pump power, kW", f"='HotOil'!{HO['pumpKw']}", "=" + R("loop.pumpKw"), 0.001, recon=True)
chk("WHRU design area, m²", f"='HotOil'!{HO['aW']}", "=" + R("loop.aW"), 0.01, recon=True)
chk("Hot-oil loop passes every design check (1 = yes)", f"='HotOil'!{HO['ok']}", "=" + R("loop.ok"), 0, fmt="int", recon=True)
chk("WHRU coil tube rows", f"='HotOil'!{HO['c_rows']}", "=" + R("coil.rows"), 0, fmt="int", recon=True)
chk("WHRU gas-side pressure drop, kPa", f"='HotOil'!{HO['c_dp']}", "=" + R("coil.dp"), 0.0005, fmt="n3", recon=True)
for j_, o_ in enumerate(["A", "S4", "S1", "S2"]):
    chk(f"{'Today' if o_ == 'A' else o_} exergy lost, kW", f"='Exergy'!{CL(4 + j_)}{XG['lost']}", "=" + R(f"X.{o_}.lost"), 0.5, fmt="n0", recon=True)
chk("S2 second-law efficiency ψ", f"='Exergy'!G{XG['psi']}", "=" + R("X.S2.psi"), 0.0001, fmt="pct", recon=True)
chk("S2 savings per Mscf, year 1, $", f"='Roll-Up'!G{RU['usav']}*IF(Sel_Units=\"BOE\",1/{I['boeFactor']},1)", "=" + R("U.S2.sav"), 0.0001, fmt="usd2", recon=True)
chk("S2 capital per flowing Mscf/d, $", f"='Roll-Up'!G{RU['ucap']}*IF(Sel_Units=\"BOE\",1/{I['boeFactor']},1)", "=" + R("U.S2.capex"), 0.01, fmt="usd", recon=True)
chk("S2 CO2e avoided per Mscf, kg", f"='Roll-Up'!G{RU['uco2']}*IF(Sel_Units=\"BOE\",1/{I['boeFactor']},1)", "=" + R("U.S2.co2"), 0.0001, fmt="n2", recon=True)
for o in ["S1", "S2", "S4"]:
    chk(f"{o} capital, $", "=" + CAPEX[o], "=" + R(f"{o}.capex"), 1, fmt="usd")
for o in ["S1", "S2", "S4"]:
    chk(f"{o} after-tax NPV, $", "=" + CF[o]["npv"], "=" + R(f"{o}.npv"), 1, fmt="usd")
chk("S2 IRR", "=" + CF["S2"]["irr"], "=" + R("S2.irr"), 1e-6, fmt="pct2")
chk("S2 payback, years", "=" + CF["S2"]["payback"], "=" + R("S2.payback"), 1e-6)
chk("S2 CO2e avoided in year 1, t", "=" + CF["S2"]["co2"], "=" + R("S2.co2"), 0.01, fmt="n0")
chk("S2 NPV at half gas and carbon price, $", "=" + CF["S2"]["low"], "=" + R("S2.low"), 1, fmt="usd")
for j, o in enumerate(OPTS):
    chk(f"Decision rank of {o} matches the app", f"='Roll-Up'!{CL(9 + j)}{RU['rank']}", f"='Roll-Up'!{CL(9 + j)}{RU['rankApp']}", 0, fmt="int")
chk("Sensitivity closed form reproduces the live NPV, $", f"='Sensitivity'!{SE['closed']}", f"='Sensitivity'!{SE['npv']}", 1, fmt="usd", recon=False)
chk("Operability, this case: fired heat, kW", "=" + OP["r_fired"], "=" + OP["a_fired"], 1, fmt="n0")
chk("Operability, this case: largest bypass", "=" + OP["r_bypass"], "=" + OP["a_bypass"], 1e-6, fmt="pct2")
chk("Operability, this case: WHRU diversion", f"=IF(ISNUMBER({OP['r_divert']}),{OP['r_divert']},0)", f"=IF(ISNUMBER({OP['a_divert']}),{OP['a_divert']},0)", 1e-6, fmt="pct2")
chk("Operability: degrees of freedom satisfied (1 = yes)", "=" + OP["dof"], "=1", 0, fmt="int", recon=False)
chk("Trip, this mode: lowest reboiler duty", "=" + TP["r_min"], "=" + TP["a_min"], 1e-6, fmt="pct2")
chk("Trip, this mode: amine under-stripped, m³", "=" + TP["r_m3"], "=" + TP["a_m3"], 1e-4)
chk("Monte Carlo P50 matches the app (while the sheet holds the app runs), $", "=" + MCS["p50"], "=" + MCS["app50"], 1, fmt="usd")
chk("Timeline long enough for the project life plus any delay", "=Live_Life+Live_Delay", f"={YEARS}", 0, kind="le", recon=False, fmt="int")
CK0 = 8
for i, (lab, xl, app, tol, kind, recon, note, fmt) in enumerate(CK):
    rr = CK0 + i
    ck.put(rr, 2, lab, "label")
    ck.put(rr, 3, xl, "link", fmt)
    ck.put(rr, 4, app, "link", fmt)
    ck.put(rr, 5, f'=IFERROR(C{rr}-D{rr},IF(C{rr}=D{rr},0,""))', "calc", fmt)
    ck.put(rr, 6, tol, "input", "sci" if tol and tol < 0.001 else "n2")
    applies = "1" if not recon else APPCASE
    extra = ""
    if "Monte Carlo" in lab:
        applies = f"{APPCASE}*(MC_Source=\"app\")"
    if "Operability" in lab and "degrees" not in lab:
        applies = APPCASE
    test = f"C{rr}<=D{rr}" if kind == "le" else f"ABS(C{rr}-D{rr})<=F{rr}"
    ck.put(rr, 7, f'=IF({applies}=0,1,IF(AND(ISNUMBER(C{rr}),ISNUMBER(D{rr})),IF({test},1,0),IF(C{rr}&""=D{rr}&"",1,0)))', "calc", "flag", align="center")
    ck.put(rr, 8, f'=IF({applies}=0,"Not applied: live case differs from the app case","{"Reconciles to the app" if recon else "Always applied"}")', "note")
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
ck.section(sx0 - 1, "Simulator cross-check (information; enter HYSYS or DWSIM duties here or in the app)", 2, 9)
ck.heads(sx0, 2, ["Stream", "App duty, kW", "Simulator duty, kW", "Difference", "Target", "Within 5 %", "Note"])
for i, s in enumerate(STREAMS):
    rr = sx0 + 1 + i
    ck.put(rr, 2, f"={AT('streams', i, 0)}&\"  \"&{AT('streams', i, 1)}", "link")
    ck.put(rr, 3, "=" + AT("sim", i, 1), "link", "n0")
    ck.put(rr, 4, f"=IF(ISNUMBER({AT('sim', i, 2)}),{AT('sim', i, 2)},\"\")", "input", "n0")
    ck.put(rr, 5, f'=IF(AND(ISNUMBER(D{rr}),C{rr}>0),D{rr}/C{rr}-1,"")', "calc", "pct")
    ck.put(rr, 6, 0.05, "input", "pct0")
    ck.put(rr, 7, f'=IF(ISNUMBER(E{rr}),IF(ABS(E{rr})<=F{rr},1,0),"")', "calc", "flag", align="center")
ck.check_format(f"G{sx0 + 1}:G{sx0 + len(STREAMS)}")
ck.ws.freeze_panes = "B8"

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
kp = [("Recommended option", "=Recommended", None), ("S2 after-tax NPV", "=" + CF["S2"]["npv"], "usdm"), ("S2 IRR", "=" + CF["S2"]["irr"], "pct"),
      ("S2 payback", "=" + CF["S2"]["payback"], "yrs"), ("S2 capital", "=" + CAPEX["S2"], "usdm"), ("S2 CO2e avoided, yr 1", f"={CF['S2']['co2']}/1000", '0.0" kt"'),
      ("S2 fired heat cut", f"='Roll-Up'!G{RU['cut']}", "pct0"), ("Monte Carlo P(loss)", "=" + MCS["loss"], "pct")]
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
GL = [("Capital", "capex", "usdm"), ("After-tax NPV", "npv", "usdm"), ("IRR", "irr", "pct"), ("Payback", "payback", "yrs"), ("Discounted payback", "dpb", "yrs"),
      ("Profitability index", "pi", "x"), ("CO2e avoided, yr 1", "co2", '0.0" kt"'), ("Clears hurdle", "hurdle", None), ("Weighted score", "score", "n2"), ("Rank", "rank", "int")]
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
    db.ws.conditional_formatting.add(f"B{rr}:Y{rr}", FormulaRule(formula=[f"Recommended={code_cell}"], font=Font(name="Arial", color=NAVY, bold=True), fill=fill("E7ECF5")))
db.ws.conditional_formatting.add("T12:U15", FormulaRule(formula=['T12="No"'], font=Font(name="Arial", color="9C0006", bold=True)))
db.put(16, 2, "Shaded row: recommended option. Hurdle and scores follow the settings on Toggles.", "note")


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


BAND = [(18, "Economics"), (35, "What drives the answer"), (52, "Process design"), (69, "Operability")]
for r_, t_ in BAND:
    db.section(r_, t_, 2, 25)
CH_ROW = {k_: r_ + 1 for k_, r_ in zip(("econ", "drive", "proc", "op"), (18, 35, 52, 69))}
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
c8.add_data(Reference(mc.ws, min_col=10, min_row=HIST[0], max_row=HIST[1]), titles_from_data=False)
c8.set_categories(Reference(mc.ws, min_col=9, min_row=HIST[0], max_row=HIST[1]))
style_chart(c8, "Monte Carlo NPV distribution, runs per bin", None, "NPV, $M (upper edge of bin)")
c8.legend = None
c8.x_axis.numFmt = "0.0"
c8.x_axis.tickLblSkip = 3
c8.y_axis.numFmt = "0"
color_series(c8, ["8497B0"])
db.ws.add_chart(c8, f"N{CH_ROW['drive']}")
# 5 composite curves
c3 = ScatterChart()
hs, cs_ = AMAP["sections"]["compHot"], AMAP["sections"]["compCold"]
for sec, lab in [(hs, "Hot composite"), (cs_, "Cold composite")]:
    xs = Reference(ap.ws, min_col=sec["col"], min_row=sec["row"], max_row=sec["row"] + sec["n"] - 1)
    ys = Reference(ap.ws, min_col=sec["col"] + 1, min_row=sec["row"], max_row=sec["row"] + sec["n"] - 1)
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
tc = AMAP["sections"]["tac"]
for j, lab in [(6, "Annualised capital"), (7, "Energy"), (8, "Total")]:
    s7 = Series(Reference(ap.ws, min_col=tc["col"] + j, min_row=tc["row"], max_row=tc["row"] + tc["n"] - 1), Reference(ap.ws, min_col=tc["col"], min_row=tc["row"], max_row=tc["row"] + tc["n"] - 1), title=lab)
    s7.marker.symbol = "none"
    c7.series.append(s7)
style_chart(c7, "Total annualised cost against ΔTmin, $k/yr", None, "ΔTmin, °C")
c7.y_axis.numFmt = '$#,##0,"k"'
c7.x_axis.scaling.min = 0
c7.x_axis.scaling.max = 40
c7.x_axis.majorUnit = 5
c7.x_axis.numFmt = "0"
color_series(c7, ["A6A6A6", "8497B0", "1F3864"], line=True)
db.ws.add_chart(c7, f"N{CH_ROW['proc']}")
# 7 trip
c5 = ScatterChart()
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
for r_ in range(17, 86):
    if db.ws.row_dimensions[r_].height is None:
        db.ws.row_dimensions[r_].height = 15
for r_, _ in BAND:
    db.ws.row_dimensions[r_].height = 16
    db.ws.row_dimensions[r_ - 1].height = 8
db.print_setup("A1:Z85")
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
cx.add_data(Reference(xg.ws, min_col=4, max_col=7, min_row=XG["fired"], max_row=XG["loop"]), from_rows=True, titles_from_data=False)
cx.set_categories(Reference(xg.ws, min_col=4, max_col=7, min_row=XB0 - 1))
for i_, (k_, lab) in enumerate(XPL):
    cx.series[i_].tx = SeriesLabel(v=lab)
style_chart(cx, "Exergy lost by place, kW", w=22.6, h=8.5, legend="b")
color_series(cx, ["1F3864", "BFBFBF", "8497B0", "D6DCE4", "595959", "A6A6A6"])
cx.y_axis.numFmt = "#,##0"
cx.x_axis.delete = False
cx.y_axis.delete = False
xg.ws.add_chart(cx, f"B{XG_CHART_ROW}")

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
t_ = cv.put(3, 4, "Integrated economic and operability model  |  CHE 482 Individual Project, University of Waterloo", "white", size=9)
t_.font = font("D6DCE4", False, 9)
t_.alignment = Alignment(vertical="center")
lab = cv.put(2, 7, "Model checks", "white", size=9)
lab.font = font("C9D3E6", True, 9)
lab.alignment = Alignment(horizontal="right", vertical="center")
bd = cv.put(2, 8, '=IF(Checks_Failing=0,"OK: all checks pass","ERROR: "&Checks_Failing&" failing")', "white", bold=True, size=9)
bd.alignment = Alignment(horizontal="center", vertical="center")
cv.ws.conditional_formatting.add("H2", FormulaRule(formula=["Checks_Failing=0"], font=Font(name="Arial", color="006100", bold=True), fill=fill("C6EFCE")))
cv.ws.conditional_formatting.add("H2", FormulaRule(formula=["Checks_Failing<>0"], font=Font(name="Arial", color="9C0006", bold=True), fill=fill("FFC7CE")))
TEMPLATE_DATE = "27 Nov 2026"
cv.section(7, "Model summary", 3, 4)
summ = [("Last updated", TEMPLATE_DATE, True),
        ("Status", '=IF(Checks_Failing=0,"OK: all checks pass","ERROR: "&Checks_Failing&" checks failing")', True),
        ("Live case", "=Live_Case_Name", False),
        ("Recommended option", "=Recommended", True),
        ("S2 after-tax NPV, live case", "=" + CF["S2"]["npv"], False),
        ("Prepared by", "Trevor van den Heuvel", False),
        ("Advisor", "Prof. Nasser Abukhdeir", False),
        ("Course", "CHE 482, University of Waterloo", False),
        ("Source of the case", f'="Heat Recovery app "&IF(LEN({A("appVersion")})>0,{A("appVersion")},"1.6")', False),
        ("Case data", f'=IF(LEN({A("exported")})>0,"Exported from the app, "&{A("exported")},"App base case, built into the template")', False)]
for i, (lab_, f_, b_) in enumerate(summ):
    rr = 8 + i
    cv.put(rr, 3, lab_, "label", bold=True)
    c_ = cv.put(rr, 4, f_, "calc", "usdm" if "NPV" in lab_ else None, bold=b_)
    c_.alignment = Alignment(horizontal="left")
    for cc in (3, 4):
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=thin)
cv.ws.conditional_formatting.add("D9", FormulaRule(formula=["Checks_Failing=0"], font=Font(name="Arial", color="006100", bold=True)))
cv.ws.conditional_formatting.add("D9", FormulaRule(formula=["Checks_Failing<>0"], font=Font(name="Arial", color="9C0006", bold=True)))
cv.section(7, "Formatting key", 6, 8)
key = [("1,234", "input", "Assumption you may change (Toggles, Inputs)"), ("1,234", "app", "Imported from the app (AppData)"),
       ("1,234", "calc", "Formula"), ("1,234", "link", "Link to another tab"), ("OK", "check", "Check passes"), ("ERROR", "check0", "Check fails")]
for i, (v, role, txt) in enumerate(key):
    rr = 8 + i
    c = cv.put(rr, 7, v, {"check": "calc", "check0": "calc"}.get(role, role), align="center")
    if role == "check":
        c.fill, c.font = fill("C6EFCE"), font("006100", True)
    if role == "check0":
        c.fill, c.font = fill("FFC7CE"), font("9C0006", True)
    cv.put(rr, 8, txt, "note")
cv.section(19, "Contents", 3, 4)
cv.heads(20, 3, ["Tab", "What it holds"])
for i, n in enumerate(ORDER[1:]):
    rr = 21 + i
    c = cv.put(rr, 3, n, "label")
    c.hyperlink = f"#'{n}'!A1"
    c.font = font("1F3864", True, 9, underline="single")
    cv.put(rr, 4, DESC[n], "note")
    for cc in (3, 4):
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
cv.section(15, "Macros (buttons on Toggles and Dashboard)", 6, 8)
macros = [("Run scenarios", "Cases 1 to 7; NPV, IRR and payback to Roll-Up"), ("Run Monte Carlo", "Triangular draws; results on MC"),
          ("Run operating cases", "All 12 operating cases to Operability"), ("Solve breakevens", "Gas price and capital for zero NPV (Goal Seek)"),
          ("Solve hurdle capital", "Capital at which IRR equals the hurdle"), ("Snapshot outputs", "Adds the live results to the log on Roll-Up"),
          ("Next / previous case", "Steps the live case through cases 1 to 7"), ("Expand / collapse", "Opens or closes the grouped detail rows"),
          ("Lock / unlock model", "Protects formulas; blue inputs stay editable"), ("Check model", "Recalculates; jumps to the first failing check"),
          ("Reset toggles", "Case 1, default switches, overrides cleared"), ("Export PDF pack", "Cover, Dashboard, Roll-Up, Sensitivity, Checks")]
for i, (m_, txt) in enumerate(macros):
    rr = 16 + i
    cv.put(rr, 7, m_, "label", bold=True)
    cv.put(rr, 8, txt, "note")
    for cc in (7, 8):
        cv.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
cv.section(29, "Go to", 6, 8)
COVER_BTN_ROW = 30
cv.section(41, "Notes", 3, 8)
notes = ["Capital is an AACE Class 5 estimate (−30 %/+50 %): use it to rank options, not to sanction spend.",
         "AppData is the only tab with typed-in numbers; it comes from the Heat Recovery app. Case 1 reconciles to the app to the dollar (Checks).",
         "Macros need Enable Content. If Excel blocks them on a downloaded copy: right-click the file, Properties, tick Unblock.",
         "Prepared for CHE 482 advisor review. Figures are screening estimates for a representative plant, not a specific facility."]
for i, t in enumerate(notes):
    rr = 42 + i
    c = cv.put(rr, 3, t, "note")
    cv.ws.merge_cells(start_row=rr, start_column=3, end_row=rr, end_column=8)
    cv.ws.row_dimensions[rr].height = 14
cv.ws.sheet_view.zoomScale = 100
cv.print_setup("A1:I46", landscape=True, titles=False)
cv.ws.page_setup.fitToHeight = 1

# print areas and sheet order
for n in ORDER:
    if n not in ("Dashboard", "Cover"):
        S[n].print_setup()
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
for c, w in zip("BCDEFG", [18, 30, 70, 12, 12, 12]):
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
nm_.put(r_, 2, "Tags are assigned by the app's network synthesis, so E-01 in S1 and E-01 in S2 can be different exchangers. Network and AppData list each one.", "note")
NOM_LAST = r_
nm_.print_setup(f"A1:H{NOM_LAST}", landscape=False)

# hide everything outside each model area
EXTENT = {"Dashboard": (85, 26), "Cover": (46, 9)}
for n in ORDER:
    S[n].finish(*EXTENT.get(n, (None, None)))
# code names for VBA
for i, n in enumerate(ORDER):
    S[n].ws.sheet_properties.codeName = "sh" + n.replace("-", "").replace("_", "")
wb.save(OUT)
AMAP["appSheet"] = None
AMAP["mcSheet"] = None
AMAP["sheets"] = ORDER
AMAP["names"] = NAMES
AMAP["scn"] = {"row": SCN0, "cases": CASES}
AMAP["op"] = {"matrixRow": OPMX}
AMAP["swform"] = SWFORM
AMAP["coverBtnRow"] = COVER_BTN_ROW
AMAP["tripDefault"] = K["TRIP_MODES"]["pilot"]["label"]
AMAP["appFoulingRef"] = A("fouling")
json.dump(AMAP, open(MAPOUT, "w"), indent=1)
print("built", OUT)
