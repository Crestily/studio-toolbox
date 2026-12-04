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
_EP = rig_face_points(RIG)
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

# cell sizes, drape targets and the ground object are scene numbers, not renderer knowledge
CELL = {'jacket': 0.0035, 'pants': 0.0035, 'jacket_t': 0.0035, 'sleeveL': 0.0035, 'sleeveR': 0.0035, 'collar_p': 0.0035, 'pants_t': 0.0035, 'plegL': 0.0035, 'plegR': 0.0035}
DRAPE_OBJECTS = ('jacket', 'pants')
GROUND_NAME = 'sandals'
_F = RIG['face']
hc, H, W, D = L['head_centre'], L['head_h'], L['head_w'], L['head_d']
chin_z = L['chin'][2]
def _pt(x, y, z):  # face point: x forward from the head centre, y side, z from the chin in head heights
    return (hc[0] + x * D, y * W, chin_z + z * H)
_FACETS = [(_pt(0.30, 0.00, 0.09), (1, 0, -0.55), 0.030),   # chin plane
           (_pt(0.26, 0.58, 0.26), (0.62, 0.78, -0.10), 0.045),  # jaw plane left
           (_pt(0.26, -0.58, 0.26), (0.62, -0.78, -0.10), 0.045),
           (_pt(0.34, 0.54, 0.42), (0.88, 0.46, 0.05), 0.030),   # cheek plane left
           (_pt(0.34, -0.54, 0.42), (0.88, -0.46, 0.05), 0.030),
           (_pt(0.36, 0.00, 0.66), (1, 0, 0.10), 0.014),        # brow plane
           (_pt(-0.30, 0.00, 0.86), (-0.7, 0, 0.7), 0.014)]     # crown plane
_EYE_W, _EYE_H, _EYE_D = 0.030, 0.031, 0.024      # half sizes: across, up, out
def _face_at(p):                        # a world point on the face as _pt fractions
    return _pt(0.34, p[1] / W, (p[2] - chin_z) / H)
_JAW = (chin_z - 0.010, chin_z + 0.56 * H, 0.94, 1.0)
_HEAD_SC = []
for _p in _EP['eye']:                   # eye sockets, on the eye landmarks themselves
    _HEAD_SC.append(dict(kind='cut', at=_face_at((_p[0], _p[1], _p[2] + 0.002)),
                         size=(_EYE_W * 1.34, _EYE_H * 1.24), amount=0.006, axis='x', soft=0.45))
_HEAD_SC += [
    dict(kind='add', at=_pt(0.30, 0.00, 0.44), size=(0.014, 0.022), amount=0.004, axis='x'),
    dict(kind='add', at=_pt(0.30, 0.00, 0.31), size=(0.016, 0.012), amount=0.006, axis='x'),
    dict(kind='cut', at=_pt(0.29, 0.00, 0.235), size=(0.024, 0.004), amount=0.004, axis='x', soft=0.4),
]
def _skull(P):
    return rig_head_loft(P, RIG, power=2.8)
_HEAD_F = facet_cut(_skull, hc, [f[1] for f in _FACETS], [f[2] for f in _FACETS], k=0.012)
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
_YOKE = L['shoulder_joint'][1] + L['radii']['upper_arm'] + 0.012
_CTOP = chin_z - 0.10 * H          # where a collar or jacket top sits, measured from the chin
def _shoulders(P):                     # the torso only: the sleeve covers the deltoid
    return torso(P)
def jacket_shell(P):
    return shell_offset(_shoulders(P), P, 0.024, np.maximum(_region(P, lo=L['hip'][2] - 0.185, hi=L['shoulder'][2] - 0.010), _neck_hole(P)), rim=0.0, rim_h=0.0)
def pants_shell(P):
    legs = np.minimum(legf[1](P), legf[-1](P))
    return shell_offset(legs, P, 0.020, _region(P, lo=L['ankle_joint'][2] + 0.055, hi=L['hip'][2] + 0.030), rim=0.0, rim_h=0.0)
def pants_seat(P):
    return shell_offset(torso(P), P, 0.018, _region(P, lo=L['crotch_z'] - 0.020, hi=L['waist'][2] - 0.010), rim=0.0, rim_h=0.0)
def jacket_loft(P):
    hw = lambda k: L[k + '_w'] / 2 + _JK_EASE
    hd = lambda k: L[k + '_d'] / 2 + _JK_EASE
    st = [(L['hip'][2] - 0.110, 0.0, 0.0, hd('hip') * 1.06, hw('hip') * 1.07, 2.4),
          (L['hip'][2] + 0.010, 0.0, 0.0, hd('hip'), hw('hip'), 2.4),
          (L['waist'][2], -0.004, 0.0, hd('waist') * 0.97, hw('waist') * 0.97, 2.2),
          (L['chest'][2], 0.006, 0.0, hd('chest'), hw('chest'), 2.5),
          (L['shoulder'][2] - 0.022, 0.0, 0.0, hd('shoulder') * 1.02, _YOKE, 2.6),
          (L['shoulder'][2] + 0.030, 0.0, 0.0, hd('neck') * 2.0, hw('neck') * 1.75, 2.2),
          (_CTOP - 0.014, 0.0, 0.0, hd('neck') * 1.22, hw('neck') * 1.26, 2.2)]
    return loft_sections(P, 'z', st, power=2.4, cap=0.020)
def collar_loft(P):
    hw, hd = L['neck_w'] / 2 + 0.020, L['neck_d'] / 2 + 0.018
    st = [(_CTOP - 0.060, 0.0, 0.0, hd * 1.24, hw * 1.24, 2.2),
          (_CTOP - 0.020, 0.0, 0.0, hd * 1.12, hw * 1.12, 2.2),
          (_CTOP + 0.006, 0.0, 0.0, hd * 1.05, hw * 1.05, 2.2)]
    return loft_sections(P, 'z', st, power=2.2, cap=0.010)
def sleeve_loft(sy):
    ch = [np.array(L['shoulder_joint']) * np.array([1, sy, 1]), np.array(L['elbow']) * np.array([1, sy, 1]), np.array(L['wrist']) * np.array([1, sy, 1])]
    r = L['radii']
    def f(P):
        top = ch[0] + np.array([0.0, 0.0, 0.012])
        return jointed_chain(P, [tuple(top), tuple(ch[0]), tuple(ch[1]), tuple(ch[2] - (ch[2]-ch[1]) * 0.06)],
                             [r['upper_arm'] + 0.014, r['upper_arm'] + 0.012, r['elbow'] + 0.010, r['forearm'] + 0.008, r['wrist'] + 0.010], k=0.016)
    return f
def pants_all(P):
    return np.minimum(pantleg_loft(1)(P), np.minimum(pantleg_loft(-1)(P), pants_loft(P)))
def pants_loft(P):
    hw = lambda k: L[k + '_w'] / 2 + 0.018
    hd = lambda k: L[k + '_d'] / 2 + 0.018
    wl = L['hip_joint'][1] + L['radii']['thigh'] + 0.004
    st = [(L['crotch_z'] - 0.060, 0.0, 0.0, hd('hip') * 1.10, wl, 2.6),
          (L['hip'][2] - 0.075, 0.0, 0.0, hd('hip') * 1.04, wl, 2.6),
          (L['hip'][2] - 0.020, 0.0, 0.0, hd('hip') * 1.02, hw('hip') * 1.00, 2.4),
          (L['waist'][2] - 0.010, -0.002, 0.0, hd('waist'), hw('waist'), 2.2)]
    return loft_sections(P, 'z', st, power=2.4, cap=0.0)
def pantleg_loft(sy):
    p0 = np.array(L['hip_joint']) * np.array([1, sy, 1]); p1 = np.array(L['knee_joint']) * np.array([1, sy, 1]); p2 = np.array(L['ankle_joint']) * np.array([1, sy, 1])
    r = L['radii']
    def f(P):
        return jointed_chain(P, [tuple(p0 + np.array([0, 0, 0.02])), tuple(p1), tuple(p2 + np.array([0, 0, -0.030]))],
                             [r['thigh'] + 0.020, r['knee'] + 0.020, r['calf'] + 0.018, r['ankle'] + 0.020], k=0.016)
    return f
def jacket(P): return shell_offset(torso(P), P, JK_OFF, _region(P, lo=L['hip'][2] + 0.05, hi=L['neck'][2] - 0.02), rim=0.0, rim_h=0.0)
def collar(P): return shell_offset(torso(P), P, JK_OFF + 0.006, _region(P, lo=L['neck'][2] - 0.05, hi=L['neck'][2] + 0.02), rim=0.0, rim_h=0.0)
_BROWZ = chin_z + float(RIG['face']['brow_z']) * H
_NAPE = 1.7                              # how far the hairline drops toward the back of the head
def hairline(P):                        # the hair's lower edge: at the brow in front, at the nape behind
    return _BROWZ + 0.062 - _NAPE * np.maximum(0.0, hc[0] - P[:, 0])
def hair_shell(P):                      # the hair mass: a shell over the skull, cut at its hairline
    return shell_offset(rig_head_loft(P, RIG, power=2.8), P, 0.011, np.maximum(-1.0, hairline(P) - P[:, 2]), rim=0.0, rim_h=0.0, inner=0.004)
def band(P):                            # headband: a slab over the hair shell at the brow
    return np.maximum(np.abs(rig_head_loft(P, RIG) - 0.002) - 0.006, np.abs(P[:, 2] - (_BROWZ + 0.040)) - 0.013)
def plate(P):                           # the metal plate at the front of the band
    return np.maximum(np.abs(rig_head_loft(P, RIG) - 0.010) - 0.006,
                      np.maximum(np.abs(P[:, 1]) - 0.042, np.abs(P[:, 2] - (_BROWZ + 0.038)) - 0.013))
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
def eyes(P):
    fp = rig_face_points(RIG); out = None
    for c in fp['eye']:
        xf = _face_x(c[1], c[2])
        e = ellipsoid(P, V3(xf - _EYE_D * 0.34, c[1], c[2] + 0.002), V3(_EYE_D / 2, _EYE_W, _EYE_H))
        out = e if out is None else np.minimum(out, e)
    return out
def _fp(y, z, off=0.0015):              # a point on the face surface, pushed out along +x
    return [float(_face_x(y, z) + off), float(y), float(z)]
def _ribbon(pl, half_w, half_t=0.0035, off=0.0010):
    pts = [_fp(p[0], p[1], off) for p in pl]
    return lambda P, pts=pts, hw=half_w, ht=half_t: swept_sheet(P, pts, half_w=hw, half_t=ht,
                                                               taper=(0.55, 0.35), up=(1, 0, 0), r=0.0006)
_zb = float(_EP['brow'][2]); _zm = float(_EP['mouth'][2]); _ye = float(_EP['eye'][0][1])
_BROW = [[(_ye - 0.030, _zb + 0.002), (_ye + 0.002, _zb + 0.010), (_ye + 0.034, _zb + 0.004)]]
_MOUTH = [[(-0.019, _zm + 0.002), (0.0, _zm - 0.001), (0.019, _zm + 0.002)]]
_WHISK = [[[(0.032, _zm + 0.044), (0.054, _zm + 0.050)]],
          [[(0.030, _zm + 0.030), (0.052, _zm + 0.035)]],
          [[(0.030, _zm + 0.016), (0.050, _zm + 0.019)]]]
def marks(pls, half_w):
    out = None
    for pl in pls:
        for sgn in (1, -1):
            r = _ribbon([(sgn * p[0], p[1]) for p in pl], half_w)(None) if False else None
            f = _ribbon([(sgn * p[0], p[1]) for p in pl], half_w)
            out = f if out is None else (lambda P, a=out, b=f: np.minimum(a(P), b(P)))
    return out
brows = marks(_BROW, 0.0042)
mouth = marks(_MOUTH, 0.0018)
whiskers = marks([w[0] for w in _WHISK], 0.0012)
def ears(P):
    out = None
    for sy in (1, -1):
        y = sy * (L['head_w'] / 2 - 0.004); z = chin_z + 0.50 * H
        e = ellipsoid(P, V3(hc[0] - 0.012, y - sy * 0.014, z), V3(0.014, 0.008, 0.024))
        out = e if out is None else np.minimum(out, e)
    return out

# ---- pose: joint angles and proportion warps on the finished meshes (core17). Numbers only.
def _chain(k0, k1, k2, sy):
    return [np.array(L[k]) * np.array([1.0, sy, 1.0]) for k in (k0, k1, k2)]
def _J(piv, ang, n, tip, rad, soft=0.10, ls=0.03, only=None, bk=0.6, rb=None):
    return dict(pivot=list(piv), axis=[0, 1, 0], angle=ang, n=list(n), soft=soft,
                limit=[list(piv), list(tip), rad, ls], only=only,
                radius_by=rb or {'body': rad * bk, 'hands': rad * 1.5, 'head': rad * 0.4})
_MP = {'joints': [], 'warps': [], 'shear': None}
_D = [0, 0, -1]
for sy, (sh, el, hip, kn) in ((1, (-14, -16, -10, 22)), (-1, (10, 14, 6, 10))):
    ch = _chain('shoulder_joint', 'elbow', 'wrist', sy)
    tip = ch[2] + (ch[2] - ch[1]) * 1.05
    u1 = (ch[2] - ch[1]); u1 = (u1 / np.linalg.norm(u1)).tolist()
    u0 = (ch[1] - ch[0]); u0 = (u0 / np.linalg.norm(u0)).tolist()
    _MP['joints'].append(_J(ch[1], el, u1, tip, 0.17, only=['body', 'sleeveL', 'sleeveR', 'hands'],
                        rb={'body': 0.11, 'hands': 0.14, 'sleeveL': 0.17, 'sleeveR': 0.17}))
    _MP['joints'].append(_J(ch[0], sh, u0, tip, 0.17, only=['body', 'sleeveL', 'sleeveR', 'hands'],
                        rb={'body': 0.12, 'hands': 0.14, 'sleeveL': 0.17, 'sleeveR': 0.17}))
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

def BB(f, lo, hi, m=0.012):
    """Bound a field to the ball around a box: the part is never clipped by a ball that is too small."""
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = (lo + hi) / 2.0; r = float(np.linalg.norm(hi - c)) + m
    return B(f, c, r)
_hz, _ch, _cr = float(hc[2]), float(chin_z), float(chin_z + H)
objs = [Obj('body', BB(body, (-0.34, -0.42, 0.0), (0.34, 0.42, _hz)), CLAY),
        Obj('hands', BB(hands, (-0.12, -0.40, 0.55), (0.16, 0.40, 0.92)), CLAY),
        Obj('head', BB(head, (hc[0] - 0.17, -0.20, _ch - 0.02), (hc[0] + 0.19, 0.20, _cr + 0.02)), CLAY),
        Obj('eyes', BB(eyes, (hc[0], -0.15, _hz - 0.10), (hc[0] + 0.16, 0.15, _hz + 0.10)), CLAY),
        Obj('ears', BB(ears, (hc[0] - 0.10, -0.16, _hz - 0.06), (hc[0] + 0.06, 0.16, _hz + 0.06)), CLAY),
        Obj('brows', BB(brows, (hc[0] + 0.02, -0.15, _zb - 0.03), (hc[0] + 0.16, 0.15, _zb + 0.03)), CLAY),
        Obj('mouth', BB(mouth, (hc[0] + 0.02, -0.09, _zm - 0.03), (hc[0] + 0.16, 0.09, _zm + 0.03)), CLAY),
        Obj('jacket', BB(jacket_loft, (-0.32, -0.32, L['hip'][2] - 0.16), (0.32, 0.32, L['neck'][2] + 0.02)), CLAY),
        Obj('sleeveL', BB(sleeve_loft(1), (-0.12, 0.08, 0.78), (0.20, 0.36, L['shoulder'][2] + 0.08)), CLAY),
        Obj('sleeveR', BB(sleeve_loft(-1), (-0.12, -0.36, 0.78), (0.20, -0.08, L['shoulder'][2] + 0.08)), CLAY),
        Obj('collar', BB(collar_loft, (-0.10, -0.10, L['neck'][2] - 0.10), (0.12, 0.10, L['neck'][2] + 0.05)), CLAY),
        Obj('pants', BB(pants_all, (-0.26, -0.26, 0.0), (0.26, 0.26, L['waist'][2])), CLAY),
        Obj('sandals', BB(sandals, (-0.10, -0.24, 0.0), (0.24, 0.24, 0.12)), CLAY),
        Obj('hair', BB(hair_shell, (-0.22, -0.24, _BROWZ - 0.02), (0.22, 0.24, _cr + 0.10)), CLAY),
        Obj('band', BB(band, (-0.18, -0.18, _BROWZ), (0.18, 0.18, _BROWZ + 0.09)), CLAY),
        Obj('plate', BB(plate, (hc[0] + 0.02, -0.10, _BROWZ), (hc[0] + 0.18, 0.10, _BROWZ + 0.08)), CLAY)]
_C = (0.0, 0.0, float(L['head_centre'][2]))
_BACK = ((-1, 0, 0), -0.01)
_PLZ = _BROWZ + 0.040
_PLATE_BOX = ((hc[0] - 0.02, -0.060, _PLZ - 0.024), (hc[0] + 0.30, 0.060, _PLZ + 0.024))
STRANDS = {'hair': dict(surface='hair', keep_out=['head', 'body', 'jacket'], style=[
    dict(roots=dict(n=90, include=[((0, 0, 1), _BROWZ + 0.040)], exclude=[_PLATE_BOX]),
         grow=dict(length=0.085, lead=0.45, up=0.55, out=0.70, gravity=0.30, curl=0.0, centre=_C, noise=0.02),
         clump=dict(children=3, radius=0.028, tighten=0.90), shape=dict(width=0.040, taper=0.94, flat=0.55)),
    dict(roots=dict(n=34, include=[((0, 0, 1), _BROWZ + 0.10)]),
         grow=dict(length=0.165, lead=0.28, up=1.0, out=0.34, centre=_C, length_var=0.40),
         clump=dict(children=3, radius=0.032, tighten=0.95), shape=dict(width=0.046, taper=1.0, flat=0.6)),
    dict(roots=dict(n=22, include=[((0, 0, 1), _BROWZ + 0.030)], exclude=[_PLATE_BOX]),
         grow=dict(length=0.040, lead=0.60, up=0.15, out=0.75, gravity=0.35, centre=_C),
         clump=dict(children=3, radius=0.020, tighten=0.88), shape=dict(width=0.030, taper=0.95, flat=0.5)),
    dict(roots=dict(n=26, include=[_BACK], exclude=[]),
         grow=dict(length=0.060, lead=0.50, out=0.30, gravity=0.8, centre=_C),
         clump=dict(children=3, radius=0.026, tighten=0.90), shape=dict(width=0.036, taper=0.95, flat=0.5))])}
EXTRACT = {'eyes': dict(lo=(0.03, -0.13, _hz - 0.09), hi=(0.16, 0.13, _hz + 0.09), h=0.0022),
           'brows': dict(lo=(0.02, -0.13, _zb - 0.02), hi=(0.16, 0.13, _zb + 0.02), h=0.0018),
           'mouth': dict(lo=(0.02, -0.07, _zm - 0.02), hi=(0.16, 0.07, _zm + 0.02), h=0.0018),
           'whiskers': dict(lo=(0.02, -0.13, _zm), hi=(0.16, 0.13, _zm + 0.07), h=0.0018),
           'sandals': dict(lo=(-0.12, -0.20, -0.005), hi=(0.28, 0.20, 0.13), h=0.0022),
           'hands': dict(lo=(-0.06, -0.40, 0.55), hi=(0.12, 0.40, 0.90), h=0.0025)}

# ---- what each part must sit on: checked by scripts/check_parts.py
CONTACTS = [dict(a='sleeveL', b='jacket', at=L['shoulder_joint'], radius=0.05, want='inside', margin=0.004),
            dict(a='sleeveR', b='jacket', at=[L['shoulder_joint'][0], -L['shoulder_joint'][1], L['shoulder_joint'][2]],
                 radius=0.05, want='inside', margin=0.004),
            dict(a='hands', b='sleeveL', at=L['wrist'], radius=0.03, want='inside', margin=0.006),
            dict(a='collar', b='jacket', at=L['neck'], radius=0.04, want='outside', margin=0.002),
            dict(a='body', b='collar', at=[L['neck'][0], 0.0, _CTOP - 0.030], radius=0.03, want='inside', margin=0.002),
            dict(a='pants', b='jacket', at=[0.0, L['hip_w'] / 2, L['hip'][2] - 0.09], radius=0.035, want='inside', margin=0.004),
            dict(a='sandals', b='pants', at=[L['ankle_joint'][0], L['ankle_joint'][1], L['ankle_joint'][2]],
                 radius=0.03, want='inside', margin=0.002),
            dict(a='eyes', b='head', at=[float(_EP['eye'][0][0]), float(_EP['eye'][0][1]), float(_EP['eye'][0][2])], radius=0.02, want='outside', margin=0.001),
            dict(a='band', b='head', at=[_face_x(0.0, _BROWZ + 0.040), 0.0, _BROWZ + 0.040], radius=0.02, want='inside', margin=0.001, pick='min'),
            dict(a='plate', b='band', at=[hc[0] + 0.10, 0.0, _BROWZ + 0.038], radius=0.02, want='inside', margin=0.002),
            dict(a='hair', b='head', at=[hc[0] - 0.02, 0.0, hc[2] + 0.10], radius=0.03, want='inside', margin=0.0),
            dict(a='ears', b='head', at=[hc[0] - 0.012, L['head_w'] / 2 - 0.004, chin_z + 0.50 * H], radius=0.02, want='inside', margin=0.002),
            dict(a='body', b='head', at=[hc[0], 0.0, chin_z + 0.020], radius=0.03, want='inside', margin=0.002)]

BBOX = ((-0.55, -0.55, -0.02), (0.55, 0.55, 1.90))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.26, floor_gloss=0.20)
scene_form = Scene(objs, lights_form, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)
COLORS = {'body': (0.96, 0.78, 0.62), 'head': (0.98, 0.80, 0.64), 'hands': (0.96, 0.78, 0.62),
          'jacket': (0.98, 0.52, 0.10), 'sleeveL': (0.98, 0.52, 0.10), 'sleeveR': (0.98, 0.52, 0.10),
          'pants': (0.98, 0.52, 0.10), 'pants_seat': (0.98, 0.52, 0.10), 'collar': (0.12, 0.22, 0.55), 'eyes': (0.12, 0.35, 0.85), 'ears': (0.96, 0.78, 0.62), 'sandals': (0.12, 0.18, 0.45), 'hair': (1.0, 0.85, 0.18), 'band': (0.12, 0.22, 0.55), 'plate': (0.72, 0.75, 0.82),
          'brows': (0.09, 0.05, 0.05), 'mouth': (0.16, 0.06, 0.06), 'whiskers': (0.42, 0.20, 0.15)}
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
         rings=[(0.55, (0.02, 0.02, 0.06)), (1.15, (0.13, 0.42, 0.95)), (9, (1.0, 1.0, 1.0))], spot=(0.3, 0.10, (1, 1, 1))),
    dict(object='head', kind='curves', polylines=[_lid, _fm(_lid)], width=0.0018, color=INK),
    dict(object='hair', kind='gradient', axis=(0, 0, 1), v0=_BROWZ, v1=float(L['head_centre'][2]) + 0.22, c0=(0.95, 0.74, 0.12), c1=(1.0, 0.93, 0.36)),
]
_HZ = float(L['head_centre'][2])
VIEWS['fullfrontform'] = dict(pos=(4.4, 0.0, 0.95), target=(0.0, 0.0, 0.84), fov=26)
VIEWS['full34form'] = dict(pos=(3.6, 2.5, 1.05), target=(0.0, 0.0, 0.84), fov=26)
VIEWS['fullsideform'] = dict(pos=(0.0, 4.4, 0.95), target=(0.0, 0.0, 0.84), fov=26)
VIEWS['headfront'] = dict(pos=(1.10, 0.0, _HZ + 0.02), target=(0.0, 0.0, _HZ - 0.03), fov=26)
VIEWS['head34'] = dict(pos=(0.95, 0.62, _HZ + 0.06), target=(0.0, 0.0, _HZ - 0.03), fov=26)
VIEWS['headside'] = dict(pos=(0.0, 1.10, _HZ + 0.02), target=(0.0, 0.0, _HZ - 0.03), fov=26)
_W = L['wrist']
VIEWS['handform'] = dict(pos=(_W[0] + 0.50, _W[1] + 0.55, _W[2] + 0.02), target=(_W[0] + 0.01, _W[1], _W[2] - 0.11), fov=22)
VIEWS['feetform'] = dict(pos=(0.95, 0.75, 0.26), target=(0.02, 0.0, 0.07), fov=26)
