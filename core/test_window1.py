"""Pinned: a windowed count carries its fraction, and dedupe is order-independent. The three precedents in the
module docstring are the reason this exists."""
import sys
import numpy as np
sys.path.insert(0, '.')
import window1 as W
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

# 106 creases, 20 inside the window: the blend agent's case, which should have printed "20 of 106"
rng = np.random.default_rng(3)
P = rng.random((106, 3)) * 10.0
P[:20] = rng.random((20, 3)) * 0.5
r = W.window(P, [0, 0, 0], 1.0, 'creases within 3 cells of the curve')
chk('window selects the 20', r['n'] == 20 and r['total'] == 106, r['line'])
chk('fraction printed with the count', '20 of 106' in r['line'] and '18.9%' in r['line'], r['line'])
r2 = W.window_mask(np.arange(10) < 3, 'of 10', total=10)
chk('mask window reports its population', r2['n'] == 3 and r2['total'] == 10 and '30.0%' in r2['line'], r2['line'])
chk('empty population does not divide by zero', 'nan' in W.fraction_line(0, 0))
a = [5, 3, 5, 1, 3]; b = [3, 1, 5, 3, 5]
chk('dedupe order-independent', W.sorted_unique(a) == W.sorted_unique(b) == [1, 3, 5], str(W.sorted_unique(a)))
r3 = W.range_line(25.8, 137.0, 'back panel grey span')
chk('range carries its share', abs(r3['fraction'] - 25.8/137.0) < 1e-9 and '18.8%' in r3['line'], r3['line'])
chk('zero population range does not divide by zero', 'nan' in W.range_line(1.0, 0.0)['line'])
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
