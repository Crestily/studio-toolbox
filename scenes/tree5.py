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
from core30 import grow_tree, assert_connected, assert_covered, prune_outside
from core31 import tubes, split_thin

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

# ---- crown boundary, trunk of cords, three big limbs, grown sub-trees (core27/28/29)
from core29 import walk, bundle, member_field, Members, crack_colour
from core28 import fill, fill_clumps, rig, frame, plane, speckle, shade_rule, translucent_rule, depth_rule
ENV = dict(centre=(0.0, 0.0, 7.0), radii=(11.0, 11.0, 4.0), power=2.4, wobble=0.05, seed=1.0)
_p, _r = walk((0, 0, 0.22), (0, 0, 1), [dict(length=3.3, bend=6, radius=0.80, wobble=0.012)], pieces=13, radius0=1.0)
CORDS = bundle(_p, _r, count=10, spread=((0, 0.80), (0.2, 0.62), (0.5, 0.50), (0.8, 0.38), (1, 0.28)), twist=0.22, share=0.40, vary=0.25, seed=2.0)
SUBS = []; LIMB_PATHS = []
TIERS = [dict(centre=(0.0, 0.0, 6.6), radii=(4.8, 4.8, 3.4), power=2.2, wobble=0.12, seed=9.0),
         dict(centre=(0.0, 0.0, 5.2), radii=(6.2, 6.2, 1.8), power=2.4, wobble=0.10, seed=1.0),
         dict(centre=(0.0, 0.0, 3.9), radii=(7.0, 7.0, 1.5), power=2.4, wobble=0.10, seed=7.0),
         dict(centre=(0.0, 0.0, 7.6), radii=(5.2, 5.2, 2.4), power=2.4, wobble=0.10, seed=2.0),
         dict(centre=(0.0, 0.0, 9.4), radii=(3.2, 3.2, 1.7), power=2.4, wobble=0.10, seed=3.0),
         dict(centre=(0.0, 0.0, 6.0), radii=(2.8, 2.8, 2.6), power=2.4, wobble=0.10, seed=8.0),
         dict(centre=(4.2, 2.6, 6.4), radii=(2.8, 2.8, 2.0), power=2.4, wobble=0.10, seed=4.0),
         dict(centre=(-4.5, 1.9, 6.4), radii=(2.8, 2.8, 2.0), power=2.4, wobble=0.10, seed=5.0),
         dict(centre=(0.5, -4.8, 6.4), radii=(2.8, 2.8, 2.0), power=2.4, wobble=0.10, seed=6.0)]

GROW_ENV = [ENV, dict(centre=(0.0, 0.0, 3.9), radii=(9.5, 9.5, 1.9), power=2.2, wobble=0.08, seed=1.0)]  # the crown plus a skirt so low limbs have room

# seven limbs layered along the trunk at golden-angle azimuths, lower ones longer and more horizontal, plus the leader
LIMBS = []
for k in range(7):
    t = 0.70 + 0.30 * k / 6.0
    idx = min(int(t * (len(_p) - 1)), len(_p) - 2)
    a = 0.6 + 2.4 * k
    horiz = 1.0 - 0.45 * k / 6.0
    up0 = 1.0 - horiz + (0.70 if k < 3 else 0.45)
    LIMBS.append((idx, (np.cos(a) * horiz, np.sin(a) * horiz, up0)))
LIMBS.append((len(_p) - 1, (0.25, 0.10, 1.0)))
SIDE = dict(forks=2, laterals=1, fork_angle=46.0, lateral_angle=60.0, length=2.6, length_share=0.76, share=0.70,
            min_radius=0.014, pieces=4, curvature=0.16, gravity=0.04, light_seek=0.12, openness=0.55, jitter=0.16, max_members=5000)
LEAD = dict(SIDE, length=2.2, length_share=0.72, min_radius=0.016)
for k, (idx, d0) in enumerate(LIMBS):
    low = max(0.0, 1.0 - k / 3.0)            # the three lowest limbs stay short and thick, tufts at their tips
    wl = 1.0 - 0.20 * low
    q, rr = walk(_p[idx], d0, [dict(length=1.1 * wl, bend=-20, bend_dir=0, radius=0.32, wobble=0.06),
                               dict(length=0.9 * wl, bend=24, bend_dir=35, radius=0.24, wobble=0.06),
                               dict(length=0.8 * wl, bend=-9, bend_dir=70, radius=0.06, wobble=0.06)], pieces=9, radius0=0.40 - 0.08 * low, seed=30 + k)
    CORDS += bundle(q, rr, count=6, spread=((0, 0.22), (1, 0.07)), twist=0.2, share=0.55, vary=0.2, seed=40 + k)
    h = q[-1] - q[-2]
    rules = LEAD if k == len(LIMBS) - 1 else (dict(SIDE, min_radius=0.022, length=2.0, max_members=2500) if k < 3 else SIDE)
    SUBS.append(grow_tree(GROW_ENV, origin=q[-1], direction=h, radius=0.24, seed=3.0 + k, rules=rules))
    thin_k = sum(1 for s_ in SUBS[-1] if s_[3] < 0.045)
    assert len(SUBS[-1]) > 200, 'limb %d grew too little (%d members)' % (k, len(SUBS[-1]))
    print('limb', k, 'members', len(SUBS[-1]), 'thin', thin_k)
    LIMB_PATHS += [(q[i_], q[i_ + 1]) for i_ in range(len(q) - 1)]
_n0 = sum(len(sub) for sub in SUBS)
SUBS = [prune_outside(prune_outside(sub, TIERS, max_radius=0.25, q_max=1.15), TIERS, max_radius=0.09) for sub in SUBS]   # no bare thin tips past the crown boundary
print('pruned', _n0 - sum(len(sub) for sub in SUBS), 'bare tips')
SEGS = [s_ for sub in SUBS for s_ in sub]
for k in range(10):                                  # root flares: the trunk stands on roots, not a melted blob
    a = 0.628 * k + 0.3
    q, rr = walk((np.cos(a) * 0.42, np.sin(a) * 0.42, 0.78), (np.cos(a) * 1.15, np.sin(a) * 1.15, -0.85),
                 [dict(length=1.0, bend=8, radius=0.07, wobble=0.05)], pieces=6, radius0=0.30, seed=70 + k)
    CORDS.append((q, rr, 10.0 + k))
for k in range(7):
    a = 2.4 * k + 0.5; z0 = 0.9 + 0.35 * k
    q, rr = walk((np.cos(a) * 0.42, np.sin(a) * 0.42, z0), (np.cos(a), np.sin(a), 0.35), [dict(length=0.28, bend=25, radius=0.05, wobble=0.03)], pieces=4, radius0=0.13, seed=60 + k)
    CORDS.append((q, rr, 2.0 + k))
assert_connected(SEGS, extra=LIMB_PATHS, max_roots=0)   # one connected tree or the scene fails
print('members', len(SEGS), 'generations', max(s_[4] for s_ in SEGS) + 1, 'connected: ok')
SEGS = taper_tips(SEGS, 0.30)
THICK, THIN = split_thin(SEGS, 0.050)   # the field stops seeing members under this radius; tubes mesh them directly
print('branches', len(SEGS), '=', len(THICK), 'field +', len(THIN), 'tubed twigs')
MEM = Members(CORDS)
RELIEF = dict(depth=0.055, seed=1.0, scales=((0.16, 1.0, 4.0), (0.07, 0.5, 3.0), (0.03, 0.25, 3.0)), width=0.40, warp=0.45, grade=0.45)

def trunk(P):
    d = member_field(P, MEM, blend=0.035, lobes=5, lobe_amp=0.10, relief=RELIEF)
    return np.minimum(d, segments_field(P, THICK, blend=0.05))

# ---- leaves: volume fill through the crown envelope (high-level tool), not a shell on the members
# equal clump budget per limb, placed on that limb's own thin members: a weak limb cannot starve, a strong one cannot hoard
LEAF_AT = []; LEAF_AIM = []
# clump budget follows each limb's thin-member count, so foliage mass is even across the crown
import math
# leaves only on fine twigs and terminals, density and clump size graded by branch order:
# sparse loose tufts on order 6-7, the mass on order 8+ terminals, air left between clumps
LEAF_ORDER = 6
def leaf_weight(sub):
    return math.sqrt(sum(1 for s_ in sub if s_[3] < 0.05 and s_[4] >= LEAF_ORDER))
thin_of = [leaf_weight(sub) for sub in SUBS]
for k, sub in enumerate(SUBS):
    w = thin_of[k] / sum(thin_of)
    from core27 import envelope_q
    for band, frac, clumps, rad, pr in ((6, 7, 0.25, 0.32, 8), (8, 99, 0.75, 0.30, 9)):
        src = [s_ for s_ in sub if band <= s_[4] <= frac and s_[3] < 0.05]
        if src:
            qs = envelope_q(np.array([s_[1] for s_ in src]), ENV)     # foliage lives on the crown's outer shell
            src = [s_ for s_, q_ in zip(src, qs) if 0.50 < q_ < 1.10]
        at, aim = fill_clumps(src, TIERS, clumps=int(5200 * clumps * w), per=pr, radius=rad, thin=0.05,
                              aim_along=0.6, seed=7.0 + k + band * 0.13)
        LEAF_AT.append(at); LEAF_AIM.append(aim)
LEAF_AT = np.vstack(LEAF_AT); LEAF_AIM = np.vstack(LEAF_AIM)
def leafcard(P):
    return leaf_blade(P, length=0.135, width=0.068, curl=0.30, cup=0.50, stalk=0.022, stalk_r=0.003,
                      thick=0.0018, twist=0.30, lobes=4, lobe_depth=0.50)

def ground(P): return plane(P, z=0.0, radius=16.0, thick=0.5, undulate=0.06)
objs = [Obj('trunk', trunk, None), Obj('leafcard', leafcard, None)]
MESHES = {'twigs': tubes(THIN, sides=5)}
INSTANCES = {'leaves': dict(base='leafcard', at=LEAF_AT, aim=LEAF_AIM, scale=(0.6, 1.7), seed=3.0,
                            spin=True, tilt=1.2, jitter=0.012)}

BBOX = ((-8.4, -8.4, -0.06), (8.4, 8.4, 10.2))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.12, floor_gloss=0.06)
scene_form = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
CLOSE = bool(os.environ.get('CLOSE'))
_P = np.array([s_[1] for s_ in THICK] + [s_[0] for s_ in THICK]); _XY = float(np.ceil(np.abs(_P[:, :2]).max() + 0.3)); _ZT = float(np.ceil(_P[:, 2].max() + 0.3))
EXTRACT = {'trunk': [dict(lo=[-1.15, -1.15, -0.06], hi=[1.15, 1.15, 3.0], h=0.011),
                     dict(lo=[-_XY, -_XY, 2.0], hi=[_XY, _XY, 5.0], h=0.045),
                     dict(lo=[-_XY, -_XY, 4.9], hi=[_XY, _XY, _ZT], h=0.050)],
           'leafcard': dict(lo=[-0.085, -0.095, -0.012], hi=[0.105, 0.095, 0.175], h=0.022)}
COLORS = {'trunk': (0.44, 0.36, 0.28), 'twigs': (0.42, 0.35, 0.28), 'leaves': (0.47, 0.59, 0.20), 'leafcard': (0.47, 0.59, 0.20)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
MATERIALS = {'bark': dict(alpha=1.0, spec=0.04, rough=0.9), 'leaf': dict(alpha=1.0, spec=0.22, rough=0.5)}
MATERIALS_OF = {'trunk': 'bark', 'twigs': 'bark', 'leaves': 'leaf', 'leafcard': 'leaf'}
INSTANCE_TINT = {'leaves': dict(spread=0.40, hue=0.14, seed=4.0)}
SPACING = {'trunk': 0.018, 'twigs': 0.0040, 'leaves': 0.0050, 'leafcard': 0.0050}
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
COLOR_RULES = [dict(object='trunk', kind='fn', fn=crack_colour(MEM, RELIEF)),
               dict(object='leaves', kind='fn', fn=depth_rule(TIERS, dark=0.55))]
if os.environ.get('NOLEAVES'):
    INSTANCES = {}; INSTANCE_TINT = {}
    COLOR_RULES = [r for r in COLOR_RULES if r.get('object') != 'leaves']
_R = rig('overcast'); LIGHT = _R['light']; CLAY_KW = dict(_R['clay'])
VIEWS['three4'] = frame(((-7.0, -7.0, 0), (7.0, 7.0, 10.8)), aspect=1.49, fov=34, azimuth=37, elevation=8)

assert_covered(THICK, EXTRACT['trunk'])   # every field member must be inside an extraction region (tubed twigs need no region)
print('extent', _XY, _ZT, 'regions cover all members')
