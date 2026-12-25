"""Formatting kit for the heat-recovery Excel model (bank-style conventions)."""
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment, Protection
import math
import re
from openpyxl.utils import get_column_letter as CL
from openpyxl.worksheet.datavalidation import DataValidation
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
FILL_IN, FILL_APP, FILL_KEY = "F2F2F2", "E7ECF5", "D9D9D9"

F = {
    "n0": '#,##0_);(#,##0);"–"_)', "n1": '#,##0.0_);(#,##0.0);"–"_)', "n2": '#,##0.00_);(#,##0.00);"–"_)',
    "n3": '#,##0.000_);(#,##0.000);"–"_)', "n4": '0.0000_);(0.0000);"–"_)', "n5": '0.00000_);(0.00000);"–"_)',
    "usd": '$#,##0_);($#,##0);"–"_)', "k": '#,##0,_);(#,##0,);"–"_)', "usdk": '$#,##0,_);($#,##0,);"–"_)', "usdm": '$#,##0.00,,"M"_);($#,##0.00,,"M");"–"_)',
    "usd2": '$#,##0.00_);($#,##0.00);"–"_)', "pct": '0.0%_);(0.0%);"–"_)', "pct0": '0%_);(0%);"–"_)', "pct2": '0.00%_);(0.00%);"–"_)',
    "x": '0.00"x"_)', "yr": '0', "int": '0', "flag": '0', "t": '#,##0.0_);(#,##0.0);"–"_)', "gen": 'General', "txt": '@',
    "sci": '0.00E+00', "yrs": '0.0" yrs"',
}

thin = Side(style="thin", color="BFBFBF")
thick = Side(style="thin", color=BLACK)
hair = Side(style="hair", color="BFBFBF")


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


class Sheet:
    """Thin wrapper that writes cells with a role: input, app, calc, link, label, head..."""

    def __init__(self, wb, name, tab=None, widths=None, zoom=85):
        self.ws = wb.create_sheet(name)
        self.name = name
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
        color = {"input": BLUE, "app": BLUE, "link": GREEN, "calc": BLACK, "label": BLACK, "note": GREY, "head": BLACK, "check": BLACK, "white": WHITE, "red": RED}.get(role, BLACK)
        cell.font = font(color=color, bold=bold, size=size, italic=italic or role == "note")
        if role == "input":
            cell.fill = fill(FILL_IN)
            cell.protection = Protection(locked=False)
        elif role == "app":
            cell.fill = fill(FILL_APP)
        if fmt:
            cell.number_format = F.get(fmt, fmt)
        if role == "note" and c >= 5 and not align and not indent:
            indent = 1
        cell.alignment = Alignment(horizontal=align, vertical="center" if not wrap else "top", wrap_text=wrap, indent=indent)
        return cell

    def title(self, text, sub=None, last_col=20, badge_col=None, units=None):
        """Bank-style header band: model name, tab title, description; live case, units, link home and the model check badge."""
        ws = self.ws
        bc = badge_col or last_col
        for r_, h in ((1, 30), (2, 21), (3, 17), (4, 4)):
            ws.row_dimensions[r_].height = h
        for c in range(1, last_col + 1):
            for r_ in (1, 2, 3):
                ws.cell(row=r_, column=c).fill = fill(NAVY)
            ws.cell(row=4, column=c).fill = fill(SECTION)
        c = ws.cell(row=1, column=2, value=MODEL_NAME)
        c.font = font(WHITE, True, 14)
        c.alignment = Alignment(vertical="center")
        c = ws.cell(row=2, column=2, value=text)
        c.font = font("D6DCE4", True, 11)
        c.alignment = Alignment(vertical="center")
        line = "   ".join(t for t in ("(" + units + ")" if units else "", sub) if t)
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
        h = ws.cell(row=3, column=bc, value='=HYPERLINK("#Cover!A1","Back to cover")')
        h.font = font(WHITE, False, 8, underline="single")
        h.alignment = Alignment(horizontal="right", vertical="center")
        if ws.column_dimensions[CL(bc)].width is None or ws.column_dimensions[CL(bc)].width < 9:
            ws.column_dimensions[CL(bc)].width = 9

    def section(self, r, text, c1=2, c2=20, note=None):
        """Navy bar with white text. An x in column A lets Ctrl+Down jump from section to section."""
        for c in range(c1, c2 + 1):
            self.ws.cell(row=r, column=c).fill = fill(NAVY)
        cell = self.ws.cell(row=r, column=c1, value=text)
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
            cell = self.ws.cell(row=r, column=c + i, value=t)
            cell.font = font(BLACK, True, 8)
            left = (i == 0 and not num) or t in LEFT_HEADS
            cell.alignment = Alignment(horizontal="left" if left or t == "Unit" else "center" if t == "OK" else align, vertical="bottom", wrap_text=wrap, indent=1 if left and i > 0 and c + i >= 5 else 0)
            cell.fill = fill(LGREY)
            cell.border = Border(bottom=thick)
        if height:
            self.ws.row_dimensions[r].height = height

    def total_line(self, r, c1, c2):
        for c in range(c1, c2 + 1):
            cell = self.ws.cell(row=r, column=c)
            cell.border = Border(top=thick)
            rgb = cell.font.color.rgb if cell.font is not None and cell.font.color is not None else None
            col = rgb[-6:] if isinstance(rgb, str) else BLACK
            cell.font = Font(name=FONT, size=9, bold=True, color=col)

    def output(self, r, c1, c2):
        """Key output row: tinted band, bold."""
        self.total_line(r, c1, c2)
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
        for c in cells:
            dv.add(c)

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
                for ci in range(d.min or 1, (d.max or d.min or 1) + 1):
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
        ws.row_dimensions[lr + 1].height = 8
        ws.sheet_format.zeroHeight = True
        ws.sheet_format.customHeight = True
        ws.sheet_format.defaultRowHeight = base
        if CL(lc + 1) not in ws.column_dimensions or not ws.column_dimensions[CL(lc + 1)].width:
            ws.column_dimensions[CL(lc + 1)].width = 2
        if lc + 2 <= 16384:
            ws.column_dimensions.group(CL(lc + 2), "XFD", hidden=True, outline_level=0)
        return lr, lc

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
