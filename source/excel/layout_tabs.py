"""Tabs that tie the workbook to the drawings: Piping and Drawings, the redesign sweep on Sensitivity, and the last band of the Dashboard.

build_model.py calls these with its own namespace, after the design tabs exist. Lengths, fittings and levels come from the
3D model (cad/system/layout.json); every flow, temperature, size and check is a formula on the live case.
"""
import json
import math
import pathlib
from types import SimpleNamespace

from openpyxl.styles import Alignment, Border, Side
from openpyxl.utils import get_column_letter as CL

from xlkit import NAVY, LGREY, fill, font, hair, thin

HERE = pathlib.Path(__file__).resolve().parent
LAY = json.load(open(HERE.parent / "cad" / "system" / "layout.json"))
EPS = 0.0457                                                                       # mm, commercial steel


def ns(d):
    return SimpleNamespace(**{k: v for k, v in d.items() if not k.startswith("__")})


# ====================================================================================== Piping
def piping(d):
    g = ns(d)
    S, I, HO, MX, name = g.S, g.I, g.HO, g.MX, g.name
    HXR, HXN, TB = g.HX["S2"]["rows"], g.HXN, g.TB
    pp = S["Piping"]
    LAST = 32
    W = dict(B=46, C=10, D=10, E=7, F=9, G=9, N=6, O=8, P=9, Q=9, R=10, S=9, T=8, U=8, V=9, W=9, X=9, Y=6, Z=9, AA=9, AB=8, AC=9, AD=6, AE=8, AF=8)
    for c in "HIJKLM":
        W[c] = 6.5
    for c, w in W.items():
        pp.ws.column_dimensions[c].width = w
    pp.title("Piping and Layout", None, LAST, units="SI units as listed")
    P = {}
    ho = lambda k: f"'Hot Oil Loop'!{HO[k]}"
    lastc = CL(3 + HXN)
    hr = lambda k: f"'Data Sheets'!$D${HXR[k]}:${lastc}${HXR[k]}"
    mr = lambda k: f"'Mechanical'!$D${MX[k]}:${lastc}${MX[k]}"
    lab = lambda r, t, **k: pp.put(r, 2, t, "label", **k)
    note = lambda r, t, c=5: pp.put(r, c, t, "note")
    KN = [14, 8, 100, 340, 20, 60]                                               # Crane TP-410 equivalent lengths
    n_lines, n_circ = len(LAY["lines"]), len(LAY["circuit"])
    # row plan
    R_SW, R_CH = 5, 12
    R_EQ = R_CH + 19
    R_LL = R_EQ + 22
    R_CI = R_LL + 4 + n_lines + 2
    R_DP = R_CI + 2 + n_circ + 2
    R_PR = R_DP + 13
    R_PU = R_PR + 11
    R_OL = R_PU + 15
    R_FX = R_OL + 22
    R_TH = R_FX + 13
    R_DU = R_TH + 14
    R_BV = R_DU + 15
    R_TA = R_BV + 8

    # ------------------------------------------------------------------ standard tables first, so the addresses are known
    pp.section(R_TA, "Standard tables", 2, LAST)
    t0 = R_TA + 1
    pp.heads(t0, 2, ["Crane friction factor, fully turbulent", "NPS", "f_T"], height=15)
    for i, (nps, ft) in enumerate(((2, 0.019), (3, 0.018), (4, 0.017), (6, 0.015), (8, 0.014), (10, 0.014), (12, 0.013), (14, 0.013), (16, 0.013), (18, 0.012), (20, 0.012), (24, 0.012))):
        pp.put(t0 + 1 + i, 3, nps, "const", "int")
        pp.put(t0 + 1 + i, 4, ft, "const", "n3")
    FTN, FTV = f"$C${t0 + 1}:$C${t0 + 12}", f"$D${t0 + 1}:$D${t0 + 12}"
    pp.heads(t0, 6, ["Valve NPS", "Kv, m³/h"], num=True)
    for i, (nps, kv) in enumerate(((2, 40), (3, 100), (4, 160), (6, 400), (8, 630), (10, 1000), (12, 1600))):
        pp.put(t0 + 1 + i, 6, nps, "const", "int")
        pp.put(t0 + 1 + i, 7, kv, "const", "n0")
    KVN, KVV = f"$F${t0 + 1}:$F${t0 + 7}", f"$G${t0 + 1}:$G${t0 + 7}"
    pp.heads(t0, 16, ["Motor, kW"], num=True)
    for i, kw in enumerate((7.5, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90, 110, 132, 160, 200, 250)):
        pp.put(t0 + 1 + i, 16, kw, "const", "n1")
    MOT = f"$P${t0 + 1}:$P${t0 + 16}"
    pp.heads(t0, 18, ["Tank ID, mm", "Volume, m³"], num=True, wrap=False)
    for i, dd in enumerate((900, 1050, 1200, 1350, 1500, 1650, 1800, 2000, 2200, 2400, 2700, 3000)):
        rr = t0 + 1 + i
        pp.put(rr, 18, dd, "const", "n0")
        pp.put(rr, 19, f"=PI()/4*(R{rr}/1000)^2*2*R{rr}/1000+2*0.1309*(R{rr}/1000)^3", "calc", "n2")
    TKD, TKV = f"$R${t0 + 1}:$R${t0 + 12}", f"$S${t0 + 1}:$S${t0 + 12}"
    pp.put(t0 + 14, 18, "Tank length is twice the diameter; 2:1 heads", "note")
    # oil circuits through the coil: the fewest that keep the oil under 3 m/s and 200 kPa
    c0 = t0 + 19
    pp.heads(c0, 2, ["Oil circuits through the WHRU coil", "Share", "Passes", "Circuits", "m/s", "Re", "f"], wrap=True, height=15)
    for c, t in ((9, "kPa"), (10, "OK")):
        pp.heads(c0, c, [t], num=True)
    a_i, d_i = f"(PI()/4*{I['co_di']}^2)", I["co_di"]
    for i, e in enumerate(("=1/3", 0.5, 1, 2, 3, 4, 5, 6, 8, 10, 12)):
        rr = c0 + 1 + i
        pp.put(rr, 3, e, "const", "n2")
        pp.put(rr, 4, f"=ROUNDUP({ho('c_rows')}/C{rr}-1E-9,0)", "calc", "int")
        pp.put(rr, 5, f"=ROUNDUP({ho('c_nt')}*C{rr}-1E-9,0)", "calc", "int")
        pp.put(rr, 6, f"={ho('m3h')}/3600/(E{rr}*{a_i})", "calc", "n2")
        pp.put(rr, 7, f"={I['oilRho']}*F{rr}*{d_i}/{I['oil_mu']}", "calc", "n0")
        pp.put(rr, 8, f"=IF(G{rr}>0,1/(0.79*LN(MAX(G{rr},3000))-1.64)^2,0)", "calc", "n4")
        pp.put(rr, 9, f"=(H{rr}*D{rr}*{ho('c_lt')}/{d_i}+1.5*D{rr})*{I['oilRho']}*F{rr}^2/2000", "calc", '[>=1000]#,##0_);#,##0.0_)')
        pp.put(rr, 10, f"=IF(AND(F{rr}<=3,I{rr}<=200),1,0)", "calc", "flag", align="center")
    CIR = (c0 + 1, c0 + 11)
    pick = f"IFERROR(MATCH(1,$J${CIR[0]}:$J${CIR[1]},0),11)"
    pp.put(c0 + 12, 2, "Picked: the first that is under 3 m/s and 200 kPa", "note")
    P["passes"], P["circuits"], P["coilV"], P["coilDp"] = (f"INDEX(${c}${CIR[0]}:${c}${CIR[1]},{pick})" for c in "DEFI")
    END = c0 + 13

    # ------------------------------------------------------------------ live exchangers behind the layout
    pp.section(R_EQ, "Live exchangers behind the layout", 2, LAST)
    _heads(pp, R_EQ + 1, 2, [("Item", "left"), ("E-01", "right"), ("E-03", "right"), ("Unit", "left")])
    eq = [("pos", "Column on Data Sheets and Mechanical", "", None, "int"), ("tag", "Tag in the live case", "", hr("id"), None), ("np", "Shells in parallel", "", hr("np"), "int"), ("ns", "Shells in series", "", hr("ns"), "int"),
          ("sid", "Shell inside diameter", "in.", hr("sid"), "n2"), ("nt", "Tubes per shell", "", hr("nt"), "int"), ("q", "Duty", "kW", hr("q"), "n0"), ("dpT", "Tube-side pressure drop", "kPa", hr("dpT"), "n1"), ("dpS", "Shell-side pressure drop", "kPa", hr("dpS"), "n1"),
          ("mT", "Tube-side flow, one shell", "kg/s", mr("T1m"), "n2"), ("mS", "Shell-side flow in, one shell", "kg/s", mr("S1m"), "n2"), ("pT", "Tube-side design pressure", "kPag", mr("pT"), "n0"), ("pS", "Shell-side design pressure", "kPag", mr("pS"), "n0"),
          ("thi", "Hot side in", "°C", hr("thi"), "n1"), ("tho", "Hot side out", "°C", hr("tho"), "n1"), ("tci", "Cold side in", "°C", hr("tci"), "n1"), ("tco", "Cold side out", "°C", hr("tco"), "n1"), ("dry", "Weight empty, one shell", "kg", mr("dry"), "n0")]
    for i, (k_, t, u, rng, fmt) in enumerate(eq):
        rr = R_EQ + 2 + i
        lab(rr, t)
        for j, (e, cold) in enumerate((("E1", "C2"), ("E3", "C5"))):
            c = 3 + j
            if k_ == "pos":
                f_ = f"=IFERROR(MATCH(1,INDEX(({hr('cold')}=\"{cold}\")*({hr('oil')}={1 if e == 'E1' else 0})*({hr('coil')}=0),0),0),0)"
            else:
                z = '"not used"' if k_ == "tag" else "0"
                f_ = f"=IF({CL(c)}${R_EQ + 2}=0,{z},N(INDEX({rng},{CL(c)}${R_EQ + 2})))" if k_ != "tag" else f"=IF({CL(c)}${R_EQ + 2}=0,{z},INDEX({rng},{CL(c)}${R_EQ + 2}))"
            pp.put(rr, c, f_, "calc", fmt, align="right")
            P[e + k_] = f"${CL(c)}${rr}"
        pp.put(rr, 5, u, "note")
    p = P
    mv = lambda e, k: f"IF({p[e + 'pos']}=0,0,INDEX({mr(k)},{p[e + 'pos']}))"

    # ------------------------------------------------------------------ line list
    pp.section(R_LL, "Line list", 2, LAST, note="NPS drawn, length and fittings from the 3D model")
    H1 = ["Line and service", "NPS drawn", "NPS used", "Sch.", "Bore, mm", "Length, m", "Elbow", "Gate", "Check", "Globe", "Tee, run", "Tee, branch", "Legs", "Other K", "Flow, kg/s", "Density", "Visc., Pa·s", "m/s", "f", "K", "Loss, kPa", "ρv²", "ρv² limit", "OK",
          "Volume, m³", "Steel, kg", "Wall, mm", "Needed, mm", "OK", "Insul., mm", "Heat lost, kW"]
    pp.heads(R_LL + 1, 2, H1, height=26)
    lab(R_LL + 2, "Equivalent length of each fitting, L/D (Crane TP-410)")
    for j, v in enumerate(KN):
        pp.put(R_LL + 2, 8 + j, v, "const", "int")
    KROW = f"$H${R_LL + 2}:$M${R_LL + 2}"
    q_on = f"{ho('q')}>0"
    mo, sup, ret = ho("mOil"), ho("supply"), ho("ret")
    ma = f"({p['E1mS']}*{p['E1np']})"
    n1 = f"MAX(1,{p['E1np']})"
    rv = f"(1/({g.K['MECH']['vapFrac']}/1.13+(1-{g.K['MECH']['vapFrac']})/{I['amine_rho']}))"
    gas = lambda pr, t: f"(({pr}+101.3)*{I['gas_mw']}/({I['gas_z']}*8.314*({t}+273.15)))"
    rlo, rhi = gas(I["p_C5"], f"(({p['E3tci']}+{p['E3tco']})/2)"), gas(I["p_H1"], f"(({p['E3thi']}+{p['E3tho']})/2)")
    mg = f"({p['E3mT']}*{p['E3np']})"
    byp = "$C$%d" % (R_BV + 1)
    B2 = lambda e: f"IF({p['E1np']}>=2,{e},0)"
    svc = {"HO": (I["oilRho"], I["oil_mu"]), "AL": (I["amine_rho"], I["amine_mu"]), "AV": (rv, "0.000013"), "GL": (rlo, I["gas_mu"]), "GH": (rhi, I["gas_mu"])}
    boil = I["c2Out"]
    SPEC = {"HO-101": ("HO", mo, sup, 2230), "HO-102": ("HO", f"{mo}/{n1}", sup, 2230), "HO-103": ("HO", f"{mo}/{n1}", ret, 2230), "HO-104": ("HO", mo, ret, 2230), "HO-105A": ("HO", mo, ret, 2230), "HO-105B": ("HO", mo, ret, 2230), "HO-106": ("HO", mo, ret, 2230),
            "HO-107": ("HO", mo, ret, 2230), "HO-108": ("HO", f"0.65*{mo}", sup, 8100), "HO-109": ("HO", "0", "60", 2230), "AM-101": ("AL", ma, boil, 744), "AM-102": ("AL", f"{ma}/{n1}", boil, 744), "AM-103": ("AV", f"{ma}/{n1}", boil, 2230),
            "AM-103a": ("AV", f"{ma}/{n1}/2", boil, 2230), "AM-103b": ("AV", f"{ma}/{n1}/2", boil, 2230), "AM-104": ("AV", B2(f"{ma}/{n1}"), boil, 2230), "AM-104a": ("AV", B2(f"{ma}/{n1}/2"), boil, 2230), "AM-104b": ("AV", B2(f"{ma}/{n1}/2"), boil, 2230),
            "NG-101": ("GL", mg, p["E3tci"], 5950), "NG-102": ("GL", mg, p["E3tco"], 5950), "NG-103": ("GH", mg, p["E3thi"], 5950), "NG-104": ("GH", mg, p["E3tho"], 5950), "NG-105": ("GH", f"{byp}*{mg}", p["E3thi"], 5950)}
    PD = {"HO": I["p_OIL"], "AL": p["E1pS"], "AV": p["E1pS"], "GL": p["E3pS"], "GH": p["E3pT"]}
    PN, PO = f"'Mechanical'!{TB['PN']}", f"'Mechanical'!{TB['PO']}"
    BST, B80 = f"'Mechanical'!{TB['PS']}", f"'Mechanical'!{TB['PH']}"

    def hyd(rr, sch):
        """Bore, velocity, friction, K, loss and momentum on one row."""
        pp.put(rr, 6, f"=INDEX({B80 if sch == '80' else BST},MATCH(D{rr},{PN},0))", "calc", "n1")
        pp.put(rr, 19, f"=P{rr}/Q{rr}/(PI()/4*(F{rr}/1000)^2)", "calc", "n2")
        re = f"(Q{rr}*S{rr}*F{rr}/1000/R{rr})"
        pp.put(rr, 20, f"=IF({re}=0,0,IF({re}<2300,64/MAX({re},1),0.25/LOG10({EPS}/(3.7*F{rr})+5.74/{re}^0.9)^2))", "calc", "n4")
        pp.put(rr, 21, f"=SUMPRODUCT({KROW},H{rr}:M{rr})*INDEX({FTV},MATCH(D{rr},{FTN},0))/N{rr}+O{rr}", "calc", "n2")
        pp.put(rr, 22, f"=(T{rr}*G{rr}/N{rr}/(F{rr}/1000)+U{rr})*W{rr}/2000", "calc", "n2")
        pp.put(rr, 23, f"=Q{rr}*S{rr}^2", "calc", "n0")

    L0 = R_LL + 3
    LR = {}
    for i, ln in enumerate(LAY["lines"]):
        rr = L0 + i
        no = ln["no"]
        LR[no] = rr
        kind, flow, T, lim = SPEC[no]
        rho, mu = svc[kind]
        lab(rr, f"{no}  {ln['service']}")
        pp.put(rr, 3, ln["nps"], "const", "int")
        need = f"SQRT(4*P{rr}/(PI()*SQRT(X{rr}*Q{rr})))*1000"
        pp.put(rr, 4, f"=IF(OR(Sel_Pipe=\"As drawn\",P{rr}=0),C{rr},INDEX({PN},MIN(12,1+COUNTIF({B80 if ln['sch'] == '80' else BST},\"<\"&{need}))))", "calc", "int", bold=True)
        pp.put(rr, 5, ln["sch"], "const", align="right")
        pp.put(rr, 7, ln["L"], "const", "n2")
        for j, v in enumerate(ln["fit"]):
            pp.put(rr, 8 + j, v, "const", "int")
        pp.put(rr, 14, ln["legs"], "const", "int")
        pp.put(rr, 15, 0, "const", "n2")
        pp.put(rr, 16, f"=IF({q_on if kind[0] in 'HA' else p['E3pos'] + '>0'},{flow},0)", "calc", "n2")
        pp.put(rr, 17, f"={rho}" if kind[0] != "G" else f"=IF({p['E3pos']}>0,{rho},1)", "calc", "n1")
        pp.put(rr, 18, f"={mu}", "link" if "!" in mu else "calc", "0.0E+00")
        hyd(rr, ln["sch"])
        pp.put(rr, 24, lim, "const", "n0")
        pp.put(rr, 25, f"=IF(W{rr}<=X{rr}*1.01,1,0)", "calc", "flag", align="center")
        pp.put(rr, 26, f"=PI()/4*(F{rr}/1000)^2*G{rr}", "calc", "n3")
        od = f"INDEX({PO},MATCH(D{rr},{PN},0))"
        pp.put(rr, 28, f"=({od}-F{rr})/2", "calc", "n1")
        pp.put(rr, 27, f"=PI()*({od}-AB{rr})*AB{rr}*G{rr}*7850/10^6", "calc", "n0")
        pd_ = PD[kind]
        pp.put(rr, 29, f"=({pd_}/1000*{od}/(2*(138+0.4*{pd_}/1000))+3)/0.875", "calc", "n1")
        pp.put(rr, 30, f"=IF(AB{rr}>=AC{rr},1,0)", "calc", "flag", align="center")
        pp.put(rr, 31, ln["insul"], "const", "n0")
        pp.put(rr, 32, f"=IF(OR(AE{rr}=0,P{rr}=0),0,2*PI()*0.045*({T}+20)/LN(({od}/2+AE{rr})/({od}/2))*G{rr}/1000)", "calc", "n1")
        for cc in range(2, LAST + 1):
            pp.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    L1 = L0 + n_lines - 1
    pp.check_format(f"Y{L0}:Y{L1}")
    pp.check_format(f"AD{L0}:AD{L1}")
    HO0, HO1 = LR["HO-101"], LR["HO-109"]
    name("Line_First", "Piping", L0, 2)
    NG0, NG1 = LR["NG-101"], LR["NG-105"]
    note(L1 + 1, "ρv² limits are the nozzle limits of TEMA RCB-4.6 (3 m/s on the bypass HO-108). Wall needed: ASME B31.3, A106 Gr. B at 138 MPa, 3 mm corrosion, 12.5 % mill tolerance. Lines not used by the live case show no flow.", 2)
    for c in range(8, 15):
        pp.ws.column_dimensions[CL(c)].outlineLevel = 1

    # ------------------------------------------------------------------ hot-oil circuit
    pp.section(R_CI, "Hot-oil circuit, longer path", 2, LAST)
    pp.heads(R_CI + 1, 2, H1[:22], height=26)
    C0 = R_CI + 2
    CR = {}
    red = lambda small, big: f"(INDEX({BST},MATCH({small},{PN},0))/INDEX({BST},MATCH({big},{PN},0)))^2"
    kv_nps = f"$C${R_DP + 9}"
    down = lambda n, line: f"INDEX({PN},MAX(1,MATCH($D${LR[line]},{PN},0)-{n}))"
    for i, r in enumerate(LAY["circuit"]):
        rr = C0 + i
        nm = r["line"]
        CR[nm] = rr
        base = {"HO-105": "HO-105B"}.get(nm, nm)
        lab(rr, f"{nm}  {r['what']}" if nm.startswith("HO") else r["what"])
        pp.put(rr, 3, r["nps"], "const", "int")
        if base in LR:
            pp.put(rr, 4, f"=D{LR[base]}", "calc", "int", bold=True)
            pp.put(rr, 7, f"=G{LR[base]}/N{LR[base]}", "calc", "n2")
            pp.put(rr, 16, f"=P{LR[base]}", "calc", "n2")
        else:
            pp.put(rr, 4, f"=IF(Sel_Pipe=\"As drawn\",C{rr}," + (down(2, "HO-106") if "P-01" in nm else kv_nps) + ")", "calc", "int", bold=True)
            pp.put(rr, 7, 0, "const", "n2")
            pp.put(rr, 16, f"=P{LR['HO-101']}", "calc", "n2")
        pp.put(rr, 5, "STD", "const", align="right")
        for j, v in enumerate(r["fit"]):
            pp.put(rr, 8 + j, v, "const", "int")
        pp.put(rr, 14, 1, "const", "int")
        if "P-01" in nm:
            pp.put(rr, 15, f"=0.5*(1-{red(f'D{rr}', '$D$%d' % LR['HO-106'])})^2", "calc", "n2")
        elif "TV-102" in nm:
            pp.put(rr, 15, f"=0.25*(1-{red(f'D{rr}', '$D$%d' % LR['HO-101'])})+0.5*(1-{red(f'D{rr}', '$D$%d' % LR['HO-101'])})^2", "calc", "n2")
        elif nm == "HO-105":
            pp.put(rr, 15, f"=0.25*(1-{red(down(1, 'HO-105B'), f'D{rr}')})/{red(down(1, 'HO-105B'), f'D{rr}')}^2", "calc", "n2")
        else:
            pp.put(rr, 15, 0, "const", "n2")
        pp.put(rr, 17, f"={I['oilRho']}", "link", "n1")
        pp.put(rr, 18, f"={I['oil_mu']}", "link", "0.0E+00")
        hyd(rr, "STD")
        for cc in range(2, 24):
            pp.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    C1 = C0 + n_circ - 1
    note(C1 + 1, "Reducers: Crane TP-410 for a 30° cone, on the smaller bore. The oil splits between the reboiler shells, so one shell branch carries the pressure drop.", 2)

    # ------------------------------------------------------------------ pressure drop
    pp.section(R_DP, "Loop pressure drop", 2, 13)
    pp.heads(R_DP + 1, 2, ["Item", "kPa", "Share"])
    kvr = f"$C${R_DP + 10}"
    X_ = f"({ho('m3h')}/3600/(0.61*SQRT(2*$C${R_DP + 11}*1000/{I['oilRho']})*PI()/4*(F{CR['HO-106']}/1000)^2))"
    items = [("coil", "WHRU coil, inside the tubes", f"=IF({q_on},{P['coilDp']},0)", "Circuit picked at the bottom of the tab"), ("e01", "E-01, inside the tubes", f"={p['E1dpT']}", "Data Sheets"),
             ("tv", "TV-102 three-way valve", f"=({ho('m3h')}/{kvr})^2*{I['oilRho']}/1000*100", "(Q / Kv)² × relative density, in bar"), ("fe", "FE-101 flow orifice, permanent loss", f"=IF({q_on},$C${R_DP + 11}*(1-({X_}^2/(1+{X_}^2))^(1.9/4)),0)", "ISO 5167: Δp (1 − β^1.9)"),
             ("st", "Suction strainer, part blocked", 10, "Allowance")]
    for i, (k_, t, f_, n) in enumerate(items):
        rr = R_DP + 2 + i
        lab(rr, t, indent=1)
        pp.put(rr, 3, f_, "input" if not isinstance(f_, str) else "calc", "n1")
        pp.put(rr, 4, f"=IF($C${R_DP + 8}>0,C{rr}/$C${R_DP + 8},0)", "calc", "pct0")
        note(rr, n)
        P["dp_" + k_] = f"$C${rr}"
    rr = R_DP + 7
    lab(rr, "Piping and fittings", indent=1)
    pp.put(rr, 3, f"=SUM(V{C0}:V{C1})", "calc", "n1")
    pp.put(rr, 4, f"=IF($C${R_DP + 8}>0,C{rr}/$C${R_DP + 8},0)", "calc", "pct0")
    note(rr, "Sum of the circuit above")
    P["dp_pipe"] = f"$C${rr}"
    rr = R_DP + 8
    lab(rr, "Calculated", bold=True)
    pp.put(rr, 3, f"=SUM(C{R_DP + 2}:C{R_DP + 7})", "calc", "n1", bold=True)
    pp.output(rr, 2, 4)
    P["dp"] = f"$C${rr}"
    pp.put(R_DP + 9, 2, "TV-102 size, NPS", "label")
    pp.put(R_DP + 9, 3, f"=IF(Sel_Pipe=\"As drawn\",8,INDEX({KVN},MIN(7,1+COUNTIF({KVV},\"<\"&{ho('m3h')}*SQRT({I['oilRho']}/1000*100/40)))))", "calc", "int")
    note(R_DP + 9, "Sized: the smallest valve that takes 40 kPa or less")
    P["dpv"] = R_DP + 9
    lab(R_DP + 10, "TV-102 capacity, Kv")
    pp.put(R_DP + 10, 3, f"=INDEX({KVV},MATCH(C{R_DP + 9},{KVN},0))", "calc", "n0")
    note(R_DP + 10, "Typical three-way globe valve ratings; confirm with the supplier")
    # the orifice differential sits beside the list so the block keeps its height
    lab(R_DP + 11, "FE-101 differential at design flow, kPa")
    pp.put(R_DP + 11, 3, 25, "input", "n0")

    # ------------------------------------------------------------------ pressures round the loop
    pp.section(R_PR, "Pressure around the loop (kPag)", 2, 13)
    lv = LAY["levels"]
    stat = lambda a, b: f"{I['oilRho']}*9.80665*({a}-{b})/1000"
    v = lambda nm: f"$V${CR[nm]}"
    Z_ = {k: f"$H${R_PU + 1 + i}" for i, k in enumerate(("tank", "pump", "coil", "supply", "ein", "eout"))}
    pr = [("hdr", "Return header, fixed by TK-01", f"=$C${R_PU + 8}+{stat(Z_['tank'], Z_['pump'])}"), ("suc", "Pump suction", f"=C{R_PR + 1}-{v('HO-105')}-{P['dp_st']}"), ("dis", "Pump discharge, rated", f"=C{R_PR + 2}+Loop_Dp"),
          ("wi", "WHRU inlet", f"=C{R_PR + 3}-(Loop_Dp-{P['dp']})-{v('P-01 nozzle')}-{v('HO-106')}-{P['dp_fe']}+{stat(Z_['pump'], Z_['coil'])}"), ("wo", "WHRU outlet", f"=C{R_PR + 4}-{P['dp_coil']}"),
          ("ei", "E-01 inlet", f"=C{R_PR + 5}-{v('HO-101')}-{P['dp_tv']}-{v('TV-102 body ends')}-{v('HO-102')}+{stat(Z_['coil'], Z_['ein'])}"), ("eo", "E-01 outlet", f"=C{R_PR + 6}-{P['dp_e01']}+{stat(Z_['ein'], Z_['eout'])}"),
          ("bk", "Back at the return header", f"=C{R_PR + 7}-{v('HO-103')}-{v('HO-104')}+{stat(Z_['eout'], Z_['pump'])}")]
    for i, (k_, t, f_) in enumerate(pr):
        rr = R_PR + 1 + i
        lab(rr, t)
        pp.put(rr, 3, f_, "calc", "n1")
        P["p_" + k_] = f"$C${rr}"
    lab(R_PR + 9, "Closing error")
    pp.put(R_PR + 9, 3, f"=C{R_PR + 8}-C{R_PR + 1}", "calc", "n3")
    P["p_err"] = f"$C${R_PR + 9}"
    note(R_PR + 4, "The margin between rated and calculated is taken by the discharge valve")
    note(R_PR + 9, "Zero: every loss and every level is counted once")

    # ------------------------------------------------------------------ pump
    pp.section(R_PU, "Pump P-01A/B, one running and one spare", 2, 13)
    lev = [("tank", "Tank liquid", lv["tank"]), ("pump", "Pump centre line", lv["pump"]), ("coil", "WHRU nozzles", lv["coil"]), ("supply", "Supply header", lv["supply"]), ("ein", "E-01 oil inlet flange", 2.715), ("eout", "E-01 oil outlet flange", 1.245)]
    for i, (k_, t, z) in enumerate(lev):
        pp.put(R_PU + 1 + i, 6, t, "label")
        pp.put(R_PU + 1 + i, 8, z, "input", "n3")
        pp.put(R_PU + 1 + i, 9, "m above grade", "note")
    segm = f"(T{CR['HO-104']}*1/(F{CR['HO-104']}/1000)+20*INDEX({FTV},MATCH(D{CR['HO-104']},{FTN},0)))*W{CR['HO-104']}/2000"
    pu = [("Q", "Flow", "m³/h", f"={ho('m3h')}", "n1"), ("rated", "Rated pressure rise", "kPa", "=Loop_Dp", "n0"), ("head", "Head", "m", f"=C{R_PU + 2}*1000/{I['oilRho']}/9.80665", "n1"), ("shaft", "Shaft power", "kW", f"=C{R_PU + 1}/3600*C{R_PU + 2}/{I['pumpEff']}", "n1"),
          ("motor", "Motor", "kW", f"=IF(Sel_Pipe=\"As drawn\",{LAY['motor']},INDEX({MOT},MIN(16,1+COUNTIF({MOT},\"<\"&1.15*C{R_PU + 4}))))", "n1"), ("margin", "Design margin on the pressure rise", "", 0.33, "pct0"),
          ("patm", "Atmospheric pressure at site", "kPa", 92, "n0"), ("pn2", "Nitrogen blanket on TK-01", "kPag", 100, "n0"), ("pv", "Oil vapour pressure, allowance", "kPa", 2, "n0"),
          ("sl", "Suction losses", "kPa", f"={v('HO-105')}+{P['dp_st']}+{segm}", "n1"), ("npsh", "NPSH available", "m", f"=(C{R_PU + 7}+C{R_PU + 8}-C{R_PU + 9}-C{R_PU + 10})*1000/{I['oilRho']}/9.80665+{Z_['tank']}-{Z_['pump']}", "n1"),
          ("layDp", "Pressure rise the layout asks for", "kPa", f"=CEILING({P['dp']}*(1+C{R_PU + 6})-0.000001,10)", "n0")]
    for i, (k_, t, u, f_, fmt) in enumerate(pu):
        rr = R_PU + 1 + i
        lab(rr, t)
        pp.put(rr, 3, f_, "input" if not isinstance(f_, str) else ("link" if k_ in ("Q",) else "calc"), fmt)
        pp.put(rr, 4, u, "note")
        P["pu_" + k_] = f"$C${rr}"
    lab(R_PU + 13, "Pressure rise used by the model", bold=True)
    pp.put(R_PU + 13, 3, f"=IF(AND(Sel_Loop=\"From the layout\",{P['dp']}>0),{P['pu_layDp']},{I['loopDp']})", "calc", "n0", bold=True)
    pp.put(R_PU + 13, 4, "kPa", "note")
    note(R_PU + 13, "Feeds Hot Oil Loop; the switch on Inputs picks this or the design value")
    name("Loop_Dp", "Piping", R_PU + 13, 3)

    # ------------------------------------------------------------------ oil inventory, tank, metal
    pp.section(R_OL, "Oil volume, expansion tank TK-01 and heated metal", 2, 13)
    e1 = lambda k: mv("E1", k)
    ti = f"({I['tubeOd']}-2*{g.K['MECH']['tubeWall']}/1000)"
    tubem = f"({ho('c_nt')}*{ho('c_rows')}*{ho('c_lt')})"
    cw = f"({ho('c_nt')}*{I['co_pt']})"
    sh_ = f"({p['E1np']}*{p['E1ns']})"
    finkg = f"({I['co_fn']}*PI()/4*(({I['co_do']}+2*{I['co_fh']})^2-{I['co_do']}^2)*{I['co_ft']}*7850+PI()/4*({I['co_do']}^2-{I['co_di']}^2)*7850)"
    T_ID, T_VOL, need = f"$C${R_OL + 9}", f"$C${R_OL + 11}", f"$C${R_OL + 8}"
    ol = [("pipe", "Pipes", "m³", f"=IF({q_on},SUM(Z{HO0}:Z{HO1}),0)", "n2", "Lengths and bores of HO-101 to HO-109"),
          ("coil", "WHRU coil and headers", "m³", f"=IF({q_on},{tubem}*{a_i}+2*PI()/4*(F{LR['HO-101']}/1000)^2*({cw}+0.12),0)", "n2", ""),
          ("reb", "Reboiler tubes, channel and floating head", "m³", f"={sh_}*({e1('nt')}*PI()/4*{ti}^2*{I['tubeL']}+PI()/4*({e1('ID')}/1000)^2*({e1('chL')}+0.22*{e1('ID')})/1000+PI()/4*({e1('otl')}/1000)^2*0.17)", "n2", ""),
          ("tot", "Oil in circulation", "m³", f"=SUM(C{R_OL + 1}:C{R_OL + 3})", "n2", ""),
          ("cold", "Coldest start", "°C", -40, "n0", "Northern Alberta and BC winter"),
          ("beta", "Thermal expansion of the oil", "1/K", 0.0008, "0.00000", "Supplier data sheets, typical"),
          ("dv", "Expansion from the coldest start", "m³", f"=C{R_OL + 4}*C{R_OL + 6}*({sup}-C{R_OL + 5})", "n2", ""),
          ("need", "Tank volume needed", "m³", f"=C{R_OL + 7}/0.5", "n2", "Level moves from 25 to 75 %"),
          ("id", "Tank inside diameter", "mm", f"=IF(Sel_Pipe=\"As drawn\",{LAY['tank']['ID']:.0f},INDEX({TKD},MIN(12,1+COUNTIF({TKV},\"<\"&{need}))))", "n0", "Drawn, or the smallest of the table that is large enough"),
          ("tt", "Tank length between tangents", "mm", f"=2*C{R_OL + 9}", "n0", ""),
          ("vol", "Tank volume", "m³", f"=PI()/4*({T_ID}/1000)^2*C{R_OL + 10}/1000+2*0.1309*({T_ID}/1000)^3", "n2", "2:1 heads"),
          ("t", "Tank wall", "mm", LAY["tank"]["t"], "n1", "3/8 in. plate"),
          ("tn", "Wall needed", "mm", f"=0.35*{T_ID}/2/(138*0.85-0.6*0.35)+3", "n1", "UG-27 at 350 kPag, E = 0.85, 3 mm corrosion"),
          ("mp", "Heated metal: pipes", "kg", f"=IF({q_on},SUM(AA{HO0}:AA{HO1}),0)", "n0", ""),
          ("mc", "Heated metal: coil", "kg", f"=IF({q_on},{tubem}*{finkg},0)", "n0", "Tubes and fins"),
          ("me", "Heated metal: reboiler tubes, channel, tubesheets", "kg", f"={sh_}*({e1('kT')}+{e1('kC')}+{e1('kP')})", "n0", "Mech"),
          ("mf", "Heat capacity multiplier for metal", "x", f"=IF(C{R_OL + 4}>0,1+SUM(C{R_OL + 14}:C{R_OL + 16})*0.5/(C{R_OL + 4}*{I['oilRho']}*{I['oilCp']}),1)", "x", "Steel at 0.50 kJ/kg·K")]
    for i, (k_, t, u, f_, fmt, n) in enumerate(ol):
        rr = R_OL + 1 + i
        lab(rr, t, bold=k_ in ("tot", "vol"))
        pp.put(rr, 3, f_, "input" if not isinstance(f_, str) else "calc", fmt, bold=k_ in ("tot", "vol"))
        pp.put(rr, 4, u, "note")
        if n:
            note(rr, n)
        P["ol_" + k_] = f"$C${rr}"
    for i, (nm, t, u, lay_, inp_, fmt) in enumerate((("Loop_Oil", "Oil volume used by the model", "m³", P["ol_tot"], I["inventory"], "n2"), ("Loop_Metal", "Metal multiplier used by the model", "x", P["ol_mf"], I["metal"], "x"))):
        rr = R_OL + 19 + i
        lab(rr, t, bold=True)
        pp.put(rr, 3, f"=IF(AND(Sel_Loop=\"From the layout\",{P['ol_tot']}>0),{lay_},{inp_})", "calc", fmt, bold=True)
        pp.put(rr, 4, u, "note")
        note(rr, "Feeds Turbine Trip; the switch on Inputs picks this or the design value")
        name(nm, "Piping", rr, 3)

    # ------------------------------------------------------------------ flexibility and span
    pp.section(R_FX, "Thermal expansion and supports", 2, 13)
    pp.heads(R_FX + 1, 2, ["Run from the line anchor", "Run, m", "Growth, mm", "", "Leg needed, m", "Leg there, m"], height=26)
    rn = LAY["runs"]
    for i, (k_, t, ln_, r_) in enumerate((("a", "HO-101, south end", "HO-101", rn["a101"]), ("b", "HO-106, south end", "HO-106", rn["a106"]), ("c", "Both mains, WHRU end", "HO-101", rn["n"]))):
        rr = R_FX + 2 + i
        lab(rr, t)
        pp.put(rr, 3, round(r_["run"], 1), "const", "n1")
        pp.put(rr, 4, f"=0.000012*({sup}-{P['ol_cold']})*C{rr}*1000", "calc", "n0")
        pp.put(rr, 6, f"=SQRT(3*195000*INDEX({PO},MATCH(D{LR[ln_]},{PN},0))*D{rr}/207)/1000", "calc", "n1")
        pp.put(rr, 7, round(r_["have"], 1), "const", "n1")
        P["fx_n" + k_], P["fx_h" + k_] = f"$F${rr}", f"$G${rr}"
    note(R_FX + 5, "Guided cantilever: leg = √(3 E D δ / S), E = 195 GPa, S = 207 MPa (ASME B31.3 range for A106 Gr. B)", 2)
    sp = R_FX + 7
    odm, idm = f"(INDEX({PO},MATCH(D{LR['HO-101']},{PN},0))/1000)", f"(F{LR['HO-101']}/1000)"
    ispan = f"(PI()/64*({odm}^4-{idm}^4))"
    for i, (k_, t, u, f_, fmt, n) in enumerate((("L", "Longest span between supports", "m", LAY["runs"]["span"], "n1", "3D model"), ("w", "HO-101 weight, full and insulated", "kg/m", f"=PI()/4*(({odm}^2-{idm}^2)*7850+{idm}^2*{I['oilRho']}+(({odm}+0.15)^2-{odm}^2)*130)", "n0", "75 mm mineral wool at 130 kg/m³"),
                                                  ("s", "Bending stress", "MPa", f"=C{sp + 1}*9.80665*C{sp}^2/10/({ispan}/({odm}/2))/10^6", "n1", "w L² / 10 Z"), ("d", "Sag", "mm", f"=C{sp + 1}*9.80665*C{sp}^4/(185*200*10^9*{ispan})*1000", "n1", ""))):
        lab(sp + i, t)
        pp.put(sp + i, 3, f_, "input" if not isinstance(f_, str) else "calc", fmt)
        pp.put(sp + i, 4, u, "note")
        if n:
            note(sp + i, n)
        P["sp_" + k_] = f"$C${sp + i}"

    # ------------------------------------------------------------------ reboiler circulation
    pp.section(R_TH, "Natural circulation through the reboiler", 2, LAST)
    pp.heads(R_TH + 1, 2, H1[:22], height=26)
    th = [("AM-101", "Liquid from the regenerator", [3, 0, 0, 0, 0, 1], 0.5), ("AM-102", "Liquid to one shell", [1, 0, 0, 0, 0, 0], 1.0), ("AM-103a", "Vapour and liquid, one outlet", [0, 0, 0, 0, 0, 1], 0.5), ("AM-104", "Vapour and liquid, the longer return", [2, 0, 0, 0, 1, 0], 1.0)]
    for i, (no, t, fit, ko) in enumerate(th):
        rr, b = R_TH + 2 + i, LR[no if no != "AM-104" else "AM-103"]
        lab(rr, f"{no}  {t}")
        pp.put(rr, 3, f"=C{LR[no]}", "calc", "int")
        pp.put(rr, 4, f"=D{b}", "calc", "int", bold=True)
        pp.put(rr, 5, "STD", "const", align="right")
        pp.put(rr, 7, f"=G{LR[no]}/N{LR[no]}", "calc", "n2")
        for j, x in enumerate(fit):
            pp.put(rr, 8 + j, x, "const", "int")
        pp.put(rr, 14, 1, "const", "int")
        pp.put(rr, 15, ko, "const", "n2")
        pp.put(rr, 16, f"=P{b}", "calc", "n2")
        pp.put(rr, 17, f"=Q{b}", "calc", "n1")
        pp.put(rr, 18, f"=R{b}", "calc", "0.0E+00")
        hyd(rr, "STD")
        for cc in range(2, 24):
            pp.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    q0 = R_TH + 7
    ax, half = lv["e01"], f"({e1('ID')}/2000)"
    thr = [("lv", "Liquid level in the regenerator sump", "m", lv["sump"], "n1", "Above grade"), ("bk", "Return nozzle on the regenerator", "m", lv["back"], "n1", "Above grade"), ("ax", "Reboiler centre line", "m", ax, "n2", "Above grade"),
           ("dr", "Driving head", "kPa", f"=IF({p['E1pos']}=0,0,{I['amine_rho']}*9.80665*(C{q0}-(C{q0 + 2}-{half}))/1000-0.3*{I['amine_rho']}*9.80665*2*{half}/1000-Q{LR['AM-103']}*9.80665*(C{q0 + 1}-C{q0 + 2}-{half})/1000)", "n1", "Liquid leg, less the boiling shell (30 % liquid) and the return leg"),
           ("ls", "Losses", "kPa", f"=SUM(V{R_TH + 2}:V{R_TH + 5})+2", "n1", "2 kPa for the shell")]
    for i, (k_, t, u, f_, fmt, n) in enumerate(thr):
        lab(q0 + i, t)
        pp.put(q0 + i, 3, f_, "input" if not isinstance(f_, str) else "calc", fmt)
        pp.put(q0 + i, 4, u, "note")
        note(q0 + i, n)
        P["th_" + k_] = f"$C${q0 + i}"

    # ------------------------------------------------------------------ ducts
    pp.section(R_DU, "Exhaust ducts and stacks", 2, 13)
    pp.heads(R_DU + 1, 2, ["Duct or stack", "Area drawn, m²", "Area used, m²", "", "Size, m", "Length, m", "K", "Share", "°C", "m/s", "Loss, Pa"], height=26)
    mx = g.Q["exhaustKgS"]
    f0 = 26.25                                                                     # kg/s, the exhaust flow the ducts were drawn for
    rho_x = lambda t: f"(101300*0.95/(287*({t}+273.15)))"
    for i, r in enumerate(LAY["ductGeom"]):
        rr = R_DU + 2 + i
        lab(rr, r["name"])
        pp.put(rr, 3, round(r["area"], 2), "const", "n2")
        pp.put(rr, 4, f"=IF(Sel_Pipe=\"As drawn\",C{rr},C{rr}*{mx}/{f0})", "calc", "n2")
        pp.put(rr, 6, round(r["dh"], 2), "const", "n2")
        pp.put(rr, 7, round(r["L"], 1), "const", "n1")
        pp.put(rr, 8, r["k"], "const", "n2")
        pp.put(rr, 9, r["share"], "const", "n2")
        pp.put(rr, 10, f"={ho('tin') if r['hot'] else ho('tout')}", "link", "n0")
        pp.put(rr, 11, f"={mx}*I{rr}/{rho_x(f'J{rr}')}/D{rr}", "calc", "n1")
        pp.put(rr, 12, f"={rho_x(f'J{rr}')}*K{rr}^2/2*(0.016*G{rr}/(F{rr}*SQRT(D{rr}/C{rr}))+H{rr})", "calc", "n0")
    u0 = R_DU + 9
    for i, (k_, t, u, f_, fmt, n) in enumerate((("dr", "Stack draught", "Pa", f"=(101300*0.95/(287*288.15)-{rho_x(ho('tout'))})*9.80665*({lv['stack']:.1f}-{lv['coil']})", "n0", "15.5 m of stack at the stack temperature"),
                                                 ("tot", "Longer path", "Pa", f"=MAX(L{R_DU + 2},L{R_DU + 3})+SUM(L{R_DU + 4}:L{R_DU + 7})", "n0", "The longer turbine branch and everything downstream"),
                                                 ("net", "Longer path less draught", "Pa", f"=C{u0 + 1}-C{u0}", "n0", ""), ("lim", "Allowed for ducts", "Pa", f"={I['co_duct']}*1000", "n0", "Assumptions"))):
        lab(u0 + i, t)
        pp.put(u0 + i, 3, f_, "calc", fmt)
        pp.put(u0 + i, 4, u, "note")
        if n:
            note(u0 + i, n)
        P["du_" + k_] = f"$C${u0 + i}"

    # ------------------------------------------------------------------ E-03 bypass valve
    pp.section(R_BV, "Hot-gas bypass of E-03, TV-103", 2, 13)
    MXR = f"'Operability'!$G${g.OPMX}:$G${g.OPMX + 11}"
    bv = [("f", "Largest bypass, share of the hot gas", "", f"=IF(COUNT({MXR})=0,0.25,MAX({MXR})+{I['bypassMargin']})", "pct", "Largest of the 12 operating cases plus the control margin (Operability)"),
          ("m", "Flow", "kg/s", f"=P{LR['NG-105']}", "n2", ""), ("dp", "Pressure drop left for the valve", "kPa", f"=MAX(0,{p['E3dpT']}*(1-C{R_BV + 1})^2-V{LR['NG-105']})", "n1", "E-03 tube side at the lower flow, less the bypass line"),
          ("kv", "Capacity needed, Kv", "", f"=IF(OR(C{R_BV + 3}<=0,C{R_BV + 2}=0),0,C{R_BV + 2}*3600/(31.6*SQRT(C{R_BV + 3}/100*Q{LR['NG-105']})))", "n0", "IEC 60534, gas below critical pressure drop")]
    for i, (k_, t, u, f_, fmt, n) in enumerate(bv):
        rr = R_BV + 1 + i
        lab(rr, t)
        pp.put(rr, 3, f_, "calc", fmt)
        pp.put(rr, 4, u, "note")
        if n:
            note(rr, n)
        P["bv_" + k_] = f"$C${rr}"

    # ------------------------------------------------------------------ switches and checks at the top
    pp.section(R_SW, "Switches and status", 2, 13)
    for i, (t, f_, n) in enumerate((("Pipe and valve sizes", "=Sel_Pipe", "Inputs: as drawn, or the smallest standard size for the live case"), ("Loop pressure drop, oil volume and metal", "=Sel_Loop", "Inputs: design values on Assumptions, or the results of this tab"),
                                    ("Layout checks that pass", f"=SUM(F{R_CH + 2}:F{R_CH + 16})&\" of \"&COUNT(F{R_CH + 2}:F{R_CH + 16})", ""))):
        lab(R_SW + 1 + i, t)
        c = pp.put(R_SW + 1 + i, 3, f_, "link" if i < 2 else "calc", bold=True)
        c.alignment = Alignment(horizontal="left")
        if n:
            note(R_SW + 1 + i, n, 6)
    name("Layout_Fails", "Piping", R_SW + 4, 3)
    lab(R_SW + 4, "Layout checks that fail")
    pp.put(R_SW + 4, 3, f"=COUNTIF(F{R_CH + 2}:F{R_CH + 16},0)", "calc", "int", align="left")
    lab(R_SW + 5, "Status", bold=True)
    c = pp.put(R_SW + 5, 3, f'=IF(Layout_Fails=0,"Layout works for the live case",IF(Sel_Pipe="As drawn","The drawn sizes do not fit this case: set Pipe and valve sizes to Sized for live case",IF(AND(Sel_Loop="Design values",$F$%d=0),"The pump design value is too low for this case: set Loop pressure drop to From the layout","Some checks fail even after resizing: see below")))' % (R_CH + 2), "calc", bold=True)
    c.alignment = Alignment(horizontal="left")
    pp.section(R_CH, "Design checks", 2, 13)
    pp.heads(R_CH + 1, 2, ["Check", "Calculated", "Limit", "Rule", "OK"])
    hod = f"S{HO0}:S{HO1}"
    ck = [("Loop pressure drop, kPa", f"={P['dp']}", "=Loop_Dp", "max", "n0", "Darcy-Weisbach and Crane TP-410, against the pump rating"), ("Oil velocity in any line, m/s", f"=MAX({hod})", 3, "max", "n2", "Usual limit for heat-transfer oil"),
          ("NPSH available at P-01, m", f"={P['pu_npsh']}", 6, "min", "n1", "Room for any pump of this size"), ("Shaft power with 15 % margin, kW", f"=1.15*{P['pu_shaft']}", f"={P['pu_motor']}", "max", "n0", "Against the motor"),
          ("TV-102 authority", f"=IF({q_on},{P['dp_tv']}/({P['dp_tv']}+{P['dp_e01']}+{v('HO-102')}+{v('HO-103')}),1)", 0.5, "min", "n2", "Valve loss over valve plus reboiler branch"), ("TK-01 volume, m³", f"={P['ol_vol']}", f"={P['ol_need']}", "min", "n1", "Level between 25 and 75 % from the coldest start to hot"),
          ("TK-01 wall, mm", f"={P['ol_t']}", f"={P['ol_tn']}", "min", "n1", "UG-27"), ("HO-101 expansion leg, m", f"={P['fx_ha']}", f"={P['fx_na']}", "min", "n1", "Guided cantilever"), ("HO-106 expansion leg, m", f"={P['fx_hb']}", f"={P['fx_nb']}", "min", "n1", ""),
          ("Mains at the WHRU, expansion leg, m", f"={P['fx_hc']}", f"={P['fx_nc']}", "min", "n1", ""), ("Bending stress at the longest span, MPa", f"={P['sp_s']}", 15.9, "max", "n1", "ASME B31.1 support basis"),
          ("Least spare wall in any line, mm", f"=MIN(INDEX(AB{L0}:AB{L1}-AC{L0}:AC{L1},0))", 0, "min", "n1", "ASME B31.3"), ("Lines over their ρv² limit", f"=COUNTIF(Y{L0}:Y{L1},0)", 0, "max", "int", "TEMA RCB-4.6 and 3 m/s on the bypass"),
          ("Duct loss less draught, Pa", f"={P['du_net']}", f"={P['du_lim']}", "max", "n0", "Turbine back-pressure allowance"), ("Reboiler circulation, driving head, kPa", f"={P['th_dr']}", f"={P['th_ls']}", "min", "n1", "Against the losses, 20 % vapour")]
    assert len(ck) == 15
    for i, (t, f_, lim, rule, fmt, n) in enumerate(ck):
        rr = R_CH + 2 + i
        lab(rr, t)
        if "INDEX(AB" in f_:
            f_ = f"=SUMPRODUCT(MIN(AB{L0}:AB{L1}-AC{L0}:AC{L1}))"
        pp.put(rr, 3, f_, "calc", fmt)
        pp.put(rr, 4, lim, "const" if not isinstance(lim, str) else "calc", fmt)
        pp.put(rr, 5, rule, "note", align="right")
        pp.put(rr, 6, f"=IF({'C%d<=D%d' % (rr, rr) if rule == 'max' else 'C%d>=D%d' % (rr, rr)},1,0)", "calc", "flag", align="center")
        note(rr, n, 7)
        for cc in range(2, 14):
            pp.ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    pp.check_format(f"F{R_CH + 2}:F{R_CH + 16}")
    pp.ws.freeze_panes = "C5"
    P["LR"], P["CR"], P["rows"] = LR, CR, dict(lines=(L0, L1), circ=(C0, C1), press=(R_PR + 1, R_PR + 8), dp=R_DP + 2, end=END)
    d["PIPING"] = P
    return P


def _picture(ws, path, x, y, w, h):
    """A picture at a fixed place on the sheet, in pixels from the top-left corner."""
    from openpyxl.drawing.image import Image
    from openpyxl.drawing.spreadsheet_drawing import AbsoluteAnchor
    from openpyxl.drawing.xdr import XDRPoint2D, XDRPositiveSize2D
    im = Image(str(path))
    e = lambda v: int(round(v * 9525))
    im.anchor = AbsoluteAnchor(pos=XDRPoint2D(e(x), e(y)), ext=XDRPositiveSize2D(e(w), e(h)))
    ws.add_image(im)


def _heads(sh, r, c, items):
    sh.heads(r, c, [t for t, _ in items], wrap=False)
    for i, (_, al) in enumerate(items):
        x = sh.ws.cell(row=r, column=c + i)
        x.alignment = Alignment(horizontal=al, vertical="bottom")
    sh.ws.row_dimensions[r].height = 15


# ====================================================================================== Drawings
SHEETS = [("HR-PFD-01", "Process flow diagram", "NTS", "all"), ("HR-PID-01", "Hot-oil system, P&ID", "NTS", "all"), ("HR-PID-02", "Inlet gas preheater tie-in, P&ID", "NTS", "e3"), ("HR-PLT-01", "Plot plan", "1:125", "all"), ("HR-GA-01", "WHRU, ducts and stacks", "1:100", "coil"),
          ("HR-GA-02", "Reboiler, pumps and expansion tank", "1:50", "e1"), ("HR-GA-03", "Inlet gas preheater", "1:50", "e3"), ("HR-ISO-01", "Isometric views", "NTS", "all"), ("HR-LST-01", "Equipment, line and valve lists", "-", "all"), ("HR-E01-GA", "E-01 amine reboiler", "1:15", "e1"),
          ("HR-E03-GA", "E-03 inlet gas preheater", "1:20", "e3"), ("HR-WHRU-GA", "WHRU exhaust coil", "1:15", "coil"), ("HR-TK01-GA", "TK-01 expansion tank", "1:15", "tank")]
VIEWS = [("3D-system", "3D model, whole system"), ("3D-reboiler", "3D model, reboiler, pumps and tank"), ("3D-whru", "3D model, exhaust coil, ducts and stacks"), ("3D-preheater", "3D model, inlet gas preheater")]


DRAWN = (8 + len(SHEETS) + len(VIEWS) + 4, 8 + len(SHEETS) + len(VIEWS) + 8)           # rows that compare the drawn case with the live one


def drawings(d):
    """Pictures of the CAD sheets, with a list and a check that says whether the live case is still the case drawn."""
    from PIL import Image as PImage
    from openpyxl.drawing.image import Image
    from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
    from openpyxl.drawing.xdr import XDRPositiveSize2D
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Font
    g = ns(d)
    dw = g.S["Drawings"]
    ws = dw.ws
    for c, w in dict(B=16, C=46, D=9, E=14, F=78, G=12, H=17).items():
        ws.column_dimensions[c].width = w
    LAST = 8
    dw.title("Drawings", None, LAST, units="A1 sheets")
    ws.row_dimensions[5].height = 28
    P, dr, HO = d["PIPING"], LAY["drawn"], g.HO
    pi = lambda k: f"'Piping'!{P[k]}"
    ho = lambda k: f"'Hot Oil Loop'!{HO[k]}"
    ok1 = f"AND({pi('E1sid')}={dr['e01']['sid']:.0f},{pi('E1nt')}={dr['e01']['nt']},{pi('E1np')}*{pi('E1ns')}={dr['e01']['shells']})"
    ok3 = f"AND(ROUND({pi('E3sid')},2)={dr['e03']['sid']:.0f},{pi('E3nt')}={dr['e03']['nt']},{pi('E3np')}*{pi('E3ns')}={dr['e03']['shells']})"
    okc = f"AND({ho('c_nt')}={dr['coil']['nT']},{ho('c_rows')}={dr['coil']['rows']},ABS({ho('c_lt')}*1000-{dr['coil']['L']})<5)"
    reg = [(a, b, c, k, f"2D DWG/{a}.dwg", a + ".png") for a, b, c, k in SHEETS] + [(a, b, "-", "all", "3D/HR-S2 System Model 3D.dwg", a + ".jpg") for a, b in VIEWS]
    n = len(reg)
    R0 = 8                                                                          # headings of the list
    C0 = R0 + n + 2                                                                 # drawn case against the live case
    G0 = C0 + 8                                                                     # first picture
    IMG_W = 1330
    # ---- drawn case against the live case
    dw.section(C0, "Drawn case against the live case", 2, LAST)
    _heads(dw, C0 + 1, 2, [("Item", "left"), ("Drawn", "left"), ("", "left"), ("Same", "center"), ("Live case", "left"), ("", "left"), ("", "left")])
    items = [("e1", "E-01", f"{dr['e01']['shells']} shells of {dr['e01']['sid']:.0f} in., {dr['e01']['nt']} tubes", ok1, f'IF({pi("E1pos")}=0,"not used",{pi("E1np")}*{pi("E1ns")}&IF({pi("E1np")}*{pi("E1ns")}=1," shell of "," shells of ")&TEXT({pi("E1sid")},"0.##")&" in., "&{pi("E1nt")}&" tubes")'),
             ("e3", "E-03", f"{dr['e03']['shells']} shell of {dr['e03']['sid']:.0f} in., {dr['e03']['nt']} tubes", ok3, f'IF({pi("E3pos")}=0,"not used",{pi("E3np")}*{pi("E3ns")}&IF({pi("E3np")}*{pi("E3ns")}=1," shell of "," shells of ")&TEXT({pi("E3sid")},"0.##")&" in., "&{pi("E3nt")}&" tubes")'),
             ("coil", "WHRU", f"{dr['coil']['nT']} tubes a row, {dr['coil']['rows']} rows, {dr['coil']['L']:,} mm", okc, f'{ho("c_nt")}&" tubes a row, "&{ho("c_rows")}&" rows, "&TEXT({ho("c_lt")}*1000,"#,##0")&" mm"'),
             ("tank", "TK-01", f"{LAY['tank']['ID']:,.0f} mm ID × {LAY['tank']['TT']:,.0f} mm, 6.2 m³", f"{pi('ol_need')}<=6.18", f'"needs "&TEXT({pi("ol_need")},"0.0")&" m³"'),
             ("oil", "Hot oil", f"{dr['m3h']:.0f} m³/h", f"ABS({ho('m3h')}/{dr['m3h']}-1)<=0.02", f'TEXT({ho("m3h")},"#,##0")&" m³/h"')]
    SR = {}
    for i, (k, t, dt, cond, live) in enumerate(items):
        rr = C0 + 2 + i
        dw.put(rr, 2, t, "label", bold=True)
        dw.put(rr, 3, dt, "const")
        dw.put(rr, 5, f"=IF({cond},1,0)", "calc", "flag", align="center")
        dw.put(rr, 6, f"={live}", "calc")
        SR[k] = f"$E${rr}"
        for cc in range(2, LAST + 1):
            ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    a, b = C0 + 2, C0 + 1 + len(items)
    assert (a, b) == DRAWN
    dw.check_format(f"E{a}:E{b}")
    allok = f"MIN($E${a}:$E${b})"
    dw.put(6, 2, f'=IF({allok}=1,"The live case is the case drawn.","The live case needs other sizes than the ones drawn. The list says which drawings differ.")', "calc", bold=True)
    # ---- the list
    dw.section(R0 - 1, "List of drawings", 2, LAST)
    _heads(dw, R0, 2, [("Drawing", "left"), ("Title", "left"), ("Scale", "right"), ("Live case", "center"), ("File in the CAD package", "left"), ("Go to", "left"), ("Row", "right")])
    rr, first = G0, []
    for i, (no, t, sc, k, fn, img) in enumerate(reg):
        q = R0 + 1 + i
        w, h = PImage.open(HERE / "assets" / img).size
        ih = IMG_W * h / w
        nr = math.ceil((ih + 10) / 20)
        dw.section(rr, f"{no}   {t}" if no.startswith("HR") else t, 2, LAST)
        ws.row_dimensions[rr].height = 16
        for x in range(rr + 1, rr + 1 + nr):
            ws.row_dimensions[x].height = 15
        first.append((rr, img, ih))
        dw.put(q, 2, no if no.startswith("HR") else "3D view", "label", bold=True)
        dw.put(q, 3, t, "label")
        dw.put(q, 4, sc, "label", align="right")
        cond = allok if k == "all" else SR[k] + ("*" + SR["tank"] if no == "HR-GA-02" else "")
        dw.put(q, 5, f'=IF({cond}=1,"As drawn","Differs")', "calc", align="center", bold=True)
        dw.put(q, 6, fn, "note")
        c = dw.put(q, 7, f'=HYPERLINK("#Drawings!A{rr}","Show")', "label")
        c.font = font("1F3864", False, 9, underline="single")
        dw.put(q, 8, rr, "note", "int", align="right")
        for cc in range(2, LAST + 1):
            ws.cell(row=q, column=cc).border = Border(bottom=hair)
        rr += nr + 2
    ws.conditional_formatting.add(f"E{R0 + 1}:E{R0 + n}", FormulaRule(formula=[f'$E{R0 + 1}="As drawn"'], font=Font(name="Arial", color="006100", bold=True), fill=fill("C6EFCE")))
    ws.conditional_formatting.add(f"E{R0 + 1}:E{R0 + n}", FormulaRule(formula=[f'$E{R0 + 1}<>"As drawn"'], font=Font(name="Arial", color="7F6000", bold=True), fill=fill("FFF2CC")))
    for r_, img, ih in first:
        im = Image(str(HERE / "assets" / img))
        im.anchor = OneCellAnchor(_from=AnchorMarker(col=1, colOff=0, row=r_, rowOff=38100), ext=XDRPositiveSize2D(int(IMG_W * 9525), int(ih * 9525)))
        ws.add_image(im)
    g.name("Dwg_Rows", "Drawings", R0 + 1, 8)
    g.name("Drawn_Same", "Drawings", a, 5)
    d["DWG_ROWS"] = [r_ for r_, *_ in first]
    d["AMAP"]["drawings"] = d["DWG_ROWS"]
    ws.freeze_panes = "A6"
    dw.print_setup(f"A1:H{b + 1}")
    ws.sheet_view.zoomScale = 85
    d["DWG_LAST"] = rr


# ====================================================================================== redesign sweep, at the bottom of Sensitivity
SWEEP_N = 15
# columns of the table: (heading, name of the cell it copies, format, column). The macro and prefill.py read this list from map.json.
SWEEP_COLS = [("Fired heat with S2, MW", "Out_FH_S2", "n2", 3), ("S2 capital, $M", "Out_Capex_S2", "n2", 4), ("S2 NPV, $M", "Out_NPV_S2", "n2", 5), ("S2 IRR", "Out_IRR_S2", "pct", 6), ("S2 payback, years", "Out_PB_S2", "n1", 7), ("Best option", "Recommended", None, 8),
              ("Amine reboiler E-01", "Out_E1", None, 10), ("Coil tubes", "Out_Coil", "n0", 11), ("Oil, m³/h", "Out_Oil", "n0", 12), ("Loop loss, kPa", "Out_LoopDp", "n0", 13), ("Layout checks failing", "Layout_Fails", "int", 14), ("Model checks failing", "Checks_Failing", "int", 15)]


def sweep(d, r):
    """One input over a range, with a full redesign at each point. The macro writes the table; the charts read it. r is the first row."""
    from openpyxl.chart import Reference, ScatterChart, Series
    g = ns(d)
    name = g.name
    sw = g.S["Sensitivity"]
    ws = sw.ws
    LAST = 15
    sw.section(r, "Redesign sweep: one input over a range", 2, LAST, note="Run sweep designs the plant again at every point")
    drv = [(k_, lab, u) for k_, lab, u, *_ in g.DRV + g.PLANT]
    labs = [f"{lab}, {u}" if u not in ("x", "1/0") else lab for _, lab, u in drv]
    pre = g.PRE.get("sweep") or {}
    ok = len((pre.get("rows") or [[]])[0]) == len(SWEEP_COLS) + 1                   # written with these columns
    pre = pre if ok else {}
    for i, (t, v, nm, fmt, n) in enumerate((("Input to vary", pre.get("driver", "Plant size, MMscf/d"), "Swp_Driver", None, None), ("From", pre.get("lo", 40), "Swp_From", "#,##0.00", "Shares as decimals: 50% is 0.5"),
                                            ("To", pre.get("hi", 250), "Swp_To", "#,##0.00", None), ("Points", pre.get("n", SWEEP_N), "Swp_N", "0", "3 to 15"))):
        q = r + 1 + i
        sw.put(q, 2, t, "label", bold=i == 0)
        sw.put(q, 3, v, "input", fmt, align="left" if i == 0 else None)
        if i == 0:
            ws.merge_cells(start_row=q, start_column=3, end_row=q, end_column=6)
        if n:
            sw.put(q, 4, n, "note", indent=1)
        name(nm, "Sensitivity", q, 3)
    d["AMAP"]["sweepBtnRow"] = r + 1
    T0 = r + 6
    sw.heads(T0, 2, [pre.get("driver", "Value of the input")] + [""] * (LAST - 2), height=24)
    ws.cell(row=T0, column=2).value = "=Swp_Driver"
    for h, _, _, c in SWEEP_COLS:
        x = ws.cell(row=T0, column=c, value=h)
        x.alignment = Alignment(horizontal="left" if c == 10 else "right", vertical="bottom", wrap_text=True)
    rows = pre.get("rows") or []
    for i in range(SWEEP_N):
        q = T0 + 1 + i
        sw.put(q, 2, rows[i][0] if i < len(rows) else None, "macro", "#,##0.00_)", align="right")
        for j, (_, _, fm, c) in enumerate(SWEEP_COLS):
            sw.put(q, c, rows[i][j + 1] if i < len(rows) else None, "macro", fm, align="right" if c == 8 else "left" if c == 10 else None)
        for cc in range(2, LAST + 1):
            ws.cell(row=q, column=cc).border = Border(bottom=hair)
    name("Swp_Out", "Sensitivity", T0 + 1, 2)
    T1 = T0 + SWEEP_N
    sw.put(T1 + 1, 2, f'=IF(COUNT(E{T0 + 1}:E{T1})=0,"Press Run sweep.","Highest S2 NPV: $"&TEXT(MAX(E{T0 + 1}:E{T1}),"0.00")&"M at "&TEXT(INDEX(B{T0 + 1}:B{T1},MATCH(MAX(E{T0 + 1}:E{T1}),E{T0 + 1}:E{T1},0)),"#,##0.##")&". Where layout checks fail, set Pipe and valve sizes to Sized for live case on Inputs.")', "calc", bold=True)
    sw.put(T1 + 2, 2, f'="Last run: "&IF(COUNT(E{T0 + 1}:E{T1})=0,"none",Swp_Stamp)', "note")
    # charts
    def chart(title, ys, fmt, anchor, w):
        ch = ScatterChart()
        ch.scatterStyle = "lineMarker"
        for col, t in ys:
            s_ = Series(Reference(ws, min_col=col, min_row=T0 + 1, max_row=T1), Reference(ws, min_col=2, min_row=T0 + 1, max_row=T1), title=t)
            s_.marker.symbol = "circle"
            s_.marker.size = 5
            ch.series.append(s_)
        g.style_chart(ch, title, w=w, h=7.6, legend="b")
        g.color_series(ch, ["1F3864", "8497B0", "A6A6A6"], line=True, width=22225)
        for q_, col in zip(ch.series, ["1F3864", "8497B0", "A6A6A6"]):
            q_.marker.graphicalProperties = g.GraphicalProperties(solidFill=col, ln=g.LineProperties(solidFill=col))
        ch.y_axis.numFmt = fmt
        ch.x_axis.numFmt = "#,##0.##"
        ch.x_axis.tickLblPos = "low"
        ws.add_chart(ch, anchor)
    r0 = T1 + 4
    for q in range(r0, r0 + 16):
        ws.row_dimensions[q].height = 15
    chart("S2 NPV and Capital Cost ($M)", [(5, "NPV"), (4, "Capital cost")], "$#,##0;($#,##0)", f"B{r0}", 20.4)
    chart("Oil Flow (m³/h) and Loop Loss (kPa)", [(12, "Oil, m³/h"), (13, "Loop loss, kPa")], "#,##0", f"J{r0}", 20.4)
    # cells the macro uses, folded
    D0 = r0 + 17
    sw.section(D0, "Used by the sweep", 2, LAST)
    for i, t in enumerate(labs):
        sw.put(D0 + 1 + i, 2, t, "note")
    sw.dv_list([f"C{r + 1}"], f"=$B${D0 + 1}:$B${D0 + len(labs)}", "Pick the input to vary")
    name("Swp_List", "Sensitivity", D0 + 1, 2)
    P, HO = d["PIPING"], g.HO
    pi, ho = (lambda k: f"'Piping'!{P[k]}"), (lambda k: f"'Hot Oil Loop'!{HO[k]}")
    outs = [("Swp_On", "Row of the input being varied, 0 = none", 0, "0", "macro"), ("Swp_Value", "Value being tried", None, "General", "macro"), ("Swp_Stamp", "Input and time of the last run", pre.get("stamp"), None, "macro"),
            ("Out_Q_Oil", "Heat from the exhaust, MW", f"={ho('q')}/1000", "n2", "calc"),
            ("Out_E1", "Amine reboiler", f'=IF({pi("E1pos")}=0,"not used",{pi("E1np")}*{pi("E1ns")}&IF({pi("E1np")}*{pi("E1ns")}=1," shell of "," shells of ")&TEXT({pi("E1sid")},"0.##")&" in.")', None, "calc"),
            ("Out_Coil", "Coil tubes", f"=IF({ho('q')}>0,{ho('c_nt')}*{ho('c_rows')},0)", "n0", "calc"), ("Out_Oil", "Oil, m³/h", f"={ho('m3h')}", "n0", "calc"), ("Out_LoopDp", "Loop loss, kPa", f"={pi('dp')}", "n0", "calc"),
            ("Out_OilVol", "Oil held, m³", f"={pi('ol_tot')}", "n1", "calc")]
    for i, (nm, t, f_, fm, role) in enumerate(outs):
        sw.put(D0 + 1 + i, 10, t, "label")
        sw.put(D0 + 1 + i, 13, f_, role, fm, align="right")
        name(nm, "Sensitivity", D0 + 1 + i, 13)
    end = D0 + max(len(labs), len(outs))
    g.fin_tabs.fold(sw, D0 + 1, end)
    d["AMAP"]["sweep"] = {"src": [q[1] for q in SWEEP_COLS], "col": [q[3] - 2 for q in SWEEP_COLS]}
    sw.print_setup(f"A1:O{D0 - 1}")
    return end


# ====================================================================================== Dashboard band
def dashboard(d):
    from openpyxl.chart import BarChart, Reference
    g = ns(d)
    ws = g.S["Dashboard"].ws
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.drawing.line import LineProperties
    # process flow diagram, cropped from drawing HR-PFD-01
    from openpyxl.drawing.image import Image
    from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
    from openpyxl.drawing.xdr import XDRPositiveSize2D
    im = Image(str(HERE / "assets" / "flow_s2.png"))
    h = 450
    im.anchor = OneCellAnchor(_from=AnchorMarker(col=1, colOff=0, row=104, rowOff=0), ext=XDRPositiveSize2D(int(h * im.width / im.height * 9525), h * 9525))
    ws.add_image(im)
    t = g.S["Dashboard"].put(104, 2, "Process flow diagram of S2 (drawing HR-PFD-01): new equipment in black and red, existing plant in grey", "label", bold=True)
    t.font = font(NAVY, True, 9)
    pr = d["PIPING"]["rows"]["press"]
    pw = g.S["Piping"].ws
    b = BarChart()
    b.type = "col"
    b.gapWidth = 60
    b.add_data(Reference(pw, min_col=3, min_row=pr[0], max_row=pr[1]), titles_from_data=False)
    b.set_categories(Reference(pw, min_col=2, min_row=pr[0], max_row=pr[1]))
    g.text_categories(b)
    g.style_chart(b, "Pressure Around the Hot-Oil Loop (kPag)")
    g.labels(b, "0", pos="outEnd")
    b.legend = None
    b.y_axis.delete = True
    g.color_series(b, ["8497B0"])
    ws.add_chart(b, "N104")
    # where the pump pressure goes, beside the checks on Piping
    r0 = d["PIPING"]["rows"]["dp"]
    c = BarChart()
    c.type = "bar"
    c.gapWidth = 50
    c.add_data(Reference(pw, min_col=3, min_row=r0, max_row=r0 + 5), titles_from_data=False)
    c.set_categories(Reference(pw, min_col=2, min_row=r0, max_row=r0 + 5))
    g.text_categories(c)
    g.style_chart(c, "Loop Pressure Drop by Item (kPa)", w=17.5, h=7.4)
    g.labels(c, "0", pos="outEnd")
    c.legend = None
    c.y_axis.delete = True
    c.x_axis.scaling.orientation = "maxMin"
    g.color_series(c, ["8497B0"])
    pw.add_chart(c, "O12")
