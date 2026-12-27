"""Audits DXF files with ezdxf and renders them to PNG.  python3 cad/check_dxf.py folder"""
import pathlib, sys
import ezdxf
from ezdxf import recover
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

bad = 0
for f in sorted(pathlib.Path(sys.argv[1]).glob("*.dxf")):
    doc, aud = recover.readfile(f)
    msp = doc.modelspace()
    kinds = {}
    for e in msp:
        kinds[e.dxftype()] = kinds.get(e.dxftype(), 0) + 1
    print(f.name, doc.dxfversion, "errors", len(aud.errors), "fixes", len(aud.fixes), kinds)
    for e in aud.errors[:5]:
        print("   ", e.message)
    bad += len(aud.errors)
    fig = plt.figure(figsize=(841 / 25.4, 594 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.COLOR)).draw_layout(msp)
    fig.savefig(f.with_suffix(".png"), dpi=int(sys.argv[2]) if len(sys.argv) > 2 else 72)
    plt.close(fig)
sys.exit(1 if bad else 0)
