#!/usr/bin/env python3
"""Regression for enclosed-hole porosity (reference-free): punching a hole in tree pass 20 must raise the largest-hole
share monotonically with hole size, and tree pass 22 (one central hole) must show a larger dominant-hole share than
tree pass 20. usage: test_score_voids.py PAIR20.png PAIR22.png"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from PIL import Image, ImageDraw
from core.score1 import score, split_pair
p20, p22 = sys.argv[1], sys.argv[2]
ref, o20 = split_pair(p20); _, o22 = split_pair(p22)
P = lambda o: score(ref, o)["porosity"]
b = P(o20); print("tree20 holes: largest %.2f%% share %.0f%%" % (100 * b["largest"], 100 * b["dominant_share"]))
oo = (o20 * 255).astype(np.uint8); H, W = oo.shape[:2]
bg = tuple(int(x) for x in np.median(oo[:6].reshape(-1, 3), axis=0))
prev, ok = b["largest"], True
for fr in (0.06, 0.12, 0.22):
    im = Image.fromarray(oo.copy()); d = ImageDraw.Draw(im); cx, cy, r = int(W * .52), int(H * .38), int(W * fr / 2)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=bg)
    v = P(np.asarray(im) / 255.); print("tree20 + hole %.2f: largest %.2f%% share %.0f%%" % (fr, 100 * v["largest"], 100 * v["dominant_share"]))
    ok &= v["largest"] > prev; prev = v["largest"]
v22 = P(o22); print("tree22: largest %.2f%% share %.0f%%" % (100 * v22["largest"], 100 * v22["dominant_share"]))
ok &= v22["dominant_share"] > b["dominant_share"] and v22["largest"] > b["largest"]
print("PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
