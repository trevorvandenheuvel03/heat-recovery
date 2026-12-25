"""Runs the nine cases, the twelve operating cases and the breakevens of the workbook in LibreOffice and saves
the results to prefill.json, so the tables that the macros fill are already filled when the file is first opened.

    python3 prefill.py out/model.xlsx            (needs LibreOffice and python3-uno)

It also reports, for every case, the formulas that return an error and the checks that fail.
"""
import json, pathlib, sys
from datetime import datetime
from zoneinfo import ZoneInfo
from calcbook import Book

STAMP = datetime.now(ZoneInfo("America/Toronto")).strftime("%Y-%m-%d %H:%M")
with Book(sys.argv[1]) as b:
    names = []
    while b.get("Case_First", len(names)):
        names.append(b.get("Case_First", len(names)))
    res = {"scn": [], "op": [], "be": []}
    bad = 0
    for nm in names:
        b.put("Live_Case_Name", nm)
        b.calc()
        v = [b.get("Out_NPV_S1"), b.get("Out_NPV_S2"), b.get("Out_NPV_S4"), b.get("Out_IRR_S2"), None, b.get("Out_PB_S2"), b.get("Recommended"), b.get("Live_Gas"), b.get("Live_Carbon"), b.get("Live_Capex"), STAMP]
        res["scn"].append(v)
        e, f = b.errors(), b.failing()
        bad += len(e) + len(f)
        print(f"{nm:22s} errors {e[:5]}  failing {f}  S2 NPV {v[1]:,.0f}  recommended {v[6]}", flush=True)
    b.put("Live_Case_Name", names[0])
    for season in ("Winter", "Summer"):
        for load in (1, 0.75, 0.5):
            for cond in ("Fouled", "Clean"):
                b.put("Op_Season", season)
                b.put("Op_Throughput", load)
                b.put("Op_Condition", cond)
                b.calc()
                v = [b.get("Out_Op_" + k) for k in ("fired", "cool", "bypass", "divert", "flux", "met")]
                res["op"].append(v)
                e, f = b.errors(), b.failing()
                bad += len(e) + len(f)
                print(season, load, cond, "errors", e[:5], "failing", f, [round(x, 3) for x in v], flush=True)
    b.put("Op_Season", "Winter")
    b.put("Op_Throughput", 1)
    b.put("Op_Condition", "Fouled")
    b.calc()

    def solve(var, start, f, goal):
        """Secant search on an override cell, which is what Goal Seek does."""
        x0, x1 = start, start * 0.8
        b.put(var, x0)
        b.calc()
        y0 = f() - goal
        for _ in range(40):
            b.put(var, x1)
            b.calc()
            y1 = f() - goal
            if abs(y1) < 1e-7 * max(1, abs(goal)) or y1 == y0:
                break
            x0, x1, y0 = x1, x1 - y1 * (x1 - x0) / (y1 - y0), y1
        return x1

    opt = b.get("Sel_Option")
    gas = solve("Ovr_Gas", b.get("Live_Gas"), lambda: b.get("Out_NPV_" + opt) / 1e6, 0)
    b.put("Ovr_Gas", None)
    solve("Ovr_Capex", b.get("Live_Capex"), lambda: b.get("Out_NPV_" + opt) / 1e6, 0)
    cap = b.get("Out_Capex_" + opt)
    solve("Ovr_Capex", 1.0, lambda: b.get("Out_IRR_" + opt), b.get("Hurdle"))
    res["be"] = [gas, cap, b.get("Out_Capex_" + opt)]
    print("breakevens", opt, res["be"], "problems", bad)
    # sweep over plant size, as the Run sweep macro does it
    b.put("Ovr_Capex", None)
    b.calc()
    SRC = ["Out_FH_A", "Out_FH_S2", "Out_Q_Oil", "Out_Capex_S2", "Out_NPV_S2", "Out_IRR_S2", "Out_PB_S2", "Recommended", "Out_E1n", "Out_E1sid", "Out_Coil", "Out_Oil", "Out_LoopDp", "Out_OilVol", "Layout_Fails", "Checks_Failing"]
    drv, lo, hi, n = "Plant size, MMscf/d", 40, 250, 15
    k = next(i for i in range(30) if b.get("Swp_List", 0, i) == drv)
    b.put("Swp_On", k + 1)
    rows = []
    for i in range(n):
        x = lo + (hi - lo) * i / (n - 1)
        b.put("Swp_Value", x)
        b.calc()
        v = [b.get(q) for q in SRC]
        e, f = b.errors(), b.failing()
        bad += len(e) + len(f)
        rows.append([x] + [y / 1e6 if q in ("Out_Capex_S2", "Out_NPV_S2") else y for q, y in zip(SRC, v)])
        print(f"sweep {drv} {x:6.1f} errors {e[:5]} failing {f}", [round(y, 2) if isinstance(y, float) else y for y in rows[-1][1:]], flush=True)
    b.put("Swp_On", 0)
    b.put("Swp_Value", None)
    b.calc()
    res["sweep"] = dict(driver=drv, lo=lo, hi=hi, n=n, rows=rows, stamp=f"{drv}, case {names[0]}, {STAMP}")
    print("problems in all runs", bad)
    pathlib.Path(__file__).with_name("prefill.json").write_text(json.dumps(res, indent=1))
