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
from core27 import grow, taper_tips

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

# ---- crown boundary, trunk of cords, three big limbs, grown sub-trees (core27/28/29)
from core29 import walk, bundle, member_field, Members, crack_colour
from core28 import fill, rig, frame, plane, speckle, shade_rule, translucent_rule, depth_rule
ENV = dict(centre=(0.0, 0.0, 6.9), radii=(6.2, 5.4, 3.3), power=2.4, wobble=0.08, seed=1.0)
_p, _r = walk((0, 0, 0), (0, 0, 1), [dict(length=2.7, bend=6, radius=0.56, wobble=0.012)], pieces=11, radius0=0.80)
CORDS = bundle(_p, _r, count=10, spread=((0, 0.56), (0.15, 0.34), (0.6, 0.22), (1, 0.16)), twist=0.30, share=0.50, vary=0.25, seed=2.0)
SEGS = []
for k, a in enumerate((0.3, 2.4, 4.3)):
    q, rr = walk(_p[-1], (np.cos(a) * 0.65, np.sin(a) * 0.65, 0.75), [dict(length=1.7, bend=-22, bend_dir=0, radius=0.40, wobble=0.05), dict(length=1.5, bend=16, bend_dir=40, radius=0.31, wobble=0.05)], pieces=7, radius0=0.52, seed=30 + k)
    CORDS += bundle(q, rr, count=6, spread=((0, 0.26), (1, 0.12)), twist=0.2, share=0.55, vary=0.2, seed=40 + k)
    h = q[-1] - q[-2]
    SEGS += grow(ENV, rules=dict(generations=5, forks=3, fork_angle=50.0, length=2.6, length_share=0.68, pieces=4, curvature=0.30,
                                 gravity=0.07, light_seek=0.10, openness=0.70, wobble=0.06, jitter=0.16, turn=137.5),
                 girth=dict(radius=0.25, radius_share=0.58, girth_power=2.0), origin=q[-1], direction=h, seed=3.0 + k)
for k in range(10):
    a = 2 * np.pi * k / 10 + 0.3
    q, rr = walk((np.cos(a) * 0.46, np.sin(a) * 0.46, 0.60), (np.cos(a), np.sin(a), -0.30), [dict(length=1.0, bend=65, radius=0.07, wobble=0.03)], pieces=6, radius0=0.24, seed=20 + k)
    CORDS.append((q, rr, 1.0 + k))
for k in range(7):
    a = 2.4 * k + 0.5; z0 = 0.9 + 0.35 * k
    q, rr = walk((np.cos(a) * 0.42, np.sin(a) * 0.42, z0), (np.cos(a), np.sin(a), 0.35), [dict(length=0.28, bend=25, radius=0.05, wobble=0.03)], pieces=4, radius0=0.13, seed=60 + k)
    CORDS.append((q, rr, 2.0 + k))
SEGS = taper_tips(SEGS, 0.25)
MEM = Members(CORDS)
RELIEF = dict(depth=0.055, seed=1.0, scales=((0.16, 1.0, 4.0), (0.07, 0.5, 3.0), (0.03, 0.25, 3.0)), width=0.40, warp=0.45, grade=0.45)

def trunk(P):
    d = member_field(P, MEM, blend=0.035, lobes=5, lobe_amp=0.10, relief=RELIEF)
    return np.minimum(d, segments_field(P, SEGS, blend=0.05))

# ---- leaves: volume fill through the crown envelope (high-level tool), not a shell on the members
TIERS = [dict(centre=(0.0, 0.0, 6.4), radii=(4.4, 4.0, 3.2), power=2.2, wobble=0.12, seed=9.0),
         dict(centre=(0.0, 0.0, 4.6), radii=(5.8, 5.2, 2.0), power=2.4, wobble=0.10, seed=1.0),
         dict(centre=(0.9, -0.6, 7.2), radii=(5.0, 4.5, 2.0), power=2.4, wobble=0.10, seed=2.0),
         dict(centre=(-0.7, 0.6, 9.0), radii=(3.3, 3.0, 1.3), power=2.4, wobble=0.10, seed=3.0),
         dict(centre=(-4.6, 1.2, 6.2), radii=(2.6, 2.4, 1.9), power=2.4, wobble=0.10, seed=4.0),
         dict(centre=(4.5, 1.5, 6.4), radii=(2.7, 2.3, 1.8), power=2.4, wobble=0.10, seed=5.0)]
LEAF_AT, LEAF_AIM = fill(SEGS, TIERS, count=14500, reach=1.0, shell_bias=0.35, seed=7.0, outward=0.5, clump=0.7, min_q=0.30, clear=0.7)
def leafcard(P):
    # a cluster of three broad lobed leaves off one stalk, each with its own tilt and spin
    d = None
    for az, rx, tw, ox in ((0.0, 0.0, 0.35, 0.0), (125.0, 35.0, -0.30, 0.015), (245.0, 28.0, 0.25, -0.012)):
        ca, sa = np.cos(np.radians(az)), np.sin(np.radians(az)); c, s_ = np.cos(np.radians(rx)), np.sin(np.radians(rx))
        Rz = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]]); Rx = np.array([[1, 0, 0], [0, c, -s_], [0, s_, c]])
        Q2 = (P - np.array([ox, 0.0, 0.0])) @ (Rz @ Rx)
        lb = leaf_blade(Q2, length=0.125, width=0.060, curl=0.30, cup=0.50, stalk=0.020, stalk_r=0.003, thick=0.0018,
                        twist=tw, lobes=4, lobe_depth=0.50)
        lb = np.minimum(lb, midrib(Q2, length=0.125, rise=0.004, thick=0.0013))
        d = lb if d is None else np.minimum(d, lb)
    return d

def ground(P): return plane(P, z=0.0, radius=16.0, thick=0.5, undulate=0.06)
objs = [Obj('trunk', trunk, None), Obj('leafcard', leafcard, None), Obj('ground', ground, None)]
INSTANCES = {'leaves': dict(base='leafcard', at=LEAF_AT, aim=LEAF_AIM, scale=(0.7, 1.7), seed=3.0,
                            spin=True, tilt=0.9, jitter=0.006)}
BBOX = ((-8.4, -8.4, -0.06), (8.4, 8.4, 10.2))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.12, floor_gloss=0.06)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
CLOSE = bool(os.environ.get('CLOSE'))
EXTRACT = {'ground': dict(lo=[-16.5, -16.5, -0.6], hi=[16.5, 16.5, 0.25], h=0.07), 'trunk': [dict(lo=[-1.15, -1.15, -0.06], hi=[1.15, 1.15, 3.0], h=0.011),
                     dict(lo=[-2.4, -2.4, 2.9], hi=[2.4, 2.4, 5.0], h=0.019),
                     dict(lo=[-8.4, -8.4, 4.7], hi=[8.4, 8.4, 10.4], h=0.038)],
           'leafcard': dict(lo=[-0.075, -0.085, -0.010], hi=[0.095, 0.085, 0.160], h=0.0150)}
COLORS = {'trunk': (0.44, 0.36, 0.28), 'leaves': (0.40, 0.54, 0.22), 'leafcard': (0.40, 0.54, 0.22)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
MATERIALS = {'bark': dict(alpha=1.0, spec=0.04, rough=0.9), 'leaf': dict(alpha=1.0, spec=0.22, rough=0.5)}
MATERIALS_OF = {'ground': 'bark', 'trunk': 'bark', 'leaves': 'leaf', 'leafcard': 'leaf'}
INSTANCE_TINT = {'leaves': dict(spread=0.32, hue=0.10, seed=4.0)}
SPACING = {'ground': 0.05, 'trunk': 0.018, 'leaves': 0.0050, 'leafcard': 0.0050}
VIEWS = {'three4': dict(pos=(11.0, 14.5, 5.2), target=(0.0, 0.0, 4.80), fov=34),
         'front': dict(pos=(0.0, 30.0, 4.5), target=(0.0, 0.0, 4.5), fov=34),
         'side': dict(pos=(22.0, 0.0, 3.3), target=(0.0, 0.0, 3.3), fov=34),
         'detail': dict(pos=(1.15, 1.65, 1.25), target=(0.0, 0.0, 0.90), fov=30)}
CLAY_KW = {'wrap': 0.60, 'ambient': 0.42, 'key': 0.62, 'fill': 0.14, 'fill_dir': (0.75, 0.35, 0.15),
           'sky': (0.74, 0.75, 0.82), 'ground': (0.72, 0.66, 0.56), 'ao': 0.55,
           'ao_radius': 7.0, 'rim': 0.10, 'smooth': 2.0, 'ink': 0.0, 'bg': (0.95, 0.95, 0.94),
           'bg_bottom': (0.90, 0.90, 0.88)}

if CLOSE:
    EXTRACT['trunk'] = [dict(lo=[-0.75, -0.75, 0.0], hi=[0.75, 0.75, 1.3], h=0.006)]
    VIEWS['detail'] = dict(pos=(0.9, 1.5, 1.0), target=(0.0, 0.0, 0.62), fov=34)
    SPACING['trunk'] = 0.006

_LD = (0.85, -0.05, 0.50); _LO, _HI = (-13, -13, -0.2), (13, 13, 10.8)
def _fade(V, C, m):
    C = C.copy(); r = np.hypot(V[m, 0], V[m, 1]); t = np.clip((r - 7.0) / 8.0, 0, 1)[:, None] ** 1.5
    C[m] = np.minimum(C[m] * 1.5, np.array((0.50, 0.70, 0.26))[None]) * (1 - t) + np.array((0.86, 0.92, 0.97))[None] * t; return C

COLOR_RULES = [dict(object='trunk', kind='fn', fn=crack_colour(MEM, RELIEF)),
               dict(object='ground', kind='fn', fn=shade_rule(_LD, _LO, _HI, base=((0.58, 0.76, 0.24), (0.86, 0.98, 0.40)), tone=lambda V: 0.55 * speckle(V, 0.5, 2.0) + 0.45 * speckle(V, 0.09, 7.0), strength=0.75, soft=5.0, limit=9.0)),
               dict(object='ground', kind='fn', fn=lambda V, N, C, m: _fade(V, C, m)),
               dict(object='trunk', kind='fn', fn=shade_rule(_LD, _LO, _HI, strength=0.3, soft=3.0)),
               dict(object='leaves', kind='fn', fn=shade_rule(_LD, _LO, _HI, strength=0.35, soft=4.0)),
               dict(object='leaves', kind='fn', fn=depth_rule(TIERS, dark=0.50)),
               dict(object='leaves', kind='fn', fn=translucent_rule(_LD, gain=0.7))]
_R = rig('low_sun'); LIGHT = _LD
CLAY_KW = dict(_R['clay']); CLAY_KW.update(bg=(0.46, 0.66, 0.90), bg_bottom=(0.86, 0.92, 0.97))
VIEWS['three4'] = frame(((-6.5, -6.5, 0), (6.5, 6.5, 10.6)), aspect=1.49, fov=34, azimuth=37, elevation=8)
