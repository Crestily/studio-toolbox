import numpy as np, time
from core8 import *

rng = np.random.default_rng(0)
P0 = rng.uniform([-2.6, -1.0, 0.0], [2.6, 1.0, 1.5], (40000, 3))


def sph(Q): return vlen(Q - np.array([0.0, 0, 0.7])) - 0.5


TESTS = {
    'crease_join':    lambda P: crease_join(sph(P), P[:, 2] - 0.8, 0.0),
    'chamfer_edge':   lambda P: chamfer_edge(sph(P), P, (1, 0, 0), 0.0, 0.02, 0.004),
    'character_line': lambda P: character_line(sph(P), P, [(-1.5, 0.6, 0.7), (0, 0.62, 0.75), (1.5, 0.55, 0.72)], 0.03, 0.006),
    'dome':           lambda P: dome(sph(P), P, (0, 0, 1.15), (0.3, 0.2), 0.02),
    'recess_frame':   lambda P: recess_frame(sph(P), P, (0, 0, 1.15), (0.3, 0.2), 0.02),
    'blade_cut':      lambda P: blade_cut(sph(P), P, (0.0, 0.4, 0.9), (1, 0, 0.2), (0, 1, 0), 0.2, 0.03, 0.02),
    'plan_clamp':     lambda P: plan_clamp(sph(P), P, lambda x: 0.85 + 0.05 * np.cos(x), -1, 4, 0.05),
    'spoked_wheel':   lambda P: spoked_wheel(P, (0, 0.8, 0.35), 0.235, 0.1, 5, 2),
    'canopy_shell':   lambda P: canopy_shell(P, 1.0, -1.2, 1.0, 1.4, 0.8, 0.55),
    'lip_blade':      lambda P: lip_blade(P, (0, 0, 0.15), (1.0, 0.9, 0.01), 0.0),
}


def gradnorm(f, Q, e=0.001):
    g = np.zeros(len(Q))
    for i in range(3):
        o = np.zeros(3); o[i] = e
        g = np.maximum(g, np.abs((f(Q + o) - f(Q - o)) / (2 * e)))
    return g.max()


for k, f in TESTS.items():
    t0 = time.time(); d = f(P0); dt = time.time() - t0
    gn = gradnorm(f, P0[:3000])
    print(f'{k:16s} finite={np.isfinite(d).all()} range=({d.min():.3f},{d.max():.3f}) gradmax={gn:.2f} {dt*1000:.0f}ms')
print('TOOLS', tool_report())
