import sys, os, json; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL, core41 as C, bool1 as BOOL
import chair_moulded as CM
from core12 import mesh_extract
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
h = float(sys.argv[1]); phs = [float(x) for x in sys.argv[2].split(',')]
a, b = BL._union(seat), BL._union(leg)
base = np.minimum(a.bmin, b.bmin) - 0.03
win = lambda m: (np.abs(m[:, 0] - cx) < 0.06) & (np.abs(m[:, 1] - cy) < 0.06) & (m[:, 2] > 0.33) & (m[:, 2] < 0.45)
def run(r, ph):
    d = (lambda Q: np.minimum(a(Q), b(Q))) if r == 0 else (lambda Q: C._runion(a(Q), b(Q), r))
    lo = base + ph * h; hi = np.maximum(a.bmax, b.bmax) + 0.03
    V, F = mesh_extract(d, lo, hi, h=h)[:2]; V, F = np.asarray(V, float), np.asarray(F, int)
    V, F, _ = C.fix_pinch(V, F, field=d); V, F = BOOL.weld((V, F), 0.15 * h)
    m = BL.mesh_report(V, F); c, n = BL.crease_pop(V, F, 25, win, 'concave')
    npt = int(sys.argv[3]) if len(sys.argv) > 3 else 300; nd = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    rng = np.random.default_rng(11); lo2 = V.min(0); hi2 = V.max(0)
    Pt = lo2 + rng.random((npt, 3)) * (hi2 - lo2)
    rp = BL.ray_parity(V, F, Pt, dirs=nd)
    # a second parity population confined to the junction window, where a hole would live
    lo3 = np.array([cx - 0.06, cy - 0.06, 0.33]); hi3 = np.array([cx + 0.06, cy + 0.06, 0.45])
    Pm = lo3 + rng.random((max(npt // 2, 50), 3)) * (hi3 - lo3)
    rp2 = BL.ray_parity(V, F, Pm, dirs=nd, seed=23)
    return dict(r=r, h=h, phase=ph, origin=lo.round(5).tolist(), nv=int(len(V)), nf=int(len(F)),
                boundary=m['boundary_edges'], nm=m['nonmanifold_edges'], comps=m['components'],
                concave=c, win_edges=n, parity_all=rp, parity_win=rp2, vol=round(m['volume'], 7),
                core=os.popen('git rev-parse --short HEAD').read().strip())
RR = [float(x) for x in (sys.argv[5].split(',') if len(sys.argv) > 5 else ['0.022'])]
for ph in phs:
    for rr in RR:
        print(json.dumps(run(rr, ph)), flush=True)
