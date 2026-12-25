"""App against workbook on nine plants from 20 to 300 MMscf/d: the workbook's own side check, S2's value, and every
size, thickness, nozzle and velocity of every exchanger.   python3 tests/compare_plants.py   (after build_app.py; needs node and LibreOffice)"""
import json, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "excel"))
from calcbook import Book

LABEL = {"ID": "Shell inside diameter", "tubes": "Tubes per shell", "pT": "Tube side, design pressure used", "pS": "Shell side, design pressure used", "tD": "Design temperature", "shell": "Shell, plate used",
         "channel": "Channel, plate used", "head": "Bonnet head, plate used", "cover": "Shell cover head, plate used", "sheet": "Tubesheet used", "baffles": "Baffles or support plates", "spacing": "Baffle or support-plate spacing",
         "gap": "Gap from each tubesheet to the first baffle", "baffleT": "Baffle thickness", "channelL": "Channel length", "coverID": "Shell cover inside diameter", "otl": "Diameter over the tubes"}
out = tempfile.mkdtemp()
subprocess.run(["node", str(HERE / "compare_plants.js"), out], check=True)
app = json.load(open(pathlib.Path(out) / "app.json"))
bad = total = 0
for size, a in app.items():
    with Book(a["file"]) as b:
        b.calc()
        diff, npv, wrong = b.get("App_Differences"), b.get("Out_NPV_S2"), b.errors()[:3] + b.failing()
        t = b.doc.Sheets.getByName("Mechanical").getCellRangeByPosition(0, 0, 11, 280).getDataArray()
    tags = next(r for r in t if r[1] == "Exchanger")
    col = {v: i for i, v in enumerate(tags) if isinstance(v, str) and v.startswith("E-")}
    row, noz = {}, ""
    for r in t:
        if isinstance(r[1], str) and r[1].startswith("Nozzle ") and ":" in r[1]:
            noz = r[1].split()[1].rstrip(":") + " "
        elif r[1]:
            row.setdefault((noz if r[1] in ("Flow", "Density", "Nominal pipe size", "Velocity") else "") + str(r[1]), r)
    n = 0
    for tag, vals in a["rows"].items():
        for k, v in vals.items():
            x = row[LABEL.get(k, k)][col[tag]]
            total += 1
            if not isinstance(x, float) or abs(x - v) > 1e-3 * max(1, abs(v)):
                n += 1
                print(f"   {size} MMscf/d {tag} {k}: app {v}, workbook {x}")
    ok = not n and not diff and not wrong and abs(npv - a["npv"]) < 1
    bad += not ok
    print("PASS" if ok else "FAIL", f" {size} MMscf/d: side check {diff:.0f} different, mechanical values {n} different, S2 NPV {npv:,.0f}", wrong or "")
print(f"{total} mechanical values compared, {bad} plants failed")
sys.exit(1 if bad else 0)
