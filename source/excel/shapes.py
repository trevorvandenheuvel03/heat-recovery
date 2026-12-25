"""Drawing objects for the workbook: boxes, live text boxes and connectors, written as DrawingML.

openpyxl cannot write shapes, so the builder lists them (map_tabs.py) and make_xlsm.py turns the list into XML with this file.
Positions are in pixels from the top-left corner of the sheet, sizes of type in hundredths of a point.
"""
import uuid
from xml.sax.saxutils import escape, quoteattr

E = 9525
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
NS = uuid.UUID("6b1e2c47-3a58-4c4e-9d21-48a2f0c3b9e5")
SITE = {"t": 0, "l": 1, "b": 2, "r": 3}


def emu(v):
    return int(round(v * E))


def _rpr(tag, r):
    return (f'<a:{tag} lang="en-US" sz="{r.get("sz", 900)}" b="{int(r.get("b", 0))}" i="{int(r.get("i", 0))}"><a:solidFill><a:srgbClr val="{r.get("col", "262626")}"/></a:solidFill>'
            '<a:latin typeface="Arial"/><a:cs typeface="Arial"/>' + f"</a:{tag}>")


def _para(runs, al, sid, link):
    """One paragraph. A linked paragraph holds a field that Excel refreshes from the cell; other programs show the saved text."""
    out = f'<a:p><a:pPr algn="{al}"/>'
    for r in runs:
        t = escape(str(r["t"]))
        if link:
            out += f'<a:fld id="{{{str(uuid.uuid5(NS, "map" + str(sid))).upper()}}}" type="TxLink">{_rpr("rPr", r)}<a:pPr algn="{al}"/><a:t>{t}</a:t></a:fld>'
        else:
            out += f'<a:r>{_rpr("rPr", r)}<a:t>{t}</a:t></a:r>'
    return out + _rpr("endParaRPr", runs[-1] if runs else {}) + "</a:p>"


def shape(s, sid, rid=None):
    """A box with text. s: x, y, w, h, prst, fill, line, lw, paras, al, anchor, ins, ref (cell shown), link (tab opened by a click), adj."""
    click = f'<a:hlinkClick r:id="{rid}" tooltip={quoteattr("Open " + s["link"])}/>' if rid else ""
    fill = f'<a:solidFill><a:srgbClr val="{s["fill"]}"/></a:solidFill>' if s.get("fill") else "<a:noFill/>"
    line = f'<a:ln w="{s.get("lw", 9525)}"><a:solidFill><a:srgbClr val="{s["line"]}"/></a:solidFill>' + (f'<a:prstDash val="{s["dash"]}"/>' if s.get("dash") else "") + "</a:ln>" if s.get("line") else "<a:ln><a:noFill/></a:ln>"
    l_, t_, r_, b_ = (emu(v) for v in s.get("ins", (5, 3, 5, 3)))
    adj = "".join(f'<a:gd name="{k}" fmla="val {v}"/>' for k, v in (s.get("adj") or {}).items())
    paras = "".join(_para(p, s.get("al", "ctr"), sid, bool(s.get("ref"))) for p in s["paras"]) if s.get("paras") else f'<a:p>{_rpr("endParaRPr", {})}</a:p>'
    box = ' txBox="1"' if s.get("ref") or s.get("text") else ""
    x, y, w, h = (emu(s[k]) for k in "xywh")
    return (f'<absoluteAnchor><pos x="{x}" y="{y}"/><ext cx="{w}" cy="{h}"/><sp {A} {R} macro="" textlink={quoteattr(s.get("ref", ""))}><nvSpPr><cNvPr id="{sid}" name={quoteattr(s.get("name", "Shape") + " " + str(sid))}>{click}</cNvPr><cNvSpPr{box}/></nvSpPr>'
            f'<spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="{s.get("prst", "rect")}"><a:avLst>{adj}</a:avLst></a:prstGeom>'
            + fill + line + f'</spPr><txBody><a:bodyPr{' vert="vert270"' if s.get("vert") else ""} vertOverflow="overflow" horzOverflow="overflow" wrap="square" lIns="{l_}" tIns="{t_}" rIns="{r_}" bIns="{b_}" rtlCol="0" anchor="{s.get("anchor", "ctr")}"/><a:lstStyle/>'
            + paras + "</txBody></sp><clientData/></absoluteAnchor>")


def point(s, side, at=0.5):
    x, y, w, h = s["x"], s["y"], s["w"], s["h"]
    return {"l": (x, y + h * at), "r": (x + w, y + h * at), "t": (x + w * at, y), "b": (x + w * at, y + h)}[side]


def connector(c, sid, ids, boxes):
    """A line with an arrow head, or an elbow made of three straight lines, which looks the same in every program that opens the file.
    c: from/to = (key, side) for boxes or (x, y) for a free end; bend = share of the run before the turn; head = 0 for no arrow."""
    a, b = (point(boxes[q[0]], q[1]) if isinstance(q[0], str) else q for q in (c["from"], c["to"]))
    pts = [a, b]
    if abs(a[0] - b[0]) > 0.5 and abs(a[1] - b[1]) > 0.5:
        xm = a[0] + (b[0] - a[0]) * c.get("bend", 0.5)
        pts = [a, (xm, a[1]), (xm, b[1]), b]
    out = ""
    for i, ((x1, y1), (x2, y2)) in enumerate(zip(pts, pts[1:])):
        X, Y, W, H = emu(min(x1, x2)), emu(min(y1, y2)), emu(abs(x2 - x1)), emu(abs(y2 - y1))
        flip = (' flipH="1"' if x2 < x1 else "") + (' flipV="1"' if y2 < y1 else "")
        glue = ""
        for tag, q, here in (("stCxn", c["from"], i == 0), ("endCxn", c["to"], i == len(pts) - 2)):
            if len(pts) == 2 and here and isinstance(q[0], str) and boxes[q[0]].get("prst", "rect") in ("rect", "roundRect"):
                glue += f'<a:{tag} id="{ids[q[0]]}" idx="{SITE[q[1]]}"/>'
        head = '<a:tailEnd type="triangle" w="med" len="med"/>' if c.get("head", 1) and i == len(pts) - 2 else ""
        out += (f'<absoluteAnchor><pos x="{X}" y="{Y}"/><ext cx="{W}" cy="{H}"/><cxnSp {A} macro=""><nvCxnSpPr><cNvPr id="{sid}" name="Line {sid}"/><cNvCxnSpPr>{glue}</cNvCxnSpPr></nvCxnSpPr>'
                f'<spPr><a:xfrm{flip}><a:off x="{X}" y="{Y}"/><a:ext cx="{W}" cy="{H}"/></a:xfrm><a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
                f'<a:ln w="{c.get("lw", 15875)}" cap="rnd"><a:solidFill><a:srgbClr val="{c.get("col", "7F7F7F")}"/></a:solidFill><a:round/>{head}</a:ln></spPr></cxnSp><clientData/></absoluteAnchor>')
        sid += 1
    return out, sid


def render(spec, first_id, text_of):
    """Every object of one tab. spec: {"boxes": [...], "lines": [...]}. Returns the XML, the relationships for the links, and the next free id."""
    ids, boxes, rels, xml = {}, {}, {}, ""
    sid = first_id
    for s in spec["boxes"]:
        ids[s.get("key", f"#{sid}")] = sid
        boxes[s.get("key", f"#{sid}")] = s
        sid += 1
    number = {id(s): ids[k] for k, s in boxes.items()}

    def put(s):
        n, rid = number[id(s)], None
        if s.get("link"):
            rid = rels.setdefault(s["link"], f"rIdMap{len(rels) + 1}")
        if s.get("ref"):
            s = {**s, "paras": [[{**s["font"], "t": text_of(s["ref"])}]]}
        return shape(s, n, rid)

    xml += "".join(put(s) for s in spec["boxes"] if s.get("back"))        # panels first, then lines, then boxes on top of them
    for c in spec["lines"]:
        t, sid = connector(c, sid, ids, boxes)
        xml += t
    xml += "".join(put(s) for s in spec["boxes"] if not s.get("back"))
    return xml, rels, sid
