"""deskchair_sheet: orthographic five-view clay sheet by point-splat z-buffer. usage: deskchair_sheet.py out.png "banner" < pickle of list of (V,F)"""
import sys, hashlib, pickle
import numpy as np
from PIL import Image, ImageDraw

def normals_corner(V, F, crease=30.0):
    T = V[F]; fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(fn, axis=1); fn = fn / np.maximum(a, 1e-30)[:, None]
    vn = np.zeros_like(V)
    for k in range(3): np.add.at(vn, F[:, k], fn * a[:, None])
    vn /= np.maximum(np.linalg.norm(vn, axis=1), 1e-30)[:, None]
    cn = vn[F]; ok = (cn * fn[:, None, :]).sum(2) > np.cos(np.radians(crease))
    return np.where(ok[..., None], cn, fn[:, None, :]), a * 0.5

def render(meshes, ex, ey, W, H, scale, center, ss=2):
    ez = np.cross(ex, ey)   # toward the viewer
    Wd, Hd = W * ss, H * ss
    depth = np.full(Wd * Hd, -1e18); col = np.zeros(Wd * Hd)
    L1 = (0.50 * ex + 0.60 * ey + 0.62 * ez); L1 /= np.linalg.norm(L1)
    L2 = (-0.7 * ex + 0.1 * ey + 0.7 * ez); L2 /= np.linalg.norm(L2)
    rng = np.random.default_rng(0)
    dens = float(__import__('os').environ.get('DENS', '14'))
    for V, F in meshes:
        CN, A = normals_corner(V, F)
        npx = A * (scale * ss) ** 2
        k_all = np.maximum(np.ceil(npx * dens).astype(int), 1)
        # triangles go in batches so that no more than ~1.5M samples are alive at once (DENS 14 no longer needs memory)
        cs = np.concatenate([[0], np.cumsum(k_all)]); t0 = 0
        while t0 < len(F):
            t1 = int(np.searchsorted(cs, cs[t0] + 1_500_000, side='right')) - 1; t1 = max(min(t1, len(F)), t0 + 1)
            k = k_all[t0:t1]; tri = np.repeat(np.arange(t0, t1), k)
            u = rng.random((len(tri), 2)); flip = u.sum(1) > 1; u[flip] = 1 - u[flip]
            b = np.stack([1 - u.sum(1), u[:, 0], u[:, 1]], 1)
            p = (V[F[tri]] * b[..., None]).sum(1); n = (CN[tri] * b[..., None]).sum(1)
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
            t0 = t1
            fr = (n @ ez) > 0.02; p = p[fr]; n = n[fr]
            x = ((p - center) @ ex) * scale * ss + Wd / 2; y = Hd / 2 - ((p - center) @ ey) * scale * ss; z = (p - center) @ ez
            ix = x.astype(int); iy = y.astype(int); m = (ix >= 0) & (ix < Wd) & (iy >= 0) & (iy < Hd)
            idx = iy[m] * Wd + ix[m]; zz = z[m]; nn = n[m]
            np.maximum.at(depth, idx, zz)
            win = zz >= depth[idx] - 1e-6
            nd = nn[win]
            lam = 0.18 + 0.52 * np.clip(nd @ L1, 0, 1) + 0.22 * np.clip(nd @ L2, 0, 1)   # face-on = ~0.66, so a flat face stays mid-grey and curvature has headroom to read (rear view was blown out)
            col[idx[win]] = lam
    img = np.where(depth > -1e17, col, np.nan).reshape(Hd, Wd); d = depth.reshape(Hd, Wd)
    # silhouette / depth-edge line
    dm = np.where(d > -1e17, d, np.nan)
    gx = np.abs(np.diff(dm, axis=1, prepend=np.nan)); gy = np.abs(np.diff(dm, axis=0, prepend=np.nan))
    # depth-edge line: a depth step above 6 that is a JUMP in the depth gradient (an occlusion edge), not a steady steep slope.
    # A steep smooth surface has a large but constant gradient and used to draw a false dark line (steep far rim of the seat).
    gxn = np.nan_to_num(gx, nan=0); gyn = np.nan_to_num(gy, nan=0)
    jx = np.maximum(np.abs(gxn - np.roll(gxn, -1, 1)), np.abs(gxn - np.roll(gxn, 1, 1)))
    jy = np.maximum(np.abs(gyn - np.roll(gyn, -1, 0)), np.abs(gyn - np.roll(gyn, 1, 0)))
    edge = ((gxn > 6) & (jx > 3)) | ((gyn > 6) & (jy > 3))
    bg = 236
    out = np.where(np.isnan(img), bg, np.clip(img, 0, 1) * 215 + 25)
    cover = ~np.isnan(img)
    sil = cover & ~(np.roll(cover, 1, 0) & np.roll(cover, -1, 0) & np.roll(cover, 1, 1) & np.roll(cover, -1, 1))
    out[edge & cover] *= 0.55; out[sil] = 60
    im = Image.fromarray(out.astype(np.uint8)).resize((W, H), Image.LANCZOS)
    return im

def sheet(meshes, path, banner, tag):
    allv = np.vstack([m[0] for m in meshes]); lo, hi = allv.min(0), allv.max(0); c = (lo + hi) / 2
    views = {'front': (np.array([1.0, 0, 0]), np.array([0, 0, 1.0])),
             'side': (np.array([0, 1.0, 0]), np.array([0, 0, 1.0])),
             'rear': (np.array([-1.0, 0, 0]), np.array([0, 0, 1.0])),
             'top': (np.array([1.0, 0, 0]), np.array([0, 1.0, 0])),
             'three-quarter': None}
    W, H = 520, 620
    q = np.radians(35); el = np.radians(22)
    exq = np.array([np.cos(q), np.sin(q), 0.0]); dirq = np.array([np.sin(q) * np.cos(el), -np.cos(q) * np.cos(el), np.sin(el)])
    # camera looks along -ez; ez points at the viewer
    ezq = np.array([np.sin(q) * np.cos(el) * 0 - np.sin(q) * np.cos(el) * -1 * 0, 0, 0])
    ez = np.array([-np.sin(q) * np.cos(el), -np.cos(q) * np.cos(el), np.sin(el)]) * -1
    ez = np.array([np.sin(q) * np.cos(el), np.cos(q) * np.cos(el), np.sin(el)])
    exq = np.cross(np.array([0, 0, 1.0]), ez); exq /= np.linalg.norm(exq); eyq = np.cross(ez, exq)
    views['three-quarter'] = (exq, eyq)
    ext = np.max(hi - lo) * 1.06
    sc = min(W, H) / ext * 0.98
    ims = []
    for name, (ex, ey) in views.items():
        # side view: +y to the right means looking from -x; use ex=+y so the front (+y) faces right
        im = render(meshes, ex, ey, W, H, sc, c)
        d = ImageDraw.Draw(im); d.text((8, 6), name, fill=20)
        ims.append(im)
    S = Image.new('L', (W * 3, H * 2 + 70), 236)
    for i, im in enumerate(ims): S.paste(im, ((i % 3) * W, (i // 3) * H + 70))
    d = ImageDraw.Draw(S); d.text((10, 8), banner, fill=10); d.text((10, 30), tag, fill=40)
    S.save(path)

if __name__ == '__main__':
    meshes = pickle.load(open(sys.argv[3], 'rb'))
    h = hashlib.sha256(b''.join(np.round(m[0], 3).astype(np.float32).tobytes() + np.asarray(m[1], np.int32).tobytes() for m in meshes)).hexdigest()[:8]
    sheet(meshes, sys.argv[1], sys.argv[2], 'build hash %s  parts %d  tris %d' % (h, len(meshes), sum(len(m[1]) for m in meshes)))
    print('hash', h)
