"""The instrument's own floor, measured on each object we quote a volume for."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL, core41 as C
import chair_moulded as CM
P = CM.P; cx, cy = -P['leg_in_x'], -P['leg_in_y']
def wrap(f, lo, hi):
    g = lambda Q: np.asarray(f(Q), float); g.bmin = np.array(lo, float); g.bmax = np.array(hi, float); return g
seat = wrap(CM.seat(), (-0.25, -0.24, 0.36), (0.25, 0.24, 0.47))
leg = wrap(CM.leg(cx, cy), (cx - 0.04, cy - 0.04, -0.04), (cx + 0.04, cy + 0.04, 0.45 - 0.044 + 0.022))
a, b = BL._union(seat), BL._union(leg)
hard = lambda Q: np.minimum(a(Q), b(Q))
hard.bmin = np.minimum(a.bmin, b.bmin) - 0.03; hard.bmax = np.maximum(a.bmax, b.bmax) + 0.03
for h in (0.0045, 0.003):
    for tag, f in (('hard union', hard), ('blend r 0.022', (lambda hh: (lambda Q: C._runion(a(Q), b(Q), 0.022)))(h))):
        if tag.startswith('blend'):
            f.bmin, f.bmax = hard.bmin - 0.022, hard.bmax + 0.022
        pb = BL.phase_bias(f, h)
        print('%-14s h %.4f  volume %.7f  phase bias %.3e m3 (%.3f%% of the volume)'
              % (tag, h, pb['phase0'], pb['bias'], 100 * pb['bias_rel']), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
