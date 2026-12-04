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
_HEAD_F = facet_cut(lambda P: rig_head(P, RIG), hc, [f[1] for f in _FACETS], [f[2] for f in _FACETS], k=0.010)
def head(P):
    return sculpt(_HEAD_F(P), P, _HEAD_SC)

# ---- jacket, sleeves, collar, pants: shells over the skin, each trimmed by its own region
def _region(P, lo=None, hi=None, ball=None):
    r = np.full(len(P), -1.0)
    if lo is not None: r = np.maximum(r, lo - P[:, 2])
    if hi is not None: r = np.maximum(r, P[:, 2] - hi)
    if ball is not None:
        c, rad = ball; r = np.maximum(r, rad - np.linalg.norm(P - np.asarray(c, float), axis=1))
    return r
JK_OFF, SL_OFF, PT_OFF = 0.022, 0.024, 0.014
_JK_EASE = 0.026
def jacket_loft(P):
    hw = lambda k: L[k + '_w'] / 2 + _JK_EASE
    hd = lambda k: L[k + '_d'] / 2 + _JK_EASE
    st = [(L['hip'][2] - 0.085, 0.0, 0.0, hd('hip') * 0.94, hw('hip') * 0.94, 2.4),
          (L['hip'][2] + 0.010, 0.0, 0.0, hd('hip'), hw('hip'), 2.4),
          (L['waist'][2], -0.004, 0.0, hd('waist') * 0.97, hw('waist') * 0.97, 2.2),
          (L['chest'][2], 0.006, 0.0, hd('chest'), hw('chest'), 2.5),
          (L['shoulder'][2] - 0.020, 0.0, 0.0, hd('shoulder') * 0.94, hw('shoulder') * 0.92, 2.4),
          (L['shoulder'][2] + 0.020, 0.0, 0.0, hd('neck') * 1.9, hw('neck') * 2.05, 2.2),
          (L['neck'][2] - 0.010, 0.0, 0.0, hd('neck') * 1.10, hw('neck') * 1.15, 2.2)]
    return loft_sections(P, 'z', st, power=2.4, cap=0.020)
def collar_loft(P):
    hw, hd = L['neck_w'] / 2 + 0.020, L['neck_d'] / 2 + 0.018
    st = [(L['neck'][2] - 0.035, 0.0, 0.0, hd * 1.06, hw * 1.06, 2.2),
          (L['neck'][2] + 0.020, 0.0, 0.0, hd, hw, 2.2)]
    return loft_sections(P, 'z', st, power=2.2, cap=0.010)
def sleeve_loft(sy):
    ch = [np.array(L['shoulder_joint']) * np.array([1, sy, 1]), np.array(L['elbow']) * np.array([1, sy, 1]), np.array(L['wrist']) * np.array([1, sy, 1])]
    r = L['radii']
    def f(P):
        return jointed_chain(P, [tuple(ch[0]), tuple(ch[1]), tuple(ch[2])],
                             [r['upper_arm'] + 0.022, r['elbow'] + 0.022, r['forearm'] + 0.018, r['wrist'] + 0.012], k=0.016)
    return f
def pants_loft(P):
    hw = lambda k: L[k + '_w'] / 2 + 0.018
    hd = lambda k: L[k + '_d'] / 2 + 0.018
    st = [(L['crotch_z'] - 0.030, 0.0, 0.0, hd('hip') * 0.86, hw('hip') * 0.86, 2.4),
          (L['hip'][2] - 0.030, 0.0, 0.0, hd('hip'), hw('hip'), 2.4),
          (L['waist'][2] - 0.010, -0.002, 0.0, hd('waist'), hw('waist'), 2.2)]
    return loft_sections(P, 'z', st, power=2.4, cap=0.020)
def pantleg_loft(sy):
    p0 = np.array(L['hip_joint']) * np.array([1, sy, 1]); p1 = np.array(L['knee_joint']) * np.array([1, sy, 1]); p2 = np.array(L['ankle_joint']) * np.array([1, sy, 1])
    r = L['radii']
    def f(P):
        return jointed_chain(P, [tuple(p0 + np.array([0, 0, 0.02])), tuple(p1), tuple(p2 + np.array([0, 0, 0.02]))],
                             [r['thigh'] + 0.020, r['knee'] + 0.020, r['calf'] + 0.018, r['ankle'] + 0.016], k=0.016)
    return f
def jacket(P): return shell_offset(torso(P), P, JK_OFF, _region(P, lo=L['hip'][2] + 0.05, hi=L['neck'][2] - 0.02), rim=0.0, rim_h=0.0)
def collar(P): return shell_offset(torso(P), P, JK_OFF + 0.006, _region(P, lo=L['neck'][2] - 0.05, hi=L['neck'][2] + 0.02), rim=0.0, rim_h=0.0)
_BROWZ = chin_z + float(RIG['face']['brow_z']) * H
def hair_shell(P):                      # the hair mass: a shell over the skull, cut at the brow
    return shell_offset(rig_head(P, RIG), P, 0.034, _region(P, lo=_BROWZ - 0.020), rim=0.0, rim_h=0.0)
def band(P):                            # headband: a slab over the hair shell at the brow
    return np.maximum(np.abs(hair_shell(P) - 0.004) - 0.005, np.abs(P[:, 2] - (_BROWZ + 0.020)) - 0.016)
def plate(P):                           # the metal plate at the front of the band
    return np.maximum(np.abs(hair_shell(P) - 0.010) - 0.004,
                      np.maximum(np.abs(P[:, 1]) - 0.042, np.abs(P[:, 2] - (_BROWZ + 0.020)) - 0.022))
def sleeve(sy):
    ch = [np.array(L['shoulder_joint']) * np.array([1, sy, 1]), np.array(L['elbow']) * np.array([1, sy, 1]), np.array(L['wrist']) * np.array([1, sy, 1])]
    def f(P):
        return shell_offset(armf[sy](P), P, SL_OFF, _region(P, lo=ch[2][2] - 0.02, hi=ch[0][2] + 0.055), rim=0.0, rim_h=0.0)
    return f
def _neck_hole(P):
    c = np.array([L['neck'][0], 0.0, L['neck'][2] + 0.02])
    return L['neck_w'] * 0.62 - np.linalg.norm((P - c) * np.array([1.0, 1.6, 1.0]), axis=1)
def jacket2(P): return shell_offset(torso(P), P, JK_OFF, np.maximum(_region(P, lo=L['hip'][2] + 0.05, hi=L['shoulder'][2] - 0.03), _neck_hole(P)), rim=0.0, rim_h=0.0)
def pants_hip(P): return shell_offset(torso(P), P, PT_OFF, _region(P, lo=L['hip'][2] - 0.08, hi=L['waist'][2] - 0.02), rim=0.0, rim_h=0.0)
def pantleg(sy):
    def f(P): return shell_offset(legf[sy](P), P, PT_OFF, _region(P, lo=None, hi=L['hip'][2] + 0.06), rim=0.0, rim_h=0.0)
    return f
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
        Obj('hands', B(hands, (0.02, 0.26, 0.86), 0.30), CLAY),
        Obj('head', B(head, (0, 0, L['head_centre'][2]), 0.20), CLAY),
        Obj('eyes', B(eyes, (0, 0, rig_face_points(RIG)['eye'][0][2]), 0.14), CLAY),
        Obj('jacket', B(jacket_loft, (0, 0, 1.18), 0.40), CLAY),
        Obj('sleeveL', B(sleeve_loft(1), (0.03, 0.26, 1.10), 0.34), CLAY),
        Obj('sleeveR', B(sleeve_loft(-1), (0.03, -0.26, 1.10), 0.34), CLAY),
        Obj('collar', B(collar_loft, (0, 0, L['neck'][2]), 0.13), CLAY),
        Obj('pants_hip', B(pants_loft, (0, 0, L['hip'][2] + 0.02), 0.26), CLAY),
        Obj('pantlegL', B(pantleg_loft(1), (0.02, 0.08, 0.60), 0.48), CLAY),
        Obj('pantlegR', B(pantleg_loft(-1), (0.02, -0.08, 0.60), 0.48), CLAY),
        Obj('sandals', B(sandals, (0, 0, 0.10), 0.28), CLAY),
        Obj('hair', B(hair_shell, (0, 0, L['head_centre'][2]), 0.22), CLAY),
        Obj('band', B(band, (0, 0, _BROWZ + 0.02), 0.16), CLAY),
        Obj('plate', B(plate, (0, 0, _BROWZ + 0.02), 0.14), CLAY)]
_C = (0.0, 0.0, float(L['head_centre'][2]))
STRANDS = {'hair': dict(surface='head', keep_out=['head', 'body', 'jacket'], style=[
    dict(roots=dict(n=150, include=[((0, 0, 1), _BROWZ + 0.03)], exclude=[]),
         grow=dict(length=0.10, lead=0.45, out=0.35, gravity=0.8, curl=0.0, centre=_C, noise=0.02),
         clump=dict(children=6, radius=0.020, tighten=0.85), shape=dict(width=0.010, taper=0.85, flat=0.5)),
    dict(roots=dict(n=40, include=[((0, 0, 1), _BROWZ + 0.13)]),
         grow=dict(length=0.15, lead=0.40, up=0.60, out=0.35, centre=_C, length_var=0.25),
         clump=dict(children=5, radius=0.022, tighten=0.92), shape=dict(width=0.016, taper=0.95, flat=0.6)),
    dict(roots=dict(n=45, include=[((0, 0, 1), _BROWZ + 0.02)]),
         grow=dict(length=0.055, lead=0.55, up=0.10, out=0.30, gravity=0.4, centre=_C),
         clump=dict(children=4, radius=0.014, tighten=0.85), shape=dict(width=0.009, taper=0.9, flat=0.5))])}
BBOX = ((-0.55, -0.55, -0.02), (0.55, 0.55, 1.90))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.26, floor_gloss=0.20)
scene_form = Scene(objs, lights_form, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
COLORS = {'body': (0.96, 0.78, 0.62), 'head': (0.98, 0.80, 0.64), 'hands': (0.96, 0.78, 0.62),
          'jacket': (0.98, 0.52, 0.10), 'sleeveL': (0.98, 0.52, 0.10), 'sleeveR': (0.98, 0.52, 0.10),
          'pants_hip': (0.98, 0.52, 0.10), 'pantlegL': (0.98, 0.52, 0.10), 'pantlegR': (0.98, 0.52, 0.10), 'collar': (0.12, 0.22, 0.55), 'eyes': (0.12, 0.35, 0.85), 'sandals': (0.12, 0.18, 0.45), 'hair': (1.0, 0.85, 0.18), 'band': (0.12, 0.22, 0.55), 'plate': (0.72, 0.75, 0.82)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
VIEWS['fullfrontform'] = dict(pos=(4.2, 0.0, 1.00), target=(0.0, 0.0, 0.86), fov=26)
VIEWS['full34form'] = dict(pos=(3.4, 2.4, 1.10), target=(0.0, 0.0, 0.86), fov=26)
