"""Pin: the anisotropic engine's wavelength ratio tracks the specification, measured on the mesh as a MEAN over seeds,
and stacked isotropic octaves do not. Also pins the instrument (axial off-bin sinusoids, oblique plane waves, the
2 samples-per-wavelength refusal). Why a mean: one 160 mm patch scatters ~15 per cent whatever the estimator.
Tolerances are stated where they are used. Control: stacked isotropic must read ~1 (an instrument that cannot read 1 proves nothing)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, aniso1, aniso_measure as M

def chk(name, ok, detail=''):
    print(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    assert ok, name

L, DX, AMP, S = 160.0, 0.5, 0.6, 8
n = int(round(L / DX)) + 1
g = np.linspace(-L / 2, L / 2, n); X, Y = np.meshgrid(g, g, indexing='ij')

# 1 instrument, axial off-bin sinusoids: within 0.5 per cent on the ratio
for lu, lv in [(10, 5), (7.3, 5.1), (4, 12)]:
    r = M.ratio_moments(np.sin(2 * np.pi * X / lu + .3) + np.sin(2 * np.pi * Y / lv + 1), DX)
    chk('axial %g/%g' % (lu, lv), abs(r / (lu / lv) - 1) < 0.005, 'ratio %.4f spec %.4f' % (r, lu / lv))

# 2 instrument, oblique plane waves, 20 seeds: mean error vs the wave-list truth within 3 per cent (observed 1.2 over 30)
errs = []
for s in range(20):
    rng = np.random.default_rng(100 + s); h = 0; su = sv = 0
    for i in range(24):
        t = (i + rng.uniform()) / 24 * 2 * np.pi
        ku, kv = 2 * np.pi / 10 * np.cos(t), 2 * np.pi / 3.333 * np.sin(t)
        h = h + np.cos(ku * X + kv * Y + rng.uniform(0, 6.2832)); su += ku * ku; sv += kv * kv
    errs.append(M.ratio_moments(h, DX) / np.sqrt(sv / su) - 1)
chk('oblique mean error', abs(np.mean(errs)) < 0.03, 'mean %+.2f%% sd per patch %.1f%%' % (100 * np.mean(errs), 100 * np.std(errs)))

# 3 the sampling rule refuses below 2 spp and passes at 3.33
try:
    M.require_spp(10 / 3 / 4, DX); refused = False
except M.SamplingRefusal:
    refused = True
chk('refuses 0.83 mm on 0.5 mm (1.67 spp)', refused)
chk('accepts 1.67 mm on 0.5 mm (3.33 spp)', abs(M.require_spp(10 / 3 / 2, DX) - 3.333) < 0.01)

# 4 engine on the mesh
idx = np.arange(n * n).reshape(n, n)
V = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
a, b, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
R = aniso1.Region(center=(0, 0, 0), axes=np.eye(3), radii=(2 * L, 2 * L, 1.0), profile='flat')
def height(op):
    z = aniso1.deform(V, F, [(R, op)], mode='add')[:, 2].reshape(n, n).astype(float)
    yy, xx = np.mgrid[0:n, 0:n]; A = np.stack([np.ones(n * n), xx.ravel(), yy.ravel()], 1)
    co, *_ = np.linalg.lstsq(A, z.ravel(), rcond=None)
    return z - (A @ co).reshape(n, n)
def mean_ratio(mk):
    r = np.array([M.ratio_moments(height(mk(s)), DX) for s in range(S)]); return r.mean(), r.std() / np.sqrt(S)
M.require_spp(10 / 3, DX)
m3, se3 = mean_ratio(lambda s: aniso1.metric_field(AMP, lam_u=10., lam_v=10 / 3, seed=s))
chk('engine 3:1 mean within 3 se and 8 per cent of spec', abs(m3 - 3) < max(3 * se3, 0) and abs(m3 / 3 - 1) < 0.08, 'mean %.3f se %.3f (64 seeds read 2.917)' % (m3, se3))
M.require_spp(10 / 3, DX)
mc, sec = mean_ratio(lambda s: aniso1.stacked_isotropic(AMP, lam_min=10 / 3, lam_max=10., octaves=3, seed=s))
chk('control, stacked isotropic reads ~1', abs(mc - 1) < max(3 * sec, 0.0) + 0.1, 'mean %.3f se %.3f (64 seeds read 0.988)' % (mc, sec))
chk('SEPARATION: 3:1 engine vs stacked control > 1.8 apart', m3 - mc > 1.8, 'gap %.3f' % (m3 - mc))
print('ANISO RATIO PIN: PASS')
