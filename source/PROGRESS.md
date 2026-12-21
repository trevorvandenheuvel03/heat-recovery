# Progress log

| Date | Milestone |
|---|---|
| Nov 25, 2026 | Task 1: individual project defined (heat-integration retrofit of a sour-gas plant). |
| Nov 26, 2026 | Kick-off meeting with Prof. Abukhdeir (online). Base-case and proposed process-flow slides. |
| Dec 2, 2026 | Task 2 submitted: kick-off deck (8 slides), meeting minutes, Gantt chart. |
| Dec 2, 2026 | Task 3 ready: initial literature review (due Dec 8). |
| Dec 2, 2026 | App 1.0: dashboard with heat-flow map, options, value and pinch screens; Windows installer. |
| Dec 2, 2026 | App 1.1: process-flow screen and PFD designer; preset cases and retrofit settings. |
| Dec 2, 2026 | App 1.2: design rules that block invalid input combinations; designer connection rules; in-app Help with Ask. |
| Dec 3, 2026 | App 1.3: Build with Claude in the PFD designer (new designs or changes, checked against the connection rules); auto-arrange. |
| Dec 10, 2026 | Revised Task 2 (deck, minutes, Gantt chart) and Task 3 (literature review) submitted. |
| Dec 15, 2026 | App 1.4: standalone on every device. Project files (.hrproj) with New, Open and Save; installable phone and tablet version that works offline; Windows app opens .hrproj files; Ask works with your own API key everywhere. |
| Dec 21, 2026 | App 1.11.0, rigorous network design: every match is put in series on its streams and its temperatures set by energy balance (amine reboiler boiling at 121 °C, TEG reboiler keeps its glide); any match that breaks its approach is cut back by bisection, the rest going to utilities. S2 moves the sales-compressor duty (H2 to C2, 332 kW) onto the hot-oil loop. Exchangers are sized from film coefficients, TEMA fouling and the Bowman F correction (shells in series for F ≥ 0.8), fitted to Kern standard bundles and costed per shell with the Turton pressure factor; existing exchangers are credited with their estimated installed shells. Inlet heater counted in the heating season only (new input, default 58 % = Oct to Apr). Network datasheets show approaches, F, bundle and cost; PFD shows temperatures at every tag. Excel Network tab rebuilds every design column; 4 new checks. S2: capital $3.44M (was $4.32M), NPV $8.60M (was $8.87M), IRR 38.7 % (34.0 %), payback 2.7 yr (3.1); $9.73M with the heater all year. Interim report rebuilt (HEN synthesis by interval, feasibility, data sheet, references). |
| Dec 20, 2026 | App 1.10.1, fixes from ChatGPT's review of pull request 1: Build S2 itemizes every new item at its own installed cost (direct exhaust coils such as E-06 at 200 MMscf/d were missing and their cost was spread over the other items), shows the existing plant without duty readings until the build is complete, and draws the shared pump and tank once when several users take oil heat; Operating range tags every exchanger with its duty in the case shown, marks idle exchangers and stops their flow, and ends the build sequence when opened; heat flux and its limit shown to two decimals with the margin; Play all 12 cases stops on the last case; Start here follows the recommended option (no build promised for S4); the More menu stays on screen on phones. New portable test tests/test_3d_tools.py. No model results changed. |
| Dec 20, 2026 | App 1.10.0: Build S2 in the 3D model (each new item appears in turn with its installed cost, adding up to the option capital: WHRU, oil-heated reboiler bundle, pump, loop piping, then each new or enlarged exchanger); Operating range in the 3D model (throughput 100/75/50 %, winter or summer, fouled or clean, from the Operate off-design rating: bypass valves, WHRU diverter, fired make-up, reboiler heat flux, Play all 12 cases); Start-here guide on the Overview; secondary 3D tools moved to a More menu. No model results changed. |
| Dec 16, 2026 | App 1.9.2: Why S2 mode in the 3D view (today against S2: CO₂ clouds over every fired heater, exhaust plumes coloured by temperature, heat thrown to air, criteria check and robustness across 12 cases) and a "Why it wins" tour chapter; Mscf/BOE volume switch in the app and the Excel model; turbine back-pressure fuel charge removed from S2 (the coil pressure drop stays as a design check), S2 NPV $8.87M, ψ 24.6 %. |
| Dec 16, 2026 | App 1.9.0: exergy analysis on Pinch (losses by place, second-law efficiency ψ: 12.9 % today, 23.9 % for S2); WHRU finned-coil sizing (Briggs and Young, Robinson and Briggs) and turbine back-pressure fuel charged to S2 (1.04 kPa, 261 kW, NPV −$0.41M); 3D view built from the Designer drawing; field-to-customer 3D scene (Montney multi-well pads with horizontal laterals and frac stages in a see-through formation, gathering, sulphur unit, meter, transmission pipeline, customers) and a six-chapter tour; Excel Exergy tab, coil formulas and back-pressure switch, all reconciled. |
| Dec 16, 2026 | App 1.8.0: 3D model tools. Guided tour with captions, saved as a video for slides; Save image (1920 by 1080 with tags); temperature view that fades the equipment and colours every line by temperature; piping take-off by service with the hot-oil line sized and its friction loss checked against the 300 kPa loop allowance; S2 turbine-trip playback for the three backup modes; clickable pipes; the 3D view and take-off added to the PDF report; keyboard shortcuts. |
| Dec 16, 2026 | App 1.7.0: 3D plant model on the PFD screen (three.js, works offline and on phones); nomenclature dialog, report section and Excel tab; tags renamed F- (fired) and AC- (air cooler); winner map on Value; pump power now in the tornado and Monte Carlo; Excel Export PDF handles OneDrive paths and asks where to save; app remembers the last save folder. |
| Dec 16, 2026 | App 1.6.3: Excel model dashboard rebuilt (options table, charts without gridlines or frames, larger labels); unused rows and columns hidden on every tab; carbon price path, operation delay, CCA depreciation and IRR hurdle toggles; XNPV, XIRR, discounted payback, profitability index and MOIC; ten more macros (hurdle capital, output log, case stepping, outline, lock, check model). |
| Dec 16, 2026 | App 1.6.2: Excel model in a navy and light-grey scheme with a compact cover. |
| Dec 16, 2026 | App 1.6.1: Excel model header band on every tab (model checks, live case, units, link to the cover) and a cover with the Waterloo logo and a last-updated stamp. |
| Dec 16, 2026 | App 1.6: Operate screen (hot-oil loop sized to the 8,000 Btu/h·ft² reboiler flux limit; ε-NTU rating at 50/75/100 % throughput, winter/summer, clean/fouled; bypass sizing; turbine-trip simulation with three backup standby modes; control structure; API 521 tube-rupture screen; TEMA fouling in capital); total annualised cost vs ΔTmin; simulator cross-check; Excel model export (19 tabs, toggles, macros, reconciles to the app to the dollar). |
| Dec 15, 2026 | App 1.5: exchanger network grid diagram with unit datasheets (LMTD, U, area, cost); grand composite curve and problem table; validation against published problems (Smith; Linnhoff/Kemp), all targets reproduced; NPV range from 2,000 runs (P10/P50/P90); assumptions with sources; one-click PDF report; phone version published on GitHub Pages. |

## Results at the kick-off inputs (100 MMscf/d, 2 % acid gas, ΔTmin 10 °C), app 1.6

S2 now carries the hot-oil loop (WHRU, oil-heated reboiler, pump, 25 % loop allowance) and every exchanger includes the TEMA fouling allowance,
so its capital is higher and its NPV lower than in the Dec 2 deck.

| Case | Fired heat, MW | Capital | After-tax NPV | IRR | Payback |
|---|---|---|---|---|---|
| Today | 7.47 | none | none | none | none |
| S4 steam trim | 6.58 | $0.25M | $1.42M | 72 % | 1.4 yr |
| S1 process recovery | 5.88 | $1.81M | $1.18M | 18 % | 5.4 yr |
| S2 exhaust heat + hot oil | 0.25 | $4.32M | $8.87M | 34 % | 3.1 yr |

Without carbon credits S2's NPV is −$0.44M and S4 ranks first (Excel scenario 5).

## Next

- Interim report (target Dec 22, deadline Jan 15): method, model validation, results and sensitivity.
- Confirm S2 stream data against a process simulation (enter the duties on the Pinch screen; target within 5 %).
- Aspen HYSYS model of the amine unit, TEG unit and compressors (CHE 483); rate the selected exchangers in it.
- Data sheets of the existing lean/rich amine and glycol exchangers.
