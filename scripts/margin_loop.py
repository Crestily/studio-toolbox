#!/usr/bin/env python3
"""Margin loop on the box-clamped field rebuild: the aperture's free edge, found with no threshold at all.

Five loop instruments failed on a dihedral threshold, and the clip check has now closed the reason: the margin is a
ROLL at every cell measured (max convex angle 19.2 deg at h 0.2, 16.5 at h 0.1, and the survivors are behind the
globe). A roll has no corner above any threshold that also admits the lid's other convex edges, so a threshold-based
loop can never close. What needs no threshold is the free edge itself: the eye slot is a hole in the skin and the
hole's rim IS the margin. So: take boundary edges (used by exactly one face), split the box clip (midpoint on a clip
face) from the interior rim, trace the interior rim into connected loops, and print each loop's x and z extent.

Prediction, recorded before the run: exactly one closed interior loop per eye; x extent 28-32 mm (the eye-slot
carve's x half-axis is 15.3 mm, so the hole should be about 30.6 mm across); z extent about 7.2 mm (half-axis 3.6).
Falsifier: the loop does not close (a vertex of degree other than 2), or more than one interior loop appears per
eye, or the x extent moves more than 1.0 mm between h 0.40 and h 0.20 - any of those and the number is not quotable.
usage: python3 scripts/margin_loop.py H_MM
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import core12
import head_masses as H

lo, hi = np.array((0.008, -0.105, 0.004)), np.array((0.054, -0.060, 0.036))
h = float(sys.argv[1]) * 1e-3
orig = core12.mesh_extract
core12.mesh_extract = lambda f, bmin, bmax, **kw: orig(f, np.maximum(bmin, lo), np.minimum(bmax, hi), **kw)
V, F = H._head(h, ears=False)
core12.mesh_extract = orig
print('h %.2f mm  verts %d  faces %d' % (h * 1e3, len(V), len(F)))

E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
uk, cnt = np.unique(np.sort(E, 1), axis=0, return_counts=True)
b = uk[cnt == 1]
mid = 0.5 * (V[b[:, 0]] + V[b[:, 1]])
dclip = np.minimum(mid - lo, hi - mid).min(1) * 1e3
inner = b[dclip > 3.0]
print('boundary edges (one face): %d  on the clip (<3 mm): %d  interior rim: %d' % (len(b), (dclip <= 3).sum(), len(inner)))
if len(inner) == 0:
    print('no interior rim: the aperture is not a hole in this box'); raise SystemExit(0)

adj = {}
for a, c in inner:
    adj.setdefault(int(a), []).append(int(c))
    adj.setdefault(int(c), []).append(int(a))
seen, loops = set(), []
for a in adj:
    if a in seen:
        continue
    comp, stack = {a}, [a]
    while stack:
        u = stack.pop()
        for w in adj[u]:
            if w not in comp:
                comp.add(w)
                stack.append(w)
    seen |= comp
    loops.append(comp)
print('interior rim breaks into %d loop(s); a quotable loop needs every vertex of degree 2' % len(loops))
for comp in sorted(loops, key=len, reverse=True)[:4]:
    P = V[sorted(comp)]
    deg = [len(adj[v]) for v in comp]
    closed = all(d == 2 for d in deg)
    bad = sum(1 for d in deg if d != 2)
    xr = (P[:, 0].min() * 1e3, P[:, 0].max() * 1e3)
    zr = (P[:, 2].min() * 1e3, P[:, 2].max() * 1e3)
    print('  loop: %d verts, closed=%s (deg!=2: %d), x %.2f..%.2f (extent %.2f mm), z %.2f..%.2f (extent %.2f mm), centroid (%.1f, %.1f, %.1f) mm'
          % (len(comp), closed, bad, xr[0], xr[1], xr[1] - xr[0], zr[0], zr[1], zr[1] - zr[0],
             P[:, 0].mean() * 1e3, P[:, 1].mean() * 1e3, P[:, 2].mean() * 1e3))
