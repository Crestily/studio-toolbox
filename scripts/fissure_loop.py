#!/usr/bin/env python3
"""The fissure, as the margin loop the crease finally makes possible.

With the slot carved through a 4.5 mm rim the margin was a roll: no edge stood out, so no threshold could isolate a loop
and five instruments failed (margin_loop.py later showed why - 0 interior free edges, the surface is one continuous
sheet). With the slot subtracted by a PLAIN max the margin is a CREASE, a normal discontinuity, so the edges across it
carry a large dihedral while the skin around them does not. That makes the loop a threshold feature for the first time.
This takes the box-clamped field rebuild, keeps edges over a dihedral threshold that are clear of the box clip, and asks
whether they close into a loop (every vertex of degree 2) and how wide and tall that loop is. Two thresholds and two
cells, so both the threshold and the cell can be gated.

Prediction, recorded before the run: a closed loop at h 0.40 and h 0.20 at both thresholds; x extent 28-31 mm (the
carve slot is 30.6 mm wide and the crease sits on it); z extent 6-9 mm (the slot's z half-axis is 2.9 mm, so a 5.8 mm
mouth, plus cell rounding).
Falsifier: the loop does not close at some threshold or cell, or the x extent spreads by more than 1.5 mm across
thresholds, or it moves by more than 0.5 mm between cells.
usage: python3 scripts/fissure_loop.py H_MM
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import core12
import head_masses as H

lo, hi = np.array((0.008, -0.105, 0.004)), np.array((0.054, -0.040, 0.036))
h = float(sys.argv[1]) * 1e-3
orig = core12.mesh_extract
core12.mesh_extract = lambda f, bmin, bmax, **kw: orig(f, np.maximum(bmin, lo), np.minimum(bmax, hi), **kw)
V, F = H._head(h, ears=False)
core12.mesh_extract = orig
print('h %.2f mm  verts %d  faces %d' % (h * 1e3, len(V), len(F)))
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
ar = np.linalg.norm(fn, axis=1); fn = fn / np.maximum(ar, 1e-30)[:, None]
cen = V[F].mean(1)
E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); FID = np.tile(np.arange(len(F)), 3)
_, inv = np.unique(np.sort(E, 1), axis=0, return_inverse=True)
o = np.argsort(inv, kind='stable'); s = inv[o]
st = np.nonzero(np.r_[True, s[1:] != s[:-1]])[0]; c = np.diff(np.r_[st, len(s)])
t = st[c == 2]; e0, e1 = o[t], o[t + 1]; f0, f1 = FID[e0], FID[e1]; A, B = E[e0][:, 0], E[e0][:, 1]
g = (ar[f0] > 1e-14) & (ar[f1] > 1e-14)
f0, f1, A, B = f0[g], f1[g], A[g], B[g]
ang = np.degrees(np.arccos(np.clip((fn[f0] * fn[f1]).sum(1), -1, 1)))
conv = (fn[f0] * (cen[f1] - cen[f0])).sum(1) < 0
mid = 0.5 * (V[A] + V[B]); dclip = np.minimum(mid - lo, hi - mid).min(1) * 1e3
print('edges: %d paired, %d convex, %d boundary; edges clear of the clip (>3 mm): %d' % (len(A), conv.sum(), (c == 1).sum(), (dclip > 3).sum()))
for thr in (35.0, 50.0):
    m = (ang > thr) & (dclip > 3)
    if not m.any():
        print('  > %.0f deg: no edges clear of the clip' % thr); continue
    adj = {}
    for a, b in zip(A[m], B[m]):
        adj.setdefault(int(a), []).append(int(b)); adj.setdefault(int(b), []).append(int(a))
    seen, loops = set(), []
    for a in adj:
        if a in seen:
            continue
        comp, stack = {a}, [a]
        while stack:
            u = stack.pop()
            for w in adj[u]:
                if w not in comp:
                    comp.add(w); stack.append(w)
        seen |= comp; loops.append(comp)
    print('  > %.0f deg: %d edges, %d component(s), max angle %.1f deg' % (thr, m.sum(), len(loops), ang[m].max()))
    for comp in sorted(loops, key=len, reverse=True)[:2]:
        deg = [len(adj[v]) for v in comp]
        bad = sum(1 for d in deg if d != 2)
        P = V[sorted(comp)] * 1e3
        print('     loop: %d verts, closed=%s (deg!=2: %d), x %.2f..%.2f (extent %.2f mm), z %.2f..%.2f (extent %.2f mm)'
              % (len(comp), bad == 0, bad, P[:, 0].min(), P[:, 0].max(), P[:, 0].max() - P[:, 0].min(), P[:, 2].min(), P[:, 2].max(), P[:, 2].max() - P[:, 2].min()))
