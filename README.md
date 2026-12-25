# Heat Recovery: CHE 482 capstone

Screening tool for a heat-integration retrofit of a representative 100 MMscf/d sour-gas plant in Western Canada.
It compares four cases (today, S4 steam trim, S1 process recovery, S2 exhaust heat with a hot-oil loop) on fired heat,
after-tax NPV, payback and CO2e, and draws each case as a process flow diagram.

Trevor van den Heuvel, University of Waterloo.

## Three ways to run it

| Version | Runs on | How to get it |
|---|---|---|
| Windows app | Windows 10 or 11 | Run `Heat Recovery Setup 1.14.0.exe`. It installs for your account only (no administrator rights), adds Start menu and desktop shortcuts, and opens `.hrproj` project files. The installer is not signed, so Windows may say it protected your PC: choose More info, then Run anyway. |
| Phone and tablet app | iPhone, iPad, Android (also Mac and Chromebook) | Put the `web/` folder online once (steps below), open the address on the phone, then add it to the home screen. After the first visit it opens from its own icon, full screen, and works offline. |
| Single file | Any computer with Edge or Chrome | Double-click `app/Heat Recovery.html`. Nothing to install. |

All three are the same app (version 1.14.0) and none of them needs Claude or an internet connection. The internet is only used by Ask and Build with Claude, which are optional.

## What the app shows

| Screen | What it answers |
|---|---|
| Overview | Which option wins, and by how much (fired heat, NPV, payback, CO2e, capital). |
| PFD | Process flow diagram of the plant for each option, a designer for new layouts, and a 3D model with a field-to-customer tour, Why S2, Build S2 (capital item by item) and Operating range (throughput, season, fouling). |
| Heat | Where the heat goes today and after each retrofit (heat-flow map). |
| Network | Grid diagram or temperature intervals, with the stream pairs, the reason for each and what limits it; a list of every unit; and for the unit you pick a data sheet, a step-by-step calculation and, if it is new, a scale drawing to download for AutoCAD (DXF). |
| Operate | Whether the design keeps working: hot-oil loop sized to the amine reboiler heat-flux limit, every exchanger rated off-design (ε-NTU) at 50, 75 and 100 % throughput in winter and summer, clean and fouled; bypass sizes; turbine-trip response of the loop and backup reboiler; control structure; API 521 tube-rupture screen; fouling allowance. |
| Options | Decision matrix with the weighted criteria from the kick-off. |
| Value | After-tax cash flow, NPV build-up, sensitivities, stress tests, and the NPV range from 2,000 runs varying gas price, carbon value, capital cost and utilization (P10, P50, P90 and the chance of a loss). |
| Pinch | Composite and grand composite curves, the problem table cascade, minimum fired heat vs ΔTmin, total annualised cost vs ΔTmin, validation against two published textbook problems, a simulator cross-check (enter HYSYS or DWSIM duties), and every assumption with its source. |

File, Save report as PDF writes one document with the design basis, option comparison, targets, network, operability, NPV range, validation, model checks and sources.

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
PFD has a 3D model view: the plant built to plot-plan scale with the option's exchangers, coolers and hot-oil loop, piping by service and click-for-data on every item. File > Nomenclature (also in Help, the Network key and the 3D view) explains every tag and term; heater duties are tagged F- and air coolers AC- so they never read like stream IDs H1 and C1. The Value screen shows which option wins across gas price and carbon value.

The 3D view has a guided Tour (Record video saves it for slides), Save image, a Temperature view that colours every line by temperature, a Piping take-off that sizes the hot-oil loop and checks its pressure drop, and, for S2, Trip playback of the 30 minutes after a turbine trip.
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
| `src/` | Source code. `engine.js` (pinch analysis, network synthesis, economics), `simple.js` (plant model and option set), `operate.js` (hot-oil loop, off-design rating, trip, control, tube rupture, fouling, total annualised cost), `cad.js` (mechanical sizing and DXF drawings), `xlexport.js` (Excel export), `app-template.html` (interface), `sw_template.js` (offline cache). |
| `excel/` | Excel model builder: `build_model.py` (workbook and formulas), with `inputs_tab.py`, `fin_tabs.py` (DCF, with and without, waterfall, forecast), `layout_tabs.py` (piping, drawings, sweep, dashboard), `map_tabs.py` and `shapes.py` (Model Map, dividers), `charts.py` and `xlkit.py` (styles); `make_xlsm.py` (macros and buttons), `vba/ModelMacros.bas` (macro source), `prefill.py` (runs the cases in LibreOffice and saves the tables the macros fill), `out/` (built model). |
| `cad/` | `make_dxf.js` writes the equipment drawings from the command line; `check_dxf.py` audits and renders them (needs `ezdxf`). The drawing code itself is `src/cad.js`. |
| `vendor/` | JSZip 3.10.1 (MIT), used to write the Excel file inside the app. |
| `reports/` | Submitted deliverables: kick-off deck, meeting minutes, Gantt chart, initial literature review, process-flow slides. |
| `fonts/` | Barlow typefaces embedded so the app works offline. |
| `tests/` | Browser tests for the screens, design rules, designer, 3D tools and network; `test_network_export.py` recalculates exported workbooks and compares them with the app; `test_cad.js` checks 1,700 drawings over 400 plants; `test_macros.py` runs the macros in LibreOffice; `audit_workbook.py`, `audit_layout.py` and `stress_workbook.py` audit the workbook. |

## Rebuilding

1. `python build_app.py` rebuilds the Excel model and then `app/`, `web/` and `desktop/app/` from `src/`.
   Needs Node.js, and Python 3 with Pillow and openpyxl (`pip install pillow openpyxl`) plus the VBA project writer `ms-ovba` and its dependencies (`pip install ms-ovba ms-cfb ms-ovba-compression ms-ovba-crypto python-red-black-trees`).
   After a change to the model, run `python excel/prefill.py excel/out/model.xlsx` (LibreOffice with python3-uno) and build again, so the scenario tables in the file are current.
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

## Build with Claude (PFD designer)

In PFD, Designer, describe a plant or a change and press Build. Claude returns a design that loads into the editor;
any stream that breaks the connection rules is left out and overlapping units are rearranged. Undo restores the previous design.
It uses the same API key as Ask.

## Model basis

8,400 h/yr; fired heater efficiency 85 %; 0.051 t CO2e/GJ fuel; AECO gas price; Alberta TIER carbon path;
after-tax unlevered cash flow (23 % tax, 10-year straight-line depreciation, O&M 3 % of capital);
exchanger cost from the Turton bare-module correlation (Class 5, −30 %/+50 %).
Stream data are screening estimates from rules of thumb; confirm the chosen option with a process simulation.
