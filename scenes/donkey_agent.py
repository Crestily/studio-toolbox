"""Donkey built only from existing tools: core41.sweep_field + fuse, shade1 via render2.
x = forward, y = up, z = lateral. metres."""
import sys, os, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core')]
import core41 as C

H = float(os.environ.get('DH', '0.016'))
CACHE = os.path.join(ROOT, 'out', 'donkey_%g.npz' % H)

def sf(ctrl, w, h, n=2.3, dx=0.0, dy=0.0, up=(0, 0, 1)):
    ctrl = np.asarray(ctrl, float)
    sec = lambda u: (np.interp(u, np.linspace(0, 1, len(w)), w), np.interp(u, np.linspace(0, 1, len(h)), h),
                     n, dx if np.isscalar(dx) else np.interp(u, np.linspace(0, 1, len(dx)), dx),
                     dy if np.isscalar(dy) else np.interp(u, np.linspace(0, 1, len(dy)), dy))
    return C.sweep_field(ctrl, sec, ds=0.01, up=up)

def build():
    F, K, name = [], [], []
    def add(nm, f, k=0.03):
        F.append(f); K.append(k); name.append(nm)
    # body: w lateral half, h vertical half
    add('body', sf([(-0.55, 0.84, 0), (-0.25, 0.86, 0), (0.15, 0.85, 0), (0.50, 0.90, 0)],
                   w=[0.15, 0.18, 0.19, 0.16], h=[0.17, 0.215, 0.23, 0.20], n=2.4, dy=[0, -0.02, -0.03, -0.02]))
    # neck: short, thick, carried upward
    add('neck', sf([(0.34, 0.92, 0), (0.54, 1.10, 0), (0.70, 1.26, 0)], w=[0.13, 0.10, 0.085], h=[0.20, 0.15, 0.115], n=2.2), 0.06)
    # head: heavy, long, tilted down; deep jaw
    add('head', sf([(0.70, 1.30, 0), (0.88, 1.22, 0), (1.12, 1.06, 0)], w=[0.085, 0.082, 0.056], h=[0.12, 0.115, 0.062], n=2.4, dy=[0.0, -0.025, -0.015]), 0.04)
    add('muzzle', sf([(1.02, 1.11, 0), (1.17, 1.02, 0)], w=[0.062, 0.056], h=[0.066, 0.06], n=2.2), 0.02)
    # ears: long blades, splayed
    for s in (-1, 1):
        add('ear', sf([(0.69, 1.34, 0.05 * s), (0.665, 1.52, 0.10 * s), (0.62, 1.70, 0.15 * s)],
                      w=[0.017, 0.014, 0.011], h=[0.040, 0.056, 0.014], n=2.2, up=(0, 0, 1)), 0.015)
    # legs (w lateral, h fore-aft)
    for s in (-1, 1):
        add('legF', sf([(0.40, 0.72, 0.11 * s), (0.42, 0.45, 0.095 * s), (0.43, 0.33, 0.095 * s), (0.43, 0.12, 0.095 * s), (0.44, 0.0, 0.095 * s)],
                       w=[0.075, 0.042, 0.036, 0.028, 0.040], h=[0.085, 0.048, 0.044, 0.032, 0.050], n=2.2), 0.04)
        add('legH', sf([(-0.44, 0.76, 0.11 * s), (-0.50, 0.50, 0.095 * s), (-0.58, 0.36, 0.095 * s), (-0.50, 0.12, 0.095 * s), (-0.48, 0.0, 0.095 * s)],
                       w=[0.08, 0.052, 0.036, 0.028, 0.040], h=[0.11, 0.07, 0.044, 0.032, 0.050], n=2.2), 0.05)
    # tail: thin, hangs behind the haunch, tufted end
    add('tail', sf([(-0.58, 0.86, 0), (-0.72, 0.74, 0), (-0.78, 0.52, 0), (-0.78, 0.30, 0)], w=[0.024, 0.017, 0.017, 0.04], h=[0.028, 0.019, 0.019, 0.042], n=2.1), 0.02)
    # mane: short stiff brush on the crest
    add('mane', sf([(0.40, 1.15, 0), (0.55, 1.28, 0), (0.70, 1.40, 0)], w=[0.016, 0.016, 0.014], h=[0.035, 0.05, 0.05], n=2.2), 0.02)
    def d(Q):
        out = F[0](Q)
        for f, k in zip(F[1:], K[1:]):
            out = C._smin(out, f(Q), k)
        return out
    return F, K, name, d

def mesh():
    if os.path.exists(CACHE):
        z = np.load(CACHE); return z['v'], z['f']
    F, K, name, d = build()
    V, Fc = C.fuse(F, k=K, h=H, coarse=4)
    np.savez(CACHE, v=V, f=Fc); return V, Fc

def normals(V, Fc):
    fn = np.cross(V[Fc[:, 1]] - V[Fc[:, 0]], V[Fc[:, 2]] - V[Fc[:, 0]])
    N = np.zeros_like(V)
    for k in range(3): np.add.at(N, Fc[:, k], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

def paint(V):
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    base = np.array([0.50, 0.44, 0.38]); pale = np.array([0.80, 0.74, 0.66]); dark = np.array([0.10, 0.08, 0.07])
    col = np.tile(base, (len(V), 1))
    t = np.clip((0.70 - y) / 0.22, 0, 1) * ((x > -0.4) & (x < 0.40) & (np.abs(z) < 0.12))      # belly pale
    col = col * (1 - t[:, None] * 0.8) + pale * t[:, None] * 0.8
    m = (x > 1.03) & (y < 1.14); col[m] = pale * 0.95                          # muzzle
    m = (y < 0.07); col[m] = dark                                              # hooves
    m = (np.abs(y - 0.88) < 1) & (np.abs(z) < 0.035) & (x > -0.5) & (x < 0.45) & (y > 0.95) ; col[m] = dark * 2.2  # dorsal stripe
    m = (np.abs(x - 0.30) < 0.03) & (y > 0.75) ; col[m] = dark * 2.2          # shoulder cross
    m = (x > 0.38) & (x < 0.78) & (y > 1.14 + (x - 0.4) * 0.65) & (np.abs(z) < 0.03); col[m] = dark * 1.5  # mane
    m = (y > 1.40) & (x < 0.9); col[m] = dark * 2.5                            # ears
    m = (x < -0.70) & (y < 0.5) & (np.abs(z) < 0.08); col[m] = dark * 1.5     # tail tuft
    P = np.stack([x, y, np.abs(z)], 1)
    m = np.linalg.norm(P - np.array([0.93, 1.19, 0.08]), axis=1) < 0.028; col[m] = dark * 0.5      # eye
    m = np.linalg.norm(P - np.array([1.17, 1.05, 0.04]), axis=1) < 0.03; col[m] = dark * 1.2       # nostril
    m = (y > 1.40) & (x < 0.9) & (z > 0.0) & (np.abs(z) > 0.0) & (x > 0.66) & (np.abs(x - (0.69 - 0.0)) < 0.0); col[m] = dark
    return col

_V, _F = mesh()
_COL = paint(_V)
_V = np.stack([_V[:, 0], -_V[:, 2], _V[:, 1]], 1)   # renderer world is z-up, hardcoded: rotate y-up build into it
_N = normals(_V, _F)
PARTS = [dict(verts=_V, normals=_N, colors=_COL, rough=0.85, metal=0.0, spacing=H * 1.1)]
CAM = dict(pos=(2.5, -3.4, 1.45), target=(0.2, 0.0, 0.88), fov=34)
LIGHTS = None
ENV = {}
EXPOSURE = 1.0
