# Sector (lateral/azimuth) clearance on the flower's 34-petal case, cross-checked against nest's exact crossing test.
# python3 -u scenes/sector1_flower.py   (env: NPETALS default 34)
import os, sys, time
os.environ['PUSH'] = '0'; os.environ.setdefault('NPETALS', '34')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np, nest1 as N, sheet1, flower_legend as FL
Vv, skins, t = FL.build(); n = len(skins); order = list(range(n - 1, -1, -1))
GOLD = np.pi * (3 - 5 ** 0.5)
az = np.degrees((np.arange(n) * GOLD) % (2 * np.pi))
th = np.radians(5 + 72 * t ** 1.2); HUB = FL.HUB
# per-petal radius and half-width per band (u = 0.3..1.0, hub exempt below 0.3): radius from the axis = attach radius + u L sin(theta); width from the scene's own profile
uu = np.linspace(0.3, 1.0, 8)
def width_at(i, u):
    ti = t[i]; a = 0.62 + 0.2 * ti; b = 0.45 + 0.35 * (1 - ti)
    return (0.10 + 0.90 * np.sin(np.pi * u ** a) ** b) * (0.50 + 0.55 * ti ** 0.8) * (0.27 + 0.06 * ti) * (u < 1)
R = np.stack([HUB * (0.03 + 0.05 * t[i]) + uu * (0.50 + 0.55 * t[i] ** 0.8) * np.sin(th[i]) for i in range(n)])
W = np.stack([[width_at(i, u) for u in uu] for i in range(n)])
r = N.sector_clearance(az, R, W, clearance=0.008, thickness=0.004, pairs='sequence')
print('== sector check (u bands 0.3..1.0)'); print(r.message()[:1600])
# exact crossing check on the same build, measure only
def make(i, p): sh = skins[i][0]; return dict(P=sh.P, T=sh.T, U=sh.U, V=sh.V)
t0 = time.time(); r2 = N.nest(n, make, [s[1] for s in skins], shape={}, pose={}, order=order, clearance=0.008, u_free=0.3, side=-1, solve=False, candidates=1)
print('== exact crossing check, measure only (%.1f s)' % (time.time() - t0)); print(r2.report[-1]['message'][:900])
sec = sorted(set(x for t_ in r.table for x in t_['sheets'])); ex = sorted(set(b[0] for b in r2.report[-1]['pairs'] if b[3] > 0) | set(b[1] for b in r2.report[-1]['pairs'] if b[3] > 0))
print('sector-failing sheets:', sec); print('exact-crossing sheets:', ex); print('in both:', sorted(set(sec) & set(ex)))
