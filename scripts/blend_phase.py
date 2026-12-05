import sys, json; sys.path.insert(0, '../core'); sys.path.insert(0, '.')
import numpy as np, blend1 as BL, blend_stair as S, core41 as C, bool1 as BOOL
from core12 import mesh_extract
h = 0.0041
a, b = BL._union(S.cyl), BL._union(S.treads)
base = np.minimum(a.bmin, b.bmin) - 0.03          # extraction box origin at phase 0
near = lambda m: (np.abs(np.hypot(m[:, 0], m[:, 1]) - S.RC) < 0.035) & (m[:, 2] > 0.05) & (m[:, 2] < S.ZT - 0.05)
def run(r, ph):
    d = (lambda Q: np.minimum(a(Q), b(Q))) if r == 0 else (lambda Q: C._runion(a(Q), b(Q), r))
    lo = base + ph * h; hi = np.maximum(a.bmax, b.bmax) + 0.03
    V, F = mesh_extract(d, lo, hi, h=h)[:2]; V, F = np.asarray(V, float), np.asarray(F, int); V, F, _ = C.fix_pinch(V, F, field=d); V, F = BOOL.weld((V, F), 0.15 * h)
    m = BL.mesh_report(V, F); c, n = BL.crease_pop(V, F, 25, near, 'concave')
    return dict(r=r, phase_cells=ph, origin=lo.round(5).tolist(), nonmanifold=m['nonmanifold_edges'], comps=m['components'], concave_over25=c, edges=n, volume=round(m['volume'], 6))
for ph in [float(x) for x in sys.argv[1:]]:
    for r in (0, 0.008, 0.02):
        print(json.dumps(run(r, ph)), flush=True)
