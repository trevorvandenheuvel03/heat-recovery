"""Heat exchanger network design for option S2, done exchanger by exchanger.

Reads the stream data and match duties exported from the model (model_dump.json) and works each
match as one counter-current exchanger:
  1. problem table and temperature intervals (checked against the model's targets),
  2. which streams are present in each interval,
  3. inlet and outlet temperatures of every exchanger from energy balances along each stream,
  4. approach temperatures at both ends against the minimum approach,
  5. U with TEMA fouling, LMTD, F correction for shell-and-tube, number of shells,
  6. a standard shell (3/4 in. tubes on 1 in. triangular pitch, 20 ft) and installed area,
  7. Turton bare-module cost with the pressure factor.
Writes hen_design.json for the report and figures.

References: Kemp (2007) and Smith (2016) for the problem table; Bowman, Mueller and Nagle (1940)
for F; Kern (1950) Table 9 for tube counts; TEMA (2019) fouling resistances; Turton et al. (2018)
Appendix A for costs.
"""
import json, math, pathlib

HERE = pathlib.Path(__file__).resolve().parent
D = json.loads((HERE / "model_dump.json").read_text())
S = {s["id"]: s for s in D["streams"]}
DTMIN = 10.0

# ---------------------------------------------------------------- 1. problem table
def contribution(s):
    return DTMIN / 2 + (s.get("dtc") or 0)

def shifted(s):
    c = contribution(s)
    return (s["ts"] - c, s["tt"] - c) if s["type"] == "hot" else (s["tt"] + c, s["ts"] + c)

def problem_table(streams):
    bounds = sorted({round(v, 6) for s in streams for v in shifted(s)}, reverse=True)
    rows, run = [], 0.0
    for hi, lo in zip(bounds, bounds[1:]):
        hot = [s["id"] for s in streams if s["type"] == "hot" and shifted(s)[1] <= lo + 1e-9 and shifted(s)[0] >= hi - 1e-9]
        cold = [s["id"] for s in streams if s["type"] == "cold" and shifted(s)[1] <= lo + 1e-9 and shifted(s)[0] >= hi - 1e-9]
        cph = sum(S[i]["cp"] for i in hot); cpc = sum(S[i]["cp"] for i in cold)
        dh = (cph - cpc) * (hi - lo); run += dh
        rows.append({"hi": hi, "lo": lo, "hot": hot, "cold": cold, "cpHot": cph, "cpCold": cpc, "dH": dh, "cascade": run})
    qh = max(0.0, -min([0.0] + [r["cascade"] for r in rows]))
    for r in rows: r["feasible"] = r["cascade"] + qh
    qc = rows[-1]["feasible"]
    pinch = next((r["lo"] for r in rows[:-1] if abs(r["feasible"]) < 1e-6), None)
    return {"rows": rows, "qhMin": qh, "qcMin": qc, "pinchShifted": pinch, "top": bounds[0]}

proc = [s for s in D["streams"] if not s.get("soft")]
PT_proc = problem_table(proc)
PT_all = problem_table(D["streams"])
check_targets = {
    "process only": (PT_proc["qhMin"], D["targetsProc"]["qhMin"], PT_proc["qcMin"], D["targetsProc"]["qcMin"]),
    "with exhaust": (PT_all["qhMin"], D["targetsAll"]["qhMin"], PT_all["qcMin"], D["targetsAll"]["qcMin"]),
}

# ---------------------------------------------------------------- 2. matches in series along each stream
N2 = {x["id"]: x for x in D["S2"]["net"]}
L = D["S2"]["loop"]
T_BOIL = 121.0       # amine reboiler bottoms, treated as isothermal (conservative)

def series(stream_id, units, start):
    """Walk a stream from its supply temperature through units [(id, duty)] in order."""
    s, t, out = S[stream_id], start, {}
    for uid, q in units:
        t2 = t - q / s["cp"] if s["type"] == "hot" else t + q / s["cp"]
        out[uid] = (t, t2); t = t2
    return out, t

hotpaths = {
    "H1": [("E-03", N2["E-03"]["duty"]), ("AC-02", N2["AC-02"]["duty"])],
    "H2": [("E-04", N2["E-04"]["duty"]), ("AC-01", N2["AC-01"]["duty"])],
    "H3": [("E-02", N2["E-02"]["duty"]), ("AC-03", N2["AC-03"]["duty"])],
    "H4": [("AC-04", N2["AC-04"]["duty"])],
    "H5": [("E-05", N2["E-05"]["duty"]), ("AC-05", N2["AC-05"]["duty"])],
    "H6": [("WHRU", L["Q"])],
}
coldpaths = {
    "C1": [("E-02", N2["E-02"]["duty"])],
    "C3": [("E-05", N2["E-05"]["duty"]), ("F-03", N2["F-03"]["duty"])],
    "C4": [("F-01", N2["F-01"]["duty"])],
    "C5": [("E-03", N2["E-03"]["duty"])],
    # C2 boils: E-04, the oil reboiler E-01 and the fired trim F-02 share the duty in parallel bundles.
    "C2": [("E-04", N2["E-04"]["duty"]), ("E-01", N2["E-01"]["duty"]), ("F-02", N2["F-02"]["duty"])],
}
T = {}
closure = {}
for sid, units in hotpaths.items():
    seg, end = series(sid, units, S[sid]["ts"]); closure[sid] = (end, S[sid]["tt"])
    for k, v in seg.items(): T.setdefault(k, {})["hot"] = (sid, *v)
for sid, units in coldpaths.items():
    seg, end = series(sid, units, S[sid]["ts"]); closure[sid] = (end, S[sid]["tt"])
    for k, v in seg.items(): T.setdefault(k, {})["cold"] = (sid, *v)

# ---------------------------------------------------------------- 3. sizing data
FOUL = D["FOUL"]                      # m2.K/kW by service
SERVICE = {"H1": "gas", "H2": "gas", "H3": "amine", "H4": "acidgas", "H5": "glycol", "H6": "flue",
           "C1": "amine", "C2": "amine", "C3": "glycol", "C4": "glycol", "C5": "gas", "OIL": "oil"}
PRESS = {"H1": 7000, "H2": 9500, "H3": 1000, "H4": 350, "H5": 350, "C1": 1000, "C2": 350, "C3": 700, "C4": 350, "C5": 7000, "OIL": 1000}   # kPa(g)
H_OIL = D["OPS"]["oilH"]
COST = D["COST"]

# Kern (1950) Table 9: 3/4 in. OD tubes on 1 in. triangular pitch, tube counts (shell ID in: 1-pass, 2-pass, 4-pass)
KERN = [(8, 37, 30, 24), (10, 61, 52, 40), (12, 92, 82, 76), (13.25, 109, 106, 86), (15.25, 151, 138, 122),
        (17.25, 203, 196, 178), (19.25, 262, 250, 226), (21.25, 316, 302, 278), (23.25, 384, 376, 352),
        (25, 470, 452, 422), (27, 559, 534, 488), (29, 630, 604, 556), (31, 745, 728, 678), (33, 856, 830, 774),
        (35, 970, 938, 882), (37, 1074, 1044, 1012), (39, 1206, 1176, 1128)]
D_O, L_T = 0.01905, 6.096            # m: 3/4 in. OD, 20 ft tubes
A_TUBE = math.pi * D_O * L_T         # m2 per tube

def lmtd(a, b):
    return (a + b) / 2 if abs(a - b) < 1e-9 else (a - b) / math.log(a / b)

def f_factor(thi, tho, tci, tco, n):
    """F for n shell passes and 2n or more tube passes (Bowman, Mueller and Nagle 1940)."""
    R = (thi - tho) / (tco - tci); P = (tco - tci) / (thi - tci)
    if abs(R - 1) < 1e-6:
        p1 = P / (n - (n - 1) * P)
        if p1 >= 1: return float("nan")
        num = p1 * math.sqrt(2) / (1 - p1)
        den = math.log((2 - p1 * (2 - math.sqrt(2))) / (2 - p1 * (2 + math.sqrt(2))))
        return num / den if den > 0 else float("nan")
    if (1 - P * R) <= 0 or (1 - P) <= 0: return float("nan")
    x = ((1 - P * R) / (1 - P)) ** (1 / n); p1 = (x - 1) / (x - R)
    s = math.sqrt(R * R + 1)
    a = 2 - p1 * (R + 1 - s); b = 2 - p1 * (R + 1 + s)
    if b <= 0 or a / b <= 0 or (1 - p1) / (1 - R * p1) <= 0: return float("nan")
    return s * math.log((1 - p1) / (1 - R * p1)) / ((R - 1) * math.log(a / b))

def fp(press_shell, press_tube):
    """Turton Table A.2 pressure factor for shell-and-tube; 1.0 below 5 barg."""
    ps, pt = press_shell / 100, press_tube / 100
    lg = lambda p: math.log10(p)
    if ps > 5 and pt > 5:
        p = max(ps, pt); return 10 ** (0.03881 - 0.11272 * lg(p) + 0.08183 * lg(p) ** 2)
    if pt > 5:
        return 10 ** (-0.00164 - 0.00627 * lg(pt) + 0.0123 * lg(pt) ** 2)
    return 1.0

def installed_cost(area_per_shell, shells, fP):
    a = min(max(area_per_shell, COST["aMin"]), COST["aMax"]); lg = math.log10(a)
    cp0 = 10 ** (COST["k1"] + COST["k2"] * lg + COST["k3"] * lg * lg)          # USD 2001, floating head
    fbm = 1.63 + 1.66 * 1.0 * fP                                              # carbon steel
    return cp0 * fbm * COST["cepciNow"] / COST["cepciBase"] * COST["fx"] * shells, fbm

def pick_shell(tubes_needed, passes):
    col = {1: 1, 2: 2, 4: 3}[passes]
    for row in KERN:
        if row[col] >= tubes_needed: return row[0], row[col]
    return None, None

def design(uid, hot, thi, tho, cold, tci, tco, q, kind, hh, hc, rf, p_shell, p_tube, approach_min, isothermal_cold=False):
    d1, d2 = thi - tco, tho - tci
    ok = min(d1, d2) >= approach_min - 1e-6
    lm = lmtd(d1, d2)
    u = 1 / (1 / hh + 1 / hc); ud = 1 / (1 / u + rf)
    if isothermal_cold:
        n, F = 1, 1.0
    else:
        n, F = 1, f_factor(thi, tho, tci, tco, 1)
        while not (F == F and F >= 0.80) and n < 6:
            n += 1; F = f_factor(thi, tho, tci, tco, n)
    areq = q / (ud * F * lm)
    passes = 2
    per_shell_tubes = math.ceil(areq / n / A_TUBE)
    shell_in, tubes = pick_shell(per_shell_tubes, passes)
    parallel = 1
    while shell_in is None:
        parallel += 1; per_shell_tubes = math.ceil(areq / (n * parallel) / A_TUBE); shell_in, tubes = pick_shell(per_shell_tubes, passes)
    shells = n * parallel
    ainst = shells * tubes * A_TUBE
    fP = fp(p_shell, p_tube)
    cost, fbm = installed_cost(ainst / shells, shells, fP)
    return {"id": uid, "kind": kind, "hot": hot, "thi": thi, "tho": tho, "cold": cold, "tci": tci, "tco": tco, "q": q,
            "d1": d1, "d2": d2, "approachMin": approach_min, "approachOk": ok, "lmtd": lm, "uClean": u, "rf": rf, "uDesign": ud,
            "F": F, "shellsSeries": n, "shellsParallel": parallel, "shells": shells, "areaReq": areq, "shellIn": shell_in,
            "tubesPerShell": tubes, "areaInst": ainst, "excess": ainst / areq - 1, "fP": fP, "fBM": fbm, "costBM": cost,
            "costInstalled": cost * 1.3 * 1.2, "pShell": p_shell, "pTube": p_tube}

R = lambda a, b: FOUL[SERVICE[a]] + FOUL[SERVICE[b]]
units = []
# E-03: inlet compressor discharge (tubes, 7,000 kPag) heats inlet gas (shell, 7,000 kPag). AES.
h, c = T["E-03"]["hot"], T["E-03"]["cold"]
units.append(design("E-03", "H1", h[1], h[2], "C5", c[1], c[2], N2["E-03"]["duty"], "Shell and tube, TEMA AES", S["H1"]["h"], S["C5"]["h"], R("H1", "C5"), PRESS["C5"], PRESS["H1"], DTMIN))
# E-02 and E-05 exist today; rated at the S2 duty to show the existing exchangers suffice.
h, c = T["E-02"]["hot"], T["E-02"]["cold"]
units.append(design("E-02", "H3", h[1], h[2], "C1", c[1], c[2], N2["E-02"]["duty"], "Shell and tube, TEMA AES (existing)", S["H3"]["h"], S["C1"]["h"], R("H3", "C1"), PRESS["C1"], PRESS["H3"], DTMIN))
h, c = T["E-05"]["hot"], T["E-05"]["cold"]
units.append(design("E-05", "H5", h[1], h[2], "C3", c[1], c[2], N2["E-05"]["duty"], "Shell and tube, TEMA AES (existing)", S["H5"]["h"], S["C3"]["h"], R("H5", "C3"), PRESS["C3"], PRESS["H5"], DTMIN))
# E-04: sales compressor discharge in U-tubes boiling amine in a kettle (AKU). Two cases:
# (a) the model's linearised boiling 119 to 121 C, (b) isothermal boiling at 121 C, duty capped to keep 10 C.
h = T["E-04"]["hot"]
e04_lin = design("E-04 (model, boiling 119 to 121 C)", "H2", h[1], h[2], "C2", 119.0, 121.0, N2["E-04"]["duty"], "Kettle, TEMA AKU", S["H2"]["h"], S["C2"]["h"], R("H2", "C2"), PRESS["C2"], PRESS["H2"], DTMIN, isothermal_cold=True)
e04_lin["d1"], e04_lin["d2"] = h[1] - 121.0, h[2] - 119.0
e04_iso_check = {"d1": h[1] - T_BOIL, "d2": h[2] - T_BOIL}
q_e04 = S["H2"]["cp"] * (S["H2"]["ts"] - (T_BOIL + DTMIN))       # gas leaves 10 C above the boiling amine
units.append(design("E-04", "H2", S["H2"]["ts"], T_BOIL + DTMIN, "C2", T_BOIL, T_BOIL, q_e04, "Kettle, TEMA AKU", S["H2"]["h"], S["C2"]["h"], R("H2", "C2"), PRESS["C2"], PRESS["H2"], DTMIN, isothermal_cold=True))
# E-01: oil-heated amine reboiler (kettle, oil in U-tubes), isothermal boiling at 121 C.
q_e01 = N2["E-01"]["duty"]
e01 = design("E-01", "OIL", L["supply"], L["ret"], "C2", T_BOIL, T_BOIL, q_e01, "Kettle, TEMA AKU (hot oil)", H_OIL, S["C2"]["h"], FOUL["oil"] + FOUL["amine"], PRESS["C2"], PRESS["OIL"], DTMIN, isothermal_cold=True)
e01["peakFlux"] = e01["uClean"] * e01["d1"]; e01["fluxLimit"] = D["OPS"]["heatFluxMax"]
units.append(e01)

# WHRU: exhaust to oil, finned coil sized in the model (Briggs and Young, Robinson and Briggs).
whru = {"id": "WHRU", "q": L["Q"], "thi": L["exhaustIn"], "tho": L["exhaustOut"], "tci": L["ret"], "tco": L["supply"],
        "d1": L["exhaustIn"] - L["supply"], "d2": L["exhaustOut"] - L["ret"], "approachMin": DTMIN + 20, "coil": D["S2"]["coil"],
        "lmtd": L["lmW"], "costInstalled": L["costs"]["whru"] * 1.3 * 1.2}
whru["approachOk"] = min(whru["d1"], whru["d2"]) >= whru["approachMin"]

# ---------------------------------------------------------------- 4. capital, rigorous against the model
model = {k: v for k, v in D["S2"]["status"].items()}
by = {u["id"]: u for u in units}
loop_inst = {k: (v if not isinstance(v, list) else sum(v)) * 1.3 * 1.2 for k, v in L["costs"].items()}
rig = {
    "E-03 (new)": by["E-03"]["costInstalled"],
    "E-04 (new, isothermal boiling)": by["E-04"]["costInstalled"],
    "E-02 (existing, no change)": 0.0,
    "E-05 (existing, no change)": 0.0,
    "WHRU": loop_inst["whru"], "E-01 oil reboiler": by["E-01"]["costInstalled"], "P-01 pump": loop_inst["pump"],
}
equip_loop = L["costs"]["whru"] + by["E-01"]["costBM"] + L["costs"]["pump"]
rig["Loop piping, tank, oil, controls (25 %)"] = 0.25 * equip_loop * 1.3 * 1.2
capex_rig = sum(rig.values())
qh_rig = D["S2"]["qh"] + (N2["E-04"]["duty"] - q_e04)     # E-04 shortfall returns to the fired trim

out = {
    "dtmin": DTMIN, "tBoil": T_BOIL, "aTube": A_TUBE,
    "streams": D["streams"], "closure": closure, "checkTargets": check_targets,
    "ptProc": PT_proc, "ptAll": PT_all, "temps": T,
    "units": units, "e04Linear": e04_lin, "e04IsoCheck": e04_iso_check, "whru": whru,
    "capexModel": D["S2"]["capex"], "capexRig": capex_rig, "capexItems": rig, "qhModel": D["S2"]["qh"], "qhRig": qh_rig,
    "statusModel": model, "netModel": D["S2"]["net"],
}
(HERE / "hen_design.json").write_text(json.dumps(out, indent=1))

# ---------------------------------------------------------------- report to console
f = lambda v, d=1: f"{v:,.{d}f}"
print("Targets (ours vs model): ", {k: [round(x, 1) for x in v] for k, v in check_targets.items()})
print("Pinch, process only (shifted):", PT_proc["pinchShifted"], " with exhaust:", PT_all["pinchShifted"])
print("Stream closure (end vs target):", {k: (round(a, 2), b) for k, (a, b) in closure.items()})
print("\nTemperatures by energy balance:")
for k, v in T.items():
    print(f"  {k:6s} hot {v.get('hot')}  cold {v.get('cold')}")
print("\nDesign:")
for u in units + [e04_lin]:
    print(f"  {u['id']}: Q {f(u['q'],0)} kW  hot {f(u['thi'])}->{f(u['tho'])}  cold {f(u['tci'])}->{f(u['tco'])}  dT {f(u['d1'])}/{f(u['d2'])} ok={u['approachOk']}  "
          f"U {u['uClean']:.3f}/{u['uDesign']:.3f}  F {u['F']:.3f}  shells {u['shells']} ({u['shellsSeries']}x{u['shellsParallel']})  Areq {f(u['areaReq'])}  "
          f"{u['shellIn']} in x {u['tubesPerShell']} tubes  Ainst {f(u['areaInst'])} (+{u['excess']*100:.0f}%)  FP {u['fP']:.3f}  inst ${f(u['costInstalled'],0)}")
print("  E-04 at isothermal 121 C with the model's duty:", e04_iso_check)
print("  E-01 peak flux", round(e01["peakFlux"], 2), "limit", e01["fluxLimit"])
print("  WHRU", {k: (round(v, 1) if isinstance(v, float) else v) for k, v in whru.items() if k != "coil"})
print("\nCapital: model", f(D["S2"]["capex"], 0), " rigorous", f(capex_rig, 0))
for k, v in rig.items(): print(f"   {k:45s} {f(v,0)}")
print("Model statuses:", model)
print("Fired heat: model", f(D["S2"]["qh"], 1), "kW  rigorous", f(qh_rig, 1), "kW")
