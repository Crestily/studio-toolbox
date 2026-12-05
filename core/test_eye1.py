"""The eye operation's gate: every part closed, every volume equal to the analytic one.

  ball        V = 4/3 pi r^3,             closed, chi +2
  cap_shell   V = 2/3 pi (1-cos th)[(r+t)^3 - r^3],  closed, chi +2
  orbit_ring  V = 2 pi^2 R r^2,           closed, chi 0 (a torus)
Run: python3 core/test_eye1.py
"""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import eye1 as E
import audit1 as A

R, T = 0.0095, 0.0017
ok = True

V, F = E.ball((0, 0, 0), R)
r = A.audit(V, F, 'ball', quiet=True)
want = 4.0 / 3.0 * math.pi * R ** 3
got = E.volume(V, F)
good = (r['boundary'] == 0 and r['nonmanifold'] == 0 and r['degenerate'] == 0 and r['components'] == 1
        and abs(got - want) / want < 0.02)
print('  ball       closed %s boundary %d non-manifold %d degenerate %d | volume %.4f mm3 vs analytic %.4f (%.2f %%)  %s'
      % ('yes' if r['closed'] else 'NO', r['boundary'], r['nonmanifold'], r['degenerate'],
         1e9 * got, 1e9 * want, 100 * abs(got - want) / want, 'PASS' if good else 'FAIL'))
ok &= good

th = 60.0
V, F = E.cap_shell((0, 0, 0), R, T, theta_max=th)
r = A.audit(V, F, 'cap_shell', quiet=True)
want = 2.0 / 3.0 * math.pi * (1 - math.cos(math.radians(th))) * ((R + T) ** 3 - R ** 3)
got = E.volume(V, F)
good = (r['boundary'] == 0 and r['nonmanifold'] == 0 and r['degenerate'] == 0 and r['components'] == 1
        and abs(got - want) / want < 0.02)
print('  cap_shell  closed %s boundary %d non-manifold %d degenerate %d | volume %.4f mm3 vs analytic %.4f (%.2f %%)  %s'
      % ('yes' if r['closed'] else 'NO', r['boundary'], r['nonmanifold'], r['degenerate'],
         1e9 * got, 1e9 * want, 100 * abs(got - want) / want, 'PASS' if good else 'FAIL'))
ok &= good

Rr, rr = 0.011, 0.0017
V, F = E.orbit_ring((0, 0, 0), Rr, rr, nu=64, nv=24)
r = A.audit(V, F, 'orbit_ring', quiet=True)
want = 2 * math.pi ** 2 * Rr * rr ** 2
got = E.volume(V, F)
good = (r['boundary'] == 0 and r['nonmanifold'] == 0 and r['degenerate'] == 0 and abs(got - want) / want < 0.03)
print('  orbit_ring closed %s boundary %d non-manifold %d degenerate %d | volume %.4f mm3 vs analytic %.4f (%.2f %%)  %s'
      % ('yes' if r['closed'] else 'NO', r['boundary'], r['nonmanifold'], r['degenerate'],
         1e9 * got, 1e9 * want, 100 * abs(got - want) / want, 'PASS' if good else 'FAIL'))
ok &= good

parts = E.eye_in_orbit((0.196, 0.024, 0.431), R)
bad = []
for (P, Q, lab) in parts:
    rp = A.audit(P, Q, lab, quiet=True)
    if not rp['closed'] or rp['degenerate'] or rp['components'] != 1:
        bad.append((lab, rp))
print('  eye_in_orbit: %d parts, %d with a fault  %s' % (len(parts), len(bad), 'PASS' if not bad else 'FAIL'))
ok &= (not bad)

print('\nALL OK' if ok else '\nFAILED')
sys.exit(0 if ok else 1)
