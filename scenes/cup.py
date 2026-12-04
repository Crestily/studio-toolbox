# A cup from a plain block, same kit as the head: a target file, a section table, a subtracted inner solid.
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
CUP = form_target(os.path.join(ROOT, 'targets', 'cup.json'))
LO, HI = CUP['start']['lo'], CUP['start']['hi']
def block(P):
    return box(P, (np.asarray(LO) + np.asarray(HI)) / 2.0, (np.asarray(HI) - np.asarray(LO)) / 2.0, 0.003)
_BASE = lambda P: form_solid(P, CUP, None, block)
CLAY = json.load(open(os.path.join(ROOT, 'targets', 'cup_clay.json')))
_LUMPS = CLAY['lumps']
SDF = lambda P: C21.clay_lumps(_BASE, P, _LUMPS, LO, HI)
def BB(f, lo, hi, m=0.01):
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = (lo + hi) / 2.0; r = float(np.linalg.norm(hi - c)) + m
    return lambda P: np.maximum(f(P), np.linalg.norm(P - c, axis=1) - r)
objs = [Obj('cup', BB(SDF, [LO[0], LO[1]-0.045, LO[2]], [HI[0], HI[1]+0.045, HI[2]]), CLAY)]
BBOX = ((-0.12, -0.12, -0.02), (0.12, 0.12, 0.16))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
scene_form = Scene(objs, lights_form, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
COLORS = {'cup': (0.86, 0.84, 0.80)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
VIEWS = dict(N.VIEWS)
VIEWS['front'] = dict(pos=(-0.62, 0.02, 0.09), target=(0.0, 0.018, 0.055), fov=27)
VIEWS['three4'] = dict(pos=(-0.46, 0.36, 0.19), target=(0.0, 0.012, 0.055), fov=27)
EXTRACT = {'cup': dict(lo=[LO[0], LO[1]-0.045, LO[2]], hi=[HI[0], HI[1]+0.045, HI[2]], h=0.0012)}
