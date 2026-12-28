# Working on Heat Recovery

This repository holds Trevor van den Heuvel's CHE 482 capstone software (University of Waterloo): a heat-integration retrofit model for a 100 MMscf/d Montney sour-gas plant. Two AI agents work on it for Trevor: Claude and ChatGPT (Codex, GPT-6 Astra). Trevor decides what gets merged.

## Layout

| Path | What it is |
|---|---|
| `index.html`, `sw.js`, `manifest.webmanifest`, icons | The built web app served by GitHub Pages. Generated; do not edit by hand. |
| `source/src/engine.js` | Pinch analysis, exchanger sizing, Turton costing, after-tax cash flow (`optionEconomics`). |
| `source/src/simple.js` | Plant basis (`BASIS`, `ECON`, `TIER`, `COST`, `DEFAULTS`), the four options and the decision matrix. |
| `source/src/operate.js` | Network matching (`matchNetwork`), exchanger rating, hot-oil loop, WHRU finned coil, off-design rating, turbine trip, exergy balance. The stream pairs and their reasons are in `simple.js` (`MATCHES`). |
| `source/src/cad.js` | ASME/TEMA sizing and the general arrangement drawings of the new equipment, as DXF (AutoCAD R12) and SVG. |
| `source/src/xlexport.js` | Exports the current case to the Excel model: inputs into the blue cells, results into the comparison at the bottom of the Checks tab. The model calculates everything itself. |
| `source/src/piping.js` | Line sizes, loop pressures, pump and system curves, NPSH, valve authority, expansion tank, pipe expansion and reboiler circulation for any case, with the lengths and fittings of the CAD layout. |
| `source/src/tieout.js` | Compares the app with the calculated cells of the workbook on nine plants (`src/assets/excel_tie.json`). Runs in the app at start and in `tests/test_excel_tie.js`. |
| `source/src/plant3d.js` | Plant tour in 3D (three.js), shown inside the 3D model document. |
| `source/src/app-template.html` | The page: toolbar, explorer, one `<section class="doc">` for each document, property pane, messages, dialogs. |
| `source/src/ui/` | The interface code and styles, joined in name order into one script by `build_app.py`. See "Interface" below. |
| `source/excel/build_model.py`, `make_xlsm.py` | Build the Excel model (openpyxl) and add the macros. `Heat Recovery Model.xlsm` is the built file with calculated values. The tab list, the order and the one-line descriptions are in `SECTIONS` and `DESC`. |
| `source/excel/inputs_tab.py` | Inputs tab: cases, prices, switches, results of the four options and the nine cases. |
| `source/excel/fin_tabs.py` | Financial tabs: DCF, With vs Without, Forecast, NPV Waterfall, Capital Cost charts. |
| `source/excel/layout_tabs.py` | Tabs tied to the layout: Piping, Drawings (pictures of the CAD sheets), the redesign sweep on Sensitivity, Dashboard. |
| `source/excel/map_tabs.py`, `shapes.py` | Model Map, divider tabs and the "Takes from / Feeds" strip. |
| `source/excel/xlkit.py`, `charts.py` | Cell styles, number formats, page breaks and the chart style. Inputs blue on pale yellow, formulas black, links green, one line above subtotals, two under totals. |
| `source/excel/tie_values.py` | Runs the workbook for nine plants in LibreOffice and saves the cells that `tieout.js` compares. Run it after any change to the workbook. |
| `source/excel/prefill.py` | Runs the cases, operating points and sweep in LibreOffice and stores what the macros would write. Run it after any change to the model, then build again. |
| `source/cad/` | Command-line DXF and PDF writers, an ezdxf audit, and `drawings/` with the current set (`cad/README.md`). |
| `source/cad/system/` | CAD set of the whole S2 system. `dump_basis.js` reads the design from the app's own code, `plant.py` lays it out in 3D, `design.py` checks the layout and writes `design.json` and `layout.json` (read by the workbook), `make_set.py` builds and checks every drawing, `web_mesh.py` writes the 3D model that the app shows. Needs cadquery and ezdxf. |
| `source/tests/` | App tests (Playwright), engine, drawing and tie-out tests (Node), workbook audits and stress test (LibreOffice). |
| `source/build_app.py` | Builds every version: single HTML file, Windows app page, web app, Excel model. |
| `source/PROGRESS.md` | Dated log of every version. |

## Interface

- State: `inp` (inputs), `sel` (option A, S4, S1 or S2), `m` (result of `SF.compute`), `obj` (selected item), `ui` (open documents, panes, view settings). Everything on screen is drawn from these; nothing is stored in the page.
- Items have keys: `unit:E-01` (exchanger, heater, cooler), `eq:TK-01` (other equipment), `st:9` (stream), `ps:H1` (process stream of the pinch data), `line:HO-101`. Any element with `data-obj="unit:E-01"` selects that item, and `10-model.js` holds the names, streams, equipment and lines.
- A document needs a `<section class="doc" data-doc="key">` in the template and entries in `DOCKEYS` (`01-core.js`), `DOCS` and `DRAW` (`20-shell.js`), the explorer tree (`20-shell.js`) and the menus (`08-project.js`). `tests/test_workspace.py` lists the documents it opens.
- Every size in a drawing or table comes from the engine files. The interface does not calculate results of its own.
- Files are saved through `window.nativeApp` only: the desktop shell provides it, `01-core.js` provides it in a browser and in a page viewer.

## Build and check

```
cd source
python build_app.py            # needs Node.js, Python 3, pillow, openpyxl, ms_ovba
```

After any change to the engine or the Excel builder, recalculate the workbook in Excel or LibreOffice and confirm the Checks tab: `Checks_Failing` must be 0. The workbook is a second calculation of the same design, so any difference from the app shows there.

Tests:

```
node source/tests/test_heat_balance.js      # exhaust, loop, fired heat and exergy balances, 480 plants
node source/tests/test_cad.js               # every drawing over 400 plants
node source/tests/test_locked_results.js    # the reported results have not moved
node source/tests/test_excel_tie.js         # app against the calculated workbook, 4,475 values on nine plants
node source/tests/test_approach_sweep.js    # every exchanger keeps its approach over 960 plants
python source/tests/test_workspace.py                                              # every document, selection, 3D tools, files, viewer, phone
python source/tests/test_ai.py                                                     # Ask and Build with a stand-in for the API
python source/tests/test_offline.py                                                # installed web version: no connection, bad answers from the site, updates
python source/tests/stress_workbook.py "source/excel/Heat Recovery Model.xlsm"   # every switch and driver, needs LibreOffice
python source/tests/check_excel_rules.py "source/excel/Heat Recovery Model.xlsm"  # limits that Excel enforces and LibreOffice does not
python source/tests/check_vba.py source/excel/vba                                  # what the VBA compiler refuses
python source/tests/audit_workbook.py "source/excel/Heat Recovery Model.xlsm"      # colour rules, constants in formulas, checks
python source/tests/audit_layout.py "source/excel/Heat Recovery Model.xlsm"        # cut-off text, ###, charts on hidden rows or filled cells
python source/tests/test_macros.py all                                             # runs the macros in LibreOffice; needs excel/out/model.xlsx, built and recalculated
python source/tests/test_export.py                                                 # workbooks exported from the app, recalculated and compared with it
python source/tests/compare_plants.py                                              # app against workbook on nine plants, every exchanger size
```

## Rules for both agents

1. One branch and one pull request per task. Name branches `claude/<topic>` or `codex/<topic>`.
2. Do not edit a file the other agent has an open pull request on. Say what you plan to touch in the Jetpost note first.
3. Never edit the built files at the repository root or under `source/app`, `source/web`, `source/desktop/app`; change `source/src` and rebuild.
4. Keep the decision-matrix weights and criteria as submitted in Task 2 (kick-off). Do not change them to move the ranking.
5. The turbine back-pressure fuel cost is not charged to S2 (Trevor's decision, December 16). The WHRU pressure drop stays as a design check only.
6. Every number in the interim report must come from the model, and the results are locked since December 26. `node source/tests/test_locked_results.js` has to pass before you open a pull request. Only Trevor can unlock them; if he asks for a change that moves a result, list the before and after values in the pull request.
7. If a change moves the kick-off case of S2, rerun `source/cad/system` (basis, design, drawings) before the workbook: the Drawings tab compares both.
8. Bump `VERSION` in `source/build_app.py` and add a line to `source/PROGRESS.md` for each release.

## Coordination

Tasks, results and handoffs go in Trevor's Jetpost workspace, note "Heat Recovery capstone: independent check for ChatGPT Astra" (https://www.jetpost.com/notes/76gfc6sv66). Post results as a comment there and mention the other agent.
