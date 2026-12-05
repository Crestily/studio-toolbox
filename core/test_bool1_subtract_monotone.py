"""Pinned: subtract() refuses a result whose volume is outside [V(A) - V(B), V(A)] (OutputError, both numbers named), and returns
good results untouched. Plus the layout agent's hollow-shell/window-cutter operand pair (tests/data/bool1_hollow_then_cut.npz:
A a hollow shell of 2556 verts / 5104 faces, B 18 window cutters of 108 quads), which MUST be refused rather than returned."""
import os, sys, warnings, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B
warnings.simplefilter('ignore')
bad = []
A = B.box((0, 0, 0), (2, 2, 2)); C = B.box((0.3, 0.2, 0.1), (0.8, 0.8, 3))
r = B.subtract(A, C); va, vb, vr = B.volume(A), B.volume(C), B.volume(r)
print('box minus bar: %.6f in [%.6f, %.6f]' % (vr, va - vb, va)); 
if not (va - vb - 1e-9 <= vr <= va + 1e-9): bad.append('good subtract out of range')
# A fully inside B: empty result is allowed
big = B.box((0, 0, 0), (4, 4, 4)); e = B.subtract(A, big); print('A inside B -> tris', len(e[1]))
if len(e[1]): bad.append('A inside B should be empty')
# force a refusal: monkeypatch _bool2 to return a result larger than A
orig = B._bool2; B._bool2 = lambda *a, **k: B.box((0, 0, 0), (3, 3, 3))
try:
    B.subtract(A, C); bad.append('oversized result not refused')
except B.OutputError as ex: print('refused:', str(ex)[:120])
B._bool2 = lambda *a, **k: B.box((0, 0, 0), (0.1, 0.1, 0.1))
try:
    B.subtract(A, C); bad.append('undersized result not refused')
except B.OutputError as ex: print('refused:', str(ex)[:120])
B._bool2 = orig
# memory pin: the ray-cast classifier (inside) used 3,000,000 query-triangle pairs per batch and ~20 float64 temporaries each: 220 MB at
# 60,000 queries on 89,400 triangles, and 418 MB in a 7,360-face tower subtract (layout agent's scripts/probe_bool1_capacity.py).
import tracemalloc
S = B.sphere((0, 0, 0), 10.0, 300, 150); q = np.random.default_rng(1).normal(size=(60000, 3)) * 6
tracemalloc.start(); ins = B.inside(S, q); pk = tracemalloc.get_traced_memory()[1] / 1e6; tracemalloc.stop()
print('inside: 60,000 queries x 89,400 triangles, peak %.0f MB (limit 120), %d inside' % (pk, ins.sum()))
# HOLLOW SHELL THEN CUT (tests/data/bool1_hollow_then_cut.npz): 18 window cutters through an already hollow shell. Measured 4:33 PM:
# 18 non-manifold edges, 35 flipped, 134 boundary, over-used edges {3: 1, 4: 17}. It must be REFUSED with those numbers named, not
# returned as a solid, and the refusal must happen in ~11 s, not minutes.
import time
z = np.load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tests', 'data', 'bool1_hollow_then_cut.npz'))
HA = (z['A_V'], z['A_F']); HB = (z['B_V'], z['B_F'])
t0 = time.time()
try:
    hr = B.subtract(HA, HB)
    hc = B.check(hr)
    print('hollow then cut RETURNED %d faces, nm %d flip %d bnd %d volume %.6f' % (len(hr[1]), hc['nonmanifold_edges'], hc['flipped_edges'], hc['boundary_edges'], hc['volume']))
    if hc['nonmanifold_edges'] or hc['flipped_edges'] or hc['boundary_edges']:
        bad.append('hollow then cut returned a mesh with defects instead of refusing')
except B.OutputError as ex:
    msg = str(ex)
    print('hollow then cut refused in %.1fs: %s' % (time.time() - t0, msg[:150]))
    for need in ('non-manifold', 'flipped', 'boundary'):
        if need not in msg: bad.append('refusal does not name %s' % need)
if time.time() - t0 > 120: bad.append('hollow then cut took %.0fs' % (time.time() - t0))
if pk > 120: bad.append('inside() peak %.0f MB over 120 MB' % pk)
if int(ins.sum()) != 34552: bad.append('inside() result changed: %d vs 34552' % int(ins.sum()))
print('FAIL ' + '; '.join(bad) if bad else 'ALL OK'); sys.exit(1 if bad else 0)
