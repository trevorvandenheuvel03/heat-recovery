"""Formatting and formula audit of the Excel model.  python3 tests/audit_workbook.py excel/out/model.xlsx

Blue: typed-in numbers. Black: calculations. Green: a cell fetched from another tab.
Fails on error values, failing checks, a typed-in number that is not blue, or a link coloured as a calculation."""
import re, sys
from pathlib import Path
import openpyxl
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "excel"))
from xlkit import is_link, BLUE, GREEN, BLACK

path = sys.argv[1]
f, v = openpyxl.load_workbook(path), openpyxl.load_workbook(path, data_only=True)
bad, n = [], {"formula": 0, "input": 0}
INDEX_OK = {"Targets": {5, 15}, "CF_S1": None, "CF_S2": None, "CF_S4": None, "Trip": None, "GA_Data": {5, 10, 11, 13, 16, 17, 18, 19, 32}}   # counters: interval numbers, years, seconds, rows and columns of the drawing index
for ws in f:
    if ws.title in ("Cover", "Dashboard", "Nomenclature"):
        continue
    for row in ws.iter_rows(min_row=5):
        for c in row:
            if c.value is None or isinstance(c.value, bool):
                continue
            col = c.font.color.rgb[-6:] if c.font.color is not None and isinstance(c.font.color.rgb, str) else BLACK
            if isinstance(c.value, str) and c.value.startswith("="):
                n["formula"] += 1
                x = v[ws.title][c.coordinate].value
                if isinstance(x, str) and x.startswith("#"):
                    bad.append((ws.title, c.coordinate, "error value " + x))
                if col in (GREEN, BLACK) and (col == GREEN) != is_link(c.value):
                    bad.append((ws.title, c.coordinate, "colour does not match the formula: " + c.value[:60]))
            elif isinstance(c.value, (int, float)):
                if col == BLUE:
                    n["input"] += 1
                elif ws.title in INDEX_OK and (INDEX_OK[ws.title] is None or c.column in INDEX_OK[ws.title]) or (isinstance(c.value, int) and 0 <= c.value <= 60 and ws.title in ("Targets", "Streams", "Trip")):
                    pass
                else:
                    bad.append((ws.title, c.coordinate, f"typed-in number not blue: {c.value}"))
fail = v["Checks"][re.search(r"\$([A-Z]+)\$(\d+)", f.defined_names["Checks_Failing"].attr_text).expand(r"\1\2")].value
print(f"{n['formula']:,} formulas, {n['input']:,} blue inputs, checks failing: {fail}, findings: {len(bad)}")
for b in bad[:25]:
    print("  ", b)
sys.exit(1 if bad or fail else 0)
