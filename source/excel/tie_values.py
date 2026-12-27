"""Reads about 500 calculated cells of the workbook for nine plants and stores them for the app's Excel tie-out.
   python3 excel/tie_values.py     (after build_app.py has made excel/out; needs node and LibreOffice; about five minutes)
The workbook of each plant is the one the app exports. LibreOffice works it out from its own formulas; nothing here comes from the app.
Writes src/assets/excel_tie.json: items [key, group, label, unit, "Sheet!Cell", decimals], vals [one list per plant]."""
import json, pathlib, subprocess, sys, tempfile
from datetime import date

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from calcbook import Book

SID = ["H1", "H2", "H3", "H4", "H5", "H6", "C1", "C2", "C3", "C4", "C5"]
OPT = [("A", "Today", "D", "I", "G", None), ("S4", "S4", "E", "J", "H", "D"), ("S1", "S1", "F", "K", "I", "E"), ("S2", "S2", "G", "L", "J", "F")]   # columns on Options Summary, scores, Exergy, Capital Cost
I = []
add = lambda key, group, label, unit, sheet, cell, dp=2: I.append([key, group, label, unit, f"{sheet}!{cell}", dp])

for i, s in enumerate(SID):
    r = 28 + i
    for c, k, n, u, dp in (("D", "ts", "supply", "°C", 1), ("E", "tt", "target", "°C", 1), ("F", "cp", "CP", "kW/K", 3), ("K", "q", "heat load", "kW", 1)):
        add(f"s.{s}.{k}", "Stream data", f"{s} {n}", u, "Stream Table", f"{c}{r}", dp)
for col, t, n in (("E", "p", "process streams"), ("O", "a", "with exhaust")):
    for r, k, x, u in ((55, "qh", "Minimum fired heat", "kW"), (56, "qc", "Minimum cooling", "kW"), (60, "ph", "Pinch, hot side", "°C"), (61, "pc", "Pinch, cold side", "°C")):
        add(f"t.{t}.{k}", "Energy targets", f"{x}, {n}", u, "Pinch Targets", f"{col}{r}", 1)
for o, n, c, sc, xc, cc in OPT:
    for r, k, x, u, dp in ((7, "fh", "fired heat", "MW", 4), (12, "co2", "CO₂e avoided, year 1", "kt/yr", 3), (13, "capex", "capital", "$", 0), (14, "sav", "savings, year 1", "$/yr", 0), (15, "npv", "after-tax NPV", "$", 0),
                           (16, "irr", "IRR", "", 4), (17, "pb", "payback", "yr", 3), (18, "low", "NPV at half prices", "$", 0), (20, "units", "new units", "", 0)):
        add(f"o.{o}.{k}", "Options", f"{n}, {x}", u, "Options Summary", f"{c}{r}", dp)
    for r, k, x in ((33, "npv", "NPV"), (34, "co2", "CO₂e"), (35, "capex", "capital"), (36, "payback", "payback"), (37, "units", "new units"), (38, "robust", "half prices"), (39, "total", "weighted")):
        add(f"m.{o}.{k}", "Decision matrix", f"{n}, score: {x}", "", "Options Summary", f"{sc}{r}", 4)
    for r, k, x in ((7, "fired", "lost in the fired heaters"), (8, "stack", "lost up the stack"), (9, "air", "lost in the air coolers"), (10, "rec", "lost in the recovery exchangers"), (11, "loop", "lost in the oil loop"), (12, "lost", "lost in total"), (13, "fuel", "fuel burned"), (19, "psi", "second-law efficiency")):
        add(f"x.{o}.{k}", "Exergy", f"{n}, exergy {x}" if k != "psi" else f"{n}, {x}", "" if k == "psi" else "kW", "Exergy", f"{xc}{r}", 4 if k == "psi" else 1)
    if cc:
        for r, k, x in ((11, "equip", "equipment"), (12, "inst", "installation"), (13, "cont", "contingency"), (17, "cap", "capital")):
            add(f"c.{o}.{k}", "Capital cost", f"{n}, {x}", "$", "Capital Cost", f"{cc}{r}", 0)
for r, k, x in ((8, "users", "Loop exchangers"), (9, "pump", "Oil pump"), (10, "allow", "Piping, tank, oil and controls")):
    add(f"c.S2.{k}", "Capital cost", f"S2, {x.lower()}", "$", "Capital Cost", f"F{r}", 0)
HOL = [(8, "ret", "Oil return", "°C", 1), (14, "Q", "Loop duty", "kW", 1), (17, "exOut", "Exhaust leaving the coil", "°C", 2), (34, "uW", "WHRU U design, bare tube", "kW/m²·K", 5), (37, "lmW", "WHRU LMTD", "°C", 2), (38, "aW", "WHRU area, bare tube", "m²", 2), (40, "film", "Oil film at the hottest tube", "°C", 2), (41, "mOil", "Oil flow", "kg/s", 3), (42, "m3h", "Oil circulation", "m³/h", 2), (43, "pump", "Pump power", "kW", 3),
       (44, "cW", "WHRU cost", "$", 0), (47, "equip", "Loop equipment cost", "$", 0), (58, "flux", "Peak heat flux, amine reboiler", "kW/m²", 3), (60, "wall", "Tube wall on the amine side", "°C", 2), (72, "Re", "Exhaust Reynolds number", "", 0), (75, "ho", "Exhaust film coefficient", "W/m²·K", 2), (81, "etaF", "Fin efficiency", "", 4), (83, "uO", "U on the finned surface", "W/m²·K", 3), (84, "aReq", "Finned surface needed", "m²", 1),
       (87, "nT", "Coil tubes per row", "", 0), (88, "L", "Coil tube length", "m", 4), (89, "rows", "Coil rows", "", 0), (90, "area", "Finned surface installed", "m²", 1), (92, "dpCoil", "Coil pressure drop, exhaust", "kPa", 4), (93, "dp", "Exhaust pressure drop with ducts", "kPa", 4)]
for r, k, x, u, dp in HOL:
    add(f"l.{k}", "Oil loop and coil", x, u, "Hot Oil Loop", f"{'C' if r in (58, 60) else 'D'}{r}", dp)
for r, k, x, u, dp in ((96, "i0", "WHRU coil drop, oil side", "kPa", 3), (97, "i1", "E-01 drop, oil side", "kPa", 3), (98, "i2", "TV-102 drop", "kPa", 3), (99, "i3", "FE-101 permanent loss", "kPa", 3), (101, "i5", "Piping and fittings drop", "kPa", 3), (102, "total", "Loop pressure drop", "kPa", 3), (108, "p0", "Pressure, return header", "kPag", 2), (109, "p1", "Pressure, pump suction", "kPag", 2), (110, "p2", "Pressure, pump outlet", "kPag", 2),
                       (111, "p3", "Pressure, WHRU inlet", "kPag", 2), (112, "p4", "Pressure, WHRU outlet", "kPag", 2), (113, "p5", "Pressure, E-01 inlet", "kPag", 2), (114, "p6", "Pressure, E-01 outlet", "kPag", 2), (121, "head", "Pump head", "m", 3), (122, "shaft", "Pump shaft power", "kW", 3), (128, "suct", "Suction losses", "kPa", 3), (129, "npsha", "NPSH available", "m", 3), (134, "vPipe", "Oil in the pipes", "m³", 3), (135, "vCoil", "Oil in the coil", "m³", 4),
                       (136, "vE1", "Oil in E-01", "m³", 4), (140, "dV", "Oil expansion", "m³", 4), (141, "need", "TK-01 volume needed", "m³", 4), (144, "vol", "TK-01 volume", "m³", 4), (146, "tNeed", "TK-01 wall needed", "mm", 3), (150, "metal", "Metal heat capacity multiplier", "", 4), (164, "stress", "Bending stress, longest span", "MPa", 3), (165, "sag", "Sag, longest span", "mm", 3), (178, "drive", "Reboiler driving head", "kPa", 3), (179, "loss", "Reboiler circuit losses", "kPa", 3),
                       (193, "duct", "Duct loss less draught", "Pa", 1), (198, "byp", "E-03 bypass share", "", 4), (201, "kv103", "TV-103 Kv", "m³/h", 2)):
    add(f"p.{k}", "Hydraulics", x, u, "Piping", f"C{r}", dp)
add("p.auth", "Hydraulics", "TV-102 authority", "", "Piping", "C18", 4)
LINES = ["HO-101", "HO-102", "HO-103", "HO-104", "HO-105A", "HO-105B", "HO-106", "HO-107", "HO-108", "HO-109"]
for r, k, x, u, dp in ((30, "fuel", "Fuel gas savings", "$", 0), (31, "carb", "Carbon savings", "$", 0), (32, "pow", "Electricity savings", "$", 0), (35, "om", "Operating and maintenance", "$", 0), (39, "tax", "Income tax", "$", 0), (43, "fcf", "Free cash flow", "$", 0)):
    add(f"d.{k}", "Cash flow, S2", f"{x}, 20-year total", u, "DCF", f"D{r}", dp)
for r, k, x in ((76, "pvFuel", "PV of fuel savings"), (77, "pvCarbon", "PV of carbon savings"), (78, "pvPower", "PV of electricity savings")):
    add(f"d.{k}", "Cash flow, S2", x, "$", "DCF", f"D{r}", 0)
for y in range(0, 21):
    c = "FGHIJKLMNOPQRSTUVWXYZ"[y]
    add(f"d.y{y}", "Cash flow, S2", f"Free cash flow, {2026 + y}", "$", "DCF", f"{c}43", 0)
for r, k, x, u, dp in ((6, "min", "Turbine trip, lowest reboiler duty", "", 4), (7, "t95", "Turbine trip, time below 95 %", "s", 0), (10, "under", "Turbine trip, amine under-stripped", "m³", 3), (12, "cost", "Turbine trip, standby cost", "$/yr", 0)):
    add(f"r.{k}", "Turbine trip", x, u, "Turbine Trip", f"H{r}", dp)

# exchangers of S2: the column on Data Sheets and Mechanical depends on the network of the plant, so it is looked up by the two streams
DS = [(19, "q", "duty", "kW", 1, 1), (20, "hi", "hot side in", "°C", 2, 1), (21, "ho", "hot side out", "°C", 2, 1), (22, "ci", "cold side in", "°C", 2, 1), (23, "co", "cold side out", "°C", 2, 1), (37, "lm", "LMTD", "°C", 3, 1), (42, "F", "F correction", "", 4, 1), (46, "ud", "U design", "W/m²·K", 2, 1000), (47, "aReq", "area needed", "m²", 2, 1), (51, "sid", "shell diameter", "in.", 2, 1),
      (52, "nt", "tubes per shell", "", 0, 1), (53, "aInst", "area installed", "m²", 2, 1), (66, "vt", "tube side velocity", "m/s", 4, 1), (67, "ret", "tube side Reynolds number", "", 0, 1), (71, "ht", "tube side film coefficient", "W/m²·K", 2, 1000), (72, "dpt", "tube side drop", "kPa", 3, 1), (83, "vs", "shell side velocity", "m/s", 4, 1), (86, "hs", "shell side film coefficient", "W/m²·K", 2, 1000), (88, "dps", "shell side drop", "kPa", 3, 1), (94, "aRated", "area at the calculated U", "m²", 2, 1), (102, "cost", "cost if bought new", "$", 0, 1)]
ME = [(33, "pT", "tube side design pressure", "kPag", 0), (34, "pS", "shell side design pressure", "kPag", 0), (35, "tD", "design temperature", "°C", 0), (43, "shell", "shell plate", "mm", 1), (45, "chan", "channel plate", "mm", 1), (54, "sheet", "tubesheet", "mm", 0), (58, "nB", "baffles", "", 0), (69, "nS1", "nozzle S1, NPS", "in.", 0), (78, "nS2", "nozzle S2, NPS", "in.", 0), (96, "nT1", "nozzle T1, NPS", "in.", 0), (105, "nT2", "nozzle T2, NPS", "in.", 0), (136, "len", "overall length", "mm", 1)]
PAIRS = [("H6", "C2", "E-01"), ("H3", "C1", "E-02"), ("H1", "C5", "E-03"), ("H5", "C3", "E-04")]
XI = []
for h, c, tag in PAIRS:
    for r, k, x, u, dp, mult in DS:
        XI.append((f"e.{h}{c}.{k}", "Exchangers", f"{tag}, {x}", u, "Data Sheets", r, dp, mult, h, c))
    for r, k, x, u, dp in ME:
        XI.append((f"e.{h}{c}.{k}", "Mechanical", f"{tag}, {x}", u, "Mechanical", r, dp, 1, h, c))
LI = [(l, c, k, x, u, dp) for l in LINES + ["AM-101", "AM-102", "AM-103", "AM-103a", "AM-103b", "AM-104", "AM-104a", "AM-104b", "NG-101", "NG-102", "NG-103", "NG-104", "NG-105"] for c, k, x, u, dp in (("S", "v", "velocity", "m/s", 4), ("V", "dp", "pressure drop", "kPa", 4), ("W", "rv2", "ρv²", "kg/m·s²", 1), ("AC", "tMin", "wall needed", "mm", 3), ("AF", "qLoss", "heat loss", "kW", 3))]


def main():
    out = tempfile.mkdtemp()
    subprocess.run(["node", str(HERE.parent / "tests" / "compare_plants.js"), out], check=True)
    app = json.load(open(pathlib.Path(out) / "app.json"))
    cases, vals, items, refs = [], [], None, []
    acid = {100: 2, 20: 2, 40: 6, 60: 2, 80: 3, 150: 1, 200: 2, 250: 0.5, 300: 2}
    for size, a in app.items():
        with Book(a["file"]) as b:
            b.calc()
            num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
            it, vs = [list(x) for x in I], [num(b.get(x[4])) for x in I]
            col = {}
            for c in "DEFGHI":
                h, k = b.get(f"Data Sheets!{c}11"), b.get(f"Data Sheets!{c}13")
                if h and k:
                    col[(h, k)] = c
            for key, g, lab, u, sh, r, dp, mult, h, k in XI:
                c = col.get((h, k))
                v = num(b.get(f"{sh}!{c}{r}")) if c else None
                it.append([key, g, lab, u, f"{sh}!{c or '-'}{r}", dp])
                vs.append(None if v is None else v * mult)
            rows = {}
            for r in range(56, 80):
                t = b.get(f"Piping!B{r}")
                if isinstance(t, str) and t[:2] in ("HO", "AM", "NG"):
                    rows[t.split()[0]] = r
            for l, c, k, x, u, dp in LI:
                r = rows.get(l)
                it.append([f"n.{l}.{k}", "Line list", f"{l}, {x}", u, f"Piping!{c}{r or '-'}", dp])
                vs.append(num(b.get(f"Piping!{c}{r}")) if r else None)
        cases.append([int(size), acid[int(size)]])
        if items is None:
            items = it
        refs.append({str(i): x[4] for i, (x, y) in enumerate(zip(it, items)) if x[4] != y[4]})
        vals.append([None if v is None else float(f"{v:.10g}") for v in vs])
        print(size, "MMscf/d:", sum(v is not None for v in vs), "values read", flush=True)
    (HERE.parent / "src" / "assets" / "excel_tie.json").write_text(json.dumps({"made": date.today().isoformat(), "cases": cases, "items": items, "refs": refs, "vals": vals}, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    main()
