# CAD

`drawings/` holds the drawing set of the selected design (S2) at the kick-off case: 13 A1 sheets as DWG and one PDF, and four 3D models as DWG. Millimetres, plant grid E 100.000 / N 100.000 at 0,0, grade at 0. Preliminary, not for construction or fabrication.

STEP files for SolidWorks and the DXF versions are not kept here because of their size. Build them with:

```
node cad/system/dump_basis.js '{}' > cad/system/basis.json     # the design, from the app's own code
python cad/system/design.py                                    # layout checks: design.json and layout.json
python cad/system/make_set.py out_folder                       # sheets, PDF and 3D models, each checked
```

`make_set.py` reads every DWG back with two programs and compares it with the drawing it came from, checks that every solid is valid, and stops if two dimension lines overlap. It needs cadquery, ezdxf and PyMuPDF, plus `npm install` once in `cad/system/tools` for the DWG converter.

`make_dxf.js` and `make_pdf.js` write the equipment sheets alone, for any plant size or option.
