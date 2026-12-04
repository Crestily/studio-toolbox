# Runnable versions of the recipes in docs/AUTHORING.md. python3 scenes/authoring_recipes.py  (numbers only, no object names)
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import numpy as np, core41 as C, bool1 as B
c1 = C.curve1d
# 1. limb with a joint knob and an end flare: path of 4 control points (a bend), w and h as knot curves, n rising at the end, flat end = sole
leg = C.sweep_field([(0, 0, 1.0), (0.02, 0, 0.62), (-0.03, 0, 0.3), (0.0, 0, 0.0)],
    lambda u: (c1([(0, .045), (.3, .035), (.5, .052), (.62, .03), (.88, .028), (.95, .036), (1, .040)])(u),
               c1([(0, .05), (.3, .04), (.5, .056), (.62, .035), (.88, .03), (.95, .037), (1, .041)])(u),
               c1([(0, 2.0), (.9, 2.0), (1, 3.5)])(u)), ds=0.004, up='auto', cap='flat')
# 2. thick curled blade: thin h, leaf-shaped w, a curved path, roll, round caps
ear = C.sweep_field([(0, 0, 0), (0.02, 0.01, 0.12), (0.01, 0.04, 0.22)],
    lambda u: (0.045 * np.sin(np.pi * np.clip(u, 0.02, 0.98)) ** 0.6 + 0.004, np.full_like(u, 0.005), np.full_like(u, 2.5)),
    ds=0.003, up=(0, 1, 0), cap='round', roll=lambda u: 0.9 * u)
# 3. head with a lower-jaw sag (dy) and a cheek blob, rounded muzzle end
head = C.sweep_field([(0, 0, 0), (0.18, 0, -0.02), (0.36, 0, -0.07)],
    lambda u: (c1([(0, .07), (.5, .085), (1, .035)])(u), c1([(0, .08), (.6, .095), (1, .04)])(u), np.full_like(u, 2.0),
               np.zeros_like(u), c1([(0, 0), (.6, -.02), (1, -.01)])(u)), ds=0.004, up=(0, 1, 0), cap='round', cap_depth=1.4)
cheek = C.blob((0.14, 0.07, -0.03), (0.06, 0.05), axis=(1, 0, 0))
print('blob type', type(cheek))
