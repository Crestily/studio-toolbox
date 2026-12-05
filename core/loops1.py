"""Connected loops of the mesh cut at height z near one foot, and the FIELD bbox per bone there."""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import profile1 as P
net = P.build(); V, F = net.mesh(); M = net.transforms()
nm = 'foreHoofL'; b = [x for x in net.bones if x.name == nm][0]
p = (M[nm] @ np.r_[np.asarray(b.ctrl, float)[-1], 1.0])[:3]
print('config h=%.4f mesh %d v / %d f  foot %s at (%.3f, %.3f)' % (P.H, len(V), len(F), nm, p[0], p[1]))
for z in (0.010, 0.070, 0.100):
    zv = V[:, 2] - z
    s = np.sign(zv); tri = F
    cross = []  # (edge key) per triangle crossing
    par = {}
    def find(a):
        while par.setdefault(a, a) != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    pts = {}
    for t in tri[(s[tri].min(1) < 0) & (s[tri].max(1) >= 0)]:
        es = [(min(t[i], t[(i+1) % 3]), max(t[i], t[(i+1) % 3])) for i in range(3) if s[t[i]] * s[t[(i+1) % 3]] < 0 or (s[t[i]] < 0) != (s[t[(i+1) % 3]] < 0)]
        for e in es:
            a, c = V[e[0]], V[e[1]]; tt = (z - a[2]) / (c[2] - a[2]); pts[e] = a + tt * (c - a)
        for e in es[1:]:
            par[find(es[0])] = find(e)
    comps = {}
    for e, q in pts.items():
        if abs(q[0]-p[0]) < P.HALF and abs(q[1]-p[1]) < P.HALF:
            comps.setdefault(find(e), []).append(q)
    print('z=%5.1f mm: %d loop(s) in the window' % (1000*z, len(comps)))
    for k, q in sorted(comps.items(), key=lambda kv: -len(kv[1])):
        q = np.array(q); print('   %5d pts  x %.3f..%.3f (%.1f)  y %.3f..%.3f (%.1f)' % (len(q), q[:,0].min(), q[:,0].max(), 1000*np.ptp(q[:,0]), q[:,1].min(), q[:,1].max(), 1000*np.ptp(q[:,1])))
    xs = np.arange(p[0]-P.HALF, p[0]+P.HALF, 0.001); ys = np.arange(p[1]-P.HALF, p[1]+P.HALF, 0.001)
    X, Y = np.meshgrid(xs, ys, indexing='ij'); G = np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)]
    for i, bb in enumerate(net.bones):
        if bb.name.endswith('L') or bb.name in ('trunk', 'neck'):
            m = np.asarray(net.fields[i](G)).ravel() < 0
            if m.any():
                print('   field %-14s x %.1f  y %.1f mm (s=1 grid)' % (bb.name, 1000*np.ptp(G[m, 0]), 1000*np.ptp(G[m, 1])))
