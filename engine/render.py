"""Small painter's-algorithm renderer for the proofs: flat-shaded triangles, instanced triangles, depth-sorted lines.
Used for structural tests (no detail) and quick looks; the production renderer stays core/shade1."""
import numpy as np
from PIL import Image, ImageDraw


def camera(bmin, bmax, az=35, el=12, aspect=1.0, fov_fit=1.0, centre=None, size=None):
    bmin = np.asarray(bmin, float); bmax = np.asarray(bmax, float); c = (bmin + bmax) / 2 if centre is None else np.asarray(centre, float)
    a, e = np.radians(az), np.radians(el)
    fwd = -np.array([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)])      # from the camera toward the target
    right = np.cross(fwd, (0, 0, 1.0)); right /= np.linalg.norm(right); up = np.cross(right, fwd)
    corners = np.array([[x, y, z] for x in (bmin[0], bmax[0]) for y in (bmin[1], bmax[1]) for z in (bmin[2], bmax[2])]) - c
    ext = max(np.abs(corners @ right).max() / aspect, np.abs(corners @ up).max()) * 1.08 if size is None else size
    return dict(c=c, R=np.stack([right, up, fwd]), ext=ext, aspect=aspect)


def project(cam, P, W, H):
    q = (np.asarray(P) - cam['c']) @ cam['R'].T
    s = H / 2 / cam['ext']
    return np.stack([W / 2 + q[:, 0] * s, H / 2 - q[:, 1] * s], 1), q[:, 2], s


def _cmap(t):
    t = np.clip(t, 0, 1)[:, None]
    stops = np.array([[0.30, 0.18, 0.08], [0.60, 0.42, 0.12], [0.45, 0.62, 0.16], [0.20, 0.72, 0.30], [0.15, 0.55, 0.85]])
    x = t * (len(stops) - 1); i = np.minimum(x.astype(int), len(stops) - 2); f = x - i
    return stops[i[:, 0]] * (1 - f) + stops[i[:, 0] + 1] * f


def render(items, cam, W=900, H=900, look=None, light=(0.5, -0.6, 0.8), bg=(0.96, 0.96, 0.95), ss=1, color_by=None, ground=None, line_scale=1.0):
    look = look or {}
    W2, H2 = W * ss, H * ss
    img = Image.new('RGB', (W2, H2), tuple(int(255 * v) for v in bg)); dr = ImageDraw.Draw(img)
    L = np.asarray(light, float); L /= np.linalg.norm(L)
    polys = []   # (depth, pts, color)
    def col_of(tag): return np.asarray(look.get(tag, look.get('*', (0.7, 0.7, 0.72))), float)
    if ground:
        g = np.array([[-ground, -ground, 0], [ground, -ground, 0], [ground, ground, 0], [-ground, ground, 0]], float)
        p, z, s = project(cam, g, W2, H2); dr.polygon([tuple(x) for x in p], fill=(232, 230, 224))
    lines = []
    for it in items:
        if it['kind'] == 'lines':
            p0, z0, s = project(cam, it['A'], W2, H2); p1, z1, _ = project(cam, it['B'], W2, H2)
            for k in range(len(p0)):
                od = it['order'][k]; tg = it['tags'][k]
                lines.append(((z0[k] + z1[k]) / 2, p0[k], p1[k], it['w'][k] * s * line_scale, od, tg, it.get('thin', False)))
        elif it['kind'] == 'tris':
            _tris(polys, it['V'], it['F'], col_of(it['tag']), cam, W2, H2, L)
        elif it['kind'] == 'inst':
            M = it['M']; n = len(it['V']); step = max(1, 300000 // max(1, len(it['F'])))
            for a in range(0, len(M), step):
                Mk = M[a:a + step]
                V = (np.einsum('kij,nj->kni', Mk[:, :3, :3], it['V']) + Mk[:, None, :3, 3]).reshape(-1, 3)
                F = (it['F'][None] + (np.arange(len(Mk)) * n)[:, None, None]).reshape(-1, 3)
                c0 = col_of(it['tag'])
                cols = None
                if color_by and color_by in it['cols']:
                    t = it['cols'][color_by][a:a + step]; cols = np.repeat(_cmap(t), len(it['F']), 0)
                elif 'tint' in it['cols']:
                    t = it['cols']['tint'][a:a + step]; cols = np.repeat(np.clip(c0[None] * (0.85 + 0.3 * t[:, None]), 0, 1), len(it['F']), 0)
                _tris(polys, V, F, c0, cam, W2, H2, L, cols)
    allp = polys
    # painter: far first (depth = distance along view; larger q_z is farther)
    order = sorted([(p[0], 'p', p) for p in allp] + [(l[0], 'l', l) for l in lines], key=lambda x: -x[0])
    for d, kind, o in order:
        if kind == 'p': dr.polygon(o[1], fill=o[2])
        else:
            _, a, b, w, od, tg, thin = o
            col = tuple(int(255 * v) for v in (look.get(tg, _cmap(np.array([od / 6.0]))[0]) if tg in look else _cmap(np.array([od / 6.0]))[0]))
            dr.line([tuple(a), tuple(b)], fill=col if not thin else (90, 90, 100), width=max(1, int(round(w)) if not thin else 1))
    if ss > 1: img = img.resize((W, H), Image.LANCZOS)
    return img


def _split_big(V, F, cols, thr, rounds=7):
    """Cut triangles whose longest edge exceeds thr, so depth-sorting by centroid stays honest for big walls."""
    for _ in range(rounds):
        A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        e = np.stack([np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1), np.linalg.norm(A - C, axis=1)], 1)
        big = e.max(1) > thr
        if not big.any(): break
        k = e.argmax(1)
        keep = F[~big]; ck = None if cols is None else cols[~big]
        Fb = F[big]; kb = k[big]
        i0 = Fb[np.arange(len(Fb)), kb]; i1 = Fb[np.arange(len(Fb)), (kb + 1) % 3]; i2 = Fb[np.arange(len(Fb)), (kb + 2) % 3]
        M = (V[i0] + V[i1]) / 2; mi = np.arange(len(V), len(V) + len(Fb)); V = np.vstack([V, M])
        F = np.vstack([keep, np.stack([i0, mi, i2], 1), np.stack([mi, i1, i2], 1)])
        if cols is not None: cols = np.vstack([ck, cols[big], cols[big]])
    return V, F, cols


def _tris(out, V, F, color, cam, W, H, L, cols=None):
    if len(F) < 20000:
        V, F, cols = _split_big(V, F, cols, cam['ext'] / 14.0)
    p, z, s = project(cam, V, W, H)
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    N = np.cross(B - A, C - A); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    view = cam['R'][2]
    N = N * np.where((N @ view) > 0, -1.0, 1.0)[:, None]        # two-sided
    sh = 0.38 + 0.62 * np.clip(N @ L, 0, 1)
    base = np.tile(color, (len(F), 1)) if cols is None else cols
    rgb = np.clip(base * sh[:, None], 0, 1) * 255
    zz = (z[F[:, 0]] + z[F[:, 1]] + z[F[:, 2]]) / 3
    for k in range(len(F)):
        a, b, c = p[F[k, 0]], p[F[k, 1]], p[F[k, 2]]
        out.append((zz[k], [tuple(a), tuple(b), tuple(c)], (int(rgb[k, 0]), int(rgb[k, 1]), int(rgb[k, 2]))))
