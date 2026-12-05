"""The spread across the four hooves' MESH cuts at each height: the extraction's own error bar.

The four hoof bones are one primitive at four positions, so their FIELD sections are identical
(measured, core/profile1.py). Any difference between their EXTRACTED sections is therefore the
grid phase and nothing else. LAW: when the same shape is built more than once, the spread across
the copies is the instrument's error, and every other number is read against it.
"""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import profile1 as P

net = P.build(); V, F = net.mesh(); M = net.transforms()
feet = [b.name for b in net.bones if 'Hoof' in b.name]
print('config: h=%.4f, mesh %d v / %d f, window +/-%d mm, MESH = triangle-plane cut (EXTRACTED)' % (P.H, len(V), len(F), 1000*P.HALF))
rows = {}
for nm in feet:
    b = [x for x in net.bones if x.name == nm][0]
    p = (M[nm] @ np.r_[np.asarray(b.ctrl, float)[-1], 1.0])[:3]
    print('phase %-11s x %.3f y %.3f z %.3f cells (frac of pos/h, assumes grid anchored at world origin)' % (nm, (p[0]/P.H)%1, (p[1]/P.H)%1, (p[2]/P.H)%1))
    rows[nm] = [P.mesh_cut(V, F, z, p[0], p[1], P.HALF) for z in P.HEIGHTS]
print('z mm | ' + ' | '.join('%-11s' % n[:-0 or None] for n in feet) + ' | SPREAD fa  ac (max-min over 4)')
for k, z in enumerate(P.HEIGHTS):
    fa = [rows[n][k][0] for n in feet]; ac = [rows[n][k][1] for n in feet]
    print('%5.1f | ' % (1000*z) + ' | '.join('%5.1f %5.1f' % (a, c) for a, c in zip(fa, ac)) + ' | %5.1f %5.1f' % (max(fa)-min(fa), max(ac)-min(ac)))
print('feet order:', ', '.join(feet))
