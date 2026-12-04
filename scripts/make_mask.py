#!/usr/bin/env python3
"""make_mask.py: subject mask for a PHOTO reference whose border cannot describe the background (sky + grass +
treeline touching the frame). You name pure-background seed points; background = colours near the seeds, connected to
them; optional ground line. Output: white = subject PNG. Use with score.py --ref-mask.
  python scripts/make_mask.py REF.png --seed 0.35,0.05 --seed 0.05,0.2 --below 0.80 --out refmask.png
Always LOOK at OUT.preview.png (mask outline on the image) before trusting it."""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from PIL import Image
from core.score1 import register_ref, load, seeded_mask, _dilate, _erode

ap = argparse.ArgumentParser()
ap.add_argument("image"); ap.add_argument("--seed", action="append", default=[]); ap.add_argument("--tol", type=float, default=14)
ap.add_argument("--below", type=float); ap.add_argument("--above", type=float); ap.add_argument("--out", required=True)
ap.add_argument("--close", type=int, default=0, help="fill background gaps narrower than 2*close px (envelope)")
ap.add_argument("--register", help="also store it in the registry under NAME: score.py then finds it by image content")
ap.add_argument("--voids", action="store_true", help="mask treats see-through gaps as background (photo of a tree, lattice): enables the voids term")
ap.add_argument("--box", help="x0,y0,x1,y1 pixels: crop of the image first (e.g. the reference panel of a pair)")
a = ap.parse_args()
img = load(a.image)
if a.box:
    x0, y0, x1, y1 = [int(v) for v in a.box.split(",")]
    img = img[y0:y1, x0:x1]
seeds = [tuple(float(v) for v in s.split(",")) for s in a.seed]
m = seeded_mask(img, seeds, a.tol, a.below, a.above)
for _ in range(0):
    pass
if a.close:
    mm = m
    for _ in range(a.close):
        mm = _dilate(mm, 1)
    for _ in range(a.close):
        mm = _erode(mm, 1)
    m = mm
Image.fromarray((m * 255).astype(np.uint8)).save(a.out)
edge = m & ~(~_dilate(~m, 1))
pv = img.copy(); pv[_dilate(m, 1) & ~m] = (1, 0, 0)
pv[~m] = pv[~m] * 0.45
Image.fromarray((pv * 255).astype(np.uint8)).save(os.path.splitext(a.out)[0] + ".preview.png")
if a.register:
    register_ref(a.register, img, m, a.voids)
    print("registered as", a.register)
print("mask fraction %.2f -> %s (+ .preview.png)" % (m.mean(), a.out))
