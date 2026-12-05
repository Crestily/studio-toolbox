#!/usr/bin/env python3
"""The fissure as the MOUTH of the carve: where the slot's own surface crosses the skin.

The threshold loop failed for a stated reason: the margin's dihedral varies continuously round it, sharp at the canthi
(158 deg at h 0.40) and shallow elsewhere, so no single threshold closes a loop - the same shape of failure as the rim,
one construction later. But the margin has an exact definition that needs no threshold on the mesh: with the slot cut by
a plain max, the crease is where the head's field and the slot's field are equal, and on the UN-CARVED surface that is
simply where the slot's surface crosses the skin. So: rebuild the head with the sharp carves dropped (k > 0 kept, so the
nose, mouth and ear carves are untouched), then keep the vertices lying on the slot's own ellipsoid. That band IS the
lid margin, and its x and z extent is the fissure's mouth. Tolerance in mm is the one free number, printed at two
values; both cells printed.

Prediction, recorded before the run: x extent 29.5-30.6 mm (the slot's own width is 30.6 mm and the mouth is where it
crosses the skin, so slightly less), z extent 5.5-7.5 mm (the slot's z half-axis is 2.9 mm, a 5.8 mm mouth).
Falsifier: a spread above 1.5 mm across the two tolerances, or more than 0.5 mm of movement between h 0.40 and h 0.20.
usage: python3 scripts/fissure_mouth.py H_MM
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import core12, mass1
import head_masses as H

h = float(sys.argv[1]) * 1e-3
s = 1
lo = np.array((0.008, -0.105, 0.004)); hi = np.array((0.054, -0.040, 0.036))
orig_fuse = mass1.fillet_fuse
SHARP = {}                                             # the slot's own field, CAPTURED from the scene, never copied: a copy of a
                                                       # parameter in the instrument is how the first run of this script printed the
                                                       # same number twice after the scene changed (the unchanged-count law)


def fuse_no_sharp(fields, radii, h=0.0025, carve=None, **kw):
    SHARP['f'] = [f for (f, k) in (carve or []) if k <= 0]
    return orig_fuse(fields, radii, h=h, carve=[(f, k) for (f, k) in (carve or []) if k > 0], **kw)


orig_ext = core12.mesh_extract
mass1.fillet_fuse = fuse_no_sharp
core12.mesh_extract = lambda f, bmin, bmax, **kw: orig_ext(f, np.maximum(bmin, lo), np.minimum(bmax, hi), **kw)
V, F = H._head(h, ears=False)
core12.mesh_extract = orig_ext
mass1.fillet_fuse = orig_fuse
slot = SHARP['f'][0] if s > 0 else SHARP['f'][1]   # sym() builds s=+1 first
f = slot(V)
print('h %.2f mm  un-carved eye box: verts %d  faces %d' % (h * 1e3, len(V), len(F)))
for tol in (0.05e-3, 0.15e-3):
    m = np.abs(f) < tol
    if m.sum() < 8:
        print('  |slot field| < %.2f mm: only %d verts, no mouth' % (tol * 1e3, m.sum())); continue
    P = V[m] * 1e3
    print('  |slot field| < %.2f mm: %d verts, x %.2f..%.2f (extent %.2f mm), z %.2f..%.2f (extent %.2f mm), y %.2f..%.2f'
          % (tol * 1e3, m.sum(), P[:, 0].min(), P[:, 0].max(), P[:, 0].max() - P[:, 0].min(), P[:, 2].min(), P[:, 2].max(), P[:, 2].max() - P[:, 2].min(), P[:, 1].min(), P[:, 1].max()))
