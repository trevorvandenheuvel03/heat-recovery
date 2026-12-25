"""HR-PID-01 hot-oil system and HR-PID-02 inlet gas preheater tie-in."""
import json
import os
import sys

import plant as P
from schem import NEW, OLD, Schem

B = P.B
D = json.load(open(os.path.join(P.HERE, "design.json")))
DATE = "24 Dec 2026"
HS, HR, AM, GAS, EXH, N2 = "PIPE-HOT-OIL-SUPPLY", "PIPE-HOT-OIL-RETURN", "PIPE-AMINE", "PIPE-GAS", "EXHAUST", "NITROGEN"
W = 50


def bleed(s, x, y, dx=0, dy=-1, n=6, l=NEW, label=None):
    """Small drain, vent or bleed with its own valve."""
    s.line(l, x, y, x + dx * n, y + dy * n, lineweight=18)
    s.bow(l, x + dx * (n * 0.55), y + dy * (n * 0.55), dy != 0, 1.5)
    if label:
        s.text(x + dx * (n + 1) + (1 if dx == 0 else 0), y + dy * (n + 1) - (2 if dy < 0 else 0), 1.8, label, 0 if dx >= 0 else 2)


def pid_oil(path):
    s = Schem("HR-PID-01", "Hot-oil system", "Piping and instrumentation diagram", DATE)
    # ------------------------------------------------ exhaust and WHRU
    yE = 520
    for y, t, n, hv in ((540, "TP-08", "INLET COMP. TURBINE", "DM-02A"), (500, "TP-09", "SALES COMP. TURBINE", "DM-02B")):
        s.ref(28, y, 44, [n], True)
        s.pipe(EXH, [(76, y), (112, y), (112, yE)])
        s.hexa(83, y + 8, t)
        s.erase(94, y - 5, 98, y + 5)
        s.rect(NEW, 94, y - 5, 98, y + 5, lineweight=25)
        s.line(NEW, 96, y + 5, 96, y + 9, lineweight=25)
        s.text(96, y - 9, 2.2, hv, 1)
    s.pipe(EXH, [(112, yE), (142, yE)], True)
    s.erase(142, yE - 10, 162, yE + 10)
    s.rect(EXH, 142, yE - 10, 162, yE + 10)
    s.line(EXH, 159, yE + 7, 145, yE + 8, lineweight=70)
    s.rect(EXH, 146, yE + 10, 158, 574)
    s.text(152, 577, 2.4, "BYPASS STACK", 1)
    s.text(140, yE + 14, 3.0, "DM-01", 2)
    s.pipe(EXH, [(162, yE), (185, yE)], True)
    s.poly(NEW, [(185, yE - 10), (197, yE - 22), (283, yE - 22), (295, yE - 10), (295, yE + 10), (283, yE + 22), (197, yE + 22), (185, yE + 10)], True)
    n = 11
    for i in range(n):
        x = 207 + i * 6.6
        s.line(NEW, x, yE - 16, x, yE + 16, lineweight=35)
        if i < n - 1:
            s.arc(NEW, x + 3.3, yE + (16 if i % 2 == 0 else -16), 3.3, 0 if i % 2 == 0 else 180, 180 if i % 2 == 0 else 360, lineweight=35)
    xh, xc = 207, 207 + 6.6 * (n - 1)
    s.text(200, yE + 31, 3.5, "WHRU")
    s.text(200, yE + 25.5, 2.2, f"{B['loop']['Q']:,.0f} kW, 27 CIRCUITS x 10 ROWS")
    s.pipe(EXH, [(295, yE), (330, yE)], True)
    s.rect(EXH, 330, yE - 10, 342, 574)
    s.text(336, 577, 2.4, "MAIN STACK", 1)
    # exhaust instruments
    s.tap([(124, yE), (124, 556)])
    s.inst(124, 560.4, "TI", "110", True)
    s.tap([(312, yE), (312, 545)])
    s.inst(312, 549.4, "TT", "112")
    s.signal([(316.4, 549.4), (357.6, 549.4)])
    s.inst(362, 549.4, "TIA", "112", True)
    s.text(368, 551, 1.9, "H 300 °C")
    s.signal([(362, 545), (362, 536.8)])
    s.inst(362, 532, "I", "1", False, sis=True)
    s.text(368.5, 531, 1.9, "HH 320 °C")
    s.tap([(180, yE), (180, 492.4), (235.4, 492.4)])
    s.tap([(304, yE), (304, 492.4), (244.2, 492.4)])
    s.inst(239.8, 492.4, "PDI", "113", True)
    s.text(278, 488, 1.9, "H 1.0 kPa: CLEAN COIL")
    s.pipe(N2, [(283, 562), (283, yE + 22)], True, w=25)
    s.gate(283, 553, True, NEW, closed=True)
    s.text(286.5, 560.5, 2.0, "SNUFFING NITROGEN")
    # ------------------------------------------------ supply
    s.pipe(HS, [(xh, yE - 16), (xh, 300), (165, 300), (165, 208), (139, 208), (139, 199)], True, w=W)
    s.gate(xh, 468, True, note="HV-101")
    s.pipe(HS, [(165, 268), (139, 268), (139, 259)], True, w=W)
    s.lineno(xh, 402, "HO-101  NPS 12  CL150  75 mm", True)
    s.tap([(xh, 478), (222, 478)])
    o = s.psv(222, 478)
    s.pipe(HR, [(o[0], o[1]), (232, o[1])], True, w=18)
    s.text(233.5, 481.2, 1.9, "TO TK-01")
    s.text(226, 474.5, 1.9, "PSV-101, 1,000 kPag")
    s.tap([(xh, 445), (184, 445)])
    s.inst(179.6, 445, "TT", "101")
    s.signal([(175.2, 445), (156.4, 445)])
    s.inst(152, 445, "TIC", "101", True)
    s.text(140, 438, 1.9, "165 °C, H 175 °C", 1)
    s.signal([(152, 449.4), (152, 492)], True)
    s.poly(NEW, [(152, yE - 10), (152, 499.5)], lineweight=25)
    s.arc(NEW, 152, 499.5, 3, 180, 360, lineweight=25)
    s.line(NEW, 149, 499.5, 155, 499.5, lineweight=25)
    s.line("INSTRUMENTS", 152, 492, 152, 496.5)
    s.text(157, 502.5, 1.9, "FAILS TO")
    s.text(157, 499.3, 1.9, "BYPASS")
    s.inst(134, 503, "ZI", "101", True)
    s.signal([(138.4, 503), (149, 503)])
    s.tap([(xh, 425), (184, 425)])
    s.inst(179.6, 425, "TT", "111")
    s.signal([(175.2, 425), (157, 425)])
    s.inst(152, 425, "I", "1", False, sis=True)
    s.text(145.5, 418, 1.9, "HH 185 °C", 2)
    s.signal([(147.2, 425), (122, 425), (122, 488), (150, 488)], True)
    # three-way valve and bypass
    q = s.three_way(xh, 340, (1, 0), NEW, (-1, 0), 3.4)
    s.text(xh + 5, 345, 3.0, "TV-102")
    s.text(xh + 5, 333.5, 1.9, "NPS 8, Kv 630")
    s.text(xh + 5, 330.5, 1.9, "FAILS TO BYPASS")
    s.reducer(xh, 350, True)
    s.reducer(xh, 326, True, big=-1)
    s.pipe(HS, [(xh + 3.4, 340), (248, 340), (248, 150)], True, w=W)
    s.globe(248, 252, True)
    s.text(251.5, 251, 1.9, "HV-108")
    s.text(251.5, 247.8, 1.9, "BALANCING")
    s.lineno(248, 292, "HO-108  NPS 8", True)
    # ------------------------------------------------ reboiler shells
    for y, t in ((250, "E-01A"), (190, "E-01B")):
        s.shell_tube(111, y, 72, 18, NEW, "right")
        s.text(117, y - 15, 3.2, t, 1)
        s.pipe(HR, [(139, y - 9), (139, y - 17), (184, y - 17)], w=W, jumps=[(165, y - 17)] if t == "E-01A" else [])
        s.gate(152, y + 18)
        s.text(152, y + 21, 1.8, "HV-102" + t[-1], 1)
        s.gate(152, y - 17, note="HV-103" + t[-1])
        s.tap([(174, y - 17), (174, y - 8)])
        s.inst(174, y - 3.6, "TI", "104" + t[-1], True)
    s.text(103, 277, 2.0, "2 x 31 in. BJS, " + f"{P.M1['duty']:,.0f} kW")
    for y, t in ((250, "A"), (190, "B")):
        s.tap([(145.5, y + 4), (150, y + 4), (150, y + 5.5)])
        o = s.psv(150, y + 5)
        s.text(151.6, y + 2.6, 1.7, "PSV-104" + t)
    s.pipe(HR, [(184, 233), (184, 150), (384, 150)], w=W)
    s.lineno(165, 285, "HO-102  NPS 10", True)
    s.lineno(184, 192, "HO-103  NPS 10", True)
    s.lineno(320, 150, "HO-104  NPS 12  CL150  75 mm")
    # ------------------------------------------------ regenerator side
    s.column(42, 165, 345, 18, OLD, 9)
    s.text(42, 153, 2.4, "AMINE REGENERATOR", 1, l=OLD)
    s.pipe(OLD, [(42, 349.5), (42, 384), (62, 384)], True)
    s.ref(62, 384, 34, ["CONDENSER AC-04"], True)
    s.tap([(42, 366), (52, 366)])
    s.inst(56.4, 366, "TT", "102")
    s.signal([(60.8, 366), (99.6, 366)])
    s.inst(104, 366, "TIC", "102", True)
    s.text(104, 372.5, 1.9, "102 °C", 1)
    s.signal([(108.4, 366), (128, 366), (128, 340), (q[0], q[1])], True)
    s.pipe(AM, [(51, 175), (60, 175), (60, 168), (95, 168), (95, 181)], True, w=W)
    s.pipe(AM, [(66, 168), (66, 230), (95, 230), (95, 241)], True, w=W)
    s.pipe(AM, [(100, 259), (100, 284), (51, 284)], True, w=W)
    s.pipe(AM, [(100, 199), (100, 214), (51, 214)], True, w=W, jumps=[(66, 214)])
    s.lineno(76, 284, "AM-103  NPS 12")
    s.lineno(83, 214, "AM-104  NPS 12")
    s.lineno(78, 168, "AM-101  NPS 6")
    s.text(97, 224.5, 2.0, "AM-102  NPS 4")
    for x, y, t in ((51, 284, "TP-02"), (51, 214, "TP-03"), (51, 175, "TP-01")):
        s.hexa(28, y, t)
        s.line("TIE-IN", 32.8, y, 51, y, lineweight=9)
    s.pipe(AM, [(74, 168), (74, 160)], w=18)
    s.bow(NEW, 74, 163.5, True, 1.6)
    s.text(76, 159.5, 1.8, "SAMPLE AND DRAIN")
    # ------------------------------------------------ pumps
    s.pipe(HR, [(384, 206), (384, 140)], w=W)
    for y, t in ((206, "A"), (140, "B")):
        s.pipe(HR, [(384, y), (471, y)], True, w=W)
        s.gate(397, y, note="HV-105" + t)
        s.strainer(415, y)
        s.tap([(409, y), (409, y + 14), (410.6, y + 14)])
        s.tap([(421, y), (421, y + 14), (419.4, y + 14)])
        s.inst(415, y + 14, "PDG", "105" + t)
        s.reducer(434, y)
        s.tap([(447, y), (447, y + 9.6)])
        s.inst(447, y + 14, "PG", "106" + t)
        o = s.pump(478, y, NEW, 7, True)
        s.text(478, y - 16, 3.2, "P-01" + t, 1)
        s.circle(NEW, 497, y - 3.5, 4, lineweight=25)
        s.text(497, y - 3.5, 2.6, "M", 3)
        s.line(NEW, 485, y - 3.5, 493, y - 3.5, lineweight=25)
        s.pipe(HR, [o, (508, o[1]), (508, y + 12), (548, y + 12)], w=W)
        s.reducer(514, y + 12, big=-1)
        s.check(524, y + 12)
        s.gate(537, y + 12, note="HV-107" + t)
        s.pipe(HR, [(519, y + 12), (519, y + 20), (531, y + 20), (531, y + 12)], w=18)
        s.globe(525, y + 20)
        s.tap([(511, y + 12), (511, y + 22.6)])
        s.inst(511, y + 27, "PI", "107" + t, True)
    s.text(551, 160, 1.8, "NPS 1 WARM-UP BYPASS")
    s.text(551, 157, 1.8, "ROUND EACH CHECK VALVE")
    for y, t in ((206, "A"), (140, "B")):
        s.text(456, y - 4.6, 1.9, "HO-105" + t, 1)
    s.pipe(HR, [(548, 152), (548, 218)], w=W)
    s.pipe(HR, [(548, 218), (548, 420), (xc, 420), (xc, yE - 16)], True, w=W)
    s.lineno(548, 300, "HO-106  NPS 12  CL150  75 mm", True)
    s.gate(xc, 468, True, note="HV-106")
    s.tap([(548, 240), (560, 240)])
    s.inst(564.4, 240, "PT", "108")
    s.signal([(568.8, 240), (581.2, 240)])
    s.inst(586, 240, "PIA", "108", True)
    s.text(592, 241.5, 1.9, "L: START SPARE PUMP")
    s.orifice(440, 420)
    s.text(440, 412, 2.4, "FE-101", 1)
    s.tap([(440, 422.6), (440, 432)])
    s.inst(440, 436.4, "FT", "101")
    s.signal([(435.6, 436.4), (416.4, 436.4)])
    s.inst(412, 436.4, "FIA", "101", True)
    s.text(412, 443, 1.9, "412 m3/h, L 300", 1)
    s.signal([(407.6, 436.4), (394.8, 436.4)])
    s.inst(390, 436.4, "I", "1", False, sis=True)
    s.text(390, 443.2, 1.9, "LL 165 m3/h", 1)
    # suction header details
    s.tap([(280, 150), (280, 160)])
    s.inst(280, 164.4, "TI", "103", True)
    bleed(s, 300, 150, 0, -1, 9, NEW, "LOW-POINT DRAIN TO OIL SUMP")
    # ------------------------------------------------ expansion tank
    tx, ty = 690, 478
    s.drum(tx, ty, 96, 34, NEW)
    s.text(tx, ty - 3, 3.6, "TK-01", 1)
    s.text(tx, ty - 8, 2.1, f"{P.TANK['ID']:,.0f} ID x {P.TANK['TT']:,.0f} T-T, 350 kPag", 1)
    s.pipe(HR, [(tx - 20, ty - 17), (tx - 20, 330), (350, 330), (350, 150)], True, w=35, jumps=[(548, 330)])
    s.gate(tx - 20, 440, True, note="HV-109, LOCKED OPEN")
    s.lineno(450, 330, "HO-109  NPS 4  EXPANSION LINE")
    s.pipe(HR, [(tx + 24, ty - 17), (tx + 24, 446)], w=18)
    s.bow(NEW, tx + 24, 453, True, 1.8, True)
    s.text(tx + 27, 444, 1.9, "DRAIN TO OIL SUMP")
    # level
    lx = tx - 48 - 12
    s.tap([(tx - 48, ty + 10), (lx, ty + 10), (lx, ty + 4.4)])
    s.tap([(tx - 48, ty - 10), (lx, ty - 10), (lx, ty - 4.4)])
    s.inst(lx, ty, "LT", "109")
    s.signal([(lx - 4.4, ty), (lx - 19.6, ty)])
    s.inst(lx - 24, ty, "LIA", "109", True)
    s.text(lx - 24, ty + 6.5, 1.9, "H 85 %, L 15 %", 1)
    s.tap([(tx - 42, ty - 16.4), (tx - 42, ty - 27), (lx + 4.4, ty - 27)])
    s.inst(lx, ty - 27, "LT", "110")
    s.signal([(lx - 4.4, ty - 27), (lx - 19.2, ty - 27)])
    s.inst(lx - 24, ty - 27, "I", "1", False, sis=True)
    s.text(lx - 24, ty - 36, 1.9, "LL 8 %", 1)
    s.tap([(tx + 48, ty + 9), (tx + 60, ty + 9), (tx + 60, ty + 4.4)])
    s.tap([(tx + 48, ty - 9), (tx + 60, ty - 9), (tx + 60, ty - 4.4)])
    s.inst(tx + 60, ty, "LG", "109")
    # nitrogen and vent
    yN = 545
    s.ref(792, yN, 32, ["NITROGEN", "700 kPag"], False)
    s.pipe(N2, [(788, yN), (tx + 10, yN), (tx + 10, ty + 17)], True, w=25)
    s.gate(776, yN)
    c1 = s.control(748, yN, fail="FC", side=1)
    s.text(748, yN - 7.5, 2.1, "PV-103A", 1)
    s.text(735, yN + 2, 1.8, "NPS 1", 2)
    s.pipe(N2, [(tx + 10, 532), (tx - 40, 532), (tx - 40, 566)], True, w=25)
    c2 = s.control(tx - 24, 532, fail="FC", side=1)
    s.text(tx - 24, 524.5, 2.1, "PV-103B", 1)
    s.text(tx - 40, 568.5, 2.0, "VENT TO SAFE LOCATION", 1)
    s.tap([(tx + 24, ty + 17), (tx + 24, 512)])
    s.inst(tx + 24, 516.4, "PT", "103")
    s.signal([(tx + 24, 520.8), (tx + 24, 562)])
    s.inst(tx + 24, 566.4, "PIC", "103", True)
    s.text(tx + 18, 572, 1.9, "100 kPag", 2)
    s.signal([(tx + 28.4, 566.4), (748, 566.4), (748, c1[1])], True)
    s.signal([(tx + 19.6, 566.4), (tx - 24, 566.4), (tx - 24, c2[1])], True)
    s.tap([(tx - 8, ty + 17), (tx - 8, 502)])
    o = s.psv(tx - 8, 502, (-1, 0))
    s.pipe(NEW, [o, (tx - 34, o[1])], True, w=18)
    s.text(tx - 36, o[1] - 0.8, 1.9, "SAFE LOCATION", 2)
    s.text(tx - 22, 499, 1.9, "PSV-103, 350 kPag", 1)
    s.pipe(HR, [(tx + 40, ty + 16.5), (tx + 40, 502)], w=18)
    s.bow(NEW, tx + 40, 499, True, 1.8, True)
    s.text(tx + 43, 503, 1.9, "FILL AND PSV-101 RETURN")
    # ------------------------------------------------ cause and effect
    rows = [["TRIP I-1: CAUSE", "SET AT", "DM-01 TO BYPASS", "STOP P-01", "START SPARE PUMP", "START FIRED REBOILER", "OPEN SNUFFING N2"],
            ["TT-111  Oil supply temperature very high", "185 °C", "X", "", "", "X", ""], ["FT-101  Oil flow very low", "165 m3/h", "X", "", "X", "X", ""], ["LT-110  Expansion tank level very low", "8 %", "X", "X", "", "X", ""], ["TT-112  Stack temperature very high", "320 °C", "X", "X", "", "X", "Operator"],
            ["XS-114  Both turbines stopped", "-", "", "", "", "X", ""], ["HS-100  Emergency stop", "-", "X", "X", "", "X", "Operator"]]
    s.table(25, 112, [72, 22, 34, 22, 36, 44, 38], rows, "CAUSE AND EFFECT", (1, 2, 3, 4, 5, 6), 6.4, 2.2)
    s.notes(306, 113, "NOTES", [["Line numbers match the 3D model and HR-LST-01. All oil lines ASTM A106 Gr. B, design 1,000 kPag at 195 °C."], ["DM-01 is the fast handle on oil temperature, TV-102 trims the heat to the reboiler."],
                               ["No block valves on the shell side of E-01: the shells are protected by the regenerator relief valve."], ["E-01 shell is rated 770 kPag, 10/13 of the oil side, so a broken tube needs no extra relief."],
                               ["PSV-104A/B are NPS 3/4 x 1 thermal relief valves, set 1,000 kPag, for a shell blocked in while hot."], ["Take lean amine samples weekly for hydrocarbon: the first sign of an E-01 tube leak."],
                               ["Warm the loop at 50 °C/h or slower and vent water through TK-01 at 105 °C before going to 165 °C."], ["Low-point drains and high-point vents (NPS 1, plugged) on every line."]], 2.4)
    s.notes(640, 322, "SYMBOLS", [], 2.4)
    for k, t in enumerate(("Gate valve; filled when normally closed", "Globe valve", "Check valve", "Orifice plate", "Local instrument", "Control-room instrument", "Trip (HR-PID-01 cause and effect)")):
        y = 312 - 9.5 * k
        x = 650
        if k < 3:
            s.pipe(NEW, [(x - 7, y), (x + 7, y)], w=25)
        [lambda: s.gate(x, y), lambda: s.globe(x, y), lambda: s.check(x, y), lambda: (s.pipe(NEW, [(x - 7, y), (x + 7, y)], w=25), s.orifice(x, y)), lambda: s.inst(x, y, "TI", "n", False, 3.8), lambda: s.inst(x, y, "TI", "n", True, 3.8), lambda: s.inst(x, y, "I", "n", False, 3.6, True)][k]()
        s.text(662, y - 1, 2.3, t)
    return s.save(path)


def tie_valves(s, x, y, v, tag, d=1):
    """Double block and bleed with a spectacle blind at a tie-in, along a vertical (v) or horizontal run in direction d."""
    q = lambda k: (x, y + d * k) if v else (x + d * k, y)
    s.gate(*q(0), v, note=tag)
    s.gate(*q(12), v)
    a = q(6)
    bleed(s, a[0], a[1], 1 if v else 0, 0 if v else -1, 6)
    s.blind(*q(18), v)


def pid_gas(path):
    s = Schem("HR-PID-02", "Inlet gas preheater tie-in", "Piping and instrumentation diagram", DATE)
    M, by = P.M3, D["bypass"]
    # existing lines, top and bottom
    yT, yB = 520, 170
    s.drum(58, 505, 38, 16, OLD)
    s.text(58, 491, 2.4, "INLET SEPARATOR", 1, l=OLD)
    s.pipe(OLD, [(58, 513), (58, yT), (690, yT)], True)
    s.ref(690, yT, 50, ["INLET GAS HEATER", "(STANDBY)"], True)
    s.gate(400, yT, False, NEW, "HV-303, NORMALLY CLOSED", True)
    s.text(400, yT + 5, 2.1, "EXISTING NPS 14 LINE, BYPASS OF E-03", 1, l=OLD)
    s.pipe(OLD, [(690, yB), (100, yB)], True)
    s.ref(696, yB, 50, ["INLET COMPRESSOR", "DISCHARGE"], False)
    s.ref(48, yB, 48, ["AIR COOLER AC-01"], False)
    s.gate(400, yB, False, NEW, "HV-306, NORMALLY CLOSED", True)
    s.text(400, yB + 5, 2.1, "EXISTING NPS 12 LINE, BYPASS OF E-03", 1, l=OLD)
    # E-03
    ex, ey, w, h = 420, 345, 170, 42
    s.shell_tube(ex, ey, w, h, NEW, "right")
    s.text(ex, ey - 32, 4.0, "E-03", 1)
    s.text(ex, ey - 37.5, 2.3, f"29-240 BES, {M['duty']:,.0f} kW", 1)
    s.text(ex, ey - 41.5, 2.3, f"SHELL {M['pS']:,.0f} kPag, TUBES {M['pT']:,.0f} kPag, {M['tD']:.0f} °C", 1)
    xi, xo, xt = ex - 62, ex + 52, ex + w / 2 - 4
    x1, x2, x3, x4 = 170, 590, 640, 170
    # cold gas
    s.pipe(GAS, [(x1, yT), (x1, 415), (xi, 415), (xi, ey + h / 2)], True, w=W)
    tie_valves(s, x1, 495, True, "HV-301", -1)
    s.lineno(255, 415, "NG-101  NPS 14  Sch 80  CL600  50 mm")
    s.pipe(GAS, [(xo, ey + h / 2), (xo, 440), (x2, 440), (x2, yT)], True, w=W)
    tie_valves(s, x2, 495, True, "HV-302", -1)
    s.lineno(515, 440, "NG-102  NPS 14  Sch 80  CL600")
    # hot gas
    s.pipe(GAS, [(x3, yB), (x3, 400), (xt, 400), (xt, ey + h / 2)], True, w=W)
    tie_valves(s, x3, 195, True, "HV-304")
    s.lineno(576, 400, "NG-103  NPS 12  Sch 80  CL600  50 mm")
    s.pipe(GAS, [(xt, ey - h / 2), (xt, 275), (x4, 275), (x4, yB)], True, w=W)
    tie_valves(s, x4, 195, True, "HV-305")
    s.lineno(250, 275, "NG-104  NPS 12  Sch 80  CL600  50 mm")
    s.hexa(x1 - 12, yT + 10, "TP-04")
    s.hexa(x2 + 12, yT + 10, "TP-05")
    s.hexa(x3 + 12, yB - 10, "TP-06")
    s.hexa(x4 - 12, yB - 10, "TP-07")
    for x, y in ((x1, yT), (x2, yT), (x3, yB), (x4, yB)):
        s.circle("TIE-IN", x, y, 1.2)
    # bypass and control
    s.pipe(GAS, [(x3, 240), (460, 240), (460, 275)], True, w=W)
    s.lineno(606, 240, "NG-105  NPS 6  Sch 80  CL600")
    s.gate(565, 240)
    c = s.control(535, 240, fail="FC", side=1)
    s.text(535, 231, 3.0, "TV-103", 1)
    s.text(535, 227, 2.0, f"NPS 6, Kv {by['kv']:.0f}, UP TO {by['frac'] * 100:.0f} % OF THE FLOW", 1)
    s.gate(505, 240)
    s.tap([(545, 440), (545, 452)])
    s.inst(545, 456.4, "TT", "103")
    s.signal([(549.4, 456.4), (695.6, 456.4)])
    s.inst(700, 456.4, "TIC", "103", True)
    s.text(700, 463, 1.9, "30 °C, L 20 °C, H 45 °C", 1)
    s.signal([(700, 452), (700, 255), (535, 255), (535, c[1])], True)
    # temperatures and pressure drops
    for x, y, n in ((330, 415, "301"), (600, 400, "303"), (350, 275, "304")):
        s.tap([(x, y), (x, y + 9)]) if n != "303" else s.tap([(x, y), (x, y - 9)])
        s.inst(x, y + (13.4 if n != "303" else -13.4), "TI", n, True)
    s.tap([(300, 415), (300, 468), (405.6, 468)])
    s.tap([(490, 440), (490, 468), (414.4, 468)])
    s.inst(410, 468, "PDI", "301", True)
    s.text(410, 474.5, 1.9, f"DESIGN {M['design']['rate']['s']['dp']:.0f} kPa, H 80", 1)
    s.tap([(560, 400), (560, 300), (536.4, 300)])
    s.tap([(xt - 1, 285), (520, 285), (520, 300), (527.6, 300)])
    s.inst(532, 300, "PDI", "302", True)
    s.text(532, 306.5, 1.9, f"DESIGN {M['design']['rate']['t']['dp']:.0f} kPa, H 90", 1)
    # relief
    s.tap([(400, ey + h / 2), (400, 382)])
    o = s.psv(400, 382)
    s.pipe(NEW, [o, (430, o[1]), (430, 398)], True, w=18)
    s.text(396, 384, 1.9, f"PSV-301, {M['pS']:,.0f} kPag", 2)
    s.text(430, 400, 1.9, "FLARE", 1)
    s.tap([(504.5, ey + 8), (520, ey + 8), (520, 362)])
    o = s.psv(520, 362)
    s.pipe(NEW, [o, (548, o[1])], True, w=18)
    s.text(549.5, o[1] - 0.8, 1.9, "FLARE")
    s.text(526, 358, 1.9, f"PSV-302, {M['pT']:,.0f} kPag")
    # drains
    bleed(s, 350, ey - h / 2, 0, -1, 14, NEW, "CLOSED DRAIN")
    s.pipe(NEW, [(195, 415), (195, 428)], w=18)
    s.bow(NEW, 195, 422, True, 1.8, True)
    s.text(195, 430, 1.9, "METHANOL, START-UP", 1)
    # tables and notes
    rows = [["VALVE", "SERVICE", "SIZE", "NORMAL", "FAILS"], ["HV-301, HV-302", "Raw gas block valves, shell side", "NPS 14 CL600", "Open", "-"], ["HV-303", "Shell-side bypass in the existing line", "NPS 14 CL600", "Closed", "-"], ["HV-304, HV-305", "Discharge gas block valves, tube side", "NPS 12 CL600", "Open", "-"], ["HV-306", "Tube-side bypass in the existing line", "NPS 12 CL600", "Closed", "-"],
            ["TV-103", "Hot gas bypass of E-03", "NPS 6 CL600", "14 % open", "Closed"], ["PSV-301", "Shell, fire case", "by detail design", "Closed", "-"], ["PSV-302", "Tubes and channel, fire case", "by detail design", "Closed", "-"]]
    s.table(25, 122, [34, 68, 32, 24, 20], rows, "VALVES", (2, 3, 4), 6.4, 2.2)
    s.notes(218, 122, "NOTES", [["Blocks and blinds sit at the tie-ins on the existing headers. In the 3D model only HV-304, HV-305 and TV-103 are drawn."], ["To take E-03 out of service: open HV-303 and HV-306, close HV-301, 302, 304 and 305, swing the blinds."],
                               ["TV-103 fails closed: all the hot gas goes through E-03, so the compressor suction line stays above the hydrate temperature."], ["The fired inlet gas heater downstream stays as standby and for start-up."],
                               ["The shell is rated for 10/13 of the tube-side design pressure: no relief case for a broken tube."], ["Sour service: NACE MR0175 / ISO 15156, RTJ flanges, all welds stress relieved."], ["Symbols as on HR-PID-01."]], 2.4)
    return s.save(path)


if __name__ == "__main__":
    pid_oil(os.path.join(sys.argv[1], "HR-PID-01.dxf"))
    pid_gas(os.path.join(sys.argv[1], "HR-PID-02.dxf"))
