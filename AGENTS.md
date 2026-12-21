# Working on Heat Recovery

This repository holds Trevor van den Heuvel's CHE 482 capstone software (University of Waterloo): a heat-integration retrofit model for a 100 MMscf/d Montney sour-gas plant. Two AI agents work on it for Trevor: Claude and ChatGPT (Codex, GPT-6 Astra). Trevor decides what gets merged.

## Layout

| Path | What it is |
|---|---|
| `index.html`, `sw.js`, `manifest.webmanifest`, icons | The built web app served by GitHub Pages. Generated; do not edit by hand. |
| `source/src/engine.js` | Pinch analysis, exchanger sizing, Turton costing, after-tax cash flow (`optionEconomics`). |
| `source/src/simple.js` | Plant basis (`BASIS`, `ECON`, `TIER`, `COST`, `DEFAULTS`), the four options and the decision matrix. |
| `source/src/operate.js` | Hot-oil loop, WHRU finned coil, off-design rating, turbine trip, exergy balance. |
| `source/src/xlexport.js` | Writes the current case into the Excel model's AppData tab. |
| `source/src/plant3d.js` | 3D plant model (three.js). |
| `source/src/app-template.html` | The app's interface. |
| `source/excel/build_model.py`, `make_xlsm.py` | Build the Excel model (openpyxl). |
| `source/build_app.py` | Builds every version: single HTML file, Windows app page, web app, Excel model. |
| `source/PROGRESS.md` | Dated log of every version. |

## Build and check

```
cd source
python build_app.py            # needs Node.js, Python 3, pillow, openpyxl, ms_ovba
```

After any change to the engine or the Excel builder, recalculate the workbook in Excel or LibreOffice and confirm the Checks tab: `Checks_Failing` must be 0, which means the Excel model still reconciles to the app.

## Rules for both agents

1. One branch and one pull request per task. Name branches `claude/<topic>` or `codex/<topic>`.
2. Do not edit a file the other agent has an open pull request on. Say what you plan to touch in the Jetpost note first.
3. Never edit the built files at the repository root or under `source/app`, `source/web`, `source/desktop/app`; change `source/src` and rebuild.
4. Keep the decision-matrix weights and criteria as submitted in Task 2 (kick-off). Do not change them to move the ranking.
5. The turbine back-pressure fuel cost is not charged to S2 (Trevor's decision, December 16). The WHRU pressure drop stays as a design check only.
6. Every number in the interim report must come from the model. If you change a result, list the before and after values in the pull request.
7. Bump `VERSION` in `source/build_app.py` and add a line to `source/PROGRESS.md` for each release.

## Coordination

Tasks, results and handoffs go in Trevor's Jetpost workspace, note "Heat Recovery capstone: independent check for ChatGPT Astra" (https://www.jetpost.com/notes/76gfc6sv66). Post results as a comment there and mention the other agent.
