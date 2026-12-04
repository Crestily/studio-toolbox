"""Junction crease angles of the head masses: hard union vs smooth min vs fillet union, no carves, same mesher.
Junction-masked signed dihedral (skin1.edge_dihedral): an edge counts for junction A/B when both mass fields are within TOL of the surface there.
Reports per junction: edges, p95 and max |angle|, max crease (concave, +), max ridge (convex, -)."""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import skin1, mass1
from core12 import mesh_extract
import head_masses as HM
TOL = 0.0025
cap = {}
def fake(fields, radii, **kw): cap['f'] = list(fields); cap['r'] = list(radii); return np.zeros((3, 3)), np.zeros((1, 3), int)
mass1.fillet_fuse = fake; HM._head(0.01, ears=True)
fl, rd = cap['f'], cap['r']
TOLJ = {'cranium/temples': 0.030, 'cheekbone/face': 0.020, 'chin/jaw': 0.020, 'nose/maxilla': 0.014, 'lids/brow': 0.007, 'ear/skull': 0.006}  # = fillet radius: the blend zone
G = {'cranium/temples': ([0], [1, 5, 6, 7]), 'cheekbone/face': ([6, 7], [1]), 'chin/jaw': ([2], [3, 4]), 'nose/maxilla': ([8, 9, 10, 11, 12], [1]),
     'lids/brow': ([16, 17, 18, 19], [5]), 'ear/skull': (list(range(21, len(fl))), [0])}
def fieldmin(Q, ids, fs=None): return np.min([fl[i](Q) for i in ids], 0)
H=float(os.environ.get('JH','0.003'))
def build(kind):
    def d(Q):
        out = fl[0](Q)
        for f, r in zip(fl[1:], rd[1:]):
            b = f(Q)
            out = np.minimum(out, b) if kind == 'min' else skin1.smooth_min(out, b, r) if kind == 'smin' else skin1.fillet_union(out, b, r)
        return out
    bmin = np.min([f.bmin for f in fl], 0) - 0.03; bmax = np.max([f.bmax for f in fl], 0) + 0.03
    r = mesh_extract(d, bmin, bmax, h=H, coarse=4); return np.asarray(r[0], float), np.asarray(r[1], int)
res = {}
for kind in ('min', 'smin', 'fillet'):
    V, F = build(kind); ang, sg, mid = skin1.edge_dihedral(V, F, 1e-10)
    row = {}
    for name, (A, B) in G.items():
        m = (np.abs(fieldmin(mid, A)) < TOLJ[name] + 0.001) & (np.abs(fieldmin(mid, B)) < TOLJ[name] + 0.001)
        s = sg[m]
        row[name] = (int(m.sum()), float(np.percentile(np.abs(s), 95)) if len(s) else 0, float(s.max()) if len(s) else 0, float(s.min()) if len(s) else 0)
    res[kind] = row
print('h=%.4f mask = fillet radius + 1 mm per junction; degrees: p95 abs, max crease, max ridge' % (H,))
for name in G:
    print('%-16s' % name + ' | '.join('%s: p95 %5.1f crease %5.1f ridge %6.1f n=%d' % (k, res[k][name][1], res[k][name][2], res[k][name][3], res[k][name][0]) for k in res))
