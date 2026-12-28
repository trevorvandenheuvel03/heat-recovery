# Heat Recovery: CHE 482 capstone

Screening tool for a heat-integration retrofit of a representative 100 MMscf/d sour-gas plant in Western Canada.
It compares four cases (today, S4 steam trim, S1 process recovery, S2 exhaust heat with a hot-oil loop) on fired heat,
after-tax NPV, payback and CO2e, and carries the chosen one through to exchanger data sheets, piping, hydraulics and a 3D model.

Trevor van den Heuvel, University of Waterloo.

## Three ways to run it

| Version | Runs on | How to get it |
|---|---|---|
| Windows app | Windows 10 or 11 | Run `Heat Recovery Setup 2.0.1.exe`. It installs for your account only (no administrator rights), adds Start menu and desktop shortcuts, and opens `.hrproj` project files. The installer is not signed, so Windows may say it protected your PC: choose More info, then Run anyway. |
| Phone and tablet app | iPhone, iPad, Android (also Mac and Chromebook) | Put the `web/` folder online once (steps below), open the address on the phone, then add it to the home screen. After the first visit it opens from its own icon, full screen, and works offline. |
| Single file | Any computer with Edge or Chrome | Double-click `app/Heat Recovery.html`. Nothing to install. |

All three are the same app (version 2.0.1) and none of them needs Claude or an internet connection. The internet is only used by Ask and Build in the help and the designer, which are optional.

## The workspace

The window is laid out like process engineering software. The explorer on the left lists the inputs, streams, equipment, piping lines and documents. Documents open in tabs, one or two at a time. Selecting an item anywhere (explorer, flowsheet, 3D model, table or chart) shows its properties on the right. Messages below list the last run, its warnings and every check, and the status bar shows whether the case solved, how the heat balance closes and whether the app agrees with the Excel model.

| Document | What it holds |
|---|---|
| Summary | The four options side by side, heat by source, cash flow, NPV from its parts, how much of each design limit the option uses, the best option by gas and carbon price, NPV against plant size. |
| Flowsheet | Process flow diagram of each option with engineering symbols and numbered streams (the numbers of drawing HR-PFD-01), coloured by new or existing, service or temperature. |
| 3D model | **Piping model:** the S2 layout of the CAD package, with selection, isolate, hide, section cuts, measuring, line numbers and colour by service, temperature or line loading. **Equipment:** the inside of each exchanger built from its mechanical design. **Plant tour:** from the Montney wells to the customer, Why S2, Build S2 item by item, Operating range, turbine-trip playback, video and image export. |
| Workbook | Streams, exchangers, heaters and coolers, new equipment, line list and heat balance as tables that sort and save as CSV. |
| Heat balance | Where the heat goes today and after each retrofit. |
| Energy targets | Composite and grand composite curves, problem table, minimum fired heat and annual cost against ΔTmin. |
| Exchanger network | Grid diagram or temperature intervals, with the stream pairs, the reason for each and what limits it. |
| Exchanger design | Data sheet, step-by-step calculation and, for new units, a scale drawing to download for AutoCAD (DXF). |
| Hydraulics | Hot-oil loop with the lengths and fittings of the 3D layout: pressure around the loop, pump and loop curves, suction, valve authority, expansion tank, pipe expansion, reboiler circulation, line sizes. |
| Operability | Exchangers rated off-design (ε-NTU) at 50, 75 and 100 % throughput, winter and summer, clean and fouled; bypass sizes; turbine trip; control structure; API 521 tube rupture; fouling allowance. |
| Exergy | Losses by place and second-law efficiency. |
| Option comparison | Constraints and the decision matrix with the weighted criteria from the kick-off. |
| Economics | After-tax cash flow by year, sensitivities, stress tests, breakevens and the NPV range from 2,000 runs (P10, P50, P90 and the chance of a loss). |
| Case study | One input swept across a range for every option, or saved cases side by side. |
| Checks and validation | Every check of the run, two published textbook problems, and a simulator cross-check (enter HYSYS or DWSIM duties). |
| Excel tie-out | The app against the calculated cells of the Excel model on nine plants (4,475 values), run each time the app starts. |
| Drawings | The 13 CAD sheets and the 3D views, with zoom. |
| Basis and sources | Every assumption with its source. |
| Flowsheet designer | A drawing board for new layouts with connection rules; the drawing can be opened in 3D. |

Report (toolbar) writes the case as a design report in PDF: title block, flowsheet, stream table, targets, network, data sheets, line list, hydraulics, operability, economics, checks, sources and nomenclature. The figures, tables and numbers are the ones on screen.

File, Export Excel model (Ctrl+E) writes the current case into a macro-enabled Excel model (`.xlsm`) laid out like a bank model. The workbook does its own
calculation from typed inputs, in 30 tabs behind seven dividers:

| Section | Tabs |
|---|---|
| Start | Cover, Model Map (shapes that show how the tabs connect and how the numbers roll up to NPV; click one to open its tab) |
| Inputs | Inputs (pick a case, change prices, plant size and switches, and read the four options and all nine cases on the same page), Assumptions (the key ones first, then every number with its source and how firm it is) |
| Results | Dashboard, Options Summary (decision matrix), Sensitivity (tornado, breakevens, grids, redesign sweep), Monte Carlo (1,000 live runs) |
| Process Design | Stream Table, Pinch Targets, Stream Matches, Heat by Interval |
| Equipment | Exchanger Sizing (126 shell arrangements rated for each exchanger, cheapest that passes), Exchanger Network, Hot Oil Loop, Data Sheets, Mechanical, Piping |
| Financials | Capital Cost, DCF (S1, S2 and S4), NPV Waterfall, With vs Without (the plant today against the project), Forecast (income statement, cash flow, balance sheet) |
| Operation | Operability, Turbine Trip, Exergy |
| Backup | Drawings (pictures of the 13 CAD sheets and the 3D model, with a check that says whether they still fit the live case), Checks (every balance, and the comparison with the app), Nomenclature, Sizing Trials |

Inputs are blue on pale yellow, formulas black, links green. Picking another case on Inputs, plant size and acid gas included, redesigns the plant. Nothing in the calculation reads the results the app writes on Checks.
Help, Nomenclature explains every tag and term. Heater duties are tagged F- and air coolers AC- so they never read like the stream numbers H1 and C1.

In the workbook, Inputs also holds a carbon price path (legislated, frozen, accelerated), a delay before operation, straight-line or CCA Class 43.1 tax depreciation and an IRR hurdle; the DCF tab reports XNPV, XIRR, discounted payback, profitability index and cash multiple.
Macros: Run all cases, Next and previous case, Switch option, Snapshot and Clear snapshots, Run Monte Carlo, Run operating cases, Run sweep, Solve breakevens and Solve hurdle capital (Goal Seek), Switch pipe sizes, Switch loop values, Export line list, drawing buttons (next, previous, zoom, PDF), Expand and collapse all, Lock and unlock model, Check model, Reset inputs and Export PDF pack. They run in Excel for Windows and for Mac. The workbook works without macros; only the macro tables stay as they were last run.

## Projects and saving

- Work saves automatically on each device.
- File menu: New project, Open project, Save project. A project is one `.hrproj` file holding the inputs, saved cases and process flow designs.
- To move work between your computer and phone, save a project on one and open it on the other (email it to yourself, or use OneDrive, Google Drive or iCloud).
- Keyboard: Ctrl+N, Ctrl+O, Ctrl+S.

## Putting the phone version online (one time, free)

The phone version has to be opened once from a web address; after that it is installed and works offline. GitHub Pages hosts it for free:

1. Sign in at github.com (or create a free account).
2. Create a new repository named `heat-recovery`. It must be Public for free hosting.
3. On the new repository page, choose "uploading an existing file", drag in everything inside `web/`, and press Commit changes.
4. Go to Settings, then Pages. Under Build and deployment, set Source to "Deploy from a branch", Branch to `main` and folder `/ (root)`, then Save.
5. After a minute or two the page shows the address, `https://<your-username>.github.io/heat-recovery/`.

Install it on a phone:

- iPhone or iPad: open the address in Safari, tap Share, then Add to Home Screen.
- Android: open the address in Chrome, tap the menu (three dots), then Install app (or Add to Home screen).
- Computer: in Chrome or Edge, use the install button at the right of the address bar.

To update the phone app later, upload the new files from `web/` to the same repository. The installed app shows "A new version of Heat Recovery is ready" with an Update button.

Note: on a free GitHub account the repository and the site are public, so anyone with the address can open the app and see its code.

## Folder contents

| Folder | What is in it |
|---|---|
| `app/` | `Heat Recovery.html`: the whole app in one file. |
| `web/` | The installable phone and tablet version (page, offline cache, icons). |
| `desktop/` | Windows app (Electron) and its installer script. |
| `src/` | Calculation: `engine.js` (pinch analysis, exchanger sizing, economics), `simple.js` (plant model and option set), `operate.js` (hot-oil loop, off-design rating, trip, control, tube rupture, fouling, exergy), `piping.js` (line sizes, loop pressures, pump, tank, pipe expansion), `cad.js` (mechanical sizing and DXF drawings), `tieout.js` (comparison with the workbook), `xlexport.js` (Excel export). |
| `src/ui/` | Interface, one file per part of the workspace, joined in name order: `10-model.js` (streams, equipment and lines as objects), `11-flowsheet.js`, `12-cadview.js` and `12b-hxview.js` (3D), `09-summary.js`, `13-tables.js`, `14-hydraulics.js`, `15-study.js`, `16-tie.js`, `17-drawings.js`, `18-report.js`, `20-shell.js` (explorer, tabs, properties, messages). `app-template.html` holds the page, `plant3d.js` the plant tour. |
| `excel/` | Excel model builder: `build_model.py` (workbook and formulas), with `inputs_tab.py`, `fin_tabs.py` (DCF, with and without, waterfall, forecast), `layout_tabs.py` (piping, drawings, sweep, dashboard), `map_tabs.py` and `shapes.py` (Model Map, dividers), `charts.py` and `xlkit.py` (styles); `make_xlsm.py` (macros and buttons), `vba/ModelMacros.bas` (macro source), `prefill.py` (runs the cases in LibreOffice and saves the tables the macros fill), `tie_values.py` (reads the calculated cells of nine plants for the tie-out), `out/` (built model). |
| `cad/` | `make_dxf.js` writes the equipment drawings from the command line; `check_dxf.py` audits and renders them (needs `ezdxf`). `system/` is the CAD set of the S2 system; `system/web_mesh.py` turns its solids into the 3D model of the app. |
| `vendor/` | JSZip 3.10.1 (MIT) for the Excel file and three.js r147 (MIT) for the 3D views, both inside the app. |
| `reports/` | Submitted deliverables: kick-off deck, meeting minutes, Gantt chart, initial literature review, process-flow slides. |
| `fonts/` | Barlow typefaces embedded so the app works offline. |
| `tests/` | `test_locked_results.js` (the reported results have not moved), `test_excel_tie.js` (app against the workbook on nine plants), `test_heat_balance.js`, `test_approach_sweep.js`, `test_cad.js`; browser tests `test_workspace.py` (every document, selection, 3D tools, files, phone), `test_offline.py` (installed web version without a connection, and updates), `test_export.py` (recalculates exported workbooks) and `test_ai.py`; `test_macros.py`, `audit_workbook.py`, `audit_layout.py` and `stress_workbook.py` for the workbook. |

## Rebuilding

1. `python build_app.py` rebuilds the Excel model and then `app/`, `web/` and `desktop/app/` from `src/`.
   Needs Node.js, and Python 3 with Pillow and openpyxl (`pip install pillow openpyxl`) plus the VBA project writer `ms-ovba` and its dependencies (`pip install ms-ovba ms-cfb ms-ovba-compression ms-ovba-crypto python-red-black-trees`).
   After a change to the model, run `python excel/prefill.py excel/out/model.xlsx` (LibreOffice with python3-uno) and build again, so the scenario tables in the file are current, and `python excel/tie_values.py` so the tie-out compares with the new workbook.
   After a change to the CAD layout, run `python cad/system/web_mesh.py` so the 3D model follows (needs `cadquery`).
   `python build_app.py --no-excel` skips the Excel step and embeds the model already in `excel/out/`.
2. Windows installer (needs Node.js 20+ and NSIS): in `desktop/`, run `npm install`, then `npx electron-builder --win --x64 --dir`, then `makensis installer.nsi`.

## Design rules built into the app

A combination of inputs that breaks a rule is not run; the app shows which rule and offers a fix.

1. Acid gas of at least 0.5 % (below that the amine unit is not needed).
1. Hot-oil supply of 165 °C or less (amine reboiler heat flux at or below 8,000 Btu/h·ft²).
1. Hot-oil loop ΔT of at least 10 °C (the return must sit ΔTmin + 5 °C above the reboiler inlet).
2. Exhaust stack limit of at least 120 °C (avoids condensation in the stack).
3. S4 steam-ratio cut of 25 % or less (keeps the steam ratio at or above 0.09 kg/L).
4. Model checks on every run: energy balance closes, every exchanger keeps ΔTmin with no temperature cross, no option beats its pinch target, the hot-oil loop passes its design checks, all results finite.

## Help inside the app

The Help button has an offline guide. Ask sends questions to Claude through your own Anthropic API key, entered once under Help, AI settings:
in the Windows app the key is encrypted by Windows and kept on that computer; in the phone and single-file versions it is kept only in that app on that device.
Each question uses a little API credit. Without a key, everything else in the app works.

## Build with Claude (flowsheet designer)

In Tools, Flowsheet designer, describe a plant or a change and press Build. Claude returns a design that loads into the editor;
any stream that breaks the connection rules is left out and overlapping units are rearranged. Undo restores the previous design.
It uses the same API key as Ask.

## Model basis

8,400 h/yr; fired heater efficiency 85 %; 0.051 t CO2e/GJ fuel; AECO gas price; Alberta TIER carbon path;
after-tax unlevered cash flow (23 % tax, 10-year straight-line depreciation, O&M 3 % of capital);
exchanger cost from the Turton bare-module correlation (Class 5, −30 %/+50 %).
Stream data are screening estimates from rules of thumb; confirm the chosen option with a process simulation.
