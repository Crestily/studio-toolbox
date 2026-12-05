"""Where do the seams meet? The gap maxima all landed at s = 0.75 on the ring seams, and a ring seam is parameterized by
angle about its own centroid: -pi at s=0, -pi/2 at 0.25, 0 at 0.5, +pi/2 at 0.75, +pi at 1. So s=0.75 is the UPPER point
of the section, which is exactly where the longitudinal seam (laid at y = cen[1] on the upper half) crosses every ring
seam. Two grooves crossing means the tubes merge there, and a walk across the ring groove can leave down the longitudinal
groove and hit a lip far away. This prints the distance from each station to every OTHER seam, so the claim is measured
and not argued from the parameterization.

Usage: python3 scripts/form1_junction.py [h]
"""
import os, sys
import numpy as np
from scipy.spatial import cKDTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scripts']
import offset1 as O
import form2_envelope as ENV
from core12 import mesh_extract

H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0045
GAP = 0.036
STATIONS = 3

m, repE, Vf, clear = ENV.build()
f = m.field()
g_env = O.redistance(f, f.bmin, f.bmax, h_surface=min(H, 0.004), far=max(0.02, 3 * GAP))
bmin, bmax = np.asarray(g_env.bmin, float), np.asarray(g_env.bmax, float)
r0 = mesh_extract(g_env, bmin, bmax, h=H)
V0 = np.asarray(r0[0], float)
cen = 0.5 * (bmin + bmax)
x0, x1 = V0[:, 0].min(), V0[:, 0].max()

def ring_seam(xs):
    p = V0[np.abs(V0[:, 0] - xs) < 0.75 * H]
    if len(p) < 12:
        return None
    c = p.mean(0)
    a = np.arctan2(p[:, 2] - c[2], p[:, 1] - c[1])
    return p[np.argsort(a)]

def open_seam(ys):
    p = V0[np.abs(V0[:, 1] - ys) < 0.75 * H]
    p = p[p[:, 2] > cen[2]]
    if len(p) < 12:
        return None
    return p[np.argsort(p[:, 0])]

seams = []
for k in range(1, STATIONS + 1):
    xs = x0 + (x1 - x0) * k / (STATIONS + 1.0)
    c = ring_seam(xs)
    if c is not None:
        seams.append(('ring %.0f%%' % (100.0 * k / (STATIONS + 1)), c, True))
c = open_seam(cen[1])
if c is not None:
    seams.append(('longitudinal', c, False))
print('junction: gap %.1f mm, tube radius %.2f mm; seams %s' % (1000 * GAP, 500 * GAP, ', '.join(n for n, _, _ in seams)))
print('junction: a station whose distance to another seam is below the tube radius %.1f mm sits in a merged groove, and a'
      % (500 * GAP))
print('junction: walk from there can leave along the other groove. Printed: distance to the nearest OTHER seam, mm.')

def s_of(q, closed):
    qq = np.vstack([q, q[:1]]) if closed else q
    seg = np.linalg.norm(np.diff(qq, axis=0), axis=1)
    s_arc = np.concatenate([[0.0], np.cumsum(seg)])
    return qq, s_arc, float(s_arc[-1])

for name, p, closed in seams:
    others = [np.asarray(o) for n2, o, _ in seams if n2 != name]
    otree = cKDTree(np.vstack(others))
    q, s_arc, L = s_of(p, closed)
    # where on this seam does another seam come closest, in s?
    d, _ = otree.query(q, workers=1)
    i = int(np.argmin(d))
    j = min(int(np.searchsorted(s_arc, s_arc[i])), len(q) - 1)
    s_at = s_arc[j] / L
    print('JUNCTION %-14s closest approach to another seam %.2f mm at s=%.2f' % (name, 1000 * d[i], s_at))
    row = []
    for frac in np.linspace(0.05, 0.95, 10):
        k = min(int(np.searchsorted(s_arc, frac * L)), len(q) - 1)
        row.append('%.2f:%.1f' % (frac, 1000 * d[k]))
    print('   distance to nearest other seam by station   ' + '  '.join(row))
