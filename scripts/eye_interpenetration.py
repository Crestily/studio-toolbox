#!/usr/bin/env python3
"""Does the head surface pass inside the eyeball, and by how much, and where?

The globe is a separate object and the socket is a carve. Nothing checks whether the two interpenetrate, because the
globe is opaque and always in front of the fault. This counts the head's OWN vertices that lie inside the globe
sphere, splits them into the buried socket floor (behind the carve's rear face, where the ball pokes into the head's
solid) and the slot walls (the lid undersides, which are inside the ball wherever the slot is narrower than the ball),
and prints the deepest point with its coordinates. Box-clamped field rebuild at a stated h, one side at a time
because the box only covers one eye.
usage: python3 scripts/eye_interpenetration.py H_MM [1|-1]
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import core12
import head_masses as H

h = float(sys.argv[1]) * 1e-3
s = int(sys.argv[2]) if len(sys.argv) > 2 else 1
lo = np.array((0.008 if s > 0 else -0.054, -0.105, 0.004))
hi = np.array((0.054 if s > 0 else -0.008, -0.040, 0.036))
orig = core12.mesh_extract
core12.mesh_extract = lambda f, bmin, bmax, **kw: orig(f, np.maximum(bmin, lo), np.minimum(bmax, hi), **kw)
V, F = H._head(h, ears=False)
core12.mesh_extract = orig
R = 0.0125
c = np.array(H.eye_center(s))
r = np.linalg.norm(V - c, axis=1)
inside = r < R - 1e-9
rear = inside & (V[:, 1] > -0.0655)                      # behind the carve's rear face at y -66 mm
ax = (np.abs(V[:, 0] - c[0]) < 0.015) & (np.abs(V[:, 2] - c[2]) < 0.010)
floor = V[ax, 1].max() * 1e3 if ax.any() else float('nan')
i = int(np.argmin(r))
print('h %.2f mm  eye %+d  verts %d' % (h * 1e3, s, len(V)))
print('  inside the globe: %d verts of %d (%.1f%%); buried socket floor (y > -65.5 mm): %d; slot walls / lid undersides: %d'
      % (inside.sum(), len(V), 100.0 * inside.sum() / len(V), rear.sum(), inside.sum() - rear.sum()))
print('  deepest %.2f mm inside the globe, at (%.2f, %.2f, %.2f) mm' % ((R - r[i]) * 1e3, V[i, 0] * 1e3, V[i, 1] * 1e3, V[i, 2] * 1e3))
print('  socket floor y %.2f mm, globe rear pole y %.2f mm, clearance %.2f mm' % (floor, (c[1] + R) * 1e3, (c[1] + R) * 1e3 - floor))
