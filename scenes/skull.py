# A plain block, carved into a head by target files of numbers. Nothing here knows what a head is:
# the targets carry the shape, the solver closes the loop, the block is just the material.
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
from core11 import *
from core20 import *
import core21 as C21
import naruto4 as N

CLAY = N.CLAY; lights_form = N.lights_form
lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])
HEAD = form_target(os.path.join(ROOT, 'targets', 'skull.json'))
HAIR = form_target(os.path.join(ROOT, 'targets', 'anime_hair.json'))
LO, HI = HEAD['start']['lo'], HEAD['start']['hi']
def block(P):
    return box(P, (np.asarray(LO) + np.asarray(HI)) / 2.0, (np.asarray(HI) - np.asarray(LO)) / 2.0, HEAD['start'].get('r', 0.004))
KNOBS = {'w': 1.0, 'd': 1.0, 'chin': 1.0, 'jaw': 1.0, 'cheek': 1.0, 'temple': 1.0}
KNOBS.update(HEAD.get('knobs') or {})
def build(kn):
    return lambda P: form_solid(P, HEAD, kn, block)
KNOBS, ERR, ROWS, HIST = solve(build, HEAD, KNOBS, LO, HI, rounds=7)
print('solved knobs', {k: round(v, 3) for k, v in KNOBS.items()}, 'error', round(ERR, 5))
print('numbers', ROWS)
STAGE = os.environ.get('STAGE', 'cube')
_BASE = lambda P: form_solid(P, HEAD, KNOBS, block)
# clay: material added on top of the carved face, placed where the face under it is
CLAY = json.load(open(os.path.join(ROOT, 'targets', 'clay_face.json')))
_LUMPS = C21.resolve_lumps(_BASE, CLAY['lumps'], LO, HI)
_PASS0 = lambda P: C21.clay_pass(_BASE, P, dict(CLAY, lumps=_LUMPS), LO, HI)
BIG = json.load(open(os.path.join(ROOT, 'targets', 'face_pass_big.json')))
_BIG = dict(BIG, lumps=C21.resolve_lumps(_PASS0, BIG['lumps'], LO, HI))
# pass 1 is off by default until it stops regressing: it punched slits at the cheeks and drew a ring
# around the nose. BIGPASS=1 turns it on for the next attempt.
SDF = block if STAGE == 'cube' else ((lambda P: C21.clay_pass(_PASS0, P, _BIG, LO, HI))
                                    if os.environ.get('BIGPASS') == '1' else _PASS0)
# the gate numbers above are measured on the carved mass, before the clay ops add material. The
# finished surface is what the eye sees, so it is measured and printed too.
ROWS_FIN = measure(SDF, HEAD, LO, HI)
print('finished numbers', ROWS_FIN)
TARGET_PATH = os.path.join(ROOT, 'targets', 'skull.json')


def rebuild(target=None):
    """The finished field from a target dict, so a fitting loop can change numbers and measure again.
    Any scene can expose this; the fitter only needs the field back."""
    t = HEAD if target is None else target
    base = lambda P: form_solid(P, t, KNOBS, block)
    lumps = C21.resolve_lumps(base, CLAY['lumps'], LO, HI)
    return lambda P: C21.clay_pass(base, P, dict(CLAY, lumps=lumps), LO, HI)


HAIRSDF = lambda P: form_solid(P, HAIR, None)
# the eye sits further back and flatter in depth, so the lids cover its top and bottom and the ink
# outline shows an opening instead of a ring around a ball
E = {'x':-0.0740,'y':0.052,'z':0.1414,'radii':[0.0085,0.012,0.011]}
def eyesdf(P):
    r = np.asarray(E['radii'], float); c = np.array([E['x'], E['y'], E['z']], float)
    a = ellipsoid(P, c, r); b = ellipsoid(P, c * np.array([1, -1, 1]), r)
    return np.minimum(a, b)
def BB(f, lo, hi, m=0.01):
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = (lo + hi) / 2.0; r = float(np.linalg.norm(hi - c)) + m
    return lambda P: np.maximum(f(P), np.linalg.norm(P - c, axis=1) - r)
objs = [Obj('form', BB(SDF, LO, HI), CLAY)]
SHOW_EYES = os.environ.get('EYES', '0') == '1'
if STAGE != 'cube' and SHOW_EYES:
    objs += [Obj('eye', BB(eyesdf, [-0.11, -0.09, 0.09], [-0.07, 0.09, 0.18]), CLAY)]
    for pt in []:
        a = np.asarray(pt['at'], float); sz = np.asarray(pt['size'], float)
        lo_, hi_ = a - sz, a + sz
        if pt.get('kind') == 'capsule':
            b = a + np.asarray(pt.get('to', (0, 0, 0)), float); r1 = float(pt.get('r1', sz[0]))
            lo_ = np.minimum(lo_, b - r1); hi_ = np.maximum(hi_, b + r1)
        if pt.get('mirror'): lo_[1] = -max(abs(lo_[1]), abs(hi_[1])); hi_[1] = -lo_[1]
        objs.append(Obj(pt['name'], BB(lambda Q, pt=pt: part_solid(Q, pt), lo_, hi_), CLAY))
BBOX = ((-0.30, -0.30, -0.02), (0.30, 0.30, 0.34))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.20, floor_gloss=0.12)
scene_form = Scene(objs, lights_form, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
FIELD_NORMALS = True
SPACING = {'form': 0.0011, 'hair': 0.0022, 'eye': 0.0008}
COLORS = {'form': (0.86, 0.84, 0.80), 'hair': (0.19, 0.17, 0.23), 'eye': (0.96, 0.95, 0.97)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
# Paint is what makes a face read at full size: the geometry gives the form, the ink gives the shape,
# and the colour gives the eye, the brow and the mouth line. All of it is numbers in this list.
MOUTH = [[-0.086, -0.0303, 0.0496], [-0.087, -0.016, 0.0518], [-0.088, 0.0, 0.0522], [-0.087, 0.016, 0.0518], [-0.086, 0.0303, 0.0496]]
BROW_L = [[-0.092, 0.016, 0.1616], [-0.095, 0.040, 0.1666], [-0.092, 0.062, 0.1636]]
BROW_R = [[-0.092, -0.016, 0.1616], [-0.095, -0.040, 0.1666], [-0.092, -0.062, 0.1636]]
COLOR_RULES = [
    {'object': 'eye', 'kind': 'rings', 'axis': (-1.0, 0.0, 0.0), 'split': 1,
     'rings': [(0.30, (0.12, 0.10, 0.12)), (0.78, (0.36, 0.30, 0.28)), (3.2, (0.97, 0.96, 0.95))]},
    {'object': 'form', 'kind': 'curves', 'polylines': [BROW_L, BROW_R], 'width': 0.0072,
     'color': (0.21, 0.15, 0.16), 'proj_dir': (-1, 0, 0)},
]
# toon: warm shadow bands on skin instead of the default cool ones, so the face does not go mauve
# One band edge, and the normal field for the bands blurred hard: graded bands over a surface with
# small bumps made every bump a patch (tried three edges, clearly worse). The bands follow the big
# form only; the ink keeps its own barely-blurred field for the lip line and the lids.
TOON_KW = {'shadow_tints': ((0.74, 0.62, 0.58), (0.90, 0.85, 0.80)), 'ink': (0.10, 0.06, 0.06),
           'band_edges': (0.25,), 'smooth': 16.0, 'line_smooth': 0.9, 'outline': (2.5, 1.4),
           'normal_jump': 0.30}
# clay: one matte material under a soft hemisphere plus a wrapped key from the front left, so the
# form turns gradually. Numbers only; any scene can carry its own set.
CLAY_KW = {'wrap': 0.60, 'ambient': 0.42, 'key': 0.60, 'fill': 0.14, 'fill_dir': (0.75, 0.35, 0.15),
           'sky': (0.74, 0.75, 0.82), 'ground': (0.76, 0.68, 0.58),
           'ao': 0.50, 'ao_scale': 0.010, 'ao_radius': 7.0, 'rim': 0.10, 'rim_power': 3.0,
           'smooth': 2.0, 'ink': 0.0, 'paint_mix': 0.45, 'bg': (0.96, 0.95, 0.93), 'bg_bottom': (0.90, 0.89, 0.87)}
HZ = 0.135
VIEWS = dict(N.VIEWS)
VIEWS['front'] = dict(pos=(-1.55, 0.0, HZ + 0.02), target=(0.0, 0.0, HZ - 0.01), fov=26)
VIEWS['three4'] = dict(pos=(-1.28, 1.02, HZ + 0.08), target=(0.0, 0.0, HZ - 0.01), fov=26)
VIEWS['side'] = dict(pos=(0.0, 1.55, HZ + 0.02), target=(0.0, 0.0, HZ - 0.01), fov=26)
VIEWS['back'] = dict(pos=(1.55, 0.0, HZ + 0.02), target=(0.0, 0.0, HZ - 0.01), fov=26)
VIEWS['nosef'] = dict(pos=(-0.62, 0.0, 0.095), target=(-0.085, 0.0, 0.088), fov=16)
VIEWS['nose34'] = dict(pos=(-0.50, 0.30, 0.130), target=(-0.085, 0.0, 0.090), fov=16)
VIEWS['ear'] = dict(pos=(-0.10, 0.50, 0.150), target=(-0.004, 0.078, 0.125), fov=14)
VIEWS['mouth'] = dict(pos=(-0.45, 0.0, 0.060), target=(-0.085, 0.0, 0.060), fov=15)
VIEWS['eye'] = dict(pos=(-0.34, 0.12, 0.150), target=(-0.082, 0.050, 0.130), fov=16)
VIEWS['mouth34'] = dict(pos=(-0.40, 0.22, 0.085), target=(-0.085, 0.0, 0.060), fov=16)
VIEWS['ear34'] = dict(pos=(-0.40, 0.40, 0.165), target=(-0.010, 0.078, 0.125), fov=16)
# What the shape has to cover, from the measured photo: front width in millimetres at a height in
# millimetres. The silhouette gate fails when a row is off by more than tol_mm.
SIL = {'tol_mm': 6.0,
       'front': [[141.4, 184.0], [110.0, 184.0], [28.0, 138.0]]}
EXTRACT = {'form': dict(lo=LO, hi=HI, h=float(os.environ.get('HFORM', 0.0012))),
           'hair': dict(lo=HAIR['start']['lo'], hi=HAIR['start']['hi'], h=0.0018),
           'eye': dict(lo=[-0.11, -0.09, 0.09], hi=[-0.07, 0.09, 0.18], h=0.0008),
           'ear': dict(lo=[-0.02, -0.11, 0.08], hi=[0.02, 0.11, 0.16], h=0.0012),
           'neck': dict(lo=[-0.05, -0.06, -0.15], hi=[0.07, 0.06, 0.02], h=0.0025)}
