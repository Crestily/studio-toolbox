"""Slabbed mesh == whole-grid mesh: same vertex count, face count, volume. Run: python3 core/test_slab1.py"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from slab1 import mesh_extract_slabs
from core12 import mesh_extract

def field(P):
    P = np.asarray(P, float)
    a = np.linalg.norm(P - [0.1, 0, 0], axis=1) - 0.30                       # sphere
    b = np.maximum(np.abs(P[:, 1] + 0.2) - 0.05, np.abs(P[:, 0] - 0.2) - 0.15)  # a slab-ish bar
    return np.minimum(a, np.maximum(b, np.abs(P[:, 2]) - 0.08))
field.bmin = np.array([-0.3, -0.35, -0.35]); field.bmax = np.array([0.45, 0.35, 0.35])

def vol(V, F):
    return float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6)

for h in (0.02, 0.0127):   # not 0.013: that puts the bar end exactly on a grid node, where the sign of 0 vs 1e-17 differs between grids
    r = mesh_extract(field, field.bmin, field.bmax, h=h); V0, F0 = np.asarray(r[0], float), np.asarray(r[1], int)
    for s in (2, 5):
        V, F = mesh_extract_slabs(field, field.bmin, field.bmax, h=h, slabs=s)
        ok = len(V) == len(V0) and len(F) == len(F0) and abs(vol(V, F) - vol(V0, F0)) < 1e-6 * abs(vol(V0, F0))
        print('h %g slabs %d: verts %d/%d faces %d/%d volume %.6f/%.6f %s' % (h, s, len(V), len(V0), len(F), len(F0), vol(V, F), vol(V0, F0), 'OK' if ok else 'MISMATCH'))
        assert ok

# Face-SET equality on a thin warped sheet (this synthetic sheet passes at pad=3 too; the capital-leaf reproducer is scripts/slab_face_equal.py).
# Compare FACE SETS (not just counts) of whole-grid and slabbed meshes on a thin warped sheet.
def sheet(P):
    P = np.asarray(P, float)
    d = P[:, 2] - 0.03 * np.sin(8 * P[:, 0]) * np.cos(6 * P[:, 1])
    return np.maximum(np.abs(d) - 0.005, np.maximum(np.abs(P[:, 0]) - 0.27, np.abs(P[:, 1]) - 0.2))
sheet.bmin = np.array([-0.28, -0.21, -0.05]); sheet.bmax = np.array([0.28, 0.21, 0.05])
def fset(V, F):
    return {tuple(sorted(tuple(np.round(V[i] / 1e-9).astype(np.int64)) for i in q)) for q in F}
for h in (0.0045, 0.0037):
    r = mesh_extract(sheet, sheet.bmin, sheet.bmax, h=h); A = fset(np.asarray(r[0], float), np.asarray(r[1], int))
    for s in (7, 13):
        V, F = mesh_extract_slabs(sheet, sheet.bmin, sheet.bmax, h=h, slabs=s)
        B = fset(V, F)
        print('sheet h %g slabs %d: whole %d slabbed %d only-whole %d only-slab %d %s' % (h, s, len(A), len(B), len(A - B), len(B - A), 'OK' if A == B else 'MISMATCH'))
        assert A == B
