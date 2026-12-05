# THE POSITION QUESTION, as pure layout arithmetic: the ring places 116 of the 132 openings the module rule designs. Does the column phase
# decide how many are placed, and is 132 reachable at any phase? No boolean, no mesh, so it is not blocked by the boolean's state.
# python3 -u scripts/probe_ring_position.py
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core')]
import numpy as np
import layout1 as L
src = open('scenes/tower_openings.py').read()
g = {'__file__': os.path.join(ROOT, 'scenes', 'tower_openings.py'), '__name__': 'hp'}
exec(compile(src[:src.index('def build(')], 'hp', 'exec'), g)
ND = g['ND']; OPEN = g['OPEN']; SPACING = g['SPACING']; ROWS = g['ROWS']; U0 = g['U0']; DRUM_H = g['DRUM_H']
tot_best = 0; tot_n = 0
print('drum   n  module   phase sweep over one module: best placed, the phase that achieves it, and what is lost at the best phase')
for k in range(ND):
    P = float(np.linalg.norm(np.diff(np.r_[g['drum_plan'](k), g['drum_plan'](k)[:1]], axis=0), axis=1).sum())
    rm = L.ring_module(P, OPEN[0], SPACING[1] - OPEN[0], SPACING[1])
    rz = [k * DRUM_H + U0 * SPACING[0] + i * SPACING[0] for i in range(ROWS)]
    best = (-1, None); counts = []
    for p in np.linspace(0.0, 1.0, 181, endpoint=False):
        mn, inn = g['ring_placements'](k, rm, rz, 0.0, p * rm['module'])
        mf, inf = g['ring_placements'](k, rm, rz, 180.0, p * rm['module'])
        c = inn['cut'] + inf['cut']; counts.append(c)
        if c > best[0]: best = (c, p)
    print('  %d   %2d  %.4f   best %2d of %2d at phase %.3f of the module; worst over the sweep %2d; %d distinct totals'
          % (k, rm['n'], rm['module'], best[0], rm['n'], best[1], min(counts), len(set(counts))))
    tot_best += best[0]; tot_n += rm['n']
print('  best across the four drums: %d placed of %d designed (the sheet places 116 of 132 at phase 0.00)' % (tot_best, tot_n))
