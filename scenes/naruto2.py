# Naruto Uzumaki, structure pass, rebuilt on core11. Structure only: no colour, no materials
# beyond one clay tone. Every number that belongs to this character lives in this file.
import numpy as np, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
from core11 import *
import figure_tools as F

TITLE = 'NARUTO UZUMAKI  -  structure pass'

# landmarks: figure faces +x, up is +z, height about 1.72
Z_ANK, Z_KNEE, Z_HIP = 0.100, 0.470, 0.930
Z_WAIST, Z_CHEST, Z_SHLD = 1.055, 1.240, 1.352
Z_NECK, Z_CHIN, Z_HEAD = 1.400, 1.470, 1.585
HIPY = 0.078

# ------------------------------------------------------------------ head: one lofted stack
# (z, centre x, centre y, half x, half y): the skull, jaw and cheek from a single table
HEAD_SEC = [
    (1.440, 0.014, 0.0, 0.040, 0.032),
    (1.468, 0.026, 0.0, 0.046, 0.038),
    (1.500, 0.026, 0.0, 0.060, 0.054),
    (1.530, 0.018, 0.0, 0.074, 0.068),
    (1.562, 0.010, 0.0, 0.090, 0.088),
    (1.596, 0.004, 0.0, 0.094, 0.096),
    (1.630, 0.002, 0.0, 0.090, 0.094),
    (1.664, 0.000, 0.0, 0.072, 0.076),
    (1.694, 0.000, 0.0, 0.038, 0.042),
]
EYE_C = (0.070, 0.043, 1.566)


def _eye_gate(P, sy):
    return np.maximum(np.abs(P[:, 1] - sy * EYE_C[1]) - 0.034, np.abs(P[:, 2] - EYE_C[2]) - 0.030)


def skull(P):
    d = loft_sections(P, 'z', HEAD_SEC, power=2.3, cap=0.030)
    d = planar_cut(d, P, (0.87, 0.0, -0.49), -0.6070, gate=(P[:, 2] - 1.535), depth=0.10, bevel=0.006)
    for sy in (1, -1):
        d = planar_cut(d, P, (0.90, sy * 0.44, 0.0), 0.90 * 0.072 + 0.44 * 0.048,
                       gate=(P[:, 2] - 1.545), depth=0.10, bevel=0.006)
    for sy in (1, -1):                                   # brow: a low shelf from a dome, not a plate
        d = dome(d, P, (0.0, sy * 0.040, 1.596), (0.028, 0.024), 0.0045, axis='x', power=2.2,
                 rim=0.010, rim_h=0.0012)
    for sy in (1, -1):
        d = cavity(d, P, (0.086, sy * EYE_C[1], EYE_C[2]), (0.030, 0.021), 0.014, axis='x',
                   power=2.7, rim=0.004, rim_h=0.0008)                 # almond socket, no flat facet
        y0 = sy * EYE_C[1]
        d = blend(d, swept_sheet(P, [(0.086, y0 - 0.026, 1.582), (0.090, y0, 1.591),
                                     (0.086, y0 + 0.026, 1.584)],
                                 half_w=0.0042, half_t=0.0024, taper=(1.0, 0.8), up=(0, 0, 1)), 0.006)
        d = blend(d, swept_sheet(P, [(0.085, y0 - 0.022, 1.550), (0.088, y0, 1.547),
                                     (0.085, y0 + 0.022, 1.550)],
                                 half_w=0.0026, half_t=0.0018, taper=(1.0, 0.8), up=(0, 0, 1)), 0.004)
    d = cavity(d, P, (0.096, 0.0, 1.500), (0.023, 0.008), 0.013, axis='x', power=2.4,
               rim=0.010, rim_h=0.0028)
    for sy in (1, -1):
        d = cavity(d, P, (0.094, sy * 0.023, 1.501), (0.004, 0.004), 0.009, axis='x', power=2.0)
    d = dome(d, P, (0.0, 0.0, 1.489), (0.020, 0.006), 0.0022, axis='x', power=2.2,
             rim=0.008, rim_h=0.0008)
    d = cavity(d, P, (0.0, 0.0, 1.424), (0.044, 0.050), 0.010, axis='z', power=2.6,
               rim=0.010, rim_h=0.0)
    for sy in (1, -1):
        d = blend(d, ellipsoid(P, V3(0.094, sy * 0.016, 1.536), V3(0.013, 0.010, 0.009)), 0.007)
        d = cavity(d, P, (0.101, sy * 0.012, 1.529), (0.005, 0.004), 0.005, axis='x', power=2.0)
    d = blend(d, swept_sheet(P, [(0.078, 0.0, 1.578), (0.092, 0.0, 1.556), (0.097, 0.0, 1.542)],
                             half_w=0.012, half_t=0.008, taper=(1.0, 0.82), up=(1, 0, 0)), 0.010)
    for sy in (1, -1):
        e = ellipsoid(P, V3(0.004, sy * 0.094, 1.570), V3(0.019, 0.012, 0.028))
        e = cavity(e, P, (0.004, sy * 0.104, 1.570), (0.013, 0.018), 0.008, axis='y',
                   power=2.0, rim=0.004, rim_h=0.001)
        d = blend(d, e, 0.008)
    return d


def eyes(P):
    out = None
    for sy in (1, -1):
        c = (0.050, sy * EYE_C[1], EYE_C[2])
        ball, iris_r, pupil_r, lid = eye(P, c, 0.0170, look=(1.0, sy * 0.05, 0.02),
                                        iris_r=0.60, pupil_r=0.28, lid=0.92)
        cap = shell_offset(ball, P, 0.0032, region=(P[:, 2] - (c[2] + 0.004)))
        b = np.minimum(ball, cap)
        out = b if out is None else np.minimum(out, b)
    return out


def neck(P):
    d = taper_capsule(P, V3(0.006, 0, 1.330), V3(0.010, 0, 1.452), 0.052, 0.046)
    d = planar_cut(d, P, (0.0, 0.0, 1.0), 1.452, bevel=0.004)
    return d


def eyes(P):
    out = None
    for sy in (1, -1):
        c = (0.058, sy * 0.044, 1.582)
        ball, iris_r, pupil_r, lid = eye(P, c, 0.0165, look=(1.0, sy * 0.06, 0.04),
                                        iris_r=0.62, pupil_r=0.30, lid=0.78)
        b = np.minimum(ball, lid)                                                # the lid cuts the ball
        out = b if out is None else np.minimum(out, b)
    return out


def head(P):
    return blend(skull(P), neck(P), 0.020)


# ------------------------------------------------------------------ hair: swept tapered sheets
def _strands(n=16, seed=7):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        th = rng.uniform(-2.9, 2.9)
        ph = rng.uniform(0.30, 1.25)
        dv = np.array([np.sin(ph) * np.cos(th), np.sin(ph) * np.sin(th), np.cos(ph)])
        if dv[0] > 0.15 and dv[2] < 0.75:            # leave the forehead for the protector
            continue
        root = np.array([0.004, 0.0, 1.586]) + dv * np.array([0.082, 0.084, 0.096])   # inside the scalp
        L = rng.uniform(0.055, 0.105)
        mid = root + dv * L * 0.55 + np.array([0.008, 0.0, 0.022])
        tip = root + dv * L * 0.80 + np.array([-0.012, 0.0, 0.050])
        T = tip - root; T = T / max(np.linalg.norm(T), 1e-9)
        up = (1.0, 0.0, 0.0) if abs(T[2]) > 0.80 else (0.0, 0.0, 1.0)
        out.append((tuple(root), tuple(mid), tuple(tip), rng.uniform(0.9, 1.4),
                    rng.uniform(-0.5, 0.5), up))
    return out


def hair(P):
    d = shell_offset(ellipsoid(P, V3(0.0, 0, 1.592), V3(0.104, 0.096, 0.118)), P, 0.010,
                     region=(0.55 * P[:, 0] + (P[:, 2] - 1.606)))          # cap over the scalp
    for (root, mid, tip, w, tw, up) in _strands():
        s = swept_sheet(P, [root, mid, tip], half_w=0.026 * w, half_t=0.009,
                        taper=(1.0, 0.30), twist=tw, up=up, r=0.006)
        d = blend(d, s, 0.012)
    return d


def band(P):
    sk = skull(P)
    return np.maximum(np.abs(sk - 0.004) - 0.004, np.abs(P[:, 2] - 1.652) - 0.013)


def plate(P):
    win = ((np.abs(P[:, 1] / 0.050) ** 4 + np.abs((P[:, 2] - 1.654) / 0.022) ** 4) ** 0.25 - 1.0) * 0.026
    d = shell_offset(skull(P), P, 0.012, region=win, rim=0.004, rim_h=0.004)
    d = cavity(d, P, (0.106, 0.0, 1.654), (0.016, 0.008), 0.004, axis='x', power=2.0, rim=0.004)
    return d


# ------------------------------------------------------------------ torso: one lofted section
TORSO_SEC = [
    (0.895, 0.000, 0.0, 0.082, 0.122),
    (0.960, 0.002, 0.0, 0.080, 0.120),
    (1.055, 0.000, 0.0, 0.072, 0.110),
    (1.150, 0.004, 0.0, 0.082, 0.140),
    (1.240, 0.004, 0.0, 0.092, 0.162),
    (1.320, 0.002, 0.0, 0.088, 0.186),
    (1.372, 0.000, 0.0, 0.070, 0.120),
    (1.405, 0.000, 0.0, 0.052, 0.062),
]


def torso(P):
    return loft_sections(P, 'z', TORSO_SEC, power=2.4, cap=0.030)


def jacket(P):
    reg = np.maximum(P[:, 2] - 1.372, 0.880 - P[:, 2])
    d = shell_offset(torso(P), P, 0.018, region=reg, rim=0.022, rim_h=0.008)
    hem = np.maximum(np.abs(torso(P) - 0.016) - 0.004, np.abs(P[:, 2] - 0.930) - 0.010)
    d = np.minimum(d, hem)                                                    # hem band
    for sy in (1, -1):                                                        # sleeves
        d = blend(d, jointed_chain(P, [(0.0, sy * 0.150, 1.330), (0.006, sy * 0.198, 1.170),
                                       (0.012, sy * 0.220, 1.020), (0.018, sy * 0.232, 0.872)],
                                   [0.056, 0.048, 0.042, 0.036], k=0.012), 0.022)
    for sy in (1, -1):                                                        # shoulder mass
        d = dome(d, P, (0.0, sy * 0.146, 1.326), (0.064, 0.060), 0.020, axis='z', power=2.2,
                 rim=0.024, rim_h=0.0016)
        d = crease_ring(d, P, 'z', (0.010, sy * 0.218, 1.020), 0.042, 0.006, 0.0022)   # elbow crease
    collar = F.belt(P, V3(0.004, 0, 1.392), V3(0.076, 0.086, 0.062), 0.008, 1.392, 0.026)
    d = blend(d, collar, 0.012)
    d = blend(d, taper_capsule(P, V3(0.004, 0, 1.330), V3(0.008, 0, 1.410), 0.062, 0.052), 0.020)
    return d


def pants(P):
    d = loft_sections(P, 'z', [(0.860, 0.0, 0.0, 0.090, 0.130), (0.930, 0.0, 0.0, 0.092, 0.134)],
                      power=2.6, cap=0.02)
    for sy in (1, -1):
        leg = jointed_chain(P, [(0.0, sy * HIPY, 0.930), (0.006, sy * 0.086, 0.700),
                                (0.010, sy * 0.090, Z_KNEE), (0.004, sy * 0.094, 0.230),
                                (0.0, sy * 0.094, 0.115)],
                            [0.082, 0.070, 0.060, 0.050, 0.046], k=0.012)
        leg = cavity(leg, P, (0.0, sy * 0.094, 0.118), (0.052, 0.048), 0.030, axis='z',
                     power=2.2, rim=0.008, rim_h=0.002)                   # trouser cuff opening
        d = blend(d, leg, 0.030)
    return d


def hands(P):
    out = None
    for sy in (1, -1):
        palm = loft_sections(P, 'z', [(0.800, 0.024, sy * 0.234, 0.030, 0.026),
                                      (0.828, 0.028, sy * 0.234, 0.034, 0.028),
                                      (0.856, 0.028, sy * 0.234, 0.030, 0.026)], power=3.0, cap=0.010)
        h = palm
        for i, fy in enumerate((-0.036, -0.012, 0.012, 0.036)):
            y0 = sy * (0.234 + fy)
            h = np.minimum(h, jointed_chain(P, [(0.030, y0, 0.800), (0.036, y0, 0.770),
                                                (0.034, y0, 0.740), (0.026, y0, 0.718)],
                                            [0.0145, 0.0132, 0.0118, 0.0098],
                                            crease=0.0018, crease_w=0.007))
        h = np.minimum(h, jointed_chain(P, [(0.028, sy * 0.208, 0.836), (0.052, sy * 0.200, 0.816),
                                            (0.062, sy * 0.194, 0.796)],
                                        [0.0165, 0.0148, 0.0115], crease=0.0018, crease_w=0.007))
        out = h if out is None else np.minimum(out, h)
    return out


def sandals(P):
    out = None
    for sy in (1, -1):
        foot = box(P, V3(0.045, sy * 0.094, 0.030), V3(0.125, 0.048, 0.030), 0.020)
        cuff = np.maximum(np.abs(ellipsoid(P, V3(0.0, sy * 0.094, 0.100), V3(0.058, 0.055, 0.055))) - 0.011,
                          np.abs(P[:, 2] - 0.100) - 0.026)
        f = np.minimum(foot, cuff)
        out = f if out is None else np.minimum(out, f)
    return out


def skin(P):
    return np.minimum(head(P), hands(P))


# ------------------------------------------------------------------ clay scene
CLAY = plastic((0.42, 0.42, 0.44), rough=0.45)
objs = [Obj('skin', skin, CLAY), Obj('hair', hair, CLAY), Obj('band', band, CLAY),
        Obj('plate', plate, CLAY), Obj('eyes', eyes, CLAY),
        Obj('jacket', jacket, CLAY), Obj('pants', pants, CLAY), Obj('sandals', sandals, CLAY)]
lights = Lights3([(0.55, 1.10, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1),
                  (np.radians(120), 0.25, 0.30, 0.28, 1.4, 1), (np.radians(-115), 0.55, 0.10, 0.60, 3.0, 1, 0.45),
                  (np.radians(70), 0.50, 0.10, 0.55, 2.2, 1, 0.40), (np.radians(170), 0.45, 0.12, 0.55, 2.6, 1),
                  (np.radians(-20), 0.10, 0.55, 0.10, 0.9, 1), (np.radians(-135), 0.30, 0.20, 0.60, 1.0, -1)])
scene = Scene(objs, lights, bbox=((-0.55, -0.55, -0.02), (0.55, 0.55, 1.88)), floor_pool=0.26, floor_gloss=0.20)

VIEWS = {
    'head': dict(pos=(0.50, -0.38, 1.605), target=(0.02, 0.0, 1.575), fov=28),
    'headfront': dict(pos=(0.72, -0.06, 1.575), target=(0.03, 0.0, 1.555), fov=30),
    'body': dict(pos=(1.30, -1.55, 1.10), target=(0.02, 0.0, 0.95), fov=33),
    'bodyfront': dict(pos=(2.10, -0.10, 1.05), target=(0.02, 0.0, 0.95), fov=33),
}

if __name__ == '__main__':
    from core import develop
    view = sys.argv[1]; W = int(sys.argv[2]); H = int(sys.argv[3]); path = sys.argv[4]
    ss = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    cam = VIEWS[view]
    offs = [(0.0, 0.0), (0.5, 0.5), (0.5, 0.0), (0.0, 0.5)]
    hdr = sum(np.minimum(scene.render(W, H, cam, np.array(offs[k % 4]) - 0.5), 60.0) for k in range(ss)) / ss
    develop(hdr, path)
    print('TOOLS', tool_report()[0])
