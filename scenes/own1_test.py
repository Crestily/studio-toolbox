# own1 test: ownership channel on a 2-field and a 13-field fuse. python3 scenes/own1_test.py
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import numpy as np, core41, own1
def tube(a, b, r):
    return core41.sweep_field([a, b], lambda u: (np.full_like(u, r), np.full_like(u, r), np.full_like(u, 2.0)), ds=0.02, up=(0, 0, 1) if abs(b[2]-a[2]) < 0.9 * np.linalg.norm(np.subtract(b, a)) else (1, 0, 0))
def run(name, fields, k, h):
    t0 = time.time(); V, F = core41.fuse(fields, k=k, h=h); t_plain = time.time() - t0
    t0 = time.time(); V2, F2, own, bl, W = core41.fuse(fields, k=k, h=h, return_owner=True, full_weights=True); t_own = time.time() - t0
    t0 = time.time(); W1 = own1.ownership(fields, [k] * len(fields), V); t_ch = time.time() - t0
    same = np.allclose(V, V2) and (F == F2).all()
    pure = bl > 0.98; mid = (bl < 0.7)
    D = np.stack([f(V) for f in fields], 1); am = D.argmin(1)
    agree = float((own[pure] == am[pure]).mean()) if pure.any() else float('nan')
    print('%s: %d fields, %d verts, %d tris | plain %.2fs, with owner %.2fs, channel only %.3fs (%.1f us/vertex/field)' % (name, len(fields), len(V), len(F), t_plain, t_own, t_ch, 1e6 * t_ch / len(V) / len(fields)))
    print('   mesh identical to plain: %s; weights sum to 1: %.1e; pure verts (blend>0.98) %.1f%%, agree with nearest field %.1f%%; fillet verts (blend<0.7) %.1f%%' % (same, np.abs(W.sum(1) - 1).max(), 100 * pure.mean(), 100 * agree, 100 * mid.mean()))
    print('   extra memory: owner int32 %d B + blend f32 %d B = %d B (%.1f B/vertex, 0 extra triangles); full W adds %d B' % (own.nbytes, bl.nbytes, own.nbytes + bl.nbytes, (own.nbytes + bl.nbytes) / len(V), W.nbytes))
    print('   vertices per field:', np.bincount(own, minlength=len(fields)).tolist())
    return V, F, own, bl, W
f2 = [tube((0, 0, 0), (1, 0, 0), 0.12), tube((0.6, 0, 0), (0.6, 0, 0.9), 0.09)]
run('two', f2, 0.05, 0.015)
th = np.linspace(0, 2 * np.pi, 13, endpoint=False)
f13 = [tube((0, 0, 0), (np.cos(t), np.sin(t), 0.15 * (i % 3)), 0.07 + 0.01 * (i % 4)) for i, t in enumerate(th)]
run('thirteen', f13, 0.04, 0.02)
