import sys, os, json; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL, core41 as C, bool1 as BOOL
import chair_moulded as CM
from core12 import mesh_extract
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
h = float(sys.argv[1]); out = {}
fs = BL.feature_size(seat, leg, h); print('feature size', {k: (round(v, 5) if isinstance(v, float) else v) for k, v in fs.items()}, flush=True)
for r in (0.050, 0.030):
    try:
        V, F, info = BL.blend(seat, leg, r, h); print('r', r, 'OK cap', round(info['cap'], 5), info['mesh'], flush=True)
    except BL.BlendRefused as e:
        print('r', r, 'REFUSED:', e, flush=True)

a, b = BL._union(seat), BL._union(leg)
base = np.minimum(a.bmin, b.bmin) - 0.03
win = lambda m: (np.abs(m[:, 0] - cx) < 0.06) & (np.abs(m[:, 1] - cy) < 0.06) & (m[:, 2] > 0.33) & (m[:, 2] < 0.45)
def run(r, ph):
    d = (lambda Q: np.minimum(a(Q), b(Q))) if r == 0 else (lambda Q: C._runion(a(Q), b(Q), r))
    lo = base + ph * h; hi = np.maximum(a.bmax, b.bmax) + 0.03
    V, F = mesh_extract(d, lo, hi, h=h)[:2]; V, F = np.asarray(V, float), np.asarray(F, int); V, F, _ = C.fix_pinch(V, F, field=d); V, F = BOOL.weld((V, F), 0.15 * h)
    m = BL.mesh_report(V, F); c, n = BL.crease_pop(V, F, 25, win, 'concave'); ca, _ = BL.crease_pop(V, F, 25, win, 'any')
    return dict(r=r, h=h, phase=ph, origin=lo.round(5).tolist(), nm=m['nonmanifold_edges'], comps=m['components'], concave=c, any=ca, win_edges=n, vol=round(m['volume'], 7))
for ph in (0.0, 0.5):
    for r in (0, 0.022):
        print(json.dumps(run(r, ph)), flush=True)
