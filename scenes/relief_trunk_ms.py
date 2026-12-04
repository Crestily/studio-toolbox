"""Bark relief on the engine trunk, driven by core/multiscale1.build: relief1 supplies apply + activity, spacing follows the feature.
Env: RELIEF 0|1, CLAY 0|1, RATIO, FRATIO, STRETCH, RIDGE, FINE (finest wavelength m, default 0.02), Z0, Z1 (active band), PPF.
Shape only: flat grey background, two lights, no ground."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]
import relief1 as R, multiscale1 as M, groove1 as G
z = np.load('/tmp/trunk_base.npz'); V0, F0 = R.weld(z['V'], z['F'])
FINE = float(os.environ.get('FINE', 0.02)); PPF = float(os.environ.get('PPF', 3.0)); Z0 = float(os.environ.get('Z0', 1.0)); Z1 = float(os.environ.get('Z1', 2.4))
stem = (V0[:, 2] > 1.0) & (V0[:, 2] < 2.5)
RAD, AXIS, CEN = R.part_scale(V0[stem], axis=(0, 0, 1))
RATIO = float(os.environ.get('RATIO', 0.08)); FRATIO = float(os.environ.get('FRATIO', 0.30))
AMP = R.amplitude_for(RAD, RATIO); FEAT = FRATIO * RAD; SPF = FINE / PPF
def activity(P):   # where fissures belong: the stem band, smooth edges one feature wide so relief fades to zero (no step)
    w = 0.25; return np.clip((P[:, 2] - Z0) / w, 0, 1) * np.clip((Z1 - P[:, 2]) / w, 0, 1)
INFO = {}
def apply(V, N, F):
    V2, d, info = R.relief(V, N, FEAT, AMP, SPF, axis=AXIS, stretch=float(os.environ.get('STRETCH', 5.0)), ridged=float(os.environ.get('RIDGE', 0.7)), seed=3, mask=activity, gain=float(os.environ.get('GAIN', 0.5)))
    INFO.update(info); INFO['d'] = d; return V2
GROOVE = os.environ.get('GROOVE', '0') == '1'; NAROUND = int(os.environ.get('NAROUND', 16)); GW = float(os.environ.get('GW', 0.08)); GK = float(os.environ.get('GK', 0.5)); NOISE = os.environ.get('NOISE', '1') == '1'
zb = np.linspace(0.6, 2.8, 12); rr = np.hypot(V0[:, 0] - CEN[0], V0[:, 1] - CEN[1]); ZC = []; RC = []
for lo, hi in zip(zb[:-1], zb[1:]):
    m = (V0[:, 2] >= lo) & (V0[:, 2] < hi) & (rr < 1.4)
    if m.sum() > 50: ZC.append(0.5 * (lo + hi)); RC.append(np.median(rr[m]))
FR = G.Frame(AXIS, CEN, ZC, RC)
GINFO = {}
def gapply(V, N, F):
    V2, d, info = G.groove(V, N, FR, SPF, mask=activity, n_around=NAROUND, gw=GW, k=GK, seed=5)
    GINFO.update(info); GINFO['d'] = d; return V2
cache = '/tmp/trunk_ms_%s_%s_%s_%s' % (FINE, PPF, Z0, Z1)
layers = ([M.Layer('bark', 'micro', apply, activity=activity, feature=FINE)] if NOISE else [])
if GROOVE: layers.append(M.Layer('groove', 'micro', gapply, activity=activity, feature=max(GW * 2 * np.pi * RAD / NAROUND, 3 * SPF)))
cache = cache + ('_g%d_%s_%s_%s' % (NAROUND, GW, GROOVE, NOISE)) + '.npz'
if os.path.exists(cache):
    c = np.load(cache); res = M.build((V0, F0), layers, h_coarse=0.08, ppf=PPF, _keep_mesh=(c['V'], c['F']))
else:
    res = M.build((V0, F0), layers, h_coarse=0.08, ppf=PPF, max_tris=1500000); np.savez(cache, V=res.V0, F=res.F0)
Vr, Fr = res.V0, res.F0
if os.environ.get('RELIEF', '1') == '1': V2 = res.V; D = (INFO['d'] if NOISE else 0) + (GINFO['d'] if GROOVE else 0) if (NOISE or GROOVE) else np.zeros(len(V2))
else: V2 = Vr; D = np.zeros(len(V2))
def normals(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
N2 = normals(V2, Fr); NV = len(V2)
# the point renderer needs even density: coarse triangles outside the band must not be drawn as corners only (they showed as holes)
SAMP = float(os.environ.get('SAMP', 0.006))
def sample_with(V, F, attr, spacing, seed=0):   # same sampling as multiscale1.sample_points, plus a scalar attribute interpolated at the samples
    rng = np.random.RandomState(seed); Nv = normals(V, F); a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    k = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1) / spacing ** 2; n = np.floor(k).astype(int) + (rng.rand(len(F)) < (k - np.floor(k)))
    idx = np.repeat(np.arange(len(F)), n); u = rng.rand(len(idx), 1); v = rng.rand(len(idx), 1); f = u + v > 1; u[f] = 1 - u[f]; v[f] = 1 - v[f]; w = 1 - u - v
    P = w * a[idx] + u * b[idx] + v * c[idx]; Nn = w * Nv[F[idx, 0]] + u * Nv[F[idx, 1]] + v * Nv[F[idx, 2]]; Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
    A_ = (w[:, 0] * attr[F[idx, 0]] + u[:, 0] * attr[F[idx, 1]] + v[:, 0] * attr[F[idx, 2]])
    return np.concatenate([V, P]), np.concatenate([Nv, Nn]), np.concatenate([attr, A_])
V2, N2, D = sample_with(V2, Fr, D, SAMP)
e = np.linalg.norm(Vr[Fr[:, 1]] - Vr[Fr[:, 0]], axis=1); inb = (Vr[:, 2] > Z0) & (Vr[:, 2] < Z1); inbp = (V2[:, 2] > Z0) & (V2[:, 2] < Z1)
print('ms trunk: %d verts %d tris, radius %.3f, amp %.4f, feature %.3f, finest %.3f, target spacing %.4f' % (len(Vr), len(Fr), RAD, AMP, FEAT, FINE, SPF))
print('band edge median %.4f, p10 %.4f; relief rms(band) %.4f max %.4f mean %.2e info %s' % (np.median(e), np.percentile(e, 10), np.sqrt(np.mean(D[inbp] ** 2)) if D.any() else 0, np.abs(D).max(), D[inbp].mean() if D.any() else 0, {k: v for k, v in INFO.items() if k != 'd'}))
CLAY = os.environ.get('CLAY', '1') == '1'; BARK = np.array([0.44, 0.36, 0.28])
if CLAY: col = np.tile((0.72, 0.72, 0.72), (len(V2), 1))
else:
    t = np.clip(0.5 + 0.5 * D / max(np.abs(D).max(), 1e-9), 0, 1)[:, None]; col = BARK[None] * (0.62 + 0.76 * t)
PARTS = [dict(verts=V2, normals=N2, colors=col, rough=0.9, metal=0.0, spacing=SAMP)]
_t = np.array([0.0, 0.0, 1.6]); _d = np.array([np.sin(np.radians(37)) * np.cos(np.radians(8)), -np.cos(np.radians(37)) * np.cos(np.radians(8)), np.sin(np.radians(8))])
CAM = dict(pos=tuple(_t + float(os.environ.get('CAMD', 6.5)) * _d), target=tuple(_t), fov=30)
LIGHTS = [dict(dir=(0.85, -0.05, 0.50), color=(1.0, 0.97, 0.92), intensity=1.1, shadow=os.environ.get('SHADOW', '1') == '1'), dict(dir=(-0.6, 0.45, 0.3), color=(0.9, 0.92, 1.0), intensity=0.3, shadow=False)]
ENV = dict(bg=(0.80, 0.80, 0.80)); EXPOSURE = 1.0
