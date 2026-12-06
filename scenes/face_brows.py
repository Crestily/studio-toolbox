"""Brows on the face assembly, added as their own part: skin_face's parts plus two brow tubes laid on the brow ridge.
Nothing in head_masses changes; this is an addition on top of the body, the way the eyeballs are."""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
import skin_face as S
import head_masses as HM

PARTS, LIGHTS, ENV, EXPOSURE = list(S.PARTS), S.LIGHTS, S.ENV, S.EXPOSURE
CAM = S.CAM
_V, _F = HM.head()

def front_y(x, z, r=0.0020):
    m = (np.abs(_V[:, 0] - x) < r) & (np.abs(_V[:, 2] - z) < r)
    if not m.any():
        return front_y(x, z, r * 2)
    return _V[m, 1].min()

def path(s, n=16):
    t = np.linspace(0, 1, n)
    xs = s * (0.010 + t * (0.047 - 0.010))
    zs = 0.0305 + 0.0050 * np.sin(np.pi * np.clip(t * 0.95, 0, 1)) - 0.0035 * t ** 2
    return np.array([[x, front_y(x, z) - 0.0011, z] for x, z in zip(xs, zs)])

def tube(P, r, nu=12):
    T = np.gradient(P, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    up = np.array([0.0, 0.0, 1.0]); rings = []
    for i in range(len(P)):
        t = T[i]; n1 = np.cross(t, up); n1 /= max(np.linalg.norm(n1), 1e-12); n2 = np.cross(t, n1)
        a = np.linspace(0, 2 * np.pi, nu, endpoint=False)
        rings.append(P[i] + r[i] * (np.cos(a)[:, None] * n1 + np.sin(a)[:, None] * n2))
    V = np.vstack(rings)
    F = []
    for i in range(len(P) - 1):
        for j in range(nu):
            j2 = (j + 1) % nu
            F.append([i * nu + j, (i + 1) * nu + j, (i + 1) * nu + j2])
            F.append([i * nu + j, (i + 1) * nu + j2, i * nu + j2])
    return V, np.array(F, int)

BV, BF = [], []
for s in (1, -1):
    P = path(s); t = np.linspace(0, 1, len(P))
    r = (0.0020 + 0.0014 * np.sin(np.pi * np.clip(t * 0.85, 0, 1))) * (1.0 - 0.55 * t ** 3)
    v, f = tube(P, r); BV.append(v); BF.append(f + (0 if not BV[:-1] else sum(len(x) for x in BV[:-1])))
V = np.vstack(BV); F = np.vstack(BF)
A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
N = np.cross(B - A, C - A); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
NV = np.zeros_like(V); np.add.at(NV, F[:, 0], N); np.add.at(NV, F[:, 1], N); np.add.at(NV, F[:, 2], N)
NV /= np.maximum(np.linalg.norm(NV, axis=1, keepdims=True), 1e-12)
PARTS.append(dict(verts=V, faces=F, normals=NV, colors=(0.17, 0.13, 0.10), spacing=0.00022, rough=0.85))
print('brow part: %d verts, %d faces' % (len(V), len(F)))
