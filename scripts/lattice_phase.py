"""Seven-lattice-phase invariance measurement for core12.mesh_extract (hard union of S.cyl and S.treads).
Prints non-manifold / boundary / degenerate-face counts per lattice phase, raw extractor output and after fix_pinch+weld.
LIMIT: counts topology of one operand pair at one cell; phases are shifts of the lattice along all three axes in cells."""
import sys, json; sys.path.insert(0, '../core'); sys.path.insert(0, '.')
import numpy as np, blend1 as BL, blend_stair as S, core41 as C, bool1 as BOOL, prov1
from core12 import mesh_extract
h = 0.0041
PHASES = [0.0, 0.15, 0.3, 0.45, 0.6, 0.75, 0.9]
a, b = BL._union(S.cyl), BL._union(S.treads)
d = lambda Q: np.minimum(a(Q), b(Q))
def cnt(V, F):
    m = BL.mesh_report(V, F)
    A = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    return (m['nonmanifold_edges'], m['boundary_edges'], int((A < 1e-4 * h * h).sum()))
def run(ph, origin_mode='world'):
    hi = np.maximum(a.bmax, b.bmax) + 0.03
    base = np.minimum(a.bmin, b.bmin) - 0.03
    if origin_mode == 'world':      # lattice anchored at the world origin: node = k*h + ph*h
        lo = (np.floor(base / h) + ph) * h
    else:
        lo = base + ph * h
    V, F = mesh_extract(d, lo, hi, h=h)[:2]; V, F = np.asarray(V, float), np.asarray(F, int)
    raw = cnt(V, F)
    V2, F2, _ = C.fix_pinch(V, F, field=d); V2, F2 = BOOL.weld((V2, F2), 0.15 * h)
    return raw, cnt(np.asarray(V2, float), np.asarray(F2, int)), lo
if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'world'
    snap = prov1.snapshot()
    print('mode', mode, 'cell', h, '(nonmanifold, boundary, degenerate)')
    for ph in PHASES:
        raw, fx, lo = run(ph, mode)
        print('phase %.2f raw %s  fixed %s  %s' % (ph, raw, fx, prov1.stamp(snap, ph=prov1.phase(lo, h))), flush=True)
