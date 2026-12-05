import sys, json; sys.path.insert(0, '../core'); sys.path.insert(0, '.')
import numpy as np, blend1 as BL, blend_stair as S, core41 as C, bool1 as BOOL
from core12 import mesh_extract
h = 0.0041
a, b = BL._union(S.cyl), BL._union(S.treads)
base = np.minimum(a.bmin, b.bmin) - 0.03
near = lambda m: (np.abs(np.hypot(m[:, 0], m[:, 1]) - S.RC) < 0.035) & (m[:, 2] > 0.05) & (m[:, 2] < S.ZT - 0.05)
def ss(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def run(r, ph, sfrac):
    s = sfrac * r
    d0 = lambda Q: C._runion(a(Q), b(Q), r)
    E = s * np.array([[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]], float)
    def d(Q):
        v = d0(Q)
        if sfrac == 0: return v
        # gate: only where both solids are within 2r of the point, i.e. at the junction (and its corners)
        g = ss((2 * r - np.maximum(np.abs(a(Q)), np.abs(b(Q)))) / r)
        live = g > 0
        out = v.copy()
        if live.any():
            Ql = Q[live]; m = (v[live] + sum(d0(Ql + e) for e in E)) / 7.0
            out[live] = v[live] * (1 - g[live]) + m * g[live]
        return out
    lo = base + ph * h; hi = np.maximum(a.bmax, b.bmax) + 0.03
    V, F = mesh_extract(d, lo, hi, h=h)[:2]; V, F = np.asarray(V, float), np.asarray(F, int); V, F, _ = C.fix_pinch(V, F, field=d); V, F = BOOL.weld((V, F), 0.15 * h)
    m = BL.mesh_report(V, F); c, n = BL.crease_pop(V, F, 25, near, 'concave'); cx, _ = BL.crease_pop(V, F, 25, near, 'convex')
    ct, nt = BL.crease_pop(V, F, 25, S.tread_interior, 'any')
    return dict(r=r, smooth_frac=sfrac, phase_cells=ph, nonmanifold=m['nonmanifold_edges'], concave_over25=c, convex_over25_band=cx, tread_interior_over25=ct, volume=round(m['volume'], 6), comps=m['components'])
if __name__ == '__main__':
    r = 0.02
    for sf in [float(x) for x in sys.argv[2:]]:
        print(json.dumps(run(r, float(sys.argv[1]), sf)), flush=True)
