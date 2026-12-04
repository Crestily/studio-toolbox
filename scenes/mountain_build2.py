"""scenes/mountain_build2.py: mountain built outward from a ridge network (core/ridgenet1.py), hardness by height, light erosion last.
usage: python3 scenes/mountain_build2.py NX NY ITERS out.npz"""
import sys, os, time
import numpy as np
R = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(R, '..', 'core')); sys.path.insert(0, R)
import terrain1 as T, ridgenet1 as RN
from mountain_params import STRATA
NX, NY, ITERS, OUT = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
XR, YR = (-15000, 15000), (-14000, 14000)
X, Y, cell = T.grid(NX, NY, XR, YR)
t0 = time.time(); rng = np.random.default_rng(int(os.environ.get('RSEED', 11)))
SS = float(os.environ.get('SIDE', 0.80))
segs = []
nets = [((0, 0), 3350, 7), ((3400, -600), 2650, 4), ((-3300, 1500), 2500, 4), ((600, 3600), 2500, 3),   # the massif: one main summit, four sub-summits
        ((-8500, 11500), 2300, 4), ((4500, 12200), 2400, 4), ((11500, 9000), 2000, 3), ((-12500, 5500), 1700, 3)]   # far ranges
off = 0
for (p, z, n) in nets:
    hd = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(0, 1.0)
    sg = RN.grow(p, z, hd + rng.normal(0, 0.15, n), rng, ds=350, wander=float(os.environ.get('WAND',0.30)), long_curve=float(os.environ.get('LCURVE',0.28)), long_len=float(os.environ.get('LLEN',4000)), branch_descent=(9, 30), branch_prob=0.10, descent_jitter=float(os.environ.get('DJ',1.0)), step_prob=float(os.environ.get('STEPP',0.03)), knob_prob=float(os.environ.get('KNOBP',0.03)), max_gen=2, z_stop=float(os.environ.get('ZSTOP',750)), max_len=45)
    sg[:, 7] += off; off = sg[:, 7].max() + 1; segs.append(sg)
segs = np.concatenate(segs)
print('segments', len(segs), 'branches', len(np.unique(segs[:, 7])), '%.0fs' % (time.time() - t0), flush=True)
Xw, Yw = T.warp(X, Y, 250, 1800, seed=5)
base = 420 + 330 * T.fbm2(Xw, Yw, 5200, 5, gain=0.5, seed=33, ridged=True) + 90 * T.fbm2(X, Y, 1500, 4, seed=8)
nb = int(segs[:, 7].max()) + 1
sharp = rng.beta(0.7, 2.2, nb)                      # most ridges blunt, a few knife-edged (values 0..1)
per = dict(side_slope=SS * (0.65 + 1.0 * sharp), rounding=float(os.environ.get('ROUND', 120)) * (3.2 - 2.6 * sharp) + 0 * sharp,
           profile_pow=1.0 - 0.18 * sharp + 0.25 * (1 - sharp) * rng.random(nb))
per['rounding'] = np.maximum(per['rounding'], 3 * cell)
print('sharp>0.6: %d of %d ridges' % ((sharp > 0.6).sum(), nb), 'rounding m %.0f..%.0f' % (per['rounding'].min(), per['rounding'].max()), flush=True)
h, own = RN.rasterize(X, Y, segs, base=0, side_slope=SS, rounding=float(os.environ.get('ROUND', 120)), per_branch=per)
h = np.maximum(h, 0)
RT = float(os.environ.get('RTILT', 0))      # apron tilt: base rises toward the massif so water has somewhere to go (only the apron, the ridges dominate where they exist)
if RT:
    base = base + RT * np.clip(1 - np.hypot(X, Y) / 15000.0, 0, 1)
h = np.maximum(base, h + 0.25 * base)
h = h + 70 * T.fbm2(Xw, Yw, 700, 4, seed=21, ridged=True) * np.clip(h / 1500, 0, 1)   # small breakup, not the form
print('field', h.min(), h.max(), '%.0fs' % (time.time() - t0), flush=True)
h0 = h.copy()
def bed_hard(hh): return T.strata(X, Y, hh, **STRATA)['hard']
head = None
if os.environ.get('PHASE'):
    from scipy import ndimage
    pr = np.random.default_rng(5); lut = np.exp(pr.normal(0, float(os.environ.get('PHASE')), int(segs[:, 7].max()) + 2))
    lab = np.where(own >= 0, segs[np.maximum(own, 0), 7].astype(int), 0)
    head = ndimage.gaussian_filter(float(os.environ.get('HEAD0', 25)) * lut[lab], 3.0)   # per-ridge channel-head area
if ITERS > 0:
    h, info = T.erode(h, cell, iters=ITERS, K=float(os.environ.get('K', 3)), Kc=2.5, kd=0.6, erod=lambda hh: T.erodibility(bed_hard(hh)),
                      hard=bed_hard, talus_deg=(33, 64), incision_width=1.2, width_area=(1.2, float(os.environ.get('WBIG',4.0)), 30, 3000) if os.environ.get('WA') else None, head_area=head)
    ero, dep = info['erosion'], info['deposit']
else:
    ero = dep = np.zeros_like(h)
np.savez_compressed(OUT, h=h, h0=h0, ero=ero, dep=dep, cell=cell, XR=XR, YR=YR, segs=segs)
print('saved', OUT, '%.0fs' % (time.time() - t0))
