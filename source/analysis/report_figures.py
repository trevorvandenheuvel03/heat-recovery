"""Charts for the CHE 482 interim report, drawn from analysis/report_data.json at the size they are printed.

python3 analysis/report_figures.py <out_dir> <fonts_dir> [name ...]
"""
import dataclasses
import datetime as dt
import glob
import json
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
for f in glob.glob(str(pathlib.Path(sys.argv[2]) / "*.ttf")):
    fm.fontManager.addfont(f)
fm.fontManager.ttflist = [dataclasses.replace(e, name="Barlow", weight=600) if e.name == "Barlow SemiBold" else e for e in fm.fontManager.ttflist]
D = json.load(open(HERE / "report_data.json"))
H = D["charts"]

INK, MUTE, LINE, GREY = "#0d0d0d", "#5d6268", "#dcddd8", "#c4c5c0"
RED, BLUE, GOLD, GREEN, PURPLE, ORANGE = "#d8432b", "#3a77b0", "#c99700", "#1f8f5f", "#7a5aa6", "#cc6b10"
PALE_RED, PALE_BLUE = "#efb3a7", "#b4cbe1"
OPT = {"S2": ORANGE, "S1": BLUE, "S4": GREEN}
W = 6.5
plt.rcParams.update({"font.family": ["Barlow", "Liberation Sans", "DejaVu Sans"], "font.size": 8, "axes.edgecolor": "#a9aaa6", "axes.linewidth": 0.6, "axes.labelcolor": INK, "axes.labelsize": 8,
                     "xtick.color": MUTE, "ytick.color": MUTE, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.fontsize": 7.5, "legend.frameon": False, "legend.handlelength": 1.3, "legend.columnspacing": 1.2, "legend.handletextpad": 0.5,
                     "lines.solid_capstyle": "round", "mathtext.default": "regular"})
S = {s["id"]: s for s in D["streams"]}
U = {u["id"]: u for u in D["s2"]["units"]}
L = D["loop"]
NAME = {"H1": "Inlet compressor discharge", "H2": "Sales compressor discharge", "H3": "Lean amine", "H4": "Regenerator overhead", "H5": "Lean TEG", "H6": "Turbine exhaust",
        "C1": "Rich amine", "C2": "Amine reboiler", "C3": "Rich TEG", "C4": "TEG reboiler", "C5": "Inlet gas heater"}
ALL = {}


def figure(fn):
    ALL[fn.__name__] = fn
    return fn


def save(fig, name, width=W):
    for _ in range(4):                 # widen the axes until the picture, labels included, is as wide as it is printed
        fig.canvas.draw(); w = fig.get_tightbbox().width + 0.06
        if abs(w - width) < 0.01: break
        fig.set_size_inches(fig.get_figwidth() + width - w, fig.get_figheight())
    fig.savefig(OUT / (name + ".png"), dpi=300, bbox_inches="tight", pad_inches=0.03, facecolor="white")
    plt.close(fig)


def head(ax, t):
    ax.set_title(t, fontsize=8.5, loc="left", fontweight=600, color=INK, pad=6)


def grid(ax, axis="y"):
    ax.grid(axis=axis, color=LINE, lw=0.6); ax.set_axisbelow(True)


def bars_only(ax):
    """Horizontal bars with their values written beside them need no x axis."""
    ax.spines["bottom"].set_visible(False); ax.spines["left"].set_visible(False); ax.set_xticks([]); ax.tick_params(axis="y", length=0, colors=INK)


def swatch(c, label, **k):
    return Rectangle((0, 0), 1, 1, fc=c, ec=k.get("ec", "none"), lw=k.get("lw", 0), label=label, hatch=k.get("hatch"))


# ------------------------------------------------------------------ base case
@figure
def fig_today():
    q = {k: s["duty"] / 1000 for k, s in S.items()}
    fired = [("Amine reboiler", q["C2"], "boils at 121 °C"), ("Inlet gas heater, winter", q["C5"], "5 to 30 °C"), ("TEG reboiler", q["C4"], "150 to 204 °C")]
    gone = [("Turbine exhaust, down to 150 °C", q["H6"], "480 °C"), ("Sales compressor discharge", q["H2"], "135 to 45 °C"), ("Inlet compressor discharge", q["H1"], "130 to 45 °C"),
            ("Lean amine after E-02", q["H3"] - U["E-02"]["duty"] / 1000, "76 to 45 °C"), ("Regenerator overhead", q["H4"], "102 to 50 °C"), ("Lean TEG after E-04", q["H5"] - U["E-04"]["duty"] / 1000, "102 to 60 °C")]
    assert abs(sum(v for _, v, _ in fired) - D["base"]["qh"] / 1000) < 0.01 and abs(sum(v for _, v, _ in gone[1:]) - D["base"]["qc"] / 1000) < 0.01
    fig, ax = plt.subplots(figsize=(W, 2.45))
    y, ticks = 0, []
    for title, rows, c in ((f"Fired heat, {sum(v for _, v, _ in fired):.2f} MW", fired, RED), (f"Heat thrown away, {sum(v for _, v, _ in gone):.2f} MW", gone, BLUE)):
        ax.text(-0.05, y, title, ha="right", va="center", fontsize=8, fontweight=600); y -= 1
        for n, v, t in rows:
            ax.barh(y, v, height=0.62, color=c); ax.text(v + 0.12, y, f"{v:.2f} MW, {t}", va="center", fontsize=7.5); ticks.append((y, n)); y -= 1
        y -= 0.35
    ax.set_yticks([a for a, _ in ticks]); ax.set_yticklabels([b for _, b in ticks]); bars_only(ax)
    ax.set_xlim(0, 12.4); ax.set_ylim(y + 0.9, 0.6); ax.axvline(0, color="#a9aaa6", lw=0.6)
    save(fig, "fig_today")


# ------------------------------------------------------------------ options
@figure
def fig_options():
    ids = ["A", "S4", "S1", "S2"]; lab = {"A": "Today", "S4": "S4", "S1": "S1", "S2": "S2"}
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.35), gridspec_kw=dict(width_ratios=[1.12, 1], wspace=0.2))
    parts = [("old", "Existing exchangers", GREY), ("fresh", "New exchanger E-03", BLUE), ("exhaust", "Exhaust through hot oil", GOLD), ("fired", "Fired", RED), ("avoided", "No longer needed", "white")]
    for i, k in enumerate(ids):
        x = 0; y = len(ids) - 1 - i
        for p, _, c in parts:
            v = H["mix"][k][p] / 1000
            if v < 0.01: continue
            a.barh(y, v, left=x, height=0.58, color=c, ec="white" if p != "avoided" else GREY, lw=1.0 if p != "avoided" else 0.8)
            if v > 0.8: a.text(x + v / 2, y, f"{v:.2f}", ha="center", va="center", fontsize=7.5, color="white" if p in ("fired", "fresh") else INK)
            elif p == "fired": a.text(x + v + 0.15, y, f"{v:.2f}", ha="left", va="center", fontsize=7.5)
            x += v
    a.set_yticks(range(4)); a.set_yticklabels([lab[k] for k in ids][::-1], fontweight=600, fontsize=8); bars_only(a)
    a.set_xlim(0, 12.3); head(a, f"(a) Where the {H['need'] / 1000:.2f} MW of heat comes from, MW")
    a.legend(handles=[swatch(c, n, ec=GREY if p == "avoided" else "none", lw=0.8 if p == "avoided" else 0) for p, n, c in parts], ncol=2, loc="upper left", bbox_to_anchor=(-0.02, 0.02))
    crit = [("npv", "NPV", BLUE), ("co2", "CO₂e avoided", GREEN), ("capex", "Capital", GOLD), ("units", "New units", PURPLE), ("payback", "Payback", RED), ("robust", "Stress cases", GREY)]
    sc = {s["id"]: s for s in H["scores"]}
    for i, k in enumerate(ids):
        x = 0; y = len(ids) - 1 - i
        for p, _, c in crit:
            v = sc[k]["parts"][p]; b.barh(y, v, left=x, height=0.58, color=c, ec="white", lw=1.0); x += v
        b.text(x + 0.06, y, f"{sc[k]['total']:.2f}", va="center", fontsize=8, fontweight=600)
    b.set_yticks(range(4)); b.set_yticklabels([lab[k] for k in ids][::-1], fontweight=600, fontsize=8); bars_only(b)
    b.set_xlim(0, 4.2); head(b, "(b) Weighted score out of 5")
    b.legend(handles=[swatch(c, f"{n}, {H['weights'][p]} %") for p, n, c in crit], ncol=2, loc="upper left", bbox_to_anchor=(-0.02, 0.02))
    save(fig, "fig_options")


# ------------------------------------------------------------------ targets
@figure
def fig_targets():
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.75), gridspec_kw=dict(wspace=0.24))
    hot, cold = D["composite"]["hot"], D["composite"]["cold"]; P = D["procTargets"]
    a.plot([p["x"] / 1000 for p in hot], [p["y"] for p in hot], color=RED, lw=2); a.plot([p["x"] / 1000 for p in cold], [p["y"] for p in cold], color=BLUE, lw=2)
    xh, xc = hot[-1]["x"] / 1000, cold[0]["x"] / 1000
    a.text(5.4, 88, "Hot streams", fontsize=7.5, ha="center"); a.text(15.2, 40, "Cold streams", fontsize=7.5, ha="left", va="center")
    for x0, x1, y, up, t in ((0, xc, 22, 4, f"$Q_{{C,min}}$ {P['qcMin'] / 1000:.2f} MW"), (xh, cold[-1]["x"] / 1000, 190, 18, f"$Q_{{H,min}}$ {P['qhMin'] / 1000:.2f} MW")):
        a.annotate("", xy=(x1, y), xytext=(x0, y), arrowprops=dict(arrowstyle="<->", color=MUTE, lw=0.8, shrinkA=0, shrinkB=0))
        a.text((x0 + x1) / 2, y + up, t, ha="center", va="bottom", fontsize=7.5)
    a.annotate(f"Pinch\n{P['pinchHot']:g} / {P['pinchCold']:g} °C", xy=(18.5, 124), xytext=(12.4, 150), ha="center", va="center", fontsize=7.5, arrowprops=dict(arrowstyle="-", color=MUTE, lw=0.7, shrinkB=2))
    a.set_xlim(0, 25.5); a.set_ylim(0, 228); a.set_yticks([0, 50, 100, 150, 200]); a.set_xlabel("Heat flow, MW"); a.set_ylabel("Temperature, °C"); grid(a); head(a, "(a) Composite curves, process streams")
    def gcc(T):
        iv = T["intervals"]
        return [iv[0]["cIn"] / 1000] + [i["cOut"] / 1000 for i in iv], [iv[0]["hi"]] + [i["lo"] for i in iv]
    for T, c in ((D["s2Targets"], GOLD), (P, BLUE)):
        x, y = gcc(T); b.plot(x, y, color=c, lw=2)
    b.plot([0], [P["pinchShifted"]], "o", color=BLUE, ms=5, mec="white", mew=1, clip_on=False, zorder=5)
    b.text(0.5, P["pinchShifted"] + 7, f"Pinch, {P['pinchShifted']:g} °C", fontsize=7.5, va="bottom")
    b.text(8.6, 350, "With the turbine\nexhaust: no hot\nutility needed", fontsize=7.5, va="center")
    b.annotate(f"Process streams only:\n{P['qhMin'] / 1000:.2f} MW needed at the top", xy=(P["qhMin"] / 1000, 209), xytext=(8.6, 236), fontsize=7.5, va="center", arrowprops=dict(arrowstyle="-", color=MUTE, lw=0.7, shrinkB=2))
    b.set_xlim(0, 18.5); b.set_xticks([0, 5, 10, 15]); b.set_ylim(0, 480); b.set_xlabel("Net heat flow, MW"); b.set_ylabel("Shifted temperature, °C"); grid(b); head(b, "(b) Grand composite curves")
    save(fig, "fig_targets")


@figure
def fig_tac():
    p = D["tac"]["pts"]; x = [i["dt"] for i in p]; now = next(i for i in p if i["dt"] == D["inp"]["dTmin"])
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 1.95), gridspec_kw=dict(wspace=0.24))
    for ax, k, s, t, f in ((a, "tac", 1e6, "(a) Total annual cost, $M/yr", "{:.2f}"), (b, "area", 1, "(b) Exchanger area, m²", "{:,.0f}")):
        ax.plot(x, [i[k] / s for i in p], color=BLUE, lw=2); ax.axvline(now["dt"], color=MUTE, lw=0.8, ls=(0, (3, 2)))
        ax.plot([now["dt"]], [now[k] / s], "o", color=BLUE, ms=6, mec="white", mew=1.2, zorder=5)
        ax.annotate(f"{f.format(now[k] / s)} at the 10 °C used", xy=(now["dt"], now[k] / s), xytext=(7, 8 if k == "area" else -11), textcoords="offset points", fontsize=7.5, va="center")
        ax.set_xlabel("Minimum approach, °C"); ax.set_xlim(2, 31); grid(ax); head(ax, t)
    a.set_ylim(2.2, 2.6); b.set_ylim(1500, 2600); a.set_yticks([2.2, 2.3, 2.4, 2.5, 2.6]); b.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    save(fig, "fig_tac")


# ------------------------------------------------------------------ interval diagram (S2 basis, exhaust included)
# Every stream drawn over the shifted temperature intervals of the problem table, split into the pieces each exchanger,
# heater or cooler of the final design takes. A match is feasible when both of its connecting lines run level or downhill
# from the hot stream to the cold stream: on the shifted scale that is ΔT ≥ ΔTmin (plus 20 °C on exhaust) at each end.
COL = {"E-01": GOLD, "E-02": GREEN, "E-03": PURPLE, "E-04": ORANGE}


@figure
def fig_intervals():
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
    ut = D["s2"]["utils"]
    hot = ["H6", "H5", "H2", "H1", "H3", "H4"]; cold = ["C4", "C2", "C3", "C1", "C5"]
    cols = hot + ["OILc", "OILh"] + cold
    X, x = {}, 0.0
    for c in cols:
        X[c] = x; x += 1.0 if c not in ("H4", "OILh", "OILc") else 1.3
    BW = 0.42
    fig, ax = plt.subplots(figsize=(W, 4.6)); xr = X["C5"] + 0.6
    for k, b in enumerate(iv):
        ax.add_patch(Rectangle((-0.7, nI - k - 1), xr + 0.7 + 4.15, 1, color="#f3f3f0" if k % 2 == 0 else "white", lw=0, zorder=0))
        ax.text(-0.8, nI - k, f"{b['hi']:g}", ha="right", va="center", fontsize=7, color=MUTE)
        ax.text(xr + 1.1, nI - k - 0.5, f"{b['dH']:,.0f}".replace("-", "−"), ha="right", va="center", fontsize=7)
        ax.text(xr + 2.75, nI - k - 0.5, f"{b['cOut']:,.0f}", ha="right", va="center", fontsize=7)
        ax.text(xr + 3.75, nI - k - 0.5, f"{k + 1}", ha="right", va="center", fontsize=7, color=MUTE)
    ax.text(-0.8, 0, f"{bounds[-1]:g}", ha="right", va="center", fontsize=7, color=MUTE)
    top = nI + 0.85
    ax.text(-0.75, top, "Shifted\nT, °C", ha="right", va="center", fontsize=7, color=MUTE, linespacing=1.0)
    for t, xx in (("ΔH,\nkW", xr + 1.1), ("Cascade,\nkW", xr + 2.75), ("Inter-\nval", xr + 3.95)):
        ax.text(xx, top, t, ha="right", va="center", fontsize=7, color=MUTE, linespacing=1.0)
    PAIR, PFIRE = "#cfdceb", "#f3c5bb"

    def seg(c, t_top, t_bot, sid, role, color, label):
        y1, y2 = ymap(shift(sid, t_top, role)), ymap(shift(sid, t_bot, role)); lo, hi = min(y1, y2), max(y1, y2)
        ax.add_patch(Rectangle((X[c] - BW / 2, lo), BW, max(hi - lo, 0.04), fc=color, ec="white", lw=0.6, zorder=3))
        if label and hi - lo > 0.5:
            ax.text(X[c], (lo + hi) / 2, label, rotation=90, ha="center", va="center", fontsize=7, color=INK if color in (GREY, PAIR, PFIRE, GOLD) else "white", zorder=5)
        return y1, y2
    ends = {}
    for sid in hot:
        for u in sorted([u for u in U.values() if u["hot"] == sid and not u["viaLoop"]], key=lambda u: -u["hi"]):
            ends[(u["id"], "h")] = seg(sid, u["hi"], u["ho"], sid, "hot", COL[u["id"]], u["id"])
        for c_ in [c for c in ut if c["type"] == "cooler" and c["stream"] == sid]:
            seg(sid, c_["tin"], c_["tout"], sid, "hot", PAIR, c_["id"])
    ends[("WHRU", "h")] = seg("H6", L["exhaustIn"], L["exhaustOut"], "H6", "hot", GOLD, None)
    ax.text(X["H6"] + BW / 2 + 0.08, sum(ends[("WHRU", "h")]) / 2 - 0.2, "WHRU", ha="left", va="center", fontsize=7)
    seg("H6", L["exhaustOut"], S["H6"]["tt"], "H6", "hot", GREY, "to stack")
    ends[("WHRU", "c")] = seg("OILc", L["supply"], L["ret"], "H6", "cold", GOLD, "oil")
    ends[("E-01", "h")] = seg("OILh", L["supply"], L["ret"], "C2", "hot", GOLD, "oil")
    for sid in cold:
        st = S[sid]
        for u in [u for u in U.values() if u["cold"] == sid]:
            if u["boiling"]:
                seg(sid, st["tt"], st["ts"], sid, "cold", COL[u["id"]], u["id"])
                up = ymap(shift(sid, st["tt"], "cold")); ends[(u["id"], "c")] = (up, up)
            else:
                ends[(u["id"], "c")] = seg(sid, u["co"], u["ci"], sid, "cold", COL[u["id"]], u["id"])
        for c_ in [c for c in ut if c["type"] == "heater" and c["stream"] == sid]:
            seg(sid, c_["tout"], c_["tin"], sid, "cold", PFIRE, c_["id"])

    def link(hk, ck, color, xa, xb):    # top to top and bottom to bottom, hot side to cold side
        for ya, yb in zip(ends[hk], ends[ck]):
            ax.plot([xa + BW / 2, xb - BW / 2], [ya, yb], color=color, lw=1.1, zorder=2)
    for uid, u in U.items():
        if not u["viaLoop"]:
            link((uid, "h"), (uid, "c"), COL[uid], X[u["hot"]], X[u["cold"]])
    link(("WHRU", "h"), ("WHRU", "c"), GOLD, X["H6"], X["OILc"]); link(("E-01", "h"), ("E-01", "c"), GOLD, X["OILh"], X["C2"])
    for c in cols:
        t = {"OILc": "Oil in\nWHRU", "OILh": "Oil in\nE-01"}.get(c, c)
        ax.text(X[c], top, t, ha="center", va="center", fontsize=8 if len(t) < 4 else 7, fontweight=600, color=RED if c.startswith("H") or c == "OILh" else BLUE, linespacing=1.0)
    ax.set_xlim(-2.1, xr + 4.2); ax.set_ylim(-0.2, nI + 1.5); ax.axis("off")
    hx = [swatch(COL[k], k + {"E-01": " and WHRU, through the oil", "E-02": ", existing", "E-03": ", new", "E-04": ", existing"}[k]) for k in COL] + [swatch(PAIR, "Air cooler"), swatch(PFIRE, "Fired heater"), swatch(GREY, "Exhaust to stack")]
    ax.legend(handles=hx, loc="upper center", bbox_to_anchor=(0.5, 0.01), ncol=4)
    save(fig, "fig_intervals")


# ------------------------------------------------------------------ grid diagram with temperatures
@figure
def fig_grid():
    ut = D["s2"]["utils"]; hot = ["H6", "H5", "H2", "H1", "H3", "H4"]; cold = ["C4", "C2", "C3", "C1", "C5"]
    rows = hot + cold; Y = {s: -i * 1.0 - (0.35 if s in cold else 0) for i, s in enumerate(rows)}
    x0, x1 = 3.6, 12.4
    fig, ax = plt.subplots(figsize=(W, 4.55))
    for s in rows:
        st = S[s]; hotrow = st["type"] == "hot"; c = RED if hotrow else BLUE
        ax.plot([x0, x1], [Y[s]] * 2, color=c, lw=1.8, ls=(0, (6, 3)) if st["soft"] else "-", zorder=1)
        tip = (x1, x1 + 0.3) if hotrow else (x0, x0 - 0.3)
        ax.annotate("", xy=(tip[1], Y[s]), xytext=(tip[0], Y[s]), arrowprops=dict(arrowstyle="-|>", color=c, lw=1.8, mutation_scale=9, shrinkA=0, shrinkB=0))
        ax.text(x0 + 0.05, Y[s] + 0.1, f"{st['ts' if hotrow else 'tt']:g}", ha="left", va="bottom", fontsize=7, color=MUTE)
        ax.text(x1 + 0.38, Y[s] + (0.0 if hotrow else 0.0), f"{st['tt' if hotrow else 'ts']:g}", ha="left", va="center", fontsize=7, color=MUTE)
        ax.text(0.0, Y[s], s, ha="left", va="center", fontsize=8.5, fontweight=600, color=c)
        ax.text(0.55, Y[s], f"{NAME[s]}\nCP {st['cp']:,.1f} kW/K", ha="left", va="center", fontsize=7, linespacing=1.15)
    ax.plot([0, x1 + 1.0], [(Y["H4"] + Y["C4"]) / 2] * 2, color=LINE, lw=0.8)
    xs = {"E-01": 5.7, "E-04": 7.65, "E-02": 9.15, "E-03": 10.5}
    for u in D["s2"]["units"]:
        x = xs[u["id"]]; y1, y2 = Y[u["hot"]], Y[u["cold"]]; new = u["status"].startswith("New")
        ax.plot([x, x], [y1, y2], color=INK, lw=0.9, zorder=2, ls=(0, (2, 2)) if u["viaLoop"] else "-")
        for yy in (y1, y2):
            ax.plot([x], [yy], "o", ms=9.5, mfc=GOLD if new else "white", mec=INK, mew=1.0, zorder=3)
        ax.text(x + 0.25, y1 + 0.12, "WHRU" if u["viaLoop"] else u["id"], ha="left", va="bottom", fontsize=8, fontweight=600)
        ax.text(x + 0.25, y2 + 0.12, f"{u['duty'] / 1000:.2f} MW", ha="left", va="bottom", fontsize=7.5)
        if u["viaLoop"]:
            ax.text(x + 1.12, y2 + 0.12, u["id"], ha="left", va="bottom", fontsize=8, fontweight=600)
        ax.text(x - 0.25, y1 + 0.12, f"{u['hi']:.0f} → {u['ho']:.0f}", ha="right", va="bottom", fontsize=7, color=INK)
        ax.text(x - 0.25, y2 + 0.12, "boils at 121" if u["boiling"] else f"{u['ci']:.0f} → {u['co']:.0f}", ha="right", va="bottom", fontsize=7, color=INK)
        if u["viaLoop"]:
            ax.text(x, (y1 + Y["H4"]) / 2 - 0.5, f"hot oil\n{L['supply']:.0f} → {L['ret']:.0f} °C", ha="center", va="center", fontsize=7, linespacing=1.1, bbox=dict(boxstyle="square,pad=0.25", fc="white", ec=ORANGE, lw=0.8), zorder=4)
    for q in ut:
        s, x, heater = q["stream"], 4.55 if q["type"] == "heater" else 11.75, q["type"] == "heater"; col = RED if heater else BLUE
        ax.plot([x], [Y[s]], "o", ms=9.5, mfc="white", mec=col, mew=1.2, zorder=3)
        ax.text(x, Y[s] - 0.012, "F" if heater else "A", ha="center", va="center", fontsize=6.5, color=col, fontweight=600, zorder=4)
        ax.text(x + (0.25 if heater else 0.1), Y[s] + (0.12 if heater else 0.2), f"{q['id']}  {q['duty'] / 1000:.2f}", ha="left" if heater else "center", va="bottom", fontsize=7, color=MUTE)
    ax.text(x1 + 0.3, Y["H6"] + 0.2, f"to stack at {L['exhaustOut']:.0f}", ha="right", va="bottom", fontsize=7, color=MUTE)
    ax.set_xlim(-0.05, 13.35); ax.set_ylim(Y["C5"] - 0.55, 0.6); ax.axis("off")
    ax.legend(handles=[Line2D([], [], marker="o", ls="", ms=7, mfc=GOLD, mec=INK, label="New exchanger"), Line2D([], [], marker="o", ls="", ms=7, mfc="white", mec=INK, label="Existing exchanger"),
                       Line2D([], [], marker="o", ls="", ms=7, mfc="white", mec=RED, label="F, fired heater, MW"), Line2D([], [], marker="o", ls="", ms=7, mfc="white", mec=BLUE, label="A, air cooler, MW")], loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=4)
    save(fig, "fig_grid")


# ------------------------------------------------------------------ T-Q profile of each exchanger
@figure
def fig_tq():
    fig, axs = plt.subplots(2, 3, figsize=(W, 3.7), gridspec_kw=dict(hspace=0.62, wspace=0.34)); axs = axs.ravel()

    def one(ax, title, q, hi, ho, ci, co, req):
        ax.plot([0, q / 1000], [hi, ho], color=RED, lw=2); ax.plot([0, q / 1000], [co, ci], color=BLUE, lw=2)
        for k, (xq, th, tc) in enumerate(((0, hi, co), (q / 1000, ho, ci))):
            ax.annotate("", xy=(xq, tc), xytext=(xq, th), arrowprops=dict(arrowstyle="<->", color=MUTE, lw=0.7, shrinkA=0, shrinkB=0, mutation_scale=7))
            ax.text(xq + (0.03 if k == 0 else -0.03) * q / 1000, (th + tc) / 2, f"{th - tc:.0f}", ha="left" if k == 0 else "right", va="center", fontsize=7.5, bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none"))
        head(ax, title); ax.set_xlabel("Duty, MW", fontsize=7.5, labelpad=1); ax.margins(x=0.04, y=0.12)
        ax.text(1.0, 0.99, f"needs {req}", transform=ax.transAxes, ha="right", va="top", fontsize=7, color=MUTE)
    e = U["E-01"]
    one(axs[0], "WHRU, exhaust to oil", L["Q"], L["exhaustIn"], L["exhaustOut"], L["ret"], L["supply"], 30)
    one(axs[1], "E-01, oil to amine", e["duty"], L["supply"], L["ret"], 121, 121, 10)
    for ax, k, t in ((axs[2], "E-03", "E-03, gas to gas"), (axs[3], "E-02", "E-02, lean to rich amine"), (axs[4], "E-04", "E-04, lean to rich glycol")):
        u = U[k]; one(ax, t, u["duty"], u["hi"], u["ho"], u["ci"], u["co"], 10)
    for i in (0, 3): axs[i].set_ylabel("Temperature, °C", fontsize=7.5)
    axs[5].axis("off")
    axs[5].legend(handles=[Line2D([], [], color=RED, lw=2, label="Hot stream"), Line2D([], [], color=BLUE, lw=2, label="Cold stream"), Line2D([], [], color=MUTE, lw=0.7, label="Approach at each end, °C")], loc="center left", bbox_to_anchor=(-0.1, 0.55), labelspacing=0.9, fontsize=8)
    save(fig, "fig_tq")


# ------------------------------------------------------------------ sizing
@figure
def fig_sizing():
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.35), gridspec_kw=dict(width_ratios=[1, 1.05], wspace=0.26))
    R = H["resist"]; parts = [("hot", "Hot film", RED), ("foulHot", "Hot fouling", PALE_RED), ("foulCold", "Cold fouling", PALE_BLUE), ("cold", "Cold film", BLUE)]
    for i, r in enumerate(R):
        y = len(R) - 1 - i; x, tot = 0, sum(r[k] for k, _, _ in parts)
        for k, _, c in parts:
            v = 100 * r[k] / tot; a.barh(y, v, left=x, height=0.6, color=c, ec="white", lw=1.0)
            if v >= 12: a.text(x + v / 2, y, f"{v:.0f}", ha="center", va="center", fontsize=7.5, color="white" if c in (RED, BLUE) else INK)
            x += v
        a.text(102, y, f"{r['ud'] * 1000:.0f}", va="center", fontsize=7.5)
    a.text(102, len(R) - 0.42, "U, W/m²K", fontsize=7, color=MUTE, va="bottom", ha="left"); a.set_yticks(range(len(R))); a.set_yticklabels([r["id"] for r in R][::-1], fontsize=8, fontweight=600); bars_only(a)
    a.set_xlim(0, 121); a.set_ylim(-0.5, len(R) - 0.1); head(a, "(a) Share of the resistance to heat transfer, %")
    a.legend(handles=[swatch(c, n) for _, n, c in parts], ncol=2, loc="upper left", bbox_to_anchor=(-0.02, 0.02))
    ids = ["E-01", "E-02", "E-03", "E-04"]
    for i, k in enumerate(ids):
        u = U[k]; y = len(ids) - 1 - i
        b.barh(y, u["aInst"], height=0.6, color="#dfe0db"); b.text(u["aInst"] + 8, y, f"{u['aInst']:.0f}", va="center", fontsize=7.5)
        b.plot([u["aReq"]], [y + 0.12], "o", ms=5.5, color=BLUE, mec="white", mew=0.8, zorder=4); b.plot([u["aRated"]], [y - 0.12], "D", ms=4.8, color=ORANGE, mec="white", mew=0.8, zorder=4)
    b.set_yticks(range(4)); b.set_yticklabels(ids[::-1], fontsize=8, fontweight=600); b.tick_params(axis="y", length=0, colors=INK); b.spines["left"].set_visible(False)
    b.set_xlim(0, 620); b.set_ylim(-0.55, 3.55); b.set_xlabel("Area, m²"); grid(b, "x"); head(b, "(b) Area needed and installed")
    b.legend(handles=[swatch("#dfe0db", "Installed"), Line2D([], [], marker="o", ls="", ms=5.5, color=BLUE, label="Needed, design U"), Line2D([], [], marker="D", ls="", ms=4.8, color=ORANGE, label="Needed, calculated U")], ncol=3, loc="upper left", bbox_to_anchor=(-0.12, -0.24), columnspacing=0.9)
    save(fig, "fig_sizing")


# ------------------------------------------------------------------ hot-oil loop
@figure
def fig_loop():
    sys.path.insert(0, str(HERE.parent / "cad" / "system"))
    from draw_pfd import oil_pressures
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.6), gridspec_kw=dict(width_ratios=[1, 1.45], wspace=0.24))
    f = [p for p in H["flux"] if p[0] <= 190]; lim = 25.2
    a.plot([p[0] for p in f], [p[1] for p in f], color=BLUE, lw=2); a.axhline(lim, color=RED, lw=1, ls=(0, (4, 2))); a.text(140.5, lim + 0.9, f"Limit {lim} kW/m²", fontsize=7.5, va="bottom")
    q = L["users"][0]["flux"]; a.plot([L["supply"]], [q], "o", color=BLUE, ms=6.5, mec="white", mew=1.2, zorder=5)
    a.annotate(f"{L['supply']:g} °C,\n{q:.1f} kW/m²", xy=(L["supply"], q), xytext=(168, 14), fontsize=7.5, va="center", arrowprops=dict(arrowstyle="-", color=MUTE, lw=0.7, shrinkB=3))
    a.set_xlim(140, 190); a.set_yticks([0, 10, 20, 30, 40]); a.set_ylim(0, 42); a.set_xlabel("Oil supply temperature, °C"); a.set_ylabel("Peak heat flux, kW/m²"); grid(a); head(a, "(a) Reboiler heat flux")
    p = oil_pressures()
    pts = [("Pump\nsuction", p["suction"]), ("Pump\ndischarge", p["disch"]), ("WHRU\nin", p["whru_in"]), ("WHRU\nout", p["whru_out"]), ("TV-102\nin", p["tv_in"]), ("E-01\nin", p["e_in"]), ("E-01\nout", p["e_out"]), ("Tank\ntee", p["header"])]
    y = [v for _, v in pts]
    b.plot(range(len(pts)), y, color=BLUE, lw=2, marker="o", ms=5, mec="white", mew=1)
    for i, v in enumerate(y):
        side = i in (0, 1, 2); b.text(i + (0.15 if side else 0.08), v + (-3 if i == 0 else 4 if side else 13), f"{v:.0f}", ha="left" if side else "center", va="center" if side else "bottom", fontsize=7.5)
    b.set_xticks(range(len(pts))); b.set_xticklabels([n for n, _ in pts], fontsize=7, linespacing=1.0); b.set_xlim(-0.45, len(pts) - 0.55); b.set_ylim(0, 460); b.set_ylabel("Pressure, kPag"); grid(b); head(b, "(b) Pressure around the loop at design flow")
    save(fig, "fig_loop")


# ------------------------------------------------------------------ WHRU coil
@figure
def fig_coil():
    t = D["coil"]["table"]; G = [r["G"] for r in t]; now = next(r for r in t if r["G"] == D["coil"]["G"])
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.0), gridspec_kw=dict(wspace=0.24))
    for ax, k, ttl in ((a, "area", "(a) Finned surface, m²"), (b, "dp", "(b) Exhaust pressure drop with ducts, kPa")):
        ax.plot(G, [r[k] for r in t], color=BLUE, lw=2, marker="o", ms=4.5, mec="white", mew=1); ax.plot([now["G"]], [now[k]], "o", color=ORANGE, ms=7.5, mec="white", mew=1.2, zorder=5)
        ax.set_xlabel("Gas mass velocity, kg/m²·s"); ax.set_xticks(G); grid(ax); head(ax, ttl)
    for r in t:
        a.text(r["G"] + 0.1, r["area"] + (105 if r is now else 75), f"{r['rows']} rows", ha="left" if r["G"] < 10 else "center", fontsize=7, color=INK if r is now else MUTE); b.text(r["G"] + (-0.15 if r["G"] > 4 else 0.1), r["dp"] + 0.13, f"{r['dp']:.2f}", ha="right" if r["G"] > 4 else "left", fontsize=7, color=INK if r is now else MUTE)
    a.set_ylim(0, 1600); b.set_ylim(0, 3.1); a.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
    a.annotate(f"Design: {now['area']:,.0f} m²", xy=(now["G"], now["area"]), xytext=(8, 620), fontsize=7.5, ha="center", arrowprops=dict(arrowstyle="-", color=MUTE, lw=0.7, shrinkB=4))
    save(fig, "fig_coil")


# ------------------------------------------------------------------ operability
@figure
def fig_bypass():
    C = H["bypassCases"]; keys = [("E-01", "E-01, oil bypass"), ("E-02", "E-02"), ("E-03", "E-03"), ("E-04", "E-04"), ("damper", "Exhaust diverter")]
    fig, axs = plt.subplots(1, 5, figsize=(W, 1.75), sharey=True, gridspec_kw=dict(wspace=0.12))
    for ax, (k, t) in zip(axs, keys):
        for clean, c, m in ((False, INK, "o"), (True, BLUE, "D")):
            r = sorted([x for x in C if x["clean"] is clean], key=lambda x: x["f"]); ax.plot([x["f"] * 100 for x in r], [x[k] * 100 for x in r], color=c, lw=1.8, marker=m, ms=4.2, mec="white", mew=0.8)
        ax.set_xticks([50, 75, 100]); ax.set_xlim(44, 106); ax.set_ylim(-2, 58); grid(ax); ax.set_title(t, fontsize=8, loc="left", fontweight=600, pad=5)
        if ax is not axs[0]: ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
    axs[0].set_ylabel("Flow bypassed, %"); axs[2].set_xlabel("Throughput, %")
    fig.legend(handles=[Line2D([], [], color=INK, lw=1.8, marker="o", ms=4.2, label="End of run, fouled"), Line2D([], [], color=BLUE, lw=1.8, marker="D", ms=4.2, label="Clean")], loc="lower center", bbox_to_anchor=(0.5, -0.29), ncol=2)
    save(fig, "fig_bypass")


@figure
def fig_trip():
    fig, ax = plt.subplots(figsize=(5.6, 2.15)); st = {"pilot": (BLUE, "-"), "minfire": (GREEN, "-"), "cold": (RED, "-")}
    for t in D["trip"]:
        c, ls = st[t["mode"]]; ax.plot([p[0] / 60 for p in t["series"]], [p[1] * 100 for p in t["series"]], color=c, lw=2, ls=ls, label=t["label"])
        m = min(t["series"], key=lambda p: p[1])
        if t["mode"] != "minfire":
            ax.plot([m[0] / 60], [m[1] * 100], "o", color=c, ms=5, mec="white", mew=1, zorder=5); ax.annotate(f"{m[1] * 100:.0f} %", xy=(m[0] / 60, m[1] * 100), xytext=(6, -8), textcoords="offset points", fontsize=7.5)
    ax.set_ylim(0, 108); ax.set_xlim(0, 30); ax.set_yticks([0, 25, 50, 75, 100]); ax.set_xlabel("Minutes after both turbines trip"); ax.set_ylabel("Reboiler duty, %"); grid(ax)
    ax.legend(ncol=1, loc="lower right", bbox_to_anchor=(1.0, 0.03), title="Backup burner", title_fontsize=7.5, alignment="left", frameon=True, facecolor="white", edgecolor="white", framealpha=1)
    save(fig, "fig_trip", 5.4)


@figure
def fig_exergy():
    X = D["exergy"]; fig, ax = plt.subplots(figsize=(W, 1.75))
    parts = [("fired", "Fired heaters", RED), ("rec", "Recovery exchangers", BLUE), ("loop", "WHRU, oil and E-01", GOLD), ("air", "Air coolers and fans", GREEN), ("stack", "Exhaust to stack", GREY)]
    lab = {"A": "Today", "S4": "S4", "S1": "S1", "S2": "S2"}
    for i, x in enumerate(X):
        left, yy = 0, len(X) - 1 - i
        for k, _, c in parts:
            v = x["parts"].get(k, 0) / 1000
            if v < 0.005: continue
            ax.barh(yy, v, left=left, color=c, height=0.62, ec="white", lw=1.0)
            if v > 0.75: ax.text(left + v / 2, yy, f"{v:.2f}", ha="center", va="center", fontsize=7.5, color="white" if c in (RED, BLUE, GREEN) else INK)
            left += v
        ax.text(left + 0.12, yy, f"{x['lost'] / 1000:.2f} MW lost, ψ {x['psi'] * 100:.1f} %", va="center", fontsize=7.5)
    ax.set_yticks(range(len(X))); ax.set_yticklabels([lab[x["id"]] for x in X][::-1], fontsize=8, fontweight=600); bars_only(ax); ax.set_xlim(0, 20.4)
    ax.legend(handles=[swatch(c, n) for _, n, c in parts], ncol=5, loc="upper left", bbox_to_anchor=(-0.01, 0.02), columnspacing=1.0)
    save(fig, "fig_exergy")


# ------------------------------------------------------------------ economics
@figure
def fig_costs():
    k = H["capital"]; o = H["opex"]
    rows = [("WHRU", k["whru"]), ("E-01, two shells", k["reboiler"]), ("Oil pumps", k["pump"]), ("Piping, tank, oil, controls", k["allowance"]), ("E-03", k["e03"]), ("Retrofit installation, 30 %", k["install"]), ("Contingency, 20 %", k["contingency"])]
    assert abs(sum(v for _, v in rows) - k["total"]) < 1
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.5), gridspec_kw=dict(width_ratios=[1.15, 1], wspace=0.22)); x = 0
    for i, (n, v) in enumerate(rows):
        a.barh(i, v / 1e6, left=x / 1e6, height=0.62, color=GREY if n.startswith(("Retro", "Conting")) else BLUE); a.text((x + v) / 1e6 + 0.05, i, f"{v / 1e6:.2f}", va="center", fontsize=7.5)
        if i < len(rows): a.plot([(x + v) / 1e6] * 2, [i + 0.31, i + 0.69], color=MUTE, lw=0.6)
        x += v
    a.barh(len(rows), x / 1e6, height=0.62, color=INK); a.text(x / 1e6 + 0.05, len(rows), f"{x / 1e6:.2f}", va="center", fontsize=7.5, fontweight=600)
    a.set_yticks(range(len(rows) + 1)); a.set_yticklabels([n for n, _ in rows] + ["Installed cost"]); a.invert_yaxis(); bars_only(a); a.set_xlim(0, 4.2); head(a, "(a) Capital cost of S2, $M")
    parts = [("carbon", "Carbon", INK), ("fuel", "Fuel", RED), ("power", "Power", GOLD), ("om", "Maintenance", GREY)]
    for i, (n, d) in enumerate((("Today", o["today"]), ("With S2", o["s2"]))):
        y = 0; tot = 0
        for p, _, c in parts:
            v = d[p] / 1e6
            if v <= 0: continue
            b.bar(i, v, bottom=y, width=0.5, color=c, ec="white", lw=1.0)
            if v > 0.12: b.text(i, y + v / 2, f"{v:.2f}", ha="center", va="center", fontsize=7.5, color="white" if c in (INK, RED) else INK)
            y += v; tot += v
        b.text(i, y + 0.04, f"{tot:.2f}", ha="center", va="bottom", fontsize=8, fontweight=600)
    b.set_xticks([0, 1]); b.set_xticklabels(["Today", "With S2"], fontsize=8, fontweight=600, color=INK); b.set_yticks([]); b.spines["left"].set_visible(False); b.tick_params(axis="x", length=0); b.set_xlim(-0.45, 2.2); b.set_ylim(0, 2.15)
    head(b, "(b) Operating cost, year 1, $M/yr"); b.legend(handles=[swatch(c, n) for _, n, c in parts][::-1], loc="center right", bbox_to_anchor=(1.03, 0.5), labelspacing=0.7)
    save(fig, "fig_costs")


@figure
def fig_value():
    n = H["npvParts"]; rows = [("Fuel\nsaved", n["fuel"]), ("Carbon\nsaved", n["carbon"]), ("Power", n["power"]), ("O&M", n["om"]), ("Tax", n["tax"]), ("Capital", n["capital"])]
    assert abs(sum(v for _, v in rows) - n["npv"]) < 1
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.45), gridspec_kw=dict(width_ratios=[1.12, 1], wspace=0.22)); x = 0
    for i, (k, v) in enumerate(rows):
        lo, hi = min(x, x + v) / 1e6, max(x, x + v) / 1e6; a.bar(i, hi - lo, bottom=lo, width=0.62, color=BLUE if v > 0 else RED)
        a.text(i, hi + 0.25, f"{v / 1e6:+.2f}".replace("-", "−"), ha="center", va="bottom", fontsize=7.5); a.plot([i + 0.31, i + 0.69], [(x + v) / 1e6] * 2, color=MUTE, lw=0.6); x += v
    a.bar(len(rows), x / 1e6, width=0.62, color=INK); a.text(len(rows), x / 1e6 + 0.25, f"{x / 1e6:.2f}", ha="center", va="bottom", fontsize=8, fontweight=600)
    a.set_xticks(range(len(rows) + 1)); a.set_xticklabels([k for k, _ in rows] + ["NPV"], fontsize=7.5, color=INK, linespacing=1.0); a.tick_params(axis="x", length=0); a.set_yticks([]); a.spines["left"].set_visible(False); a.set_ylim(0, 18.6)
    head(a, "(a) What makes up the NPV of S2, $M")
    for k in ("S2", "S4", "S1"):
        y = [v / 1e6 for v in H["cash"][k]["disc"]]; b.plot(range(len(y)), y, color=OPT[k], lw=2); b.text(len(y) - 0.7, y[-1] + {"S4": 0.25, "S1": -0.15}.get(k, 0), f"{k}  {y[-1]:.2f}", va="center", fontsize=7.5)
    b.plot([0, 20], [0, 0], color=MUTE, lw=0.8, zorder=1); b.set_xlim(0, 25.5); b.set_xticks([0, 5, 10, 15, 20]); b.set_ylim(-4.6, 10); b.yaxis.set_major_formatter(lambda v, _: f"{v:g}".replace("-", "−")); b.set_xlabel("Year"); grid(b); head(b, "(b) Cumulative discounted cash flow, $M")
    save(fig, "fig_value")


@figure
def fig_sens():
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.45), gridspec_kw=dict(width_ratios=[1.2, 1], wspace=0.24)); T = H["tornado"]; base = H["npvParts"]["npv"] / 1e6
    for i, t in enumerate(T):
        for v, l, c, s in ((t["lo"] / 1e6, t["loLab"], RED, -1), (t["hi"] / 1e6, t["hiLab"], BLUE, 1)):
            if abs(v - base) > 0.005: a.barh(i, v - base, left=base, height=0.56, color=c)
            a.text(v + 0.12 * s, i, l, ha="right" if s < 0 else "left", va="center", fontsize=7)
    a.axvline(base, color=INK, lw=0.9); a.set_yticks(range(len(T))); a.set_yticklabels(["Realized carbon\nvalue" if t["lab"].startswith("Realized") else t["lab"] for t in T], linespacing=1.0); a.invert_yaxis(); a.tick_params(axis="y", length=0, colors=INK); a.spines["left"].set_visible(False)
    a.set_xlim(-0.6, 13.2); a.set_xticks([0, 4, 8, 12]); a.set_xlabel("NPV of S2, $M"); grid(a, "x"); head(a, f"(a) One input at a time, base {base:.2f}")
    for c, k in zip(("#9dbbd9", BLUE, "#1d456d"), H["carbonLines"]):
        x = [p[0] for p in k["npv"]]; y = [p[1] / 1e6 for p in k["npv"]]; b.plot(x, y, color=c, lw=2); b.text(102, y[-1], f"${k['gas']:.2f}/GJ", va="center", fontsize=7.5)
    b.axhline(0, color=MUTE, lw=0.8); b.set_xlim(0, 128); b.set_xticks([0, 25, 50, 75, 100]); b.set_ylim(-3, 12); b.yaxis.set_major_formatter(lambda v, _: f"{v:g}".replace("-", "−")); b.set_xlabel("Share of the TIER price realized, %"); grid(b); head(b, "(b) NPV of S2 by gas price, $M")
    save(fig, "fig_sens")


@figure
def fig_risk():
    o = next(x for x in D["options"] if x["id"] == "S2"); o100 = next(x for x in D["options100"] if x["id"] == "S2"); mc = D["mc"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.3), gridspec_kw=dict(width_ratios=[1.15, 1], wspace=0.72)); v = [x / 1e6 for x in D["mcNpv"]]
    a.hist(v, bins=36, color=BLUE, edgecolor="white", lw=0.5); top = a.get_ylim()[1] * 1.2; a.set_ylim(0, top)
    for k, t in (("p10", "P10"), ("p50", "P50"), ("p90", "P90")):
        x = mc[k] / 1e6; a.plot([x, x], [0, top * 0.86], color=INK, lw=0.9, ls="-" if k == "p50" else (0, (3, 2))); a.text(x, top * 0.88, f"{t}\n{x:.2f}", ha="center", va="bottom", fontsize=7.5, linespacing=1.05)
    a.set_yticks([]); a.spines["left"].set_visible(False); a.set_xlabel("NPV of S2, $M"); a.xaxis.set_major_formatter(lambda v, _: f"{v:g}".replace("-", "−")); head(a, f"(a) {mc['n']:,} Monte Carlo runs")
    rows = [("Base case", o["npv"]), ("Inlet heater all year", o100["npv"]), ("Gas and carbon prices halved", o["low"]), ("No carbon value", o["noCarbon"]), ("No carbon value, capital doubled", o["cap2"])]
    for i, (n, x) in enumerate(rows):
        x /= 1e6; b.barh(i, x, height=0.58, color=BLUE if x > 0 else RED); b.text(max(x, 0) + 0.15, i, f"{x:.2f}".replace("-", "−"), va="center", fontsize=7.5)
    b.axvline(0, color=MUTE, lw=0.8); b.set_yticks(range(len(rows))); b.set_yticklabels([n for n, _ in rows]); b.invert_yaxis(); bars_only(b); b.set_xlim(-4.2, 11); head(b, "(b) Stress cases, NPV of S2, $M")
    save(fig, "fig_risk")


@figure
def fig_cases():
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.85), gridspec_kw=dict(width_ratios=[1, 1.1], wspace=0.62)); Z = H["sizes"]
    for k in ("S2", "S4", "S1"):
        a.plot([z["size"] for z in Z], [z[k] / 1e6 for z in Z], color=OPT[k], lw=2); a.text(255, Z[-1][k] / 1e6, k, va="center", fontsize=8, fontweight=600)
    a.axvline(100, color=MUTE, lw=0.8, ls=(0, (3, 2))); a.text(97, 21.4, "This plant", fontsize=7, color=MUTE, ha="right", va="top"); a.axhline(0, color=MUTE, lw=0.8)
    a.set_xlim(0, 262); a.set_xticks([0, 50, 100, 150, 200, 250]); a.set_ylim(-0.8, 22.5); a.set_xlabel("Raw gas, MMscf/d"); grid(a); head(a, "(a) NPV by plant size, $M")
    R = D["robust"]
    for i, r in enumerate(R):
        v = {"S2": r["s2"] / 1e6, "S4": r["s4"] / 1e6, "S1": r["s1"] / 1e6}; b.plot([min(v.values()), max(v.values())], [i, i], color=LINE, lw=1.2, zorder=1)
        for k, m in (("S1", "s"), ("S4", "D"), ("S2", "o")): b.plot([v[k]], [i], m, color=OPT[k], ms=5.2 if k == "S2" else 4.4, mec="white", mew=0.7, zorder=3)
    b.axvline(0, color=MUTE, lw=0.8); b.set_yticks(range(len(R))); b.set_yticklabels([{"Kick-off": "This plant"}.get(r["lab"], r["lab"].replace("$1.50 and carbon 50 %", "$1.50, carbon 50 %")) for r in R], fontsize=7.5); b.invert_yaxis(); b.tick_params(axis="y", length=0, colors=INK); b.spines["left"].set_visible(False)
    b.set_xlim(-1.2, 13.4); b.set_xticks([0, 4, 8, 12]); b.set_xlabel("NPV, $M"); grid(b, "x"); head(b, "(b) Plant and price cases")
    b.legend(handles=[Line2D([], [], marker=m, ls="", ms=5, color=OPT[k], label=k) for k, m in (("S2", "o"), ("S4", "D"), ("S1", "s"))], ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.19), handletextpad=0.2)
    save(fig, "fig_cases")


# ------------------------------------------------------------------ plan
@figure
def fig_plan():
    d = lambda m, x: dt.date(2027, m, x)
    rows = [("Design", [("Aspen HYSYS model of the amine unit, TEG unit and compressors", d(1, 6), d(1, 29)), ("Data sheets of the existing exchangers E-02 and E-04", d(1, 6), d(1, 22)), ("S2 combined with S4, loop and coil resized", d(1, 18), d(1, 29)),
                        ("Network refined with the stage-wise model", d(1, 25), d(2, 19)), ("Exchangers and oil loop rated in the simulation", d(2, 1), d(2, 19)), ("WHRU quote, turbine back-pressure limit, Class 4 estimate", d(2, 8), d(3, 5)), ("HAZOP-style review of the oil loop and WHRU", d(2, 22), d(3, 5))]),
            ("Software", [("Testing against the simulation, then code freeze on March 12", d(2, 22), d(3, 12))]),
            ("Reporting", [("Symposium poster", d(3, 1), d(3, 19)), ("Oral presentation", d(3, 15), d(3, 31)), ("Final report and user guide, due April 7", d(3, 15), d(4, 7))])]
    fig, ax = plt.subplots(figsize=(W, 2.75)); y = 0; ticks = []
    for (g, ts), c in zip(rows, (BLUE, GOLD, GREEN)):
        for n, s, e in ts:
            ax.barh(y, (e - s).days + 1, left=mdates.date2num(s), height=0.56, color=c); ticks.append((y, n)); y += 1
        y += 0.35
    ax.set_yticks([a for a, _ in ticks]); ax.set_yticklabels([b for _, b in ticks]); ax.invert_yaxis(); ax.tick_params(axis="y", length=0, colors=INK); ax.spines["left"].set_visible(False); ax.spines["bottom"].set_visible(False)
    ax.set_xlim(mdates.date2num(d(1, 4)), mdates.date2num(d(4, 10))); ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.set_xticks([mdates.date2num(d(m, 1)) for m in (2, 3, 4)], minor=False); ax.xaxis.tick_top(); ax.tick_params(axis="x", length=0)
    ax.set_xticklabels([]); grid(ax, "x")
    for m, a_, b_ in (("January", d(1, 4), d(2, 1)), ("February", d(2, 1), d(3, 1)), ("March", d(3, 1), d(4, 1)), ("April", d(4, 1), d(4, 10))):
        ax.text((mdates.date2num(a_) + mdates.date2num(b_)) / 2, -0.75, m, ha="center", va="center", fontsize=7.5, color=MUTE)
    ax.legend(handles=[swatch(c, g) for (g, _), c in zip(rows, (BLUE, GOLD, GREEN))], ncol=3, loc="upper left", bbox_to_anchor=(-0.01, 0.01))
    save(fig, "fig_plan")


only = sys.argv[3:]
for name, fn in ALL.items():
    if not only or name in only:
        fn()
print("wrote", len(only) or len(ALL), "figures to", OUT)
