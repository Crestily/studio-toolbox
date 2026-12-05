"""Pitch-uniformity test for the pixel-rule resample (no scene build). Two parts: a sphere meshed densely in one half and coarsely in the
other (the way a real mesh varies), and a 2-triangle plate. Reports per-part nearest-neighbour pitch (SS px) of the front points, the
region_std over 32 px blocks, and how many ORIGINAL vertices survive. usage: python3 scripts/pitch_grain_test.py [budget] [keep_originals 0/1]"""
import sys, os, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core']
import shade1
# PATH PIN (added when the coverage path became a default-able axis (c) change). Every number this file prints, or every
# picture it writes, is derived from a render, so the render path is NAMED here instead of inherited: when the default
# flips, these numbers stay where they were measured. Remove the pin deliberately, and re-measure if you do.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

budget = int(float(sys.argv[1])) if len(sys.argv) > 1 else 1_500_000
keep = bool(int(sys.argv[2])) if len(sys.argv) > 2 else False
nu, nv_ = 160, 120
u = np.concatenate([np.linspace(0, np.pi, nv_ // 2 + 1)[:-1] ** 1.0, np.pi / 2 + np.linspace(0, np.pi / 2, nv_ // 2 + 1) ** 1.0 * 0 + np.linspace(0, np.pi / 2, nv_ // 2 + 1)])
u = np.unique(np.concatenate([np.linspace(0, np.pi / 2, 90), np.linspace(np.pi / 2, np.pi, 12)[1:]]))   # dense north, coarse south
w = np.linspace(0, 2 * np.pi, nu, endpoint=False)
U, Wm = np.meshgrid(u, w, indexing='ij')
V = np.c_[(np.sin(U) * np.cos(Wm)).ravel(), (np.sin(U) * np.sin(Wm)).ravel(), np.cos(U).ravel()]
F = []
nr = len(u)
for i in range(nr - 1):
    for j in range(nu):
        a = i * nu + j; b = i * nu + (j + 1) % nu; c = (i + 1) * nu + j; d = (i + 1) * nu + (j + 1) % nu
        F += [[a, b, c], [b, d, c]]
F = np.array(F)
plate = np.array([[1.5, -1, -1], [3.5, -1, -1], [3.5, -1, 1], [1.5, -1, 1]], float); pf = np.array([[0, 1, 2], [0, 2, 3]])
parts = [dict(verts=V, normals=V.copy(), colors=(0.7, 0.7, 0.7), faces=F),
         dict(verts=plate, normals=np.tile([0, -1, 0.0], (4, 1)), colors=(0.6, 0.6, 0.6), faces=pf)]
cam = dict(pos=(0.8, -6.0, 0.5), target=(1.2, 0, 0), fov=30)
W, H, ss = 480, 360, 1
orig = shade1._pixel_resample
def rs(*a, **k): k['keep_originals'] = keep; return orig(*a, **k)
shade1._pixel_resample = rs
shade1.render_parts(parts, cam, W, H, point_budget=budget, ss=ss, report=True, max_relax=1e9, lights=[dict(dir=(0.5, -0.5, 0.7), color=(1, 1, 1), intensity=2.0, shadow=False)], return_linear=True)
print('keep_originals', keep, 'originals in sphere', len(V), 'plate 4')
