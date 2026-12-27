"""Formatting kit for the heat-recovery Excel model (bank-style conventions)."""
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment, Protection
import math
import re
from openpyxl.utils import column_index_from_string, get_column_letter as CL
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.pagebreak import Break
from openpyxl.formatting.rule import FormulaRule, CellIsRule, ColorScaleRule

FONT = "Arial"
MODEL_NAME = "Heat Recovery Retrofit: Sour-Gas Plant"
LEFT_HEADS = {"Supply → target, °C", "Note", "Notes", "Basis", "Source or basis", "What it holds", "Better when", "Outcome", "Method and reference", "Service", "Hot stream", "Cold stream", "Hot streams giving heat", "Cold streams taking heat",
              "Type", "Hot", "Cold", "Status", "ID", "Key", "Name", "Pair", "Option", "Place", "Kind", "Mode", "Label", "Reason", "Handle", "Controlled variable", "Meaning", "What it is", "What it does", "Stream",
              "Status (app)", "Status (Excel)", "Bypass size", "Season", "Condition", "High-pressure side", "Low-pressure side", "Leaves hot stream in intervals", "Enters cold stream in intervals", "Exchanger", "Criterion", "What sets the duty", "Hot stream name", "Cold stream name", "Why this pair", "Item"}
FILL_OUT = "D9E1F2"
NAVY, NAVY2, GOLD, GREY, LGREY = "1F3864", "2F4F7F", "D9D9D9", "7F7F7F", "F2F2F2"
SECTION, SOFT, TINT = "D9D9D9", "C9D3E6", "E7ECF5"   # navy and light-grey scheme
BLUE, GREEN, BLACK, RED, WHITE = "0000FF", "008000", "000000", "C00000", "FFFFFF"
FILL_IN, FILL_APP, FILL_KEY = "FFFFCC", "E7ECF5", "D9D9D9"      # inputs are blue on pale yellow, as on a bank model
FILL_MACRO = "F2F2F2"                                            # numbers a macro has written: do not type over them
TOP = (30, 20, 16, 18)                                           # heights of rows 1 to 4 on every tab, in points
TABS = {}                                                        # one plain line per tab, filled in by build_model.py


def code_name(n):
    """Name of a tab inside the macro project: letters and digits only, dividers apart from the tabs they announce."""
    return ("div" if n.endswith(">>") else "sh") + re.sub(r"[^A-Za-z0-9]", "", n)

F = {
    "n0": '#,##0_);(#,##0);"–"_)', "n1": '#,##0.0_);(#,##0.0);"–"_)', "n2": '#,##0.00_);(#,##0.00);"–"_)',
    "n3": '#,##0.000_);(#,##0.000);"–"_)', "n4": '0.0000_);(0.0000);"–"_)', "n5": '0.00000_);(0.00000);"–"_)',
    "usd": '$#,##0_);($#,##0);"–"_)', "k": '#,##0,_);(#,##0,);"–"_)', "usdk": '$#,##0,_);($#,##0,);"–"_)', "usdm": '$#,##0.00,,"M"_);($#,##0.00,,"M");"–"_)',
    "usd2": '$#,##0.00_);($#,##0.00);"–"_)', "pct": '0.0%_);(0.0%);"–"_)', "pct0": '0%_);(0%);"–"_)', "pct2": '0.00%_);(0.00%);"–"_)',
    "m2": '$#,##0.00,,_);($#,##0.00,,);"–"_)', "x": '0.00"x"_)', "yr": '0', "int": '0', "flag": '0', "t": '#,##0.0_);(#,##0.0);"–"_)', "gen": 'General', "txt": '@',
    "sci": '0.00E+00', "yrs": '0.0" yrs"',
}

thin = Side(style="thin", color="BFBFBF")
thick = Side(style="thin", color=BLACK)
hair = Side(style="hair", color="BFBFBF")
double = Side(style="double", color=BLACK)


def font(color=BLACK, bold=False, size=9, italic=False, underline=None):
    return Font(name=FONT, color=color, bold=bold, size=size, italic=italic, underline=underline)


def fill(c):
    return PatternFill("solid", start_color=c, end_color=c)


_REF = r"('[^']+'|[A-Za-z][A-Za-z0-9_]*)!\$?[A-Z]{1,3}\$?\d+"
_LINK = re.compile(r"^(" + _REF + r"|(Live|Sel|Out|In|SwIn)_[A-Za-z0-9_]+|Recommended|Hurdle)(&\"\")?(/1000?|/100)?$")
_WRAP = re.compile(r'^IF\([^,()]+(=|<>)\"\",\"\",(.*)\)$')


def is_link(f):
    """True when a formula only fetches one cell from another tab (green); anything that calculates is black."""
    x = f[1:]
    m = _WRAP.match(x)
    while m:
        x = m.group(2)
        m = _WRAP.match(x)
    return bool(_LINK.match(x))


SMALL = {"a", "an", "the", "of", "and", "or", "per", "with", "without", "by", "at", "to", "in", "for", "on", "from", "less", "through", "against", "across", "than"}
UNITS = {"kW", "kPa", "kPag", "mm", "kg", "kmol", "tpd", "yrs", "s", "h", "t", "x", "m", "m²", "m³", "pt", "in."}


def head_case(t):
    """Title Case for headings, the way a bank model writes them. Tags, units, numbers and anything already in capitals stay as they are."""
    if not isinstance(t, str) or t.startswith("="):
        return t
    out = []
    for i, w in enumerate(t.split(" ")):
        parts = w.split("-")
        for j, q in enumerate(parts):
            core = q.strip("(),:;")
            if core in UNITS or not core or any(ch.isdigit() for ch in core) or core != core.lower():
                continue
            if core in SMALL and (i or j):
                continue
            parts[j] = q.replace(core[0], core[0].upper(), 1)
        out.append("-".join(parts))
    return " ".join(out)


class Sheet:
    """Thin wrapper that writes cells with a role: input, app, calc, link, label, head..."""

    def __init__(self, wb, name, tab=None, widths=None, zoom=85):
        self.ws = wb.create_sheet(name)
        self.name = name
        self.starts = set()                                      # rows where a section starts: a printed page may break there
        self.ws.sheet_view.showGridLines = False
        self.ws.sheet_view.zoomScale = zoom
        if tab:
            self.ws.sheet_properties.tabColor = tab
        widths = widths or {}
        self.ws.column_dimensions["A"].width = widths.pop("A", 2.5)
        for k, v in widths.items():
            self.ws.column_dimensions[k].width = v

    def ref(self, r, c, absolute=True, sheet=True):
        a = f"${CL(c)}${r}" if absolute else f"{CL(c)}{r}"
        return f"'{self.name}'!{a}" if sheet else a

    def rng(self, r1, c1, r2, c2, sheet=True):
        a = f"${CL(c1)}${r1}:${CL(c2)}${r2}"
        return f"'{self.name}'!{a}" if sheet else a

    def put(self, r, c, v, role="calc", fmt=None, bold=False, align=None, italic=False, size=9, wrap=False, indent=0):
        cell = self.ws.cell(row=r, column=c, value=v)
        color = {"input": BLUE, "app": BLUE, "link": GREEN, "calc": BLACK, "label": BLACK, "note": GREY, "head": BLACK, "check": BLACK, "white": WHITE, "red": RED, "macro": BLUE, "const": BLUE}.get(role, BLACK)
        cell.font = font(color=color, bold=bold, size=size, italic=italic or role == "note")
        if role == "input":
            cell.fill = fill(FILL_IN)
            cell.protection = Protection(locked=False)
        elif role == "app":
            cell.fill = fill(FILL_APP)
        elif role == "macro":
            cell.fill = fill(FILL_MACRO)
            cell.protection = Protection(locked=False)
        if fmt:
            cell.number_format = F.get(fmt, fmt)
        if role == "note" and c >= 5 and not align and not indent:
            indent = 1
        cell.alignment = Alignment(horizontal=align or ("left" if indent else None), vertical="center" if not wrap else "top", wrap_text=wrap, indent=indent)      # Excel only indents a cell that is aligned
        return cell

    def title(self, text, sub=None, last_col=20, badge_col=None, units=None):
        """Header of every tab: model name, tab title, units and purpose; check badge, live case and links on the right.
        Row 4 says where the tab takes its numbers from and what it feeds, with the colour key beside it."""
        ws = self.ws
        bc = badge_col or last_col
        wide = lambda c: CL(c) in ws.column_dimensions and (ws.column_dimensions[CL(c)].width or 0) > 30
        while bc > 5 and wide(bc):                         # not over a wide notes column
            bc -= 1
        for r_, h in enumerate(TOP, 1):
            ws.row_dimensions[r_].height = h
        for c in range(1, last_col + 1):
            for r_ in (1, 2, 3):
                ws.cell(row=r_, column=c).fill = fill(NAVY)
            ws.cell(row=4, column=c).fill = fill(LGREY)
            ws.cell(row=4, column=c).border = Border(bottom=Side(style="thin", color="BFBFBF"))
        c = ws.cell(row=1, column=2, value=MODEL_NAME)
        c.font = font(WHITE, True, 14)
        c.alignment = Alignment(vertical="center")
        c = ws.cell(row=2, column=2, value=text)
        c.font = font("D6DCE4", True, 11)
        c.alignment = Alignment(vertical="center")
        line = "   ".join(t for t in ("(" + units + ")" if units else "", TABS.get(self.name) or sub) if t)
        if line:
            c = ws.cell(row=3, column=2, value=line)
            c.font = font("D6DCE4", False, 8, italic=True)
            c.alignment = Alignment(vertical="center")
        lab = ws.cell(row=1, column=bc - 1, value="Model checks")
        lab.font = font("C9D3E6", True, 8)
        lab.alignment = Alignment(horizontal="right", vertical="center")
        bd = ws.cell(row=1, column=bc, value='=IF(Checks_Failing=0,"OK","ERROR")')
        bd.font = font(WHITE, True, 9)
        bd.alignment = Alignment(horizontal="center", vertical="center")
        bd.border = Border(left=Side(style="thin", color=WHITE), right=Side(style="thin", color=WHITE), top=Side(style="thin", color=WHITE), bottom=Side(style="thin", color=WHITE))
        ref = f"{CL(bc)}1"
        ws.conditional_formatting.add(ref, FormulaRule(formula=[f'{ref}="OK"'], font=Font(name=FONT, color="006100", bold=True), fill=fill("C6EFCE")))
        ws.conditional_formatting.add(ref, FormulaRule(formula=[f'{ref}<>"OK"'], font=Font(name=FONT, color="9C0006", bold=True), fill=fill("FFC7CE")))
        lc = ws.cell(row=2, column=bc, value='="Live case:  "&Live_Case_Name')
        lc.font = font(WHITE, False, 9)
        lc.alignment = Alignment(horizontal="right", vertical="center")
        h = ws.cell(row=3, column=bc, value='=HYPERLINK("#Cover!A1","Cover")' if self.name == "Model Map" else '=HYPERLINK("#\'Model Map\'!A1","Model Map")')
        h.font = font(WHITE, False, 8, underline="single")
        h.alignment = Alignment(horizontal="right", vertical="center")
        if ws.column_dimensions[CL(bc)].width is None or ws.column_dimensions[CL(bc)].width < 9:
            ws.column_dimensions[CL(bc)].width = 9
        self.key(bc)

    def key(self, bc):
        """Colour key in row 4, in the three rightmost neighbouring columns of a sensible width."""
        ws = self.ws
        wd = lambda c: (ws.column_dimensions[CL(c)].width or 8.43) if CL(c) in ws.column_dimensions else 8.43
        for c in range(bc - 2, 3, -1):
            if all(7 <= wd(c + i) <= 26 for i in range(3)):
                break
        else:
            return
        side = Side(style="thin", color="BFBFBF")
        for i, (t, col, bg) in enumerate((("Input", BLUE, FILL_IN), ("Formula", BLACK, WHITE), ("Link", GREEN, WHITE))):
            x = ws.cell(row=4, column=c + i, value=t)
            x.font = font(col, True, 8)
            x.fill = fill(bg)
            x.alignment = Alignment(horizontal="center", vertical="center")
            x.border = Border(left=side, right=side, top=side, bottom=side)

    def strip(self, takes, feeds):
        """Row 4, left: the tabs this one reads and the tabs that read it."""
        ws = self.ws
        key = next((c for c in range(3, ws.max_column + 1) if ws.cell(row=4, column=c).value == "Input"), ws.max_column + 1)
        room = sum(ws.column_dimensions[CL(c)].width or 8.43 if CL(c) in ws.column_dimensions else 8.43 for c in range(2, key)) * 6.6 / 5.1        # characters of 8 pt text that fit before the key
        text = lambda a, b: "     ".join(x for x in ("Takes from:  " + a if a else "", "Feeds:  " + b if b else "") if x)
        full = lambda q, n: ", ".join(q[:n]) + (f" and {len(q) - n} more" if n < len(q) else "")
        na, nb = len(takes), len(feeds)
        while len(text(full(takes, na), full(feeds, nb))) > room and max(na, nb) > 2:
            na, nb = (na - 1, nb) if na >= nb else (na, nb - 1)
        t = text(full(takes, na), full(feeds, nb))
        x = self.ws.cell(row=4, column=2, value=t or None)
        x.font = font("404040", False, 8)
        x.alignment = Alignment(vertical="center")

    def years(self, r, text, c0, n, unit="", total=None, c1=2, yr=None):
        """Navy bar that is a section title and the year header in one, the way annual schedules are set out."""
        ws = self.ws
        self.section(r, text, c1, c0 + n)
        for c, v, al in ((3, unit, "left"), (4, total, "right")):
            if v:
                x = ws.cell(row=r, column=c, value=v)
                x.font = font(WHITE, True, 9)
                x.alignment = Alignment(horizontal=al, vertical="center")
        for t in range(n + 1):
            x = ws.cell(row=r, column=c0 + t, value=yr(c0 + t))
            x.font = font(WHITE, True, 9)
            x.number_format = '0"E"'
            x.alignment = Alignment(horizontal="right", vertical="center")

    def section(self, r, text, c1=2, c2=20, note=None):
        """Navy bar with white text. An x in column A lets Ctrl+Down jump from section to section."""
        self.starts.add(r)
        for c in range(c1, c2 + 1):
            self.ws.cell(row=r, column=c).fill = fill(NAVY)
        cell = self.ws.cell(row=r, column=c1, value=head_case(text))
        cell.font = font(WHITE, True, 9)
        cell.alignment = Alignment(vertical="center")
        if note:
            n = self.ws.cell(row=r, column=c2, value=note)
            n.font = font("D6DCE4", False, 8, italic=True)
            n.alignment = Alignment(horizontal="right", vertical="center")
        if c1 == 2 and r > 4:
            m = self.ws.cell(row=r, column=1, value="x")
            m.font = font("A6A6A6", False, 7)
            m.alignment = Alignment(horizontal="center", vertical="center")

    def heads(self, r, c, labels, align="right", wrap=True, height=None, num=False):
        """Column headings. The first is left-aligned unless num is set (a table of numbers only); OK sits over centred flags."""
        for i, t in enumerate(labels):
            cell = self.ws.cell(row=r, column=c + i, value=t or None)      # an empty text would stop the heading beside it from running over
            cell.font = font(BLACK, True, 8)
            left = (i == 0 and not num) or t in LEFT_HEADS
            cell.alignment = Alignment(horizontal="left" if left or t == "Unit" else "center" if t == "OK" else align, vertical="bottom", wrap_text=wrap, indent=1 if (left or t == "Unit") and i > 0 and c + i >= 5 else 0)
            cell.fill = fill(LGREY)
            cell.border = Border(bottom=thick)
        if height:
            self.ws.row_dimensions[r].height = height

    def total_line(self, r, c1, c2, final=False):
        """Subtotal: bold, one line above the numbers. Final total: a double line under them as well, as in a set of accounts."""
        for c in range(c1, c2 + 1):
            cell = self.ws.cell(row=r, column=c)
            v = cell.value
            if isinstance(v, (int, float)) or isinstance(v, str) and v.startswith("="):
                cell.border = Border(top=thick, bottom=double if final else None)
            rgb = cell.font.color.rgb if cell.font is not None and cell.font.color is not None else None
            col = rgb[-6:] if isinstance(rgb, str) else BLACK
            cell.font = Font(name=FONT, size=9, bold=True, italic=cell.font.i, color=col)

    def output(self, r, c1, c2):
        """Key output row: tinted band, bold, double underline."""
        self.total_line(r, c1, c2, final=True)
        for c in range(c1, c2 + 1):
            self.ws.cell(row=r, column=c).fill = fill(FILL_OUT)

    def footnotes(self, r, notes, source=None, c=2, c2=None):
        """Numbered footnotes and a source line under a rule, as on a bank output page. Returns the next free row."""
        if c2:
            for cc in range(c, c2 + 1):
                self.ws.cell(row=r, column=cc).border = Border(top=thin)
        if source:
            x = self.put(r, c, "Source: " + source, "note", size=8)
            x.font = font("595959", False, 8)
            r += 1
        for i, t in enumerate(notes):
            x = self.put(r, c, f"({i + 1})  {t}", "note", size=8)
            x.font = font("595959", False, 8)
            r += 1
        return r

    def dv_list(self, cells, options, prompt=None):
        dv = DataValidation(type="list", formula1=options if options.startswith("=") else f'"{options}"', allow_blank=False)
        if prompt:
            dv.prompt, dv.showInputMessage = prompt, True
        self.ws.add_data_validation(dv)
        box = Side(style="thin", color=NAVY)
        for c in cells:
            dv.add(c)
            span = next((m for m in self.ws.merged_cells.ranges if c in m), None)
            c1, r, c2 = (span.min_col, span.min_row, span.max_col) if span else (self.ws[c].column, self.ws[c].row, self.ws[c].column)
            for k in range(c1, c2 + 1):
                self.ws.cell(row=r, column=k).border = Border(left=box if k == c1 else None, right=box if k == c2 else None, top=box, bottom=box)

    def check_format(self, rng):
        self.ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=["1"], font=Font(name=FONT, color="006100", bold=True), fill=fill("C6EFCE")))
        self.ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=["0"], font=Font(name=FONT, color="9C0006", bold=True), fill=fill("FFC7CE")))

    def finish(self, last_row=None, last_col=None, base=13.5):
        """Hide every row and column outside the model area (one margin row and column stay visible).
        Rows are hidden with zeroHeight, so every used row gets an explicit height here."""
        ws = self.ws
        lr = last_row or ws.max_row
        lc = last_col or ws.max_column
        widths = {}
        for k, d in ws.column_dimensions.items():
            if d.width:
                lo = d.min or column_index_from_string(k)
                for ci in range(lo, (d.max or lo) + 1):
                    widths[ci] = d.width
        spans = {}
        for mr in ws.merged_cells.ranges:
            spans[(mr.min_row, mr.min_col)] = sum(widths.get(ci, 8.43) for ci in range(mr.min_col, mr.max_col + 1))
        rows = {}
        for row in ws.iter_rows(min_row=1, max_row=lr):
            for c in row:
                if c.value is None:
                    continue
                need = base
                sz = (c.font.sz or 9) if c.font else 9
                need = max(need, sz * 1.45 + 2)
                if c.alignment is not None and c.alignment.wrap_text and isinstance(c.value, str) and not c.value.startswith("="):
                    w = spans.get((c.row, c.column), widths.get(c.column, 8.43))
                    lines = max(1, math.ceil(len(c.value) * sz / 9 / max(1.0, w * 1.12)))
                    need = max(need, lines * (sz * 1.3) + 3)
                rows[c.row] = max(rows.get(c.row, base), need)
        # one colour rule everywhere: green fetches a cell from another tab, black calculates
        for row in ws.iter_rows(min_row=5, max_row=lr):
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("=") and c.font.color is not None and isinstance(c.font.color.rgb, str) and c.font.color.rgb[-6:] in (GREEN, BLACK) and "HYPERLINK" not in c.value:
                    want = GREEN if is_link(c.value) else BLACK
                    if c.font.color.rgb[-6:] != want:
                        c.font = Font(name=c.font.name, size=c.font.sz, bold=c.font.b, italic=c.font.i, underline=c.font.u, color=want)
        for r in range(1, lr + 1):
            d = ws.row_dimensions[r]
            if d.height is None:
                d.height = round(rows.get(r, base), 2)
        for a, b in self.pictures(base):                         # rows under a chart stay open even when they are empty
            for r in range(lr + 1, b + 1):
                if ws.row_dimensions[r].height is None:
                    ws.row_dimensions[r].height = base
            lr = max(lr, b)
        ws.row_dimensions[lr + 1].height = 8
        ws.sheet_format.zeroHeight = True
        ws.sheet_format.customHeight = True
        ws.sheet_format.defaultRowHeight = base
        if CL(lc + 1) not in ws.column_dimensions or not ws.column_dimensions[CL(lc + 1)].width:
            ws.column_dimensions[CL(lc + 1)].width = 2
        if lc + 2 <= 16384:
            ws.column_dimensions.group(CL(lc + 2), "XFD", hidden=True, outline_level=0)
        return lr, lc

    def pictures(self, base=13.5):
        """First and last row covered by each chart or picture that hangs from a cell."""
        out = []
        for d in list(self.ws._charts) + list(self.ws._images):
            a = d.anchor
            if isinstance(a, str):
                r0, off = int(re.sub("[A-Z]", "", a)), 0
                h = d.height / 2.54 * 72 if hasattr(d, "plot_area") else d.height * 0.75      # charts in cm, pictures in px
            elif hasattr(a, "ext") and hasattr(a, "_from"):
                r0, off, h = a._from.row + 1, a._from.rowOff / 12700, a.ext.height / 12700
            else:
                continue
            r, left = r0, off + h
            while left > 0.5:
                x = self.ws.row_dimensions[r]
                left -= 0 if x.hidden else (x.height or base)
                r += 1
            out.append((r0, r - 1))
        return out

    def paginate(self, lr, lc):
        """One page where the tab fits. Otherwise a fixed scale that fits the width, with page breaks where a section starts.
        Excel ignores manual breaks under fit-to-page, so the longer tabs carry a scale."""
        ws = self.ws
        area = re.findall(r"([A-Z]+)\$?(\d+)", (ws.print_area or f"A1:{CL(lc)}{lr}").split("!")[-1].replace("$", ""))
        c1, c2 = (column_index_from_string(x[0]) for x in area)
        r1, r2 = (int(x[1]) for x in area)
        wide = {}
        for k, d in ws.column_dimensions.items():
            lo = d.min or column_index_from_string(k)
            for c in range(lo, (d.max or lo) + 1):
                wide[c] = 0 if d.hidden else (d.width or 8.43)
        w = sum(wide.get(c, 8.43) for c in range(c1, c2 + 1)) * 5.25
        h = {r: 0 if ws.row_dimensions[r].hidden else (ws.row_dimensions[r].height or 13.5) for r in range(r1, r2 + 1)}
        port = ws.page_setup.orientation == "portrait"
        aw, ah = (554, 720) if port else (734, 540)              # letter paper inside the margins, in points
        s0, total = min(1, 0.96 * aw / w), sum(h.values())
        ws.row_breaks.brk = []
        if total * s0 <= 1.22 * ah:
            ws.sheet_properties.pageSetUpPr.fitToPage = True
            ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
            return 1
        full = {r for r in h for c in range(2, c2 + 1) if ws.cell(row=r, column=c).value is not None}
        spans = self.pictures()
        ok = sorted(r for r in self.starts if r1 < r <= r2 and r - 1 not in full and not any(a < r <= b for a, b in spans))
        top = sum(h[r] for r in range(1, 5)) if ws.print_title_rows and r1 == 1 else 0
        best = None
        for k in range(8):                                       # a slightly smaller scale is worth it when it saves a page
            s = s0 * (1 - 0.02 * k)
            cap, start, brk, pages = 0.97 * ah / s, r1, [], 1
            while True:
                room, r = cap - (top if start > r1 else 0), start
                while r <= r2 and room >= h[r]:
                    room -= h[r]
                    r += 1
                if r > r2:
                    break
                cut = [x for x in ok if start < x <= r]
                nxt = cut[-1] if cut and sum(h[x] for x in range(start, cut[-1])) > 0.3 * cap else max(r, start + 1)
                brk.append(nxt - 1)
                start, pages = nxt, pages + 1
            split = sum(b + 1 not in ok for b in brk)
            if best is None or (pages, split) < best[0]:
                best = ((pages, split), s, brk)
        (pages, _), s, brk = best
        ws.sheet_properties.pageSetUpPr.fitToPage = False
        ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = None
        ws.page_setup.scale = int(100 * s)
        for b in brk:
            ws.row_breaks.append(Break(id=b))
        return pages

    def print_setup(self, area=None, landscape=True, titles=True):
        ws = self.ws
        ws.page_setup.orientation = "landscape" if landscape else "portrait"
        ws.page_setup.paperSize = ws.PAPERSIZE_LETTER
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_options.horizontalCentered = True
        ws.page_margins.left = ws.page_margins.right = 0.4
        ws.page_margins.top = ws.page_margins.bottom = 0.5
        ws.oddFooter.left.text = "&F  |  &A"
        ws.oddFooter.left.size = 7
        ws.oddFooter.center.text = "Preliminary, subject to revision"
        ws.oddFooter.center.size = 7
        ws.oddFooter.right.text = "Printed &D  |  Page &P of &N"
        ws.oddFooter.right.size = 7
        if titles:
            ws.print_title_rows = "1:4"
        if area:
            ws.print_area = area
