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
    dict(kind='cut', at=_pt(0.34, 0.40, 0.47), size=(0.042, 0.038), amount=0.013, axis='x', soft=0.40),   # eye socket
    dict(kind='cut', at=_pt(0.34, -0.40, 0.47), size=(0.042, 0.038), amount=0.013, axis='x', soft=0.40),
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
def _shoulders(P):                     # the torso plus the top of both arms, so the jacket covers the deltoids
    d = torso(P)
    for sy in (1, -1):
        d = np.minimum(d, np.maximum(armf[sy](P), (L['elbow'][2] + 0.030) - P[:, 2]))
    return d
def jacket_shell(P):
    return shell_offset(_shoulders(P), P, 0.024, np.maximum(_region(P, lo=L['hip'][2] - 0.185, hi=L['neck'][2] - 0.030), _neck_hole(P)), rim=0.0, rim_h=0.0)
def pants_shell(P):
    legs = np.minimum(legf[1](P), legf[-1](P))
    return shell_offset(legs, P, 0.020, _region(P, lo=L['ankle_joint'][2] + 0.055, hi=L['hip'][2] + 0.030), rim=0.0, rim_h=0.0)
def pants_seat(P):
    return shell_offset(torso(P), P, 0.018, _region(P, lo=L['crotch_z'] - 0.020, hi=L['waist'][2] - 0.010), rim=0.0, rim_h=0.0)
def jacket_loft(P):
    hw = lambda k: L[k + '_w'] / 2 + _JK_EASE
    hd = lambda k: L[k + '_d'] / 2 + _JK_EASE
    st = [(L['hip'][2] - 0.070, 0.0, 0.0, hd('hip') * 1.00, hw('hip') * 1.00, 2.4),
          (L['hip'][2] + 0.010, 0.0, 0.0, hd('hip'), hw('hip'), 2.4),
          (L['waist'][2], -0.004, 0.0, hd('waist') * 0.97, hw('waist') * 0.97, 2.2),
          (L['chest'][2], 0.006, 0.0, hd('chest'), hw('chest'), 2.5),
          (L['shoulder'][2] - 0.020, 0.0, 0.0, hd('shoulder') * 0.94, hw('shoulder') * 0.92, 2.4),
          (L['shoulder'][2] + 0.020, 0.0, 0.0, hd('neck') * 1.9, hw('neck') * 2.05, 2.2),
          (L['neck'][2] - 0.010, 0.0, 0.0, hd('neck') * 1.10, hw('neck') * 1.15, 2.2)]
    return loft_sections(P, 'z', st, power=2.4, cap=0.020)
def collar_loft(P):
    hw, hd = L['neck_w'] / 2 + 0.020, L['neck_d'] / 2 + 0.018
    st = [(L['neck'][2] - 0.080, 0.0, 0.0, hd * 1.20, hw * 1.20, 2.2),
          (L['neck'][2] - 0.030, 0.0, 0.0, hd * 1.02, hw * 1.02, 2.2),
          (L['neck'][2] + 0.004, 0.0, 0.0, hd * 0.94, hw * 0.94, 2.2)]
    return loft_sections(P, 'z', st, power=2.2, cap=0.010)
def sleeve_loft(sy):
    ch = [np.array(L['shoulder_joint']) * np.array([1, sy, 1]), np.array(L['elbow']) * np.array([1, sy, 1]), np.array(L['wrist']) * np.array([1, sy, 1])]
    r = L['radii']
    def f(P):
        top = ch[0] + np.array([0.0, 0.0, 0.030])
        return jointed_chain(P, [tuple(top), tuple(ch[0]), tuple(ch[1]), tuple(ch[2])],
                             [r['upper_arm'] + 0.014, r['upper_arm'] + 0.010, r['elbow'] + 0.010, r['forearm'] + 0.008, r['wrist'] + 0.006], k=0.016)
    return f
def pants_all(P):
    return np.minimum(pantleg_loft(1)(P), np.minimum(pantleg_loft(-1)(P), pants_loft(P)))
def pants_loft(P):
    hw = lambda k: L[k + '_w'] / 2 + 0.018
    hd = lambda k: L[k + '_d'] / 2 + 0.018
    st = [(L['crotch_z'] - 0.060, 0.0, 0.0, hd('hip') * 1.00, hw('hip') * 1.00, 2.6),
          (L['hip'][2] - 0.075, 0.0, 0.0, hd('hip') * 1.00, hw('hip') * 1.00, 2.6),
          (L['hip'][2] - 0.030, 0.0, 0.0, hd('hip'), hw('hip'), 2.4),
          (L['waist'][2] - 0.010, -0.002, 0.0, hd('waist'), hw('waist'), 2.2)]
    return loft_sections(P, 'z', st, power=2.4, cap=0.0)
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
    return shell_offset(rig_head(P, RIG), P, 0.014, _region(P, lo=_BROWZ + 0.062), rim=0.0, rim_h=0.0)
def band(P):                            # headband: a slab over the hair shell at the brow
    return np.maximum(np.abs(rig_head(P, RIG) - 0.010) - 0.005, np.abs(P[:, 2] - (_BROWZ + 0.040)) - 0.013)
def plate(P):                           # the metal plate at the front of the band
    return np.maximum(np.abs(rig_head(P, RIG) - 0.026) - 0.005,
                      np.maximum(np.abs(P[:, 1]) - 0.050, np.abs(P[:, 2] - (_BROWZ + 0.040)) - 0.017))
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
def _face_x(y, z, x0=0.30):
    xs = np.linspace(x0, -0.02, 240)
    P = np.stack([xs, np.full_like(xs, y), np.full_like(xs, z)], 1)
    d = _HEAD_F(P)
    inside = np.nonzero(d < 0)[0]
    return float(xs[inside[0]]) if len(inside) else x0
_EYE_W, _EYE_H, _EYE_D = 0.034, 0.030, 0.024
def eyes(P):
    fp = rig_face_points(RIG); out = None
    for c in fp['eye']:
        xf = _face_x(c[1], c[2])
        e = ellipsoid(P, V3(xf - _EYE_D * 0.50, c[1], c[2]), V3(_EYE_D / 2, _EYE_W / 2, _EYE_H / 2))
        out = e if out is None else np.minimum(out, e)
    return out
def ears(P):
    out = None
    for sy in (1, -1):
        y = sy * (L['head_w'] / 2 - 0.004); z = chin_z + 0.50 * H
        e = ellipsoid(P, V3(hc[0] - 0.020, y, z), V3(0.020, 0.010, 0.030))
        out = e if out is None else np.minimum(out, e)
    return out

# ---- pose: joint angles and proportion warps on the finished meshes (core17). Numbers only.
def _chain(k0, k1, k2, sy):
    return [np.array(L[k]) * np.array([1.0, sy, 1.0]) for k in (k0, k1, k2)]
def _J(piv, ang, n, tip, rad, soft=0.10, ls=0.03, only=None, bk=0.6):
    return dict(pivot=list(piv), axis=[0, 1, 0], angle=ang, n=list(n), soft=soft,
                limit=[list(piv), list(tip), rad, ls], only=only,
                radius_by={'body': rad * bk, 'hands': rad * 1.5, 'head': rad * 0.4})
_MP = {'joints': [], 'warps': [], 'shear': None}
_D = [0, 0, -1]
for sy, (sh, el, hip, kn) in ((1, (-30, -24, -18, 30)), (-1, (12, 18, 8, 12))):
    ch = _chain('shoulder_joint', 'elbow', 'wrist', sy)
    tip = ch[2] + (ch[2] - ch[1]) * 0.5
    u1 = (ch[2] - ch[1]); u1 = (u1 / np.linalg.norm(u1)).tolist()
    u0 = (ch[1] - ch[0]); u0 = (u0 / np.linalg.norm(u0)).tolist()
    _MP['joints'].append(_J(ch[1], el, u1, tip, 0.16, only=['body', 'sleeveL', 'sleeveR', 'hands']))
    _MP['joints'].append(_J(ch[0], sh, u0, tip, 0.16, only=['body', 'sleeveL', 'sleeveR', 'hands']))
    lg = _chain('hip_joint', 'knee_joint', 'ankle_joint', sy)
    _MP['joints'].append(_J(lg[1], kn, _D, lg[2], 0.16, soft=0.12, only=['body', 'pants', 'sandals'], bk=0.9))
    _MP['joints'].append(_J(lg[0], hip, _D, lg[2], 0.16, soft=0.10, only=['body', 'pants', 'sandals'], bk=0.9))
_MP['joints'] += [dict(pivot=[0.0, 0.0, float(L['chest'][2])], axis=[0, 1, 0], angle=-6, n=[0, 0, 1], soft=0.10),
                  dict(pivot=[0.0, 0.0, float(L['waist'][2])], axis=[0, 1, 0], angle=6, n=[0, 0, 1], soft=0.10)]
_MP['warps'] = [dict(kind='half', n=[0, 0, 1], offset=-1.0, soft=0.10, scale=[0.94, 0.94, 1.0], about=[0, 0, 0]),
                dict(kind='sphere', center=[0.0, 0.0, float(L['waist'][2])], radius=0.20, scale=[1, 0.92, 1])]
class _DS:
    spec = {'mesh_pose': _MP}
DS = _DS()

objs = [Obj('body', B(body, (0, 0, 0.88), 0.95), CLAY),
        Obj('hands', B(hands, (0.02, 0.26, 0.86), 0.30), CLAY),
        Obj('head', B(head, (0, 0, L['head_centre'][2]), 0.20), CLAY),
        Obj('eyes', B(eyes, (0, 0, rig_face_points(RIG)['eye'][0][2]), 0.14), CLAY),
        Obj('ears', B(ears, (0, 0, chin_z + 0.50 * H), 0.16), CLAY),
        Obj('jacket', B(jacket_shell, (0, 0, L['chest'][2]), 0.42), CLAY),
        Obj('sleeveL', B(sleeve_loft(1), (0.03, 0.26, 1.10), 0.34), CLAY),
        Obj('sleeveR', B(sleeve_loft(-1), (0.03, -0.26, 1.10), 0.34), CLAY),
        Obj('collar', B(collar_loft, (0, 0, L['neck'][2]), 0.13), CLAY),
        Obj('pants', B(pants_shell, (0, 0, 0.55), 0.75), CLAY),
        Obj('pants_seat', B(pants_seat, (0, 0, L['hip'][2]), 0.24), CLAY),
        Obj('sandals', B(sandals, (0, 0, 0.10), 0.28), CLAY),
        Obj('hair', B(hair_shell, (0, 0, L['head_centre'][2]), 0.22), CLAY),
        Obj('band', B(band, (0, 0, _BROWZ + 0.02), 0.16), CLAY),
        Obj('plate', B(plate, (0, 0, _BROWZ + 0.04), 0.16), CLAY)]
_C = (0.0, 0.0, float(L['head_centre'][2]))
_BACK = ((-1, 0, 0), -0.01)
_PLZ = _BROWZ + 0.040
_PLATE_BOX = ((hc[0] - 0.02, -0.060, _PLZ - 0.024), (hc[0] + 0.30, 0.060, _PLZ + 0.024))
STRANDS = {'hair': dict(surface='head', keep_out=['head', 'body', 'jacket'], style=[
    dict(roots=dict(n=230, include=[((0, 0, 1), _BROWZ + 0.02)], exclude=[_PLATE_BOX]),
         grow=dict(length=0.070, lead=0.45, out=0.55, gravity=0.75, curl=0.0, centre=_C, noise=0.02),
         clump=dict(children=5, radius=0.022, tighten=0.88), shape=dict(width=0.017, taper=0.80, flat=0.55)),
    dict(roots=dict(n=90, include=[((0, 0, 1), _BROWZ + 0.11)]),
         grow=dict(length=0.115, lead=0.35, up=0.95, out=0.35, centre=_C, length_var=0.30),
         clump=dict(children=5, radius=0.024, tighten=0.92), shape=dict(width=0.021, taper=0.95, flat=0.6)),
    dict(roots=dict(n=80, include=[((0, 0, 1), _BROWZ + 0.015)], exclude=[_PLATE_BOX]),
         grow=dict(length=0.048, lead=0.55, up=0.10, out=0.45, gravity=0.5, centre=_C),
         clump=dict(children=4, radius=0.015, tighten=0.85), shape=dict(width=0.013, taper=0.9, flat=0.5)),
    dict(roots=dict(n=90, include=[_BACK], exclude=[]),
         grow=dict(length=0.075, lead=0.50, out=0.20, gravity=1.0, centre=_C),
         clump=dict(children=5, radius=0.020, tighten=0.88), shape=dict(width=0.016, taper=0.9, flat=0.5))])}
BBOX = ((-0.55, -0.55, -0.02), (0.55, 0.55, 1.90))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.26, floor_gloss=0.20)
scene_form = Scene(objs, lights_form, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
COLORS = {'body': (0.96, 0.78, 0.62), 'head': (0.98, 0.80, 0.64), 'hands': (0.96, 0.78, 0.62),
          'jacket': (0.98, 0.52, 0.10), 'sleeveL': (0.98, 0.52, 0.10), 'sleeveR': (0.98, 0.52, 0.10),
          'pants': (0.98, 0.52, 0.10), 'pants_seat': (0.98, 0.52, 0.10), 'collar': (0.12, 0.22, 0.55), 'eyes': (0.12, 0.35, 0.85), 'ears': (0.96, 0.78, 0.62), 'sandals': (0.12, 0.18, 0.45), 'hair': (1.0, 0.85, 0.18), 'band': (0.12, 0.22, 0.55), 'plate': (0.72, 0.75, 0.82)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
INK = (0.07, 0.04, 0.07)
_ep = rig_face_points(RIG)
def _fm(pl): return [[p[0], -p[1], p[2]] for p in pl]
_brow = [[_ep['eye'][0][0] - 0.004, 0.020, _BROWZ + 0.010], [_ep['eye'][0][0] - 0.002, 0.052, _BROWZ + 0.014], [_ep['eye'][0][0] + 0.002, 0.080, _BROWZ + 0.004]]
_mz = _ep['mouth'][2]
_mouth = [[_ep['mouth'][0] - 0.002, -0.017, _mz + 0.003], [_ep['mouth'][0], 0.0, _mz - 0.001], [_ep['mouth'][0] - 0.002, 0.017, _mz + 0.003]]
_ey = _ep['eye']
_lid = [[_ey[0][0] - 0.006, 0.020, _ey[0][2] + 0.014], [_ey[0][0] - 0.008, 0.048, _ey[0][2] + 0.017], [_ey[0][0] - 0.004, 0.072, _ey[0][2] + 0.009]]
_wh = [[[_ey[0][0] - 0.004, 0.028, _mz + 0.034], [_ey[0][0] - 0.004, 0.056, _mz + 0.038]],
       [[_ey[0][0] - 0.004, 0.028, _mz + 0.024], [_ey[0][0] - 0.004, 0.058, _mz + 0.026]],
       [[_ey[0][0] - 0.004, 0.028, _mz + 0.014], [_ey[0][0] - 0.004, 0.056, _mz + 0.012]]]
COLOR_RULES = [
    dict(object='eyes', kind='rings', axis=(1, 0, 0), split=1,
         rings=[(0.35, (0.02, 0.02, 0.06)), (0.72, (0.13, 0.42, 0.95)), (9, (1.0, 1.0, 1.0))], spot=(0.3, 0.10, (1, 1, 1))),
    dict(object='head', kind='curves', polylines=[_brow, _fm(_brow), _mouth], width=0.0020, color=INK),
    dict(object='head', kind='curves', polylines=[_lid, _fm(_lid)], width=0.0018, color=INK),
    dict(object='head', kind='curves', polylines=_wh + [_fm(w) for w in _wh], width=0.0014, color=(0.42, 0.18, 0.14)),
    dict(object='hair', kind='gradient', axis=(0, 0, 1), v0=_BROWZ, v1=float(L['head_centre'][2]) + 0.22, c0=(0.82, 0.56, 0.06), c1=(1.0, 0.94, 0.42)),
]
_HZ = float(L['head_centre'][2])
VIEWS['fullfrontform'] = dict(pos=(4.4, 0.0, 0.95), target=(0.0, 0.0, 0.84), fov=26)
VIEWS['full34form'] = dict(pos=(3.6, 2.5, 1.05), target=(0.0, 0.0, 0.84), fov=26)
VIEWS['fullsideform'] = dict(pos=(0.0, 4.4, 0.95), target=(0.0, 0.0, 0.84), fov=26)
VIEWS['headfront'] = dict(pos=(1.10, 0.0, _HZ + 0.02), target=(0.0, 0.0, _HZ - 0.03), fov=26)
VIEWS['head34'] = dict(pos=(0.95, 0.62, _HZ + 0.06), target=(0.0, 0.0, _HZ - 0.03), fov=26)
VIEWS['headside'] = dict(pos=(0.0, 1.10, _HZ + 0.02), target=(0.0, 0.0, _HZ - 0.03), fov=26)
