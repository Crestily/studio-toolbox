# nest1 on the flower's 55 petals: pose AND shape (curl, cup, width) searched together. python3 -u scenes/nest1.py
import os, sys, time
os.environ['PUSH'] = '0'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np, nest1 as N, sheet1, flower_legend as FL
Vv, skins, t = FL.build(); n = len(skins); order = list(range(n - 1, -1, -1))
Q = FL.Q
def make(i, p):
    ti = t[i]; L = 0.50 + 0.55 * ti ** 0.8; wmax = (0.15 + 0.17 * ti ** 0.7 + 0.03 * np.sin(i)) * (1 + p.get('width', 0.0))
    zb = L * np.array([0, 0.02, 0.05, 0.08]) * (1 - 0.6 * ti); spine = [(0, 0), (0.33 * L, zb[1]), (0.66 * L, zb[2]), (L, zb[3])]
    uu = np.linspace(0, 1, 13); width = (0.10 + 0.90 * np.sin(np.pi * uu ** 0.72) ** 0.55) * wmax * (uu < 1); width[-1] = 0.0
    sh = sheet1.sheet(spine, width, nu=int(80 * Q * (0.6 + 0.6 * ti)), nv=int(40 * Q), cup=(3.2 - 1.6 * ti) * (1 + p.get('cup', 0.0)), cup_profile=lambda u: 0.3 + 0.7 * np.sin(np.pi * np.minimum(u * 1.1, 1)) ** 0.7,
                      edge=0.6 * ti, curl=(0.35 - 1.1 * ti) + p.get('curl', 0.0), curl_pow=3.0, ruffle=0.02 + 0.085 * ti, ruffle_freq=(2.5 + 2.5 * ti, 4.0), ruffle_pow=2.0,
                      twist=0.25 * np.sin(i * 1.7), thickness=lambda u, e: 0.012 * (1 - 0.65 * u), seed=int(Vv.attrs['seed'][i]))
    return dict(P=sh.P, T=sh.T, U=sh.U, V=sh.V)
M = [s[1] for s in skins]
shape = dict(curl=dict(lo=-0.8, hi=0.8, weight=1.0), cup=dict(lo=-0.6, hi=0.6, weight=1.0), width=dict(lo=-0.35, hi=0.15, weight=1.5))
pose = dict(tilt=dict(max_deg=float(os.environ.get('TILT', 10)), weight=1.0), slide=dict(max=0.05, weight=1.0))
print('hub radius from petal widths (sum/2pi): %.4f ; attach radius used by the scene: %.4f..%.4f' % (N.hub_radius([2 * (0.15 + 0.17 * t[i] ** 0.7) for i in range(n)]), 0.03, 0.08))
t0 = time.time(); r = N.nest(n, make, M, shape=shape, pose=pose, order=order, clearance=float(os.environ.get('CLEAR', 0.008)), u_free=0.3, side=-1, candidates=int(os.environ.get('CAND', 500)), verbose=True)
print('== nest (%.1f s)' % (time.time() - t0)); print(r.message())
np.save('/tmp/nest1_mats.npy', r.mats)
