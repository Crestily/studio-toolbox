# Fast preview path: bake the scene's distance field into a coarse voxel grid once, then render
# views from the grid in about a second. General tools, no object knowledge. The slow ray march
# in clay_sheet.py stays the final-quality path.
# usage: python3 fastpreview.py <scene_module> <outdir> [res] [W] [H] [views]
import sys, os, time
import numpy as np
import importlib
_g = importlib.import_module(sys.argv[1] if len(sys.argv) > 1 else 'car_scene_gls')
globals().update({k: v for k, v in vars(_g).items() if not k.startswith('_')})
from core8 import *


def bake(objs, lo, hi, res=0.035, pad=0.05, chunk=300000):
    """Sample the min of every object's distance field on a regular grid. Returns grid, origin, res."""
    lo = np.asarray(lo, float) - pad; hi = np.asarray(hi, float) + pad
    n = np.maximum(np.ceil((hi - lo) / res).astype(int), 1)
    ax = [lo[i] + np.arange(n[i]) * res for i in range(3)]
    X, Y, Z = np.meshgrid(ax[0], ax[1], ax[2], indexing='ij')
    P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    d = np.full(len(P), 1e9)
    for o in objs:
        for i in range(0, len(P), chunk):
            d[i:i + chunk] = np.minimum(d[i:i + chunk], o.sdf(P[i:i + chunk]))
    return dict(grid=d.reshape(n).astype('float32'), origin=lo, res=res, n=n)


def surface(bk, band=0.75):
    """Voxels near the surface, with normals from the grid gradient."""
    g = bk['grid']; res = bk['res']
    gy, gx, gz = np.gradient(g, res)
    m = np.abs(g) < band * res
    idx = np.nonzero(m)
    p = np.stack([bk['origin'][i] + idx[i] * res for i in range(3)], 1)
    n = np.stack([gx[idx], gy[idx], gz[idx]], 1)
    ln = np.linalg.norm(n, axis=1); ln[ln < 1e-9] = 1.0
    return p, n / ln[:, None]


def render(p, n, cam, W, H, res, lights_dir=((-0.55, 0.45, 0.70), (0.65, 0.35, 0.35)), bg=0.02):
    """Point-splat render: project the surface voxels, z-buffer, Lambert + ambient. Faceted but fast."""
    pos = np.array(cam['pos'], float); tgt = np.array(cam['target'], float)
    fw = tgt - pos; fw /= np.linalg.norm(fw)
    up = np.array([0.0, 0.0, 1.0])
    if abs(fw @ up) > 0.98: up = np.array([0.0, 1.0, 0.0])
    rt = np.cross(fw, up); rt /= np.linalg.norm(rt); up2 = np.cross(rt, fw)
    q = p - pos
    zc = q @ fw; xc = q @ rt; yc = q @ up2
    keep = zc > 0.05
    p, n, xc, yc, zc = p[keep], n[keep], xc[keep], yc[keep], zc[keep]
    focal = (H / 2) / np.tan(np.radians(cam['fov']) / 2)
    u = xc / zc * focal + W / 2; v = H / 2 - yc / zc * focal
    # shade
    sh = np.full(len(p), 0.10)
    for l in lights_dir:
        l = np.array(l, float); l /= np.linalg.norm(l)
        sh += np.clip(n @ l, 0, 1) * 0.55
    sh += np.clip(n @ (-fw), 0, 1) * 0.12
    img = np.zeros((H * W, 3)); zb = np.full(H * W, 1e9)
    for du in (0, 1):
        for dv in (0, 1):
            ui = np.round(u).astype(int) + du; vi = np.round(v).astype(int) + dv
            ok = (ui >= 0) & (ui < W) & (vi >= 0) & (vi < H)
            idx = vi[ok] * W + ui[ok]
            np.minimum.at(zb, idx, zc[ok])
    for du in (0, 1):
        for dv in (0, 1):
            ui = np.round(u).astype(int) + du; vi = np.round(v).astype(int) + dv
            ok = (ui >= 0) & (ui < W) & (vi >= 0) & (vi < H)
            idx = vi[ok] * W + ui[ok]
            hit = np.isclose(zb[idx], zc[ok], rtol=0, atol=res * 0.6)
            img[idx[hit]] = np.stack([sh[ok][hit]] * 3, 1)
    return img.reshape(H, W, 3) + bg


views = {
    'side':   dict(center=(0.0, 0, 0.90), direction=(0, 1, 0), height_m=3.4),
    'front':  dict(center=(0.0, 0, 0.90), direction=(-1, 0, 0), height_m=3.4),
    'rear':   dict(center=(0.0, 0, 0.90), direction=(1, 0, 0), height_m=3.4),
    'top':    dict(center=(0.0, 0, 0.90), direction=(0.02, 0.03, -1.0), height_m=6.2),
    'front34': dict(center=(0.0, 0, 0.90), direction=(-0.75, 0.62, -0.18), height_m=4.9),
    'rear34': dict(center=(0.0, 0, 0.90), direction=(0.72, 0.66, -0.18), height_m=4.9),
    'low34':  dict(center=(0.0, 0, 0.80), direction=(-0.80, 0.55, 0.22), height_m=4.9),
}


def cam_from(v, dist=60.0):
    fw = vnorm(np.array(v['direction'], float))
    c = np.array(v['center'], float)
    pos = c - fw * dist
    fov = np.degrees(2 * np.arctan(v['height_m'] / (2 * dist)))
    return dict(pos=tuple(pos), target=tuple(c), fov=float(fov))


if __name__ == '__main__':
    outdir = sys.argv[2] if len(sys.argv) > 2 else 'rounds/fast'
    res = float(sys.argv[3]) if len(sys.argv) > 3 else 0.035
    W = int(sys.argv[4]) if len(sys.argv) > 4 else 640
    H = int(sys.argv[5]) if len(sys.argv) > 5 else 360
    sel = sys.argv[6] if len(sys.argv) > 6 else ''
    os.makedirs(outdir, exist_ok=True)
    t0 = time.time(); bk = bake(objs, LO3, HI3, res); t1 = time.time()
    p, n = surface(bk); t2 = time.time()
    print(f'bake {t1-t0:.1f}s  surface {t2-t1:.1f}s  voxels {len(p)}  grid {bk["n"]}', flush=True)
    for name, v in views.items():
        if sel and name not in sel.split(','): continue
        t = time.time()
        hdr = render(p, n, cam_from(v), W, H, res)
        develop3(hdr, f'{outdir}/{name}.png', 0.0, 0.0, 0.0, 26.0)
        print(f'{name} {time.time()-t:.2f}s', flush=True)
    print('TOOLS', tool_report())
