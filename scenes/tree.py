# A tree, from existing tools only. Numbers only, no reference image, no new tool.
# Trunk is a taper, limbs are capsules, the crown is a smooth union of ellipsoids.
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
from core import *
from core11 import taper_capsule
from core23 import noise_disp, place_along
from core3 import Lights3

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

TRUNK_A = np.array([0.0, 0.0, -0.05]); TRUNK_B = np.array([0.22, 0.10, 2.55])
def trunk(P):
    d = taper_capsule(P, TRUNK_A, TRUNK_B, 0.26, 0.13)
    d = noise_disp(d, P, scale=0.11, amp=0.016, seed=1.0)
    for a in (0.0, 1.6, 3.1, 4.7):
        q = np.array([np.cos(a), np.sin(a), 0.0])
        d = smooth_union(d, taper_capsule(P, TRUNK_A + q * 0.10, TRUNK_A + q * 0.55 + np.array([0, 0, -0.02]), 0.16, 0.03), 0.10)
    return d

LIMBS = [((0.18, 0.08, 2.15), (0.85, 0.45, 3.35), 0.11, 0.045),
         ((0.20, 0.10, 2.35), (-0.70, 0.55, 3.45), 0.10, 0.040),
         ((0.22, 0.10, 2.50), (0.15, -0.85, 3.55), 0.09, 0.038),
         ((0.21, 0.09, 2.30), (-0.35, -0.55, 3.30), 0.08, 0.035),
         ((0.22, 0.10, 2.55), (0.30, 0.15, 3.70), 0.07, 0.030)]
def limbs(P):
    d = None
    for a, b, r0, r1 in LIMBS:
        c = taper_capsule(P, np.array(a), np.array(b), r0, r1)
        d = c if d is None else smooth_union(d, c, 0.08)
        d = np.minimum(d, place_along(lambda Q: taper_capsule(Q, np.array([0.0, 0.0, -0.05]), np.array([0.05, 0.02, 0.45]), 0.030, 0.008),
                                      [np.array(a), (np.array(a) + np.array(b)) / 2, np.array(b)], count=3, scale=1.0, taper=0.55)(P))
    return d

CROWN = [(0.95, 0.45, 3.55, 0.70, 0.62, 0.52), (-0.78, 0.60, 3.65, 0.66, 0.58, 0.50),
         (0.15, -0.95, 3.75, 0.68, 0.60, 0.52), (-0.40, -0.60, 3.50, 0.55, 0.50, 0.44),
         (0.35, 0.20, 4.05, 0.72, 0.66, 0.50), (-0.05, 0.55, 3.30, 0.50, 0.46, 0.40),
         (0.70, -0.30, 3.90, 0.52, 0.48, 0.42), (-0.55, 0.05, 3.95, 0.55, 0.50, 0.44),
         (0.05, 0.05, 4.45, 0.55, 0.50, 0.40), (0.55, 0.85, 3.40, 0.45, 0.42, 0.36),
         (-0.85, -0.25, 3.85, 0.45, 0.42, 0.36), (0.20, -0.55, 4.25, 0.45, 0.42, 0.34)]
def crown(P):
    d = None
    for x, y, z, rx, ry, rz in CROWN:
        e = ellipsoid(P, np.array([x, y, z]), np.array([rx, ry, rz]))
        d = e if d is None else smooth_union(d, e, 0.22)
    return noise_disp(d, P, scale=0.20, amp=0.075, seed=4.0)

objs = [Obj('trunk', trunk, None), Obj('limbs', limbs, None), Obj('crown', crown, None)]
BBOX = ((-2.0, -2.0, -0.10), (2.0, 2.0, 5.2))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.12, floor_gloss=0.05)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
EXTRACT = {'trunk': dict(lo=[-0.65, -0.65, -0.10], hi=[0.65, 0.65, 2.70], h=0.006),
           'limbs': dict(lo=[-1.10, -1.20, 1.95], hi=[1.15, 1.00, 3.90], h=0.006),
           'crown': dict(lo=[-1.70, -1.80, 2.80], hi=[1.80, 1.80, 5.05], h=0.010)}
COLORS = {'trunk': (0.40, 0.29, 0.21), 'limbs': (0.42, 0.31, 0.22), 'crown': (0.34, 0.46, 0.29)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
SPACING = {'trunk': 0.006, 'limbs': 0.006, 'crown': 0.010}
VIEWS = {'front': dict(pos=(-11.0, 0.0, 2.9), target=(0.0, 0.0, 2.4), fov=26),
         'three4': dict(pos=(-8.6, 7.0, 3.4), target=(0.0, 0.0, 2.4), fov=26),
         'side': dict(pos=(0.0, 11.0, 2.9), target=(0.0, 0.0, 2.4), fov=26),
         'top': dict(pos=(-3.0, 0.0, 9.0), target=(0.0, 0.0, 2.4), fov=26)}
CLAY_KW = {'wrap': 0.60, 'ambient': 0.42, 'key': 0.62, 'fill': 0.14, 'fill_dir': (0.75, 0.35, 0.15),
           'sky': (0.74, 0.75, 0.82), 'ground': (0.72, 0.66, 0.56), 'ao': 0.55,
           'ao_radius': 7.0, 'rim': 0.10, 'smooth': 2.0, 'ink': 0.0, 'bg': (0.95, 0.95, 0.94),
           'bg_bottom': (0.88, 0.88, 0.86)}
