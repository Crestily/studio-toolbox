"""slab1: the same surface-nets mesh as core12.mesh_extract, built in slabs along one axis so peak memory is divided by the slab count.

WHY: mesh_extract holds the whole fine grid at once. On the capital at h 3.5 mm that is about 2 GB, over the box limit (measured peak RSS
1008 MB at h 5 mm, 382 MB at 8 mm). The surface mesh itself is a function of the grid only: a vertex is a function of its cell's eight corner
values, a quad is a function of its crossed grid edge and the four cells round it. So cutting the grid into slabs that share the SAME node
positions gives, face for face, the mesh the whole grid gives. No symmetry is assumed and no seam is created.

RULE: a face belongs to the slab that owns the largest x-cell index among its vertices. Each slab is meshed with `pad` ghost cells either side so
every face it owns is complete. Vertices are merged across slabs by position (rounded to 1e-7 of h, the same float arithmetic gives the same
position). The result is checked against the whole-grid mesh in test_slab1.py (same vertex count, same face count, same volume).
"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from core12 import mesh_extract


def mesh_extract_slabs(field, bmin, bmax, h=0.005, coarse=4, slabs=4, axis=0, pad=None):
    # pad defaults to 2 * coarse ghost cells. pad=3 with coarse=4 DROPPED 2 faces at one slab seam on a thin swept sheet (capital leaf, h 4.5 mm, slabs 13: 25,202 faces against 25,204 whole-grid; pad 6 and 9 give 25,204). Cause: the coarse-grid culling decides which fine cells are sampled, so a face next to the seam depends on the coarse block beyond it. scripts/slab_face_equal.py reproduces it with pad=3.
    if pad is None:
        pad = 2 * coarse
    bmin = np.asarray(bmin, float); bmax = np.asarray(bmax, float)
    if slabs <= 1:
        r = mesh_extract(field, bmin, bmax, h=h, coarse=coarse)
        return np.asarray(r[0], float), np.asarray(r[1], int)
    N = int(np.ceil((bmax[axis] - bmin[axis]) / h)) + 1            # nodes along the axis
    edges = np.linspace(0, N - 1, slabs + 1).round().astype(int)    # owned cell index ranges [e_k, e_k+1)
    allV, allF, key2id = [], [], {}
    scale = 1.0 / (1e-7 * h)
    for k in range(slabs):
        i0, i1 = int(edges[k]), int(edges[k + 1])
        lo = max(0, (i0 - pad) // coarse * coarse); hi = min(N - 1, i1 + pad)   # lo on a coarse multiple so the coarse grid is the whole-grid one
        sb, sx = bmin.copy(), bmax.copy()
        sb[axis] = bmin[axis] + lo * h; sx[axis] = bmin[axis] + hi * h
        r = mesh_extract(field, sb, sx, h=h, coarse=coarse)
        V = np.asarray(r[0], np.float64); F = np.asarray(r[1], np.int64)
        if len(F) == 0:
            continue
        cx = np.floor((V[:, axis] - bmin[axis]) / h + 1e-9).astype(np.int64)    # cell index of each vertex along the axis
        owner = cx[F].max(1)
        last = (k == slabs - 1)
        keep = (owner >= i0) & ((owner < i1) | last)
        F = F[keep]
        used = np.unique(F)
        remap = -np.ones(len(V), np.int64)
        keys = np.round(V[used] * scale).astype(np.int64)
        gid = np.empty(len(used), np.int64)
        for j, kk in enumerate(map(tuple, keys)):
            g = key2id.get(kk)
            if g is None:
                g = len(allV); key2id[kk] = g; allV.append(V[used[j]])
            gid[j] = g
        remap[used] = gid
        allF.append(remap[F])
        del V, F, r
    return np.asarray(allV, float), np.concatenate(allF) if allF else np.zeros((0, 3), np.int64)
