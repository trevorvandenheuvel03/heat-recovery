"""Sizing calculations for the S2 system, using lengths and fittings measured from the 3D layout.

Methods: Darcy-Weisbach with the Swamee-Jain friction factor and Crane TP-410 fitting coefficients; ASME B31.3 wall
thickness; guided-cantilever flexibility check; expansion tank from the oil inventory.
"""
import json
import math
import os

from solids import PIPE

HERE = os.path.dirname(os.path.abspath(__file__))
G = 9.80665
EPS = 0.0457e-3                                                                    # commercial steel, m
FT = {4: 0.017, 6: 0.015, 8: 0.014, 10: 0.014, 12: 0.013, 14: 0.013}                 # Crane complete-turbulence friction factor
KN = {"elbow": 14, "gate": 8, "check": 100, "globe": 340, "run": 20, "branch": 60}    # K = n x fT
OIL = dict(rho=900.0, mu=1.6e-3, cp=2.3, beta=8.0e-4, rho_cold=990.0)
FLUID = {}


def bore(nps, sch):
    od, std, x80 = PIPE[nps]
    return (od - 2 * (x80 if sch == "80" else std)) / 1000


def friction(re, d):
    if re < 2300:
        return 64 / max(re, 1)
    return 0.25 / math.log10(EPS / (3.7 * d) + 5.74 / re ** 0.9) ** 2


def segment(nps, sch, m, rho, mu, length, fit, k_other=0.0):
    d = bore(nps, sch)
    v = m / rho / (math.pi / 4 * d * d)
    re = rho * v * d / mu
    f = friction(re, d)
    k = sum(KN[a] * FT[nps] * n for a, n in fit.items() if a in KN) + k_other
    q = rho * v * v / 2000
    return dict(d=d, v=v, re=re, f=f, k=k, dpPipe=f * length / d * q, dpFit=k * q, dp=(f * length / d + k) * q, rhov2=rho * v * v)


def reducer_k(n1, n2, sch="STD"):
    """Loss on the smaller bore, and the same for an expander (Crane TP-410, 30 degree included angle or less taken as 0.5 of sudden)."""
    a, b = sorted((bore(n1, sch), bore(n2, sch)))
    beta2 = (a / b) ** 2
    return 0.5 * 0.5 * (1 - beta2), 0.5 * (1 - beta2) ** 2


def run(pl, B):
    L = pl.lines
    mo, Wh, M1, M3 = B["loop"]["mOil"], B["mech"]["WHRU"], B["mech"]["E-01"], B["mech"]["E-03"]
    out = {}
    ln = lambda no: L[no].length / 1000
    # ---------------------------------------------------------------- hot-oil circuit, pump B running (the longer path)
    red_s, red_e = reducer_k(8, 12)                                     # on the NPS 8 bore
    rows = [
        ("HO-106", "Pump discharge to WHRU", 12, 1.0, ln("HO-106"), dict(check=1, gate=2, elbow=6, run=1), 0),
        ("P-01 nozzle", "8 x 12 expander at the pump discharge", 8, 1.0, 0.0, {}, red_e),
        ("HO-101", "WHRU to E-01 header", 12, 1.0, ln("HO-101"), dict(gate=1, elbow=4, branch=1), 0),
        ("TV-102 body ends", "12 x 8 reducers at TV-102", 8, 1.0, 0.0, {}, red_s + red_e),
        ("HO-102", "Header and drop to one shell", 10, 0.5, ln("HO-102") / 2, dict(gate=1, elbow=1), 0),
        ("HO-103", "One shell to the return header", 10, 0.5, ln("HO-103") / 2, dict(gate=1, elbow=1, branch=1), 0),
        ("HO-104", "Return header to pump suction", 12, 1.0, ln("HO-104"), dict(run=2, branch=1), 0),
        ("HO-105", "Suction to the running pump", 12, 1.0, ln("HO-105B"), dict(gate=1, elbow=1), reducer_k(10, 12)[0] / (bore(10, "STD") / bore(12, "STD")) ** 4),
    ]
    piping, tot = [], 0
    for no, what, nps, frac, ln_, fit, ko in rows:
        s = segment(nps, "STD", mo * frac, OIL["rho"], OIL["mu"], ln_, fit, ko)
        piping.append(dict(line=no, what=what, nps=nps, sch="STD", frac=frac, L=ln_, fit=fit, kOther=ko, **s))
        tot += s["dp"]
    kv = 630.0                                                          # TV-102, NPS 8 three-way globe
    q = B["loop"]["m3h"]
    dp_tv = (q / kv) ** 2 * (OIL["rho"] / 1000) * 100
    # FE-101 orifice sized for 25 kPa, permanent loss from ISO 5167
    d1, dpo = bore(12, "STD"), 25.0
    beta = 0.55
    for _ in range(60):
        area = q / 3600 / (0.61 / math.sqrt(1 - beta ** 4) * math.sqrt(2 * dpo * 1000 / OIL["rho"]))
        beta = math.sqrt(4 * area / math.pi) / d1
    dp_fe = dpo * (1 - beta ** 1.9)
    items = [("WHRU coil, tube side", Wh["dp"]), ("E-01, tube side", M1["design"]["rate"]["t"]["dp"]), ("TV-102 three-way valve, Kv 630", dp_tv), ("FE-101 orifice, permanent loss", dp_fe), ("Suction strainer, part blocked", 10.0), ("Piping and fittings", tot)]
    loop = sum(v for _, v in items)
    out["loop"] = dict(rows=piping, items=items, total=loop, rated=B["ops"]["loopDp"], margin=B["ops"]["loopDp"] / loop - 1, kv=kv, beta=beta, dpFe=dpo, m3h=q, m=mo)
    br = M1["design"]["rate"]["t"]["dp"] + piping[4]["dp"] + piping[5]["dp"]
    out["valve"] = dict(dp=dp_tv, branch=br, authority=dp_tv / (dp_tv + br), kv=kv)
    # ---------------------------------------------------------------- pump
    head = B["ops"]["loopDp"] * 1000 / OIL["rho"] / G
    shaft = q / 3600 * B["ops"]["loopDp"] / B["ops"]["pumpEff"]
    zliq, zp = pl.info["tank"]["z"], 754.0
    suc = piping[-1]["dp"] + 10.0 + segment(12, "STD", mo, OIL["rho"], OIL["mu"], 1.0, dict(run=1))["dp"]
    patm, pn2, pv = 92.0, 100.0, 2.0                                    # kPa: site about 750 m, nitrogen blanket (gauge), oil vapour pressure at 140 C (allowance)
    npsha = (patm + pn2 - pv - suc) * 1000 / OIL["rho"] / G + (zliq - zp) / 1000
    out["pump"] = dict(q=q, head=head, dp=B["ops"]["loopDp"], shaft=shaft, motor=55, eff=B["ops"]["pumpEff"], npsha=npsha, suction=suc, patm=patm, pn2=pn2, pv=pv, zliq=zliq / 1000, zp=zp / 1000)
    # ---------------------------------------------------------------- oil inventory and expansion tank
    vol = {}
    for no, l in L.items():
        if no.startswith("HO-"):
            vol[no] = l.volume()
    vP = sum(vol.values())
    vC = Wh["oilM3"] + 2 * math.pi / 4 * (Wh["hdr"]["id"] / 1000) ** 2 * (Wh["W"] + 120) / 1000
    ti = (M1["tubeOd"] - 2 * M1["tubeWall"]) / 1000
    vE1 = 2 * (M1["tubes"] * math.pi / 4 * ti ** 2 * M1["L"] / 1000 + math.pi / 4 * (M1["ID"] / 1000) ** 2 * (M1["chL"] / 1000 + 0.22 * M1["ID"] / 1000) + math.pi / 4 * (M1["otl"] / 1000) ** 2 * 0.17)
    v = vP + vC + vE1
    tc, th = -40.0, 165.0
    dv = v * OIL["beta"] * (th - tc)
    need = dv / 0.5                                                     # cold level at 25 %, hot level at 75 %
    T = pl.info["tank"]
    vt = math.pi / 4 * (T["ID"] / 1000) ** 2 * T["TT"] / 1000 + 2 * 0.1309 * (T["ID"] / 1000) ** 3 * 1.0
    pd = 0.35
    tcalc = pd * T["ID"] / 2 / (138 * 0.85 - 0.6 * pd)
    out["tank"] = dict(vPipe=vP, vCoil=vC, vE01=vE1, loop=v, tCold=tc, tHot=th, beta=OIL["beta"], dV=dv, need=need, vol=vt, ID=T["ID"], TT=T["TT"], t=T["t"], tCalc=tcalc, pd=350, lines=vol)
    # ---------------------------------------------------------------- metal that follows the oil temperature
    pipe_kg = sum(math.pi * (l.od - l.wall) * l.wall * l.length * 7850e-9 for no, l in L.items() if no.startswith("HO-"))
    e1 = M1["kg"]
    metal = pipe_kg + Wh["kg"] + 2 * (e1["tubes"] + e1["channel"] + e1["sheets"])
    out["thermal"] = dict(pipeKg=pipe_kg, coilKg=Wh["kg"], e01Kg=2 * (e1["tubes"] + e1["channel"] + e1["sheets"]), metal=metal, factor=1 + metal * 0.50 / (v * OIL["rho"] * OIL["cp"]), oilKg=v * OIL["rho"])
    # ---------------------------------------------------------------- line list, all services
    mg = M3["cold"]["m"]
    rg_lo = (B["pressure"]["C5"] + 101.3) * 18 / (0.9 * 8.314 * (17.5 + 273.15))
    rg_hi = (B["pressure"]["H1"] + 101.3) * 18 / (0.9 * 8.314 * (117.5 + 273.15))
    ma = 2 * M1["cold"]["m"]
    byp = B["range"]["bypass"]["E-03"] + B["ops"]["bypassMargin"]
    steam = 0.2 * ma
    rv = 1 / (0.2 / 1.13 + 0.8 / 1000)                                  # homogeneous density at 20 % vapour, about 205 kPa(a)
    S = {
        "HO-101": (mo, 900, 1.6e-3, 165, 195, 1000), "HO-102": (mo / 2, 900, 1.6e-3, 165, 195, 1000), "HO-103": (mo / 2, 900, 1.6e-3, 140, 195, 1000), "HO-104": (mo, 900, 1.6e-3, 140, 195, 1000),
        "HO-105A": (mo, 900, 1.6e-3, 140, 195, 1000), "HO-105B": (mo, 900, 1.6e-3, 140, 195, 1000), "HO-106": (mo, 900, 1.6e-3, 140, 195, 1000), "HO-107": (mo, 900, 1.6e-3, 140, 195, 1000),
        "HO-108": (mo * 0.65, 900, 1.6e-3, 165, 195, 1000), "HO-109": (0.0, 900, 1.6e-3, 60, 195, 1000),
        "AM-101": (ma, 1000, 1.4e-3, 121, 150, M1["pS"]), "AM-102": (ma / 2, 1000, 1.4e-3, 121, 150, M1["pS"]),
        "AM-103": (ma / 2, rv, 1.3e-5, 121, 150, M1["pS"]), "AM-104": (ma / 2, rv, 1.3e-5, 121, 150, M1["pS"]),
        "NG-101": (mg, rg_lo, 1.5e-5, 5, 60, M3["pS"]), "NG-102": (mg, rg_lo, 1.5e-5, 30, 60, M3["pS"]), "NG-103": (mg, rg_hi, 1.5e-5, 130, 160, M3["pT"]), "NG-104": (mg, rg_hi, 1.5e-5, 105, 160, M3["pT"]),
        "NG-105": (mg * byp, rg_hi, 1.5e-5, 130, 160, M3["pT"]),
    }
    CA = 3.0
    LEGS = {"HO-102": 2, "HO-103": 2, "AM-102": 2}                       # one leg to each E-01 shell
    lst = []
    for no, l in L.items():
        k = no[:6]
        if no[-1] in "ab" and no[:2] == "AM":
            m, rho, mu, t, td, pd_ = S[k]
            m = m / 2
        else:
            m, rho, mu, t, td, pd_ = S.get(no) or S[k]
        fit = {a: n for a, n in l.fit.items() if a in KN}
        legs = LEGS.get(no, 1)
        s = segment(l.nps, l.sch, m, rho, mu, l.length / 1000 / legs, {a: n / legs for a, n in fit.items()})
        P = pd_ / 1000
        od, w = l.od, l.wall
        treq = P * od / (2 * (138 * 1.0 * 1.0 + 0.4 * P))                # A106 Gr. B, 138 MPa to 200 C
        hot = (l.insul or None) and 2 * math.pi * 0.045 * (t + 20) / math.log((od / 2 + l.insul) / (od / 2))
        lst.append(dict(no=no, service=l.service, nps=l.nps, sch=l.sch, cls=l.cls, frm=l.frm, to=l.to, L=l.length / 1000, m=m, rho=rho, v=s["v"], re=s["re"], f=s["f"], k=s["k"], dp=s["dp"], rhov2=s["rhov2"], T=t, Td=td, Pd=pd_, tReq=treq, tMin=(treq + CA) / 0.875, wall=w, insul=l.insul, qLoss=(hot or 0) * l.length / 1e6, fit=dict(l.fit), legs=legs))
    out["lines"] = lst
    out["heatLoss"] = sum(r["qLoss"] for r in lst if r["no"].startswith("HO-"))
    # ---------------------------------------------------------------- flexibility, guided cantilever from the line anchor
    E, al, SA = 195e3, 12.0e-6, 1.5 * 138.0                              # MPa, 1/K, MPa (cycles below 7,000)
    p = pl.info["pipe"]
    ya, dT = pl.info["anchor"], 195 - (-40)
    dTn = 165 - (-40)
    flex = []
    od12 = PIPE[12][0]
    for no, y1, legs in (("HO-101", p["yS"], [("riser", p["elRack"] - p["elSup"]), ("east-west leg", abs(p["xT"] - p["xs"]))]), ("HO-106", p["yRet"], [("riser", p["elRack"] - p["elDis"]), ("east-west leg", abs(p["xPump"] - p["xr"]))])):
        run_ = abs(ya - y1)
        d = al * dTn * run_
        needL = math.sqrt(3 * E * od12 * d / SA)
        have = sum(a for _, a in legs)
        flex.append(dict(line=no, run=run_ / 1000, growth=d, need=needL / 1000, have=have / 1000, legs=legs, ok=have >= needL))
    dN = al * dTn * abs(p["yN"] - ya)
    flex.append(dict(line="Both, north of the anchor", run=abs(p["yN"] - ya) / 1000, growth=dN, need=math.sqrt(3 * E * od12 * dN / SA) / 1000, have=(p["elRack"] - 4500) / 1000, legs=[("riser", p["elRack"] - 4500)], ok=(p["elRack"] - 4500) / 1000 >= math.sqrt(3 * E * od12 * dN / SA) / 1000))
    out["flex"] = dict(rows=flex, dT=dTn, SA=SA, E=E, alpha=al, anchorY=ya)
    # ---------------------------------------------------------------- pipe span between supports
    w12 = math.pi / 4 * ((0.3238 ** 2 - 0.30474 ** 2) * 7850 + 0.30474 ** 2 * 900 + ((0.3238 + 0.15) ** 2 - 0.3238 ** 2) * 130)
    I = math.pi / 64 * (0.3238 ** 4 - 0.30474 ** 4)
    spans = pl.info["spans"]
    big = max(spans)
    out["span"] = dict(kgm=w12, longest=big / 1000, stress=w12 * G * (big / 1000) ** 2 / 10 / (I / 0.1619) / 1e6, sag=w12 * G * (big / 1000) ** 4 / (185 * 200e9 * I) * 1000, guide=7.0)
    # ---------------------------------------------------------------- reboiler circulation
    zl, rgz = 3.7, 4.7                                                  # sump level and return nozzle, m
    a1, a2 = segment(6, "STD", ma, 1000, 1.4e-3, ln("AM-101"), dict(elbow=3, branch=1), 0.5), segment(4, "STD", ma / 2, 1000, 1.4e-3, ln("AM-102") / 2, dict(elbow=1), 1.0)
    a3 = segment(8, "STD", ma / 4, rv, 1.3e-5, ln("AM-104a"), dict(branch=1), 0.5)
    a4 = segment(12, "STD", ma / 2, rv, 1.3e-5, ln("AM-104"), dict(elbow=2, run=1), 1.0)
    ax = pl.info["e01z"] / 1000
    hs = M1["ID"] / 2000                                                # half the shell bore, m
    drive = 1000 * G * (zl - (ax - hs)) / 1000 - 0.30 * 1000 * G * 2 * hs / 1000 - rv * G * (rgz - ax - hs) / 1000
    out["thermosyphon"] = dict(drive=drive, loss=a1["dp"] + a2["dp"] + a3["dp"] + a4["dp"] + 2.0, m=ma, level=zl)
    # ---------------------------------------------------------------- exhaust ducts and stacks
    W, mg_ = pl.info["whru"], B["derived"]["exhaustKgS"]
    rho = lambda t: 101300 * 0.95 / (287 * (t + 273.15))
    t1, t2 = B["loop"]["exhaustIn"], B["loop"]["exhaustOut"]
    def duct(m, area, dh, t, length, k):
        v = m / rho(t) / area
        q = rho(t) * v * v / 2
        return v, q * (0.016 * length / dh + k)
    bw, dw = W["bw"] / 1000, W["dw"] / 1000
    rows, geom = [], []
    leg1 = (4.5 - 3) + (29 - 16) + abs(W["xt"] - 1600 + 43000) / 1000
    leg2 = (4.5 - 3) + (21.5 - 16) + abs(W["xt"] + 25000) / 1000 + (29 - 21.5)
    for nm, a, dh, t, m, l, k in (("EX-101, inlet turbine branch", bw * bw, bw, t1, mg_ / 2, leg1, 2 * 0.25 + 0.2 + 0.3), ("EX-102, sales turbine branch", bw * bw, bw, t1, mg_ / 2, leg2, 3 * 0.25 + 0.2 + 0.9), ("EX-103, common duct and diverter", dw * dw, dw, t1, mg_, 6.0, 0.5),
                                 ("Coil inlet transition", dw * dw, dw, t1, mg_, 0, 0.3), ("Outlet transition and stack base", 1.75 * 2.2, 1.95, t2, mg_, 1.7, 1.3), ("Main stack", math.pi / 4 * 1.6 ** 2, 1.6, t2, mg_, 14.4, 1.0)):
        v_, dp_ = duct(m, a, dh, t, l, k)
        rows.append(dict(name=nm, v=v_, dp=dp_ / 1000, T=t))
        geom.append(dict(name=nm, area=a, dh=dh, hot=t == t1, share=m / mg_, L=l, k=k))
    draft = (101300 * 0.95 / (287 * 288.15) - rho(t2)) * G * (20 - 4.5) / 1000
    worst = max(rows[0]["dp"], rows[1]["dp"]) + sum(r["dp"] for r in rows[2:])
    out["duct"] = dict(rows=rows, geom=geom, draft=draft, total=worst, net=worst - draft, allowed=B["coilBasis"]["ductKpa"], coil=B["coil"]["dpCoil"], bypassV=mg_ / rho(t1) / (math.pi / 4 * 1.9 ** 2))
    # ---------------------------------------------------------------- E-03 bypass valve
    r5 = next(r for r in lst if r["no"] == "NG-105")
    dpa = M3["design"]["rate"]["t"]["dp"] * (1 - byp) ** 2 - r5["dp"]
    kv3 = mg * byp * 3600 / (31.6 * math.sqrt(dpa / 100 * rg_hi))
    out["bypass"] = dict(frac=byp, m=mg * byp, dp=dpa, kv=kv3, nps=6)
    return out


if __name__ == "__main__":
    import plant as P
    pl = P.build(P.TANK, with_existing=False)
    d = run(pl, P.B)
    json.dump(d, open(os.path.join(HERE, "design.json"), "w"), indent=1, default=float)
    # what the workbook needs from the layout: measured lengths, fittings and levels, and the sizes that were drawn
    W, M1, M3, I = P.B["mech"]["WHRU"], P.B["mech"]["E-01"], P.B["mech"]["E-03"], pl.info
    fits = ("elbow", "gate", "check", "globe", "run", "branch")
    order = lambda r: (["HO", "AM", "NG"].index(r["no"][:2]), r["no"])
    lay = dict(
        lines=[dict(no=r["no"], service=r["service"], frm=r["frm"], to=r["to"], nps=r["nps"], sch=r["sch"], cls=r["cls"], L=round(r["L"], 2), legs=r["legs"], fit=[r["fit"].get(a, 0) for a in fits], insul=r["insul"]) for r in sorted(d["lines"], key=order)],
        circuit=[dict(line=r["line"], what=r["what"], nps=r["nps"], fit=[r["fit"].get(a, 0) for a in fits]) for r in d["loop"]["rows"]],
        levels=dict(rack=I["pipe"]["elRack"] / 1000, supply=I["pipe"]["elSup"] / 1000, discharge=I["pipe"]["elDis"] / 1000, coil=4.5, e01=I["e01z"] / 1000, pump=d["pump"]["zp"], tank=I["tank"]["z"] / 1000, sump=3.7, back=4.7, stack=I["whru"]["ztop"] / 1000),
        runs=dict(a101=d["flex"]["rows"][0], a106=d["flex"]["rows"][1], n=d["flex"]["rows"][2], span=d["span"]["longest"]),
        tank=dict(ID=I["tank"]["ID"], TT=I["tank"]["TT"], t=I["tank"]["t"]),
        duct=[dict(name=r["name"]) for r in d["duct"]["rows"]], ductGeom=d["duct"]["geom"],
        kv=d["loop"]["kv"], kv3=d["bypass"]["kv"], motor=d["pump"]["motor"],
        drawn=dict(e01=dict(sid=M1["ID"] / 25.4, nt=M1["tubes"], shells=M1["parallel"] * M1["series"]), e03=dict(sid=M3["ID"] / 25.4, nt=M3["tubes"], shells=M3["parallel"] * M3["series"]), coil=dict(nT=W["nT"], rows=W["rows"], L=round(W["L"])), m3h=round(d["pump"]["q"], 1), duty=round(M1["duty"])),
    )
    json.dump(lay, open(os.path.join(HERE, "layout.json"), "w"), indent=1, default=float)
