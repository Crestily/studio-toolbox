# Naruto Uzumaki, second body: every limb and the torso are one swept surface each, joined with a
# soft union, instead of a chain of capsules. Same rig, same landmarks, same clothes to the same
# lines, so the two figures can be compared part by part. Subject numbers live here and in
# rigs/naruto.json; the tools are general and live in core.
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'subjects'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core11 import *
from human_rig import *
from naruto3 import band, plate, FACE_X, _surface_x, _strands

# cell sizes, drape targets and the ground object are scene numbers, not renderer knowledge
CELL = {'jacket': 0.0035, 'pants': 0.0035, 'jacket_t': 0.0035, 'sleeveL': 0.0035, 'sleeveR': 0.0035, 'collar_p': 0.0035, 'pants_t': 0.0035, 'plegL': 0.0035, 'plegR': 0.0035}
DRAPE_OBJECTS = ('jacket', 'pants')
GROUND_NAME = 'sandals'

HERE = os.path.dirname(os.path.abspath(__file__))
RIG = rig_load(os.path.join(HERE, '..', 'rigs', 'naruto.json'))
L = rig_landmarks(RIG)
FP = rig_face_points(RIG)
U = L['hu']
RAD = L['radii']

TITLE = 'NARUTO UZUMAKI  -  swept body'


def _p(v, sy=1):
    v = np.array(v, float)
    return np.array([v[0], v[1] * sy, v[2]])


def _along(z, joints):
    """x and y of a joint chain at height z: the sweep follows the skeleton, not a straight line."""
    js = list(joints)
    if z >= js[0][2]:
        a, b = js[0], js[1]
    elif z <= js[-1][2]:
        a, b = js[-2], js[-1]
    else:
        a, b = js[0], js[1]
        for p, q in zip(js[:-1], js[1:]):
            if min(p[2], q[2]) <= z <= max(p[2], q[2]):
                a, b = p, q
                break
    f = (a[2] - z) / (a[2] - b[2]) if abs(a[2] - b[2]) > 1e-9 else 0.0
    return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f


# ------------------------------------------------------------------ torso: one sweep, hip to neck
# (z, half_u = lateral, half_v = depth, power) and the forward lean per height. Widths come from the
# rig's front table, depths and the lean from its side outline.
TORSO = [
    (L['crotch_z'] - 0.030, 0.052, 0.048, 0.000, 2.2),
    (L['crotch_z'], 0.108, 0.072, 0.000, 2.3),
    (L['hip'][2], 0.150, 0.093, 0.000, 2.4),
    (0.946, 0.132, 0.083, -0.003, 2.3),
    (L['waist'][2], 0.112, 0.080, -0.003, 2.2),
    (1.124, 0.136, 0.104, 0.003, 2.3),
    (L['chest'][2], 0.150, 0.115, 0.006, 2.4),
    (1.289, 0.162, 0.104, -0.001, 2.4),
    (L['shoulder'][2], 0.160, 0.093, -0.003, 2.4),
    (1.350, 0.120, 0.082, -0.003, 2.3),
    (1.368, 0.088, 0.068, -0.003, 2.2),
    (L['neck'][2] - 0.010, 0.066, 0.060, -0.002, 2.2),
]

NECK = [
    (L['neck'][2] - 0.070, 0.062, 0.060, -0.002, 2.2),
    (L['neck'][2] + 0.030, 0.060, 0.058, -0.002, 2.2),
    (L['chin'][2] + 0.010, 0.058, 0.056, 0.000, 2.2),
]

# ------------------------------------------------------------------ arm: shoulder dome to wrist
ARM = [
    (1.3232, 0.049, 0.049, 2.0),
    (1.2530, 0.049, 0.047, 2.2),
    (1.1880, 0.045, 0.046, 2.1),
    (1.1080, 0.039, 0.041, 2.2),
    (1.0820, 0.035, 0.037, 2.4),
    (1.0480, 0.038, 0.036, 2.5),
    (0.9800, 0.040, 0.032, 2.6),
    (0.9000, 0.031, 0.025, 2.8),
    (0.8190, 0.024, 0.019, 3.0),
]

# ------------------------------------------------------------------ leg: hip to ankle
LEG = [
    (0.9200, 0.086, 0.084, 2.3),
    (0.8635, 0.080, 0.080, 2.3),
    (0.7535, 0.077, 0.076, 2.2),
    (0.6235, 0.070, 0.072, 2.2),
    (0.5235, 0.063, 0.066, 2.3),
    (0.4715, 0.060, 0.062, 2.4),
    (0.4235, 0.055, 0.060, 2.4),
    (0.3335, 0.048, 0.057, 2.4),
    (0.2135, 0.038, 0.044, 2.5),
    (0.1135, 0.032, 0.034, 2.6),
]


def _stations(tab, joints, sy=1, grow=0.0, out=0.0):
    js = [_p(j, sy) for j in joints]
    if out:
        js = [j + np.array([0.0, sy * out, 0.0]) for j in js]
    out = []
    for i, (z, hu, hv, pw) in enumerate(tab):
        x, y = _along(z, js)
        out.append((i, x, y, z, hu + grow, hv + grow, 0, pw))
    return out


# Weight shift over the left foot: the pelvis moves toward it, the shoulders move back the other way,
# and the head stays centred. One offset_sections profile drives the torso, the neck and the collar.
SWAY = [(0.80, 0.010), (0.95, 0.009), (1.15, 0.003), (1.30, -0.008), (1.40, -0.004), (1.52, 0.0)]


def _torso(grow=0.0, zmin=None, zmax=None, sway=True):
    out = []
    for i, (z, hu, hv, cx, pw) in enumerate(TORSO):
        if zmin is not None and z < zmin: continue
        if zmax is not None and z > zmax: continue
        out.append((len(out), cx, 0.0, z, hu + grow, hv + grow, 0, pw))
    return offset_sections(out, SWAY) if sway else out


def _neck():
    return offset_sections([(i, cx, 0.0, z, hu, hv, 0, pw) for i, (z, hu, hv, cx, pw) in enumerate(NECK)], SWAY)


# Pose: the arm chain is bent with the general bend_chain tool: a shoulder turn about z (arms swing
# a little opposite to each other) and an elbow bend about y. Nothing else in the scene is posed.
ELBOW_DEG = -20.0
SHOULDER_TURN = 5.0


ABDUCT_DEG = float(os.environ.get('ABDUCT', 26.0))      # arms held away from the body in the rest pose, so sleeve and torso are separate surfaces


def _arm_chain(sy):
    c = [_p(L['shoulder_joint'], sy), _p(L['elbow'], sy), _p(L['wrist'], sy)]
    d = float(np.interp(c[0][2], [q[0] for q in SWAY], [q[1] for q in SWAY]))
    c[0] = c[0] + np.array([0.0, sy * d, 0.0])
    c[1] = c[1] + np.array([0.0, sy * d * 0.6, 0.0])
    c = bend_chain(c, 0, 'z', SHOULDER_TURN * sy)
    c = bend_chain(c, 1, 'y', ELBOW_DEG)
    ph = np.radians(ABDUCT_DEG * sy); co, si = np.cos(ph), np.sin(ph); o = c[0]
    out = [c[0]]
    for q in c[1:]:
        r = q - o; out.append(o + np.array([r[0], r[1] * co - r[2] * si, r[1] * si + r[2] * co]))
    return out


ARM_OUT = 0.024          # the arm hangs clear of the hip, so the hand is not inside the pant leg


def _arm(sy, grow=0.0, out=ARM_OUT):
    js = [np.array([j[0], j[1] * sy, j[2]]) for j in _arm_chain(sy)]   # _stations mirrors again
    return _stations(ARM, js, sy, grow, out)


# Weight shift: the right leg (sy = -1) is the relaxed one. Thigh swings forward at the hip, shin
# swings back at the knee, both with bend_chain; the ankle then keeps its height so the foot stays
# on the ground, and the foot is moved to the posed ankle with place_field.
HIP_DEG = {1: 0.0, -1: -12.0}
KNEE_DEG = {1: 0.0, -1: 26.0}


def _leg_chain(sy):
    c = [_p(L['hip_joint'], sy), _p(L['knee_joint'], sy), _p(L['ankle_joint'], sy)]
    z0 = c[2][2]
    c[0] = c[0] + np.array([0.0, sy * 0.015, -0.008 if sy == -1 else 0.0])
    c[1] = c[1] + np.array([0.0, sy * 0.007, 0.0])
    c = bend_chain(c, 0, 'y', HIP_DEG[sy])
    c = bend_chain(c, 1, 'y', KNEE_DEG[sy])
    c[2] = c[2] + np.array([0.0, 0.0, z0 - c[2][2]])
    return c


def _leg(sy, grow=0.0):
    js = [np.array([j[0], j[1] * sy, j[2]]) for j in _leg_chain(sy)]
    return _stations(LEG, js, sy, grow)


def arm(P, sy=1):
    return swept_loft(P, stations=_arm(sy), safety=0.85, dome=(1.0, 0.0))


def leg(P, sy=1):
    return swept_loft(P, stations=_leg(sy), safety=0.85)


_ARM_F = {sy: bound_field(lambda P, s=sy: arm(P, s), (0.01, 0.15 * sy, 1.06), 0.31) for sy in (1, -1)}
_LEG_F = {sy: bound_field(lambda P, s=sy: leg(P, s), (0.0, 0.10 * sy, 0.45), 0.46) for sy in (1, -1)}


# ------------------------------------------------------------------ the body: one surface
_TORSO_F = bound_field(lambda P: swept_loft(P, stations=_torso(), safety=0.85), (0.0, 0.0, 1.07), 0.34)
_NECK_F = bound_field(lambda P: swept_loft(P, stations=_neck(), safety=0.85), (0.0, 0.0, 1.40), 0.12)


CHEST_X = _surface_x(lambda Q: _TORSO_F(Q), 0.050, L['chest'][2])
BACK_X = _surface_x(lambda Q: _TORSO_F(Q), -0.050, L['chest'][2])

# The medium form on the torso: the same moves a hand makes on the base mesh, driven by the rig's
# landmarks. Pec plane, the crease under it, the shoulder blade, the sternum, the waist pinch.
TORSO_OPS = [
    {'kind': 'add', 'at': (CHEST_X - 0.008, sy * 0.050, L['chest'][2] + 0.002),
     'size': (0.092, 0.078), 'axis': 'x', 'amount': 0.017, 'power': 3.0, 'rim': 0.024}
    for sy in (1, -1)] + [
    {'kind': 'cut', 'at': (CHEST_X - 0.002, sy * 0.052, L['chest'][2] - 0.034),
     'size': (0.060, 0.006), 'axis': 'x', 'amount': 0.007, 'power': 2.0}
    for sy in (1, -1)] + [
    {'kind': 'add', 'at': (-BACK_X + 0.012, sy * 0.045, L['chest'][2] + 0.030),
     'size': (0.055, 0.052), 'axis': 'x', 'amount': 0.008, 'power': 2.4, 'rim': 0.012}
    for sy in (1, -1)] + [
    {'kind': 'add', 'at': (CHEST_X - 0.014, 0.0, L['waist'][2] + 0.070),
     'size': (0.036, 0.028), 'axis': 'x', 'amount': 0.005, 'power': 2.2, 'rim': 0.010},
    {'kind': 'cut', 'at': (0.0, 0.0, L['waist'][2] + 0.010), 'size': (0.100, 0.090),
     'axis': 'y', 'amount': 0.004, 'power': 3.0},
]


def torso(P):
    return sculpt(_TORSO_F(P), P, TORSO_OPS)


def body(P):
    d = torso(P)
    d = blend(d, _NECK_F(P), 0.028)
    for sy in (1, -1):
        d = blend(d, _ARM_F[sy](P), 0.020)
        d = blend(d, _LEG_F[sy](P), 0.026)
    return d


def _hand(P, sy=1):
    """Palm and fingers as one hand: the fingers are blended into the palm with a short fillet, so
    the knuckle line is a valley instead of a step, and the fingers are slim enough to leave a gap."""
    u = L['hu']
    w = L['wrist'] * np.array([1.0, sy, 1.0])
    px, py, pz = w[0], w[1] + sy * ARM_OUT, w[2]
    d = loft_sections(P, 'z', [
        (pz + 0.030 * u, px, py, 0.080 * u, 0.096 * u),
        (pz - 0.10 * u, px + 0.008 * u, py, 0.098 * u, 0.150 * u),
        (pz - 0.24 * u, px + 0.010 * u, py, 0.090 * u, 0.152 * u)],
        power=2.6, cap=0.020 * u)
    fingers = []
    for fy in (-0.090, -0.030, 0.030, 0.090):
        y0 = py + sy * fy * u
        f = jointed_chain(P, [
            (px + 0.008 * u, y0, pz - 0.22 * u),
            (px + 0.030 * u, y0, pz - 0.36 * u),
            (px + 0.044 * u, y0, pz - 0.45 * u),
            (px + 0.048 * u, y0, pz - 0.52 * u)],
            [0.040 * u, 0.037 * u, 0.033 * u, 0.027 * u],
            crease=0.004 * u, crease_w=0.016 * u)
        fingers.append(f)
    th = jointed_chain(P, [
        (px + 0.010 * u, py - sy * 0.110 * u, pz - 0.06 * u),
        (px + 0.070 * u, py - sy * 0.150 * u, pz - 0.14 * u),
        (px + 0.085 * u, py - sy * 0.160 * u, pz - 0.24 * u)],
        [0.040 * u, 0.034 * u, 0.027 * u], crease=0.004 * u, crease_w=0.016 * u)
    return blend_all([d, th] + fingers, 0.008 * u)


def hands(P):
    out = None
    for sy in (1, -1):
        w0 = L['wrist'] * np.array([1.0, sy, 1.0]) + np.array([0.0, sy * ARM_OUT, 0.0])
        w1 = _arm_chain(sy)[2] + np.array([0.0, sy * ARM_OUT, 0.0])
        h = place_field(lambda Q, s_=sy: _hand(Q, s_), w0, w1, 'y', ELBOW_DEG)(P)
        out = h if out is None else np.minimum(out, h)
    return out


# ------------------------------------------------------------------ head: skull sweep + planes
# (z, half_u = lateral, half_v = depth, cx, power). The cranium is wide and round, the jaw narrows
# to the chin: the same sweep tool as the limbs, one section table.
HEAD = [
    (1.7000, 0.018, 0.020, 0.004, 2.0),
    (1.6900, 0.052, 0.058, 0.004, 2.1),
    (1.6700, 0.076, 0.086, 0.003, 2.2),
    (1.6400, 0.092, 0.103, 0.002, 2.2),
    (1.6000, 0.099, 0.109, 0.001, 2.3),
    (1.5600, 0.101, 0.110, 0.000, 2.3),
    (1.5200, 0.098, 0.107, 0.000, 2.4),
    (1.4900, 0.090, 0.100, 0.000, 2.5),
    (1.4600, 0.077, 0.091, 0.001, 2.5),
    (1.4400, 0.061, 0.079, 0.002, 2.4),
    (1.4250, 0.040, 0.062, 0.004, 2.3),
    (1.4180, 0.018, 0.038, 0.006, 2.2),
]


def _head_stations():
    return [(i, cx, 0.0, z, hu, hv, 0, pw) for i, (z, hu, hv, cx, pw) in enumerate(HEAD)]


def skull(P):
    return swept_loft(P, stations=_head_stations(), safety=0.85)


HX = {k: surface_point(skull, 'x', y, z)
      for k, (y, z) in (('brow', (0.0, FP['brow'][2])), ('eye', (FP['eye'][0][1], FP['eye'][0][2])),
                        ('nose', (0.0, FP['nose'][2])), ('mouth', (0.0, FP['mouth'][2])),
                        ('chin', (0.0, L['chin'][2] + 0.015)),
                        ('cheek', (0.052, FP['nose'][2] + 0.001)))}

HEAD_OPS = []
HEAD_OPS += [{'kind': 'add', 'at': (HX['brow'] - 0.004, 0.0, FP['brow'][2]),
              'size': (0.076, 0.016), 'axis': 'x', 'amount': 0.006, 'power': 2.6, 'rim': 0.012}]
for sy in (1, -1):
    HEAD_OPS.append({'kind': 'add', 'at': (HX['cheek'] - 0.004, sy * 0.050, FP['nose'][2] + 0.002),
                     'size': (0.034, 0.026), 'axis': 'x', 'amount': 0.003, 'power': 2.4, 'rim': 0.016})
for sy in (1, -1):
    HEAD_OPS.append({'kind': 'cut', 'at': (HX['eye'] + 0.002, sy * FP['eye'][0][1], FP['eye'][0][2]),
                     'size': (0.026, 0.018), 'axis': 'x', 'amount': 0.009, 'power': 2.0, 'rim': 0.005})
for sy in (1, -1):
    HEAD_OPS.append({'kind': 'add', 'at': (HX['eye'] + 0.000, sy * FP['eye'][0][1], FP['eye'][0][2] + 0.012),
                     'size': (0.020, 0.010), 'axis': 'x', 'amount': 0.006, 'power': 2.3, 'rim': 0.007})
for sy in (1, -1):
    HEAD_OPS.append({'kind': 'add', 'at': (HX['eye'] + 0.001, sy * FP['eye'][0][1], FP['eye'][0][2] - 0.012),
                     'size': (0.018, 0.005), 'axis': 'x', 'amount': 0.002, 'power': 2.3, 'rim': 0.006})
HEAD_OPS += [{'kind': 'add', 'at': (HX['nose'] - 0.006, 0.0, FP['nose'][2] + 0.008),
              'size': (0.017, 0.027), 'axis': 'x', 'amount': 0.011, 'power': 2.2, 'rim': 0.012}]
for sy in (1, -1):
    HEAD_OPS.append({'kind': 'ball', 'at': (HX['nose'] - 0.012, sy * 0.014, FP['nose'][2] - 0.005),
                     'size': (0.010, 0.011), 'amount': 0.005})
HEAD_OPS += [
    {'kind': 'cut', 'at': (HX['mouth'] + 0.001, 0.0, FP['mouth'][2]), 'size': (0.029, 0.005),
     'axis': 'x', 'amount': 0.010, 'power': 2.0, 'rim': 0.004},
    {'kind': 'add', 'at': (HX['mouth'] - 0.004, 0.0, FP['mouth'][2] - 0.011), 'size': (0.022, 0.008),
     'axis': 'x', 'amount': 0.007, 'power': 2.1, 'rim': 0.008},
    {'kind': 'add', 'at': (HX['mouth'] - 0.004, 0.0, FP['mouth'][2] + 0.008), 'size': (0.024, 0.007),
     'axis': 'x', 'amount': 0.006, 'power': 2.1, 'rim': 0.008},
    {'kind': 'add', 'at': (HX['chin'] - 0.004, 0.0, L['chin'][2] + 0.012), 'size': (0.024, 0.018),
     'axis': 'x', 'amount': 0.004, 'power': 2.3, 'rim': 0.012}]
for sy in (1, -1):
    HEAD_OPS.append({'kind': 'ball', 'at': (0.016, sy * 0.098, FP['eye'][0][2] - 0.004),
                     'size': (0.009, 0.012, 0.020), 'amount': 0.006})


def head_skin(P):
    return sculpt(skull(P), P, HEAD_OPS)


def eyes(P):
    out = None
    for sy in (1, -1):
        c = (HX['eye'] - 0.006, sy * FP['eye'][0][1], FP['eye'][0][2])
        e = ellipsoid(P, V3(*c), V3(0.011, 0.019, 0.015))
        fx = c[0] + 0.010
        e = cavity(e, P, (fx - 0.0015, c[1], c[2]), (0.0064, 0.0064), 0.0016, axis='x',
                   power=2.0, rim=0.0016, rim_h=0.0)          # iris edge
        e = cavity(e, P, (fx - 0.0025, c[1], c[2]), (0.0028, 0.0028), 0.0022, axis='x',
                   power=2.0, rim=0.0, rim_h=0.0)              # pupil
        out = e if out is None else np.minimum(out, e)
    return out


def head(P):
    return blend(head_skin(P), swept_loft(P, stations=_neck(), safety=0.85), 0.022)


_hc = (L['head_centre'][0], 0.0, L['head_centre'][2] - L['head_h'] * 0.02)
_hr = (L['head_d'] * 0.45, L['head_w'] * 0.45, L['head_h'] * 0.50)
_hr2 = (L['head_d'] * 0.40, L['head_w'] * 0.40, L['head_h'] * 0.46)
_HAIR = (strand_fan(_hc, _hr2, 10, 0.150, polar=(0.35, 1.00), azimuth=(-3.1, 3.1), lean=(-0.03, 0, 0.03), seed=3)
         + strand_fan(_hc, _hr2, 14, 0.085, polar=(0.15, 0.75), azimuth=(-1.1, 1.1), lean=(0.05, 0, -0.06), seed=5)
         + strand_fan(_hc, _hr2, 5, 0.062, polar=(0.45, 0.95), azimuth=(1.0, 2.0), lean=(0.0, 0.035, -0.07), seed=8)
         + strand_fan(_hc, _hr2, 5, 0.062, polar=(0.45, 0.95), azimuth=(-2.0, -1.0), lean=(0.0, -0.035, -0.07), seed=9)
         + strand_fan(_hc, _hr2, 6, 0.070, polar=(0.30, 0.90), azimuth=(2.3, 3.1), lean=(-0.05, 0, -0.06), seed=11)
         + strand_fan(_hc, _hr2, 6, 0.070, polar=(0.30, 0.90), azimuth=(-3.1, -2.3), lean=(-0.05, 0, -0.06), seed=12))


def hair(P):
    """A cap on the skull, not an ellipsoid around it: it covers the back and the crown and stops at
    the hairline, so the face is the face."""
    cap = shell_offset(skull(P), P, 0.020,
                       region=np.minimum(P[:, 0] - 0.008, 1.634 - P[:, 2]), rim=0.004, rim_h=0.002)
    d = cap
    for (root, mid, tip, w, tw, up) in _HAIR:
        d = blend(d, swept_sheet(P, [root, mid, tip], half_w=0.040 * w, half_t=0.024,
                                 taper=(1.0, 0.30), twist=tw, up=up, r=0.006), 0.012)
    return d


# ------------------------------------------------------------------ clothes to the same lines
def _arm_region(P, r=0.080):
    out = np.full(len(P), 1e3)
    for sy in (1, -1):
        A = _p(L['shoulder_joint'], sy); B = _p(L['wrist'], sy)
        e = B - A
        t = np.clip(((P - A) @ e) / (e @ e), 0.0, 1.0)
        c = A + t[:, None] * e
        out = np.minimum(out, np.linalg.norm(P - c, axis=1) - r)
    return out


def _jst():
    st = bump_sections(grow_sections(_torso(zmin=L['hip'][2] - 0.004, zmax=L['neck'][2] + 0.028), 0.052),
                       [(L['hip'][2] + 0.02, 0.020, 0.016, 0.075),      # hem hangs off the hip
                        (L['hip'][2] + 0.12, -0.020, -0.012, 0.050),    # cinched where the cloth gathers
                        (L['hip'][2] - 0.004, -0.014, -0.010, 0.030)])  # banded hem
    z0, cx0, cy0, hu0, hv0, pw0 = st[0][3], st[0][1], st[0][2], st[0][4], st[0][5], st[0][7]
    roll = [(0, cx0, cy0, z0 - 0.018, hu0 - 0.024, hv0 - 0.024, 0, pw0),
            (1, cx0, cy0, z0 - 0.010, hu0 - 0.010, hv0 - 0.010, 0, pw0)]
    return roll + [(i + 2, cx, cy, z, hu, hv, 0, pw) for (i, cx, cy, z, hu, hv, _, pw) in st[0:0] + st]


_JOPS = []


def _JACKET_OPS():
    """Cloth detail as sculpt ops anchored on the shell with surface_point: a zip groove down the
    front with a ridge each side, a fold from the chest over each hip, and a belly pull."""
    if not _JOPS:
        base = lambda Q: swept_loft(Q, stations=_jst(), safety=0.85, dome=(0.0, 0.0))
        def fx(y, z):
            return surface_point(base, 'x', y, z, lo=-0.05, hi=0.30)
        zc = 1.10
        _JOPS.extend([
            {'kind': 'cut', 'at': (fx(0.0, zc) + 0.002, 0.0, zc), 'size': (0.0055, 0.250),
             'axis': 'x', 'amount': 0.010, 'power': 2.0, 'rim': 0.008},
            {'kind': 'add', 'at': (fx(0.012, zc) - 0.002, 0.014, zc), 'size': (0.008, 0.240),
             'axis': 'x', 'amount': 0.007, 'power': 2.2, 'rim': 0.006},
            {'kind': 'add', 'at': (fx(-0.012, zc) - 0.002, -0.014, zc), 'size': (0.008, 0.240),
             'axis': 'x', 'amount': 0.007, 'power': 2.2, 'rim': 0.006}])
        for sy in (1, -1):
            _JOPS.append({'kind': 'add', 'at': (fx(sy * 0.090, 0.98) - 0.004, sy * 0.090, 0.98),
                          'size': (0.024, 0.090), 'axis': 'x', 'amount': 0.016, 'power': 1.8, 'rim': 0.020})
            _JOPS.append({'kind': 'cut', 'at': (fx(sy * 0.060, 1.02) - 0.002, sy * 0.060, 1.02),
                          'size': (0.012, 0.075), 'axis': 'x', 'amount': 0.013, 'power': 1.8, 'rim': 0.012})
            _JOPS.append({'kind': 'add', 'at': (fx(sy * 0.125, 1.10) - 0.004, sy * 0.125, 1.10),
                          'size': (0.026, 0.085), 'axis': 'x', 'amount': 0.014, 'power': 1.8, 'rim': 0.020})
    return _JOPS


def jacket(P):
    """The jacket: a shell over the torso, cut at the hem and the collar, and a sleeve tube on each
    arm, joined with a narrow blend so the shoulder reads as a seam instead of one slab. The armpit
    stays open, which is what gives the arm its own shadow against the body."""
    # The shell is built from the torso's own section table with a millimetre grow, not by pushing
    # the field out: shell_offset scales with the field's gradient, and the swept field is smooth
    # enough there that a 32 mm offset came out at 66 mm, wide enough to swallow the arms.
    st = _jst()
    z0, cx0, cy0, hu0, hv0, pw0 = st[0][3], st[0][1], st[0][2], st[0][4], st[0][5], st[0][7]
    roll = [(0, cx0, cy0, z0 - 0.018, hu0 - 0.024, hv0 - 0.024, 0, pw0),
            (1, cx0, cy0, z0 - 0.010, hu0 - 0.010, hv0 - 0.010, 0, pw0)]
    st = roll + [(i + 2, cx, cy, z, hu, hv, 0, pw) for (i, cx, cy, z, hu, hv, _, pw) in st]
    d = swept_loft(P, stations=st, safety=0.85, dome=(0.0, 0.0))
    d = sculpt(d, P, _JACKET_OPS())
    for sy in (1, -1):
        a = [x for x in _arm(sy, 0.034) if x[3] >= _arm_chain(sy)[2][2] + 0.008]
        a = bump_sections(a, [(_arm_chain(sy)[2][2], -0.014, -0.014, 0.085)])      # loose sleeve, closed at the cuff
        d = blend(d, swept_loft(P, stations=a, safety=0.85, dome=(1.0, 1.0)), 0.004)
        el = _arm_chain(sy)[1]
        d = gather_folds(d, P, el, (0.0, 0.0, 1.0), spacing=0.026, amp=0.006, radius=0.09,
                         side=(0.8, 0.0, -0.3))                                    # cloth bunches in the elbow bend
    # standing collar: it closes the jacket at the neck and gives the short neck its line
    cst = offset_sections([(0, -0.002, 0.0, L['neck'][2] - 0.040, 0.082, 0.078, 0, 2.3),
           (1, -0.002, 0.0, L['neck'][2] + 0.006, 0.079, 0.075, 0, 2.3),
           (2, 0.000, 0.0, L['neck'][2] + 0.020, 0.074, 0.070, 0, 2.3)], SWAY)
    coll = swept_loft(P, stations=bump_sections(cst, [(L['neck'][2] + 0.018, 0.010, 0.009, 0.010)]),
                      safety=0.85)                                   # rolled lip
    return blend(d, coll, 0.014)


def pants(P):
    """The same shell over the legs and the seat, cut at the waist and above the ankle."""
    st = grow_sections(_torso(zmin=L['hip'][2] - 0.062, zmax=L['hip'][2] + 0.100, sway=False), 0.040)
    d = swept_loft(P, stations=st, safety=0.85, dome=(0.0, 0.0))
    for sy in (1, -1):
        kz = _leg_chain(sy)[1][2]
        lg = [x for x in _leg(sy) if x[3] >= L['ankle_joint'][2] + 0.050]
        az = L['ankle_joint'][2]
        lg = bump_sections(grow_sections(lg, 0.034),
                           [(kz, -0.010, -0.008, 0.040),      # the knee pulls the cloth in
                            (kz - 0.115, 0.010, 0.008, 0.055),  # calf
                            (az + 0.060, -0.026, -0.026, 0.060)])   # tied at the ankle, cloth hangs over it
        d = blend(d, swept_loft(P, stations=lg, safety=0.85, dome=(1.0, 0.0)), 0.008)
        kn = _leg_chain(sy)[1]
        d = gather_folds(d, P, kn, (0.0, 0.0, 1.0), spacing=0.030, amp=0.007, radius=0.10, side=(1.0, 0.0, 0.0))
        d = gather_folds(d, P, (_leg_chain(sy)[2][0], _leg_chain(sy)[2][1], az + 0.075), (0.0, 0.0, 1.0),
                         spacing=0.024, amp=0.006, radius=0.07)       # gathered at the ankle
    return d


def _foot(P, sy):
    """A foot, not a box: heel, instep and toe mass blended, then cut flat on the ground."""
    a = _p(L['ankle_joint'], sy)
    ax, ay, az = a[0], a[1], a[2]
    dx = _leg_chain(sy)[2] - a      # the foot follows the posed ankle
    return place_field(lambda Q: blob_cluster(Q, [
        ((ax - 0.062, ay, az - 0.042), (0.056, 0.042, 0.050)),   # heel
        ((ax + 0.020, ay, az - 0.040), (0.082, 0.046, 0.042)),   # instep
        ((ax + 0.112, ay, az - 0.052), (0.070, 0.049, 0.032)),   # toe mass
        ((ax, ay, az - 0.018), (0.042, 0.040, 0.048)),           # ankle
        ((ax + 0.034, ay, 0.014), (0.150, 0.052, 0.014)),        # sole plate
        ((ax + 0.176, ay - sy * 0.026, az - 0.060), (0.026, 0.018, 0.020)),   # big toe
        ((ax + 0.170, ay - sy * 0.001, az - 0.062), (0.022, 0.016, 0.017)),
        ((ax + 0.160, ay + sy * 0.021, az - 0.064), (0.019, 0.015, 0.015)),
        ((ax + 0.148, ay + sy * 0.040, az - 0.066), (0.016, 0.013, 0.013))],   # small toes
        k=0.016, cut=((0.0, 0.0, 0.003), (0.0, 0.0, -1.0))), a, a + dx)(P)


def sandals(P):
    out = None
    for sy in (1, -1):
        f = _foot(P, sy)
        out = f if out is None else np.minimum(out, f)
    return out


# ------------------------------------------------------------------ clay scene
CLAY = plastic((0.42, 0.42, 0.44), rough=0.45)
B = lambda f, c, r: bound_field(f, c, r, margin=0.03)
objs = [Obj('body', B(body, (0.0, 0.0, 0.86), 0.92), CLAY),
        Obj('hands', B(hands, (0.0, 0.0, 0.78), 0.32), CLAY),
        Obj('head', B(head, (0.0, 0.0, 1.56), 0.18), CLAY),
        Obj('hair', B(hair, (0.0, 0.0, 1.60), 0.26), CLAY),
        Obj('band', B(band, (0.0, 0.0, 1.60), 0.18), CLAY),
        Obj('plate', B(plate, (0.0, 0.0, 1.60), 0.16), CLAY),
        Obj('eyes', B(eyes, (0.0, 0.0, 1.57), 0.16), CLAY),
        Obj('jacket', B(jacket, (0.0, 0.0, 1.12), 0.42), CLAY),
        Obj('pants', B(pants, (0.0, 0.0, 0.52), 0.52), CLAY),
        Obj('sandals', B(sandals, (0.0, 0.0, 0.10), 0.30), CLAY)]
lights = Lights3([(0.55, 1.10, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1),
                  (np.radians(120), 0.25, 0.30, 0.28, 1.4, 1), (np.radians(-115), 0.55, 0.10, 0.60, 3.0, 1, 0.45),
                  (np.radians(70), 0.50, 0.10, 0.55, 2.2, 1, 0.40), (np.radians(170), 0.45, 0.12, 0.55, 2.6, 1),
                  (np.radians(-20), 0.10, 0.55, 0.10, 0.9, 1), (np.radians(-135), 0.30, 0.20, 0.60, 1.0, -1)])
BBOX = ((-0.55, -0.55, -0.02), (0.55, 0.55, 1.88))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.26, floor_gloss=0.20)

# A raking key for reading form: one narrow softbox low and to the side, a weak fill opposite, and
# a rim from behind. The soft front-on studio light hides every plane; this one shows them.
lights_form = Lights3([(np.radians(-58), np.radians(9), 0.26, 0.11, 9.0, 1, 0.30),
                       (np.radians(84), np.radians(24), 0.30, 0.16, 0.55, 1),
                       (np.radians(150), np.radians(30), 0.20, 0.12, 1.6, 1),
                       (np.radians(-150), np.radians(6), 0.16, 0.08, 0.5, 1)])
scene_form = Scene(objs, lights_form, bbox=BBOX, floor_pool=0.10, floor_gloss=0.06)

VIEWS = {
    'head': dict(pos=(0.50, -0.38, 1.605), target=(0.02, 0.0, 1.575), fov=28),
    'headfront': dict(pos=(0.60, -0.06, 1.556), target=(0.02, 0.0, 1.548), fov=26),
    'headside': dict(pos=(0.10, -0.55, 1.560), target=(0.02, 0.0, 1.545), fov=26),
    'headwide': dict(pos=(0.80, -0.10, 1.575), target=(0.02, 0.0, 1.575), fov=34),
    'headwideside': dict(pos=(0.10, -0.80, 1.575), target=(0.02, 0.0, 1.575), fov=34),
    'body': dict(pos=(1.30, -1.55, 1.10), target=(0.02, 0.0, 0.95), fov=33),
    'bodyfront': dict(pos=(2.10, -0.10, 1.05), target=(0.02, 0.0, 0.95), fov=33),
    'full': dict(pos=(3.20, -2.40, 1.30), target=(0.02, 0.0, 0.86), fov=28),
    'fullfront': dict(pos=(4.00, -0.10, 1.00), target=(0.02, 0.0, 0.86), fov=28),
    'fullside': dict(pos=(0.10, -4.00, 1.00), target=(0.02, 0.0, 0.86), fov=28),
    'fullform': dict(pos=(3.20, -2.40, 1.30), target=(0.02, 0.0, 0.86), fov=28),
    'fullsideform': dict(pos=(0.10, -4.00, 1.00), target=(0.02, 0.0, 0.86), fov=28),
    'fullfrontform': dict(pos=(4.00, -0.10, 1.00), target=(0.02, 0.0, 0.86), fov=28),
    'hand': dict(pos=(0.45, 0.62, 0.78), target=(0.02, 0.21, 0.72), fov=20),
    'feet': dict(pos=(0.62, 0.40, 0.20), target=(0.03, 0.10, 0.05), fov=26),
    'waist': dict(pos=(1.05, -0.75, 1.05), target=(0.02, 0.0, 0.90), fov=26),
}

if __name__ == '__main__':
    from core import develop
    view = sys.argv[1]; W = int(sys.argv[2]); H = int(sys.argv[3]); path = sys.argv[4]
    ss = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    cam = VIEWS[view]
    sc = scene_form if view.endswith('form') else scene
    offs = [(0.0, 0.0), (0.5, 0.5), (0.5, 0.0), (0.0, 0.5)]
    hdr = sum(np.minimum(sc.render(W, H, cam, np.array(offs[k % 4]) - 0.5), 60.0)
              for k in range(ss)) / ss
    develop(hdr, path)
    print('TOOLS', tool_report()[0])
