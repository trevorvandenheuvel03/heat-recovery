"""Turns the openpyxl workbook into a macro-enabled .xlsm with the model macros and buttons.

python3 make_xlsm.py model.xlsx map.json out.xlsm
"""
import json, os, re, sys, shutil, tempfile, uuid, zipfile
import ms_ovba_compression.ms_ovba as _msc
from ovba_compress import compress as _compress
_msc.MsOvba.compress = lambda self, data: _compress(data)   # the library's compressor corrupts sources longer than one chunk
from ms_ovba.vbaProject import VbaProject
from ms_ovba.Models.Entities.doc_module import DocModule
from ms_ovba.Models.Entities.std_module import StdModule
from ms_ovba.Views.project_ole_file import ProjectOleFile
from ms_ovba.Models.Entities.reference import Reference
from ms_ovba.Models.Entities.reference_registered import ReferenceRegistered
from ms_ovba.Models.Fields.libid_reference import LibidReference

SRC, MAP, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
M = json.load(open(MAP))
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ID = "{6B1E2C47-3A58-4C4E-9D21-48A2F0C3B9E5}"
PROJECT_NS = uuid.UUID("6b1e2c47-3a58-4c4e-9d21-48a2f0c3b9e5")
SHEET_GUID = uuid.UUID("0002082000000000C000000000000046")
BOOK_GUID = uuid.UUID("0002081900000000C000000000000046")


def code_name(n):
    return "sh" + n.replace("-", "").replace("_", "")


# ------------------------------------------------------------------ vbaProject.bin
def build_vba(work):
    cls = "VERSION 1.0 CLASS\r\nBEGIN\r\n  MultiUse = -1  'True\r\nEND\r\nAttribute VB_Name = \"{n}\"\r\nAttribute VB_GlobalNameSpace = False\r\nAttribute VB_Creatable = False\r\nAttribute VB_PredeclaredId = True\r\nAttribute VB_Exposed = True\r\n"
    project = VbaProject()
    project.project_id = PROJECT_ID
    wbm = DocModule("ThisWorkbook")
    p = os.path.join(work, "ThisWorkbook.cls")
    open(p, "w", newline="").write(cls.format(n="ThisWorkbook"))
    wbm.add_file(p)
    wbm.add_guid(BOOK_GUID)
    wbm.normalize_file()
    project.add_module(wbm)
    for n in M["sheets"]:
        cn = code_name(n)
        d = DocModule(cn)
        p = os.path.join(work, cn + ".cls")
        open(p, "w", newline="").write(cls.format(n=cn))
        d.add_file(p)
        d.add_guid(SHEET_GUID)
        d.normalize_file()
        project.add_module(d)
    src = open(os.path.join(HERE, "vba", "ModelMacros.bas"), encoding="utf-8").read()
    src = src.replace("%FOULING_DEFAULT%", M["swform"]["Sw_Fouling"])
    src = src.replace("%TRIP_DEFAULT%", M.get("tripDefault", "Pilot lit"))
    if os.environ.get("DEBUGVBA"):
        src += "\nPublic Sub TestNames()\n    Dim v As Variant, msg As String, r As Range\n    For Each v In Array(\"Scn_Out\", \"Live_Case_Name\", \"Case_First\", \"Out_NPV_S1\", \"Out_IRR_S2\", \"Out_PB_S2\", \"Recommended\", \"Live_Gas\", \"Live_Carbon\", \"Live_Capex\", \"Op_Matrix\", \"Out_Op_fired\", \"BE_Out\")\n        Set r = Nothing\n        On Error Resume Next\n        Set r = ThisWorkbook.Names(CStr(v)).RefersToRange\n        On Error GoTo 0\n        If r Is Nothing Then msg = msg & v & \" \"\n    Next v\n    ThisWorkbook.Worksheets(\"Toggles\").Range(\"B61\").Value = \"missing: \" & msg\nEnd Sub\n"
        src = src.replace("Fail:\n", "Fail:\n    ThisWorkbook.Worksheets(\"Toggles\").Range(\"B60\").Value = \"ERR \" & Err.Number & \" \" & Err.Description & \" at \" & Erl\n")
    src = src.replace("\r\n", "\n").replace("\n", "\r\n")
    assert all(ord(ch) < 128 for ch in src), "VBA source must be ASCII"
    p = os.path.join(work, "ModelMacros.bas")
    open(p, "w", newline="").write(src)
    std = StdModule("ModelMacros")
    std.add_file(p)
    std.normalize_file()
    project.add_module(std)
    ole = LibidReference(uuid.UUID("0002043000000000C000000000000046"), "2.0", "0", "C:\\Windows\\System32\\stdole2.tlb", "OLE Automation")
    project.add_reference(Reference(ReferenceRegistered(ole), "stdole"))
    cwd = os.getcwd()
    os.chdir(work)
    try:
        ProjectOleFile.write_file(project)
    finally:
        os.chdir(cwd)
    return os.path.join(work, "vbaProject.bin")


# ------------------------------------------------------------------ buttons
BTN = """<twoCellAnchor editAs="absolute"><from><col>{c0}</col><colOff>{co0}</colOff><row>{r0}</row><rowOff>{ro0}</rowOff></from><to><col>{c1}</col><colOff>{co1}</colOff><row>{r1}</row><rowOff>{ro1}</rowOff></to><sp macro="[0]!{macro}" textlink=""><nvSpPr><cNvPr id="{id}" name="Button {label}" descr="Runs the {macro} macro"/><cNvSpPr/></nvSpPr><spPr><a:xfrm xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></a:xfrm><a:prstGeom xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" prst="rect"><a:avLst/></a:prstGeom><a:solidFill xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:srgbClr val="{fill}"/></a:solidFill><a:ln xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" w="9525"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln></spPr><txBody><a:bodyPr xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" vertOverflow="clip" horzOverflow="clip" wrap="square" lIns="45720" tIns="18288" rIns="45720" bIns="18288" rtlCol="0" anchor="ctr"/><a:lstStyle xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"/><a:p xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:pPr algn="ctr"/><a:r><a:rPr lang="en-US" sz="900" b="1"><a:solidFill><a:srgbClr val="{text}"/></a:solidFill><a:latin typeface="Arial"/><a:cs typeface="Arial"/></a:rPr><a:t>{label}</a:t></a:r></a:p></txBody></sp><clientData fPrintsWithSheet="0"/></twoCellAnchor>"""
EMU_ROW = 9525 * 20  # default row height in EMU
A_ = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
# the same button at a fixed place, in pixels from the corner of the sheet: used where the columns are uneven
BTN_ABS = BTN[BTN.index("<sp "):].replace("</twoCellAnchor>", "</absoluteAnchor>").replace('<a:off x="0" y="0"/><a:ext cx="0" cy="0"/>', '<a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/>')
BTN_ABS = '<absoluteAnchor><pos x="{x}" y="{y}"/><ext cx="{w}" cy="{h}"/>' + BTN_ABS
# text box that shows a cell: Excel keeps it up to date, other programs show the text saved here
TBX = ('<absoluteAnchor><pos x="{x}" y="{y}"/><ext cx="{w}" cy="{h}"/><sp macro="" textlink="{ref}"><nvSpPr><cNvPr id="{id}" name="Live {id}"/><cNvSpPr txBox="1"/></nvSpPr><spPr><a:xfrm ' + A_ + '><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
       '<a:prstGeom ' + A_ + ' prst="rect"><a:avLst/></a:prstGeom><a:noFill ' + A_ + '/><a:ln ' + A_ + '><a:noFill/></a:ln></spPr><txBody><a:bodyPr ' + A_ + ' vertOverflow="overflow" horzOverflow="overflow" wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" rtlCol="0" anchor="t"/>'
       '<a:lstStyle ' + A_ + '/><a:p ' + A_ + '><a:pPr algn="{al}"/><a:fld id="{{{guid}}}" type="TxLink"><a:rPr lang="en-US" sz="{sz}" b="{b}"><a:solidFill><a:srgbClr val="{col}"/></a:solidFill><a:latin typeface="Arial"/><a:cs typeface="Arial"/></a:rPr><a:pPr algn="{al}"/><a:t>{text}</a:t></a:fld>'
       '<a:endParaRPr lang="en-US" sz="{sz}" b="{b}"><a:solidFill><a:srgbClr val="{col}"/></a:solidFill><a:latin typeface="Arial"/><a:cs typeface="Arial"/></a:endParaRPr></a:p></txBody></sp><clientData/></absoluteAnchor>')


def buttons_for(sheet):
    out = []
    navy = dict(fill="1F3864", line="1F3864", text="FFFFFF")
    white = dict(fill="FFFFFF", line="1F3864", text="1F3864")
    if sheet == "Toggles":
        items = [("RunScenarios", "Run scenarios", 1), ("RunMonteCarlo", "New Monte Carlo draw", 1), ("RunOperatingCases", "Run operating cases", 1),
                 ("SolveBreakevens", "Solve breakevens", 1), ("SolveHurdleCapital", "Solve hurdle capital", 1), ("SnapshotOutputs", "Snapshot outputs", 1),
                 ("NextCase", "Next case", 0), ("PrevCase", "Previous case", 0), ("CheckModel", "Check model", 0), ("ExpandAll", "Expand all", 0),
                 ("CollapseAll", "Collapse all", 0), ("LockModel", "Lock model", 0), ("UnlockModel", "Unlock model", 0), ("ClearLog", "Clear log", 0),
                 ("ResetToggles", "Reset toggles", 0), ("ExportPDF", "Export PDF pack", 0)]
        for i, (m_, lab, run) in enumerate(items):
            r0 = 6 + i * 2 + (0 if i < 6 else 1)
            out.append(dict(c0=16, co0=19050, r0=r0, ro0=19050, c1=17, co1=0, r1=r0 + 1, ro1=171450, macro=m_, label=lab, **(navy if run else white)))
    if sheet == "Dashboard":
        items = [("PrevCase", "Previous case", 0), ("NextCase", "Next case", 0), ("RunScenarios", "Run scenarios", 1), ("RunMonteCarlo", "New MC draw", 1),
                 ("SnapshotOutputs", "Snapshot", 1), ("CheckModel", "Check model", 0), ("GoToggles", "Toggles", 0), ("ExportPDF", "Export PDF", 0)]
        for i, (m_, lab, run) in enumerate(items):
            c0 = 8 + i * 2
            out.append(dict(c0=c0, co0=0, r0=4, ro0=47625, c1=c0 + 1, co1=609600, r1=4, ro1=317500, macro=m_, label=lab, **(navy if run else white)))
    ROW5 = {"Flow": [("PrevCase", "Previous case", 1), ("NextCase", "Next case", 1), ("GoLiveDrawings", "Live drawings", 0), ("GoDrawings", "CAD drawings", 0), ("GoPiping", "Piping", 0), ("GoSweep", "Sweep", 0), ("GoDashboard", "Dashboard", 0)],
            "GA_Live": [("PrevCase", "Previous case", 1), ("NextCase", "Next case", 1), ("NextExchanger", "Next exchanger", 1), ("ExportDXF", "Export DXF", 1), ("GoDrawings", "CAD drawings", 0), ("GoFlow", "Flow diagram", 0), ("GoPiping", "Piping", 0)],
            "Drawings": [("PrevDrawing", "Previous drawing", 1), ("NextDrawing", "Next drawing", 1), ("ZoomDrawing", "Zoom in or out", 1), ("PrintDrawing", "Drawing to PDF", 1), ("GoLiveDrawings", "Live drawings", 0), ("GoFlow", "Flow diagram", 0), ("GoPiping", "Piping", 0)],
            "Sweep": [("RunSweep", "Run sweep", 1), ("PrevCase", "Previous case", 0), ("NextCase", "Next case", 0), ("SwitchPipeSizes", "Switch pipe sizes", 0), ("GoToggles", "Toggles", 0), ("GoDashboard", "Dashboard", 0)]}
    if sheet in ROW5:                                                   # rows 1 to 4 take 72 pt on every tab; row 5 is 28 pt
        e = 9525
        for i, (m_, lab, run) in enumerate(ROW5[sheet]):
            out.append(dict(kind="abs", x=(28 + i * 130) * e, y=102 * e, w=122 * e, h=25 * e, macro=m_, label=lab, **(navy if run else white)))
    if sheet == "Piping":
        for i, (m_, lab, run) in enumerate([("SwitchPipeSizes", "Switch pipe sizes", 1), ("SwitchLoopBasis", "Switch loop values", 1), ("ExportLineList", "Export line list", 1), ("GoDrawings", "CAD drawings", 0), ("GoFlow", "Flow diagram", 0)]):
            c0 = 14 + (i % 3) * 3
            out.append(dict(c0=c0, co0=38100, r0=5 + (i // 3) * 2, ro0=19050, c1=c0 + 2, co1=381000, r1=6 + (i // 3) * 2, ro1=133350, macro=m_, label=lab, **(navy if run else white)))
    if sheet == "Cover":
        items = [("GoDashboard", "Dashboard"), ("GoRollUp", "Roll-Up"), ("GoToggles", "Toggles"), ("GoChecks", "Checks"), ("GoFlow", "Flow diagram"), ("GoLiveDrawings", "Live drawings"), ("GoDrawings", "CAD drawings"), ("GoPiping", "Piping")]
        r_base = M.get("coverBtnRow", 30) - 1
        for i, (m_, lab) in enumerate(items):
            r0 = r_base + (i // 2) * 2
            if i % 2 == 0:
                g = dict(c0=5, co0=0, c1=5, co1=1428750)
            else:
                g = dict(c0=6, co0=76200, c1=6, co1=1333500)
            out.append(dict(r0=r0, ro0=19050, r1=r0 + 1, ro1=152400, macro=m_, label=lab, **g, **white))
    return out


def main():
    work = tempfile.mkdtemp()
    vba = build_vba(work)
    zin = zipfile.ZipFile(SRC)
    files = {n: zin.read(n) for n in zin.namelist()}
    zin.close()
    # workbook: macro content type, codeName, vba relationship
    ct = files["[Content_Types].xml"].decode()
    ct = ct.replace("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml", "application/vnd.ms-excel.sheet.macroEnabled.main+xml")
    if 'Extension="bin"' not in ct:
        ct = ct.replace("<Default ", '<Default Extension="bin" ContentType="application/vnd.ms-office.vbaProject"/><Default ', 1)
    wb = files["xl/workbook.xml"].decode()
    wb = re.sub(r"<workbookPr\s*/>", '<workbookPr codeName="ThisWorkbook"/>', wb)
    if 'codeName="ThisWorkbook"' not in wb:
        wb = re.sub(r"<workbookPr\b", '<workbookPr codeName="ThisWorkbook"', wb, count=1)
    wb = wb.replace("<workbookProtection/>", "")
    files["xl/workbook.xml"] = wb.encode()
    rels = files["xl/_rels/workbook.xml.rels"].decode()
    rels = rels.replace("</Relationships>", '<Relationship Id="rIdVba1" Type="http://schemas.microsoft.com/office/2006/relationships/vbaProject" Target="vbaProject.bin"/></Relationships>')
    files["xl/_rels/workbook.xml.rels"] = rels.encode()
    files["xl/vbaProject.bin"] = open(vba, "rb").read()
    # sheet paths by name
    sheet_path = {}
    for m_ in re.finditer(r'<sheet [^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb):
        nm, rid = m_.group(1), m_.group(2)
        tgt = re.search(r'Id="%s"[^>]*Target="([^"]+)"' % rid, rels) or re.search(r'Target="([^"]+)"[^>]*Id="%s"' % rid, rels)
        sheet_path[nm.replace("&amp;", "&")] = "xl/" + tgt.group(1).lstrip("/").replace("xl/", "")
    nid = 1000
    from openpyxl import load_workbook
    from xml.sax.saxutils import escape
    vals = load_workbook(SRC, data_only=True)
    for sheet in ["Cover", "Toggles", "Dashboard", "Flow", "GA_Live", "Drawings", "Piping", "Sweep"]:
        btns = buttons_for(sheet)
        if not btns:
            continue
        sp = sheet_path[sheet]
        relp = sp.replace("worksheets/", "worksheets/_rels/") + ".rels"
        sx = files[sp].decode()
        anchors = ""
        for b in btns:
            nid += 1
            anchors += (BTN_ABS if b.pop("kind", "") == "abs" else BTN).format(id=nid, **b)
        for t in M.get("textboxes", []):
            if t["sheet"] != sheet:
                continue
            nid += 1
            v = vals[sheet][t["cell"]].value
            anchors += TBX.format(id=nid, ref=escape(t["ref"]), x=int(t["x"] * 9525), y=int(t["y"] * 9525), w=int(t["w"] * 9525), h=int(t["h"] * 9525), al=t["al"], sz=t["sz"], b=t["b"], col=t["col"], guid=str(uuid.uuid5(PROJECT_NS, str(nid))).upper(), text=escape("" if v is None else str(v)))
        m_ = re.search(r'<drawing [^>]*r:id="([^"]+)"', sx)
        if m_:
            srels = files[relp].decode()
            tgt = re.search(r'Id="%s"[^>]*Target="([^"]+)"' % m_.group(1), srels) or re.search(r'Target="([^"]+)"[^>]*Id="%s"' % m_.group(1), srels)
            dpath = os.path.normpath(os.path.join(os.path.dirname(sp), tgt.group(1))).replace("\\", "/")
            if tgt.group(1).startswith("/"):
                dpath = tgt.group(1).lstrip("/")
            dx = files[dpath].decode()
            dx = dx.replace("</wsDr>", anchors + "</wsDr>")
            files[dpath] = dx.encode()
        else:
            k = 1
            while f"xl/drawings/drawingBtn{k}.xml" in files:
                k += 1
            dpath = f"xl/drawings/drawingBtn{k}.xml"
            files[dpath] = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<wsDr xmlns="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing">' + anchors + "</wsDr>").encode()
            ct = ct.replace("</Types>", f'<Override PartName="/{dpath}" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/></Types>')
            rel = f'<Relationship Id="rIdBtn{k}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" Target="/{dpath}"/>'
            if relp in files:
                files[relp] = files[relp].decode().replace("</Relationships>", rel + "</Relationships>").encode()
            else:
                files[relp] = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + rel + "</Relationships>").encode()
            tag = f'<drawing xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rIdBtn{k}"/>'
            for before in ["<legacyDrawing", "<legacyDrawingHF", "<drawingHF", "<picture", "<oleObjects", "<controls", "<webPublishItems", "<tableParts", "<extLst", "</worksheet>"]:
                i = sx.find(before)
                if i >= 0:
                    sx = sx[:i] + tag + sx[i:]
                    break
            files[sp] = sx.encode()
    st = files["xl/styles.xml"].decode()
    i0 = st.find("<font>", st.find("<fonts"))
    i1 = st.find("</font>", i0) + len("</font>")
    st = st[:i0] + '<font><sz val="9"/><color theme="1"/><name val="Arial"/><family val="2"/></font>' + st[i1:]
    files["xl/styles.xml"] = st.encode()
    files["[Content_Types].xml"] = ct.encode()
    # write: [Content_Types].xml first
    order = ["[Content_Types].xml"] + [n for n in files if n != "[Content_Types].xml"]
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for n in order:
            z.writestr(n, files[n])
    shutil.rmtree(work, ignore_errors=True)
    M["paths"] = sheet_path
    M["mime"] = "application/vnd.ms-excel.sheet.macroEnabled.12"
    json.dump(M, open(OUT + ".map.json", "w"))
    print("wrote", OUT)


main()
