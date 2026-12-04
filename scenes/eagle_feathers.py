"""The feather question as a picture: ten fibre strands against ten thin sweeps, same row, same scale, same light.
Not feathers. The comparison that shows what each engine can and cannot make.
  python3 scripts/render2.py scenes/eagle_feathers.py /tmp/feath 1000 620 --clay --flat-bg --no-bloom --ss 2
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), ROOT, HERE]
import fiber1 as FB        # noqa: E402
import hybrid1 as HB       # noqa: E402
from core12 import mesh_normals   # noqa: E402

N = 10
LEN = 0.30
WIDE = 0.050
THICK = 0.0012
Y_A = -0.10          # row A, fibre strands
Y_B = 0.10           # row B, thin sweeps


def row_roots(y):
    xs = np.linspace(-0.22, 0.22, N)
    P = np.stack([xs, np.full(N, y), np.zeros(N)], 1)
    Nn = np.tile(np.array([0.0, 0.0, 1.0]), (N, 1))
    return P, Nn


# --- row A: ten strands from the fibre engine, width = a feather's width
P, Nn = row_roots(Y_A)
curves = FB.grow(P, Nn, FB.comb_dir((1.0, 0.0, 0.25)), LEN, steps=24, jitter=0.0, wave=0.0, seed=1)
A = FB.emit(curves, WIDE, taper=0.55, sides=1)
print('fibre: %d strands -> %d points, spacing %.4f' % (N, len(A['verts']), float(A['spacing'][0])))


# --- row B: ten thin sweeps, the same row and the same width, as a thin sheet
def vane_section(u):
    u = np.asarray(u, float)
    return (THICK * 0.5 * (1 - 0.7 * u), WIDE * 0.5 * (0.5 + 0.5 * np.sin(np.pi * np.clip(0.1 + 0.85 * u, 0, 1)) ** 0.4), 2.0)


Vb, Fb = [], []
for x in np.linspace(-0.22, 0.22, N):
    ctrl = [(x, Y_B, 0.0), (x + 0.03, Y_B, 0.06), (x + 0.06, Y_B, 0.10)]
    v, f = HB.sweep_part(ctrl, vane_section, up=(0, 1, 0), ds=0.006, n=24, max_stations=24)
    Fb.append(f + (len(Vb) if Vb else 0))
    Vb.append(v)
Vb = np.vstack(Vb)
Fb = np.vstack(Fb)
print('sweeps: %d verts %d faces' % (len(Vb), len(Fb)))

PARTS = [
    dict(verts=A['verts'], normals=A['normals'], colors=(0.72, 0.60, 0.45), spacing=A['spacing'], rough=0.7),
    dict(verts=Vb, normals=mesh_normals(Vb, Fb), colors=(0.45, 0.52, 0.62),
         spacing=0.0018, rough=0.6),
]
CAM = dict(pos=(0.42, -0.62, 0.40), target=(0.02, 0.0, 0.05), fov=34)
LIGHTS = None
ENV = {}
EXPOSURE = 1.0
