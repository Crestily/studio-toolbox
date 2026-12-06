"""Quick photograph of the head macro (scenes/head_masses.py) with the painter's renderer in engine/render.py.

Not a certificate: flat-shaded triangles, painter's order, no depth buffer. It exists so a human can SEE the body.
usage: python3 scenes/face_photo.py OUTDIR [W] [CELL_MM] [VIEWS]
views: front (az 0), three (az 35), side (az 90), back (az 180); clay/skin tone, one light upper front-left.
Eyeballs: core/eye1.ball plus a flat iris and pupil disc, at head_masses.eye_center(); the head body itself has the sockets carved.
"""
import os, sys, time
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes', ROOT + '/engine']
import head_masses as HM
import render as R
import eye1
from PIL import Image

out = sys.argv[1]; W = int(sys.argv[2]) if len(sys.argv) > 2 else 800
CELL = float(sys.argv[3]) / 1000 if len(sys.argv) > 3 else 0.0016
VIEWS = sys.argv[4].split(',') if len(sys.argv) > 4 else ['front', 'three', 'side', 'back']
os.makedirs(out, exist_ok=True)
t0 = time.time()
V, F = HM.head(h=CELL)
print('build %.1f s  verts %d  faces %d  cell %.1f mm' % (time.time() - t0, len(V), len(F), CELL * 1000))

# ---- eyes: ball r 12.5 mm at the head's own eye centres, iris and pupil as discs facing -y
EYE_R = HM.EYE_R
def disc(center, rad, y, n=40):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = np.stack([center[0] + rad * np.cos(a), np.full(n, y), center[2] + rad * np.sin(a)], 1)
    Vv = np.vstack([[center[0], y, center[2]], ring])
    Fc = np.array([[0, 1 + i, 1 + (i + 1) % n] for i in range(n)], int)
    return Vv, Fc

eyes = []
for s in (1, -1):
    c = np.array(HM.eye_center(s))
    Vb, Fb = eye1.ball(c, EYE_R, nu=40, nv=24)
    eyes.append(('sclera', Vb, Fb, (0.93, 0.92, 0.90)))
    for rad, col, tag, off in ((0.0058, (0.36, 0.22, 0.12), 'iris', 0.00020), (0.0022, (0.03, 0.03, 0.035), 'pupil', 0.00035)):
        yy = c[1] - np.sqrt(EYE_R ** 2 - rad ** 2) - off
        Vd, Fd = disc(c, rad, yy)
        eyes.append((tag, Vd, Fd, col))

lo = np.array([-0.105, -0.125, -0.135]); hi = np.array([0.105, 0.115, 0.132])
SKIN = (0.80, 0.63, 0.53)
LOOK = {'skin': SKIN}
for tag, _, _, col in eyes: LOOK[tag] = col
angles = dict(front=(0, 6), three=(35, 10), side=(90, 6), back=(180, 6))
for v in VIEWS:
    az, el = angles[v]
    cam = R.camera(lo, hi, az=az, el=el, size=0.135)
    items = [dict(kind='tris', V=V, F=F, tag='skin')] + [dict(kind='tris', V=Vb, F=Fb, tag=tg) for tg, Vb, Fb, _ in eyes]
    t1 = time.time()
    img = R.render(items, cam, W=W, H=W, look=LOOK, light=(0.45, -0.7, 0.55), bg=(0.97, 0.97, 0.96))
    p = os.path.join(out, 'face_%s.png' % v); img.save(p)
    print('%s  %.1f s  -> %s' % (v, time.time() - t1, p))
print('total %.1f s' % (time.time() - t0))
