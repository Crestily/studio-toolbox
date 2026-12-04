"""load_twr1: the tower from exports/twr1_mesh.npz (buildings agent) as merged per-group meshes.

  groups, stone0 = load_twr1()        # path defaults to the repo's exports/twr1_mesh.npz
  groups: {'stone': (V,F), 'frame': (V,F), 'slab': (V,F)} - per-group merged arrays from the file.
  stone0: the tower body (V,F), a closed solid.

CLOSEDNESS (measured on this file): frame, slab, and every per-piece array are closed solids EXCEPT
stone1, the roof: a flat fan-disc at z 120.30 with 400 open boundary edges, NOT a solid. The merged
'stone' group inherits that openness. Booleans, offsets and volume maths must use stone0 (closed) and
treat stone1 as a surface, or cap the disc first. Per-piece arrays stone0..3, frame0..30, slab0..2
remain available in the npz if a piece-level read is needed.
"""
import os
import numpy as np


def load_twr1(path=None):
    path = path or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'exports', 'twr1_mesh.npz')
    z = np.load(path)
    groups = {g: (z[g + '_V'].astype(float), z[g + '_F'].astype(np.int64)) for g in ('stone', 'frame', 'slab')}
    stone0 = (z['stone0_V'].astype(float), z['stone0_F'].astype(np.int64))
    return groups, stone0
