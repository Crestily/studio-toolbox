#!/usr/bin/env python3
"""Aperture on a locally refined mesh: the margin roll at 4x, with both cells named.

Five instruments failed on a one-cell boundary at h 1.60 mm. The boundary was the cell, not the method, so the fix is
core/refine1.py on the eye box - the surface does not change, only its sampling, so every number already measured on
the base mesh stays comparable. The prediction, recorded before the run: the roll's per-edge convex dihedral must FALL
roughly fourfold, from 30-53 deg at h 1.60 to about 8-13 deg at h 0.40, because the same turn is carried by four times
as many edges. If it holds at 30-53 deg the feature is not cell-limited and the fault is the construction.
usage: python3 scripts/aperture_refined.py [--target MM] [--ears]"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H
import refine1

target = 0.0004
for i, a in enumerate(sys.argv):
    if a == '--target':
        target = float(sys.argv[i + 1]) * 1e-3
V, F = H.head(ears='--ears' in sys.argv)
xs = np.arange(0.014, 0.049, 0.003)
zs = np.arange(0.010, 0.033, 0.003)
feats = np.array([[x, -0.078, z] for x in xs for z in zs])
V2, F2, info = refine1.refine(V, F, feats, base_cell=0.0016, target_cell=target, radius=0.005)
print(refine1.report(info))

fn = np.cross(V2[F2[:, 1]] - V2[F2[:, 0]], V2[F2[:, 2]] - V2[F2[:, 0]])
ar = np.linalg.norm(fn, axis=1)
fn = fn / np.maximum(ar, 1e-30)[:, None]
cen = V2[F2].mean(1)
E = np.concatenate([F2[:, [0, 1]], F2[:, [1, 2]], F2[:, [2, 0]]])
FID = np.tile(np.arange(len(F2)), 3)
key = np.sort(E, 1)
_, inv = np.unique(key, axis=0, return_inverse=True)
order = np.argsort(inv, kind='stable')
inv_s = inv[order]
st = np.nonzero(np.r_[True, inv_s[1:] != inv_s[:-1]])[0]
cnt = np.diff(np.r_[st, len(inv_s)])
two = st[cnt == 2]
e0, e1 = order[two], order[two + 1]
f0, f1 = FID[e0], FID[e1]
A, B = E[e0][:, 0], E[e0][:, 1]
good = (ar[f0] > 1e-14) & (ar[f1] > 1e-14)
f0, f1, A, B = f0[good], f1[good], A[good], B[good]
ang = np.degrees(np.arccos(np.clip((fn[f0] * fn[f1]).sum(1), -1.0, 1.0)))
conv = (fn[f0] * (cen[f1] - cen[f0])).sum(1) < 0
mid = 0.5 * (V2[A] + V2[B])
el = np.linalg.norm(V2[A] - V2[B], axis=1)
print('cell: median edge %.3f mm in the refined region, %.3f mm over the whole mesh'
      % (1e3 * np.median(el[(mid[:, 0] > 0.014) & (mid[:, 0] < 0.048) & (mid[:, 2] > 0.010) & (mid[:, 2] < 0.032)]),
         1e3 * np.median(el)))
for s in (1, -1):
    box = ((mid[:, 0] * s > 0.010) & (mid[:, 0] * s < 0.050) &
           (mid[:, 2] > 0.010) & (mid[:, 2] < 0.030) & (mid[:, 1] < -0.060))
    sel = box & conv
    if sel.sum() == 0:
        print('  side %+d: no convex edges in the lid box' % s); continue
    a_ = ang[sel]
    print('  side %+d: %d convex edges; >5 deg %d, >10 %d, >15 %d, >20 %d, >30 %d, >40 %d; max %.1f; p99 %.1f; median %.1f'
          % (s, int(sel.sum()), int((a_ > 5).sum()), int((a_ > 10).sum()), int((a_ > 15).sum()),
             int((a_ > 20).sum()), int((a_ > 30).sum()), int((a_ > 40).sum()), a_.max(),
             np.percentile(a_, 99), np.median(a_)))
