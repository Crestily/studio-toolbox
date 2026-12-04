# core6: point/splat tools on top of core5. General: nothing here knows about cars.
from core5 import *
import numpy as np


@tool('splat')
def eval_chunked(f, P, chunk=120000):
    """Evaluate a vectorised SDF on a big point set in chunks (keeps memory flat)."""
    out = np.empty(len(P))
    for i in range(0, len(P), chunk):
        out[i:i + chunk] = f(P[i:i + chunk])
    return out


@tool('splat')
def sdf_points(sdf, bmin, bmax, coarse=0.06, levels=3, eps=0.004, max_pts=900000, seed=0):
    """Surface points by octree refinement of an SDF: coarse grid, keep cells the surface
    crosses, split them in 8, repeat. Returns one point per occupied cell, near the surface."""
    bmin = np.array(bmin, float); bmax = np.array(bmax, float)
    n = np.maximum(np.ceil((bmax - bmin) / coarse).astype(int), 1)
    ax = [bmin[i] + (np.arange(n[i]) + 0.5) * (bmax[i] - bmin[i]) / n[i] for i in range(3)]
    g = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    h = float(np.max((bmax - bmin) / n))
    P = g[np.abs(eval_chunked(sdf, g)) < h * 0.9]
    for _ in range(levels):
        if len(P) == 0: break
        h *= 0.5
        off = np.array([[i, j, k] for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)], float) * h * 0.5
        Q = (P[:, None, :] + off[None]).reshape(-1, 3)
        P = Q[np.abs(eval_chunked(sdf, Q)) < h * 0.95]
    if len(P) == 0: return P.reshape(0, 3)
    key = np.floor(P / h).astype(np.int64)
    _, idx = np.unique(key, axis=0, return_index=True)
    P = P[idx]
    if len(P) > max_pts:
        P = P[np.random.default_rng(seed).choice(len(P), max_pts, replace=False)]
    return P


@tool('splat')
def camera_basis(cam):
    pos = np.array(cam['pos'], float); fw = vnorm(np.array(cam['target'], float) - pos)
    rt = vnorm(np.cross(fw, [0, 0, 1])); up = np.cross(rt, fw)
    return pos, fw, rt, up, np.tan(np.radians(cam['fov']) / 2) * 2


@tool('splat')
def project_points(P, cam, W, H):
    """Project world points to pixel centres. Returns px, py, depth, pixels-per-world-unit-at-depth-1."""
    pos, fw, rt, up, sc = camera_basis(cam)
    rel = P - pos; t = rel @ fw; tt = np.maximum(np.abs(t), 1e-4)
    px = (rel @ rt) / (tt * sc) * H + W / 2 - 0.5
    py = -(rel @ up) / (tt * sc) * H + H / 2 - 0.5
    return px, py, t, H / sc


@tool('splat')
def splat_buffer(P, C, cam, W, H, spacing, radius_scale=1.7, bias=0.01, alpha_gain=1.0):
    """Rasterise coloured surface points as soft 3x3 blobs with a depth test.
    Front-to-back: a z-buffer from the points, then weighted accumulation where the point
    wins the depth test. Returns colour, coverage alpha and the depth buffer."""
    px, py, t, ppw = project_points(P, cam, W, H)
    keep = (t > 0.05) & (px > -2) & (px < W + 2) & (py > -2) & (py < H + 2)
    px, py, t, C = px[keep], py[keep], t[keep], C[keep]
    ix = np.clip(np.round(px).astype(int), 0, W - 1); iy = np.clip(np.round(py).astype(int), 0, H - 1)
    zbuf = np.full((H, W), np.inf)
    np.minimum.at(zbuf, (iy, ix), t)
    rpx = np.maximum(radius_scale * spacing * ppw / np.maximum(t, 1e-3), 0.55)
    sig2 = 2.0 * rpx ** 2
    col = np.zeros((H, W, 3)); wsum = np.zeros((H, W))
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            tx = ix + dx; ty = iy + dy
            ok = (tx >= 0) & (tx < W) & (ty >= 0) & (ty < H)
            if not ok.any(): continue
            w = np.exp(-(dx * dx + dy * dy) / sig2) * ok
            zt = zbuf[np.clip(ty, 0, H - 1), np.clip(tx, 0, W - 1)]
            ok = ok & (t <= zt + bias) & (w > 1e-3)
            if not ok.any(): continue
            np.add.at(col, (ty[ok], tx[ok]), C[ok] * w[ok, None])
            np.add.at(wsum, (ty[ok], tx[ok]), w[ok])
    img = col / np.maximum(wsum, 1e-6)[..., None]
    alpha = clamp(wsum * alpha_gain)
    return img, alpha, zbuf


@tool('splat')
def composite(bg, img, alpha):
    """Composite a splat layer over a background using its coverage alpha."""
    a = alpha[..., None]
    return img * a + bg * (1 - a)


@tool('splat')
def coverage_holes(alpha, thresh=0.6):
    """Fraction of the covered image that no splat reached."""
    return float((alpha < thresh).mean())
