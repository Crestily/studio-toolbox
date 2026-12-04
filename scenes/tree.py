# A tree, built from a branching skeleton and instanced leaves. Numbers only.
# The trunk and every branch come from one recursive skeleton; the leaves are one small leaf shape
# repeated thousands of times at render time. No reference image, no trained data, no new name for a
# body part anywhere: the tools take numbers.
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
from core import *
from core3 import Lights3
from core23 import noise_disp
from core24 import branch_segments, segments_field, points_on_segments, stem_with_laterals

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

# ---- the skeleton: trunk, then branches that split and shrink
SEGS = stem_with_laterals(origin=(0.0, 0.0, 0.0), direction=(0.0, 0.0, 1.0), height=3.5, radius=0.185,
                          levels=7, laterals=3, spread=60.0, twist=137.5, lateral_length=1.9, shrink=0.88,
                          depth=3, children=2, seed=3.0, pieces=5, bend=0.30, start_frac=0.28,
                          radius_shrink=0.56, lateral_radius=0.60, taper=0.55,
                          spread_jitter=0.18, length_jitter=0.20, wobble=0.035)

# roots: the same skeleton tool, laid almost flat, for the flare at the base
ROOTS = []
for k in range(6):
    a = 2 * np.pi * k / 6 + 0.35
    ROOTS += branch_segments(origin=(0.0, 0.0, 0.30), direction=(np.cos(a) * 0.85, np.sin(a) * 0.85, -0.35),
                             length=0.85, radius=0.10, depth=1, children=0, seed=10.0 + k, pieces=4,
                             bend=-0.55, bend_dir=(0.0, 0.0, 1.0), wobble=0.03)

def trunk(P):
    d = segments_field(P, SEGS, blend=0.055)
    d = np.minimum(d, segments_field(P, ROOTS, blend=0.05))
    d = noise_disp(d, P, scale=0.30, amp=0.045, seed=1.0)      # the big ridges in the bark
    d = noise_disp(d, P, scale=0.070, amp=0.011, seed=5.0)     # the fine grain
    return d

# ---- leaves: attach points on the outer branches, one leaf shape repeated there
LEAF_AT, LEAF_AIM = points_on_segments(SEGS, per_metre=170.0, seed=7.0, tip_only=True, band=0.95,
                                       min_level=1, jitter=0.04)
_r = np.random.default_rng(11)
LEAF_AT = LEAF_AT + _r.normal(0.0, 0.15, LEAF_AT.shape)
LEAF_AIM = LEAF_AIM + _r.normal(0.0, 0.45, LEAF_AIM.shape)

def leafcard(P):
    # three blades off one point, each at its own angle, so one copy reads as a small spray of leaves
    d = None
    for ox, oy, rx, ry in ((0.0, 0.0, 0.0, 0.0), (0.030, 0.014, 32.0, 18.0), (-0.026, -0.018, -34.0, -14.0)):
        c, s_ = np.cos(np.radians(rx)), np.sin(np.radians(rx))
        R = np.array([[1, 0, 0], [0, c, -s_], [0, s_, c]])
        Q2 = (P - np.array([ox, oy, 0.012])) @ R
        e = ellipsoid(Q2, np.zeros(3), np.array([0.044, 0.028, 0.0068]))
        d = e if d is None else np.minimum(d, e)
    return d

objs = [Obj('trunk', trunk, None), Obj('leafcard', leafcard, None)]
INSTANCES = {'leaves': dict(base='leafcard', at=LEAF_AT, aim=LEAF_AIM, scale=(0.55, 1.15), seed=3.0,
                            spin=True, tilt=0.9, jitter=0.006)}
BBOX = ((-2.4, -2.4, -0.05), (2.4, 2.4, 5.4))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.12, floor_gloss=0.06)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
EXTRACT = {'trunk': dict(lo=[-2.05, -2.05, -0.05], hi=[2.40, 2.40, 5.60], h=0.030),
           'leafcard': dict(lo=[-0.065, -0.045, -0.030], hi=[0.075, 0.055, 0.038], h=0.0180)}
COLORS = {'trunk': (0.44, 0.36, 0.28), 'leaves': (0.31, 0.45, 0.23), 'leafcard': (0.31, 0.45, 0.23)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
MATERIALS = {'bark': dict(alpha=1.0, spec=0.04, rough=0.9), 'leaf': dict(alpha=1.0, spec=0.22, rough=0.5)}
MATERIALS_OF = {'trunk': 'bark', 'leaves': 'leaf', 'leafcard': 'leaf'}
SPACING = {'trunk': 0.014, 'leaves': 0.0050, 'leafcard': 0.0050}
VIEWS = {'three4': dict(pos=(6.6, 12.0, 4.2), target=(0.0, 0.0, 2.95), fov=29),
         'front': dict(pos=(0.0, 11.0, 2.9), target=(0.0, 0.0, 2.9), fov=27),
         'side': dict(pos=(11.0, 0.0, 2.9), target=(0.0, 0.0, 2.9), fov=27),
         'detail': dict(pos=(1.4, 1.9, 3.6), target=(0.35, 0.30, 3.15), fov=30)}
CLAY_KW = {'wrap': 0.60, 'ambient': 0.42, 'key': 0.62, 'fill': 0.14, 'fill_dir': (0.75, 0.35, 0.15),
           'sky': (0.74, 0.75, 0.82), 'ground': (0.72, 0.66, 0.56), 'ao': 0.55,
           'ao_radius': 7.0, 'rim': 0.10, 'smooth': 2.0, 'ink': 0.0, 'bg': (0.95, 0.95, 0.94),
           'bg_bottom': (0.90, 0.90, 0.88)}
