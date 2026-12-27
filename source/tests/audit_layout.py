"""Finds numbers too wide for their column (Excel shows ###), text that is cut off by the next cell,
and charts or pictures that sit on hidden rows, on filled cells or on each other.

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
        maxr = 30 if ws.title in ("Sizing Trials", "Monte Carlo") else 40 if ws.title.startswith("Turbine Trip") else ws.max_row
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

# charts and pictures: a chart over hidden rows is squeezed flat, one over filled cells hides them
def covers(ws, d):
    """Rows and columns covered: (first row, last row, first column, last column), and whether it was squeezed."""
    a = d.anchor
    if not (hasattr(a, "_from") and hasattr(a, "ext")):
        return None
    chart = hasattr(d, "plot_area")
    wide, tall = a.ext.width / 9525, a.ext.height / 12700
    r, left, squeezed = a._from.row + 1, a._from.rowOff / 12700 + tall, False
    r0 = r
    while left > 1:
        x = ws.row_dimensions.get(r)
        h = 0 if x is not None and x.hidden else x.height if x is not None and x.height else None
        if h is None:                                                     # no height of its own: hidden with the unused rows
            squeezed = ws.sheet_format.zeroHeight
            h = 13.5
        left -= h
        r += 1
    c, left = a._from.col + 1, a._from.colOff / 9525 + wide
    c0 = c
    while left > 1:
        left -= COLS.get(c, 64)
        c += 1
    return r0, r - 1, c0, c - 1, squeezed


for ws in wb:
    COLS = {}
    for k, d in ws.column_dimensions.items():
        lo = d.min or openpyxl.utils.column_index_from_string(k)
        for c in range(lo, min(d.max or lo, 200) + 1):
            COLS[c] = 0 if d.hidden else (d.width or 8.43) * 7 + 5
    boxes = []
    for d in list(ws._charts) + list(ws._images):
        q = covers(ws, d)
        if q is None:
            continue
        r0, r1, c0, c1, squeezed = q
        what = f"{CL(c0)}{r0}:{CL(c1)}{r1}"
        if squeezed:
            bad.append((ws.title, what, "chart runs into hidden rows", ""))
        hit = [ws.cell(r, c).coordinate for r in range(r0, r1) if not ws.row_dimensions[r].hidden for c in range(c0, c1) if ws.cell(r, c).value is not None and COLS.get(c, 64)]
        if hit:
            bad.append((ws.title, what, "chart covers filled cells", " ".join(hit[:6])))
        for o in boxes:
            if r0 < o[1] and o[0] < r1 and c0 < o[3] and o[2] < c1:
                bad.append((ws.title, what, "charts overlap", str(o)))
        boxes.append((r0, r1, c0, c1))

seen = {}
for b in bad:
    seen.setdefault((b[0], b[2].split(",")[0], b[3]), b)
for b in list(seen.values())[:90]:
    print("  ", b[0], b[1], b[2], "|", b[3][:90])
print(len(bad), "findings,", len(seen), "different")
sys.exit(1 if bad else 0)
