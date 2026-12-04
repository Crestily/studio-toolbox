# Naruto Uzumaki - built from the agent's own knowledge of the character, no reference image.
# General tools only: core.py (95 general tools) + figure_tools.py (limbs, spikes, belts, plates).
# Every number that belongs to this character lives in this file.
import numpy as np
import sys
import core as C
from core import (V3, ellipsoid, box, capsule, torus, smooth_union, subtract, intersect,
                  crease_plane, clamp, smoothstep, Obj, Scene, Lights, paint, plastic, metal,
                  rubber, light_emitter, develop, tool_report)
import figure_tools as F

# cell sizes, drape targets and the ground object are scene numbers, not renderer knowledge
CELL = {'jacket': 0.0035, 'pants': 0.0035, 'jacket_t': 0.0035, 'sleeveL': 0.0035, 'sleeveR': 0.0035, 'collar_p': 0.0035, 'pants_t': 0.0035, 'plegL': 0.0035, 'plegR': 0.0035}
DRAPE_OBJECTS = ('jacket', 'pants')
GROUND_NAME = 'sandals'

TITLE = 'NARUTO UZUMAKI  -  smooth mesh'

# --- landmarks (metres; figure faces +x, up is +z, height about 1.72, anime head size)
Z_ANK, Z_KNEE, Z_HIP = 0.100, 0.470, 0.930
Z_WAIST, Z_CHEST, Z_SHLD = 1.055, 1.240, 1.352
Z_NECK, Z_CHIN, Z_HEAD = 1.400, 1.470, 1.585
HIPY = 0.078


# ------------------------------------------------------------------ skin: head, neck
def skin_head(P):
    d = ellipsoid(P, V3(0.006, 0, Z_HEAD), V3(0.100, 0.092, 0.118))                 # skull
    d = smooth_union(d, ellipsoid(P, V3(0.030, 0, 1.510), V3(0.076, 0.068, 0.062)), 0.020)   # jaw
    d = smooth_union(d, ellipsoid(P, V3(0.016, 0, 1.462), V3(0.056, 0.052, 0.042)), 0.018)   # chin
    for sy in (1, -1):                                                               # ears
        d = smooth_union(d, ellipsoid(P, V3(0.0, sy * 0.092, 1.578), V3(0.020, 0.012, 0.032)), 0.008)
    d = smooth_union(d, F.taper_capsule(P, V3(0.0, 0, 1.375), V3(0.008, 0, 1.480), 0.050, 0.046), 0.028)  # neck
    d = smooth_union(d, ellipsoid(P, V3(0.100, 0, 1.570), V3(0.018, 0.015, 0.015)), 0.010)   # nose
    d = smooth_union(d, F.taper_capsule(P, V3(0.092, 0, 1.615), V3(0.102, 0, 1.578), 0.011, 0.014), 0.008)
    for sy in (1, -1):                                                               # brow ridges
        d = smooth_union(d, F.curved_capsule(P, V3(0.090, sy * 0.014, 1.635), V3(0.070, sy * 0.060, 1.628),
                                             V3(0.086, sy * 0.038, 1.643), 0.008, 0.006), 0.006)
    for sy in (1, -1):                                                               # eye sockets
        d = subtract(d, ellipsoid(P, V3(0.089, sy * 0.042, 1.602), V3(0.022, 0.032, 0.019)))
    d = subtract(d, F.curved_capsule(P, V3(0.092, -0.026, 1.522), V3(0.092, 0.026, 1.522),
                                     V3(0.099, 0, 1.514), 0.006, 0.006))              # mouth
    for sy in (1, -1):                                                               # whisker marks
        for zz in (1.540, 1.558, 1.576):
            d = subtract(d, ellipsoid(P, V3(0.066, sy * 0.068, zz), V3(0.024, 0.032, 0.0045)))
    return d


def hands(P):
    d = None
    for sy in (1, -1):
        h = ellipsoid(P, V3(0.030, sy * 0.238, 0.815), V3(0.030, 0.026, 0.052))
        h = smooth_union(h, F.taper_capsule(P, V3(0.026, sy * 0.226, 0.845), V3(0.046, sy * 0.222, 0.805),
                                            0.014, 0.010), 0.012)                     # thumb
        d = h if d is None else np.minimum(d, h)
    return d


def skin(P):
    return np.minimum(skin_head(P), hands(P))


# ------------------------------------------------------------------ hair
def hair(P):
    cap = ellipsoid(P, V3(0.0, 0, 1.594), V3(0.108, 0.100, 0.124))
    plane = 0.45 * P[:, 0] + (P[:, 2] - 1.615)          # positive above and behind
    cap = intersect(cap, -plane / 1.10)                 # keeps the top and the back of the head
    rng = np.random.default_rng(11)
    roots, tips = [], []
    for _ in range(30):
        th = rng.uniform(-np.pi, np.pi)
        ph = rng.uniform(0.12, 1.30)
        dv = np.array([np.sin(ph) * np.cos(th), np.sin(ph) * np.sin(th), np.cos(ph)])
        if dv[0] > 0.35 and dv[2] < 0.55:               # leave the forehead for the protector
            continue
        root = np.array([0.0, 0.0, 1.594]) + dv * np.array([0.104, 0.096, 0.118])
        L = rng.uniform(0.060, 0.130)
        tip = root + dv * L * 0.85 + np.array([0.0, 0.0, 0.032])
        roots.append(root)
        tips.append(tip)
    sp = F.spikes(P, roots, tips, r0=0.024, r1=0.004, bend=0.16)
    return np.minimum(cap, sp)


# ------------------------------------------------------------------ forehead protector
def band(P):
    return F.belt(P, V3(0.006, 0, 1.588), V3(0.107, 0.098, 0.120), 0.006, 1.645, 0.022)


def plate(P):
    d = F.rounded_plate(P, V3(0.104, 0, 1.645), V3(0.007, 0.058, 0.031), 0.007)
    d = subtract(d, torus(P, 'x', V3(0.111, 0, 1.645), 0.018, 0.0022))   # leaf mark too small to model honestly
    return d


def eyes(P):
    d = None
    for sy in (1, -1):
        b = ellipsoid(P, V3(0.086, sy * 0.042, 1.601), V3(0.015, 0.018, 0.014))
        d = b if d is None else np.minimum(d, b)
    return d


def iris(P):
    d = None
    for sy in (1, -1):
        b = C.sphere(P, V3(0.096, sy * 0.042, 1.601), 0.0085)
        d = b if d is None else np.minimum(d, b)
    return d


# ------------------------------------------------------------------ outfit
def jacket(P):
    d = ellipsoid(P, V3(0, 0, 0.925), V3(0.108, 0.138, 0.082))
    d = smooth_union(d, ellipsoid(P, V3(0, 0, Z_WAIST), V3(0.092, 0.122, 0.085)), 0.050)
    d = smooth_union(d, ellipsoid(P, V3(0.004, 0, Z_CHEST), V3(0.108, 0.158, 0.105)), 0.050)
    d = smooth_union(d, ellipsoid(P, V3(0, 0, Z_SHLD), V3(0.100, 0.182, 0.088)), 0.045)
    collar = np.maximum(np.abs(ellipsoid(P, V3(0.004, 0, 1.395), V3(0.070, 0.078, 0.058))) - 0.010,
                        np.abs(P[:, 2] - 1.400) - 0.030)
    d = smooth_union(d, collar, 0.014)
    for sy in (1, -1):                                                               # sleeves
        d = smooth_union(d, F.taper_capsule(P, V3(0.0, sy * 0.176, 1.345), V3(0.012, sy * 0.222, 1.100),
                                            0.058, 0.046), 0.040)
        d = smooth_union(d, F.taper_capsule(P, V3(0.012, sy * 0.222, 1.100), V3(0.022, sy * 0.234, 0.855),
                                            0.046, 0.038), 0.032)
    d = subtract(d, F.taper_capsule(P, V3(0.100, 0, 1.290), V3(0.092, 0, 0.930), 0.004))     # zip
    hem = np.maximum(np.abs(ellipsoid(P, V3(0, 0, 0.925), V3(0.108, 0.138, 0.082))) - 0.010,
                     np.abs(P[:, 2] - 0.905) - 0.004)
    d = subtract(d, hem)
    return d


def pants(P):
    d = None
    for sy in (1, -1):
        leg = F.taper_capsule(P, V3(0.0, sy * HIPY, 0.905), V3(0.010, sy * 0.090, Z_KNEE), 0.092, 0.066)
        leg = smooth_union(leg, F.taper_capsule(P, V3(0.010, sy * 0.090, Z_KNEE), V3(0.0, sy * 0.094, 0.115),
                                                0.066, 0.050), 0.028)
        d = leg if d is None else smooth_union(d, leg, 0.040)
    d = smooth_union(d, ellipsoid(P, V3(0, 0, 0.900), V3(0.105, 0.132, 0.072)), 0.030)
    for sy in (1, -1):                                                               # knee crease
        gate = (np.abs(P[:, 1] - sy * 0.090) < 0.078) & (P[:, 0] > -0.03)
        d = crease_plane(d, P, (0.0, 0.0, 1.0), 0.468, 0.012, 0.004, gate=gate)
    return d


def sandals(P):
    d = None
    for sy in (1, -1):
        foot = box(P, V3(0.045, sy * 0.094, 0.030), V3(0.125, 0.048, 0.030), 0.020)
        cuff = np.maximum(np.abs(ellipsoid(P, V3(0.0, sy * 0.094, 0.100), V3(0.058, 0.055, 0.055))) - 0.011,
                          np.abs(P[:, 2] - 0.100) - 0.028)
        f = np.minimum(foot, cuff)
        d = f if d is None else np.minimum(d, f)
    return d


# ------------------------------------------------------------------ mesh path: one grid per part
PARTS = [
    dict(name='skin', sdf=skin_head, lo=(-0.16, -0.14, 1.40), hi=(0.19, 0.14, 1.74), res=0.0045, color=(0.90, 0.72, 0.60)),
    dict(name='hands', sdf=hands, lo=(-0.01, -0.29, 0.75), hi=(0.08, 0.29, 0.88), res=0.0035, color=(0.90, 0.72, 0.60)),
    dict(name='hair', sdf=hair, lo=(-0.19, -0.16, 1.46), hi=(0.19, 0.16, 1.84), res=0.0050, color=(0.96, 0.82, 0.30)),
    dict(name='band', sdf=band, lo=(-0.16, -0.14, 1.58), hi=(0.19, 0.14, 1.71), res=0.0035, color=(0.10, 0.16, 0.34)),
    dict(name='plate', sdf=plate, lo=(0.07, -0.09, 1.59), hi=(0.14, 0.09, 1.70), res=0.0025, color=(0.72, 0.74, 0.76)),
    dict(name='eyew', sdf=eyes, lo=(0.05, -0.09, 1.55), hi=(0.13, 0.09, 1.65), res=0.0020, color=(0.95, 0.95, 0.95)),
    dict(name='iris', sdf=iris, lo=(0.07, -0.07, 1.56), hi=(0.13, 0.07, 1.64), res=0.0018, color=(0.22, 0.45, 0.80)),
    dict(name='jacket', sdf=jacket, lo=(-0.18, -0.30, 0.87), hi=(0.20, 0.30, 1.44), res=0.0075, color=(0.92, 0.36, 0.08)),
    dict(name='pants', sdf=pants, lo=(-0.15, -0.19, 0.08), hi=(0.16, 0.19, 0.98), res=0.0085, color=(0.88, 0.34, 0.07)),
    dict(name='sandals', sdf=sandals, lo=(-0.11, -0.19, 0.00), hi=(0.20, 0.19, 0.15), res=0.0045, color=(0.10, 0.10, 0.13)),
]

# ------------------------------------------------------------------ render path: materials
SKIN = plastic((0.62, 0.40, 0.30), rough=0.55)
HAIR = plastic((0.86, 0.62, 0.09), rough=0.42)
ORANGE = plastic((0.74, 0.20, 0.02), rough=0.55)
ORANGE2 = plastic((0.66, 0.17, 0.02), rough=0.60)
NAVY = plastic((0.03, 0.05, 0.14), rough=0.50)
STEEL = metal((0.66, 0.67, 0.69), rough=0.25)
EYEW = plastic((0.80, 0.80, 0.80), rough=0.25)
IRIS = plastic((0.05, 0.18, 0.55), rough=0.18)
DARK = plastic((0.03, 0.03, 0.04), rough=0.60)

objs = [Obj('skin', skin, SKIN), Obj('hair', hair, HAIR), Obj('band', band, NAVY),
        Obj('plate', plate, STEEL), Obj('eyes', eyes, EYEW), Obj('iris', iris, IRIS),
        Obj('jacket', jacket, ORANGE), Obj('pants', pants, ORANGE2), Obj('sandals', sandals, DARK)]

lights = Lights([(0.55, 1.10, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1),
                 (np.radians(120), 0.25, 0.30, 0.28, 1.4, 1), (np.radians(-115), 0.55, 0.10, 0.60, 3.0, 1, 0.45),
                 (np.radians(70), 0.50, 0.10, 0.55, 2.2, 1, 0.40), (np.radians(170), 0.45, 0.12, 0.55, 2.6, 1),
                 (np.radians(-20), 0.10, 0.55, 0.10, 0.9, 1), (np.radians(-135), 0.30, 0.20, 0.60, 1.0, -1)])
scene = Scene(objs, lights, bbox=((-0.55, -0.55, -0.02), (0.55, 0.55, 1.88)), floor_pool=0.26, floor_gloss=0.20)

if __name__ == '__main__':
    W, H, path = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    cam = dict(pos=(1.45, -1.62, 1.32), target=(0.02, 0.0, 0.95), fov=33, aperture=0.012, focus=2.3)
    offs = [(0.0, 0.0), (0.5, 0.5), (0.5, 0.0), (0.0, 0.5), (0.25, 0.75), (0.75, 0.25), (0.25, 0.25), (0.75, 0.75)]
    k = int(sys.argv[4]) if len(sys.argv) > 4 else -1
    if k >= 0:
        h = np.minimum(scene.render(W, H, cam, np.array(offs[k % 8]) - 0.5, seed=k), 60.0)
        np.save(f'{path}.pass{k}.npy', h.astype('float32'))
    else:
        import glob
        fs = sorted(glob.glob(f'{path}.pass*.npy'))
        hdr = sum(np.load(f) for f in fs) / len(fs)
        develop(hdr, path, 1.15)
        print('passes', len(fs), 'TOOLS', tool_report())
