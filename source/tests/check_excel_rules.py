"""Checks a workbook for things Excel refuses or repairs on opening but LibreOffice lets through.

python3 tests/check_excel_rules.py book.xlsx|book.xlsm
Formula text limits, argument counts, function names, defined names, data validation, conditional
formats, merged cells, headers and footers, number formats.
"""
import re, sys, zipfile
from collections import Counter, defaultdict
from lxml import etree
from openpyxl.formula import Tokenizer
from openpyxl.utils import range_boundaries

F = sys.argv[1]
z = zipfile.ZipFile(F)
N = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
bad = Counter(); first = {}


def say(kind, where):
    bad[kind] += 1
    first.setdefault(kind, where)


# least and most arguments Excel takes (None = up to 255)
ARGS = {"SUM": (1, None), "SUMPRODUCT": (1, None), "MAX": (1, None), "MIN": (1, None), "AVERAGE": (1, None), "AND": (1, None), "OR": (1, None), "NOT": (1, 1),
        "IF": (2, 3), "IFERROR": (2, 2), "INDEX": (2, 4), "MATCH": (2, 3), "CHOOSE": (2, None), "ROW": (0, 1), "COLUMN": (0, 1), "ROWS": (1, 1), "COLUMNS": (1, 1),
        "ABS": (1, 1), "EXP": (1, 1), "LN": (1, 1), "LOG": (1, 2), "LOG10": (1, 1), "SQRT": (1, 1), "PI": (0, 0), "SIN": (1, 1), "COS": (1, 1), "TAN": (1, 1), "ACOS": (1, 1), "ASIN": (1, 1), "ATAN": (1, 1),
        "TANH": (1, 1), "SINH": (1, 1), "COSH": (1, 1), "ROUND": (2, 2), "ROUNDUP": (2, 2), "ROUNDDOWN": (2, 2), "INT": (1, 1), "MOD": (2, 2), "SIGN": (1, 1), "POWER": (2, 2), "CEILING": (2, 2), "FLOOR": (2, 2),
        "MROUND": (2, 2), "TRUNC": (1, 2), "TEXT": (2, 2), "LEFT": (1, 2), "RIGHT": (1, 2), "MID": (3, 3), "LEN": (1, 1), "FIND": (2, 3), "SEARCH": (2, 3), "SUBSTITUTE": (3, 4), "REPT": (2, 2), "TRIM": (1, 1), "UPPER": (1, 1),
        "LOWER": (1, 1), "PROPER": (1, 1), "VALUE": (1, 1), "CHAR": (1, 1), "CODE": (1, 1), "CONCATENATE": (1, None), "NPV": (2, None), "IRR": (1, 2), "PMT": (3, 5), "PV": (3, 5), "FV": (3, 5), "RATE": (3, 6),
        "COUNT": (1, None), "COUNTA": (1, None), "COUNTIF": (2, 2), "COUNTIFS": (2, None), "SUMIF": (2, 3), "SUMIFS": (3, None), "AVERAGEIF": (2, 3), "COUNTBLANK": (1, 1), "LARGE": (2, 2), "SMALL": (2, 2), "RANK": (2, 3),
        "PERCENTILE": (2, 2), "MEDIAN": (1, None), "STDEV": (1, None), "NORMSINV": (1, 1), "NORMINV": (3, 3), "NORMSDIST": (1, 1), "RAND": (0, 0), "RANDBETWEEN": (2, 2), "OFFSET": (3, 5), "INDIRECT": (1, 2), "HYPERLINK": (1, 2),
        "NA": (0, 0), "ISNUMBER": (1, 1), "ISERROR": (1, 1), "ISNA": (1, 1), "ISBLANK": (1, 1), "ISTEXT": (1, 1), "TRUE": (0, 0), "FALSE": (0, 0), "N": (1, 1), "T": (1, 1), "TODAY": (0, 0), "NOW": (0, 0), "DATE": (3, 3),
        "YEAR": (1, 1), "MONTH": (1, 1), "DAY": (1, 1), "LOOKUP": (2, 3), "VLOOKUP": (3, 4), "HLOOKUP": (3, 4), "SUBTOTAL": (2, None), "TRANSPOSE": (1, 1), "MMULT": (2, 2), "FREQUENCY": (2, 2), "SUMSQ": (1, None),
        "EXACT": (2, 2), "CELL": (1, 2), "ADDRESS": (2, 5), "TREND": (1, 4), "SLOPE": (2, 2), "INTERCEPT": (2, 2), "FORECAST": (3, 3), "LINEST": (1, 4), "ATAN2": (2, 2), "PRODUCT": (1, None), "DEGREES": (1, 1), "RADIANS": (1, 1),
        "XNPV": (3, 3), "XIRR": (2, 3), "_XLFN.MAXIFS": (3, None), "_XLFN.MINIFS": (3, None)}
REF = re.compile(r"\$?[A-Z]{1,3}\$?\d+")
seen = {}
used = Counter()


def formula(f, where):
    f = f if f.startswith("=") else "=" + f
    if len(f) > 8192:
        say("formula longer than 8,192 characters", where)
    key = REF.sub("A1", f)
    if key in seen:
        for k in seen[key]:
            say(k, where)
        return
    out = []
    for s in re.findall(r'"((?:[^"]|"")*)"', f):
        if len(s.replace('""', '"')) > 255:
            out.append("text longer than 255 characters inside a formula")
    try:
        items = Tokenizer(f).items
    except Exception as e:
        out.append(f"cannot be read: {e}")
        items = []
    st = []
    deep = 0
    prev = None
    for t in items:
        if t.type == "FUNC" and t.subtype == "OPEN":
            st.append([t.value[:-1].upper(), 0, False])
            deep = max(deep, len(st))
        elif t.type == "PAREN" and t.subtype == "OPEN":
            if st:
                st[-1][2] = True
            st.append(["(", 0, False])
        elif t.type == "ARRAY" or t.type == "ARRAYROW":
            if t.type == "ARRAY" and t.subtype == "OPEN":
                if st:
                    st[-1][2] = True
                st.append(["{", 0, False])
            elif t.type == "ARRAY":
                st.pop()
        elif t.type == "SEP" and t.subtype == "ARG":
            if not st:
                out.append("comma outside a function")
            else:
                st[-1][1] += 1
                st[-1][2] = True
        elif t.subtype == "CLOSE" and t.type in ("FUNC", "PAREN"):
            nm, commas, some = st.pop()
            if t.type == "FUNC":
                n = commas + 1 if some else 0
                used[nm] += 1
                if nm not in ARGS:
                    out.append(f"function to check by hand: {nm}")
                else:
                    lo, hi = ARGS[nm]
                    if n < lo or n > (hi or 255):
                        out.append(f"{nm} with {n} arguments")
            elif commas:
                out.append("comma inside plain brackets (a union)")
            if st:
                st[-1][2] = True
        elif t.type == "WHITE-SPACE" or t.type == "WSPACE":
            pass
        else:
            if t.type == "OPERAND" and prev is not None and prev.type == "OPERAND":
                out.append("two values side by side")
            if st:
                st[-1][2] = True
        if t.type not in ("WHITE-SPACE", "WSPACE"):
            prev = t
    if st:
        out.append("bracket not closed")
    if deep > 64:
        out.append("nested deeper than 64")
    seen[key] = out
    for k in out:
        say(k, where)


wb = etree.fromstring(z.read("xl/workbook.xml"))
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
rel = {r.get("Id"): r.get("Target") for r in etree.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
names = [s.get("name") for s in wb.findall(".//m:sheet", N)]
if len({n.lower() for n in names}) != len(names):
    say("two tabs with one name", "")
for n in names:
    if len(n) > 31 or re.search(r"[\\/?*\[\]:]", n) or n[0] == "'" or n[-1] == "'":
        say("tab name Excel refuses", n)
dn = Counter()
for d in wb.findall(".//m:definedName", N):
    n = d.get("name"); dn[(n.lower(), d.get("localSheetId"))] += 1
    if not n.startswith("_xlnm.") and (re.fullmatch(r"[A-Za-z]{1,3}\d+", n) or re.fullmatch(r"(?i)r\d*c?\d*|c\d*", n) or not re.fullmatch(r"[A-Za-z_\\][\w.\\]*", n) or len(n) > 255):
        say("defined name Excel refuses", n)
    if d.text and "#REF!" in d.text:
        say("defined name points nowhere", n)
    if d.text:
        formula(d.text, "name " + n)
for k, v in dn.items():
    if v > 1:
        say("defined name used twice", k[0])
known = {d.get("name").lower() for d in wb.findall(".//m:definedName", N)}
cells = 0
forms = 0
for s in wb.findall(".//m:sheet", N):
    t = rel[s.get(R)]
    root = etree.fromstring(z.read(t.lstrip("/") if t.startswith("/") else "xl/" + t))
    nm = s.get("name")
    last = 0
    for row in root.iterfind(".//m:sheetData/m:row", N):
        r = int(row.get("r"))
        if r <= last:
            say("rows out of order", f"{nm} row {r}")
        last = r
        lc = 0
        if row.get("ht") and float(row.get("ht")) > 409:
            say("row taller than 409 points", f"{nm} row {r}")
        for c in row:
            a = c.get("r"); cells += 1
            col = range_boundaries(a)[0]
            if col <= lc:
                say("cells out of order", f"{nm}!{a}")
            lc = col
            f = c.find("m:f", N)
            if f is not None and f.text:
                forms += 1
                formula(f.text, f"{nm}!{a}")
            tx = "".join(x.text or "" for x in c.iter("{%s}t" % N["m"]))
            if len(tx) > 32767:
                say("cell text too long", f"{nm}!{a}")
            v = c.find("m:v", N)
            if c.get("t") == "e":
                say("error value", f"{nm}!{a}")
            if c.get("t") in (None, "n") and v is not None and v.text is not None:
                try:
                    float(v.text)
                except ValueError:
                    say("number cell holding text", f"{nm}!{a}")
    mg = [range_boundaries(m.get("ref")) for m in root.iterfind(".//m:mergeCell", N)]
    for i, a in enumerate(mg):
        for b in mg[i + 1:]:
            if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                say("merged cells overlap", f"{nm} {a} {b}")
    dv = []
    for d in root.iterfind(".//m:dataValidation", N):
        w = f"{nm} validation {d.get('sqref')}"
        for k, lim in (("promptTitle", 32), ("errorTitle", 32), ("prompt", 255), ("error", 225)):
            if len(d.get(k) or "") > lim:
                say(f"validation {k} longer than {lim}", w)
        for q in ("formula1", "formula2"):
            e = d.find("m:" + q, N)
            if e is not None and e.text:
                if len(e.text) > 255:
                    say("validation formula longer than 255", w)
                if not e.text.startswith('"'):
                    formula(e.text, w)
        for a in d.get("sqref").split():
            dv.append((range_boundaries(a), a))
    for i, (a, x) in enumerate(dv):
        for b, y in dv[i + 1:]:
            if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                say("validations overlap", f"{nm} {x} {y}")
    pr = Counter()
    for r in root.iterfind(".//m:cfRule", N):
        for e in r.findall("m:formula", N):
            formula(e.text, f"{nm} conditional format")
    for h in root.iterfind(".//m:headerFooter/*", N):
        if len(h.text or "") > 255:
            say("header or footer longer than 255", nm)
    for h in root.iterfind(".//m:hyperlink", N):
        loc = h.get("location") or ""
        m = re.match(r"^'?([^'!]+)'?!", loc)
        if m and m.group(1).replace("''", "'") not in names:
            say("link to a tab that is not there", f"{nm} {loc}")
    sv = root.findall(".//m:sheetView", N)
    if any(p.get("topLeftCell") == "" for p in root.iterfind(".//m:pane", N)):
        say("empty pane corner", nm)
st = etree.fromstring(z.read("xl/styles.xml"))
xf = len(st.findall(".//m:cellXfs/m:xf", N))
fm = st.findall(".//m:numFmt", N)
if xf > 64000:
    say("too many cell styles", str(xf))
if len(fm) > 200:
    say("more than 200 number formats", str(len(fm)))
for f in fm:
    c = f.get("formatCode")
    if len(c) > 255 or c.count('"') % 2 or c.count(";") > 3 or c.count("[") != c.count("]"):
        say("number format Excel refuses", c)
print(f"{len(names)} tabs, {cells:,} cells, {forms:,} formulas ({len(seen):,} different), {len(used)} functions, {xf} styles, {len(fm)} number formats")
print("functions:", ", ".join(f"{k} {v}" for k, v in sorted(used.items(), key=lambda q: -q[1])))
for k, v in bad.most_common():
    print(f"  {v:6,}  {k}   first: {first[k]}")
print("findings:", sum(bad.values()))
sys.exit(1 if bad else 0)
