#!/usr/bin/env python3
"""Regression for the voids term: (1) a tree with a hole punched must score LOWER on voids than without, increasing with
hole size; (2) tree pass 20 must beat tree pass 22 on voids (22 has one dominant central hole). Needs the two tree pair
images as arguments: test_score_voids.py PAIR20.png PAIR22.png"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from PIL import Image, ImageDraw
from core.score1 import score, split_pair
p20, p22 = sys.argv[1], sys.argv[2]
ref, o20 = split_pair(p20); _, o22 = split_pair(p22)
V = lambda o: score(ref, o)["voids"]["score"]
base = V(o20); print("tree20 voids %.1f" % base)
oo = (o20 * 255).astype(np.uint8); H, W = oo.shape[:2]
bg = tuple(int(x) for x in np.median(oo[:6].reshape(-1, 3), axis=0))
prev, ok = base, True
for fr in (0.06, 0.12, 0.22):
    im = Image.fromarray(oo.copy()); d = ImageDraw.Draw(im); cx, cy, r = int(W * .52), int(H * .38), int(W * fr / 2)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=bg)
    v = V(np.asarray(im) / 255.); print("tree20 + hole %.2f -> %.1f" % (fr, v)); ok &= v < prev + 1e-9; prev = v
v22 = V(o22); print("tree22 voids %.1f" % v22); ok &= v22 < base
print("PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
