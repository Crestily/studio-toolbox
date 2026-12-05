"""How much of a whole-mesh volume difference is extractor bias? Same field, two grid phases, no blend at all."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.insert(0, '..')
import numpy as np, blend1 as BL
from core12 import mesh_extract
import bool1 as BOOL
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0047
def box(lo, hi):
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    def f(P):
        q = np.stack([lo[i] - P[:, i] for i in range(3)] + [P[:, i] - hi[i] for i in range(3)], 1)
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)
    f.bmin = lo; f.bmax = hi; return f
A = box((-0.3, -0.06, -0.3), (0.3, 0.06, 0.0)); B = box((-0.2, -0.03, -0.25), (0.0, 0.03, 0.3))
d = lambda Q: np.minimum(A(Q), B(Q))
lo0 = np.minimum(A.bmin, B.bmin) - h; hi0 = np.maximum(A.bmax, B.bmax) + h
out = []
for ph in (0.0, 0.5):
    lo = lo0 + ph * h
    V, F = mesh_extract(d, lo, hi0, h=h)[:2]; V, F = np.asarray(V, float), np.asarray(F, int)
    V, F = BOOL.weld((V, F), 0.15 * h)
    m = BL.mesh_report(V, F); out.append(m['volume'])
    print('phase %.1f  nv %d  volume %.9f' % (ph, len(V), m['volume']), flush=True)
print('bias between phases %.3e m3  (a 90 deg fillet of r 0.02 over 0.06 m is 5.15e-6 m3)'
      % (abs(out[0] - out[1])), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
