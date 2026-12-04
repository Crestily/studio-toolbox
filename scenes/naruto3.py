# Naruto Uzumaki, built to a rig. Structure only: no colour beyond one clay tone.
# Every number that belongs to this character lives in rigs/naruto.json. This file holds
# only the parts the rig does not describe (hair, headband, plate, face features) and their
# placement relative to the rig landmarks.
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'subjects'))
from core11 import *
from human_rig import *

# cell sizes, drape targets and the ground object are scene numbers, not renderer knowledge
CELL = {'jacket': 0.0035, 'pants': 0.0035, 'jacket_t': 0.0035, 'sleeveL': 0.0035, 'sleeveR': 0.0035, 'collar_p': 0.0035, 'pants_t': 0.0035, 'plegL': 0.0035, 'plegR': 0.0035}
DRAPE_OBJECTS = ('jacket', 'pants')
GROUND_NAME = 'sandals'

TITLE = 'NARUTO UZUMAKI  -  rig build'

HERE = os.path.dirname(os.path.abspath(__file__))
RIG = rig_load(os.path.join(HERE, '..', 'rigs', 'naruto.json'))
L = rig_landmarks(RIG)
FP = rig_face_points(RIG)
U = L['hu']


def _surface_x(field, y, z, x0=-0.05, x1=0.22, n=600):
    """Where a field crosses zero along x at (y, z): the front of the face, not a guess."""
    xs = np.linspace(x0, x1, n)
    P = np.stack([xs, np.full(n, y), np.full(n, z)], axis=1)
    v = field(P)
    idx = np.where((v[:-1] <= 0) & (v[1:] > 0))[0]
    return float(xs[idx[-1] + 1]) if len(idx) else x1


def _skull0(P):
    return rig_head(P, RIG)


FACE_X = [_surface_x(_skull0, FP['eye'][i][1], FP['eye'][i][2]) for i in (0, 1)]
MOUTH_X = _surface_x(_skull0, FP['mouth'][1], FP['mouth'][2])


# ------------------------------------------------------------------ head: skull loft + face
def skull(P):
    d = rig_head(P, RIG)
    ez = FP['eye'][0][2]
    for sy, i in ((1, 0), (-1, 1)):
        ey = FP['eye'][i][1]
        d = dome(d, P, (0.0, sy * abs(ey) * 1.05, FP['brow'][2]), (0.030, 0.022), 0.0050,
                 axis='x', power=2.2, rim=0.010, rim_h=0.0)                     # brow shelf
        d = cavity(d, P, (FACE_X[i] - 0.001, ey, ez), (0.029, 0.020), 0.020, axis='x',
                   power=2.6, rim=0.0, rim_h=0.0)                               # almond socket
        d = cavity(d, P, (FACE_X[i] + 0.004, ey, ez - 0.019), (0.020, 0.004), 0.004,
                   axis='x', power=2.0)                                         # lower lid line
    d = blend(d, ellipsoid(P, V3(MOUTH_X - 0.014, FP['mouth'][1], FP['nose'][2]),
                           V3(0.014, 0.013, 0.024)), 0.012)                      # nose
    d = cavity(d, P, (MOUTH_X, FP['mouth'][1], FP['mouth'][2]), (0.030, 0.008), 0.011,
               axis='x', power=2.4, rim=0.010, rim_h=0.0028)                     # mouth slot
    d = dome(d, P, (0.0, FP['mouth'][1], FP['mouth'][2] - 0.011), (0.022, 0.007), 0.0030,
             axis='x', power=2.2, rim=0.008, rim_h=0.0)                          # lower lip
    d = cavity(d, P, (0.0, 0.0, L['chin'][2] + 0.012), (0.040, 0.046), 0.009, axis='z',
               power=2.6, rim=0.010, rim_h=0.0)                                  # under the jaw
    return d


def neck(P):
    n, c = L['neck'], L['chin']
    return taper_capsule(P, V3(n[0], 0, n[2] - 0.02), V3(c[0], 0, c[2]),
                         L['neck_w'] * 0.52, L['neck_w'] * 0.46)


def eyes(P):
    out = None
    r = 0.092 * L['head_w']
    for i in (0, 1):
        c = (FACE_X[i] - 0.026, FP['eye'][i][1], FP['eye'][i][2])
        ball = sphere(P, V3(*c), r)
        out = ball if out is None else np.minimum(out, ball)
    return out


def head(P):
    return blend(skull(P), neck(P), 0.020)


# ------------------------------------------------------------------ hair: swept tapered sheets
def _strands(n=18, seed=7):
    rng = np.random.default_rng(seed)
    hc, H, W, D = L['head_centre'], L['head_h'], L['head_w'], L['head_d']
    out = []
    for _ in range(n):
        th = rng.uniform(-2.9, 2.9)
        ph = rng.uniform(0.30, 1.25)
        dv = np.array([np.sin(ph) * np.cos(th), np.sin(ph) * np.sin(th), np.cos(ph)])
        if dv[0] > 0.15 and dv[2] < 0.75:
            continue
        root = np.array([hc[0], hc[1], hc[2] - H * 0.04]) + dv * np.array([D * 0.42, W * 0.44, H * 0.50])
        Ln = rng.uniform(0.22, 0.42) * H
        mid = root + dv * Ln * 0.55 + np.array([0.03, 0.0, 0.09]) * H
        tip = root + dv * Ln * 0.80 + np.array([-0.05, 0.0, 0.20]) * H
        T = tip - root
        T = T / max(np.linalg.norm(T), 1e-9)
        up = (1.0, 0.0, 0.0) if abs(T[2]) > 0.80 else (0.0, 0.0, 1.0)
        out.append((tuple(root), tuple(mid), tuple(tip), rng.uniform(0.9, 1.4),
                    rng.uniform(-0.5, 0.5), up))
    return out


def hair(P):
    hc, H, W, D = L['head_centre'], L['head_h'], L['head_w'], L['head_d']
    d = shell_offset(ellipsoid(P, V3(hc[0], 0.0, hc[2] - H * 0.02),
                               V3(D * 0.53, W * 0.50, H * 0.56)), P, 0.012,
                     region=(0.55 * P[:, 0] + (P[:, 2] - (hc[2] + H * 0.10))))
    for (root, mid, tip, w, tw, up) in _strands():
        s = swept_sheet(P, [root, mid, tip], half_w=0.026 * w, half_t=0.009,
                        taper=(1.0, 0.30), twist=tw, up=up, r=0.006)
        d = blend(d, s, 0.012)
    return d


# ------------------------------------------------------------------ headband and plate
def band(P):
    sk = skull(P)
    zb = FP['brow'][2] + 0.032
    return np.maximum(np.abs(sk - 0.004) - 0.004, np.abs(P[:, 2] - zb) - 0.014)


def plate(P):
    zb = FP['brow'][2] + 0.032
    hw = L['head_w'] * 0.30
    win = ((np.abs(P[:, 1] / hw) ** 4 + np.abs((P[:, 2] - zb) / 0.023) ** 4) ** 0.25 - 1.0) * 0.028
    d = shell_offset(skull(P), P, 0.013, region=win, rim=0.004, rim_h=0.004)
    d = cavity(d, P, (FACE_X[0] + 0.020, 0.0, zb), (0.018, 0.009), 0.004, axis='x',
               power=2.0, rim=0.004)
    return d


# ------------------------------------------------------------------ body: all from the rig
CHEST_X = _surface_x(lambda Q: rig_torso(Q, RIG), 0.050, L['chest'][2])
BACK_X = _surface_x(lambda Q: rig_torso(Q, RIG), -0.050, L['chest'][2])


def torso(P):
    d = rig_torso(P, RIG)
    for sy in (1, -1):                                        # pectoral: a plane, not a bump
        d = dome(d, P, (CHEST_X - 0.010, sy * 0.052, L['chest'][2] + 0.006), (0.070, 0.050),
                 0.009, axis='x', power=2.4, rim=0.010, rim_h=0.0)
        d = cavity(d, P, (CHEST_X - 0.002, sy * 0.052, L['chest'][2] - 0.032), (0.056, 0.005),
                   0.004, axis='x', power=2.0)                 # crease under the pectoral
        d = dome(d, P, (-BACK_X + 0.010, sy * 0.045, L['chest'][2] + 0.030), (0.058, 0.055),
                 0.007, axis='x', power=2.4, rim=0.012, rim_h=0.0)   # shoulder blade
    d = dome(d, P, (CHEST_X - 0.014, 0.0, L['waist'][2] + 0.070), (0.040, 0.030), 0.005,
             axis='x', power=2.2, rim=0.010, rim_h=0.0)         # sternum
    for sy in (1, -1):                                        # deltoid: the corner of the shoulder
        d = rig_mass(P, d, RIG, 'shoulder_joint', (-0.006, 0.060, 0.026), (0.070, 0.060, 0.055),
                     k=0.020, bound=0.080, sy=sy)
    d = rig_mass(P, d, RIG, 'hip', (0.330, 0.0, 0.010), (0.110, 0.078, 0.050),
                 k=0.024, bound=0.095)                        # pelvis
    return d


def arms(P):
    out = None
    for sy in (1, -1):
        a = rig_arm(P, RIG, sy)
        out = a if out is None else np.minimum(out, a)
    return out


def hands(P):
    out = None
    for sy in (1, -1):
        h = rig_hand(P, RIG, sy)
        out = h if out is None else np.minimum(out, h)
    return out


def skin(P):
    return np.minimum(np.minimum(head(P), arms(P)), hands(P))


# ------------------------------------------------------------------ clothing to the same landmarks
def jacket(P):
    t = torso(P)
    reg = np.maximum(P[:, 2] - (L['neck'][2] + 0.030), L['hip'][2] - P[:, 2])
    d = shell_offset(t, P, 0.011, region=reg, rim=0.004, rim_h=0.003)
    hem = np.maximum(np.abs(t + 0.005) - 0.004, np.abs(P[:, 2] - L['hip'][2]) - 0.009)
    d = np.minimum(d, hem)                                             # hem step on the hip line
    r = L['radii']
    for sy in (1, -1):
        sj = np.array(L['shoulder_joint']) * np.array([1.0, sy, 1.0])
        el = np.array(L['elbow']) * np.array([1.0, sy, 1.0])
        wr = np.array(L['wrist']) * np.array([1.0, sy, 1.0])
        sl = jointed_chain(P, [tuple(sj + np.array([-0.004, 0.004 * sy, -0.022])), tuple(el),
                               tuple(wr + np.array([0.0, 0.0, 0.020]))],
                           [r['upper_arm'] + 0.008, r['elbow'] + 0.010, r['forearm'] + 0.010,
                            r['wrist'] + 0.008], k=0.010)
        d = blend(d, sl, 0.020)
        cr = r['wrist'] + 0.010
        d = np.minimum(d, taper_capsule(P, V3(wr[0], wr[1], wr[2] + 0.004),
                                        V3(wr[0], wr[1], wr[2] + 0.016), cr + 0.014, cr + 0.014))
    collar = loft_sections(P, 'z',
                           [(L['neck'][2] - 0.030, 0.0, 0.0, L['neck_d'] * 0.62, L['neck_w'] * 0.66),
                            (L['neck'][2] + 0.020, 0.0, 0.0, L['neck_d'] * 0.56, L['neck_w'] * 0.60)],
                           power=2.4, cap=0.008)
    d = blend(d, collar, 0.010)
    return d


def pants(P):
    r = L['radii']
    d = loft_sections(P, 'z',
                      [(L['crotch_z'] - 0.010, 0.0, 0.0, L['hip_d'] * 0.52, L['hip_w'] * 0.54),
                       (L['hip'][2], 0.0, 0.0, L['hip_d'] * 0.50, L['hip_w'] * 0.47)],
                      power=2.6, cap=0.02)
    for sy in (1, -1):
        hp = np.array(L['hip_joint']) * np.array([1.0, sy, 1.0])
        kn = np.array(L['knee_joint']) * np.array([1.0, sy, 1.0])
        an = np.array(L['ankle_joint']) * np.array([1.0, sy, 1.0])
        leg = jointed_chain(P, [tuple(hp), tuple(kn), tuple(an + np.array([0, 0, 0.03]))],
                            [r['thigh'] + 0.020, r['knee'] + 0.018, r['calf'] + 0.018,
                             r['ankle'] + 0.016], k=0.012)
        leg = cavity(leg, P, (an[0], an[1], an[2] + 0.020),
                     (r['ankle'] + 0.014, r['ankle'] + 0.014), 0.030, axis='z',
                     power=2.2, rim=0.008, rim_h=0.002)                        # cuff opening
        d = blend(d, leg, 0.030)
    return d


def sandals(P):
    out = None
    for sy in (1, -1):
        f = rig_foot(P, RIG, sy)
        a = np.array(L['ankle_joint']) * np.array([1.0, sy, 1.0])
        cuff = np.maximum(np.abs(ellipsoid(P, V3(a[0], a[1], a[2] - 0.012),
                                           V3(U * 0.16, U * 0.15, U * 0.15))) - 0.010,
                          np.abs(P[:, 2] - (a[2] - 0.012)) - 0.024)
        s = np.minimum(f, cuff)
        out = s if out is None else np.minimum(out, s)
    return out


# ------------------------------------------------------------------ clay scene
CLAY = plastic((0.42, 0.42, 0.44), rough=0.45)
objs = [Obj('skin', skin, CLAY), Obj('hair', hair, CLAY), Obj('band', band, CLAY),
        Obj('plate', plate, CLAY), Obj('eyes', eyes, CLAY),
        Obj('jacket', jacket, CLAY), Obj('pants', pants, CLAY), Obj('sandals', sandals, CLAY)]
lights = Lights3([(0.55, 1.10, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1),
                  (np.radians(120), 0.25, 0.30, 0.28, 1.4, 1), (np.radians(-115), 0.55, 0.10, 0.60, 3.0, 1, 0.45),
                  (np.radians(70), 0.50, 0.10, 0.55, 2.2, 1, 0.40), (np.radians(170), 0.45, 0.12, 0.55, 2.6, 1),
                  (np.radians(-20), 0.10, 0.55, 0.10, 0.9, 1), (np.radians(-135), 0.30, 0.20, 0.60, 1.0, -1)])
scene = Scene(objs, lights, bbox=((-0.55, -0.55, -0.02), (0.55, 0.55, 1.88)), floor_pool=0.26,
              floor_gloss=0.20)

VIEWS = {
    'head': dict(pos=(0.50, -0.38, 1.605), target=(0.02, 0.0, 1.575), fov=28),
    'headfront': dict(pos=(0.72, -0.06, 1.575), target=(0.03, 0.0, 1.555), fov=30),
    'body': dict(pos=(1.30, -1.55, 1.10), target=(0.02, 0.0, 0.95), fov=33),
    'bodyfront': dict(pos=(2.10, -0.10, 1.05), target=(0.02, 0.0, 0.95), fov=33),
    'full': dict(pos=(3.20, -2.40, 1.30), target=(0.02, 0.0, 0.86), fov=28),
    'fullfront': dict(pos=(4.00, -0.10, 1.00), target=(0.02, 0.0, 0.86), fov=28),
    'fullside': dict(pos=(0.10, -4.00, 1.00), target=(0.02, 0.0, 0.86), fov=28),
}

if __name__ == '__main__':
    from core import develop
    view = sys.argv[1]; W = int(sys.argv[2]); H = int(sys.argv[3]); path = sys.argv[4]
    ss = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    cam = VIEWS[view]
    offs = [(0.0, 0.0), (0.5, 0.5), (0.5, 0.0), (0.0, 0.5)]
    hdr = sum(np.minimum(scene.render(W, H, cam, np.array(offs[k % 4]) - 0.5), 60.0)
              for k in range(ss)) / ss
    develop(hdr, path)
    print('TOOLS', tool_report()[0])
