# adapt1 test: one thick tube + one thin tube, fused. python3 scenes/adapt1_test.py
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import numpy as np, core41, adapt1, bool1 as B
def tube(a, b, r):
    return core41.sweep_field([a, b], lambda u: (np.full_like(u, r), np.full_like(u, r), np.full_like(u, 2.0)), ds=0.01, up=(0, 0, 1))
thick = tube((0, 0, 0), (1.0, 0, 0), 0.15); thin = tube((0.55, 0, 0.1), (0.55, 0.6, 0.1), 0.010)
fields = [thick, thin]; K = 0.03; HC, HF = 0.03, 0.005
def rep(name, V, F, t):
    c = B.check((V, F)); q = B.quality((V, F)); d = np.abs(adapt1.fused_value(fields, [K, K], V))
    inthin = thin(V) < 0.02                              # vertices near the thin member
    print('%-22s %6d verts %6d tris | %.2fs | closed=%s manifold=%s bnd=%d nonman=%d | vol %.5f | surf err max %.4f mean %.5f | aspect worst %.0f over10 %d | verts near thin %d' % (name, len(V), len(F), t, c['closed'], c['manifold'], c['boundary_edges'], c['nonmanifold_edges'], c['volume'], d.max(), d.mean(), q['worst'], q['over'], inthin.sum()))
    return c
t0 = time.time(); V, F = core41.fuse(fields, k=K, h=HC); rep('uniform coarse 30mm', V, F, time.time() - t0)
t0 = time.time(); V, F = core41.fuse(fields, k=K, h=HF); cf = rep('uniform fine 5mm', V, F, time.time() - t0)
for g in (0.4, 0.8):
    t0 = time.time(); V, F, info = adapt1.fuse_adaptive(fields, [HC, HF], k=K, grade=g); rep('adaptive grade %.1f' % g, V, F, time.time() - t0)
    print('   levels', info['levels'], 'foldovers', info['foldovers'], 'ungroup rounds', info['rounds'], 'extracted', info['extracted_verts'], 'verts')
print('--- sliver reduction')
V, F, info = adapt1.fuse_adaptive(fields, [HC, HF], k=K, grade=0.6)
rep('adaptive raw', V, F, 0)
Vu, Fu = core41.fuse(fields, k=K, h=HF); Vu, Fu = B.weld((Vu, Fu), 1e-7 * B._scale((Vu, Fu))); rep('uniform fine + weld', Vu, Fu, 0); print('   uniform fine + weld aspect>10: %d of %d' % ((adapt1._aspect(Vu, Fu) > 10).sum(), len(Fu)))
t0 = time.time(); V2, F2, inf2 = adapt1.reduce_slivers(V, F, fields, k=K); rep('adaptive + reduce', V2, F2, time.time() - t0); print('  ', inf2)
for th in (3, 5, 10, 30): print('   aspect >%d: before %d after %d' % (th, (adapt1._aspect(V, F) > th).sum(), (adapt1._aspect(V2, F2) > th).sum()))
