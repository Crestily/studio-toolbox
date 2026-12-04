# The calla's own sheet through nest1.self_clearance. python3 -u scenes/calla_clear.py
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np, nest1, calla
sh = calla.make_sheet(nu=200, nv=160)
r = nest1.self_clearance(sh.P, sh.T, sh.U, clearance=0.008, rows=12)
print(r.message())
for t in r.table: print('u %.2f..%.2f  min face gap %s  close %d  cross %d  %s' % (t['u0'], t['u1'], ('%.4f' % t['min_gap']) if t['min_gap'] is not None else 'none', t['n_close'], t['n_cross'], 'ok' if t['ok'] else 'FAIL'))
