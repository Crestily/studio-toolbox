# Controls for nest1's measuring tools, against hand-computable values. python3 core/test_nest1.py
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, nest1 as N

def spiral(pitch, nu=30, nv=200, turns=2.0, r0=0.05):
    v = np.linspace(0, turns * 2 * np.pi, nv); r = r0 + pitch * v / (2 * np.pi); u = np.linspace(0, 0.5, nu)
    return np.stack([np.repeat((r * np.cos(v))[None], nu, 0), np.repeat((r * np.sin(v))[None], nu, 0), np.repeat(u[:, None], nv, 1)], -1)

# 1. self_clearance: face gap between spiral turns = pitch - thickness, per row
Th = 0.01
r = N.self_clearance(spiral(0.03), np.full((30, 200), Th), clearance=0.005, rows=3)
got = [t['min_gap'] for t in r.table]; assert r.ok and all(abs(g - 0.02) < 0.002 for g in got), got
print('self_clearance, pitch 0.03, thickness 0.01: face gap %.4f (hand value 0.0200) OK' % got[0])
# 2. same spiral with the layers inside each other's thickness: negative gap, no surface crossing (mid-surfaces still apart)
r = N.self_clearance(spiral(0.005), np.full((30, 200), Th), clearance=0.005, rows=3)
assert not r.ok and all(abs(t['min_gap'] + 0.005) < 0.002 for t in r.table) and all(t['n_cross'] == 0 for t in r.table), r.table
print('self_clearance, pitch 0.005: face gap %.4f (hand value -0.0050), crossings 0 OK' % r.table[0]['min_gap'])
# 3. stack_capacity: 55 layers on the flower tilt law - the 9 innermost pairs can never clear
n = 55; k = np.arange(n); t = 1 - k / (n - 1); th = 5 + 72 * t ** 1.2; L = 0.5 + 0.55 * t ** 0.8
r = N.stack_capacity(th, L, lambda u: 0.012 * (1 - 0.65 * u), 0.008, 0.3)
assert len(r.report[0]['never']) == 9, r.message()
print('stack_capacity, flower law: %d of 54 adjacent pairs never clear by tilt (expected 9) OK' % len(r.report[0]['never']))
# 4. stack_offsets: a layer already clearing by tilt at u_free needs zero offset
th2 = 5 + 140 * t; r = N.stack_offsets(th2, L, lambda u: 0.012 * (1 - 0.65 * u), 0.008, 0.5)
assert r.per_layer.min() == 0.0 and r.per_layer.max() < 0.01
print('stack_offsets, wide tilt law: offsets %.4f..%.4f OK' % (r.per_layer.min(), r.per_layer.max()))
print('all nest1 controls pass')
