#!/usr/bin/env python3
"""Is the corner in the FIELD or only in the MESH at cell 1.60 mm? Rebuild the head's own field at finer h over a small box
(core12.mesh_extract clamped to the box; the field is untouched) and read the convex dihedral per box and per h.
Prediction A: lid-corner max stays 40-54 deg as h falls (corner in the field). B: it falls with h (this cell's). Forehead is the control
and must fall in both cases. The printed vertex count must change with h or the rebuild did nothing.
usage: python3 scripts/field_rebuild_dihedral.py H_MM [H_MM ...]"""
import sys, numpy as np
sys.path[:0] = ['core', 'scenes']
import core12, head_masses as H
BOX = {'eye R': ((0.008, -0.105, 0.004), (0.054, -0.060, 0.036)), 'forehead control': ((-0.020, -0.110, 0.040), (0.020, -0.050, 0.062))}
def stats(V, F, lo, hi):
    fn = np.cross(V[F[:,1]]-V[F[:,0]], V[F[:,2]]-V[F[:,0]]); ar = np.linalg.norm(fn, axis=1)
    fn /= np.maximum(ar, 1e-30)[:, None]; cen = V[F].mean(1)
    E = np.concatenate([F[:,[0,1]], F[:,[1,2]], F[:,[2,0]]]); FID = np.tile(np.arange(len(F)), 3)
    _, inv = np.unique(np.sort(E,1), axis=0, return_inverse=True)
    o = np.argsort(inv, kind='stable'); s = inv[o]
    st = np.nonzero(np.r_[True, s[1:] != s[:-1]])[0]; c = np.diff(np.r_[st, len(s)]); t = st[c == 2]
    e0, e1 = o[t], o[t+1]; f0, f1 = FID[e0], FID[e1]; A, B = E[e0][:,0], E[e0][:,1]
    g = (ar[f0] > 1e-14) & (ar[f1] > 1e-14); f0, f1, A, B = f0[g], f1[g], A[g], B[g]
    ang = np.degrees(np.arccos(np.clip((fn[f0]*fn[f1]).sum(1), -1, 1)))
    conv = (fn[f0]*(cen[f1]-cen[f0])).sum(1) < 0
    mid = 0.5*(V[A]+V[B]); lo = np.array(lo)+0.003; hi = np.array(hi)-0.003      # 3 mm in from the clip so the cut edge is not read
    m = conv & np.all((mid > lo) & (mid < hi), 1)
    el = np.linalg.norm(V[A]-V[B], axis=1)[m]; a = ang[m]
    return len(V), np.median(el)*1e3, a.max(), np.percentile(a, 99), int((a > 25).sum()), len(a)
orig = core12.mesh_extract
for hmm in [float(x) for x in sys.argv[1:]]:
    h = hmm*1e-3
    for name, (lo, hi) in BOX.items():
        def clamp(field, bmin, bmax, **kw):
            return orig(field, np.maximum(bmin, lo), np.minimum(bmax, hi), **kw)
        core12.mesh_extract = clamp
        try:
            V, F = H._head(h, ears=False)
        finally:
            core12.mesh_extract = orig
        print('h %.2f mm %-17s verts %d median edge %.3f mm; convex max %.1f p99 %.1f, >25 deg %d of %d' % ((hmm, name) + stats(V, F, lo, hi)), flush=True)
