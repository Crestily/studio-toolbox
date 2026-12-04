# Per-part comparison on the donkey's own paths (scenes/donkey_agent.py read, not modified): field (sweep_field + extract)
# versus surf1 mesh-space loft. Reference per part = that part's own field at a fine cell. Numbers only.
# python3 scenes/surf1_donkey.py out_prefix
import sys, os, time, types
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
from scipy.spatial import cKDTree
import core41 as C, surf1 as S
from core12 import mesh_extract
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/surf1_donkey'
# read the donkey's part list by running its build() with sweep_field replaced by a recorder
src = open(os.path.join(HERE, 'donkey_agent.py')).read().split('_V, _F = mesh()')[0]
rec = []
class FakeC:
    def __getattr__(self, k): return getattr(C, k)
    def sweep_field(self, ctrl, section, ds=0.003, up=(0, 1, 0), smooth_path=True):
        f = C.sweep_field(ctrl, section, ds=ds, up=up, smooth_path=smooth_path); rec.append(dict(ctrl=ctrl, section=section, up=up, ds=ds, f=f)); return f
g = {'__file__': os.path.join(HERE, 'donkey_agent.py'), '__name__': 'donk'}
src = src.replace('import core41 as C', 'C = _FC')
g['_FC'] = FakeC(); exec(compile(src, 'donkey_agent', 'exec'), g)
F, K, names, dfn = g['build']()
print(len(F), 'parts', names)

def kernel_part(r, n=64):
    P = C.spline(np.asarray(r['ctrl'], float), r['ds']) if len(r['ctrl']) > 2 else C._resample(np.asarray(r['ctrl'], float), r['ds'])[0]
    u = np.linspace(0, 1, len(P)); w, h, ne, dx, dy = C._sect(r['section'], u); w = np.maximum(w, 1e-5); h = np.maximum(h, 1e-5)
    T, B, N = C._frames(P, r['up']); step = max(1, len(P) // 90); idx = np.r_[np.arange(0, len(P) - 1, step), len(P) - 1]
    t = np.linspace(0, 2 * np.pi, n, endpoint=False); c, s = np.cos(t), np.sin(t)
    outl = np.stack([np.stack([dx[i] + w[i] * np.sign(c) * np.abs(c) ** (2 / ne[i]), dy[i] + h[i] * np.sign(s) * np.abs(s) ** (2 / ne[i])], 1) for i in idx])
    return S.ring_loft(P[idx], B[idx], N[idx], outl, samples=1, caps='both')

def samples(V, Fq, n=60000, seed=0):
    # area-weighted random points on the surface, so a flat cap counts as much as its area (vertices alone under-sample caps)
    T = S.tri(Fq); a = V[T[:, 0]]; b = V[T[:, 1]]; c = V[T[:, 2]]
    ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1); rng = np.random.default_rng(seed)
    i = rng.choice(len(T), n, p=ar / ar.sum()); u = rng.random((n, 2)); m = u.sum(1) > 1; u[m] = 1 - u[m]
    return a[i] + u[:, :1] * (b[i] - a[i]) + u[:, 1:] * (c[i] - a[i])
def err(V, Fq, ref):
    # symmetric surface error against the reference points: mean and 99th percentile, both directions
    A = samples(V, Fq); tr = cKDTree(ref); ta = cKDTree(A)
    d1 = tr.query(A)[0]; d2 = ta.query(ref)[0]
    return 0.5 * (d1.mean() + d2.mean()), max(np.percentile(d1, 99), np.percentile(d2, 99))
def extract(f, h):
    lo, hi = np.asarray(f.bmin, float) - 0.02, np.asarray(f.bmax, float) + 0.02
    t = time.time(); v, fa, _ = mesh_extract(f, lo, hi, h=h); return v, fa, time.time() - t

rows = []; kernels = []
for k, r in enumerate(rec):
    nm = names[k]; f = r['f']
    if nm == 'ear' and k % 2: pass
    vr, fr, tr_ = extract(f, 0.004); refpts = samples(vr, fr)
    res = {}
    for hh in (0.016, 0.008):
        v, fa, bt = extract(f, hh); res['field %.3f' % hh] = (len(S.tri(fa)), bt) + err(v, fa, refpts)
    t = time.time(); vk, fk = kernel_part(r); bt = time.time() - t; kernels.append((nm, vk, fk))
    res['kernel'] = (len(S.tri(fk)), bt) + err(vk, fk, refpts)
    rows.append((nm, k, res)); print(nm, k, {a: (b[0], round(b[1], 2), round(b[2] * 1000, 2), round(b[3] * 1000, 2)) for a, b in res.items()}, flush=True)
import pickle; pickle.dump((rows, [(n, v, f) for n, v, f in kernels]), open(out + '_rows.pkl', 'wb'))
