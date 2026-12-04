# A second subject, to prove the toolbox is general: a stoneware vase with one handle.
# Nothing here is a body part, nothing here is a car panel. It is built only from the tools in
# core: a section table swept along z (swept_loft), a table grown for the wall (grow_sections), a
# bump for the belly (bump_sections), a half space for the mouth (cut_plane), a blob arc for the
# handle (blob_cluster), and a fillet where the handle meets the wall (blend).
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
from core11 import *

TITLE = 'VESSEL  -  section table, wall, handle'

# (z, half_x, half_y, cx, power): a foot, a belly, a shoulder, a neck, a lip
PROFILE = [
    (0.000, 0.070, 0.070, 0.0, 2.6),
    (0.022, 0.082, 0.082, 0.0, 2.4),
    (0.070, 0.112, 0.110, 0.0, 2.2),
    (0.140, 0.130, 0.126, 0.0, 2.1),
    (0.200, 0.112, 0.108, 0.0, 2.1),
    (0.248, 0.068, 0.066, 0.0, 2.2),
    (0.286, 0.058, 0.056, 0.0, 2.2),
    (0.312, 0.066, 0.064, 0.0, 2.2),
    (0.322, 0.068, 0.066, 0.0, 2.2),
]
WALL = 0.009          # wall thickness
MOUTH_Z = 0.250       # the inside is removed above this line


def _st(tab):
    return [(i, cx, 0.0, z, hu, hv, 0, pw) for i, (z, hu, hv, cx, pw) in enumerate(tab)]


def body(P):
    st = bump_sections(_st(PROFILE), [(0.140, 0.006, 0.006, 0.060)])   # a swell in the belly
    d = swept_loft(P, stations=st, safety=0.85)
    inner = swept_loft(P, stations=grow_sections(st, -WALL), safety=0.85)
    inner = np.maximum(inner, MOUTH_Z - P[:, 2])                       # only above the mouth line
    d = blend(d, inner, 0.006, mode='subtract')
    return cut_plane(d, P, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0))          # sit flat on the ground


def handle(P):
    cx, cz, r = -0.128, 0.196, 0.082
    blobs = []
    for k in range(15):
        a = np.radians(-88 + 176 * k / 14.0)
        blobs.append(((cx - r * np.cos(a), 0.0, cz + r * np.sin(a)), (0.017, 0.015, 0.015)))
    return blob_cluster(P, blobs, k=0.012)


def vessel(P):
    return blend(body(P), handle(P), 0.012)


CLAY = plastic((0.46, 0.43, 0.40), rough=0.55)
B = lambda f, c, r: bound_field(f, c, r, margin=0.03)
objs = [Obj('vessel', B(vessel, (0.0, 0.0, 0.16), 0.26), CLAY)]
lights = Lights3([(0.55, 1.10, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1),
                  (np.radians(120), 0.25, 0.30, 0.28, 1.4, 1), (np.radians(-115), 0.55, 0.10, 0.60, 3.0, 1, 0.45),
                  (np.radians(70), 0.50, 0.10, 0.55, 2.2, 1, 0.40), (np.radians(170), 0.45, 0.12, 0.55, 2.6, 1),
                  (np.radians(-20), 0.10, 0.55, 0.10, 0.9, 1), (np.radians(-135), 0.30, 0.20, 0.60, 1.0, -1)])
BBOX = ((-0.30, -0.24, -0.02), (0.30, 0.24, 0.40))
scene = Scene(objs, lights, bbox=BBOX, floor_pool=0.22, floor_gloss=0.18)

VIEWS = {'three': dict(pos=(0.62, -0.52, 0.34), target=(0.0, 0.0, 0.16), fov=30),
         'front': dict(pos=(0.90, -0.02, 0.20), target=(0.0, 0.0, 0.16), fov=30)}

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
    print(path)
