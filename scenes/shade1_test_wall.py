"""Minimal punched-wall case: 2.4x2.75 wall with a 1.2x1.8 opening, viewed at an angle.
Mesh = 16 corner vertices (4 strips around the hole) - few points per true surface area.
TEST_VARIANT=raw  -> mesh vertices only (the buildings-agent failure)
TEST_VARIANT=blue -> sample1.sample_mesh_blue at density matched to disc radius, no renderer change"""
import os, numpy as np
from sample1 import sample_mesh_blue
from variant1 import resolve
# THE VARIANT IS RESOLVED IN ONE PLACE (core/variant1.py): one explicit name, and a STUDIO_-prefixed twin is refused or
# named as ignored rather than silently rendering the default.
V_ = resolve('TEST_VARIANT', 'raw', allowed=('raw', 'blue'))
W, H, x0, x1, y0, y1 = 2.4, 2.75, 0.6, 1.8, 0.55, 2.35
quads = [[(0, 0), (x0, 0), (x0, H), (0, H)],                    # left strip
         [(x1, 0), (W, 0), (W, H), (x1, H)],                   # right strip
         [(x0, 0), (x1, 0), (x1, y0), (x0, y0)],               # bottom strip
         [(x0, y1), (x1, y1), (x1, H), (x0, H)]]               # top strip
V = np.array([[x, y, 0.0] for q in quads for x, y in q])
F = []
for k in range(4):
    b = 4 * k
    F.append([b, b + 1, b + 2]); F.append([b, b + 2, b + 3])
F = np.array(F)
Nr = np.tile([0.0, 0.0, 1.0], (len(V), 1))
CAM = dict(pos=(3.4, 1.6, 4.2), target=(1.2, 1.375, 0.0), fov=40)
ENV = dict(sky=(0.65, 0.68, 0.75), ground=(0.55, 0.52, 0.48))
if V_ == 'blue':
    dens = 1.15 / (2.0 / 249.0) ** 2          # screen-per-world ~249px/m at this camera
    out = sample_mesh_blue(V, F, dens)
    sp = float((dens * float(out['achieved'])) ** -0.5)
    PARTS = [dict(verts=out['P'], normals=out['N'], colors=(0.72, 0.70, 0.66), rough=0.85, spacing=sp)]
else:
    PARTS = [dict(verts=V, normals=Nr, colors=(0.72, 0.70, 0.66), rough=0.85, spacing=0.3, faces=F)]
