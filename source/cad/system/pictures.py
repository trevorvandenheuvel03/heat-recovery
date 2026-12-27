"""Pictures of the drawing set and the 3D views for the workbook.

python3 pictures.py "HR Drawing Set A1.pdf" shaded_dir out_dir
"""
import os
import sys

import fitz
from PIL import Image

from make_set import ORDER

pdf, shots, out = sys.argv[1:4]
W = 3200
d = fitz.open(pdf)
for n, page in zip(ORDER, d):
    z = W / page.rect.width
    px = page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False)
    im = Image.frombytes("RGB", (px.width, px.height), px.samples)
    im.quantize(32, dither=Image.Dither.NONE).save(os.path.join(out, n + ".png"), optimize=True)
for n in ("system", "reboiler", "whru", "preheater"):
    im = Image.open(os.path.join(shots, n + ".png")).convert("RGB")
    im = im.resize((1800, round(im.height * 1800 / im.width)), Image.LANCZOS)
    im.save(os.path.join(out, "3D-" + n + ".jpg"), quality=86, optimize=True)

# background of the Flow tab: the flow diagram without numbers, cropped to the diagram
import subprocess
import tempfile

from sheet import pdf_page

BOX = (22, 188, 684, 583)                                                          # sheet mm: left, bottom, right, top
t = tempfile.mkdtemp()
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "draw_pfd.py"), t, "--live"], check=True, stdout=subprocess.DEVNULL)
page = fitz.open("pdf", pdf_page(os.path.join(t, "HR-PFD-LIVE.dxf")))[0]
k = page.rect.width / 841
clip = fitz.Rect(BOX[0] * k, (594 - BOX[3]) * k, BOX[2] * k, (594 - BOX[1]) * k)
z = 2648 / clip.width
px = page.get_pixmap(matrix=fitz.Matrix(z, z), clip=clip, alpha=False)
Image.frombytes("RGB", (px.width, px.height), px.samples).quantize(48, dither=Image.Dither.NONE).save(os.path.join(out, "flow.png"), optimize=True)
print("flow.png", px.width, px.height)
