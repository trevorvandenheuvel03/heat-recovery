"""Strict reading of the VBA modules, for the mistakes Excel refuses to compile and LibreOffice accepts.

    python3 tests/check_vba.py excel/vba
"""
import re, sys
from pathlib import Path

KW = set("""and as boolean byref byval byte call case close const date declare dim do double each else elseif empty end enum erase error exit explicit false for friend function get gosub goto if in input integer is let lib like line
long longlong loop lset me mod new next not nothing null object on open option optional or output paramarray preserve print private property public redim resume rset select set single static step stop string sub then to true type until
variant wend while with xor write append random binary access read shared currency collection base compare text module alias any goto""".split())
FN = set("""abs array asc atn choose cbool cbyte ccur cdate cdbl chr chrw cint clng cos createobject cstr cvar date dateadd datediff day dir doevents environ eof err error exp fix format formatnumber freefile getattr getobject hour iif inputbox instr instrrev int isarray
isdate isempty iserror ismissing isnull isnumeric isobject join kill lbound lcase left len lof log ltrim mid minute mkdir month monthname msgbox now replace right rnd round rtrim second sgn shell sin space split sqr str strcomp string strreverse
switch tab tan time timer timeserial timevalue trim typename ubound ucase val vartype weekday year randomize calculate""".split())
GL = set("application thisworkbook activesheet activeworkbook activewindow activecell selection range cells rows columns worksheets sheets workbooks names worksheetfunction workbook worksheet chart shape name debug vba excel evaluate".split())
bad = []


def logical(path):
    """Lines with continuations joined, comments and string contents removed."""
    src = path.read_text(encoding="latin-1").splitlines()
    out, buf, start = [], "", 0
    for i, l in enumerate(src, 1):
        if len(l) > 1023:
            bad.append((path.name, i, "line longer than 1,023 characters"))
        if not buf:
            start = i
        if re.search(r"\s_\s*$", l) and "'" not in re.sub(r'"[^"]*"', "", l):
            buf += re.sub(r"_\s*$", " ", l)
            continue
        t = buf + l
        buf = ""
        t = re.sub(r"%[A-Z_]+%", "1", t)                       # filled in by make_xlsm.py
        t = re.sub(r'"(?:[^"]|"")*"', '""', t)
        t = re.sub(r"'.*$", "", t)
        t = re.sub(r"^\s*Rem\b.*$", "", t, flags=re.I)
        out.append((start, t.strip()))
    return out


mods = sorted(Path(sys.argv[1]).glob("*.*"))
procs = {}
pubs = set()
L = {m: logical(m) for m in mods}
HEAD = re.compile(r"^(?:(Public|Private|Friend)\s+)?(?:Static\s+)?(Sub|Function|Property\s+(?:Get|Let|Set))\s+(\w+)\s*(?:\((.*)\))?\s*(?:As\s+\w+)?$", re.I)
for m, ls in L.items():
    for n, t in ls:
        h = HEAD.match(t)
        if h:
            if (h.group(1) or "public").lower() != "private":
                pubs.add(h.group(3).lower())
for m, ls in L.items():
    level, cur, seen, modvars, own = [], None, False, set(), {h.group(3).lower(): h for n, t in ls if (h := HEAD.match(t))}
    explicit = False
    count = {}
    for n, t in ls:
        if not t or t.lower().startswith("attribute "):
            continue
        low = t.lower()
        h = HEAD.match(t)
        if low == "option explicit":
            explicit = True
            if seen:
                bad.append((m.name, n, "Option Explicit after a procedure"))
            continue
        if h:
            if cur:
                bad.append((m.name, n, "procedure starts inside another"))
            seen = True
            cur, level, kind = h.group(3), [], h.group(2).lower().split()[0]
            decl = {}
            if cur.lower() in count:
                bad.append((m.name, n, "two procedures named " + cur))
            count[cur.lower()] = 1
            for p in re.split(r",(?![^()]*\))", h.group(4) or ""):
                q = re.search(r"(?:Optional\s+)?(ByVal\s+|ByRef\s+)?(?:ParamArray\s+)?(\w+)(?:\(\))?(?:\s+As\s+(\w+))?", p.strip(), re.I)
                if q and p.strip():
                    decl[q.group(2).lower()] = n
                    if q.group(3) and not (q.group(1) or "").strip() and q.group(3).lower() != "variant":
                        bad.append((m.name, n, f"{cur}: {q.group(2)} is passed by reference, so a Variant argument will not compile"))
            continue
        if cur is None:
            if re.match(r"^(public|private|dim|const|global|type|enum|declare|option|#)\b", low):
                if seen:
                    bad.append((m.name, n, "declaration after a procedure: " + t[:60]))
                for q in re.findall(r"(?:^|,)\s*(?:(?:Public|Private|Dim|Global|Const)\s+)*(?:Const\s+)?(\w+)", re.sub(r"\([^)]*\)", "", t), re.I):
                    modvars.add(q.lower())
            elif seen:
                bad.append((m.name, n, "code outside a procedure: " + t[:60]))
            continue
        if re.match(r"^end (sub|function|property)$", low):
            if level:
                bad.append((m.name, n, f"{cur}: open block {level[-1]}"))
            cur = None
            continue
        # statements split at colons, except labels
        lab = re.match(r"^(\w+):$", t)
        if lab:
            continue
        for s in [x.strip() for x in re.split(r":(?!=)", t) if x.strip()]:
            sl = s.lower()
            if re.match(r"^(dim|static|redim|const)\b", sl):
                body = re.sub(r"^(dim|static|redim preserve|redim|const)\s+", "", s, flags=re.I)
                for d in re.split(r",(?![^()]*\))", body):
                    v = re.match(r"\s*(\w+)", d).group(1).lower()
                    if v in decl and not sl.startswith("redim"):
                        bad.append((m.name, n, f"{cur}: {v} declared twice"))
                    decl.setdefault(v, n)
                if sl.startswith("dim"):
                    continue
            if re.match(r"^if\b.*\bthen$", sl): level.append("If")
            elif sl == "end if":
                if not level or level.pop() != "If": bad.append((m.name, n, f"{cur}: End If without If"))
            elif re.match(r"^(else|elseif\b.*then)$", sl):
                if not level or level[-1] != "If": bad.append((m.name, n, f"{cur}: Else without If"))
            elif re.match(r"^for\b", sl): level.append("For " + re.match(r"^for\s+(?:each\s+)?(\w+)", sl).group(1))
            elif re.match(r"^next\b", sl):
                top = level.pop() if level else ""
                if not top.startswith("For"): bad.append((m.name, n, f"{cur}: Next without For"))
                elif sl != "next" and sl.split()[1] != top.split()[1]: bad.append((m.name, n, f"{cur}: {s} closes {top}"))
            elif re.match(r"^do\b", sl): level.append("Do")
            elif re.match(r"^loop\b", sl):
                if not level or level.pop() != "Do": bad.append((m.name, n, f"{cur}: Loop without Do"))
            elif re.match(r"^select case\b", sl): level.append("Select")
            elif sl == "end select":
                if not level or level.pop() != "Select": bad.append((m.name, n, f"{cur}: End Select without Select"))
            elif re.match(r"^with\b", sl): level.append("With")
            elif sl == "end with":
                if not level or level.pop() != "With": bad.append((m.name, n, f"{cur}: End With without With"))
            if re.search(r"\bexit (sub|function)\b", sl) and re.search(r"\bexit (sub|function)\b", sl).group(1) != kind: bad.append((m.name, n, f"{cur}: {s[-13:]} in a {kind}"))
            if re.match(r"^(msgbox|status|\w+)\s*\([^()]*,[^()]*\)$", s, re.I) and "=" not in s and not sl.startswith(("if", "print", "call", "case", "elseif", "while", "do", "loop")):
                bad.append((m.name, n, f"{cur}: statement call with bracketed arguments: {s[:60]}"))
            # names used without a declaration
            e = re.sub(r'""', "", s)
            e = re.sub(r"\.\s*\w+", " ", e)                       # members
            e = re.sub(r"\b\w+\s*:=", " ", e)                     # named arguments
            e = re.sub(r"\bas\s+(new\s+)?\w+(\.\w+)?", " ", e, flags=re.I)
            e = re.sub(r"\bgoto\s+\w+|\bresume\s+\w+", " ", e, flags=re.I)
            for w in re.findall(r"(?<![\w&])([A-Za-z_]\w*)[\$%&!#]?", e):
                k = w.lower()
                if k in KW or k in FN or k in GL or k in decl or k in modvars or k in own or k in pubs or k == cur.lower() or re.match(r"^(xl|vb|mso)[A-Z]", w):
                    continue
                bad.append((m.name, n, f"{cur}: {w} is not declared"))
    if not explicit and any(HEAD.match(t) for _, t in ls):
        bad.append((m.name, 1, "no Option Explicit"))
    if cur:
        bad.append((m.name, 0, "missing End Sub"))
print(len(mods), "modules,", sum(1 for m in L for _, t in L[m] if HEAD.match(t)), "procedures,", len(bad), "findings")
for b in bad[:60]:
    print("  ", *b)
sys.exit(1 if bad else 0)
