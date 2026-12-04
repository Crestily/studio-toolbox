"""scenes/mountain_build.py: build the massif height field with core/terrain1.py and cache it.
usage: python3 scenes/mountain_build.py NX NY ITERS out.npz"""
import sys, os, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core'))
import terrain1 as T
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mountain_params import STRATA

NX, NY, ITERS, OUT = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
KK = float(os.environ.get('KK', 2.6))
RS = float(os.environ.get('RS', 0.62)); PW = float(os.environ.get('PW', 1.15))
FA = float(os.environ.get('FA', 700))
DA = float(os.environ.get('DA', 700))
XR, YR = (-15000, 15000), (-14000, 14000)
X, Y, cell = T.grid(NX, NY, XR, YR)
t0 = time.time()
Xw, Yw = T.warp(X, Y, 1300, 4500, seed=3)
BASE = 120
peaks = [(0, 0, 3300, 7200), (2300, -1300, 2450, 5200), (-2700, 900, 2350, 5400), (900, 2700, 2250, 4600),
         (-900, -2500, 1950, 4200), (4800, 1800, 1900, 4200),
         (-7500, 10500, 1500, 6200), (5200, 11500, 1850, 6800), (12500, 8500, 1500, 5200), (-12500, 4500, 1250, 5200),
         (-3000, 12500, 1700, 5000),
         (-11000, 12800, 2200, 5200), (1500, 13500, 2300, 5000), (9000, 13200, 2100, 4800), (-6500, 7200, 1250, 3600), (8200, 5200, 1150, 3400)]
fields = [T.peak(Xw, Yw, cx, cy, hh, r * RS, power=PW, aspect=1.0, profile='exp', k=KK) for cx, cy, hh, r in peaks]
fields += [T.ridge_line(Xw, Yw, (0, 0), (2300, -1300), 2300, 2200, 1700),
           T.ridge_line(Xw, Yw, (0, 0), (-2700, 900), 2300, 2100, 2200),
           T.ridge_line(Xw, Yw, (0, 0), (900, 2700), 2300, 2000, 2000),
           T.ridge_line(Xw, Yw, (-2700, 900), (-900, -2500), 2000, 1700, 1900),
           T.ridge_line(Xw, Yw, (2300, -1300), (4800, 1800), 2100, 1700, 1900),
           T.ridge_line(Xw, Yw, (900, 2700), (5200, 11500), 1700, 1500, 2200)]
mass = T.blend(fields, 500.0)
rel = np.clip(mass / 1500.0, 0, 1)
detail = T.fbm2(Xw, Yw, 3800, 6, gain=0.55, seed=9, ridged=True)
fine = T.fbm2(Xw, Yw, 1300, 5, gain=0.55, seed=15, ridged=True)
foot = T.fbm2(Xw, Yw, 5200, 5, gain=0.5, seed=33, ridged=True)
h = BASE + FA * foot + 300 * rel * (fine - 0.35) + mass * (0.80 + 0.35 * detail) + 120 * T.fbm2(X, Y, 6000, 4, seed=21) + DA * rel * (detail - 0.4)
print('initial', h.min(), h.max(), 'cell', cell, '%.1fs' % (time.time() - t0), flush=True)

def bed_hard(hh):
    S = T.strata(X, Y, hh, **STRATA)
    return S['hard']
def erod(hh):
    return T.erodibility(bed_hard(hh))

def cb(i, hh):
    print('iter', i, 'h max %.0f min %.0f  %.0fs' % (hh.max(), hh.min(), time.time() - t0), flush=True)

h2, info = T.erode(h, cell, iters=ITERS, K=float(os.environ.get('K', 0.5)), Kc=float(os.environ.get('KC',2.5)), kd=0.6, erod=erod, hard=bed_hard,
                   talus_deg=(33, 64), fill_passes=int(os.environ.get('FP', 40)), incision_width=float(os.environ.get('IW', 0)), callback=cb)
np.savez_compressed(OUT, h=h2, h0=h, ero=info['erosion'], dep=info['deposit'], cell=cell, XR=XR, YR=YR)
print('saved', OUT, 'eroded mean %.1f max %.1f deposit max %.1f' % (info['erosion'].mean(), info['erosion'].max(), info['deposit'].max()))
