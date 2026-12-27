"""Turns every switch and moves every plant driver of the workbook, and reports formula errors and failing checks.

    python3 tests/stress_workbook.py excel/out/model.xlsx
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "excel"))
from calcbook import Book

SWITCH = {"SwIn_Carbon": ["Off"], "SwIn_Tax": ["Off"], "SwIn_Fouling": ["Off"], "SwIn_Pump": ["Off"], "SwIn_MidYear": ["On"], "SwIn_CarbonPath": ["Frozen", "Accelerated"], "SwIn_Dep": ["CCA Class 43.1"], "In_Delay": [1, 2],
          "Sel_Option": ["S1", "S4"], "Sel_Pipe": ["Sized for live case"], "Sel_Loop": ["From the layout"], "Sel_OpOption": ["S1"], "Sel_Units": ["BOE"], "Op_Throughput": [0.75, 0.5], "Op_Season": ["Summer"], "Op_Condition": ["Clean"], "Trip_Mode": None}
DRIVER = {"Plant size": [20, 60, 150, 300], "Acid gas": [0.005, 0.01, 0.04, 0.08], "Winter inlet heater": [0], "Heating season": [0, 100], "Minimum approach": [5, 15, 20, 30], "Exhaust stack": [120, 200], "Hot-oil supply": [150, 180, 200],
          "S4 cut": [0, 25], "Gas price, AECO": [0, 8], "Utilization": [0.5, 1], "Discount": [0, 0.2], "Project life": [5, 25], "Capital": [0.5, 2]}
with Book(sys.argv[1]) as b:
    n = 0

    def look(label):
        global n
        b.calc()
        e, f = b.errors(), b.failing()
        n += bool(e)
        print(f"{label:46s} errors {len(e)} {e[:4]}  failing {f}  S1 {b.get('Out_NPV_S1')/1e6:.2f}  S2 {b.get('Out_NPV_S2')/1e6:.2f}  S4 {b.get('Out_NPV_S4')/1e6:.2f}  {b.get('Recommended')}", flush=True)

    look("base")
    trip = [b.get(f"Assumptions!B{r}") for r in range(1, 300)]
    i0 = trip.index("Turbine-Trip Backup Modes") + 2
    modes = [t for t in trip[i0:trip.index(None, i0)] if not t.startswith("Delay")]
    for k, vals in SWITCH.items():
        keep = b.get(k)
        vals = vals or modes
        for v in vals:
            b.put(k, v)
            look(f"{k} = {v}")
        b.put(k, keep)
    rows = {}
    r0 = b.cell("Case_First").CellAddress.Row + 2                          # inputs of case 1 sit under its name, in column E
    for r in range(r0, r0 + 18):
        t = b.get(f"Inputs!B{r}")
        if t:
            rows[t] = r
    for k, vals in DRIVER.items():
        r = next(rows[t] for t in rows if t.startswith(k))
        keep, unit = b.get(f"Inputs!E{r}"), b.get(f"Inputs!C{r}")
        for v in vals:
            b.put(f"Inputs!E{r}", v * 100 if k == "Acid gas" and keep >= 0.5 else v)
            look(f"{k} = {b.get(f'Inputs!E{r}')} {unit}")
        b.put(f"Inputs!E{r}", keep)
    look("back to base")
    print("cases with formula errors:", n)
