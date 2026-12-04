"""Fiber engine success test (the user's fur test): ONE generic curved form carrying stacked hair layers of
different densities, lengths and directions, built from general tools only (surf1 sweep + core/fiber1.py).
No subject: this is a combed, clumped, two-layer coat on a bent tapered tube.
Zones along x: back third combed backward, middle combed up, front third combed forward-down.
render2: python3 scripts/render2.py scenes/fiber_test.py out_prefix 1000 640 [--clay] --flat-bg --no-bloom
World is z-up (renderer convention)."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]

import surf1, sample1, fiber1 as FB

PASS = os.environ.get('FPASS', 'p1')

# ---- base form: a bent, tapered tube (generic organic support), z-up
path = [(-0.50, 0.0, 0.28), (-0.20, 0.0, 0.42), (0.15, 0.0, 0.40), (0.48, 0.0, 0.16)]
sec = [surf1.circle(36, 0.20), surf1.circle(36, 0.24), surf1.circle(36, 0.21), surf1.circle(36, 0.12)]
V, F = surf1.sweep(path, sec, stations=48, n=36, caps='both')

# ---- direction field: three comb zones blended by x (smoothstep weights)
def _sstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

comb_back = FB.comb_tilt(np.radians(58), (-1, 0, 0.15))
comb_mid = FB.comb_tilt(np.radians(42), (1, 0, 0.1))
comb_fwd = FB.comb_tilt(np.radians(70), (1, 0, -0.5))
comb = FB.comb_blend(comb_back,
                     FB.comb_blend(comb_mid, comb_fwd, lambda P, N: _sstep(P[:, 0], 0.12, 0.30)),
                     lambda P, N: _sstep(P[:, 0], -0.30, -0.12))

# ---- length changes with location too: longer on the spine, shorter underneath
length_map = lambda P, N: 0.045 * (1 + 0.5 * np.clip(N[:, 2], 0, 1))

layers = [
    # underfur: short, dense, soft, wavy
    dict(density=42000.0, length=0.022, width=0.0015, taper=0.75,
         comb=comb, gravity=0.35, wave=0.0016, wave_len=0.012, jitter=0.35, frizz=0.10,
         color=((0.30, 0.24, 0.20), (0.44, 0.37, 0.31)), color_jitter=0.10, steps=10),
    # guard hairs: longer, sparser, thicker, clumped, direction changes along the body
    dict(density=7500.0, guides=1400.0, length=length_map, width=0.0028, taper=0.85,
         comb=comb, gravity=0.55, jitter=0.30, frizz=0.05, ruffle_amp=0.0035, ruffle_len=0.03,
         clump=dict(n_centers=420, strength=0.5, power=1.6, keep=0.15),
         color=((0.22, 0.15, 0.10), (0.58, 0.45, 0.30)), color_jitter=0.16, steps=14),
]

coat = FB.build_coat(V, F, layers, seed=11, progress=True)

# ---- skin underneath (its own part, sampled by area)
sk = sample1.sample_mesh(V, F, 2600.0, seed=3)
skin = dict(verts=sk['P'], normals=sk['N'], colors=(0.36, 0.28, 0.23), rough=0.85,
            spacing=np.full(len(sk['P']), 1.0 / np.sqrt(2600.0) * 0.9))

fur = dict(verts=coat['verts'], normals=coat['normals'], colors=coat['colors'],
           rough=0.95, spacing=coat['spacing'])

CAM = dict(pos=(1.55, -2.1, 1.05), target=(-0.02, 0.0, 0.26), fov=33)
rep = FB.resolve_report(coat, CAM, 1000, 640)
print('resolve_report:', rep, flush=True)

PARTS = [skin, fur]
LIGHTS = None
ENV = {}
EXPOSURE = 1.0
