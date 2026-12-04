# Three-way clearance comparison on the flower's PRODUCTION build (its own scene, its own env flags):
#   nest1.sector_clearance (chord rule, radial gate) vs core/sector1.sector_check (the flower's cell rule) vs nest1 exact crossing test.
# Run line: NPETALS=34 WF=0.7 Q=0.9 ATTACH=nest CUPK=1 CLAW=0.5 python3 -u scenes/sector1_prod.py   (WSX_FILE=out/wsx.npy for the zero-crossing build)
import os, sys, time
os.environ['PUSH'] = '0'; os.environ.setdefault('NPETALS', '34'); os.environ.setdefault('WF', '0.7'); os.environ.setdefault('Q', '0.9')
os.environ.setdefault('ATTACH', 'nest'); os.environ.setdefault('CUPK', '1'); os.environ.setdefault('CLAW', '0.5')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np, nest1 as N, sector1 as S1, flower_legend as FL
t0 = time.time(); Vv, skins, t = FL.build(); n = len(skins); order = list(range(n - 1, -1, -1))
print('built %d petals (%.1f s); CLEAR=%.3f; hub report: %s' % (n, time.time() - t0, FL.CLEAR, FL.HUB_REPORT))
CLEAR = FL.CLEAR
# ---- per-petal radius, azimuth, half-width per u band, measured on the BUILT sheets (not the law)
nb = 8; ub = np.linspace(0.3, 1.0, nb + 1)
az = np.zeros(n); R = np.zeros((n, nb)); W = np.zeros((n, nb)); pw = []
for i, (sh, M, ti, hue) in enumerate(skins):
    P = sh.P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; U = sh.U.reshape(-1); Vv2 = sh.V.reshape(-1); pw.append(P)
    spine = P[np.abs(Vv2) < 0.35]; az[i] = np.degrees(np.arctan2(spine[:, 1].mean(), spine[:, 0].mean()))
    tang = np.array([-np.sin(np.radians(az[i])), np.cos(np.radians(az[i])), 0.0])
    for b in range(nb):
        m = (U >= ub[b]) & (U < ub[b + 1])
        if not m.any(): R[i, b] = R[i, max(b - 1, 0)]; continue
        q = P[m]; c = q[np.abs(Vv2[m]) < 0.35].mean(0) if (np.abs(Vv2[m]) < 0.35).any() else q.mean(0)
        R[i, b] = np.linalg.norm(c[:2]); W[i, b] = np.abs((q - c) @ tang).max()
# ---- 1. my chord rule
r1 = N.sector_clearance(az, R, W, clearance=CLEAR, thickness=0.004, pairs='all', radial_gate=True)
print('== nest1.sector_clearance (chord rule, radial gate)'); print(r1.message()[:500])
# ---- 2. the flower's own cell rule
res = S1.sector_check([p[::3] for p in pw], np.zeros(3), np.array([0, 0, 1.0]), CLEAR + 0.008, CLEAR + 0.008)
print('== flower sector1.sector_check'); print(res.message())
# ---- 3. exact crossing test
def make(i, p): sh = skins[i][0]; return dict(P=sh.P, T=sh.T, U=sh.U, V=sh.V)
t0 = time.time(); r3 = N.nest(n, make, [s[1] for s in skins], shape={}, pose={}, order=order, clearance=CLEAR, u_free=0.3, side=-1, solve=False, candidates=1)
print('== exact crossing test (%.1f s)' % (time.time() - t0)); print(r3.report[-1]['message'][:500])
mine = sorted(set(tuple(sorted(t_['sheets'])) for t_ in r1.table)); its = sorted(set(tuple(sorted((p['i'], p['j']))) for p in res.pairs))
ex = sorted(set((b[0], b[1]) for b in r3.report[-1]['pairs'] if b[3] > 0)); exv = sorted(set((b[0], b[1]) for b in r3.report[-1]['pairs']))
print('chord-rule pairs (%d):' % len(mine), mine[:25])
print('flower-rule pairs (%d):' % len(its), its[:25])
print('exact crossing pairs (%d):' % len(ex), ex[:25])
print('exact violating pairs (%d)' % len(exv))
print('chord x exact crossings:', sorted(set(mine) & set(ex)))
print('flower x exact crossings:', sorted(set(its) & set(ex)))
