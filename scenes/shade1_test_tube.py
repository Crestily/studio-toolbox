"""Minimal twig case: a thin tube (r=0.01, L=0.8) with ring vertices only at its two ends.
TEST_VARIANT=raw  -> mesh vertices only (few points per true surface area: the twig failure)
TEST_VARIANT=blue -> sample1.sample_mesh_blue at density matched to disc radius, no renderer change"""
import os, numpy as np
from sample1 import sample_mesh_blue
from variant1 import resolve
# THE VARIANT IS RESOLVED IN ONE PLACE (core/variant1.py): one explicit name, and a STUDIO_-prefixed twin is refused or
# named as ignored rather than silently rendering the default.
V_ = resolve('TEST_VARIANT', 'raw', allowed=('raw', 'blue'))
R, L, NR = 0.01, 0.8, 8
ang = np.arange(NR) / NR * 2 * np.pi
ca, sa = np.cos(ang), np.sin(ang)
V = np.concatenate([np.column_stack([np.full(NR, 0.0), ca * R, sa * R]),
                    np.column_stack([np.full(NR, L), ca * R, sa * R])])
Nr = np.concatenate([np.column_stack([np.zeros(NR), ca, sa])] * 2)
F = []
for i in range(NR):
    j = (i + 1) % NR
    F.append([i, j, NR + j]); F.append([i, NR + j, NR + i])
F = np.array(F)
CAM = dict(pos=(0.4, 0.55, 1.85), target=(0.4, 0.0, 0.0), fov=40)
ENV = dict(sky=(0.65, 0.68, 0.75), ground=(0.55, 0.52, 0.48))
if V_ == 'blue':
    dens = 1.15 / (2.0 / 700.0) ** 2          # screen-per-world ~700px/m, target ~2px spacing, +15% slope deficit
    out = sample_mesh_blue(V, F, dens)
    sp = float((dens * float(out['achieved'])) ** -0.5)
    PARTS = [dict(verts=out['P'], normals=out['N'], colors=(0.45, 0.30, 0.18), rough=0.7, spacing=sp)]
else:
    PARTS = [dict(verts=V, normals=Nr, colors=(0.45, 0.30, 0.18), rough=0.7, spacing=0.004, faces=F)]
