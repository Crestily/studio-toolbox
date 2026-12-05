#!/usr/bin/env python3
"""Where are the convex edges over 12 deg in the box-clamped field rebuild, and how far from the clip?
The reading guard in field_rebuild_dihedral.py already skips 3 mm inside the clip; this prints each edge's distance to the nearest clip plane
and to the lid margin so a clip artefact (fixed distance, fixed angle) can be told from a field feature. usage: where.py H_MM"""
import sys, numpy as np
sys.path[:0] = ['core', 'scenes']
import core12, head_masses as H
lo, hi = np.array((0.008, -0.105, 0.004)), np.array((0.054, -0.060, 0.036))
h = float(sys.argv[1])*1e-3; orig = core12.mesh_extract
core12.mesh_extract = lambda f, bmin, bmax, **kw: orig(f, np.maximum(bmin, lo), np.minimum(bmax, hi), **kw)
V, F = H._head(h, ears=False); core12.mesh_extract = orig
print('h %.2f mm verts %d (extent x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f mm)' % ((h*1e3, len(V)) + tuple(1e3*v for p in zip(V.min(0), V.max(0)) for v in p)))
fn = np.cross(V[F[:,1]]-V[F[:,0]], V[F[:,2]]-V[F[:,0]]); ar = np.linalg.norm(fn, axis=1)
fn /= np.maximum(ar, 1e-30)[:, None]; cen = V[F].mean(1)
E = np.concatenate([F[:,[0,1]], F[:,[1,2]], F[:,[2,0]]]); FID = np.tile(np.arange(len(F)), 3)
_, inv = np.unique(np.sort(E,1), axis=0, return_inverse=True)
o = np.argsort(inv, kind='stable'); s = inv[o]
st = np.nonzero(np.r_[True, s[1:] != s[:-1]])[0]; c = np.diff(np.r_[st, len(s)])
print('edges used by 1 face (open boundary): %d; by 2: %d' % ((c == 1).sum(), (c == 2).sum()))
t = st[c == 2]; e0, e1 = o[t], o[t+1]; f0, f1 = FID[e0], FID[e1]; A, B = E[e0][:,0], E[e0][:,1]
g = (ar[f0] > 1e-14) & (ar[f1] > 1e-14); f0, f1, A, B = f0[g], f1[g], A[g], B[g]
ang = np.degrees(np.arccos(np.clip((fn[f0]*fn[f1]).sum(1), -1, 1))); conv = (fn[f0]*(cen[f1]-cen[f0])).sum(1) < 0
mid = 0.5*(V[A]+V[B]); d_clip = np.minimum(mid-lo, hi-mid).min(1)*1e3
m = conv & (ang > 12)
print('convex edges over 12 deg: %d of %d convex; over 12 deg NOT in the 3 mm guard: %d' % (m.sum(), conv.sum(), (m & (d_clip > 3)).sum()))
for lab, mm in (('all', m), ('interior (>3 mm from clip)', m & (d_clip > 3))):
    if mm.any(): print('  %s: dist to clip median %.2f mm, min %.2f, max %.2f; angle max %.1f' % (lab, np.median(d_clip[mm]), d_clip[mm].min(), d_clip[mm].max(), ang[mm].max()))
mi = m & (d_clip > 3)
k = np.argsort(-ang[mi])[:8]
for p, a in zip(mid[mi][k], ang[mi][k]): print('    %.1f deg at (%.2f, %.2f, %.2f) mm' % (a, p[0]*1e3, p[1]*1e3, p[2]*1e3))
