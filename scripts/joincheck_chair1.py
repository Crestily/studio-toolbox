"""Seat/back junction from the REAL exported bodies in data/desk_chair (not rebuilt): pairs seat-back, seat-spine, spine-back, both directions."""
import sys, numpy as np; sys.path[:0] = ['core']
import joincheck1 as J, joincheck_mesh1 as M
D = 'data/desk_chair/'
def ld(n): z = np.load(D + n + '.npz'); return z['V'], z['F']
pairs = [(a, b) for a, b in (('seat', 'back'), ('seat', 'spine'), ('spine', 'back'))]
for a, b in pairs + [(b, a) for a, b in pairs]:
    rows = M.mesh_join_report(*ld(a), *ld(b), levels=3)
    print('%s -> %s  VERDICT %s' % (a, b, J.classify(rows)), flush=True)
    for q in rows:
        print('   edge %.2f mm pts %6d min|d| %.3f mm flips %5d psi %s nu %s at %s' % (1000 * (q['h'] or 0), q['valid'], q['mind'], q['flips'],
              q['psi'] and round(q['psi'], 1), q['nu'] and round(q['nu'], 1), q['where']), flush=True)
        if q.get('nu_pctl'): print('      nu pctl 5/25/50/75/95 %s  frac>120 %s  frac<60 %s' % (q['nu_pctl'], q['frac_nu_gt120'], q['frac_nu_lt60']))
