import sys; sys.path.insert(0, '../core'); sys.path.insert(0, '.')
import numpy as np, blend1 as BL, blend_stair as S
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0047
def prism(rin, rout, a0, a1, z0, z1):
    def f(P):
        rho = np.hypot(P[:, 0], P[:, 1]); ang = np.arctan2(P[:, 1], P[:, 0]); c = (a0 + a1) / 2
        ang = (ang - c + np.pi) % (2 * np.pi) - np.pi
        q = np.stack([rho - rout, rin - rho, (np.abs(ang) - (a1 - a0) / 2) * np.maximum(rho, 1e-9), np.abs(P[:, 2] - (z0 + z1) / 2) - (z1 - z0) / 2])
        return np.linalg.norm(np.maximum(q, 0), axis=0) + np.minimum(q.max(0), 0)
    f.bmin = np.array([-rout, -rout, z0]); f.bmax = np.array([rout, rout, z1]); return f
cyl = S.cyl
for name, rin, z0 in (('tangent z0=0.15', 0.110, 0.15), ('tangent z0=0.0 (bottom on the cap plane)', 0.110, 0.0), ('control: overlap rin 0.100', 0.100, 0.15), ('control: overlap rin 0.100 z0=0', 0.100, 0.0)):
    B = prism(rin, 0.7, 0.0, np.radians(30), z0, z0 + 0.04)
    try:
        V, F, info = BL.blend(cyl, B, 0.02, h); print(name, '-> BLENDED, cap', round(info['cap'], 4), 'tangent check passed', info['mesh'])
    except BL.BlendRefused as e:
        print(name, '-> REFUSED:', e)
