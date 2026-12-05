"""The stair's own phase bias, so p01's volume line can come back or stay withdrawn on evidence."""
import sys, os; sys.path.insert(0, '../core'); sys.path.insert(0, '.'); sys.path.append('../scenes')
import numpy as np, blend1 as BL, core41 as C
import blend_stair as S
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0047
a, b = BL._union(S.cyl), BL._union(S.treads)
hard = lambda Q: np.minimum(a(Q), b(Q))
hard.bmin = np.minimum(a.bmin, b.bmin); hard.bmax = np.maximum(a.bmax, b.bmax)
pb = BL.phase_bias(hard, h, bmin=hard.bmin - h, bmax=hard.bmax + h)
print('stair hard union h %.4f volume %.7f phase bias %.3e m3 (%.4f%%); p01 quoted added 3.06e-4 -> signal/floor %.1f'
      % (h, pb['phase0'], pb['bias'], 100 * pb['bias_rel'], 3.06e-4 / max(pb['bias'], 1e-30)), flush=True)
print('core', os.popen('git rev-parse --short HEAD').read().strip(), flush=True)
