# A shoe from a plain block, same kit as the head, hand and cup: one target file, one section table.
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
from core11 import *
from core20 import *
import naruto4 as N
CLAY = N.CLAY; lights_form = N.lights_form
lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])
SHOE = form_target(os.path.join(ROOT, 'targets', 'shoe.json'))
LO, HI = SHOE['start']['lo'], SHOE['start']['hi']
def block(P):
    return box(P, (np.asarray(LO) + np.asarray(HI)) / 2.0, (np.asarray(HI) - np.asarray(LO)) / 2.0, 0.003)
SDF = lambda P: form_solid(P, SHOE, None, block)
def BB(f, lo, hi, m=0.01):
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = (lo + hi) / 2.0; r = float(np.linalg.norm(hi - c)) + m
    return lambda P: np.maximum(f(P), np.linalg.norm(P - c, axis=1) - r)
objs = [Obj('shoe', BB(SDF, LO, HI), CLAY)]
BBOX = ((-0.19, -0.11, -0.02), (0.19, 0.11, 0.15))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
scene_form = Scene(objs, lights_form, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
COLORS = {'shoe': (0.80, 0.78, 0.74)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
VIEWS = dict(N.VIEWS)
VIEWS['side'] = dict(pos=(0.0, -1.30, 0.05), target=(0.0, 0.0, 0.048), fov=22)
VIEWS['front'] = dict(pos=(-0.62, 0.0, 0.06), target=(0.0, 0.0, 0.048), fov=22)
VIEWS['three4'] = dict(pos=(-0.95, -0.95, 0.55), target=(0.0, 0.0, 0.045), fov=24)
VIEWS['top'] = dict(pos=(-0.02, -0.02, 1.20), target=(0.0, 0.0, 0.030), fov=22)
EXTRACT = {'shoe': dict(lo=LO, hi=HI, h=0.0015)}
