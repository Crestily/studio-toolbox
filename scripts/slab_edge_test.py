"""Silhouette raggedness of a thin slab seen edge-on at several magnifications (px per metre).
usage: python3 scripts/slab_edge_test.py [spacing_m]   spacing_m = the legacy per-part spacing in metres handed to render_parts (default 0.45).
Slab: thickness T (m) x 6 m wide x 6 m long box mesh (12 triangles), camera looks along the long side so the slab shows as a strip T wide
(the silhouette edges are the two vertical sides, x = +-T/2). Deviation = |measured edge - true edge| in px per row, averaged over the
central rows (mean) and worst row (max). Flat across magnification = scale-free."""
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

from cam import _cam
def box(T, L=6.0, Hh=6.0, h=0.45):
    """Box whose faces are meshed at vertex pitch h (the way a mesher hands a part to the renderer: vertices about h apart)."""
    V = []; F = []
    def face(o, a, b, na, nb):
        base = len(V)
        for i in range(na + 1):
            for j in range(nb + 1): V.append(o + a * i / na + b * j / nb)
        for i in range(na):
            for j in range(nb):
                p = base + i * (nb + 1) + j; q = p + 1; r = p + nb + 1; t = r + 1
                F.append([p, r, q]); F.append([q, r, t])
    x, y, z = T / 2, L / 2, Hh / 2
    g = lambda d: max(1, int(round(d / h)))
    face(np.array([-x,-y,-z]), np.array([2*x,0,0]), np.array([0,0,2*z]), g(2*x), g(2*z))
    face(np.array([-x, y,-z]), np.array([2*x,0,0]), np.array([0,0,2*z]), g(2*x), g(2*z))
    face(np.array([-x,-y,-z]), np.array([0,2*y,0]), np.array([0,0,2*z]), g(2*y), g(2*z))
    face(np.array([ x,-y,-z]), np.array([0,2*y,0]), np.array([0,0,2*z]), g(2*y), g(2*z))
    face(np.array([-x,-y,-z]), np.array([2*x,0,0]), np.array([0,2*y,0]), g(2*x), g(2*y))
    face(np.array([-x,-y, z]), np.array([2*x,0,0]), np.array([0,2*y,0]), g(2*x), g(2*y))
    return np.array(V, float), np.array(F)
def nrm(V, F):
    fn = np.cross(V[F[:,1]]-V[F[:,0]], V[F[:,2]]-V[F[:,0]]); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:,k], fn)
    return N / np.linalg.norm(N, axis=1, keepdims=True)
def measure(T, ppm, sp_m, H=480, W=640):
    V, F = box(T); D = 200.0
    fov = np.degrees(2*np.arctan(H/(2*ppm)/D))
    cam = dict(pos=(0, -D, 0), target=(0, 0, 0), fov=fov)
    part = dict(verts=V, normals=V / np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9), faces=F, colors=(0.7,0.7,0.7), spacing=sp_m)
    lin, hit = shade1.render_parts([part], cam, W, H, ss=1, lights=[dict(dir=(0.3,-0.5,0.8), color=(1,1,1), intensity=1.0, shadow=False)], ao=0, bloom=0.0, return_linear=True)
    rows = slice(H//2 - int(1.5*ppm) if ppm*1.5 < H/2 else 0, H//2 + int(1.5*ppm) if ppm*1.5 < H/2 else H)
    dev = []; half = T/2*ppm
    for r in range(rows.start, rows.stop):
        xs = np.nonzero(hit[r])[0]
        if len(xs) == 0: dev.append(half); continue
        l, rgt = xs.min() - 0.5, xs.max() + 0.5     # pixel edges
        dev.append(max(abs((l - W/2) + half), abs((rgt - W/2) - half)))
    dev = np.array(dev); return dev.mean(), dev.max(), int(hit.sum())
if __name__ == '__main__':
    sp = float(sys.argv[1]) if len(sys.argv) > 1 else 0.45
    print('legacy spacing %.3f m' % sp)
    for T in (0.6, 0.32, 0.1):
        out = []
        for ppm in (6.7, 31.8, 100.0):
            m, mx, n = measure(T, ppm, sp); out.append('%5.1f px/m: mean %5.2f max %5.2f px' % (ppm, m, mx))
        print('slab %.2f m | ' % T + ' | '.join(out))
