"""Negative controls for core/joincheck1.py: SEPARATED, TANGENT GRAZE, KNIFE, from one primitive pair (two spheres, r=50 mm,
centres D apart). Analytic psi: cos psi = |1 - D^2/(2 r^2)|. Grids 4/2/1 mm, band x +-20 mm, z +-60 mm."""
import sys; sys.path[:0] = ['core']
import joincheck1 as J
r = 0.05
EXPECT = {'SEPARATED': 'SEPARATED', 'GRAZE   overlap 0.2': 'UNRESOLVED', 'GRAZE   overlap 1 ': 'CROSSING', 'MID': 'CROSSING', 'KNIFE': 'CROSSING'}
BAD = 0
cases = [('SEPARATED   gap 20 mm', 0.12), ('GRAZE   overlap 0.2 mm', 0.0998), ('GRAZE   overlap 1 mm', 0.099),
         ('MID    psi~43 (jaw)', None), ('KNIFE  psi=90', 2 ** 0.5 * r)]
import math
D43 = r * math.sqrt(2 * (1 - 0.7295))  # |1-D^2/2r^2| = cos 43.2
cases[3] = ('MID    psi~43 (jaw)', D43)
for name, D in cases:
    fa, fb = J.spheres(r, D)
    rows = J.join_report(fa, fb, (-0.02, 0.02, -0.06, 0.06), [0.004, 0.002, 0.001], 0.1)
    ok, ratio = J.classify(rows)
    ex = J.psi_exact(r, D) if D < 2 * r else None
    want = [v for k, v in EXPECT.items() if name.startswith(k)][0]
    BAD += (ok != want)
    print('%-24s D=%.4f exact psi %s | verdict=%s expected=%s %s psi spread=%s' % (name, D, '%.1f' % ex if ex is not None else '-', ok, want, 'OK' if ok == want else 'WRONG', ratio and round(ratio, 2)))
    for q in rows:
        print('    h %.0f mm valid %5d min|d| %s mm flips %4d psi %s nu %s' % (1000 * q['h'], q['valid'], q['mind'] is not None and round(q['mind'], 4), q['flips'], q['psi'] is not None and round(q['psi'], 1), q['nu'] is not None and round(q['nu'], 1)))

# SWEEP: smallest psi RESOLVED (flips>0 on the 2 finest grids, ratio in band) as a function of r (the crossing circle radius rho = r sin(nu/2)... scales with r)
import numpy as np
print('\nSWEEP resolved? (grids 4/2/1 mm)  rows r, cols exact psi')
for rr in (0.025, 0.05, 0.10):
    line = []
    for psi in (5, 10, 15, 20, 30, 45, 90):
        D = rr * math.sqrt(2 * (1 - math.cos(math.radians(psi))))   # nu = psi branch (shallow overlap)
        D = rr * math.sqrt(2 * (1 + math.cos(math.radians(psi))))   # nu = 180 - psi branch (crevice side, toward external touching)
        fa, fb = J.spheres(rr, D)
        rows = J.join_report(fa, fb, (-0.02, 0.02, -0.12, 0.12), [0.004, 0.002, 0.001], 0.2)
        ok, ratio = J.classify(rows)
        line.append('%2d:%s' % (psi, {'CROSSING': 'C', 'UNRESOLVED': 'u', 'SEPARATED': 's'}[ok]))
    print('r %3.0f mm  ' % (1000 * rr) + '  '.join(line), flush=True)

print('\nCONTROL VERDICTS WRONG: %d (must be 0). Only CROSSING passes; SEPARATED and UNRESOLVED are the asserted failures.' % BAD)
sys.exit(1 if BAD else 0)
