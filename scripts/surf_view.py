"""Small z-buffer mesh viewer for surface-kernel checks: smooth or flat shading, optional wire. numpy only."""
import numpy as np


def render(V, F, size=(520, 520), az=35, el=22, fov=30, color=(0.78, 0.74, 0.68), flat=False, wire=False, ss=2, bg=0.95, target=None, dist=None, tintfn=None):
    from surf1 import tri, normals, _n
    T = tri(F); V = np.asarray(V, float)
    lo, hi = V.min(0), V.max(0); c = (lo + hi) / 2 if target is None else np.asarray(target); r = np.linalg.norm(hi - lo) / 2
    d = dist or r / np.tan(np.radians(fov / 2)) * 1.08
    a, e = np.radians(az), np.radians(el)
    cam = c + d * np.array([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)])
    fw = _n(c - cam); rt = _n(np.cross(fw, [0, 0, 1])); up = np.cross(rt, fw)
    W, H = size[0] * ss, size[1] * ss; fpx = 0.5 * H / np.tan(np.radians(fov / 2))
    X = V - cam; xc = X @ rt; yc = X @ up; zc = X @ fw
    sx = W / 2 + fpx * xc / zc; sy = H / 2 - fpx * yc / zc
    Nv = normals(V, T)
    fn = _n(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]))
    key = _n(np.array([0.5, -0.6, 0.8])) @ np.eye(3); key = _n(rt * -0.6 + up * 0.7 - fw * 0.5)
    def shade(n):
        n = n * np.where((n @ -fw)[:, None] < 0, -1, 1)               # two-sided
        lam = np.clip(n @ key, 0, 1); hemi = 0.5 + 0.5 * (n @ up)
        return 0.28 * hemi + 0.72 * lam
    sh_v = shade(Nv); sh_f = shade(fn)
    col = np.array(color) if tintfn is None else tintfn(V)
    img = np.full((H, W, 3), bg); zb = np.full((H, W), np.inf)
    for t in range(len(T)):
        i, j, k = T[t]
        x0, x1, x2 = sx[[i, j, k]]; y0, y1, y2 = sy[[i, j, k]]; z = zc[[i, j, k]]
        if (z <= 0.01).any(): continue
        xa, xb = int(max(min(x0, x1, x2), 0)), int(min(max(x0, x1, x2), W - 1)); ya, yb = int(max(min(y0, y1, y2), 0)), int(min(max(y0, y1, y2), H - 1))
        if xa > xb or ya > yb: continue
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12: continue
        gx, gy = np.meshgrid(np.arange(xa, xb + 1) + 0.5, np.arange(ya, yb + 1) + 0.5)
        l0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den; l1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den; l2 = 1 - l0 - l1
        m = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        if not m.any(): continue
        zz = l0 * z[0] + l1 * z[1] + l2 * z[2]
        sub = zb[ya:yb + 1, xa:xb + 1]; ok = m & (zz < sub)
        if not ok.any(): continue
        s = sh_f[t] if flat else l0 * sh_v[i] + l1 * sh_v[j] + l2 * sh_v[k]
        s = s if np.isscalar(s) else s
        cc = col if col.ndim == 1 else (l0[..., None] * col[i] + l1[..., None] * col[j] + l2[..., None] * col[k])
        px = (s[..., None] if not np.isscalar(s) else s) * (cc if col.ndim == 1 else cc)
        out = img[ya:yb + 1, xa:xb + 1]
        if wire:
            edge = (np.minimum(np.minimum(l0, l1), l2) < 0.04)
            px = np.where(edge[..., None] if not np.isscalar(px) else edge, px * 0.35, px)
        out[ok] = (px[ok] if not np.isscalar(px) and px.ndim == 3 else px)
        sub[ok] = zz[ok]
    img = img.reshape(size[1], ss, size[0], ss, 3).mean((1, 3))
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)
