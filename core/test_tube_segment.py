# Hand-worked volumes for layout1.tube_segment. python3 core/test_tube_segment.py
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import numpy as np, layout1 as L, bool1 as B
fails = []
def sq(h, z, m=8):
    t = np.linspace(0, 1, m, endpoint=False)
    P = np.vstack([np.c_[-h + 2*h*t, -h*np.ones(m)], np.c_[h*np.ones(m), -h + 2*h*t], np.c_[h - 2*h*t, h*np.ones(m)], np.c_[-h*np.ones(m), h - 2*h*t]])
    return np.c_[P, np.full(len(P), z)]
def stack(h, zs): return np.array([sq(h, z) for z in zs])
def chk(name, got, want, closed=True, tol=1e-6):
    ok = abs(got['volume'] - want) < tol and got['closed'] == closed and got['manifold'] == closed
    print('%s %-52s volume %9.4f want %9.4f closed %s manifold %s' % ('PASS' if ok else 'FAIL', name, got['volume'], want, got['closed'], got['manifold']))
    if not ok: fails.append(name)
# outer 10 x 10 (half 5), inner 8 x 8 (half 4), wall 1, height 6
c = lambda O, I, lo, hi: B.check(L.tube_segment(O, I, lo, hi))
chk('open/open, 6 m:  100*6 - 64*6 = 216', c(stack(5, [0, 3, 6]), stack(4, [0, 3, 6]), 'open', 'open'), 216.0)
chk('plug/plug, inner 1..5: 600 - 64*4 = 344', c(stack(5, [0, 3, 6]), stack(4, [1, 3, 5]), 'plug', 'plug'), 344.0)
chk('plug/open, inner 1..6: 600 - 64*5 = 280', c(stack(5, [0, 3, 6]), stack(4, [1, 3, 6]), 'plug', 'open'), 280.0)
chk('open/plug, inner 0..5: 600 - 64*5 = 280', c(stack(5, [0, 3, 6]), stack(4, [0, 3, 5]), 'open', 'plug'), 280.0)
# splitting loses nothing: plug/open (0..3) + open/open (3..6) joined = 280 as a whole
a = c(stack(5, [0, 1.5, 3]), stack(4, [1, 1.5, 3]), 'plug', 'open')['volume']; b = c(stack(5, [3, 4.5, 6]), stack(4, [3, 4.5, 6]), 'open', 'open')['volume']
ok = abs(a + b - 280.0) < 1e-6; print('%s split at z=3: %.4f + %.4f = %.4f want 280' % ('PASS' if ok else 'FAIL', a, b, a + b)); fails += [] if ok else ['split']
try: L.tube_segment(stack(5, [0, 6]), np.zeros((2, 5, 3)))
except ValueError as e: print('PASS mismatched n refused:', str(e)[:70])
else: fails.append('mismatch')
try: L.tube_segment(stack(5, [0, 6]), stack(4, [0, 6]), lo='disk')
except ValueError as e: print('PASS bad end refused:', str(e)[:60])
else: fails.append('badend')
print('FAILED: %s' % fails if fails else 'all pass'); sys.exit(1 if fails else 0)
