"""Coverage ledger: does the accumulated coverage equal the area the surface actually covers?

The reference silhouette is taken INDEPENDENTLY, from the opaque path rendered at the same camera - never from the
coverage map itself (a coverage number checked against the coverage map is a number about itself). Prints assigned cell
area, accumulated coverage, coverage after the post-pass, and the interior distribution at three erosion depths, so a
deficit can be attributed either to the filter (fixable, area must be conserved) or to the accumulation (a real hole).

Usage: python3 scripts/coverage_ledger.py [scene_npz]
"""
import sys, os
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/core',
                os.path.dirname(os.path.abspath(__file__))]
import numpy as np, shade1
from scipy import ndimage
from mesh_npz import load_mesh_npz

path = sys.argv[1] if len(sys.argv) > 1 else 'exports/twr1_mesh_cut.npz'
V, F, _ = load_mesh_npz(path, source='merged')
a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
Nf = np.cross(b - a, c - a); Nf /= np.maximum(np.linalg.norm(Nf, axis=1, keepdims=True), 1e-12)
_c = (V.min(0) + V.max(0)) / 2
_mid = (a + b + c) / 3.0
_rad = _mid - np.array([_c[0], _c[1], 0.0]); _rad[:, 2] = 0.0
Nf[(Nf * _rad).sum(1) < 0] *= -1.0          # the export's winding is inconsistent; orient outward from the axis
N = np.zeros_like(V)
for k in range(3):
    np.add.at(N, F[:, k], Nf)
N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
lo, hi = V.min(0), V.max(0); ctr = (lo + hi) / 2
H = 640; FOV = 30; PXM = 5.4
dist = H / (2 * np.tan(np.radians(FOV / 2)) * PXM)
cam = dict(pos=(ctr[0] - dist * 0.31, ctr[1] - dist * 0.93, ctr[2] + dist * 0.10), target=tuple(ctr), fov=FOV)
part = dict(verts=V, normals=N, colors=(0.55, 0.52, 0.48), faces=F)
kw = dict(ss=1, bloom=0.0, point_budget=1_500_000, exposure=0.9,
          lights=[dict(dir=(0.5, -0.5, 0.7), color=(1, 1, 1), intensity=1.6, shadow=False)])

img0 = shade1.render_parts([part], cam, 420, H, subpixel_coverage=False, **kw)
if isinstance(img0, tuple):
    img0 = img0[0]
img0 = np.asarray(img0, float)
sil = np.abs(img0 - img0[0, 0]).sum(2) > 1e-4

st = {}
_orig = shade1.splat_cam
def _patched(*a_, **k):
    r = _orig(*a_, **k)
    if k.get('cov_acc') is not None:
        st['raw'] = float(k['cov_acc'].sum())
        ca = k.get('cov_area')
        if ca is not None:
            ca = np.asarray(ca, float); st['assigned'] = float(ca[ca > 0].sum()); st['zero'] = int((ca == 0).sum()); st['n'] = int(ca.size)
        st['hit'] = int((r[1] >= 0).sum())
    return r
shade1.splat_cam = _patched
shade1.render_parts([part], cam, 420, H, subpixel_coverage=True, min_density_m=0.05, **kw)
shade1.splat_cam = _orig
cm = shade1.LAST_COV_MAP

print('silhouette (opaque path, same camera) %d px | splat hit mask %d px' % (sil.sum(), st.get('hit', -1)))
print('assigned cell area %.0f (%.4f of silhouette) | accumulated coverage %.0f (%.4f)' % (
    st.get('assigned', -1), st.get('assigned', 0) / sil.sum(), st['raw'], st['raw'] / sil.sum()))
print('after post-pass %.0f (%.4f of silhouette)' % (cm.sum(), cm.sum() / sil.sum()))
# THE SILHOUETTE IS ITSELF A DRAW. The opaque path splats a 1 px disc, so its outline is the drawn outline: wider than
# the true projected area by a skirt around the perimeter. Print the skirt-corrected ratios rather than only the raw one,
# or a reference error reads as a coverage deficit.
_st = ndimage.generate_binary_structure(2, 1)
_perim = int(sil.sum() - ndimage.binary_erosion(sil, _st).sum())
print('silhouette perimeter %d px; coverage against the silhouette less a skirt of 1.0 / 1.5 px per perimeter px: %.4f / %.4f' % (
    _perim, cm.sum() / max(sil.sum() - _perim, 1), cm.sum() / max(sil.sum() - 1.5 * _perim, 1)))
print('cells: %d points, %d with zero area (back-facing: their area is hidden, correctly excluded)' % (st.get('n', 0), st.get('zero', 0)))
for e in (1, 2, 3):
    inner = ndimage.binary_erosion(sil, np.ones((2 * e + 1, 2 * e + 1)))
    v = cm[inner]
    print('interior, %d px inside: %d px mean %.4f median %.4f p10 %.4f  under 0.9 %.1f%%' % (
        e, inner.sum(), v.mean(), np.median(v), np.percentile(v, 10), 100 * (v < 0.9).mean()))
