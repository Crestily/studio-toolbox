#!/usr/bin/env python3
"""Which two surfaces meet at the ear fold-back, and are they near-tangent there?

The symmetric body folds 6 edges over at (-0.073, 0.018, -0.004) mm (|signed dihedral| 178 deg, chain 10.9 mm). Two
candidate causes and they lead to different fixes: two component surfaces meeting at NEAR-TANGENCY (a degenerate
boolean configuration - fix by offsetting a carve, changing a rim, or blending), or a boolean WINDING fault (fix
somewhere else entirely). This separates them by evaluating the component fields the scene actually passes in - captured
from mass1.fillet_fuse, never copied - at the chain's vertices: for each point it prints the two fields with the
smallest |value| (the two surfaces passing through it), their distance, and the ANGLE BETWEEN THEIR GRADIENTS, which is
the tangency measure. Two surfaces that are parallel within a few degrees at a fold are near-tangent.

Pre-registered prediction: if it is near-tangency between the rear concha ellipsoid and the ear mass, the surfaces are
parallel within a few degrees along the WHOLE chain and the closest gap is under one cell (1.6 mm). Falsifier: several
cells of gap or gradients at a large angle means it is not tangency and the fold is a winding problem.
usage: python3 scripts/concha_tangency.py
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import core12, mass1
import head_masses as H

CAP = {}
_orig = mass1.fillet_fuse


def _cap(fields, radii, h=0.0025, carve=None, post=None, **kw):
    CAP['fields'], CAP['radii'] = list(fields), list(radii)
    CAP['carve'], CAP['post'] = list(carve or []), list(post or [])
    return _orig(fields, radii, h=h, carve=carve, post=post, **kw)


mass1.fillet_fuse = _cap
V, F = H._head(0.0016, True)
mass1.fillet_fuse = _orig
print('head %d verts %d faces; %d add fields, %d carves, %d posts' % (len(V), len(F), len(CAP['fields']), len(CAP['carve']), len(CAP['post'])))

fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
ar = np.linalg.norm(fn, axis=1); fn = fn / np.maximum(ar, 1e-30)[:, None]
E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); FID = np.tile(np.arange(len(F)), 3)
_, inv = np.unique(np.sort(E, 1), axis=0, return_inverse=True)
o = np.argsort(inv, kind='stable'); s = inv[o]
st = np.nonzero(np.r_[True, s[1:] != s[:-1]])[0]; c = np.diff(np.r_[st, len(s)])
t = st[c == 2]; e0, e1 = o[t], o[t + 1]; f0, f1 = FID[e0], FID[e1]; A, B = E[e0][:, 0], E[e0][:, 1]
ang = np.degrees(np.arccos(np.clip((fn[f0] * fn[f1]).sum(1), -1, 1)))
mid = 0.5 * (V[A] + V[B])
ear = (mid[:, 0] < -0.050) & (mid[:, 1] > 0.0) & (np.abs(mid[:, 2] + 0.004) < 0.030)
sel = (ang > 150) & ear
print('fold-back edges (|dihedral| > 150 deg) in the left ear box: %d of %d' % (sel.sum(), (ang > 150).sum()))
if not sel.any():
    print('none: nothing to explain on this body'); raise SystemExit(0)
verts = np.unique(np.concatenate([A[sel], B[sel]]))
P = V[verts]

fs = [(i, f, 'add') for i, f in enumerate(CAP['fields'])] + [(i, f, 'carve') for i, (f, k) in enumerate(CAP['carve'])] + \
     [(i, f, 'post') for i, (f, r) in enumerate(CAP['post'])]


def centre(f):
    return 0.5 * (f.bmin + f.bmax) * 1e3


def grad(f, p, eps=5e-5):
    g = np.zeros(3)
    for i in range(3):
        d = np.zeros(3); d[i] = eps
        g[i] = (f(p[None, :] + d[None, :])[0] - f(p[None, :] - d[None, :])[0]) / (2 * eps)
    return g


print('per fold-back vertex: the two nearest component surfaces, their distance, and the angle between their normals')
for p in P[:8]:
    vals = []
    for i, f, kind in fs:
        v = abs(float(f(p[None, :])[0]))
        vals.append((v, i, f, kind))
    vals.sort()
    (v1, i1, f1_, k1), (v2, i2, f2_, k2) = vals[0], vals[1]
    g1, g2 = grad(f1_, p), grad(f2_, p)
    cosang = abs(float(np.dot(g1, g2) / (np.linalg.norm(g1) * np.linalg.norm(g2) + 1e-30)))
    print('  at (%.2f, %.2f, %.2f) mm: %s %d (centre %.1f, %.1f, %.1f) |f| %.3f mm; %s %d (centre %.1f, %.1f, %.1f) |f| %.3f mm; gradient angle %.1f deg'
          % (p[0] * 1e3, p[1] * 1e3, p[2] * 1e3, k1, i1, *centre(f1_), v1 * 1e3, k2, i2, *centre(f2_), v2 * 1e3, np.degrees(np.arccos(np.clip(cosang, -1, 1)))))
