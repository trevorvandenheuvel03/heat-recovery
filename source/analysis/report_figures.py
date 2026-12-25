"""Figures for the CHE 482 interim report, drawn from analysis/report_data.json.

python3 analysis/report_figures.py <out_dir> <fonts_dir>
"""
import json, sys, pathlib, glob
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle

OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
for f in glob.glob(str(pathlib.Path(sys.argv[2]) / "*.ttf")):
    fm.fontManager.addfont(f)
D = json.load(open(pathlib.Path(__file__).parent / "report_data.json"))

INK, MUTE, LINE = "#0d0d0d", "#5d6268", "#dcddd8"
FLAME, STEEL, REC, STACK, ORANGE = "#d8432b", "#6d88a1", "#e8b400", "#bdbdb6", "#c8741e"
plt.rcParams.update({"font.family": ["Barlow", "DejaVu Sans"], "font.size": 10, "axes.edgecolor": LINE, "axes.labelcolor": INK, "xtick.color": MUTE, "ytick.color": MUTE,
                     "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none"})
S = {s["id"]: s for s in D["streams"]}
NAME = {"H1": "Inlet compressor discharge", "H2": "Sales compressor discharge", "H3": "Lean amine", "H4": "Regenerator overhead", "H5": "Lean TEG", "H6": "Turbine exhaust",
        "C1": "Rich amine", "C2": "Amine reboiler", "C3": "Rich TEG", "C4": "TEG reboiler", "C5": "Inlet gas heater"}


def save(fig, name):
    fig.savefig(OUT / name, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ------------------------------------------------------------------ 1. interval diagram (S2 basis, exhaust included)
# Every stream drawn over the shifted temperature intervals of the problem table, split into the pieces each exchanger,
# heater or cooler of the final design takes. A match is feasible when both of its connecting lines run level or downhill
# from the hot stream to the cold stream: on the shifted scale that is ΔT ≥ ΔTmin (plus 20 °C on exhaust) at each end.
def interval_diagram():
    T = D["s2Targets"]; iv = T["intervals"]; nI = len(iv); dT = D["inp"]["dTmin"]
    bounds = [iv[0]["hi"]] + [b["lo"] for b in iv]
    def ymap(t):                       # equal-height bands, linear inside each band
        t = max(min(t, bounds[0]), bounds[-1])
        for k in range(nI):
            hi, lo = bounds[k], bounds[k + 1]
            if t <= hi + 1e-9 and t >= lo - 1e-9:
                return (nI - k) - (hi - t) / (hi - lo) if hi > lo else nI - k
        return 0
    shift = lambda sid, t, role: t - (dT / 2 + S[sid]["extra"]) if role == "hot" else t + dT / 2
    U = {u["id"]: u for u in D["s2"]["units"]}; L = D["loop"]; ut = D["s2"]["utils"]
    COL = {"E-01": REC, "E-02": "#2f7f6f", "E-03": "#8a5a9e", "E-04": ORANGE}
    hot = ["H6", "H5", "H2", "H1", "H3", "H4"]; cold = ["C4", "C2", "C3", "C1", "C5"]
    cols = hot + ["OILc", "OILh"] + cold
    X = {}; x = 0.0
    for c in cols:
        X[c] = x; x += 1.0 if c not in ("H4", "OILh") else 1.35
    W = 0.30
    fig, ax = plt.subplots(figsize=(10.4, 7.6))
    xr = X["C5"] + 0.75
    for k, b in enumerate(iv):
        ax.add_patch(Rectangle((-0.9, nI - k - 1), xr + 0.9 + 3.1, 1, color="#f4f4f1" if k % 2 == 0 else "white", lw=0, zorder=0))
        ax.text(-0.95, nI - k, f"{b['hi']:g}", ha="right", va="center", fontsize=7.8, color=MUTE)
        ax.text(xr + 0.85, nI - k - 0.5, f"{b['dH']:,.0f}", ha="right", va="center", fontsize=7.8)
        ax.text(xr + 2.25, nI - k - 0.5, f"{b['cOut']:,.0f}", ha="right", va="center", fontsize=7.8)
        ax.text(xr + 2.55, nI - k - 0.5, f"{k + 1}", ha="left", va="center", fontsize=7.8, color=MUTE)
    ax.text(-0.95, 0, f"{bounds[-1]:g}", ha="right", va="center", fontsize=7.8, color=MUTE)
    ax.text(-0.95, nI + 0.75, "Shifted T, °C", ha="right", va="center", fontsize=8, color=MUTE)
    for lab, xx in (("ΔH, kW", xr + 0.85), ("Cascade,\nkW", xr + 2.25)):
        ax.text(xx, nI + 0.75, lab, ha="right", va="center", fontsize=8, color=MUTE, linespacing=0.95)
    ax.text(xr + 2.55, nI + 0.75, "Int.", ha="left", va="center", fontsize=8, color=MUTE)

    def seg(c, t_top, t_bot, sid, role, color, label, alpha=1.0, hatch=None):
        y1, y2 = ymap(shift(sid, t_top, role)), ymap(shift(sid, t_bot, role))
        lo, hi = min(y1, y2), max(y1, y2)
        ax.add_patch(Rectangle((X[c] - W / 2, lo), W, max(hi - lo, 0.04), fc=color, ec="white", lw=0.6, alpha=alpha, hatch=hatch, zorder=3))
        if label and hi - lo > 0.32:
            ax.text(X[c], (lo + hi) / 2, label, rotation=90, ha="center", va="center", fontsize=6.6, color="white" if alpha > 0.8 and color not in (STACK, "#cfdae4", "#f3c5bb") else INK, zorder=5)
        return y1, y2
    LIGHT_AIR, LIGHT_FIRE = "#cfdae4", "#f3c5bb"
    ends = {}
    for sid in hot:
        st = S[sid]
        for u in sorted([u for u in U.values() if u["hot"] == sid and not u["viaLoop"]], key=lambda u: -u["hi"]):
            ends[(u["id"], "h")] = seg(sid, u["hi"], u["ho"], sid, "hot", COL[u["id"]], u["id"])
        for c_ in [c for c in ut if c["type"] == "cooler" and c["stream"] == sid]:
            seg(sid, c_["tin"], c_["tout"], sid, "hot", LIGHT_AIR, c_["id"])
    ends[("WHRU", "h")] = seg("H6", L["exhaustIn"], L["exhaustOut"], "H6", "hot", REC, "WHRU")
    seg("H6", L["exhaustOut"], S["H6"]["tt"], "H6", "hot", STACK, "to stack")
    ends[("WHRU", "c")] = seg("OILc", L["supply"], L["ret"], "H6", "cold", REC, "oil")
    ends[("E-01", "h")] = seg("OILh", L["supply"], L["ret"], "C2", "hot", REC, "oil")
    for sid in cold:
        st = S[sid]
        for u in [u for u in U.values() if u["cold"] == sid]:
            if u["boiling"]:
                frac = u["duty"] / st["duty"]
                y = seg(sid, st["ts"] + (st["tt"] - st["ts"]) * frac, st["ts"], sid, "cold", COL[u["id"]], "")
                top = ymap(shift(sid, st["tt"], "cold")); ends[(u["id"], "c")] = (top, top)
            else:
                ends[(u["id"], "c")] = seg(sid, u["co"], u["ci"], sid, "cold", COL[u["id"]], u["id"])
        for c_ in [c for c in ut if c["type"] == "heater" and c["stream"] == sid]:
            if S[sid]["ts"] == S[sid]["tt"] or sid == "C2":
                frac = c_["duty"] / st["duty"]; seg(sid, st["tt"], st["tt"] - (st["tt"] - st["ts"]) * frac, sid, "cold", LIGHT_FIRE, "")
            else:
                seg(sid, c_["tout"], c_["tin"], sid, "cold", LIGHT_FIRE, c_["id"])
    # feasibility lines: top to top and bottom to bottom, hot side to cold side
    def link(hk, ck, color, xa, xb):
        (h1, h2), (c1, c2) = ends[hk], ends[ck]
        for ya, yb in ((h1, c1), (h2, c2)):
            ax.plot([xa + W / 2, xb - W / 2], [ya, yb], color=color, lw=1.1, alpha=0.9, zorder=2)
    for uid, u in U.items():
        if u["viaLoop"]: continue
        link((uid, "h"), (uid, "c"), COL[uid], X[u["hot"]], X[u["cold"]])
    link(("WHRU", "h"), ("WHRU", "c"), REC, X["H6"], X["OILc"])
    link(("E-01", "h"), ("E-01", "c"), REC, X["OILh"], X["C2"])
    ax.annotate("", xy=(X["OILh"] - W / 2 - 0.02, ymap(shift("C2", L["supply"], "hot")) + 0.15), xytext=(X["OILc"] + W / 2 + 0.02, ymap(shift("H6", L["supply"], "cold")) + 0.15),
                arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=1, connectionstyle="arc3,rad=-0.4"))
    for c in cols:
        lab = {"OILc": "Oil\n(WHRU)", "OILh": "Oil\n(reboiler)"}.get(c, c)
        colr = FLAME if c.startswith("H") or c == "OILh" else STEEL
        ax.text(X[c], nI + 0.75, lab, ha="center", va="center", fontsize=9 if len(lab) < 4 else 7.6, fontweight="semibold", color=colr, linespacing=0.95)
    ax.set_xlim(-1.75, xr + 3.0); ax.set_ylim(-0.2, nI + 1.2); ax.axis("off")
    hx = [Rectangle((0, 0), 1, 1, color=COL[k], label=f"{k}" + (" (WHRU, oil, reboiler)" if k == "E-01" else "")) for k in COL] + \
         [Rectangle((0, 0), 1, 1, color=LIGHT_AIR, label="Air cooler (AC)"), Rectangle((0, 0), 1, 1, color=LIGHT_FIRE, label="Fired trim (F)"), Rectangle((0, 0), 1, 1, color=STACK, label="Exhaust to stack")]
    ax.legend(handles=hx, loc="upper center", bbox_to_anchor=(0.42, 0.0), ncol=4, frameon=False, fontsize=8)
    save(fig, "fig_intervals.png")


# ------------------------------------------------------------------ 2. grid diagram with temperatures
def grid_diagram():
    U = D["s2"]["units"]; ut = D["s2"]["utils"]; loop = D["loop"]
    hot = ["H6", "H5", "H2", "H1", "H3", "H4"]; cold = ["C4", "C2", "C3", "C1", "C5"]
    rows = hot + cold; RH = 1.0; Y = {s: -i * RH for i, s in enumerate(rows)}
    x0, x1 = 2.75, 12.4
    fig, ax = plt.subplots(figsize=(10.2, 6.4))
    for s in rows:
        st = S[s]; c = FLAME if st["type"] == "hot" else STEEL
        ax.plot([x0, x1], [Y[s], Y[s]], color=c, lw=2.2, ls=(0, (6, 3)) if st["soft"] else "-", zorder=1)
        if st["type"] == "hot":
            ax.annotate("", xy=(x1 + 0.25, Y[s]), xytext=(x1 - 0.05, Y[s]), arrowprops=dict(arrowstyle="-|>", color=c, lw=2, mutation_scale=12))
            ax.text(x0 + 0.05, Y[s] + 0.1, f"{st['ts']:g}", ha="left", va="bottom", fontsize=8, color=MUTE); ax.text(x1 + 0.3, Y[s] + 0.1, f"{st['tt']:g}", ha="left", va="bottom", fontsize=8, color=MUTE)
        else:
            ax.annotate("", xy=(x0 - 0.25, Y[s]), xytext=(x0 + 0.05, Y[s]), arrowprops=dict(arrowstyle="-|>", color=c, lw=2, mutation_scale=12))
            ax.text(x1 + 0.08, Y[s] + 0.1, f"{st['ts']:g}", ha="left", va="bottom", fontsize=8, color=MUTE); ax.text(x0 + 0.05, Y[s] + 0.1, f"{st['tt']:g}", ha="left", va="bottom", fontsize=8, color=MUTE)
        ax.text(0.0, Y[s], f"{s}", ha="left", va="center", fontsize=10, fontweight="semibold", color=c)
        ax.text(0.42, Y[s], f"{NAME[s]}\nCP {st['cp']:,.1f} kW/K", ha="left", va="center", fontsize=7.2, color=INK, linespacing=1.1)
    ax.plot([0, x1 + 1.2], [Y["C4"] + RH / 2] * 2, color=LINE, lw=0.8, ls=(0, (3, 3)))
    # recovery units: hot side order left = hotter
    xs = {"E-01": 5.0, "E-04": 6.5, "E-02": 8.7, "E-03": 10.2}
    for u in U:
        x = xs.get(u["id"], 7)
        y1, y2 = Y[u["hot"]], Y[u["cold"]]
        ax.plot([x, x], [y1, y2], color=INK, lw=1.0, zorder=2, ls=(0, (2, 2)) if u["viaLoop"] else "-")
        for yy in (y1, y2):
            ax.plot([x], [yy], "o", ms=12, mfc=REC if u["status"].startswith("New") else "white", mec=INK, mew=1.1, zorder=3)
        ax.text(x + 0.26, y1 + 0.27, u["id"], ha="left", va="bottom", fontsize=8.6, fontweight="semibold")
        ax.text(x + 0.26, y2 - 0.3, f"{u['duty'] / 1000:.2f} MW", ha="left", va="top", fontsize=7.8)
        ax.text(x - 0.26, y1 - 0.12, f"{u['hi']:.0f}→{u['ho']:.0f}", ha="right", va="top", fontsize=7.4, color=FLAME)
        cl = f"{u['ci']:.0f}" if u["boiling"] else f"{u['ci']:.0f}→{u['co']:.0f}"
        ax.text(x - 0.26, y2 + 0.13, cl + (" (boils)" if u["boiling"] else ""), ha="right", va="bottom", fontsize=7.4, color=STEEL)
        if u["viaLoop"]:
            ax.text(x + 0.12, (y1 + y2) / 2, f"hot oil\n{loop['supply']:.0f}→{loop['ret']:.0f} °C", ha="left", va="center", fontsize=7.2, color=ORANGE, linespacing=1.05,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=ORANGE, lw=0.6))
    # utilities
    xu = {"heater": 3.0, "cooler": 11.6}
    for x_ in ut:
        s = x_["stream"]; x = xu[x_["type"]]
        if x_["type"] == "heater": x = 3.75
        col = FLAME if x_["type"] == "heater" else STEEL
        ax.plot([x], [Y[s]], "o", ms=12, mfc="white", mec=col, mew=1.4, zorder=3)
        ax.text(x, Y[s], "F" if x_["type"] == "heater" else "A", ha="center", va="center", fontsize=6.5, color=col, fontweight="semibold", zorder=4)
        if x_["type"] == "heater": ax.text(x, Y[s] - 0.22, f"{x_['id']} {x_['duty'] / 1000:.2f}", ha="center", va="top", fontsize=7, color=MUTE)
        else: ax.text(x, Y[s] + 0.22, f"{x_['id']} {x_['duty'] / 1000:.2f}", ha="center", va="bottom", fontsize=7, color=MUTE)
    ax.text(x1 + 0.3, Y["H6"] - 0.3, f"to stack {loop['exhaustOut']:.0f} °C", ha="left", va="top", fontsize=7.2, color=MUTE)
    ax.set_xlim(-0.1, 13.6); ax.set_ylim(Y[rows[-1]] - 0.8, 0.8); ax.axis("off")
    ax.text(x0, 0.62, "Hot streams run left to right, cold streams right to left. °C at each match; gold = new, white = existing; F = fired trim, A = air cooler (MW).",
            fontsize=7.8, color=MUTE, ha="left")
    save(fig, "fig_grid.png")


# ------------------------------------------------------------------ 3. T-Q profiles of each exchanger
def tq_plots():
    U = {u["id"]: u for u in D["s2"]["units"]}; L = D["loop"]
    fig, axs = plt.subplots(1, 5, figsize=(10.8, 2.8))
    def one(ax, title, q, hi, ho, ci, co, req, note=""):
        ax.plot([0, q / 1000], [hi, ho], color=FLAME, lw=2.2); ax.plot([0, q / 1000], [co, ci], color=STEEL, lw=2.2)
        for xq, th, tc in ((0, hi, co), (q / 1000, ho, ci)):
            ax.annotate("", xy=(xq, tc), xytext=(xq, th), arrowprops=dict(arrowstyle="<->", color=MUTE, lw=0.8, shrinkA=0, shrinkB=0))
            ax.text(xq + (0.03 if xq == 0 else -0.03) * q / 1000, (th + tc) / 2, f"{th - tc:.0f}", ha="left" if xq == 0 else "right", va="center", fontsize=8,
                    color=INK, bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none"))
        ax.set_title(title, fontsize=8.6, loc="left", fontweight="semibold")
        ax.set_xlabel("Q, MW", fontsize=8); ax.tick_params(labelsize=7.5)
        ax.text(0.98, 0.99, f"needs ≥ {req:.0f} °C" + note, transform=ax.transAxes, ha="right", va="top", fontsize=7.2, color=MUTE)
    e1 = U["E-01"]
    one(axs[0], "WHRU: exhaust → oil", L["Q"], L["exhaustIn"], L["exhaustOut"], L["ret"], L["supply"], 30, "\n(ΔTmin + 20)")
    u = U["E-04"]; one(axs[4], "E-04: lean → rich TEG", u["duty"], u["hi"], u["ho"], u["ci"], u["co"], 10)
    one(axs[1], "E-01: oil → reboiler", e1["duty"], L["supply"], L["ret"], 121, 121, 10)
    u = U["E-02"]; one(axs[2], "E-02: lean → rich amine", u["duty"], u["hi"], u["ho"], u["ci"], u["co"], 10)
    u = U["E-03"]; one(axs[3], "E-03: H1 → inlet gas", u["duty"], u["hi"], u["ho"], u["ci"], u["co"], 10)
    axs[0].set_ylabel("T, °C", fontsize=8)
    fig.tight_layout(w_pad=1.2)
    save(fig, "fig_tq.png")


# ------------------------------------------------------------------ 4. trip, exergy, Monte Carlo (regenerated with this model)
def trip_plot():
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    col = {"pilot": INK, "minfire": REC, "cold": FLAME}
    for t in D["trip"]:
        xs = [p[0] / 60 for p in t["series"]]; ys = [p[1] * 100 for p in t["series"]]
        ax.plot(xs, ys, color=col.get(t["mode"], STEEL), lw=2, label=t["label"])
    ax.set_ylim(0, 105); ax.set_xlim(0, 30); ax.set_yticks([0, 25, 50, 75, 100]); ax.set_yticklabels([f"{v}%" for v in [0, 25, 50, 75, 100]])
    ax.set_xlabel("Minutes after both turbines trip", fontsize=8.5); ax.grid(axis="y", color=LINE, lw=0.7); ax.spines["left"].set_visible(False)
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.42), fontsize=8.5)
    save(fig, "fig_trip.png")


def exergy_plot():
    X = D["exergy"]; fig, ax = plt.subplots(figsize=(10.2, 2.2))
    parts = [("fired", "Fired heaters", FLAME), ("stack", "Exhaust to stack", STACK), ("air", "Air coolers and fans", STEEL), ("rec", "Recovery exchangers", REC), ("loop", "Hot-oil loop", ORANGE)]
    lab = {"A": "Today", "S4": "S4", "S1": "S1", "S2": "S2"}
    for i, x in enumerate(X):
        left = 0; yy = len(X) - 1 - i
        for k, name, c in parts:
            v = x["parts"].get(k, 0) / 1000
            ax.barh(yy, v, left=left, color=c, height=0.6, label=name if i == 0 else None); left += v
        ax.text(left + 0.15, yy, f"{x['lost'] / 1000:.2f} MW, ψ {x['psi'] * 100:.0f} %", va="center", fontsize=8.5)
    ax.set_yticks(range(len(X))); ax.set_yticklabels([lab[x["id"]] for x in X][::-1], fontsize=9.5, fontweight="semibold")
    ax.set_xlim(0, 19.5); ax.set_xlabel("Exergy lost, MW", fontsize=8.5); ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
    ax.legend(frameon=False, ncol=5, loc="lower center", bbox_to_anchor=(0.45, -0.62), fontsize=8.2)
    save(fig, "fig_exergy.png")


def mc_plot():
    v = [x / 1e6 for x in D["mcNpv"]]; mc = D["mc"]
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    ax.hist(v, bins=40, color=STEEL, edgecolor="white", lw=0.4)
    for k, lab in (("p10", "P10"), ("p50", "P50"), ("p90", "P90")):
        x = mc[k] / 1e6; ax.axvline(x, color=INK if k == "p50" else MUTE, lw=1.2, ls="-" if k == "p50" else (0, (3, 2)))
        ax.text(x, ax.get_ylim()[1] * 0.97, f" {lab} ${x:.2f}M", ha="left", va="top", fontsize=8, color=INK, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9))
    ax.axvline(0, color=FLAME, lw=1); ax.set_xlabel("S2 after-tax NPV, $M (2,000 runs)", fontsize=8.5); ax.set_yticks([]); ax.spines["left"].set_visible(False)
    save(fig, "fig_mc.png")


def crop_3d():
    from PIL import Image
    src = OUT / "s2_3d.png"                  # screenshot of the 3D view, if one was put there
    if src.exists():
        im = Image.open(src); w, h = im.size
        im.crop((0, int(h * 0.11), w, int(h * 0.93))).save(OUT / "fig_3d.png")


interval_diagram(); grid_diagram(); tq_plots(); trip_plot(); exergy_plot(); mc_plot(); crop_3d()
print("figures written to", OUT)
