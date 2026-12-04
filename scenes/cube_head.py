# A plain block, carved into a head by target files of numbers. Nothing here knows what a head is:
# the targets carry the shape, the solver closes the loop, the block is just the material.
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
from core11 import *
from core20 import *
import naruto4 as N

CLAY = N.CLAY; lights = N.lights; lights_form = N.lights_form
HEAD = form_target(os.path.join(ROOT, 'targets', 'anime_head.json'))
HAIR = form_target(os.path.join(ROOT, 'targets', 'anime_hair.json'))
LO, HI = HEAD['start']['lo'], HEAD['start']['hi']
def block(P):
    return box(P, (np.asarray(LO) + np.asarray(HI)) / 2.0, (np.asarray(HI) - np.asarray(LO)) / 2.0, HEAD['start'].get('r', 0.004))
KNOBS = {'w': 1.20, 'd': 0.80, 'chin': 1.0, 'jaw': 1.0, 'cheek': 1.0, 'temple': 1.0}
def build(kn):
    return lambda P: form_solid(P, HEAD, kn, block)
KNOBS, ERR, ROWS, HIST = solve(build, HEAD, KNOBS, LO, HI, rounds=7)
print('solved knobs', {k: round(v, 3) for k, v in KNOBS.items()}, 'error', round(ERR, 5))
print('numbers', ROWS)
STAGE = os.environ.get('STAGE', 'head')
SDF = block if STAGE == 'cube' else (lambda P: form_solid(P, HEAD, KNOBS, block))
HAIRSDF = lambda P: form_solid(P, HAIR, None)
E = HEAD['eyes']
def eyesdf(P):
    r = np.asarray(E['radii'], float); c = np.array([E['x'], E['y'], E['z']], float)
    a = ellipsoid(P, c, r); b = ellipsoid(P, c * np.array([1, -1, 1]), r)
    return np.minimum(a, b)
def BB(f, lo, hi, m=0.01):
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = (lo + hi) / 2.0; r = float(np.linalg.norm(hi - c)) + m
    return lambda P: np.maximum(f(P), np.linalg.norm(P - c, axis=1) - r)
objs = [Obj('form', BB(SDF, LO, HI), CLAY)]
if STAGE != 'cube':
    objs += [Obj('hair', BB(HAIRSDF, HAIR['start']['lo'], HAIR['start']['hi']), CLAY),
             Obj('eye', BB(eyesdf, [-0.11, -0.09, 0.09], [-0.07, 0.09, 0.18]), CLAY)]
    for pt in HEAD.get('parts', []):
        if pt['name'] == 'neck': continue
        lo_ = [pt['at'][k] - pt['size'][k] for k in range(3)]; hi_ = [pt['at'][k] + pt['size'][k] for k in range(3)]
        if pt.get('mirror'): lo_[1] = -hi_[1]
        objs.append(Obj(pt['name'], BB(lambda Q, pt=pt: part_solid(Q, pt), lo_, hi_), CLAY))
BBOX = ((-0.30, -0.30, -0.02), (0.30, 0.30, 0.34))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.20, floor_gloss=0.12)
scene_form = Scene(objs, lights_form, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
SPACING = {'form': 0.0016, 'hair': 0.0022, 'eye': 0.0010}
COLORS = {'form': (0.86, 0.84, 0.80), 'hair': (0.19, 0.17, 0.23), 'eye': (0.96, 0.95, 0.97), 'ear': (0.84, 0.82, 0.78)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
COLOR_RULES = [{'object': 'eye', 'kind': 'rings', 'axis': [-1.0, 0.0, 0.0], 'split': 1,
                'rings': [[1.45, [0.13, 0.12, 0.19]], [3.2, [0.96, 0.95, 0.97]]],
                'spot': [0.55, 0.10, [1.0, 1.0, 1.0]]}]
HZ = 0.135
VIEWS = dict(N.VIEWS)
VIEWS['front'] = dict(pos=(-1.55, 0.0, HZ + 0.02), target=(0.0, 0.0, HZ - 0.01), fov=26)
VIEWS['three4'] = dict(pos=(-1.28, 1.02, HZ + 0.08), target=(0.0, 0.0, HZ - 0.01), fov=26)
VIEWS['side'] = dict(pos=(0.0, 1.55, HZ + 0.02), target=(0.0, 0.0, HZ - 0.01), fov=26)
EXTRACT = {'form': dict(lo=LO, hi=HI, h=0.0015),
           'hair': dict(lo=HAIR['start']['lo'], hi=HAIR['start']['hi'], h=0.0018),
           'eye': dict(lo=[-0.11, -0.09, 0.09], hi=[-0.07, 0.09, 0.18], h=0.0010),
           'ear': dict(lo=[-0.02, -0.11, 0.08], hi=[0.02, 0.11, 0.16], h=0.0012)}
