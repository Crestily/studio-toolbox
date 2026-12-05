"""Coverage against a CLOSED-FORM area.

The ledger (scripts/coverage_ledger.py) compares coverage with another render's silhouette, which is itself a draw and
carries a skirt; that makes it a lower bound, not a measurement. Here the reference is a formula: a flat quad facing
the camera covers (w * px_per_m) * (h * px_per_m) px exactly, and a sphere covers pi * (r * px_per_m)^2 px exactly, at
any framing. Coverage must sum to those numbers, and the interior (pixels whose whole 3x3 neighbourhood is inside the
analytic silhouette) must be exactly 1.

Usage: python3 scripts/coverage_area_probe.py
"""
import sys, os
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/core',
                os.path.dirname(os.path.abspath(__file__))]
import numpy as np, shade1
from scipy import ndimage

H = 600; FOV = 30


def quad(w=1.0, h=1.0):
    v = np.array([[-w / 2, -h / 2, 0], [w / 2, -h / 2, 0], [w / 2, h / 2, 0], [-w / 2, h / 2, 0]], float)
    f = np.array([[0, 2, 1], [0, 3, 2]])   # wound so the face normal points at the camera at -z
    n = np.tile(np.array([0, 0, -1.0]), (4, 1))
    return v, f, n


def sphere(r=1.0, nu=192, nv=96):
    vs, fs = [], []
    for i in range(nv + 1):
        th = np.pi * i / nv
        for j in range(nu):
            ph = 2 * np.pi * j / nu
            vs.append([r * np.sin(th) * np.cos(ph), r * np.sin(th) * np.sin(ph), r * np.cos(th)])
    for i in range(nv):
        for j in range(nu):
            a = i * nu + j; b = i * nu + (j + 1) % nu; c = (i + 1) * nu + j; d = (i + 1) * nu + (j + 1) % nu
            fs.append([a, d, b]); fs.append([a, c, d])   # same convention: outward
    V = np.array(vs, float); F = np.array(fs, int)
    N = V / np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-12)
    return V, F, N


def render(V, F, N, pxm, ss=1):
    dist = H / (2 * np.tan(np.radians(FOV / 2)) * pxm)
    cam = dict(pos=(0, 0, -dist), target=(0, 0, 0), fov=FOV)
    part = dict(verts=V, normals=N, colors=(0.55, 0.52, 0.48), faces=F)
    kw = dict(ss=ss, bloom=0.0, point_budget=4_000_000, exposure=0.9,
              lights=[dict(dir=(0.3, -0.4, 0.8), color=(1, 1, 1), intensity=1.6, shadow=False)])
    img = shade1.render_parts([part], cam, 600, H, subpixel_coverage=True, min_density_m=0.05, **kw)
    if isinstance(img, tuple):
        img = img[0]
    return shade1.LAST_COV_MAP, np.asarray(img, float)


def report(name, cm, true_area, pxm, r_or_wh):
    sil_true = true_area
    got = cm.sum()
    # analytic silhouette mask: circle for the sphere, rectangle for the quad
    yy, xx = np.mgrid[0:cm.shape[0], 0:cm.shape[1]]
    cy, cx = cm.shape[0] / 2.0, cm.shape[1] / 2.0
    if name == 'sphere':
        R = r_or_wh * pxm
        inside = (yy + 0.5 - cy) ** 2 + (xx + 0.5 - cx) ** 2 <= R * R
    else:
        wpx = hpx = r_or_wh * pxm
        inside = (np.abs(xx + 0.5 - cx) <= wpx / 2) & (np.abs(yy + 0.5 - cy) <= hpx / 2)
    inner = ndimage.binary_erosion(inside, np.ones((3, 3)))
    v = cm[inner]
    # A FORMULA DOES NOT KNOW ABOUT THE FRAME. When the shape runs off the edge the visible area is the analytic shape
    # clipped to the frame, and the formula must be clipped with it or the shortfall is the frame, not the coverage.
    clipped = bool(inside[0, :].any() or inside[-1, :].any() or inside[:, 0].any() or inside[:, -1].any())
    ref = float(inside.sum()) if clipped else sil_true
    print('AREA %-6s px/m %6.1f  %s %8.1f px  coverage %8.1f  ratio %.4f | interior %6d px mean %.4f median %.4f p10 %.4f under 0.9 %5.1f%%' % (
        name, pxm, 'analytic clipped to frame' if clipped else 'closed-form area   ', ref, got, got / ref,
        inner.sum(), v.mean(), np.median(v), np.percentile(v, 10), 100 * (v < 0.9).mean()))


for pxm in (40.0, 120.0, 400.0):
    V, F, N = quad(1.0, 1.0)
    cm, _ = render(V, F, N, pxm)
    report('quad', cm, (1.0 * pxm) ** 2, pxm, 1.0)
for pxm in (40.0, 120.0, 400.0):
    V, F, N = sphere(1.0)
    cm, _ = render(V, F, N, pxm)
    report('sphere', cm, np.pi * (1.0 * pxm) ** 2, pxm, 1.0)
