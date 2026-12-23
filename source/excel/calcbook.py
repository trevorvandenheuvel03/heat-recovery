"""A workbook opened in LibreOffice: read and write named cells, recalculate, count formula errors and failing checks."""
import os, subprocess, tempfile, time, uno
from com.sun.star.beans import PropertyValue


class Book:
    def __init__(self, path):
        port = 2002 + os.getpid() % 500
        prof = tempfile.mkdtemp()
        self.proc = subprocess.Popen(["soffice", "--headless", "--norestore", f"-env:UserInstallation=file://{prof}", f"--accept=socket,host=localhost,port={port};urp;"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            try:
                ctx = uno.getComponentContext().ServiceManager.createInstance("com.sun.star.bridge.UnoUrlResolver").resolve(f"uno:socket,host=localhost,port={port};urp;StarOffice.ComponentContext")
                break
            except Exception:
                time.sleep(0.5)
        self.desk = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        self.doc = self.desk.loadComponentFromURL("file://" + os.path.abspath(path), "_blank", 0, (PropertyValue("Hidden", 0, True, 0),))
        self.doc.enableAutomaticCalculation(False)
        self.calc()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        for f in (lambda: self.doc.close(True), self.desk.terminate):
            try:
                f()
            except Exception:
                pass
        self.proc.wait(timeout=30)

    def calc(self):
        self.doc.calculateAll()

    def cell(self, ref, dc=0, dr=0):
        """ref is a defined name, or "Sheet!A1"."""
        if "!" in ref:
            sh, a = ref.split("!")
            c = self.doc.Sheets.getByName(sh).getCellRangeByName(a).getCellByPosition(0, 0)
        else:
            c = self.doc.NamedRanges.getByName(ref).getReferredCells().getCellByPosition(0, 0)
        a = c.CellAddress
        return self.doc.Sheets.getByIndex(a.Sheet).getCellByPosition(a.Column + dc, a.Row + dr)

    def get(self, ref, dc=0, dr=0):
        c = self.cell(ref, dc, dr)
        if c.getError():
            return f"#ERR{c.getError()}"
        kind = c.Type.value
        if kind == "EMPTY":
            return None
        return c.String if kind == "TEXT" or (kind == "FORMULA" and c.FormulaResultType2 == 2) else c.Value

    def put(self, ref, v):
        c = self.cell(ref)
        if v is None:
            c.clearContents(1 | 2 | 4 | 16)
        elif isinstance(v, str) and v.startswith("="):
            c.Formula = v
        elif isinstance(v, str):
            c.String = v
        else:
            c.Value = v

    def errors(self):
        """Cells whose formula returns an error, as Sheet!Cell of the first of each block."""
        out = []
        for s in self.doc.Sheets:
            for a in s.queryFormulaCells(4).RangeAddresses:
                out.append(f"{s.Name}!{s.getCellByPosition(a.StartColumn, a.StartRow).AbsoluteName.split('.')[-1].replace('$', '')}")
        return out

    def failing(self):
        """Names of the checks that fail."""
        s, last = self.doc.Sheets.getByName("Checks"), self.cell("Checks_Failing").CellAddress.Row
        out = []
        for r in range(7, last):
            c = s.getCellByPosition(6, r)
            if c.Type.value == "FORMULA" and c.String != "" and c.Value == 0 and s.getCellByPosition(1, r).String:
                out.append(s.getCellByPosition(1, r).String)
        return out
