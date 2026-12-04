# Naruto Uzumaki, second body: every limb and the torso are one swept surface each, joined with a
# soft union, instead of a chain of capsules. Same rig, same landmarks, same clothes to the same
# lines, so the two figures can be compared part by part. Subject numbers live here and in
# rigs/naruto.json; the tools are general and live in core.
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core11 import *
from rig12 import *
from naruto3 import skull, hair, band, plate, eyes, FACE_X, head as head3, _surface_x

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
    (L['shoulder'][2], 0.168, 0.093, -0.003, 2.4),
    (1.362, 0.142, 0.085, -0.003, 2.3),
    (1.383, 0.108, 0.070, -0.003, 2.2),
    (L['neck'][2] + 0.004, 0.068, 0.060, -0.002, 2.2),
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


def _stations(tab, joints, sy=1, grow=0.0):
    js = [_p(j, sy) for j in joints]
    out = []
    for i, (z, hu, hv, pw) in enumerate(tab):
        x, y = _along(z, js)
        out.append((i, x, y, z, hu + grow, hv + grow, 0, pw))
    return out


def _torso(grow=0.0, zmin=None, zmax=None):
    out = []
    for i, (z, hu, hv, cx, pw) in enumerate(TORSO):
        if zmin is not None and z < zmin: continue
        if zmax is not None and z > zmax: continue
        out.append((len(out), cx, 0.0, z, hu + grow, hv + grow, 0, pw))
    return out


def _neck():
    return [(i, cx, 0.0, z, hu, hv, 0, pw) for i, (z, hu, hv, cx, pw) in enumerate(NECK)]


def _arm(sy, grow=0.0):
    return _stations(ARM, [L['shoulder_joint'], L['elbow'], L['wrist']], sy, grow)


def _leg(sy, grow=0.0):
    return _stations(LEG, [L['hip_joint'], L['knee_joint'], L['ankle_joint']], sy, grow)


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
     'size': (0.080, 0.066), 'axis': 'x', 'amount': 0.009, 'power': 2.6, 'rim': 0.020}
    for sy in (1, -1)] + [
    {'kind': 'cut', 'at': (CHEST_X - 0.002, sy * 0.052, L['chest'][2] - 0.034),
     'size': (0.052, 0.005), 'axis': 'x', 'amount': 0.004, 'power': 2.0}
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


def hands(P):
    out = None
    for sy in (1, -1):
        h = rig_hand(P, RIG, sy)
        out = h if out is None else np.minimum(out, h)
    return out


def head(P):
    return head3(P)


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


def jacket(P):
    """The jacket: a shell over the torso, cut at the hem and the collar, and a sleeve tube on each
    arm, joined with a narrow blend so the shoulder reads as a seam instead of one slab. The armpit
    stays open, which is what gives the arm its own shadow against the body."""
    band = np.maximum(P[:, 2] - (L['neck'][2] + 0.028), (L['hip'][2] - 0.004) - P[:, 2])
    d = shell_offset(torso(P), P, 0.021, region=band, rim=0.005, rim_h=0.004)
    for sy in (1, -1):
        a = [x for x in _arm(sy, 0.015) if x[3] >= L['wrist'][2] + 0.030]
        d = blend(d, swept_loft(P, stations=a, safety=0.85, dome=(1.0, 0.0)), 0.010)
    # standing collar: it closes the jacket at the neck and gives the short neck its line
    coll = swept_loft(P, stations=[(0, -0.002, 0.0, L['neck'][2] - 0.030, 0.082, 0.078, 0, 2.3),
                                   (1, -0.002, 0.0, L['neck'][2] + 0.030, 0.079, 0.075, 0, 2.3),
                                   (2, 0.000, 0.0, L['neck'][2] + 0.052, 0.074, 0.070, 0, 2.3)],
                        safety=0.85)
    return blend(d, coll, 0.014)


def pants(P):
    """The same shell over the legs and the seat, cut at the waist and above the ankle."""
    reg = np.maximum(P[:, 2] - (L['hip'][2] + 0.028), (L['ankle_joint'][2] + 0.050) - P[:, 2])
    return shell_offset(body(P), P, 0.024, region=reg, rim=0.005, rim_h=0.004)


def sandals(P):
    out = None
    for sy in (1, -1):
        f = rig_foot(P, RIG, sy)
        a = _p(L['ankle_joint'], sy)
        cuff = np.maximum(np.abs(ellipsoid(P, V3(a[0], a[1], a[2] - 0.012),
                                           V3(U * 0.16, U * 0.15, U * 0.15))) - 0.010,
                          np.abs(P[:, 2] - (a[2] - 0.012)) - 0.024)
        s = np.minimum(f, cuff)
        out = s if out is None else np.minimum(out, s)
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
    'body': dict(pos=(1.30, -1.55, 1.10), target=(0.02, 0.0, 0.95), fov=33),
    'bodyfront': dict(pos=(2.10, -0.10, 1.05), target=(0.02, 0.0, 0.95), fov=33),
    'full': dict(pos=(3.20, -2.40, 1.30), target=(0.02, 0.0, 0.86), fov=28),
    'fullfront': dict(pos=(4.00, -0.10, 1.00), target=(0.02, 0.0, 0.86), fov=28),
    'fullside': dict(pos=(0.10, -4.00, 1.00), target=(0.02, 0.0, 0.86), fov=28),
    'fullform': dict(pos=(3.20, -2.40, 1.30), target=(0.02, 0.0, 0.86), fov=28),
    'fullsideform': dict(pos=(0.10, -4.00, 1.00), target=(0.02, 0.0, 0.86), fov=28),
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
