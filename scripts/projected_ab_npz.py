"""A/B projected vs surface-area sampling on a saved mesh npz (<name>_V/<name>_F pairs). usage: projected_ab_npz.py file.npz proj|area W H [budget] [save.png]"""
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

from mesh_npz import load_mesh_npz
_, _, loaded = load_mesh_npz(sys.argv[1])  # merged groups only; refuses when merged != sum(pieces)
names = sorted(loaded)
parts = []
for nm in names:
    V, F = loaded[nm][0], loaded[nm][1]
    n = np.zeros_like(V); fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for k in range(3): np.add.at(n, F[:, k], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    parts.append(dict(verts=V, normals=n, colors=(0.72, 0.72, 0.72), faces=F))
allv = np.concatenate([p['verts'] for p in parts]); lo, hi = allv.min(0), allv.max(0); c = (lo + hi) / 2; ext = float((hi - lo).max())
cam = dict(pos=tuple(c + np.array([0.9, -1.6, 0.35]) * ext * 1.15), target=tuple(c), fov=30)
shade1.PROJECTED_SAMPLING = sys.argv[2] == 'proj'
W, H = int(sys.argv[3]), int(sys.argv[4]); B = int(float(sys.argv[5])) if len(sys.argv) > 5 else 1_500_000
print('parts', names, [len(p['verts']) for p in parts], 'extent', ext)
lin, hit = shade1.render_parts(parts, cam, W, H, ss=1, point_budget=B, report=True, max_relax=1e9, return_linear=True, bloom=0.0,
    lights=[dict(dir=(0.55, -0.45, 0.8), color=(1, 1, 1), intensity=2.0, shadow=False)])
if len(sys.argv) > 6:
    from PIL import Image
    Image.fromarray((shade1.tonemap(lin, 0.63) * 255).astype(np.uint8)).save(sys.argv[6])
