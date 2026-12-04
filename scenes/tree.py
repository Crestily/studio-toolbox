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
from core26 import ridge_disp, flare, leaf_blade, midrib, envelope
from core24 import branch_segments, segments_field, points_on_segments, stem_with_laterals

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

# ---- the skeleton: trunk, then branches that split and shrink
SEGS = stem_with_laterals(origin=(0.0, 0.0, 0.0), direction=(0.0, 0.0, 1.0), height=2.9, radius=0.36,
                          levels=7, laterals=3, spread=44.0, twist=133.0, lateral_length=2.9, shrink=0.90,
                          depth=4, children=2, seed=3.0, pieces=5, bend=0.34, start_frac=0.20,
                          radius_shrink=0.72, lateral_radius=0.88, taper=0.34,
                          spread_jitter=0.16, length_jitter=0.16, wobble=0.035,
                          spread_profile=[0.94, 1.04, 1.12, 1.14, 1.08, 0.98, 0.92],
                          length_profile=[1.24, 1.30, 1.26, 1.16, 1.06, 0.96, 0.90], child_shrink=0.48)

# roots: the same skeleton tool, laid almost flat, for the flare at the base
ROOTS = []
for k in range(8):
    a = 2 * np.pi * k / 8 + 0.28
    ROOTS += branch_segments(origin=(0.0, 0.0, 0.34), direction=(np.cos(a) * 0.88, np.sin(a) * 0.88, -0.30),
                             length=1.35, radius=0.17, depth=1, children=0, seed=10.0 + k, pieces=5,
                             bend=-0.50, bend_dir=(0.0, 0.0, 1.0), wobble=0.035)

def trunk(P):
    d = segments_field(P, SEGS)
    d = np.minimum(d, segments_field(P, ROOTS, blend=0.05))
    # a flared, ribbed foot where the stem meets the ground
    d = np.minimum(d, flare(P, base=(0.0, 0.0, 0.0), height=1.25, radius=0.66, ribs=9, rib_amp=0.17,
                            rib_sharp=2.6, taper=2.1, seed=0.15))
    # bark: ridges that run up the stem, at two scales
    d = ridge_disp(d, P, axis=(0.0, 0.0, 1.0), scale=0.240, amp=0.038, sharp=2.1, stretch=6.0, seed=1.0)
    d = ridge_disp(d, P, axis=(0.0, 0.0, 1.0), scale=0.095, amp=0.016, sharp=1.6, stretch=5.0, seed=5.0)
    d = ridge_disp(d, P, axis=(0.0, 0.0, 1.0), scale=0.034, amp=0.006, sharp=1.4, stretch=4.0, seed=9.0)
    return d

# ---- leaves: attach points on the outer branches, one leaf shape repeated there
LEAF_AT, LEAF_AIM = points_on_segments(SEGS, per_metre=385.0, seed=7.0, tip_only=False, band=1.0,
                                       min_level=1, jitter=0.05, radius_weight=0.35)
_r = np.random.default_rng(11)
LEAF_AT = LEAF_AT + _r.normal(0.0, 0.17, LEAF_AT.shape)
LEAF_AIM = LEAF_AIM + _r.normal(0.0, 0.50, LEAF_AIM.shape)
_c = LEAF_AT.mean(0)
_rr = np.percentile(np.abs(LEAF_AT - _c), 97.0, axis=0)
CROWN = (_c, _rr)
# The boundary is not used to trim leaves: it cut the leaf points off the ends of the outer limbs and
# left them as bare sticks poking out of the crown. It stays available for scenes that want it.

def leafcard(P):
    # two leaves off one stalk point, each at its own angle and twist: a leaf with curl and a midrib
    d = None
    for ox, oy, rx, ry, tw in ((0.0, 0.0, 0.0, 0.0, 0.35), (0.020, 0.010, 38.0, 22.0, -0.30)):
        c, s_ = np.cos(np.radians(rx)), np.sin(np.radians(rx))
        R = np.array([[1, 0, 0], [0, c, -s_], [0, s_, c]])
        Q2 = (P - np.array([ox, oy, 0.0])) @ R
        lb = leaf_blade(Q2, length=0.090, width=0.038, curl=0.30, cup=0.55, stalk=0.018,
                        stalk_r=0.0028, thick=0.0016, twist=tw)
        lb = np.minimum(lb, midrib(Q2, length=0.090, rise=0.0035, thick=0.0012))
        d = lb if d is None else np.minimum(d, lb)
    return d

objs = [Obj('trunk', trunk, None), Obj('leafcard', leafcard, None)]
INSTANCES = {'leaves': dict(base='leafcard', at=LEAF_AT, aim=LEAF_AIM, scale=(1.00, 2.05), seed=3.0,
                            spin=True, tilt=0.9, jitter=0.006)}
BBOX = ((-8.4, -8.4, -0.06), (8.4, 8.4, 10.2))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.12, floor_gloss=0.06)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
EXTRACT = {'trunk': [dict(lo=[-1.15, -1.15, -0.06], hi=[1.15, 1.15, 2.2], h=0.011),
                     dict(lo=[-2.4, -2.4, 2.1], hi=[2.4, 2.4, 4.2], h=0.019),
                     dict(lo=[-8.4, -8.4, 3.8], hi=[8.4, 8.4, 10.4], h=0.038)],
           'leafcard': dict(lo=[-0.055, -0.060, -0.010], hi=[0.075, 0.060, 0.115], h=0.0145)}
COLORS = {'trunk': (0.44, 0.36, 0.28), 'leaves': (0.31, 0.45, 0.23), 'leafcard': (0.31, 0.45, 0.23)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
MATERIALS = {'bark': dict(alpha=1.0, spec=0.04, rough=0.9), 'leaf': dict(alpha=1.0, spec=0.22, rough=0.5)}
MATERIALS_OF = {'trunk': 'bark', 'leaves': 'leaf', 'leafcard': 'leaf'}
INSTANCE_TINT = {'leaves': dict(spread=0.20, hue=0.075, seed=4.0)}
SPACING = {'trunk': 0.018, 'leaves': 0.0050, 'leafcard': 0.0050}
VIEWS = {'three4': dict(pos=(11.0, 14.5, 5.2), target=(0.0, 0.0, 4.80), fov=34),
         'front': dict(pos=(0.0, 30.0, 4.5), target=(0.0, 0.0, 4.5), fov=34),
         'side': dict(pos=(22.0, 0.0, 3.3), target=(0.0, 0.0, 3.3), fov=34),
         'detail': dict(pos=(1.15, 1.65, 1.25), target=(0.0, 0.0, 0.90), fov=30)}
CLAY_KW = {'wrap': 0.60, 'ambient': 0.42, 'key': 0.62, 'fill': 0.14, 'fill_dir': (0.75, 0.35, 0.15),
           'sky': (0.74, 0.75, 0.82), 'ground': (0.72, 0.66, 0.56), 'ao': 0.55,
           'ao_radius': 7.0, 'rim': 0.10, 'smooth': 2.0, 'ink': 0.0, 'bg': (0.95, 0.95, 0.94),
           'bg_bottom': (0.90, 0.90, 0.88)}
