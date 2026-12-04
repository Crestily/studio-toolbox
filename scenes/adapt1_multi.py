# adapt1 on a 13-field subject: thick torso, legs, neck, head, thin ears and tail. python3 scenes/adapt1_multi.py
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import numpy as np, core41, adapt1, bool1 as B
def tube(a, b, r):
    d = np.subtract(b, a); up = (0, 0, 1) if abs(d[2]) < 0.9 * np.linalg.norm(d) else (1, 0, 0)
    return core41.sweep_field([a, b], lambda u: (np.full_like(u, r), np.full_like(u, r), np.full_like(u, 2.0)), ds=0.01, up=up)
S = [  # (a, b, r)   general members, numbers only
 ((0, 0, .6), (1.0, 0, .6), .22), ((1.0, 0, .62), (1.25, 0, 1.0), .10), ((1.25, 0, 1.0), (1.5, 0, 1.05), .13),
 ((.1, .12, .6), (.1, .12, 0), .06), ((.1, -.12, .6), (.1, -.12, 0), .06), ((.9, .12, .6), (.9, .12, 0), .06), ((.9, -.12, .6), (.9, -.12, 0), .06),
 ((1.42, .06, 1.15), (1.38, .1, 1.45), .012), ((1.42, -.06, 1.15), (1.38, -.1, 1.45), .012), ((0, 0, .7), (-.35, 0, .45), .010),
 ((1.5, 0, 1.0), (1.72, 0, .98), .05), ((.5, .0, .38), (.5, 0, .2), .035), ((.5, .0, .8), (.5, 0, .95), .03)]
fields = [tube(*s) for s in S]; K = 0.03
thin_idx = [7, 8, 9]; thin = [fields[i] for i in thin_idx]
def nearthin(V): return np.min([f(V) for f in thin], 0) < 0.02
def rep(name, V, F, t):
    c = B.check((V, F)); q = B.quality((V, F)); d = np.abs(adapt1.fused_value(fields, [K] * len(fields), V))
    print('%-24s %6d verts %6d tris | %.1fs | closed=%s manifold=%s bnd=%d nonman=%d | vol %.5f | err max %.4f mean %.5f | aspect>10: %d | verts near thin %d' % (name, len(V), len(F), t, c['closed'], c['manifold'], c['boundary_edges'], c['nonmanifold_edges'], c['volume'], d.max(), d.mean(), q['over'], nearthin(V).sum()))
for name, h in (('uniform 20mm', .02), ('uniform 6mm', .006)):
    t0 = time.time(); V, F = core41.fuse(fields, k=K, h=h); V, F = B.weld((V, F), 1e-7 * B._scale((V, F))); rep(name + ' +weld', V, F, time.time() - t0)
hs = [.02 if i not in thin_idx else .005 for i in range(len(fields))]
hs = [.02, .012, .015, .012, .012, .012, .012, .005, .005, .005, .008, .008, .008]
t0 = time.time(); V, F, info = adapt1.fuse_adaptive(fields, hs, k=K, grade=0.6); rep('adaptive raw', V, F, time.time() - t0)
t1 = time.time(); V2, F2, i2 = adapt1.reduce_slivers(V, F, fields, k=K); rep('adaptive + reduce', V2, F2, time.time() - t0); print('   kept', i2['kept'], 'extracted', info['extracted_verts'], 'ungroup rounds', info['rounds'], 'foldovers', info['foldovers'], 'reduce time %.1fs' % (time.time() - t1))
