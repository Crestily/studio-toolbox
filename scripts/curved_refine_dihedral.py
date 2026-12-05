#!/usr/bin/env python3
"""Does a CURVED refinement lower the per-edge dihedral, at a region expected to fall (smooth control) and at the eye corners?
Reads: core/multiscale1.refine(curved=True) moves new midpoints off the flat triangles using vertex normals, so it is NOT a pure
sampling test: it can round a true corner too. A fall at the smooth control proves the instrument is live; a fall at the corners
is then ambiguous (sharp corner rounded by the method vs. under-sampled corner). Only a rebuild from the field at finer h settles it.
Both cells printed on every line."""
import sys, numpy as np
sys.path[:0] = ['core', 'scenes']
import head_masses as H, multiscale1 as M
V, F = H.head(ears=False)
REG = {'eye R': (lambda P: (np.abs(P[:,0]-0.031)<0.020)&(P[:,2]>0.010)&(P[:,2]<0.032)&(P[:,1]<-0.066)),
       'forehead control': (lambda P: (np.abs(P[:,0])<0.020)&(P[:,2]>0.040)&(P[:,2]<0.060)&(P[:,1]<-0.050))}
def size(P):
    h = np.full(len(P), 1.0)
    for f in REG.values(): h[f(P)] = 0.0008
    return h
def stats(V, F):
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
    return 0.5*(V[A]+V[B]), np.linalg.norm(V[A]-V[B], axis=1), ang, conv
out = {}
for tag, (VV, FF) in (('base', (V, F)), ('curved', M.refine(V, F, size, max_tris=700000, curved=True))):
    mid, el, ang, conv = stats(VV, FF)
    for name, f in REG.items():
        m = f(mid) & conv
        out[(tag, name)] = (len(FF), np.median(el[f(mid)])*1e3, ang[m].max(), np.percentile(ang[m], 99), int((ang[m] > 25).sum()), int(m.sum()))
for k, v in out.items():
    print('%-7s %-17s faces %d median edge %.3f mm; convex max %.1f p99 %.1f, >25 deg %d of %d' % ((k[0], k[1]) + v))
