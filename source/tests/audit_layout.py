"""Finds numbers too wide for their column (Excel shows ###) and text that is cut off by the next cell.

    python3 tests/audit_layout.py excel/out/model.xlsx
"""
import re, sys
from pathlib import Path
import openpyxl
from openpyxl.utils import get_column_letter as CL
from PIL import ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "excel"))
from calcbook import Book

FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"      # same widths as Arial
cache = {}


def px(text, size, bold, italic):
    text = max(text.replace("\r", "").split("\n"), key=len)                # the longest line of a cell with line breaks
    k = (round(size * 4), bold, italic)
    if k not in cache:
        cache[k] = ImageFont.truetype(FONT % ("BoldItalic" if bold and italic else "Bold" if bold else "Italic" if italic else "Regular"), 100)
    return cache[k].getlength(text) / 100 * size * 96 / 72


wb = openpyxl.load_workbook(sys.argv[1])
bad = []
with Book(sys.argv[1]) as bk:
    for ws in wb:
        sh = bk.doc.Sheets.getByName(ws.title)
        maxr = 30 if ws.title in ("HX_Trials", "MC") else 40 if ws.title.startswith("Trip") else ws.max_row
        W = {}
        for c in range(1, ws.max_column + 2):
            d = ws.column_dimensions.get(CL(c))
            W[c] = 0 if d is not None and d.hidden else ((d.width if d is not None and d.width else 8.43) * 7 + 5)
        # openpyxl groups equal neighbours into one entry
        for d in ws.column_dimensions.values():
            if d.min and d.max and d.max > d.min:
                for c in range(d.min, min(d.max, ws.max_column + 1) + 1):
                    W[c] = 0 if d.hidden else d.width * 7 + 5
        merged = {}
        for m in ws.merged_cells.ranges:
            merged[(m.min_row, m.min_col)] = m
            for r in range(m.min_row, m.max_row + 1):
                for c in range(m.min_col, m.max_col + 1):
                    if (r, c) != (m.min_row, m.min_col):
                        merged[(r, c)] = None
        for r in range(1, maxr + 1):
            if ws.row_dimensions[r].hidden:
                continue
            texts = {}
            for c in range(1, ws.max_column + 1):
                if ws.cell(r, c).value is not None and merged.get((r, c), 0) is not None:
                    q = sh.getCellByPosition(c - 1, r - 1)
                    texts[c] = (q.String, q.Type.value == "VALUE" or (q.Type.value == "FORMULA" and q.FormulaResultType2 == 1))
            for c, (t, num) in texts.items():
                if not t.strip() or W.get(c, 0) == 0:
                    continue
                cell = ws.cell(r, c)
                need = px(t.strip() if num else t, cell.font.sz or 9, bool(cell.font.b), bool(cell.font.i))
                al = cell.alignment
                m = merged.get((r, c))
                own = sum(W[k] for k in range(m.min_col, m.max_col + 1)) if m else W[c]
                if num:
                    if need > own - 3:
                        bad.append((ws.title, cell.coordinate, "number too wide", t))
                    continue
                need += (al.indent or 0) * 9 + 3
                if al.wrap_text:
                    word = max((px(w, cell.font.sz or 9, bool(cell.font.b), bool(cell.font.i)) for w in re.split(r"[ \n]", t)), default=0)
                    h = ws.row_dimensions[r].height
                    lines = max(1, -(-need // max(1, own - 4)))
                    if word > own - 2:
                        bad.append((ws.title, cell.coordinate, "word longer than the column", t))
                    elif h and lines * (cell.font.sz or 9) * 1.18 > h + 3:
                        bad.append((ws.title, cell.coordinate, f"needs {lines:.0f} lines, row is {h:.0f} pt", t))
                    continue
                room, step = own, (-1 if al.horizontal == "right" else 1)
                k = (m.max_col if m and step > 0 else c) + step
                while need > room and 1 <= k <= ws.max_column + 12 and not texts.get(k, ("",))[0].strip():
                    room += W.get(k, 64)
                    k += step
                if al.horizontal == "center":
                    room = own + 40
                if need > room:
                    bad.append((ws.title, cell.coordinate, "cut off", t))
seen = {}
for b in bad:
    seen.setdefault((b[0], b[2].split(",")[0], b[3]), b)
for b in list(seen.values())[:90]:
    print("  ", b[0], b[1], b[2], "|", b[3][:90])
print(len(bad), "findings,", len(seen), "different")
sys.exit(1 if bad else 0)
