"""Pinned: a prism whose inner wall lies ON a cylinder's wall (the spiral-stair tread against the newel). The raw boolean has a
4-face non-manifold edge along the prism's end edge where it meets the cylinder wall; union() must not return it silently:
retry (nudge) or warn. Reproduces on a cylinder and a prism only. Run: python3 core/test_bool1_tangent.py"""
import os, sys, warnings, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B

def prism(rin, rout, a0, a1, z0, z1, na=24):
    th = np.linspace(a0, a1, na + 1); V = [(r * np.cos(t), r * np.sin(t), z) for z in (z0, z1) for r in (rin, rout) for t in th]
    n = na + 1; ix = lambda zi, ri, k: (zi * 2 + ri) * n + k; F = []
    for k in range(na):
        a, b, c, d = ix(0, 0, k), ix(0, 1, k), ix(0, 1, k + 1), ix(0, 0, k + 1); F += [(a, c, b), (a, d, c)]
        a, b, c, d = ix(1, 0, k), ix(1, 1, k), ix(1, 1, k + 1), ix(1, 0, k + 1); F += [(a, b, c), (a, c, d)]
        a, b, c, d = ix(0, 1, k), ix(0, 1, k + 1), ix(1, 1, k + 1), ix(1, 1, k); F += [(a, b, c), (a, c, d)]
        a, b, c, d = ix(0, 0, k), ix(0, 0, k + 1), ix(1, 0, k + 1), ix(1, 0, k); F += [(a, c, b), (a, d, c)]
    for k in (0, na):
        a, b, c, d = ix(0, 0, k), ix(0, 1, k), ix(1, 1, k), ix(1, 0, k); F += [(a, b, c), (a, c, d)] if k == 0 else [(a, c, b), (a, d, c)]
    V = np.array(V); F = np.array(F)
    return (V, F) if B.volume((V, F)) > 0 else (V, F[:, [0, 2, 1]])

bad = []
cyl = B.cylinder((0, 0, 0), (0, 0, 3.04), 0.110, 24)
for z0 in (0.0, 0.15):
    P = prism(0.110, 0.7, 0.0, np.radians(30), z0, z0 + 0.04)
    raw = B._bool_once(cyl, P, 'union'); c = B.check(raw)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always'); r = B.union(cyl, P)
    cr = B.check(r); silent = (cr['nonmanifold_edges'] + cr['flipped_edges'] + cr['boundary_edges']) and not w
    print('z0 %.2f: raw nm %d flip %d | union nm %d flip %d, retries %s, warned %s' % (z0, c['nonmanifold_edges'], c['flipped_edges'], cr['nonmanifold_edges'], cr['flipped_edges'], B.LAST.get('retries'), bool(w)))
    if c['nonmanifold_edges'] == 0: bad.append('z0 %.2f: raw defect no longer reproduces (pin needs updating)' % z0)
    if silent: bad.append('z0 %.2f: defective union returned silently' % z0)
print('FAIL ' + '; '.join(bad) if bad else 'ALL OK'); sys.exit(1 if bad else 0)
