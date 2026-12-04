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
from core27 import grow

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

# ---- crown boundary, trunk of cords, three big limbs, grown sub-trees (core27/28/29)
from core29 import walk, bundle, member_field, Members, crack_colour
from core28 import fill, rig, frame
ENV = dict(centre=(0.0, 0.0, 6.3), radii=(6.2, 5.4, 3.2), power=2.4, wobble=0.08, seed=1.0)
_p, _r = walk((0, 0, 0), (0, 0, 1), [dict(length=2.4, bend=6, radius=0.40, wobble=0.012)], pieces=10, radius0=0.62)
CORDS = bundle(_p, _r, count=9, spread=((0, 0.44), (0.15, 0.27), (0.6, 0.17), (1, 0.12)), twist=0.30, share=0.50, vary=0.25, seed=2.0)
SEGS = []
for k, a in enumerate((0.3, 2.4, 4.3)):
    q, rr = walk(_p[-1], (np.cos(a) * 0.65, np.sin(a) * 0.65, 0.75), [dict(length=1.9, bend=-30, bend_dir=0, radius=0.20, wobble=0.02)], pieces=8, radius0=0.33, seed=30 + k)
    CORDS += bundle(q, rr, count=4, spread=((0, 0.14), (1, 0.05)), twist=0.2, share=0.55, vary=0.2, seed=40 + k)
    h = q[-1] - q[-2]
    SEGS += grow(ENV, rules=dict(generations=4, forks=3, fork_angle=50.0, length=3.0, length_share=0.68, pieces=4, curvature=0.30,
                                 gravity=0.07, light_seek=0.10, openness=0.70, wobble=0.06, jitter=0.16, turn=137.5),
                 girth=dict(radius=0.20, radius_share=0.62, girth_power=2.0), origin=q[-1], direction=h, seed=3.0 + k)
for k in range(8):
    a = 2 * np.pi * k / 8 + 0.3
    q, rr = walk((np.cos(a) * 0.38, np.sin(a) * 0.38, 0.45), (np.cos(a), np.sin(a), -0.30), [dict(length=0.6, bend=60, radius=0.06, wobble=0.02)], pieces=5, radius0=0.14, seed=20 + k)
    CORDS.append((q, rr, 1.0 + k))
MEM = Members(CORDS)
RELIEF = dict(depth=0.055, seed=1.0, scales=((0.16, 1.0, 4.0), (0.07, 0.5, 3.0), (0.03, 0.25, 3.0)), width=0.40, warp=0.45)

def trunk(P):
    d = member_field(P, MEM, blend=0.035, lobes=5, lobe_amp=0.10, relief=RELIEF)
    return np.minimum(d, segments_field(P, SEGS, blend=0.05))

# ---- leaves: volume fill through the crown envelope (high-level tool), not a shell on the members
LEAF_AT, LEAF_AIM = fill(SEGS, ENV, count=14000, reach=0.7, shell_bias=0.5, seed=7.0, outward=0.5, clump=1.0, min_q=0.55)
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
CLOSE = bool(os.environ.get('CLOSE'))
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

if CLOSE:
    EXTRACT['trunk'] = [dict(lo=[-0.75, -0.75, 0.0], hi=[0.75, 0.75, 1.3], h=0.006)]
    VIEWS['detail'] = dict(pos=(0.9, 1.5, 1.0), target=(0.0, 0.0, 0.62), fov=34)
    SPACING['trunk'] = 0.006

COLOR_RULES = [dict(object='trunk', kind='fn', fn=crack_colour(MEM, RELIEF))]
_R = rig('overcast'); LIGHT = _R['light']; CLAY_KW = _R['clay']
VIEWS['three4'] = frame(((-6.5, -6.5, 0), (6.5, 6.5, 10.2)), aspect=1.49, fov=34, azimuth=37, elevation=8)
