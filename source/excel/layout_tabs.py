"""Tabs that tie the workbook to the drawings: Piping, GA_Data, GA_Live, Flow and Drawings.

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
    pp.title("Piping and layout", "Lengths, fittings and levels are measured from the 3D model (HR-LST-01). Flows, temperatures and pressures follow the live case.", LAST, units="SI units as listed")
    P = {}
    ho = lambda k: f"'HotOil'!{HO[k]}"
    lastc = CL(3 + HXN)
    hr = lambda k: f"'HX_S2'!$D${HXR[k]}:${lastc}${HXR[k]}"
    mr = lambda k: f"'Mech'!$D${MX[k]}:${lastc}${MX[k]}"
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
        pp.put(t0 + 1 + i, 3, nps, "input", "int")
        pp.put(t0 + 1 + i, 4, ft, "input", "n3")
    FTN, FTV = f"$C${t0 + 1}:$C${t0 + 12}", f"$D${t0 + 1}:$D${t0 + 12}"
    pp.heads(t0, 6, ["Valve NPS", "Kv, m³/h"], num=True)
    for i, (nps, kv) in enumerate(((2, 40), (3, 100), (4, 160), (6, 400), (8, 630), (10, 1000), (12, 1600))):
        pp.put(t0 + 1 + i, 6, nps, "input", "int")
        pp.put(t0 + 1 + i, 7, kv, "input", "n0")
    KVN, KVV = f"$F${t0 + 1}:$F${t0 + 7}", f"$G${t0 + 1}:$G${t0 + 7}"
    pp.heads(t0, 16, ["Motor, kW"], num=True)
    for i, kw in enumerate((7.5, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90, 110, 132, 160, 200, 250)):
        pp.put(t0 + 1 + i, 16, kw, "input", "n1")
    MOT = f"$P${t0 + 1}:$P${t0 + 16}"
    pp.heads(t0, 18, ["Tank ID, mm", "Volume, m³"], num=True, wrap=False)
    for i, dd in enumerate((900, 1050, 1200, 1350, 1500, 1650, 1800, 2000, 2200, 2400, 2700, 3000)):
        rr = t0 + 1 + i
        pp.put(rr, 18, dd, "input", "n0")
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
        pp.put(rr, 3, e, "input", "n2")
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
    eq = [("pos", "Column on HX_S2 and Mech", "", None, "int"), ("tag", "Tag in the live case", "", hr("id"), None), ("np", "Shells in parallel", "", hr("np"), "int"), ("ns", "Shells in series", "", hr("ns"), "int"),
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
        pp.put(R_LL + 2, 8 + j, v, "input", "int")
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
    PN, PO = f"'Mech'!{TB['PN']}", f"'Mech'!{TB['PO']}"
    BST, B80 = f"'Mech'!{TB['PS']}", f"'Mech'!{TB['PH']}"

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
        pp.put(rr, 3, ln["nps"], "input", "int")
        need = f"SQRT(4*P{rr}/(PI()*SQRT(X{rr}*Q{rr})))*1000"
        pp.put(rr, 4, f"=IF(OR(Sel_Pipe=\"As drawn\",P{rr}=0),C{rr},INDEX({PN},MIN(12,1+COUNTIF({B80 if ln['sch'] == '80' else BST},\"<\"&{need}))))", "calc", "int", bold=True)
        pp.put(rr, 5, ln["sch"], "input", align="right")
        pp.put(rr, 7, ln["L"], "input", "n2")
        for j, v in enumerate(ln["fit"]):
            pp.put(rr, 8 + j, v, "input", "int")
        pp.put(rr, 14, ln["legs"], "input", "int")
        pp.put(rr, 15, 0, "input", "n2")
        pp.put(rr, 16, f"=IF({q_on if kind[0] in 'HA' else p['E3pos'] + '>0'},{flow},0)", "calc", "n2")
        pp.put(rr, 17, f"={rho}" if kind[0] != "G" else f"=IF({p['E3pos']}>0,{rho},1)", "calc", "n1")
        pp.put(rr, 18, f"={mu}", "link" if "!" in mu else "calc", "0.0E+00")
        hyd(rr, ln["sch"])
        pp.put(rr, 24, lim, "input", "n0")
        pp.put(rr, 25, f"=IF(W{rr}<=X{rr}*1.01,1,0)", "calc", "flag", align="center")
        pp.put(rr, 26, f"=PI()/4*(F{rr}/1000)^2*G{rr}", "calc", "n3")
        od = f"INDEX({PO},MATCH(D{rr},{PN},0))"
        pp.put(rr, 28, f"=({od}-F{rr})/2", "calc", "n1")
        pp.put(rr, 27, f"=PI()*({od}-AB{rr})*AB{rr}*G{rr}*7850/10^6", "calc", "n0")
        pd_ = PD[kind]
        pp.put(rr, 29, f"=({pd_}/1000*{od}/(2*(138+0.4*{pd_}/1000))+3)/0.875", "calc", "n1")
        pp.put(rr, 30, f"=IF(AB{rr}>=AC{rr},1,0)", "calc", "flag", align="center")
        pp.put(rr, 31, ln["insul"], "input", "n0")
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
    pp.section(R_CI, "Hot-oil circuit, the longer path with P-01B running", 2, LAST)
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
        pp.put(rr, 3, r["nps"], "input", "int")
        if base in LR:
            pp.put(rr, 4, f"=D{LR[base]}", "calc", "int", bold=True)
            pp.put(rr, 7, f"=G{LR[base]}/N{LR[base]}", "calc", "n2")
            pp.put(rr, 16, f"=P{LR[base]}", "calc", "n2")
        else:
            pp.put(rr, 4, f"=IF(Sel_Pipe=\"As drawn\",C{rr}," + (down(2, "HO-106") if "P-01" in nm else kv_nps) + ")", "calc", "int", bold=True)
            pp.put(rr, 7, 0, "input", "n2")
            pp.put(rr, 16, f"=P{LR['HO-101']}", "calc", "n2")
        pp.put(rr, 5, "STD", "input", align="right")
        for j, v in enumerate(r["fit"]):
            pp.put(rr, 8 + j, v, "input", "int")
        pp.put(rr, 14, 1, "input", "int")
        if "P-01" in nm:
            pp.put(rr, 15, f"=0.5*(1-{red(f'D{rr}', '$D$%d' % LR['HO-106'])})^2", "calc", "n2")
        elif "TV-102" in nm:
            pp.put(rr, 15, f"=0.25*(1-{red(f'D{rr}', '$D$%d' % LR['HO-101'])})+0.5*(1-{red(f'D{rr}', '$D$%d' % LR['HO-101'])})^2", "calc", "n2")
        elif nm == "HO-105":
            pp.put(rr, 15, f"=0.25*(1-{red(down(1, 'HO-105B'), f'D{rr}')})/{red(down(1, 'HO-105B'), f'D{rr}')}^2", "calc", "n2")
        else:
            pp.put(rr, 15, 0, "input", "n2")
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
    items = [("coil", "WHRU coil, inside the tubes", f"=IF({q_on},{P['coilDp']},0)", "Circuit picked at the bottom of the tab"), ("e01", "E-01, inside the tubes", f"={p['E1dpT']}", "HX_S2"),
             ("tv", "TV-102 three-way valve", f"=({ho('m3h')}/{kvr})^2*{I['oilRho']}/1000*100", "(Q / Kv)² × relative density, in bar"), ("fe", "FE-101 flow orifice, permanent loss", f"=IF({q_on},$C${R_DP + 11}*(1-({X_}^2/(1+{X_}^2))^(1.9/4)),0)", "ISO 5167: Δp (1 − β^1.9)"),
             ("st", "Suction strainer, part blocked", 10, "Allowance")]
    for i, (k_, t, f_, n) in enumerate(items):
        rr = R_DP + 2 + i
        lab(rr, t)
        pp.put(rr, 3, f_, "input" if not isinstance(f_, str) else "calc", "n1")
        pp.put(rr, 4, f"=IF($C${R_DP + 8}>0,C{rr}/$C${R_DP + 8},0)", "calc", "pct0")
        note(rr, n)
        P["dp_" + k_] = f"$C${rr}"
    rr = R_DP + 7
    lab(rr, "Piping and fittings")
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
    pp.section(R_PR, "Pressure round the loop, kPag", 2, 13)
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
    note(R_PU + 13, "Feeds HotOil; the toggle picks the design value or the layout")
    name("Loop_Dp", "Piping", R_PU + 13, 3)

    # ------------------------------------------------------------------ oil inventory, tank, metal
    pp.section(R_OL, "Oil in circulation, expansion tank TK-01 and heated metal", 2, 13)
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
        note(rr, "Feeds Trip; the toggle picks the design value or the layout")
        name(nm, "Piping", rr, 3)

    # ------------------------------------------------------------------ flexibility and span
    pp.section(R_FX, "Thermal expansion and supports", 2, 13)
    pp.heads(R_FX + 1, 2, ["Run from the line anchor", "Run, m", "Growth, mm", "", "Leg needed, m", "Leg there, m"], height=26)
    rn = LAY["runs"]
    for i, (k_, t, ln_, r_) in enumerate((("a", "HO-101, south end", "HO-101", rn["a101"]), ("b", "HO-106, south end", "HO-106", rn["a106"]), ("c", "Both mains, WHRU end", "HO-101", rn["n"]))):
        rr = R_FX + 2 + i
        lab(rr, t)
        pp.put(rr, 3, round(r_["run"], 1), "input", "n1")
        pp.put(rr, 4, f"=0.000012*({sup}-{P['ol_cold']})*C{rr}*1000", "calc", "n0")
        pp.put(rr, 6, f"=SQRT(3*195000*INDEX({PO},MATCH(D{LR[ln_]},{PN},0))*D{rr}/207)/1000", "calc", "n1")
        pp.put(rr, 7, round(r_["have"], 1), "input", "n1")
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
        pp.put(rr, 5, "STD", "input", align="right")
        pp.put(rr, 7, f"=G{LR[no]}/N{LR[no]}", "calc", "n2")
        for j, x in enumerate(fit):
            pp.put(rr, 8 + j, x, "input", "int")
        pp.put(rr, 14, 1, "input", "int")
        pp.put(rr, 15, ko, "input", "n2")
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
        pp.put(rr, 3, round(r["area"], 2), "input", "n2")
        pp.put(rr, 4, f"=IF(Sel_Pipe=\"As drawn\",C{rr},C{rr}*{mx}/{f0})", "calc", "n2")
        pp.put(rr, 6, round(r["dh"], 2), "input", "n2")
        pp.put(rr, 7, round(r["L"], 1), "input", "n1")
        pp.put(rr, 8, r["k"], "input", "n2")
        pp.put(rr, 9, r["share"], "input", "n2")
        pp.put(rr, 10, f"={ho('tin') if r['hot'] else ho('tout')}", "link", "n0")
        pp.put(rr, 11, f"={mx}*I{rr}/{rho_x(f'J{rr}')}/D{rr}", "calc", "n1")
        pp.put(rr, 12, f"={rho_x(f'J{rr}')}*K{rr}^2/2*(0.016*G{rr}/(F{rr}*SQRT(D{rr}/C{rr}))+H{rr})", "calc", "n0")
    u0 = R_DU + 9
    for i, (k_, t, u, f_, fmt, n) in enumerate((("dr", "Stack draught", "Pa", f"=(101300*0.95/(287*288.15)-{rho_x(ho('tout'))})*9.80665*({lv['stack']:.1f}-{lv['coil']})", "n0", "15.5 m of stack at the stack temperature"),
                                                 ("tot", "Longer path", "Pa", f"=MAX(L{R_DU + 2},L{R_DU + 3})+SUM(L{R_DU + 4}:L{R_DU + 7})", "n0", "The longer turbine branch and everything downstream"),
                                                 ("net", "Longer path less draught", "Pa", f"=C{u0 + 1}-C{u0}", "n0", ""), ("lim", "Allowed for ducts", "Pa", f"={I['co_duct']}*1000", "n0", "Inputs"))):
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
    for i, (t, f_, n) in enumerate((("Pipe and valve sizes", "=Sel_Pipe", "Toggles: as drawn, or the smallest standard size for the live case"), ("Loop pressure drop, oil volume and metal", "=Sel_Loop", "Toggles: design values on Inputs, or the results of this tab"),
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
        pp.put(rr, 4, lim, "input" if not isinstance(lim, str) else "calc", fmt)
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


# ====================================================================================== GA_Data and GA_Live
OFF = -99999                                                                       # parked outside the axes: not drawn, skipped by the export
LAYER = {"OUTLINE": ("1A1A1A", 1.25, None), "METAL": ("7F7F7F", 0.5, None), "TUBES": ("2F5FC4", 0.5, None), "BAFFLES": ("C26A1A", 1.0, None), "NOZZLES": ("1A1A1A", 1.0, None), "SUPPORTS": ("7F7F7F", 1.0, None),
         "CENTRE": ("C0392B", 0.5, "lgDashDot"), "HIDDEN": ("7F7F7F", 0.75, "dash"), "DIMENSIONS": ("1B7F3B", 0.5, None), "TEXT": ("1A1A1A", 0.75, None)}
GA_CHOICES = [("Amine reboiler", "C2"), ("Inlet gas preheater", "C5"), ("Rich amine preheater", "C1"), ("Rich glycol preheater", "C3"), ("Glycol reboiler", "C4")]


class Paths:
    """Points of every line on the live drawings, with an index the charts and the export macro read."""

    def __init__(self, sheet, r0):
        self.sh, self.r, self.r0 = sheet, r0, r0
        self.index = []

    zoom = None                                                                    # cell with the scale of the coil view

    def add(self, part, layer, view, kind, pts, label=None, size=0, angle=0, cond=None, cols=None, rows=None):
        first = self.r
        if rows:
            first, last = rows
        else:
            for x, y in pts:
                x, y = str(x), str(y)
                if view == "W":
                    x, y = f"({x})*{self.zoom}", f"({y})*{self.zoom}"
                if cond:
                    x, y = f"IF({cond},{x},{OFF})", f"IF({cond},{y},{OFF})"
                self.sh.put(self.r, 13, len(self.index) + 1, "note", "int")
                self.sh.put(self.r, 14, "=" + x, "calc", "0.0")
                self.sh.put(self.r, 15, "=" + y, "calc", "0.0")
                self.r += 1
            last = self.r - 1
        self.index.append(dict(part=part, layer=layer, view=view, kind=kind, first=first, last=last, label=label, size=size, angle=angle, cols=cols or (14, 15)))
        return len(self.index) - 1

    def rect(self, part, layer, view, x1, y1, x2, y2, cond=None, size=0):
        return self.add(part, layer, view, "closed", [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)], cond=cond, size=size)

    def circle(self, part, layer, view, cx, cy, r, cond=None, n=72):
        return self.add(part, layer, view, "circle", [(f"{cx}+{r}*COS({k}*PI()/{n // 2})", f"{cy}+{r}*SIN({k}*PI()/{n // 2})") for k in range(n + 1)], cond=cond, size=0)

    def dim(self, view, p1, p2, at, vert, label, cond=None, part="Dimension"):
        """Extension lines as one path and the arrowed line, with its text, as another."""
        a, b = ((at, p1[1]), (at, p2[1])) if vert else ((p1[0], at), (p2[0], at))
        self.add(part + ", extension lines", "DIMENSIONS", view, "ext", [p1, a, b, p2], cond=cond)
        # arrowheads are part of the line, so every program draws them: a, head, a, middle, b, head, b
        h, w = {"E": (56, 10), "S": (22, 4), "B": (34, 6), "W": (56, 10)}[view]
        sg = f"IF({b[1]}>{a[1]},1,-1)" if vert else f"IF({b[0]}>{a[0]},1,-1)"
        tip = lambda q, d_: [(f"{q[0]}{e}{w}", f"{q[1]}{d_}{sg}*{h}") if vert else (f"{q[0]}{d_}{sg}*{h}", f"{q[1]}{e}{w}") for e in "+-"]
        self.add(part, "DIMENSIONS", view, "dim", [a] + tip(a, "+") + [a, (f"({a[0]}+{b[0]})/2", f"({a[1]}+{b[1]})/2"), b] + tip(b, "-") + [b], label=label, cond=cond, angle=90 if vert else 0)


def ell(x, r, sgn, n=16):
    """Points of a 2:1 ellipsoidal end from the top round to the bottom."""
    return [(f"{x}{'+' if sgn > 0 else '-'}{r}/2*COS(PI()/2-PI()*{i}/{n})", f"{r}*SIN(PI()/2-PI()*{i}/{n})") for i in range(n + 1)]


def ga(d):
    g = ns(d)
    S, I, HO, MX, name = g.S, g.I, g.HO, g.MX, g.name
    HXR, HXN = g.HX["S2"]["rows"], g.HXN
    gd, gl = S["GA_Data"], S["GA_Live"]
    for c, w in dict(B=40, C=11, D=2, E=5, F=48, G=12, H=8, I=8, J=8, K=8, L=16, M=5, N=10, O=10, P=2, Q=2, R=2, S=2, T=2, U=9, V=9, W=9, X=10, Y=10, Z=10, AA=2, AB=10, AC=10).items():
        gd.ws.column_dimensions[c].width = w
    gd.title("Coordinates behind GA_Live", "Every line on the live drawings, in millimetres from the face of the fixed tubesheet. Points at -99,999 are parked: not drawn and not exported.", 29, units="mm")
    G0 = g.GRID0
    lastc = CL(3 + HXN)
    hr = lambda k: f"'HX_S2'!$D${HXR[k]}:${lastc}${HXR[k]}"
    mr = lambda k: f"'Mech'!$D${MX[k]}:${lastc}${MX[k]}"
    gd.section(G0 - 2, "Selected exchanger", 2, 3)
    gd.heads(G0 - 1, 2, ["Item", "Value"])
    V = {}
    r_ = G0

    def par(k, t, f, fmt="n1"):
        nonlocal r_
        gd.put(r_, 2, t, "label")
        gd.put(r_, 3, f if str(f).startswith("=") else f"={f}", "calc", fmt)
        V[k] = f"$C${r_}"
        r_ += 1

    par("cold", "Cold stream", "=CHOOSE(MATCH(Sel_GA,{" + ",".join(f'"{a}"' for a, _ in GA_CHOICES) + "},0)," + ",".join(f'"{b}"' for _, b in GA_CHOICES) + ")", None)
    m_ = lambda oil: f"MATCH(1,INDEX(({hr('cold')}={V['cold']})*({hr('coil')}=0){oil},0),0)"
    par("pos", "Column on HX_S2 and Mech (0: not in this case)", f"=IFERROR({m_('*(' + hr('oil') + '=1)')},IFERROR({m_('')},0))", "int")
    on = f"{V['pos']}>0"
    pick = lambda rng: f"=IF({V['pos']}=0,0,N(INDEX({rng},MAX(1,{V['pos']}))))"
    for k, t, fmt in (("boil", "Boils on the shell side", "int"), ("ID", "Shell inside diameter", "n1"), ("sh", "Shell plate", "n1"), ("ch", "Channel plate", "n1"), ("cv", "Shell cover plate", "n1"), ("bh", "Bonnet head plate", "n1"), ("ts", "Tubesheet", "n0"), ("nt", "Tubes", "int"),
                      ("sp", "Baffle spacing", "n0"), ("nb", "Baffles", "int"), ("eg", "Tubesheet to first baffle", "n0"), ("bt", "Baffle thickness", "n1"), ("fSt", "Shell body flange, thickness", "n0"), ("fSw", "Shell body flange, width", "n0"), ("fTt", "Channel body flange, thickness", "n0"), ("fTw", "Channel body flange, width", "n0"),
                      ("chL", "Channel length", "n0"), ("rev", "Shell cover, straight length", "n0"), ("cov", "Shell cover inside diameter", "n0"), ("xR", "End of the shell", "n0"), ("x0", "Left end", "n0"), ("x1", "Right end", "n0"), ("prj", "Nozzle projection", "n0"),
                      ("sda", "First saddle", "n0"), ("sdh", "Centre line to saddle base", "n0"), ("sdl", "Saddle width", "n0"), ("otl", "Diameter over the tubes", "n1")):
        par(k, t, pick(mr(k)), fmt)
    par("ht", "Hot fluid in the tubes", pick(hr("ht")), "int")
    par("L", "Tube length", f"={I['tubeL']}*1000", "n0")
    par("od", "Tube diameter", f"={I['tubeOd']}*1000", "n2")
    par("pt", "Tube pitch", f"={I['pitchT']}*1000", "n2")
    par("R", "Shell inside radius", f"={V['ID']}/2")
    par("Rs", "Shell outside radius", f"={V['R']}+{V['sh']}")
    par("Rc", "Channel outside radius", f"={V['R']}+{V['ch']}")
    par("Rv", "Cover inside radius", f"={V['cov']}/2")
    par("xb", "Second saddle", f"={V['L']}-{V['sda']}", "n0")
    par("xs", "Back of the shell body flange", f"={V['ts']}+{V['fSt']}", "n0")
    par("rf", "Floating tubesheet radius", f"={V['otl']}/2+12")
    par("r1", "Nozzle face from the centre line", f"={V['Rs']}+{V['prj']}")
    for t_ in ("S1", "S2", "S3", "T1", "T2"):
        par(t_ + "o", f"Nozzle {t_} diameter", pick(mr(t_ + "o")))
        par(t_ + "F", f"Nozzle {t_} flange diameter", pick(mr(t_ + "F")), "n0")
        par(t_ + "G", f"Nozzle {t_} flange thickness", pick(mr(t_ + "G")))
    v = V
    par("xS1", "Nozzle S1 position", f"=IF({v['boil']}=1,{v['L']}/2+IF(MOD({v['nb']},2)=1,{v['sp']}/2,0),{v['L']}-{v['ts']}-{v['S1o']}/2-60)", "n0")
    par("xS2", "Nozzle S2 position", f"=IF({v['boil']}=1,0.18*{v['L']},{v['xs']}+{v['S2o']}/2+90)", "n0")
    par("xS3", "Nozzle S3 position", f"={v['L']}-{v['ts']}-{v['S3o']}/2-0.18*{v['L']}", "n0")
    par("xT", "Nozzles T1 and T2 position", f"=-{v['chL']}+({v['chL']}-{v['fTt']})/2", "n0")
    par("uS1", "S1 up (1) or down (-1)", f"=IF({v['boil']}=1,-1,1)", "0")
    par("uS2", "S2 up or down", f"=IF({v['boil']}=1,1,IF(MOD({v['nb']}+1,2)=1,-1,1))", "0")
    par("uS3", "S3 up or down", "=1", "0")
    par("uT1", "T1 up or down", f"=IF({v['ht']}=1,1,-1)", "0")
    par("uT2", "T2 up or down", f"=-{v['uT1']}", "0")
    par("dims", "Dimensions shown", '=IF(Sel_GADim="On",1,0)', "int")
    par("tubes", "Tubes shown", '=IF(Sel_GATube="On",1,0)', "int")
    # WHRU coil
    hq = lambda k: f"'HotOil'!{HO[k]}"
    con = f"{hq('q')}>0"
    par("cn", "Coil: tubes per row", f"=IF({con},{hq('c_nt')},0)", "int")
    par("cr", "Coil: rows", f"=IF({con},{hq('c_rows')},0)", "int")
    par("cl", "Coil: finned length", f"=IF({con},{hq('c_lt')}*1000,0)", "n0")
    par("cp", "Coil: tube pitch", f"={I['co_pt']}*1000", "n1")
    par("cH", "Coil: height", f"={v['cn']}*{v['cp']}", "n0")
    g.name("GA_CoilHeight", "GA_Data", r_ - 1, 3)
    par("cd", "Coil: depth", f"=({v['cr']}-1)*{v['cp']}*SQRT(3)/2+{v['cp']}", "n0")
    LRow = d["PIPING"]["LR"]["HO-101"]
    par("cho", "Coil: header diameter", f"=INDEX('Mech'!{g.TB['PO']},MATCH('Piping'!$D${LRow},'Mech'!{g.TB['PN']},0))", "n1")
    par("csx", "Coil: side view starts at", f"={v['cl']}+1300", "n0")
    par("con", "Coil in use", f"=IF({con},1,0)", "int")
    par("cz", "Coil: scale of the view", f"=LOOKUP(MIN(12000/({v['csx']}+{v['cd']}+1700),5600/({v['cH']}+1000)),{{0,0.8,0.9,1,1.1,1.2,1.3,1.4,1.6,1.8,2}},{{0.7,0.8,0.9,1,1.1,1.2,1.3,1.4,1.6,1.8,2}})", "n1")
    g.name("GA_CoilScale", "GA_Data", r_ - 1, 3)
    P_END = r_

    # ------------------------------------------------------------------ tube grid
    gd.section(G0 - 2, "Tube grid, upper half (the lower half is its mirror image)", 21, 26)
    gd.heads(G0 - 1, 21, ["x", "y", "r", "x drawn", "y drawn", "y mirrored"])
    nt2 = f"MAX(1,{v['nt']}/2)"
    rl = f"$Z${G0 - 3}"
    gd.put(G0 - 3, 25, "r of the last tube", "note", align="right")
    n_g = g.TUBE_ROWS * g.TUBE_COLS
    gd.put(G0 - 3, 26, f"=SMALL($W${G0}:$W${G0 + n_g - 1},{nt2})", "calc", "n3")
    half = g.TUBE_COLS // 2
    od_, pt_ = f"({I['tubeOd']}*1000)", f"({I['pitchT']}*1000)"
    for j in range(g.TUBE_ROWS):
        for k in range(g.TUBE_COLS):
            rr = G0 + j * g.TUBE_COLS + k
            i = k - half
            for c, f_, fm in ((21, f"={i + (0.5 if j % 2 else 0)}*{pt_}", "0.0"), (22, f"=({od_}+16)/2+{j}*{pt_}*SQRT(3)/2", "0.0"), (23, f"=SQRT(U{rr}^2+V{rr}^2)+ROW()*10^-7", "0.0000"),
                              (24, f"=IF(AND({on},{v['tubes']}=1,W{rr}<={rl}),U{rr},{OFF})", "0.0"), (25, f"=IF(X{rr}={OFF},{OFF},V{rr})", "0.0"), (26, f"=IF(X{rr}={OFF},{OFF},-V{rr})", "0.0")):
                x = gd.ws.cell(row=rr, column=c, value=f_)
                x.number_format = fm
                x.font = font(size=8)
    GR = (G0, G0 + n_g - 1)
    # ------------------------------------------------------------------ coil tubes, side view
    CR_, CN_ = 30, 60
    gd.section(G0 - 2, "Coil tubes, side view", 28, 29)
    gd.heads(G0 - 1, 28, ["x", "y"])
    for j in range(CR_):
        for i in range(CN_):
            rr = G0 + j * CN_ + i
            c_ = f"AND({v['con']}=1,{j}<{v['cr']},{i}<{v['cn']})"
            for c, f_ in ((28, f"=IF({c_},({v['csx']}+{v['cp']}/2+{j}*{v['cp']}*SQRT(3)/2)*{v['cz']},{OFF})"), (29, f"=IF(AB{rr}={OFF},{OFF},(({i}+0.5)*{v['cp']}+{'1' if j % 2 else '-1'}*{v['cp']}/4)*{v['cz']})")):
                x = gd.ws.cell(row=rr, column=c, value=f_)
                x.number_format = "0.0"
                x.font = font(size=8)
    CG = (G0, G0 + CR_ * CN_ - 1)

    # ------------------------------------------------------------------ lines
    gd.section(G0 - 2, "Points", 13, 15)
    gd.heads(G0 - 1, 13, ["Line", "x", "y"])
    p = Paths(gd, G0)
    p.zoom = v["cz"]
    ln = lambda e: f"{e}"
    neg = lambda e: f"-{e}"
    E = "E"
    Rv2, Rh, Rh2 = f"({v['Rv']}+{v['cv']})", v["R"], f"({v['R']}+{v['bh']})"
    p.rect("Shell", "OUTLINE", E, v["xs"], v["Rs"], f"{v['xR']}-{v['fSt']}", neg(v["Rs"]), on)
    p.rect("Shell, inside", "METAL", E, v["ts"], v["R"], v["xR"], neg(v["R"]), on)
    p.add("Channel and bonnet", "OUTLINE", E, "poly", [(neg(v["fTt"]), v["Rc"]), (neg(v["chL"]), v["Rc"])] + ell(neg(v["chL"]), Rh2, -1) + [(neg(v["chL"]), neg(v["Rc"])), (neg(v["fTt"]), neg(v["Rc"]))], cond=on)
    p.add("Channel, inside", "METAL", E, "poly", [("0", v["R"]), (neg(v["chL"]), v["R"])] + ell(neg(v["chL"]), Rh, -1) + [(neg(v["chL"]), neg(v["R"])), ("0", neg(v["R"]))], cond=on)
    xc = f"({v['xR']}+{v['rev']})"
    p.add("Shell cover", "OUTLINE", E, "poly", [(f"{v['xR']}+{v['fSt']}", Rv2)] + ell(xc, Rv2, 1) + [(f"{v['xR']}+{v['fSt']}", neg(Rv2))], cond=on)
    p.add("Shell cover, inside", "METAL", E, "poly", [(v["xR"], v["Rv"])] + ell(xc, v["Rv"], 1) + [(v["xR"], neg(v["Rv"]))], cond=on)
    cvf = f"MAX({v['Rs']}+{v['fSw']},{Rv2}+40)"
    for nm, x1, x2, a, b in (("Channel body flange", neg(v["fTt"]), "0", v["R"], f"({v['Rc']}+{v['fTw']})"), ("Shell body flange, front", v["ts"], v["xs"], v["R"], f"({v['Rs']}+{v['fSw']})"),
                             ("Shell body flange, rear", f"{v['xR']}-{v['fSt']}", v["xR"], v["R"], f"({v['Rs']}+{v['fSw']})"), ("Shell cover flange", v["xR"], f"{v['xR']}+{v['fSt']}", v["Rv"], cvf)):
        p.rect(nm + ", top", "OUTLINE", E, x1, a, x2, b, on)
        p.rect(nm + ", bottom", "OUTLINE", E, x1, neg(a), x2, neg(b), on)
    tsr = f"({v['Rs']}+0.55*{v['fSw']})"
    p.rect("Tubesheet", "OUTLINE", E, "0", tsr, v["ts"], neg(tsr), on)
    p.rect("Floating tubesheet", "OUTLINE", E, f"{v['L']}-{v['ts']}", v["rf"], v["L"], neg(v["rf"]), on)
    p.add("Floating head", "OUTLINE", E, "poly", [(v["L"], v["rf"])] + ell(f"({v['L']}+30)", v["rf"], 1) + [(v["L"], neg(v["rf"]))], cond=on)
    p.add("Pass partition", "OUTLINE", E, "poly", [(f"-{v['chL']}-{v['R']}/2+4", "0"), ("0", "0")], cond=on, size=12)
    # baffles: comb along the shell wall; every third pair of points is one plate
    NB = 60
    for half_, sgn, nm in ((0, 1, "Baffles from the bottom"), (1, -1, "Baffles from the top")):
        pts = []
        far = f"IF({v['boil']}=1,{'' if sgn > 0 else '-'}{v['R']},{'' if sgn > 0 else '-'}({v['R']}-0.25*{v['ID']}))"
        wall = neg(v["R"]) if sgn > 0 else v["R"]
        for i in range(half_, NB, 2):
            k = f"MIN({i},MAX({half_},{v['nb']}-1-MOD({v['nb']}-1-{half_},2)))"
            x = f"({v['ts']}+{v['eg']}+{k}*{v['sp']})"
            pts += [(x, wall), (x, far), (x, wall)]
        p.add(nm, "BAFFLES", E, "comb", pts, cond=f"{v['nb']}>{half_}", size=10)
    # a few tube rows: the two outermost and the two either side of the pass lane
    hh, y0 = f"({v['pt']}*SQRT(3)/2)", f"(({v['od']}+16)/2)"
    par_top = f"$C${P_END}"
    gd.put(P_END, 2, "Outermost tube row", "label")
    gd.put(P_END, 3, f"=IF({on},SUMPRODUCT(MAX(($W${GR[0]}:$W${GR[1]}<={rl})*$V${GR[0]}:$V${GR[1]})),0)", "calc", "n1")
    pts = []
    for sgn in ("", "-"):
        for yy in (par_top, f"({par_top}-{hh})", f"({y0}+{hh})", y0):
            for q in ("+", "-"):
                y = f"{sgn}{yy}{q}{v['od']}/2" if sgn == "" else f"-({yy}){q}{v['od']}/2"
                pts += [(v["ts"], y), (f"{v['L']}-{v['ts']}", y), (v["ts"], y)]
    p.add("Tubes, outer and centre rows", "TUBES", E, "comb", pts, cond=f"AND({on},{v['tubes']}=1)")
    # nozzles
    for t_, x in (("S1", v["xS1"]), ("S2", v["xS2"]), ("S3", v["xS3"]), ("T1", v["xT"]), ("T2", v["xT"])):
        u, o, F_, G_ = v["u" + t_], f"{v[t_ + 'o']}/2", f"{v[t_ + 'F']}/2", v[t_ + "G"]
        r0 = v["Rs"] if t_[0] == "S" else v["Rc"]
        y1, y2 = f"{u}*{r0}", f"{u}*({v['r1']}-{G_})"
        y3 = f"{u}*{v['r1']}"
        cnd = f"AND({on},{v[t_ + 'o']}>0)"
        p.add(f"Nozzle {t_}", "NOZZLES", E, "poly", [(f"{x}-{o}", y1), (f"{x}-{o}", y2), (f"{x}-{F_}", y2), (f"{x}-{F_}", y3), (f"{x}+{F_}", y3), (f"{x}+{F_}", y2), (f"{x}+{o}", y2), (f"{x}+{o}", y1)], cond=cnd)
        p.add(f"Tag {t_}", "TEXT", E, "tag", [(f"{x}{'+' if t_[0] == 'S' else '-'}{F_}{'+' if t_[0] == 'S' else '-'}75", f"{u}*({v['r1']}-100)")], label=f'="{t_}"', cond=cnd)
    for nm, x in (("Saddle, fixed", v["sda"]), ("Saddle, sliding", v["xb"])):
        b = f"-{v['sdh']}"
        p.add(nm, "SUPPORTS", E, "poly", [(f"{x}-100", neg(v["Rs"])), (f"{x}-100", f"{b}+20"), (f"{x}-130", f"{b}+20"), (f"{x}-130", b), (f"{x}+130", b), (f"{x}+130", f"{b}+20"), (f"{x}+100", f"{b}+20"), (f"{x}+100", neg(v["Rs"]))], cond=on)
    p.add("Centre line", "CENTRE", E, "poly", [(f"{v['x0']}-90", "0"), (f"{v['x1']}+110", "0")], cond=on)
    dm = f"AND({on},{v['dims']}=1)"
    top = lambda k: f"({v['r1']}+{155 * k})"
    low = lambda k: f"-({v['r1']}+{155 * k})"
    txt = lambda e: f'=TEXT({e},"#,##0")'
    p.dim(E, (v["x0"], "0"), (v["x1"], "0"), top(3.1), False, txt(f"{v['x1']}-{v['x0']}"), dm, "Overall length")
    for t_, x, k in (("S1", v["xS1"], 2), ("S2", v["xS2"], 1), ("S3", v["xS3"], 2)):
        side = f"IF({v['u' + t_]}>0,1,-1)"
        at = f"{side}*({v['r1']}+155*{k})" if t_ != "S2" else f"{side}*({v['r1']}+155*IF({v['uS2']}>0,1,2))"
        p.dim(E, ("0", f"{side}*{v['Rs']}"), (x, f"{side}*({v['r1']}+30)"), at, False, txt(x), f"AND({dm},{v[t_ + 'o']}>0)", f"Nozzle {t_} from the tubesheet")
    p.dim(E, (v["xT"], f"({v['r1']}+30)"), ("0", v["Rs"]), top(1), False, txt(f"-{v['xT']}"), dm, "Channel nozzles from the tubesheet")
    p.dim(E, ("0", neg(v["Rs"])), (v["L"], neg(v["rf"])), low(3.1), False, f'=TEXT({v["L"]},"#,##0")&" tube length"', dm, "Tube length")
    p.dim(E, (v["sda"], f"-{v['sdh']}"), (v["xb"], f"-{v['sdh']}"), low(1), False, txt(f"{v['xb']}-{v['sda']}"), dm, "Between saddles")
    p.dim(E, ("0", neg(v["Rs"])), (v["sda"], f"-{v['sdh']}"), low(1), False, txt(v["sda"]), dm, "Tubesheet to the fixed saddle")
    p.dim(E, (f"{v['xb']}+130", f"-{v['sdh']}"), (v["x1"], "0"), f"({v['x1']}+260)", True, txt(v["sdh"]), dm, "Centre line height")
    p.dim(E, (v["x1"], "0"), (f"MAX({v['xS1']}*(({v['uS1']}>0)*1),{v['xS3']}*({v['S3o']}>0))+130", v["r1"]), f"({v['x1']}+260)", True, txt(v["r1"]), dm, "Nozzle face height")
    # ---- section A-A
    A_ = "S"
    p.circle("Shell outside", "OUTLINE", A_, "0", "0", v["Rs"], on)
    p.circle("Shell inside", "OUTLINE", A_, "0", "0", v["R"], on)
    p.circle("Tube limit", "HIDDEN", A_, "0", "0", f"({v['otl']}/2)", on)
    cy, cxv = f"(0.25*{v['ID']})", f"(0.3*{v['ID']})"
    for sg in ("", "-"):
        a, b = f"SQRT({v['R']}^2-{cy}^2)", f"SQRT({v['R']}^2-{cxv}^2)"
        p.add("Baffle edge", "HIDDEN", A_, "poly", [(f"IF({v['boil']}=1,{sg}{cxv},-{a})", f"IF({v['boil']}=1,-{b},{sg}{cy})"), (f"IF({v['boil']}=1,{sg}{cxv},{a})", f"IF({v['boil']}=1,{b},{sg}{cy})")], cond=on)
    p.add("Centre line, level", "CENTRE", A_, "poly", [(f"-{v['Rs']}-40", "0"), (f"{v['Rs']}+40", "0")], cond=on)
    p.add("Centre line, plumb", "CENTRE", A_, "poly", [("0", f"-{v['Rs']}-40"), ("0", f"{v['Rs']}+40")], cond=on)
    p.add("Tubes, upper half", "TUBES", A_, "dots", None, size=f"={v['od']}/2", cols=(24, 25), rows=GR)
    p.add("Tubes, lower half", "TUBES", A_, "dots", None, size=f"={v['od']}/2", cols=(24, 26), rows=GR)
    p.dim(A_, (neg(v["R"]), "0"), (v["R"], "0"), f"({v['Rs']}+75)", False, f'="Ø"&TEXT({v["ID"]},"#,##0")&" inside"', dm, "Shell inside diameter")
    p.dim(A_, (f"-{v['otl']}/2", "0"), (f"{v['otl']}/2", "0"), f"-({v['Rs']}+75)", False, f'="Ø"&TEXT({v["otl"]},"#,##0")&" over the tubes"', dm, "Diameter over the tubes")
    # ---- view on the bonnet
    B_ = "B"
    Rf = f"({v['Rc']}+{v['fTw']})"
    p.circle("Body flange", "OUTLINE", B_, "0", "0", Rf, on)
    p.circle("Channel", "OUTLINE", B_, "0", "0", v["Rc"], on)
    p.circle("Bolt circle", "CENTRE", B_, "0", "0", f"({v['Rc']}+0.6*{v['fTw']})", on)
    for t_ in ("T1", "T2"):
        u, o, F_, G_ = v["u" + t_], f"{v[t_ + 'o']}/2", f"{v[t_ + 'F']}/2", v[t_ + "G"]
        y1, y2, y3 = f"{u}*SQRT({Rf}^2-({o})^2)", f"{u}*({v['r1']}-{G_})", f"{u}*{v['r1']}"
        p.add(f"Nozzle {t_}", "NOZZLES", B_, "poly", [(f"-{o}", y1), (f"-{o}", y2), (f"-{F_}", y2), (f"-{F_}", y3), (F_, y3), (F_, y2), (o, y2), (o, y1)], cond=on)
        p.add(f"Tag {t_}", "TEXT", B_, "tag", [(f"{F_}+70", f"{u}*({v['r1']}-40)")], label=f'="{t_}"', cond=on)
    sl = f"({v['sdl']}/2)"
    yk = f"SQRT(MAX(0,{Rf}^2-{sl}^2))"
    b = f"-{v['sdh']}"
    p.add("Saddle", "SUPPORTS", B_, "poly", [(f"-{sl}", f"-{yk}"), (f"-{sl}", f"{b}+20"), (f"-{sl}-25", f"{b}+20"), (f"-{sl}-25", b), (f"{sl}+25", b), (f"{sl}+25", f"{b}+20"), (sl, f"{b}+20"), (sl, f"-{yk}")], cond=on)
    p.add("Centre line, level", "CENTRE", B_, "poly", [(f"-{Rf}-50", "0"), (f"{Rf}+50", "0")], cond=on)
    p.add("Centre line, plumb", "CENTRE", B_, "poly", [("0", f"-{Rf}-50"), ("0", f"{Rf}+50")], cond=on)
    p.dim(B_, (neg(Rf), "0"), (Rf, "0"), f"({v['r1']}+110)", False, f'="Ø"&TEXT(2*{Rf},"#,##0")&" flange"', dm, "Body flange diameter")
    p.dim(B_, (f"{sl}+25", b), (Rf, "0"), f"({Rf}+150)", True, txt(v["sdh"]), dm, "Centre line height")
    # ---- WHRU coil, face and side
    W_ = "W"
    cn = f"{v['con']}=1"
    dw = f"AND({cn},{v['dims']}=1)"
    H, Lc = v["cH"], v["cl"]
    p.rect("Casing, face", "SUPPORTS", W_, "-150", "-150", f"{Lc}+150", f"{H}+150", cn)
    p.rect("Finned face", "OUTLINE", W_, "0", "0", Lc, H, cn)
    pts = []
    for i in range(CN_):
        y = f"(MIN({i},{v['cn']}-1)+0.5)*{v['cp']}"
        pts += [("-150", y), (f"{Lc}+150", y), ("-150", y)]
    p.add("Tubes, face", "TUBES", W_, "comb", pts, cond=f"AND({cn},{v['tubes']}=1)")
    hx = v["cho"]
    p.rect("Oil header", "NOZZLES", W_, f"-210-{hx}", "-60", "-210", f"{H}+60", cn)
    p.rect("Header nozzle", "NOZZLES", W_, f"-430-{hx}", f"{H}/2-{hx}/2", f"-210-{hx}", f"{H}/2+{hx}/2", cn)
    sx, dp = v["csx"], v["cd"]
    p.rect("Casing, side", "SUPPORTS", W_, f"{sx}-150", "-150", f"{sx}+{dp}+150", f"{H}+150", cn)
    p.add("Coil tubes, side", "BAFFLES", W_, "dots", None, size=f"={I['co_do']}*500+{I['co_fh']}*1000", cols=(28, 29), rows=CG)
    for k in (0.25, 0.5, 0.75):
        p.add("Exhaust", "DIMENSIONS", W_, "poly", [(f"{sx}-620", f"{k}*{H}"), (f"{sx}-260", f"{k}*{H}"), (f"{sx}-340", f"{k}*{H}+22"), (f"{sx}-340", f"{k}*{H}-22"), (f"{sx}-260", f"{k}*{H}")], cond=cn)
    p.add("Tag exhaust in", "TEXT", W_, "tag", [(f"{sx}-440", f"0.75*{H}+110")], label=f'=TEXT({hq("tin")},"0")&" °C"', cond=cn)
    p.add("Tag exhaust out", "TEXT", W_, "tag", [(f"{sx}+{dp}+400", f"0.75*{H}")], label=f'=TEXT({hq("tout")},"0")&" °C"', cond=cn)
    p.dim(W_, ("0", H), (Lc, H), f"({H}+330)", False, f'=TEXT({Lc},"#,##0")&" finned length"', dw, "Finned length")
    p.dim(W_, (Lc, "0"), (Lc, H), f"({Lc}+330)", True, f'=TEXT({H},"#,##0")', dw, "Coil height")
    p.dim(W_, (f"{sx}-150", f"{H}+150"), (f"{sx}+{dp}+150", f"{H}+150"), f"({H}+330)", False, f'=TEXT({dp}+300,"#,##0")', dw, "Casing depth")
    # ------------------------------------------------------------------ index
    gd.section(G0 - 2, "Lines on the live drawings", 5, 12)
    gd.heads(G0 - 1, 5, ["No.", "Part", "Layer", "View", "Kind", "First", "Last", "Text"])
    for i, q in enumerate(p.index):
        rr = G0 + i
        gd.put(rr, 5, i + 1, "note", "int")
        gd.put(rr, 6, q["part"], "label")
        gd.put(rr, 7, q["layer"], "label")
        gd.put(rr, 8, q["view"], "label")
        gd.put(rr, 9, q["kind"], "label")
        gd.put(rr, 10, q["first"], "note", "int")
        gd.put(rr, 11, q["last"], "note", "int")
        gd.put(rr, 12, q["label"] if q["label"] else None, "calc")
        # size (radius or line width), angle and columns of the points, for the export
        gd.put(rr, 16, q["size"], "note", "0.0")
        gd.put(rr, 17, q["angle"], "note", "0")
        gd.put(rr, 18, q["cols"][0], "note", "0")
        gd.put(rr, 19, q["cols"][1], "note", "0")
        q["row"] = rr
    for c, t in ((16, "Size"), (17, "Angle"), (18, "x col."), (19, "y col.")):
        gd.heads(G0 - 1, c, [t], align="right")
        gd.ws.column_dimensions[CL(c)].width = 6
    name("GA_Index", "GA_Data", G0, 5)
    gd.put(P_END + 1, 2, "Tubes drawn in section A-A", "label")
    gd.put(P_END + 1, 3, f'=IF({v["tubes"]}=1,COUNTIF($X${GR[0]}:$Z${GR[1]},">-90000")-COUNTIF($X${GR[0]}:$X${GR[1]},">-90000"),{v["nt"]})', "calc", "int")
    name("GA_TubesDrawn", "GA_Data", P_END + 1, 3)
    name("GA_Tubes", "GA_Data", int(v["nt"].split("$")[2]), 3)
    name("GA_Count", "GA_Data", G0 - 3, 11)
    gd.put(G0 - 3, 10, "Lines", "note", align="right")
    gd.put(G0 - 3, 11, len(p.index), "input", "int")
    gd.ws.freeze_panes = f"C{G0}"
    d["GA"] = dict(V=V, index=p.index, pts=(G0, p.r - 1), grid=GR, coil=CG)
    ga_live(d)


def _chart(d, view, w_px, h_px, xr, yr, tube_pt=None, skip=()):
    """One view as a scatter chart to scale: the plot fills the frame and the axes are fixed in millimetres."""
    from openpyxl.chart import Reference, ScatterChart, Series
    from openpyxl.chart.data_source import StrRef
    from openpyxl.chart.label import DataLabel, DataLabelList
    from openpyxl.chart.layout import Layout, ManualLayout
    from openpyxl.chart.marker import Marker
    from openpyxl.chart.series import SeriesLabel
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.drawing.line import LineProperties
    g = ns(d)
    ws = g.S["GA_Data"].ws
    ch = ScatterChart()
    ch.style = 2
    ch.scatterStyle = "lineMarker"
    ch.legend = None
    ch.title = None
    ch.roundedCorners = False
    ch.width, ch.height = w_px / 96 * 2.54, h_px / 96 * 2.54
    ch.graphical_properties = GraphicalProperties(solidFill="FFFFFF", ln=LineProperties(solidFill="BFBFBF", w=9525))
    ch.plot_area.graphicalProperties = GraphicalProperties(noFill=True, ln=LineProperties(noFill=True))
    ch.plot_area.layout = Layout(ManualLayout(layoutTarget="inner", xMode="edge", yMode="edge", x=0.0, y=0.0, w=1.0, h=1.0))
    for ax, r in ((ch.x_axis, xr), (ch.y_axis, yr)):
        ax.scaling.min, ax.scaling.max = r
        ax.delete = True
        ax.majorGridlines = None
    for q in d["GA"]["index"]:
        if q["view"] != view or q["layer"] in skip:
            continue
        a, b = q["first"], q["last"]
        s = Series(Reference(ws, min_col=q["cols"][1], min_row=a, max_row=b), Reference(ws, min_col=q["cols"][0], min_row=a, max_row=b), title=q["part"])
        col, pt, dash = LAYER[q["layer"]]
        s.smooth = False
        s.marker = Marker(symbol="none")
        ln = LineProperties(solidFill=col, w=int(pt * 12700))
        if dash:
            ln.prstDash = dash
        if q["kind"] == "dots":
            ln = LineProperties(noFill=True)
            s.marker = Marker(symbol="circle", size=tube_pt)
            s.marker.graphicalProperties = GraphicalProperties(solidFill="E3EAF8" if q["layer"] == "TUBES" else "F8EBDD", ln=LineProperties(solidFill=col, w=6350))
        if q["part"] == "Pass partition":
            ln.w = 25400
        s.graphicalProperties = GraphicalProperties(ln=ln)
        if q["label"]:
            s.tx = SeriesLabel(strRef=StrRef(f"'GA_Data'!$L${q['row']}"))
            size = 800 if q["kind"] == "dim" else 900
            tx = g._rich(size, q["kind"] == "tag", col if q["kind"] == "dim" else "1A1A1A")
            if q["angle"]:
                from openpyxl.chart.text import RichText
                from openpyxl.drawing.text import RichTextProperties
                tx = RichText(bodyPr=RichTextProperties(rot=-5400000, vert="horz"), p=tx.p)
            lab = DataLabel(idx=4 if q["kind"] == "dim" else 0, dLblPos=("l" if q["angle"] else "t") if q["kind"] == "dim" else "ctr", showSerName=True, showVal=False, showCatName=False, showLegendKey=False, showPercent=False, showBubbleSize=False, txPr=tx)
            s.dLbls = DataLabelList(dLbl=[lab], showSerName=False, showVal=False, showCatName=False, showLegendKey=False, showPercent=False, showBubbleSize=False)
        ch.series.append(s)
    return ch


def ga_live(d):
    g = ns(d)
    S, I, HO, MX, name = g.S, g.I, g.HO, g.MX, g.name
    HXR, HXN = g.HX["S2"]["rows"], g.HXN
    gl = S["GA_Live"]
    ws = gl.ws
    for c, w in dict(B=36, C=16, D=16, E=10, F=13, G=2.5).items():
        ws.column_dimensions[c].width = w
    for c in range(8, 24):
        ws.column_dimensions[CL(c)].width = 12.5
    LAST, X, DC = 23, 2, "H"                                                        # tables start in column B, drawings in H
    gl.title("Live equipment drawings", "Drawn to scale from the live case: change the case, a toggle or an input and the metal redraws. Export DXF writes the same lines for AutoCAD.", LAST, units="mm")
    V = d["GA"]["V"]
    v = {k: f"'GA_Data'!{a}" for k, a in V.items()}
    lastc = CL(3 + HXN)
    pos = v["pos"]
    on = f"{pos}>0"
    hx = lambda k: f"INDEX('HX_S2'!$D${HXR[k]}:${lastc}${HXR[k]},{pos})"
    mv = lambda k: f"INDEX('Mech'!$D${MX[k]}:${lastc}${MX[k]},{pos})"
    f = lambda e, z='""': f"=IF({on},{e},{z})"
    for r in range(5, 100):
        ws.row_dimensions[r].height = 15
    ws.row_dimensions[5].height = 28
    gl.section(6, "Shell-and-tube exchangers of S2, general arrangement", 2, LAST)
    for r_, t, nm, n, opts in ((7, "Exchanger", "Sel_GA", "Amine reboiler", ",".join(a for a, _ in GA_CHOICES)), (8, "Dimensions", "Sel_GADim", "On", "On,Off"), (9, "Tubes", "Sel_GATube", "On", "On,Off")):
        gl.put(r_, 2, t, "label", bold=True)
        gl.put(r_, 3, n, "input", bold=r_ == 7, align="center")
        ws.merge_cells(start_row=r_, start_column=3, end_row=r_, end_column=4)
        name(nm, "GA_Live", r_, 3)
        gl.dv_list([f"C{r_}"], opts, "Pick the exchanger to draw" if r_ == 7 else None)
    dr = LAY["drawn"]
    PI = d["PIPING"]
    pp = lambda k: f"'Piping'!{PI[k]}"
    ok1 = f"AND({pp('E1sid')}={dr['e01']['sid']:.0f},{pp('E1nt')}={dr['e01']['nt']},{pp('E1np')}*{pp('E1ns')}={dr['e01']['shells']})"
    ok3 = f"AND(ROUND({pp('E3sid')},2)={dr['e03']['sid']:.0f},{pp('E3nt')}={dr['e03']['nt']},{pp('E3np')}*{pp('E3ns')}={dr['e03']['shells']})"
    d["MATCH1"], d["MATCH3"] = ok1, ok3
    st = (f'=IF({pos}=0,Sel_GA&" is not used in this case.",{hx("id")}&", "&{hx("np")}*{hx("ns")}&IF({hx("np")}*{hx("ns")}>1," shells, "," shell, ")&{hx("status")}&". "&'
          f'IF(Sel_GA="Amine reboiler",IF({ok1},"Same as CAD drawing HR-E01-GA.","CAD drawing HR-E01-GA was made for 2 shells of 31 in.: this case needs another size."),'
          f'IF(Sel_GA="Inlet gas preheater",IF({ok3},"Same as CAD drawing HR-E03-GA.","CAD drawing HR-E03-GA was made for 1 shell of 29 in.: this case needs another size."),"Already in the plant or not drawn in CAD.")))')
    gl.put(7, 8, st, "calc", bold=True)
    name("GA_Status", "GA_Live", 7, 8)
    # charts, to scale: elevation 7.75 mm a pixel, section 2.857, bonnet 4.5, coil by its own scale
    e_w, e_h = 1200, 420
    ws.add_chart(_chart(d, "E", e_w, e_h, (-1500, -1500 + e_w * 7.75), (-e_h * 7.75 / 2, e_h * 7.75 / 2)), DC + "8")
    gl.put(30, 8, f'=IF({on},"SECTIONAL ELEVATION, "&{hx("id")}&"  "&UPPER(Sel_GA),"")', "calc", bold=True)
    s_h, k = 460, 2.857
    ws.add_chart(_chart(d, "S", 480, s_h, (-240 * k, 240 * k), (-230 * k, 230 * k), tube_pt=5), DC + "31")
    ws.add_chart(_chart(d, "B", 480, s_h, (-215 * 4.7, 265 * 4.7), (-240 * 4.7, 220 * 4.7)), "N31")
    gl.put(55, 8, f'=IF({on},"SECTION A-A, "&{v["nt"]}&" tubes on a "&TEXT({v["pt"]},"0.0")&" mm pitch","")', "calc", bold=True)
    gl.put(55, 14, f'=IF({on},"VIEW ON THE BONNET END","")', "calc", bold=True)
    gl.section(58, "Exhaust coil WHRU, view on the gas inlet face and side view", 2, LAST)
    ck = f"AND('HotOil'!{HO['c_nt']}={dr['coil']['nT']},'HotOil'!{HO['c_rows']}={dr['coil']['rows']},ABS('HotOil'!{HO['c_lt']}*1000-{dr['coil']['L']})<5)"
    d["MATCHC"] = ck
    gl.put(59, 8, f'=IF({v["con"]}=0,"No exhaust coil in this case.",{v["cn"]}&" tubes a row, "&{v["cr"]}&" rows, "&TEXT({v["cl"]},"#,##0")&" mm finned length. "&IF({ck},"Same as CAD drawing HR-WHRU-GA.","CAD drawing HR-WHRU-GA was made for 27 tubes a row and 10 rows: this case needs another size."))', "calc", bold=True)
    ws.add_chart(_chart(d, "W", 1200, 560, (-1100, 10900), (-500, 5100), tube_pt=7), DC + "60")

    def table(r, title, heads, rows):
        gl.heads(r, X, [title] + heads, wrap=False)
        ws.row_dimensions[r].height = 15
        for i, row in enumerate(rows):
            rr = r + 1 + i
            gl.put(rr, X, row[0], "label" if not str(row[0]).startswith("=") else "calc")
            for j, cell in enumerate(row[1:]):
                if cell is None:
                    continue
                e, fm = cell if isinstance(cell, tuple) else (cell, None)
                gl.put(rr, X + 1 + j, e, "calc", fm, align="right")
            for cc in range(X, X + 1 + len(heads)):
                ws.cell(row=rr, column=cc).border = Border(bottom=hair)
        return r + len(rows) + 2

    T = f"{hx('ht')}=1"
    side = lambda a, b: f"IF({T},{a},{b})"
    # short fluid names for the narrow columns
    ids = {"H1": "Raw gas, hot", "H2": "Sales gas", "H3": "Lean amine", "H4": "Overhead", "H5": "Lean glycol", "H6": "Exhaust", "C1": "Rich amine", "C2": "Boiling amine", "C3": "Rich glycol", "C4": "Boiling glycol", "C5": "Raw gas, cold"}
    nm_ = lambda k_: "INDEX({" + ",".join(f'"{t}"' for t in ids.values()) + "},MATCH(" + hx(k_) + ",{" + ",".join(f'"{t}"' for t in ids) + "},0))"
    hot, cold = f'IF({hx("oil")}=1,"Hot oil",{nm_("hot")})', nm_("cold")
    tio = lambda i, o: f'TEXT({i},"0")&" / "&TEXT({o},"0")'
    r = table(11, "Design data", ["Shell side", "Tube side"], [
        ("Fluid", f(side(cold, hot)), f(side(hot, cold))),
        ("Flow per shell, kg/s", (f(mv("S1m")), "n1"), (f(mv("T1m")), "n1")),
        ("Temperature in / out, °C", f(side(tio(hx("tci"), hx("tco")), tio(hx("thi"), hx("tho")))), f(side(tio(hx("thi"), hx("tho")), tio(hx("tci"), hx("tco"))))),
        ("Design pressure, kPag", (f(mv("pS")), "n0"), (f(mv("pT")), "n0")), ("Design temperature, °C", (f(mv("tD")), "n0"), (f(mv("tD")), "n0")),
        ("Hydrotest pressure, kPag", (f(f"CEILING(1.3*{mv('pS')}-0.000001,10)"), "n0"), (f(f"CEILING(1.3*{mv('pT')}-0.000001,10)"), "n0")),
        ("Pressure drop, kPa", (f(f"IF({v['boil']}=1,0,{hx('dpS')})"), "n0"), (f(hx("dpT")), "n0")), ("Velocity, m/s", (f(f"IF({v['boil']}=1,0,{hx('vS')})"), "n1"), (f(hx("vT")), "n1"))])
    r = table(r, "Performance", ["Value"], [("Duty, all shells, kW", (f(hx("q")), "n0")), ("Shells, parallel × series", f(f'{hx("np")}&" × "&{hx("ns")}')), ("Area needed / installed, m²", f(f'TEXT({hx("areq")},"0")&" / "&TEXT({hx("ainst")},"0")')),
                                              ("U design, W/m²·K", (f(f"{hx('ud')}*1000"), "n0")), ("Mean temperature difference, °C", (f(f"{hx('lm')}*{hx('F')}"), "n1"))])
    noz = []
    for t_ in ("S1", "S2", "S3", "T1", "T2"):
        c_ = f"AND({on},{v[t_ + 'o']}>0)"
        w = lambda e: f'=IF({c_},{e},"")'
        noz.append((f"{t_}  " + {"S1": "Shell in", "S2": "Shell out", "S3": "Shell out, second return", "T1": "Tubes in", "T2": "Tubes out"}[t_], (w(mv(t_ + "n")), "int"), (w(mv("cS" if t_[0] == "S" else "cT")), "int"), (w(mv(t_ + "v")), "n1"), (w(f"{mv(t_ + 'r')}*{mv(t_ + 'v')}^2/{mv(t_ + 'l')}"), "pct0")))
    r = table(r, "Nozzles", ["NPS", "Class", "m/s", "ρv² of limit"], noz)
    pl = [("Shell", "shc", "sh"), ("Shell cover", "cvc", "cv"), ("Channel", "chc", "ch"), ("Bonnet head", "bhc", "bh"), ("Tubesheets", "tsc", "ts")]
    r = table(r, "Plate, mm", ["Calculated", "Used"], [(a, (f(mv(b)), "n1"), (f(mv(c)), "n1")) for a, b, c in pl])
    r = table(r, "Bundle and weight", ["Count", "mm"], [("Baffles or support plates", (f(mv("nb")), "int"), (f(mv("bt")), "n1")), ("Tie rods", (f(mv("rn")), "int"), (f(mv("rd")), "n1")), ("Weight empty / full of water, kg", (f(mv("dry")), "n0"), (f(mv("wet")), "n0"))])
    # title block
    tb = r
    box = Side(style="thin", color="1A1A1A")
    rows = [("UNIVERSITY OF WATERLOO", "CHE 482 Individual Project"), (f'=IF({on},{hx("id")}&"  "&Sel_GA,Sel_GA)', "Units  mm"), ("Drawn by  T. van den Heuvel", '="Case  "&Live_Case_Name'), ("Preliminary. Not for fabrication.", None)]
    for i, (a, b_) in enumerate(rows):
        rr = tb + i
        gl.put(rr, X, a, "calc" if str(a).startswith("=") else "label", bold=i < 2, size=10 if i < 2 else 9)
        if b_:
            gl.put(rr, X + 4, b_, "calc" if b_.startswith("=") else "label", align="right")
        for cc in range(X, X + 5):
            ws.cell(row=rr, column=cc).border = Border(top=box, bottom=box if i == len(rows) - 1 else None, left=box if cc == X else None, right=box if cc == X + 4 else None)
    assert tb + 4 <= 58, tb
    ho = lambda k_: f"'HotOil'!{HO[k_]}"
    c1 = lambda e: f'=IF({v["con"]}=1,{e},"")'
    table(60, "Exhaust coil", ["Value"], [("Duty, kW", (c1(ho("q")), "n0")), ("Exhaust flow, kg/s", (c1(ho("c_mg")), "n1")), ("Exhaust in / out, °C", c1(tio(ho("tin"), ho("tout")))), ("Oil in / out, °C", c1(tio(ho("ret"), ho("supply")))),
                                          ("Tubes, 2 in. finned", (c1(f"{ho('c_nt')}*{ho('c_rows')}"), "n0")), ("Tubes a row × rows", c1(f'{ho("c_nt")}&" × "&{ho("c_rows")}')), ("Finned length, mm", (c1(f"{ho('c_lt')}*1000"), "n0")),
                                          ("Finned surface needed / installed, m²", c1(f'TEXT({ho("c_areq")},"#,##0")&" / "&TEXT({ho("c_area")},"#,##0")')), ("U on the finned surface, W/m²·K", (c1(ho("c_uo")), "n1")), ("Fin efficiency", (c1(ho("c_ef")), "pct0")),
                                          ("Oil circuits × passes", c1(f'{_abs(PI["circuits"])}&" × "&{_abs(PI["passes"])}')), ("Oil velocity, m/s", (c1(_abs(PI["coilV"])), "n1")), ("Oil pressure drop, kPa", (c1(_abs(PI["coilDp"])), "n0")),
                                          ("Gas pressure drop, coil, kPa", (c1(ho("c_dpc")), "n2")), ("Weight of finned tubes, kg", (c1(f"'Piping'!{PI['ol_mc']}"), "n0"))])
    ws.freeze_panes = "A6"
    gl.print_setup("A1:W90")
    ws.page_setup.fitToHeight = 1
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID


def _abs(e):
    """Put the sheet name on every $-address of an expression written for the Piping tab."""
    import re
    return re.sub(r"(?<![!:'A-Za-z$])(\$[A-Z]{1,2}\$\d+(?::\$[A-Z]{1,2}\$\d+)?)", r"'Piping'!\1", e)


# ====================================================================================== Flow
BOX = (22, 188, 684, 583)                                                          # part of HR-PFD-01 behind the live numbers, sheet mm
PXMM = 2.0                                                                         # screen pixels per sheet mm


def _picture(ws, path, x, y, w, h):
    """A picture at a fixed place on the sheet, in pixels from the top-left corner."""
    from openpyxl.drawing.image import Image
    from openpyxl.drawing.spreadsheet_drawing import AbsoluteAnchor
    from openpyxl.drawing.xdr import XDRPoint2D, XDRPositiveSize2D
    im = Image(str(path))
    e = lambda v: int(round(v * 9525))
    im.anchor = AbsoluteAnchor(pos=XDRPoint2D(e(x), e(y)), ext=XDRPositiveSize2D(e(w), e(h)))
    ws.add_image(im)


def _rows_px(ws, upto):
    """Height of the rows above a row, in pixels."""
    return sum((ws.row_dimensions[r].height or 15) for r in range(1, upto)) * 96 / 72


def _heads(sh, r, c, items):
    sh.heads(r, c, [t for t, _ in items], wrap=False)
    for i, (_, al) in enumerate(items):
        x = sh.ws.cell(row=r, column=c + i)
        x.alignment = Alignment(horizontal=al, vertical="bottom")
    sh.ws.row_dimensions[r].height = 15


def flow(d):
    g = ns(d)
    S, I, HO, NET, name = g.S, g.I, g.HO, g.NET, g.name
    fl = S["Flow"]
    ws = fl.ws
    ws.column_dimensions["B"].width = 26
    for c in range(3, 17):
        ws.column_dimensions[CL(c)].width = 12.3
    LAST = 16
    fl.title("Flow diagram, live case", "The selected design S2 on drawing HR-PFD-01, with the numbers of the live case. Step through the cases with the buttons and watch them change.", LAST, units="As shown")
    ws.row_dimensions[5].height = 28
    TOP = 6
    h_px = (BOX[3] - BOX[1]) * PXMM
    n_rows = math.ceil((h_px + 12) / 20)
    for r in range(TOP, TOP + n_rows):
        ws.row_dimensions[r].height = 15
    y0 = _rows_px(ws, TOP) + 6
    x0 = 28
    _picture(ws, HERE / "assets" / "flow.png", x0, y0, (BOX[2] - BOX[0]) * PXMM, h_px)
    P = d["PIPING"]
    pi = lambda k: f"'Piping'!{P[k]}"
    ln = lambda no, c: f"'Piping'!${c}${P['LR'][no]}"
    ho = lambda k: f"'HotOil'!{HO[k]}"
    e3 = f"{pi('E3pos')}>0"
    e1 = f"{pi('E1pos')}>0"
    q_on = f"{ho('q')}>0"
    mx = g.Q["exhaustKgS"]
    rx = lambda t: f"(101300*0.95/(287*({t}+273.15)))"
    gas = lambda p, t: f"(({p}+101.3)*{I['gas_mw']}/({I['gas_z']}*8.314*({t}+273.15)))"
    pc, ph = I["p_C5"], I["p_H1"]
    sh = f"IF({pi('E3pos')}>0,{pi('E3dpS')},0)"
    back = f"({pi('du_net')}/1000+{ho('c_dpc')})"
    a_amine = f"({pi('E1mS')}*{pi('E1np')})"
    # stream table: description, phase, flow, temperature, pressure, density, line, condition for use
    ST = [("Raw gas to E-03", "Gas", ln("NG-101", "P"), pi("E3tci"), pc, None, "NG-101", e3), ("Raw gas from E-03", "Gas", ln("NG-102", "P"), pi("E3tco"), f"{pc}-{sh}", None, "NG-102", e3),
          ("Compressor discharge", "Gas", ln("NG-103", "P"), pi("E3thi"), ph, None, "NG-103", e3), ("Gas to AC-01", "Gas", ln("NG-104", "P"), pi("E3tho"), f"{ph}-IF({e3},{pi('E3dpT')},0)", None, "NG-104", e3),
          ("Exhaust, inlet turbine", "Gas", f"{mx}/2", ho("tin"), back, "x", "EX-101", q_on), ("Exhaust, sales turbine", "Gas", f"{mx}/2", ho("tin"), back, "x", "EX-102", q_on), ("Exhaust to the coil", "Gas", mx, ho("tin"), f"{back}-0.13", "x", "EX-103", q_on),
          ("Exhaust to the stack", "Gas", mx, ho("tout"), "0", "x", "Main stack", q_on), ("Hot-oil supply", "Liquid", ho("mOil"), ho("supply"), pi("p_wo"), I["oilRho"], "HO-101", q_on), ("Hot oil from E-01", "Liquid", ho("mOil"), ho("ret"), pi("p_eo"), I["oilRho"], "HO-103", q_on),
          ("Pump suction", "Liquid", ho("mOil"), ho("ret"), pi("p_suc"), I["oilRho"], "HO-105", q_on), ("Pump discharge", "Liquid", ho("mOil"), ho("ret"), pi("p_dis"), I["oilRho"], "HO-106", q_on),
          ("Amine to E-01", "Liquid", a_amine, I["c2Out"], "125", I["amine_rho"], "AM-101", e1), ("Amine from E-01", "20 % vapour", a_amine, I["c2Out"], "105", ln("AM-103", "Q"), "AM-103, 104", e1)]
    r0 = TOP + n_rows + 1
    fl.section(r0, "Stream table", 2, LAST)
    fl.heads(r0 + 1, 2, ["Stream"] + [str(i + 1) for i in range(14)])
    rows = ["Description", "Phase", "Flow, kg/s", "Temperature, °C", "Pressure, kPag", "Density, kg/m³", "Volume flow, m³/h", "Line", "On the diagram"]
    R = {k: r0 + 2 + i for i, k in enumerate(("d", "ph", "m", "t", "p", "rho", "v", "ln", "tx"))}
    for k, t in zip(R, rows):
        fl.put(R[k], 2, t, "label")
    ws.row_dimensions[R["d"]].height = 25
    for i, (de, phs, m, t, pr, rho, line, cond) in enumerate(ST):
        c = 3 + i
        C = CL(c)
        x = fl.put(R["d"], c, de, "label", align="right", wrap=True, size=8)
        fl.put(R["ph"], c, phs, "label", align="right", size=8)
        w = lambda e: f'=IF({cond},{e},"")'
        fl.put(R["m"], c, w(m), "calc", "n1")
        fl.put(R["t"], c, w(t), "calc", "n0")
        fl.put(R["p"], c, w(pr), "calc", '#,##0_)' if pr not in (back, "0") and "0.13" not in pr else '0.0_)')
        rr = rx(f"{C}{R['t']}") if rho == "x" else gas(f"{C}{R['p']}", f"{C}{R['t']}") if rho is None else rho
        fl.put(R["rho"], c, f'=IF({C}{R["t"]}="","",{rr})', "calc", "[<1]0.00_);[<100]0.0_);#,##0_)")
        fl.put(R["v"], c, f'=IF({C}{R["m"]}="","",{C}{R["m"]}/{C}{R["rho"]}*3600)', "calc", "n0")
        fl.put(R["ln"], c, line, "label", align="right", size=8)
        fl.put(R["tx"], c, f'=IF({C}{R["m"]}="","not used",TEXT({C}{R["t"]},"0")&" °C"&CHAR(10)&TEXT({C}{R["m"]},"0.0")&" kg/s")', "calc", align="right", wrap=True, size=8)
        for k in R:
            ws.cell(row=R[k], column=c).border = Border(bottom=hair)
    for k in R:
        ws.cell(row=R[k], column=2).border = Border(bottom=hair)
    ws.row_dimensions[R["tx"]].height = 26
    fl.put(R["tx"] + 1, 2, "Pressures of the hot oil come from the loop on Piping; amine pressures are typical of a regenerator bottom. The exhaust is split equally between the two turbines (assumed).", "note")
    # equipment labels and results
    r1 = R["tx"] + 4
    fl.section(r1 - 1, "Equipment labels and results shown on the diagram", 2, LAST)
    _heads(fl, r1, 2, [("Item", "left"), ("Text", "left")])
    nd0, nd1 = NET["S2"]["d0"], NET["S2"]["d1"]
    RU = g.RU
    fired = lambda col: f"'Roll-Up'!{col}{RU['qh']}"
    eq = [("e3", "E-03 duty", f'=IF({e3},TEXT({pi("E3q")},"#,##0")&" kW","not used")'), ("e1", "E-01 duty and size", f'=IF({e1},TEXT({pi("E1q")},"#,##0")&" kW"&CHAR(10)&{pi("E1np")}*{pi("E1ns")}&" × "&TEXT({pi("E1sid")},"0.##")&" in.","not used")'),
          ("wh", "WHRU duty and size", f'=IF({q_on},TEXT({ho("q")},"#,##0")&" kW, "&{ho("c_nt")}&" × "&{ho("c_rows")}&" tubes","not used")'), ("pu", "Pump", f'=IF({q_on},TEXT({ho("m3h")},"#,##0")&" m³/h, "&TEXT({pi("pu_head")},"0")&" m, "&TEXT({pi("pu_shaft")},"0")&" kW","")'),
          ("tv", "TV-102", f'=IF({q_on},"NPS "&\'Piping\'!$C${P["dpv"]}&", "&TEXT({pi("dp_tv")},"0")&" kPa","")'), ("tk", "Expansion tank", f'=IF({q_on},TEXT({pi("ol_vol")},"0.0")&" m³","")'), ("oil", "Oil in circulation", f'=IF({q_on},TEXT({pi("ol_tot")},"0.0")&" m³ of oil","")'),
          ("k0", "Case", "=Live_Case_Name"), ("k1", "Fired heat", f'="Fired heat   "&TEXT({fired("D")},"0.00")&" MW today,  "&TEXT({fired("G")},"0.00")&" MW with S2"'), ("k2", "Heat recovered", f'="Heat recovered   "&TEXT(({ho("q")}+IF({e3},{pi("E3q")},0))/1000,"0.00")&" MW from exhaust and compressor discharge"'),
          ("k3", "Capital and value", f'="Capital   "&TEXT({g.CAPEX["S2"]}/10^6,"$0.00")&" M,   NPV   "&TEXT({g.CF["S2"]["npv"]}/10^6,"$0.00")&" M"'), ("k4", "Layout", '=IF(Layout_Fails=0,"Layout   all 15 checks pass","Layout   "&Layout_Fails&" of 15 checks fail, see Piping")')]
    ER = {}
    for i, (k, t, f_) in enumerate(eq):
        fl.put(r1 + 1 + i, 2, t, "label")
        fl.put(r1 + 1 + i, 3, f_, "calc")
        ER[k] = r1 + 1 + i
        ws.row_dimensions[r1 + 1 + i].height = 26 if k == "e1" else 15
    # text boxes over the picture: sheet mm on HR-PFD-01, width, alignment
    pos = [(83, 522), (178, 505), (208, 552), (139, 474), (304, 522), (458, 512), (482, 535), (614.5, 535), (552, 400), (546, 250), (589, 250), (660, 320), (470, 282), (460, 336)]
    at = {1: (71, 546, "ctr"), 2: (171, 529, "ctr"), 3: (196, 547, "ctr"), 4: (146, 479, "l"), 5: (311, 527, "l"), 6: (465, 517, "l"), 7: (466, 553, "ctr"), 8: (603, 524, "ctr"), 9: (559, 405, "l"), 10: (534, 271, "ctr"), 11: (571, 238, "ctr"), 12: (621, 326, "r"), 13: (484, 276, "ctr"), 14: (448, 357, "ctr")}
    TBX = []
    px = lambda x, y: (x0 + (x - BOX[0]) * PXMM, y0 + (BOX[3] - y) * PXMM)
    for i in range(14):
        x, y, al = at[i + 1]
        X, Y = px(x, y)
        TBX.append(dict(sheet="Flow", ref=f"'Flow'!${CL(3 + i)}${R['tx']}", cell=f"{CL(3 + i)}{R['tx']}", x=X, y=Y, w=62, h=30, al=al, sz=900, b=1, col="1F3864"))
    for k, x, y, w, al, sz, b in (("e3", 151, 499.5, 90, "l", 900, 1), ("e1", 498, 292.3, 64, "l", 900, 1), ("wh", 541, 575, 150, "l", 900, 1), ("pu", 596, 199.5, 170, "l", 900, 1), ("tv", 489, 364, 104, "r", 800, 0), ("tk", 596, 429, 64, "ctr", 900, 1), ("oil", 606, 409, 100, "l", 800, 0)):
        X, Y = px(x, y)
        TBX.append(dict(sheet="Flow", ref=f"'Flow'!$C${ER[k]}", cell=f"C{ER[k]}", x=X, y=Y, w=w, h=30 if k == "e1" else 17, al=al, sz=sz, b=b, col="1F3864"))
    for j, (k, sz, b) in enumerate((("k0", 1400, 1), ("k1", 1000, 0), ("k2", 1000, 0), ("k3", 1000, 0), ("k4", 1000, 0))):
        X, Y = px(30, 330 - 13 * j)
        TBX.append(dict(sheet="Flow", ref=f"'Flow'!$C${ER[k]}", cell=f"C{ER[k]}", x=X, y=Y, w=520, h=24, al="l", sz=sz, b=b, col="1F3864"))
    d["AMAP"]["textboxes"] = TBX
    ws.freeze_panes = "A6"
    fl.print_setup(f"A1:P{R['tx'] + 1}")
    ws.page_setup.fitToHeight = 1


# ====================================================================================== Drawings
SHEETS = [("HR-PFD-01", "Process flow diagram", "NTS", "all"), ("HR-PID-01", "Hot-oil system, P&ID", "NTS", "all"), ("HR-PID-02", "Inlet gas preheater tie-in, P&ID", "NTS", "e3"), ("HR-PLT-01", "Plot plan", "1:125", "all"), ("HR-GA-01", "WHRU, ducts and stacks", "1:100", "coil"),
          ("HR-GA-02", "Reboiler, pumps and expansion tank", "1:50", "e1"), ("HR-GA-03", "Inlet gas preheater", "1:50", "e3"), ("HR-ISO-01", "Isometric views", "NTS", "all"), ("HR-LST-01", "Equipment, line and valve lists", "-", "all"), ("HR-E01-GA", "E-01 amine reboiler", "1:15", "e1"),
          ("HR-E03-GA", "E-03 inlet gas preheater", "1:20", "e3"), ("HR-WHRU-GA", "WHRU exhaust coil", "1:15", "coil"), ("HR-TK01-GA", "TK-01 expansion tank", "1:15", "tank")]
VIEWS = [("3D-system", "3D model, whole system"), ("3D-reboiler", "3D model, reboiler, pumps and tank"), ("3D-whru", "3D model, exhaust coil, ducts and stacks"), ("3D-preheater", "3D model, inlet gas preheater")]


def drawings(d):
    from PIL import Image as PImage
    g = ns(d)
    dw = g.S["Drawings"]
    ws = dw.ws
    for c, w in dict(B=16, C=40, D=9, E=17, F=78, G=30, H=12).items():
        ws.column_dimensions[c].width = w
    LAST = 8
    dw.title("CAD drawings", "The drawing set made for the kick-off case, from the same model. The status column compares each sheet with the live case.", LAST, units="A1 sheets")
    ws.row_dimensions[5].height = 28
    P, dr, HO = d["PIPING"], LAY["drawn"], g.HO
    pi = lambda k: f"'Piping'!{P[k]}"
    ho = lambda k: f"'HotOil'!{HO[k]}"
    # what differs, by item
    dw.section(6, "What the sheets were drawn for, against the live case", 2, LAST)
    _heads(dw, 7, 2, [("Item", "left"), ("Drawn", "left"), ("", "left"), ("Same", "center"), ("Live case", "left")])
    items = [("e1", "E-01", f"{dr['e01']['shells']} shells of {dr['e01']['sid']:.0f} in., {dr['e01']['nt']} tubes", d["MATCH1"], f'IF({pi("E1pos")}=0,"not used",{pi("E1np")}*{pi("E1ns")}&IF({pi("E1np")}*{pi("E1ns")}=1," shell of "," shells of ")&TEXT({pi("E1sid")},"0.##")&" in., "&{pi("E1nt")}&" tubes")'),
             ("e3", "E-03", f"{dr['e03']['shells']} shell of {dr['e03']['sid']:.0f} in., {dr['e03']['nt']} tubes", d["MATCH3"], f'IF({pi("E3pos")}=0,"not used",{pi("E3np")}*{pi("E3ns")}&IF({pi("E3np")}*{pi("E3ns")}=1," shell of "," shells of ")&TEXT({pi("E3sid")},"0.##")&" in., "&{pi("E3nt")}&" tubes")'),
             ("coil", "WHRU", f"{dr['coil']['nT']} tubes a row, {dr['coil']['rows']} rows, {dr['coil']['L']:,} mm", d["MATCHC"], f'{ho("c_nt")}&" tubes a row, "&{ho("c_rows")}&" rows, "&TEXT({ho("c_lt")}*1000,"#,##0")&" mm"'),
             ("tank", "TK-01", f"{LAY['tank']['ID']:,.0f} mm ID × {LAY['tank']['TT']:,.0f} mm, 6.2 m³", f"{pi('ol_need')}<=6.18", f'"needs "&TEXT({pi("ol_need")},"0.0")&" m³"'),
             ("oil", "Hot oil", f"{dr['m3h']:.0f} m³/h", f"ABS({ho('m3h')}/{dr['m3h']}-1)<=0.02", f'TEXT({ho("m3h")},"#,##0")&" m³/h"')]
    SR = {}
    for i, (k, t, dt, cond, live) in enumerate(items):
        rr = 8 + i
        dw.put(rr, 2, t, "label", bold=True)
        dw.put(rr, 3, dt, "input")
        dw.put(rr, 5, f"=IF({cond},1,0)", "calc", "flag", align="center")
        dw.put(rr, 6, f"={live}", "calc")
        SR[k] = f"$E${rr}"
        for cc in range(2, LAST + 1):
            ws.cell(row=rr, column=cc).border = Border(bottom=hair)
    dw.check_format("E8:E12")
    allok = "$E$8*$E$9*$E$10*$E$11*$E$12"
    R0 = 15
    dw.section(R0 - 1, "Drawing register", 2, LAST)
    _heads(dw, R0, 2, [("Drawing", "left"), ("Title", "left"), ("Scale", "right"), ("Live case", "center"), ("How to use it", "left"), ("File in the CAD package", "left"), ("Go to", "left")])
    n = len(SHEETS) + len(VIEWS)
    G0 = R0 + n + 3                                                                 # first picture
    IMG_W = 1330
    reg = [(a, b, c, k, f"2D DWG/{a}.dwg", a + ".png") for a, b, c, k in SHEETS] + [(a, b, "-", "all", "3D/HR-S2 System Model 3D.dwg", a + ".jpg") for a, b in VIEWS]
    use = {"HR-PFD-01": "Live version with the numbers of any case: Flow", "HR-LST-01": "Live version: Piping", "HR-E01-GA": "Live version: GA_Live, Amine reboiler", "HR-E03-GA": "Live version: GA_Live, Inlet gas preheater", "HR-WHRU-GA": "Live version: GA_Live, below the exchanger", "HR-TK01-GA": "Tank sizing: Piping"}
    rr = G0
    first = []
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
        dw.put(q, 6, use.get(no, "View and print" if no.startswith("HR") else "Shaded view of the 3D model"), "note")
        dw.put(q, 7, fn, "note")
        c = dw.put(q, 8, f'=HYPERLINK("#Drawings!A{rr}","Show")', "label")
        c.font = font("1F3864", False, 9, underline="single")
        for cc in range(2, LAST + 1):
            ws.cell(row=q, column=cc).border = Border(bottom=hair)
        rr += nr + 2
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Font
    ws.conditional_formatting.add(f"E{R0 + 1}:E{R0 + n}", FormulaRule(formula=[f'$E{R0 + 1}="As drawn"'], font=Font(name="Arial", color="006100", bold=True), fill=fill("C6EFCE")))
    ws.conditional_formatting.add(f"E{R0 + 1}:E{R0 + n}", FormulaRule(formula=[f'$E{R0 + 1}<>"As drawn"'], font=Font(name="Arial", color="7F6000", bold=True), fill=fill("FFF2CC")))
    from openpyxl.drawing.image import Image
    from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
    from openpyxl.drawing.xdr import XDRPositiveSize2D
    for r_, img, ih in first:
        im = Image(str(HERE / "assets" / img))
        im.anchor = OneCellAnchor(_from=AnchorMarker(col=1, colOff=0, row=r_, rowOff=38100), ext=XDRPositiveSize2D(int(IMG_W * 9525), int(ih * 9525)))
        ws.add_image(im)
    g.name("Dwg_First", "Drawings", G0, 2)
    g.name("Dwg_Register", "Drawings", R0 + 1, 2)
    d["DWG_ROWS"] = [r_ for r_, *_ in first]
    d["AMAP"]["drawings"] = d["DWG_ROWS"]
    ws.freeze_panes = "A6"
    gd = g.S["GA_Data"]
    for c, w in ((31, 16), (32, 8)):
        gd.ws.column_dimensions[CL(c)].width = w
    gd.section(6, "Sheets on Drawings", 31, 32)
    gd.heads(7, 31, ["Sheet", "Row"])
    for i, (r_, *_a) in enumerate(first):
        gd.put(8 + i, 31, reg[i][0], "label")
        gd.put(8 + i, 32, r_, "note", "int")
    g.name("Dwg_Rows", "GA_Data", 8, 32)
    dw.print_setup(f"A1:H{R0 + n + 1}")
    ws.sheet_view.zoomScale = 85
    d["DWG_LAST"] = rr


# ====================================================================================== Sweep
SWEEP_N = 15


def sweep(d):
    """Any driver over a range, one full redesign per point. The macro writes the table; the charts read it."""
    from openpyxl.chart import Reference, ScatterChart, Series
    g = ns(d)
    name, K = g.name, g.K
    sw = g.S["Sweep"]
    ws = sw.ws
    for c, w in dict(B=26, C=13).items():
        ws.column_dimensions[c].width = w
    for c in range(4, 20):
        ws.column_dimensions[CL(c)].width = 11.5
    LAST = 19
    sw.title("Sweep any driver", "Pick a driver and a range, press Run sweep: the whole plant is redesigned at every point and the live case is put back.", LAST, units="As listed")
    ws.row_dimensions[5].height = 28
    sw.section(6, "Set-up", 2, LAST)
    drv = [(k_, lab, u) for k_, lab, u, *_ in g.DRV + g.PLANT]
    labs = [f"{lab}, {u}" if u not in ("x", "1/0") else lab for _, lab, u in drv]
    pre = json.load(open(HERE / "prefill.json")).get("sweep") if (HERE / "prefill.json").exists() else None
    pre = pre or {}
    pick = pre.get("driver", "Plant size, MMscf/d")
    for i, (t, v, nm, fmt, n) in enumerate((("Driver", pick, "Swp_Driver", None, "Any row of the scenario table on Toggles"), ("From", pre.get("lo", 40), "Swp_From", "#,##0.00", "Shares as decimals: 50 % is 0.5"), ("To", pre.get("hi", 250), "Swp_To", "#,##0.00", ""), ("Points", pre.get("n", SWEEP_N), "Swp_N", "0", "3 to 15"))):
        r = 7 + i
        sw.put(r, 2, t, "label", bold=i == 0)
        sw.put(r, 3, v, "input", fmt, align="left" if i == 0 else None)
        if i == 0:
            ws.merge_cells("C7:F7")
        if n:
            sw.put(r, 8 if i == 0 else 5, n, "note")
        name(nm, "Sweep", r, 3)
    sw.put(11, 2, "Used by the macro", "note")
    sw.put(11, 3, 0, "input", "0")
    sw.put(11, 4, None, "input", "General")
    name("Swp_On", "Sweep", 11, 3)
    name("Swp_Value", "Sweep", 11, 4)
    # list of the drivers for the dropdown
    D0 = 52
    for i, t in enumerate(labs):
        sw.put(D0 + 1 + i, 2, t, "note")
    sw.section(D0, "Drivers", 2, 6)
    sw.dv_list(["C7"], f"=$B${D0 + 1}:$B${D0 + len(labs)}", "Pick the driver to vary")
    name("Swp_List", "Sweep", D0 + 1, 2)
    # table
    T0 = 14
    sw.section(T0 - 1, "Results", 2, LAST)
    cols = [("Value of the driver", None, "#,##0.00_)"), ("Fired heat today, MW", "Out_FH_A", "n2"), ("Fired heat with S2, MW", "Out_FH_S2", "n2"), ("Heat from exhaust, MW", "Out_Q_Oil", "n2"), ("S2 capital, $M", "Out_Capex_S2", "n2"), ("S2 NPV, $M", "Out_NPV_S2", "n2"), ("S2 IRR", "Out_IRR_S2", "pct"), ("S2 payback, yr", "Out_PB_S2", "n1"),
            ("Pick", "Recommended", None), ("Reboiler shells", "Out_E1n", "int"), ("Reboiler shell, in.", "Out_E1sid", "n2"), ("Coil tubes", "Out_Coil", "n0"), ("Oil, m³/h", "Out_Oil", "n0"), ("Loop loss, kPa", "Out_LoopDp", "n0"), ("Oil held, m³", "Out_OilVol", "n1"), ("Layout checks failing", "Layout_Fails", "int"), ("Model checks failing", "Checks_Failing", "int")]
    sw.heads(T0, 2, [c[0] for c in cols], height=36)
    rows = pre.get("rows") or []
    for i in range(SWEEP_N):
        r = T0 + 1 + i
        for j, (_, _, fm) in enumerate(cols):
            v = rows[i][j] if i < len(rows) else None
            sw.put(r, 2 + j, v, "input", fm, align="right" if j == 8 else None)
        for cc in range(2, 2 + len(cols)):
            ws.cell(row=r, column=cc).border = Border(bottom=hair)
    name("Swp_Out", "Sweep", T0 + 1, 2)
    T1 = T0 + SWEEP_N
    sw.put(T1 + 1, 2, f'=IF(COUNT(G{T0 + 1}:G{T1})=0,"Press Run sweep.","Highest S2 NPV: $"&TEXT(MAX(G{T0 + 1}:G{T1}),"0.00")&" M at "&TEXT(INDEX(B{T0 + 1}:B{T1},MATCH(MAX(G{T0 + 1}:G{T1}),G{T0 + 1}:G{T1},0)),"#,##0.##")&". Rows where layout checks fail need other pipe or valve sizes: set Pipe and valve sizes to Sized for live case on Toggles.")', "calc", bold=True)
    sw.put(T1 + 2, 2, f'="Last run: "&IF(COUNT(G{T0 + 1}:G{T1})=0,"none",$C$%d)' % (T1 + 3), "note")
    sw.put(T1 + 3, 2, "Driver and time of the last run", "note")
    sw.put(T1 + 3, 3, pre.get("stamp"), "input")
    name("Swp_Stamp", "Sweep", T1 + 3, 3)
    # outputs the sweep reads, one named cell each
    P, HO = d["PIPING"], g.HO
    pi, ho, RU = (lambda k: f"'Piping'!{P[k]}"), (lambda k: f"'HotOil'!{HO[k]}"), g.RU
    outs = [("Out_FH_A", "Fired heat today, MW", f"='Roll-Up'!D{RU['qh']}", "n2"), ("Out_FH_S2", "Fired heat with S2, MW", f"='Roll-Up'!G{RU['qh']}", "n2"), ("Out_Q_Oil", "Heat from exhaust, MW", f"={ho('q')}/1000", "n2"), ("Out_E1n", "Reboiler shells", f"={pi('E1np')}*{pi('E1ns')}", "int"), ("Out_E1sid", "Reboiler shell, in.", f"={pi('E1sid')}", "n2"),
            ("Out_Coil", "Coil tubes", f"=IF({ho('q')}>0,{ho('c_nt')}*{ho('c_rows')},0)", "n0"), ("Out_Oil", "Oil, m³/h", f"={ho('m3h')}", "n0"), ("Out_LoopDp", "Loop loss, kPa", f"={pi('dp')}", "n0"), ("Out_OilVol", "Oil held, m³", f"={pi('ol_tot')}", "n1")]
    sw.section(D0, "Live values the sweep reads", 8, 12)
    for i, (nm, t, f_, fm) in enumerate(outs):
        sw.put(D0 + 1 + i, 8, t, "label")
        sw.put(D0 + 1 + i, 12, f_, "link" if "*" not in f_ and "/1000" not in f_ and "IF(" not in f_ else "calc", fm)
        name(nm, "Sweep", D0 + 1 + i, 12)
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
        for q, col in zip(ch.series, ["1F3864", "8497B0", "A6A6A6"]):
            q.marker.graphicalProperties = g.GraphicalProperties(solidFill=col, ln=g.LineProperties(solidFill=col))
        if len(ys) == 1:
            ch.legend = None
        ch.y_axis.numFmt = fmt
        ch.x_axis.numFmt = "#,##0.##"
        ch.x_axis.tickLblPos = "low"
        ws.add_chart(ch, anchor)
    r0 = T1 + 5
    for r in range(r0, D0):
        ws.row_dimensions[r].height = 15
    sw.section(r0, "Charts", 2, LAST)
    chart("S2 net present value, $M", [(7, "NPV")], "0.0", f"B{r0 + 1}", 12.2)
    chart("Fired heat, MW", [(3, "Today"), (4, "With S2")], "0", f"G{r0 + 1}", 13.4)
    chart("Hot-oil flow, m³/h, and loop loss, kPa", [(14, "Oil, m³/h"), (15, "Loop loss, kPa")], "#,##0", f"N{r0 + 1}", 11.6)
    ws.freeze_panes = "A6"
    sw.print_setup(f"A1:S{D0 - 1}")
    ws.page_setup.fitToHeight = 1


# ====================================================================================== Dashboard band
def dashboard(d):
    from openpyxl.chart import BarChart, Reference
    g = ns(d)
    ws = g.S["Dashboard"].ws
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.drawing.line import LineProperties
    px = 8400 / 854
    c = _chart(d, "E", 854, 250, (-1200, 7200), (-125 * px, 125 * px), skip=("DIMENSIONS", "METAL"))
    c.graphical_properties = GraphicalProperties(noFill=True, ln=LineProperties(noFill=True))
    ws.add_chart(c, "B88")
    t = g.S["Dashboard"].put(87, 2, '="Drawn to scale: "&GA_Status', "calc", bold=True)
    t.font = font(NAVY, True, 9)
    pr = d["PIPING"]["rows"]["press"]
    pw = g.S["Piping"].ws
    b = BarChart()
    b.type = "col"
    b.gapWidth = 60
    b.add_data(Reference(pw, min_col=3, min_row=pr[0], max_row=pr[1]), titles_from_data=False)
    b.set_categories(Reference(pw, min_col=2, min_row=pr[0], max_row=pr[1]))
    g.style_chart(b, "Pressure round the hot-oil loop, kPag")
    g.labels(b, "0", pos="outEnd")
    b.legend = None
    b.y_axis.delete = True
    g.color_series(b, ["8497B0"])
    ws.add_chart(b, "N87")
    # where the pump pressure goes, beside the checks on Piping
    r0 = d["PIPING"]["rows"]["dp"]
    c = BarChart()
    c.type = "bar"
    c.gapWidth = 50
    c.add_data(Reference(pw, min_col=3, min_row=r0, max_row=r0 + 5), titles_from_data=False)
    c.set_categories(Reference(pw, min_col=2, min_row=r0, max_row=r0 + 5))
    g.style_chart(c, "Loop pressure drop by item, kPa", w=17.5, h=7.4)
    g.labels(c, "0", pos="outEnd")
    c.legend = None
    c.y_axis.delete = True
    c.x_axis.scaling.orientation = "maxMin"
    g.color_series(c, ["8497B0"])
    pw.add_chart(c, "O12")
