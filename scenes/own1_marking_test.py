# per-marking blend width + a marking that straddles two parts; carve and roll smoke tests. python3 scenes/own1_marking_test.py
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import numpy as np, core41, own1
sec = lambda r: (lambda u: (np.full_like(u, r), np.full_like(u, r), np.full_like(u, 2.0)))
A = core41.sweep_field([(0, 0, 0), (0.6, 0, 0)], sec(0.08), ds=0.005, up=(0, 0, 1))      # body along +x
B = core41.sweep_field([(0.6, 0, 0), (1.0, 0, 0.25)], sec(0.05), ds=0.005, up=(0, 0, 1))  # neck continuing, narrower
fields = [A, B]; K = 0.03
V, F = core41.fuse(fields, k=K, h=0.006)
band = lambda lo, hi: (lambda u, th: ((u >= lo) & (u <= hi)).astype(float))
# one stripe across the A/B seam: A piece covers u in [0.80, 1.0] (its last fifth), B piece covers u in [0.0, 0.25]
stripe_sharp = own1.Marking({0: band(0.8, 1.0), 1: band(0.0, 0.25)}, (255, 0, 0), k=0.005, name='narrow')
stripe_wide = own1.Marking({0: band(0.8, 1.0), 1: band(0.0, 0.25)}, (255, 0, 0), k=0.08, name='wide')
onlyA = own1.Marking({0: band(0.8, 1.0)}, (255, 0, 0), k=K, name='A only (the donkey failure)')
base = [(200, 200, 200), (90, 90, 90)]
Wg = own1.ownership(fields, [K, K], V); seam = (Wg[:, 0] > 0.05) & (Wg[:, 0] < 0.95)
uA = np.full(len(V), np.nan); mA = Wg[:, 0] > .3; uA[mA] = A.coords(V[mA])[0]
uB = np.full(len(V), np.nan); mB = Wg[:, 1] > .3; uB[mB] = B.coords(V[mB])[0]
asked = ((uA >= 0.8) & (Wg[:, 0] > .3)) | ((uB <= 0.25) & (Wg[:, 1] > .3))
print('mesh %d verts; seam (geometric fillet) verts %d; vertices asked by the stripe in at least one part: %d' % (len(V), seam.sum(), asked.sum()))
for m in (onlyA, stripe_sharp, stripe_wide):
    C, al = own1.paint_markings(fields, V, base, [m], 0.005, return_alpha=True); a = al[0]
    inseam = a[seam]
    print('%-30s alpha: asked verts >=0.95: %.1f%% | seam verts >=0.95: %.1f%%, in 0.05-0.95: %.1f%%, <0.05: %.1f%% | painted verts %d' % (m.name, 100 * (a[asked] >= .95).mean(), 100 * (inseam >= .95).mean(), 100 * ((inseam > .05) & (inseam < .95)).mean(), 100 * (inseam < .05).mean(), (a > .5).sum()))
# base colour edge stays sharp (k_colour 0.005) regardless of the marking width
Cw = own1.paint_markings(fields, V, base, [stripe_wide], 0.005); Cn = own1.paint_markings(fields, V, base, [], 0.005)
nonred = (Cw[:, 0] - Cw[:, 1]) < 40
print('base colour mixed verts (k_colour 0.005) with and without the wide marking: %d / %d (marking width does not change the base edge)' % (((Cw[nonred, 0] > 100) & (Cw[nonred, 0] < 190)).sum(), ((Cn[:, 0] > 100) & (Cn[:, 0] < 190)).sum()))
# carve + roll smoke
ball = core41.sweep_field([(0.3, 0.07, 0.0), (0.3, 0.10, 0.0)], sec(0.03), ds=0.004, up=(0, 0, 1), cap='round')
V0, F0 = core41.fuse(fields, k=K, h=0.006); V1, F1 = core41.fuse(fields, k=K, h=0.006, carve=[(ball, 0.008)])
import bool1 as Bl
c0 = Bl.check((V0, F0)); c1 = Bl.check((V1, F1)); print('carve: volume %.5f -> %.5f (removed %.5f, ball ~%.5f), closed %s manifold %s' % (c0['volume'], c1['volume'], c0['volume'] - c1['volume'], 0.5 * 4 / 3 * np.pi * 0.03 ** 3 + 0.0, c1['closed'], c1['manifold']))
bl = lambda r: core41.sweep_field([(0, 0, 0), (0.6, 0, 0)], lambda u: (np.full_like(u, 0.1), np.full_like(u, 0.02), np.full_like(u, 2.0)), ds=0.005, up=(0, 0, 1), roll=r)
f0, f1 = bl(None), bl(lambda u: np.pi / 2 * u)
Q = np.array([[0.05, 0, 0.095], [0.55, 0, 0.095], [0.55, 0.095, 0.0]])
print('roll: blade 0.2 wide x 0.04 thick; probe (0.05,0,.095) [start, top edge] %.3f vs %.3f; (0.55,0,.095) [end] flat %.3f rolled %.3f; (0.55,.095,0) rolled %.3f -> the wide axis turned by ~90 degrees at the end' % (f0(Q)[0], f1(Q)[0], f0(Q)[1], f1(Q)[1], f1(Q)[2]))
# carve rim: sharp (k=0.0005) vs rounded (k=0.01): largest dihedral angle across mesh edges within 12 mm of the carve rim
import sample1 as S
for ck in (0.0005, 0.01):
    Vc, Fc = core41.fuse(fields, k=K, h=0.003, carve=[(ball, ck)])
    p, fn, ar = S._tri_geom(Vc, Fc); kap = S.triangle_curvature(Vc, Fc)
    cen = p.mean(1); near = np.abs(ball(cen)) < 0.012
    print('carve k=%.4f: max edge turn near rim %.1f deg per %.1f mm (curvature %.0f rad/m max)' % (ck, np.degrees(np.arccos(np.clip(np.cos(kap[near] * 0.003).min(), -1, 1))), 3.0, kap[near].max()))
