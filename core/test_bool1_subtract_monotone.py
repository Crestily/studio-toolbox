"""Pinned: subtract() refuses a result whose volume is outside [V(A) - V(B), V(A)] (OutputError, both numbers named), and returns
good results untouched. The failing hollow-shell/window-cutter operand pair from the layout agent is to be added when its npz arrives."""
import os, sys, warnings, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B
warnings.simplefilter('ignore')
bad = []
A = B.box((0, 0, 0), (2, 2, 2)); C = B.box((0.3, 0.2, 0.1), (0.8, 0.8, 3))
r = B.subtract(A, C); va, vb, vr = B.volume(A), B.volume(C), B.volume(r)
print('box minus bar: %.6f in [%.6f, %.6f]' % (vr, va - vb, va)); 
if not (va - vb - 1e-9 <= vr <= va + 1e-9): bad.append('good subtract out of range')
# A fully inside B: empty result is allowed
big = B.box((0, 0, 0), (4, 4, 4)); e = B.subtract(A, big); print('A inside B -> tris', len(e[1]))
if len(e[1]): bad.append('A inside B should be empty')
# force a refusal: monkeypatch _bool2 to return a result larger than A
orig = B._bool2; B._bool2 = lambda *a, **k: B.box((0, 0, 0), (3, 3, 3))
try:
    B.subtract(A, C); bad.append('oversized result not refused')
except B.OutputError as ex: print('refused:', str(ex)[:120])
B._bool2 = lambda *a, **k: B.box((0, 0, 0), (0.1, 0.1, 0.1))
try:
    B.subtract(A, C); bad.append('undersized result not refused')
except B.OutputError as ex: print('refused:', str(ex)[:120])
B._bool2 = orig
print('FAIL ' + '; '.join(bad) if bad else 'ALL OK'); sys.exit(1 if bad else 0)
