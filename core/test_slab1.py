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
