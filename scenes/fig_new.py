# A new figure, built from a rig of numbers (rigs/naruto_new.json), every part its own surface.
# No part is blended into another: jacket, sleeves, collar, pants, hands, head, hair, band are separate.
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
from core11 import *
from human_rig import *
import naruto4 as N

RIG = json.load(open(os.path.join(ROOT, 'rigs', 'naruto_new.json')))
L = rig_landmarks(RIG); u = L['hu']
CLAY = N.CLAY; lights = N.lights; lights_form = N.lights_form
VIEWS = dict(N.VIEWS)

def B(f, c, r):
    """Bound a field to a ball so it is only evaluated where it lives."""
    c = np.asarray(c, float)
    def g(P):
        return np.maximum(f(P), np.linalg.norm(P - c, axis=1) - r)
    return g

# ---- body: skin only. torso, two arms, two legs, one field.
torso = lambda P: rig_torso(P, RIG)
armf = {sy: (lambda P, sy=sy: rig_arm(P, RIG, sy)) for sy in (1, -1)}
legf = {sy: (lambda P, sy=sy: rig_leg(P, RIG, sy)) for sy in (1, -1)}
def body(P):
    d = torso(P)
    for sy in (1, -1):
        d = np.minimum(d, armf[sy](P)); d = np.minimum(d, legf[sy](P))
    return d

# ---- head: skull from the rig, then planes and sculpt moves, all numbers
from core15 import facet_cut
_F = RIG['face']
hc, H, W, D = L['head_centre'], L['head_h'], L['head_w'], L['head_d']
chin_z = L['chin'][2]
def _pt(x, y, z):  # face point: x forward from the head centre, y side, z from the chin in head heights
    return (hc[0] + x * D, y * W, chin_z + z * H)
_FACETS = [(_pt(0.30, 0.00, 0.10), (1, 0, -0.55), 0.016),   # chin plane
           (_pt(0.26, 0.62, 0.24), (0.55, 0.83, -0.10), 0.020),  # jaw plane left
           (_pt(0.26, -0.62, 0.24), (0.55, -0.83, -0.10), 0.020),
           (_pt(0.34, 0.72, 0.50), (0.9, 0.45, 0.05), 0.014),  # cheekbone left
           (_pt(0.34, -0.72, 0.50), (0.9, -0.45, 0.05), 0.014),
           (_pt(0.36, 0.00, 0.66), (1, 0, 0.10), 0.010),       # brow plane
           (_pt(-0.10, 0.75, 0.62), (-0.6, 0.80, 0.0), 0.016),  # temple left
           (_pt(-0.10, -0.75, 0.62), (-0.6, -0.80, 0.0), 0.016),
           (_pt(-0.30, 0.00, 0.86), (-0.7, 0, 0.7), 0.014)]    # crown plane
_HEAD_SC = [
    dict(kind='cut', at=_pt(0.34, 0.40, 0.46), size=(0.030, 0.026), amount=0.010, axis='x', soft=0.5),   # eye socket
    dict(kind='cut', at=_pt(0.34, -0.40, 0.46), size=(0.030, 0.026), amount=0.010, axis='x', soft=0.5),
    dict(kind='add', at=_pt(0.30, 0.00, 0.44), size=(0.020, 0.030), amount=0.010, axis='x'),            # nose bridge
    dict(kind='add', at=_pt(0.30, 0.00, 0.30), size=(0.022, 0.020), amount=0.012, axis='x'),            # nose tip
    dict(kind='cut', at=_pt(0.30, 0.00, 0.24), size=(0.026, 0.010), amount=0.006, axis='x', soft=0.4),   # under nose
    dict(kind='add', at=_pt(0.28, 0.00, 0.20), size=(0.024, 0.008), amount=0.006, axis='x'),            # upper lip
    dict(kind='add', at=_pt(0.28, 0.00, 0.15), size=(0.024, 0.008), amount=0.005, axis='x'),            # lower lip
    dict(kind='cut', at=_pt(0.28, 0.00, 0.175), size=(0.026, 0.004), amount=0.005, axis='x', soft=0.4),  # mouth line
]
def head(P):
    d = rig_head(P, RIG)
    d = facet_cut(d, hc, [f[1] for f in _FACETS], [f[2] for f in _FACETS], k=0.010)
    return sculpt(d, P, _HEAD_SC)

# ---- jacket, sleeves, collar, pants: shells over the skin, each trimmed by its own region
def _region(P, lo=None, hi=None, ball=None):
    r = np.full(len(P), -1.0)
    if lo is not None: r = np.maximum(r, lo - P[:, 2])
    if hi is not None: r = np.maximum(r, P[:, 2] - hi)
    if ball is not None:
        c, rad = ball; r = np.maximum(r, np.linalg.norm(P - np.asarray(c, float), axis=1) - rad)
    return r
JK_OFF, SL_OFF, PT_OFF = 0.020, 0.024, 0.020
def jacket(P): return shell_offset(torso(P), P, JK_OFF, _region(P, lo=L['hip'][2] + 0.06, hi=L['neck'][2] - 0.02), rim=0.004, rim_h=0.005)
def collar(P): return shell_offset(torso(P), P, JK_OFF + 0.006, _region(P, lo=L['neck'][2] - 0.05, hi=L['neck'][2] + 0.02), rim=0.003, rim_h=0.004)
def sleeve(sy):
    ch = [np.array(L['shoulder_joint']) * np.array([1, sy, 1]), np.array(L['elbow']) * np.array([1, sy, 1]), np.array(L['wrist']) * np.array([1, sy, 1])]
    def f(P):
        return shell_offset(armf[sy](P), P, SL_OFF, _region(P, lo=None, hi=ch[0][2] + 0.02, ball=(ch[2] + (ch[2] - ch[1]) * 0.30, 0.30)), rim=0.004, rim_h=0.005)
    return f
def pants(P): return shell_offset(np.minimum(torso(P), np.minimum(legf[1](P), legf[-1](P))), P, PT_OFF, _region(P, lo=None, hi=L['waist'][2] + 0.02), rim=0.004, rim_h=0.005)
def hands(P):
    return np.minimum(rig_hand(P, RIG, 1), rig_hand(P, RIG, -1))
def sandals(P):
    return np.minimum(rig_foot(P, RIG, 1), rig_foot(P, RIG, -1))
def eyes(P):
    fp = rig_face_points(RIG); out = None
    for c in fp['eye']:
        e = ellipsoid(P, V3(c[0] - 0.004, c[1], c[2]), V3(0.013, 0.020, 0.017))
        out = e if out is None else np.minimum(out, e)
    return out

objs = [Obj('body', B(body, (0, 0, 0.88), 0.95), CLAY),
        Obj('hands', B(hands, (0, 0.75, 0.86), 0.30), CLAY),
        Obj('head', B(head, (0, 0, L['head_centre'][2]), 0.20), CLAY),
        Obj('eyes', B(eyes, (0, 0, rig_face_points(RIG)['eye'][0][2]), 0.14), CLAY),
        Obj('jacket', B(jacket, (0, 0, 1.18), 0.36), CLAY),
        Obj('sleeveL', B(sleeve(1), (0, 0.55, 1.10), 0.36), CLAY),
        Obj('sleeveR', B(sleeve(-1), (0, -0.55, 1.10), 0.36), CLAY),
        Obj('collar', B(collar, (0, 0, L['neck'][2]), 0.14), CLAY),
        Obj('pants', B(pants, (0, 0, 0.62), 0.55), CLAY),
        Obj('sandals', B(sandals, (0, 0, 0.10), 0.28), CLAY)]
BBOX = ((-0.55, -0.55, -0.02), (0.55, 0.55, 1.90))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.26, floor_gloss=0.20)
scene_form = Scene(objs, lights_form, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
COLORS = {'body': (0.96, 0.78, 0.62), 'head': (0.98, 0.80, 0.64), 'hands': (0.96, 0.78, 0.62),
          'jacket': (0.98, 0.52, 0.10), 'sleeveL': (0.98, 0.52, 0.10), 'sleeveR': (0.98, 0.52, 0.10),
          'pants': (0.98, 0.52, 0.10), 'collar': (0.12, 0.22, 0.55), 'eyes': (0.12, 0.35, 0.85), 'sandals': (0.12, 0.18, 0.45)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
VIEWS['fullfrontform'] = dict(pos=(4.2, 0.0, 1.00), target=(0.0, 0.0, 0.86), fov=26)
VIEWS['full34form'] = dict(pos=(3.4, 2.4, 1.10), target=(0.0, 0.0, 0.86), fov=26)
