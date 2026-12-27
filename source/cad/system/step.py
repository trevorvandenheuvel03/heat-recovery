"""STEP AP214 writer with an assembly tree, part names and colours. Repeated parts (tubes, baffles, studs) are stored once and placed many times."""
from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller
from OCP.TCollection import TCollection_ExtendedString, TCollection_HAsciiString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_LabelSequence
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_ColorSurf, XCAFDoc_DocumentTool

import cadquery as cq

TITLES = {"WHRU": "WHRU exhaust coil", "DUCT": "Exhaust ducts, dampers and stacks", "E-01": "E-01 amine reboiler", "E-03": "E-03 inlet gas preheater", "PUMPS": "P-01 hot-oil pumps", "TANK": "TK-01 expansion tank", "PIPING-OIL": "Hot-oil piping", "PIPING-AMINE": "Amine piping",
          "PIPING-GAS": "Raw gas piping", "STEEL": "Steelwork", "CONCRETE": "Foundations", "EXISTING": "Existing plant (indicative)"}


def _name(label, s):
    TDataStd_Name.Set_s(label, TCollection_ExtendedString(s))


def write(path, title, parts, instances=(), groups=True):
    """parts: Part list. instances: (group, name, solid, [cq.Location], colour) for repeated pieces."""
    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    app.NewDocument(TCollection_ExtendedString("MDTV-XCAF"), doc)
    st, ct = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    col = lambda c: Quantity_Color(*c, Quantity_TOC_sRGB)
    root = st.NewShape()
    _name(root, title)
    subs = {}

    def group(g):
        if not groups:
            return root
        if g not in subs:
            a = st.NewShape()
            _name(a, TITLES.get(g, g))
            subs[g] = a
        return subs[g]
    seen = {}
    for p in parts:
        # a part modelled at its own origin is stored there once and placed, so E-01A and E-01B share their parts
        locs = [s.wrapped.Location() for s in p.shapes]
        placed = not locs[0].IsIdentity() and all(l.IsEqual(locs[0]) for l in locs)
        shapes = [cq.Shape.cast(s.wrapped.Located(TopLoc_Location())) for s in p.shapes] if placed else p.shapes
        key = (tuple(s.wrapped.TShape().__hash__() for s in shapes), p.colour) if placed else None
        if key not in seen or not placed:
            lab = st.AddShape((shapes[0] if len(shapes) == 1 else cq.Compound.makeCompound(shapes)).wrapped, False)
            _name(lab, p.name.replace(p.tag, p.tag.rstrip("AB"), 1) if placed else p.name)
            ct.SetColor(lab, col(p.colour), XCAFDoc_ColorSurf)
            if placed:
                seen[key] = lab
        else:
            lab = seen[key]
        _name(st.AddComponent(group(p.group), lab, locs[0] if placed else TopLoc_Location()), p.name)
    for g, nm, solid, locs, c in instances:
        lab = st.AddShape(solid.wrapped, False)
        _name(lab, nm)
        ct.SetColor(lab, col(c), XCAFDoc_ColorSurf)
        a = st.NewShape()
        _name(a, f"{nm} ({len(locs)})")
        for l in locs:
            st.AddComponent(a, lab, l.wrapped)
        _name(st.AddComponent(group(g), a, TopLoc_Location()), f"{nm} ({len(locs)})")
    for g, a in subs.items():
        _name(st.AddComponent(root, a, TopLoc_Location()), TITLES.get(g, g))
    st.UpdateAssemblies()
    STEPControl_Controller.Init_s()                                  # the settings below do not exist before this call
    for ok in (Interface_Static.SetCVal_s("write.step.schema", "AP214IS"), Interface_Static.SetCVal_s("write.step.unit", "MM"), Interface_Static.SetIVal_s("write.surfacecurve.mode", 1)):
        assert ok
    w = STEPCAFControl_Writer()
    w.SetColorMode(True)
    w.SetNameMode(True)
    w.Transfer(doc, STEPControl_AsIs)
    h = APIHeaderSection_MakeHeader(w.ChangeWriter().Model())
    H = TCollection_HAsciiString
    h.SetName(H(title))
    h.SetAuthorValue(1, H("T. van den Heuvel"))
    h.SetOrganizationValue(1, H("University of Waterloo, CHE 482"))
    h.SetOriginatingSystem(H("Heat Recovery CAD set"))
    h.SetDescriptionValue(1, H("Preliminary design, not for fabrication"))
    if w.Write(path) != IFSelect_RetDone:
        raise IOError(path)


def read(path):
    """Read a STEP file back: solids, how many are valid, volume, bounding box and product names."""
    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    app.NewDocument(TCollection_ExtendedString("MDTV-XCAF"), doc)
    r = STEPCAFControl_Reader()
    r.SetColorMode(True)
    r.SetNameMode(True)
    if r.ReadFile(path) != IFSelect_RetDone:
        raise IOError(path)
    r.Transfer(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ls, al = TDF_LabelSequence(), TDF_LabelSequence()
    st.GetFreeShapes(ls)
    st.GetShapes(al)
    sh = cq.Shape.cast(st.GetShape_s(ls.Value(1)))
    so = sh.Solids()
    b = sh.BoundingBox()
    return dict(solids=len(so), valid=sum(cq.Shape.cast(s.wrapped.Located(TopLoc_Location())).isValid() for s in so), volume=sum(s.Volume() for s in so) / 1e9, box=[round(v) for v in (b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax)], products=al.Length())
