"""Chart style shared by every tab: no gridlines, no frame, light axis line, grey labels, navy title."""
from openpyxl.chart import BarChart, LineChart, Reference, ScatterChart, Series
from openpyxl.chart.data_source import AxDataSource, StrRef
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.series import SeriesLabel
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText, Text
from openpyxl.chart.title import Title
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Font as DFont, Paragraph, ParagraphProperties, RegularTextRun
from openpyxl.utils import get_column_letter as CL

COLORS = ["1F3864", "8497B0", "A6A6A6", "D6DCE4", "595959", "BFBFBF"]
UP, DOWN, TOTAL = "8497B0", "BFBFBF", "1F3864"        # waterfall: adds, takes away, total


def cp(size, bold=False, color="404040"):
    return CharacterProperties(sz=size, b=bold, solidFill=color, latin=DFont(typeface="Arial"), cs=DFont(typeface="Arial"))


def rich(size, bold=False, color="595959"):
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=cp(size, bold, color)), endParaRPr=cp(size, bold, color))])


def title(text, size=1100, bold=True, color="1F3864"):
    c = cp(size, bold, color)
    return Title(tx=Text(rich=RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=c), r=[RegularTextRun(rPr=c, t=text)])])), overlay=False)


def noline():
    return GraphicalProperties(ln=LineProperties(noFill=True))


def style_chart(ch, text, ytitle=None, xtitle=None, w=22.6, h=7.3, legend="t"):
    ch.title = title(text)
    ch.style = 2
    ch.height, ch.width = h, w
    ch.roundedCorners = False
    ch.visible_cells_only = False                 # charts keep their data when the helper rows or late years are folded away
    ch.graphical_properties = noline()
    ch.plot_area.graphicalProperties = GraphicalProperties(noFill=True, ln=LineProperties(noFill=True))
    if ch.legend is not None:
        ch.legend.position = legend
        ch.legend.overlay = False
        ch.legend.txPr = rich(900)
    for ax_, t_, line_ in ((ch.x_axis, xtitle, True), (ch.y_axis, ytitle, False)):
        ax_.delete = False
        ax_.majorGridlines = None
        ax_.minorGridlines = None
        ax_.majorTickMark = "none"
        ax_.minorTickMark = "none"
        ax_.txPr = rich(900)
        ax_.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill="BFBFBF", w=9525)) if line_ else noline()
        if t_:
            ax_.title = title(t_, 900, False, "595959")
    return ch


def color_series(ch, cols=COLORS, line=False, width=28575):
    for i, s in enumerate(ch.series):
        c = cols[i % len(cols)]
        s.graphicalProperties.line.solidFill = c
        if line:
            s.graphicalProperties.line.width = width
            s.smooth = False
        else:
            s.graphicalProperties.solidFill = c


def label_list(fmt, size=900, pos=None, bold=True, color="404040"):
    d = DataLabelList()
    for k_ in ("showSerName", "showCatName", "showLegendKey", "showPercent"):
        setattr(d, k_, False)
    d.showVal = True
    d.numFmt = fmt
    d.txPr = rich(size, bold, color)
    if pos:
        d.position = pos
    return d


def labels(ch, fmt, size=900, pos=None):
    ch.dataLabels = label_list(fmt, size, pos)


def text_categories(ch):
    """Marks the category labels as text, the way Excel saves them; openpyxl writes every label range as numbers."""
    for s in ch.series:
        s.cat = AxDataSource(strRef=StrRef(f=s.cat.numRef.f))


def columns(ws, cats, series, text, colors, fmt, stacked=False, w=16, h=8, gap=60, legend="b", overlap=None):
    """Column chart. cats and series are (row, first column, last column) on ws; series also carry a name."""
    ch = BarChart()
    ch.type = "col"
    ch.grouping = "stacked" if stacked else "clustered"
    ch.overlap = 100 if stacked else (overlap or 0)
    ch.gapWidth = gap
    for nm, r, c1, c2 in series:
        ch.series.append(Series(Reference(ws, min_col=c1, max_col=c2, min_row=r), title=nm))
    ch.set_categories(Reference(ws, min_col=cats[1], max_col=cats[2], min_row=cats[0]))
    style_chart(ch, text, w=w, h=h, legend=legend)
    color_series(ch, colors)
    ch.y_axis.numFmt = fmt
    ch.x_axis.tickLblPos = "low"
    return ch


def waterfall(ws, r0, r1, c_cat, c0, text, w=26, h=10.5, fmt='$#,##0;($#,##0)'):
    """Bridge chart from the helper block that waterfall_block writes: two unseen series lift the bars, six carry the colour.
    Bars that cross zero are split in two, so the chart stays right when NPV is negative."""
    ch = BarChart()
    ch.type = "col"
    ch.grouping = "stacked"
    ch.overlap = 100
    ch.gapWidth = 45
    look = [None, None, UP, UP, DOWN, DOWN, TOTAL, TOTAL]
    for j, col in enumerate(look):
        s = Series(Reference(ws, min_col=c0 + j, min_row=r0, max_row=r1), title=["Lift", "Lift, below zero", "Adds", "Adds, below zero", "Takes away", "Takes away, below zero", "Total", "Total, below zero"][j])
        if col is None:
            s.graphicalProperties = GraphicalProperties(noFill=True, ln=LineProperties(noFill=True))
        else:
            s.graphicalProperties = GraphicalProperties(solidFill=col, ln=LineProperties(solidFill=col))
        ch.series.append(s)
    ch.set_categories(Reference(ws, min_col=c_cat, min_row=r0, max_row=r1))
    text_categories(ch)
    style_chart(ch, text, w=w, h=h)
    ch.legend = None
    ch.y_axis.numFmt = fmt
    ch.x_axis.tickLblPos = "low"
    return ch


def waterfall_block(sh, r0, c0, steps, unit):
    """Helper block for a bridge. steps: (label, reference to the value in $, "step" or "total"). Column by column from c0: label with
    its value, value, start, end, then the eight plotted columns in $000. Returns (first row, last row, label column, first plotted column)."""
    val, start, end = CL(c0 + 1), CL(c0 + 2), CL(c0 + 3)
    text = {"M": ("1000000", '$#,##0.00""M"";($#,##0.00""M"")'), "k": ("1000", '$#,##0;($#,##0)')}[unit]
    for i, (lab, ref, kind) in enumerate(steps):
        r = r0 + i
        sh.put(r, c0, f'="{lab}"&CHAR(10)&TEXT({val}{r}/{text[0]},"{text[1]}")', "calc")
        sh.ws.row_dimensions[r].height = 24
        sh.put(r, c0 + 1, "=" + ref, "calc", "k")
        sh.put(r, c0 + 2, "=0" if kind == "total" or i == 0 else f"={end}{r - 1}", "calc", "k")
        sh.put(r, c0 + 3, f"={val}{r}" if kind == "total" else f"={start}{r}+{val}{r}", "calc", "k")
        s_, e_ = f"{start}{r}", f"{end}{r}"
        lo, hi = f"MIN({s_},{e_})", f"MAX({s_},{e_})"
        sh.put(r, c0 + 4, f"=MAX(0,{lo})/1000", "calc", "n1")
        sh.put(r, c0 + 5, f"=MIN(0,{hi})/1000", "calc", "n1")
        pos, neg = f"(MAX(0,{hi})-MAX(0,{lo}))/1000", f"(MIN(0,{lo})-MIN(0,{hi}))/1000"
        for j, cond in ((6, f"{e_}>={s_}" if kind == "step" else None), (8, f"{e_}<{s_}" if kind == "step" else None), (10, "total" if kind == "total" else None)):
            for m_, v in enumerate((pos, neg)):
                sh.put(r, c0 + j + m_, "=0" if cond is None else "=" + v if cond == "total" else f"=IF({cond},{v},0)", "calc", "n1")
    return r0, r0 + len(steps) - 1, c0, c0 + 4
