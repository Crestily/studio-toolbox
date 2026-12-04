"""shade1 demo scene: slab ground, pedestal, metal ball, two columns, overhang slab, a glass wall
with bars standing in front of it, an emissive strip. Numbers only; built from primitive samplers.

Exposes the render2.py contract: PARTS, CAM, LIGHTS, ENV, EXPOSURE.
The glass wall sits BEHIND the two thin bars from this camera: a depth-tested glass pass must let
the bars survive; the old layer compositing paints the glass over them.
"""
import numpy as np


def _box(lo, hi, sp):
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    pts, nrm = [], []
    for ax in range(3):
        o = [i for i in range(3) if i != ax]
        for side in (0, 1):
            na = int(max(2, round((hi[o[0]] - lo[o[0]]) / sp)))
            nb = int(max(2, round((hi[o[1]] - lo[o[1]]) / sp)))
            a = np.linspace(lo[o[0]], hi[o[0]], na); b = np.linspace(lo[o[1]], hi[o[1]], nb)
            ga, gb = np.meshgrid(a, b, indexing='ij')
            p = np.zeros((na * nb, 3)); p[:, o[0]] = ga.ravel(); p[:, o[1]] = gb.ravel()
            p[:, ax] = hi[ax] if side else lo[ax]
            n = np.zeros(3); n[ax] = 1.0 if side else -1.0
            pts.append(p); nrm.append(np.tile(n, (len(p), 1)))
    return np.concatenate(pts), np.concatenate(nrm)


def _cyl(c0, c1, r, sp, n=48):
    c0 = np.asarray(c0, float); c1 = np.asarray(c1, float)
    ax = c1 - c0; h = np.linalg.norm(ax); ax /= h
    u = np.cross(ax, [0, 0, 1.0])
    if np.linalg.norm(u) < 1e-6:
        u = np.cross(ax, [1.0, 0, 0])
    u /= np.linalg.norm(u); w = np.cross(ax, u)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    m = int(max(2, round(h / sp)))
    z = np.linspace(0, h, m)
    T, Z = np.meshgrid(t, z, indexing='ij')
    d = np.cos(T)[..., None] * u + np.sin(T)[..., None] * w
    P = c0 + Z[..., None] * ax + r * d
    pts = [P.reshape(-1, 3)]; nrm = [d.reshape(-1, 3)]
    for c, sg in ((c0, -1), (c1, 1)):
        rr = np.linspace(0, r, max(2, int(r / sp)))
        R, T2 = np.meshgrid(rr, t, indexing='ij')
        d2 = np.cos(T2)[..., None] * u + np.sin(T2)[..., None] * w
        pts.append((c + R[..., None] * d2).reshape(-1, 3))
        nrm.append(np.tile(sg * ax, (R.size, 1)))
    return np.concatenate(pts), np.concatenate(nrm)


def _sph(c, r, sp):
    c = np.asarray(c, float)
    n = int(max(256, 4 * np.pi * r * r / (sp * sp)))
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n); th = np.pi * (1 + 5 ** 0.5) * i
    d = np.stack([np.sin(phi) * np.cos(th), np.sin(phi) * np.sin(th), np.cos(phi)], 1)
    return c + r * d, d


def _part(v, n, **kw):
    d = dict(verts=v, normals=n); d.update(kw); return d


v, n = _box((-3, -3, -0.25), (3, 3, 0), 0.06)
P_GROUND = _part(v, n, colors=(0.60, 0.58, 0.55), rough=0.9, spacing=0.06)
v, n = _box((-0.95, -0.65, 0), (-0.15, 0.15, 0.85), 0.03)
P_PED = _part(v, n, colors=(0.66, 0.59, 0.50), rough=0.8, spacing=0.03)
v, n = _sph((0.75, -0.55, 0.52), 0.52, 0.022)
P_BALL = _part(v, n, colors=(0.70, 0.72, 0.76), rough=0.16, metal=0.95, spacing=0.022)
v, n = _cyl((1.45, 2.05, 0), (1.45, 2.05, 1.75), 0.24, 0.03)
P_COL1 = _part(v, n, colors=(0.56, 0.57, 0.60), rough=0.6, spacing=0.03)
v, n = _cyl((-1.55, 2.05, 0), (-1.55, 2.05, 1.75), 0.24, 0.03)
P_COL2 = _part(v, n, colors=(0.56, 0.57, 0.60), rough=0.6, spacing=0.03)
v, n = _box((-1.75, -1.05, 1.62), (0.95, 0.55, 1.82), 0.035)
P_SLAB = _part(v, n, colors=(0.50, 0.50, 0.53), rough=0.7, spacing=0.035)
v, n = _box((-1.9, 1.40, 0.02), (1.9, 1.48, 1.50), 0.04)
P_GLASS = _part(v, n, colors=(0.72, 0.82, 0.88), rough=0.06, opacity=0.28, spacing=0.04)
v, n = _cyl((-0.65, 1.05, 0), (-0.65, 1.05, 1.52), 0.035, 0.012, n=24)
P_BAR1 = _part(v, n, colors=(0.16, 0.16, 0.18), rough=0.4, metal=0.6, spacing=0.012)
v, n = _cyl((0.55, 1.05, 0), (0.55, 1.05, 1.52), 0.035, 0.012, n=24)
P_BAR2 = _part(v, n, colors=(0.16, 0.16, 0.18), rough=0.4, metal=0.6, spacing=0.012)
v, n = _box((-2.45, -1.6, 0), (-2.28, 1.0, 0.07), 0.03)
P_STRIP = _part(v, n, colors=(0.10, 0.06, 0.03), rough=0.5, emissive=(4.0, 1.7, 0.45), spacing=0.03)

PARTS = [P_GROUND, P_PED, P_BALL, P_COL1, P_COL2, P_SLAB, P_GLASS, P_BAR1, P_BAR2, P_STRIP]

CAM = dict(pos=(4.4, -4.6, 2.5), target=(-0.1, 0.2, 0.65), fov=33)
LIGHTS = [dict(dir=(0.55, -0.45, 0.80), color=(1.0, 0.96, 0.90), intensity=1.05, shadow=True),
          dict(dir=(-0.6, 0.5, 0.35), color=(0.55, 0.65, 0.85), intensity=0.30, shadow=False)]
ENV = dict(sky=(0.50, 0.58, 0.74), ground=(0.32, 0.30, 0.27))
EXPOSURE = 0.85
