"""core16: stylised (non-photo) drawing. General: any mesh cloud with normals and per-vertex colour.
  splat_buffers(...)  depth, normal, vertex-id buffers from a vertex cloud (depth-tested round splats, per-vertex radius)
  toon_render(...)    flat colour with N hard light bands (cel ramp), per-vertex colour, tinted shadow, ink outline
                      from depth jumps, normal jumps and colour/material changes, with separate widths for the outer
                      silhouette and inner lines. Numbers only: bands, band edges, shadow tint, line widths, thresholds."""
import numpy as np
from scipy import ndimage
from cam import _cam


SPLAT_BUDGET = 2_000_000      # scratch cells one splat chunk may use; see splat_buffers


PATH_NOTE = {}   # what the last splat_buffers call did; soft_render/toon_render print it as the render's path line


def _path_line(sp_px, n, path='core16.splat_buffers'):
    """One line that says HOW a picture was drawn: this path splats POINT CLOUDS at the declared metre spacing and has no pixel rule
    (no faces, no resampling, no radius cap). A splat wider than a few pixels turns a thin feature into a blob and cannot show
    one smaller than itself; the shade1.render_parts path resamples mesh parts at 0.9 px instead."""
    import sys
    big = float((sp_px > 4).mean()) if len(sp_px) else 0.0
    msg = ('[render path] %s: %d point-cloud points, metre spacing as declared by the scene, NO pixel rule. splat radius px: '
           'median %.1f, p95 %.1f, max %.1f; %.1f%% of points wider than 4 px%s' % (
        path, n, float(np.median(sp_px)) if len(sp_px) else 0, float(np.percentile(sp_px, 95)) if len(sp_px) else 0,
        float(sp_px.max()) if len(sp_px) else 0, 100 * big,
        ' (UNDER-SAMPLED: features thinner than the splat cannot be resolved; use spacing_for_pixels or shade1.render_parts with faces)' if big > 0.02 else ''))
    PATH_NOTE['last'] = msg
    print(msg, file=sys.stderr, flush=True)


def splat_buffers(verts, normals, cam, W, H, spacing=0.005, ss=2):
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'], cam.get('up'))
    Wf, Hf = W * ss, H * ss
    v = np.asarray(verts, np.float64) - pos
    zc = v @ fw; xc, yc = v @ rt, v @ up
    face = (normals.astype(np.float64) * (-v)).sum(1) > 0.02 * np.linalg.norm(v, axis=1)
    sel = np.nonzero(face & (zc > 0.1))[0]
    px = np.round((xc[sel] / zc[sel] / sc) * Hf + Wf / 2 - 0.5).astype(np.int64)
    py = np.round(Hf / 2 - 0.5 - (yc[sel] / zc[sel] / sc) * Hf).astype(np.int64)
    z = zc[sel]; order = np.argsort(-z)
    sel, px, py, z = sel[order], px[order], py[order], z[order]
    sp = np.broadcast_to(np.asarray(spacing, float), (len(verts),))[sel]
    rv = np.maximum(1, np.ceil(sp * 0.9 / (z * sc / Hf)).astype(int))
    _path_line(rv / ss, len(rv))
    zbuf = np.full(Hf * Wf, np.inf); vid = np.full(Hf * Wf, -1, np.int64)
    # Splats are written in vertex chunks. One chunk costs about SPLAT_BUDGET int64 cells at its widest
    # offset; writing every vertex of a multi-million point cloud in one pass needs gigabytes of scratch
    # and the whole render dies, which is why the point count used to be capped by memory rather than by
    # the shape. Chunking touches the same buffers and gives exactly the same image.
    for rr in np.unique(rv):
        g = np.nonzero(rv == rr)[0]
        step = max(1, int(SPLAT_BUDGET // max(1, (2 * int(rr) + 1) ** 2)))
        for s0 in range(0, len(g), step):
            gg = g[s0:s0 + step]
            gpx, gpy, gz, gsel = px[gg], py[gg], z[gg], sel[gg]
            for dy in range(-rr, rr + 1):
                for dx in range(-rr, rr + 1):
                    if dx * dx + dy * dy > rr * rr + 0.5: continue
                    x, y = gpx + dx, gpy + dy
                    ok = (x >= 0) & (x < Wf) & (y >= 0) & (y < Hf)
                    idx = y[ok] * Wf + x[ok]; zz = gz[ok]; m = zz < zbuf[idx]
                    zbuf[idx[m]] = zz[m]; vid[idx[m]] = gsel[ok][m]
    return zbuf.reshape(Hf, Wf), vid.reshape(Hf, Wf), (pos, fw, rt, up, sc)


def toon_render(verts, normals, colors, group, cam, W, H, light_dir, spacing=0.005, ss=3,
                band_edges=(0.02, 0.42), shadow_tints=((0.62, 0.52, 0.66), (0.84, 0.78, 0.86)), light_tint=(1.0, 1.0, 1.0),
                outline=(2.0, 1.0), ink=(0.06, 0.04, 0.07), depth_jump=0.035, normal_jump=0.55, group_lines=True,
                bg=(0.93, 0.95, 0.98), smooth=1.6, line_smooth=0.5):
    """colors: (n,3) per-vertex colour. group: (n,) integer part id (lines are drawn where it changes). band_edges: ascending
    light thresholds on N.L, giving len+1 flat bands; shadow_tints[i] multiplies the colour in band i (band len = lit, no tint).
    outline = (silhouette width, inner line width) in output pixels. depth_jump is the relative depth step that counts as an
    edge, normal_jump the normal difference (1 - dot scaled).
    Two normal fields: `smooth` blurs hard for the colour bands, so a band edge follows the big form and not every bump;
    `line_smooth` blurs barely at all for the ink, so a lip line or a lid crease still draws. One field cannot do both."""
    zb, vid, _ = splat_buffers(verts, normals, cam, W, H, spacing, ss)
    hit = vid >= 0; Hf, Wf = hit.shape
    vi = np.where(hit, vid, 0)
    N = normals[vi].astype(float)
    for k in range(3): N[..., k] = ndimage.gaussian_filter(N[..., k] * hit, ss * smooth)
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    NL = normals[vi].astype(float)
    for k in range(3): NL[..., k] = ndimage.gaussian_filter(NL[..., k] * hit, ss * line_smooth)
    NL /= np.maximum(np.linalg.norm(NL, axis=2, keepdims=True), 1e-9)
    L = np.asarray(light_dir, float); L /= np.linalg.norm(L)
    lum = np.clip((N * L).sum(2), -1, 1)
    band = np.zeros(lum.shape, int)
    for e in band_edges: band += (lum > e)
    tints = [np.asarray(t, float) for t in shadow_tints] + [np.asarray(light_tint, float)]
    col = colors[vi].astype(float)
    tint = np.stack([np.where(band == i, tints[i][c], 0) for i in range(len(tints)) for c in range(3)], 0).reshape(len(tints), 3, Hf, Wf).sum(0).transpose(1, 2, 0)
    img = col * tint
    # edges
    z = np.where(hit, zb, np.nan); zf = np.where(hit, zb, 1e3)
    def edge_of(mask_fn):
        return mask_fn
    gz = np.zeros((Hf, Wf), bool); gn = np.zeros((Hf, Wf), bool); gg = np.zeros((Hf, Wf), bool); sil = np.zeros((Hf, Wf), bool)
    grp = group[vi]
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        a = (slice(max(dy, 0), None), slice(max(dx, 0), None) if dx >= 0 else slice(None, dx))
        b = (slice(None, Hf - dy if dy else None), slice(None, Wf - dx if dx > 0 else None) if dx >= 0 else slice(-dx, None))
        a = (slice(dy, Hf), slice(max(dx, 0), Wf + min(dx, 0)))
        b = (slice(0, Hf - dy), slice(max(-dx, 0), Wf - max(dx, 0)))
        ha, hb = hit[a], hit[b]
        both = ha & hb
        za, zb_ = zf[a], zf[b]
        rel = np.abs(za - zb_) / np.maximum(np.minimum(za, zb_), 1e-3)
        ed = both & (rel > depth_jump)
        nd = both & ((1 - (NL[a] * NL[b]).sum(2)) > (1 - np.cos(np.radians(60))) * (normal_jump / 0.55))
        sg = ha != hb
        gd = both & (grp[a] != grp[b]) if group_lines else np.zeros_like(both)
        for tgt, m in ((gz, ed), (gn, nd), (gg, gd), (sil, sg)):
            tgt[a] |= m; tgt[b] |= m
    inner = gz | gn | gg
    # bridge one-pixel gaps so a crease draws as a line and not as dashes
    inner = inner | (ndimage.uniform_filter(inner.astype(float), 3) > 0.3)
    def thick(m, w):
        w = w * ss
        if w <= 1: return m
        return ndimage.maximum_filter(m, footprint=np.hypot(*np.mgrid[-int(w // 2):int(w // 2) + 1, -int(w // 2):int(w // 2) + 1]) <= w / 2)
    # silhouette line is drawn outside the shape, inner lines on the nearer surface
    line = thick(sil, outline[0]) | (thick(inner, outline[1]) & hit)
    out = np.where(line[..., None], np.asarray(ink)[None, None], np.where(hit[..., None], img, np.asarray(bg)[None, None]))
    out = out.reshape(H, ss, W, ss, 3).mean((1, 3))
    return np.clip(out, 0, 1)


def _soft_single(verts, normals, colors, group, cam, W, H, light_dir=(0.55, -0.45, 0.80), spacing=0.005, ss=3,
                wrap=0.60, ambient=0.46, key=0.58, fill=0.16, fill_dir=(-0.75, 0.45, 0.20),
                sky=(0.60, 0.66, 0.78), ground=(0.62, 0.56, 0.50),
                ao=0.55, ao_scale=0.010, ao_radius=7.0, rim=0.0, rim_power=3.0, smooth=2.0,
                ink=0.0, ink_width=1.0, ink_color=(0.24, 0.19, 0.18),
                bg=(0.94, 0.93, 0.91), bg_bottom=None, spec=None, rough=None, refl=None, fres=5.0):
    """Soft shaded clay: smooth lighting gradient, no bands and no hard edges. Any mesh cloud with
    normals and per-vertex colour.
    Light is a hemisphere plus a wrapped key and a weak fill, so the surface turns from light to
    shadow gradually instead of stepping. Creases are darkened from the depth buffer (ao, ao_scale in
    world units, ao_radius in pixels), which is what keeps a mouth line or a lid readable without ink.
    rim adds a thin bright edge to lift the silhouette off the background. ink=0 draws no line at all;
    ink>0 mixes a thin contour in at that strength. smooth blurs the normal field for shading only."""
    zb, vid, _ = splat_buffers(verts, normals, cam, W, H, spacing, ss)
    hit = vid >= 0; Hf, Wf = hit.shape
    vi = np.where(hit, vid, 0)
    # The picture is built in single precision: every array here is one cell per output pixel, and at
    # twice the output size that is millions of cells each. float64 doubles all of them for no visible
    # difference, and the cost of that is what used to cap how many repeated copies a render could hold.
    _f = np.float32
    N = normals[vi].astype(_f)
    for k in range(3): N[..., k] = ndimage.gaussian_filter(N[..., k] * hit, ss * smooth)
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    L = np.asarray(light_dir, _f); L /= np.linalg.norm(L)
    F = np.asarray(fill_dir, _f); F /= np.linalg.norm(F)
    ndl = (N * L).sum(2)
    diff = np.clip((ndl + wrap) / (1.0 + wrap), 0, 1) ** 1.15
    ndf = np.clip((N * F).sum(2), 0, 1)
    hemi = np.clip(0.5 + 0.5 * N[..., 2], 0, 1)[..., None]
    ambc = np.asarray(ground, _f)[None, None] + (np.asarray(sky, _f) - np.asarray(ground, _f))[None, None] * hemi
    alb = colors[vi].astype(_f)
    shade = alb * (ambc * ambient + diff[..., None] * key + fill * ndf[..., None])
    # crease darkening: a pixel further from the camera than its neighbourhood sits in a hollow
    zf = np.where(hit, zb, np.nan)
    fillv = np.nanmax(zf) if np.isfinite(zf).any() else 0.0
    zz = np.where(hit, zb, fillv)
    zblur = ndimage.gaussian_filter(zz, ss * ao_radius)
    occ = np.clip((zz - zblur) / max(ao_scale, 1e-6), 0, 1) * ao
    shade *= (1.0 - occ)[..., None]
    if rim:
        pos, fw, rt, up, sc = _
        v = np.asarray(verts, np.float64) - pos
        d = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
        cosv = np.clip(-(N * d[vi].astype(_f)).sum(2), 0, 1)
        shade += (rim * (1.0 - cosv) ** rim_power)[..., None].astype(_f) * np.asarray(sky, _f)[None, None]
    if spec is not None:
        pos, fw, rt, up, sc = _
        v = np.asarray(verts, np.float64) - pos
        V = -v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
        Hv = L[None, None] + V[vi]
        Hv /= np.maximum(np.linalg.norm(Hv, axis=2, keepdims=True), 1e-9)
        sp = np.asarray(spec, float)
        sp = np.full(vi.shape, float(sp), _f) if sp.ndim == 0 else sp[vi].astype(_f)
        rg = np.asarray(rough, _f) if rough is not None else np.full(vi.shape, 0.35, _f)
        rg = np.full(vi.shape, float(rg), _f) if np.ndim(rg) == 0 else rg[vi].astype(_f)
        power = np.clip(2.0 / np.maximum(rg, 1e-3), 4.0, 400.0)
        shade = shade + (sp * np.clip((N * Hv).sum(2), 0, 1) ** power)[..., None].astype(_f) * np.asarray(sky, _f)[None, None]
    if refl is not None:
        # reflection: what the surface sees of a plain sky/ground environment, weighted by how oblique the
        # view is (fresnel). Two numbers, no map: this is what makes a polished surface read as polished.
        pos, fw, rt, up, sc = _
        v = np.asarray(verts, np.float64) - pos
        V = -v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
        Vn = V[vi].astype(_f)
        rv = np.asarray(refl, float)
        rv = np.full(vi.shape, float(rv), _f) if rv.ndim == 0 else rv[vi].astype(_f)
        R = 2.0 * (N * Vn).sum(2, keepdims=True) * N - Vn
        t = np.clip(0.5 + 0.5 * R[..., 2], 0, 1)[..., None]
        env = np.asarray(ground, _f)[None, None] + (np.asarray(sky, _f) - np.asarray(ground, _f))[None, None] * t.astype(_f)
        cosv = np.clip((N * Vn).sum(2), 0, 1)
        fv = np.asarray(fres, float)
        fv = np.full(vi.shape, float(fv), _f) if fv.ndim == 0 else fv[vi].astype(_f)
        fr = (1.0 - cosv) ** fv
        shade = shade * (1.0 - 0.35 * rv[..., None]) + (rv * (0.15 + 0.85 * fr))[..., None] * env
    out = shade
    if ink > 0:
        zj = np.zeros((Hf, Wf), bool); nj = np.zeros((Hf, Wf), bool); sj = np.zeros((Hf, Wf), bool)
        for dy, dx in ((0, 1), (1, 0)):
            a = (slice(dy, Hf), slice(max(dx, 0), Wf)); b = (slice(0, Hf - dy), slice(0, Wf - dx))
            both = hit[a] & hit[b]
            rel = np.abs(zz[a] - zz[b]) / np.maximum(np.minimum(zz[a], zz[b]), 1e-3)
            ed = both & (rel > 0.030); nd = both & ((1 - (N[a] * N[b]).sum(2)) > 0.55)
            sg = hit[a] != hit[b]
            for tgt, m in ((zj, ed), (nj, nd), (sj, sg)):
                tgt[a] |= m; tgt[b] |= m
        line = sj | zj | nj
        w = ink_width * ss
        if w > 1:
            line = ndimage.maximum_filter(line, footprint=np.hypot(*np.mgrid[-int(w // 2):int(w // 2) + 1,
                                                                     -int(w // 2):int(w // 2) + 1]) <= w / 2)
        a = (line & hit)[..., None] * float(ink)
        out = out * (1 - a) + np.asarray(ink_color, float)[None, None] * a
    bgc = np.asarray(bg, float)
    if bg_bottom is not None:
        t = np.linspace(0, 1, Hf)[:, None, None]
        back = bgc[None, None] * (1 - t) + np.asarray(bg_bottom, float)[None, None] * t
    else:
        back = bgc[None, None] * np.ones((Hf, Wf, 1))
    out = np.where(hit[..., None], out, back)
    out = out.reshape(H, ss, W, ss, 3).mean((1, 3))
    return np.clip(out, 0, 1)


def soft_render(verts, normals, colors, group, cam, W, H, light_dir=(0.55, -0.45, 0.80), spacing=0.005, ss=3,
                wrap=0.60, ambient=0.46, key=0.58, fill=0.16, fill_dir=(-0.75, 0.45, 0.20),
                sky=(0.60, 0.66, 0.78), ground=(0.62, 0.56, 0.50),
                ao=0.55, ao_scale=None, ao_radius=7.0, rim=0.0, rim_power=3.0, smooth=2.0,
                ink=0.0, ink_width=1.0, ink_color=(0.24, 0.19, 0.18),
                bg=(0.94, 0.93, 0.91), bg_bottom=None, spec=None, rough=None, refl=None, fres=5.0,
                layers=None):
    """Soft shaded clay, plus optional layers drawn over it with their own colour, specular and alpha.
    A layer is a dict: verts, normals, colors, and optionally alpha, spec, rough, spacing. Layers are
    composited far to near, each drawn with a NaN background so untouched pixels are known exactly; that
    is what lets a transparent part (glass, a window, a bottle) sit over an opaque one and still show it.
    ao_scale defaults to 3 per cent of the model's own size, so the same call suits a 200 mm head and a
    130 m tower without a per-subject number."""
    kw = dict(light_dir=light_dir, spacing=spacing, ss=ss, wrap=wrap, ambient=ambient, key=key, fill=fill,
              fill_dir=fill_dir, sky=sky, ground=ground, ao=ao, ao_scale=ao_scale, ao_radius=ao_radius,
              rim=rim, rim_power=rim_power, smooth=smooth, ink=ink, ink_width=ink_width,
              ink_color=ink_color, bg=bg, bg_bottom=bg_bottom)
    if ao_scale is None:
        ext = float(np.max(np.ptp(np.asarray(verts, float), axis=0)))
        kw['ao_scale'] = max(0.03 * ext, 1e-4)
    img = _soft_single(verts, normals, colors, group, cam, W, H, spec=spec, rough=rough, refl=refl, fres=fres, **kw)
    for L in (layers or []):
        if len(L['verts']) == 0:
            continue
        sub = _soft_single(np.asarray(L['verts'], float), np.asarray(L['normals'], float),
                           np.asarray(L['colors'], float), group, cam, W, H,
                           spec=L.get('spec'), rough=L.get('rough'), refl=L.get('refl'), fres=L.get('fres', 5.0),
                           **dict(kw, spacing=L.get('spacing', spacing), bg=(np.nan, np.nan, np.nan),
                                  bg_bottom=None))
        m = np.isfinite(sub).all(2)
        a = float(L.get('alpha', 0.4))
        img = np.where(m[..., None], img * (1.0 - a) + np.nan_to_num(sub) * a, img)
    return np.clip(img, 0, 1)


def paint_rings(verts, colors, mask, axis, rings, split=None, spot=None):
    """Colour by angle from an axis around each centre: rings = [(max angle in radians, colour), ...] ascending, the last should
    be large. A target, an eye, a flower head, a button. Centres are the mean of the masked vertices, one per side when `split`
    (a coordinate index) is given. spot = (angle offset up, radius in radians, colour) adds a small highlight dot."""
    out = colors.copy(); axis = np.asarray(axis, float); axis /= np.linalg.norm(axis)
    groups = [mask] if split is None else [mask & (verts[:, split] > 0), mask & (verts[:, split] <= 0)]
    for g in groups:
        if not g.any(): continue
        c = verts[g].mean(0); d = verts[g] - c
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        ang = np.arccos(np.clip(d @ axis, -1, 1))
        col = np.zeros((g.sum(), 3)); done = np.zeros(g.sum(), bool)
        for a, cl in rings:
            m = (ang <= a) & ~done; col[m] = cl; done |= m
        if spot is not None:
            up = np.array([0, 0, 1.0]); up = up - axis * (up @ axis); up /= np.linalg.norm(up)
            sdir = np.cos(spot[0]) * axis + np.sin(spot[0]) * up
            m = np.arccos(np.clip(d @ sdir, -1, 1)) < spot[1]; col[m] = spot[2]
        out[g] = col
    return out


def paint_curves(verts, normals, colors, mask, polylines, width, color, proj_dir=(1, 0, 0), facing=0.2):
    """Decal lines: paint vertices whose position, flattened along proj_dir, lies within `width` of a polyline. Polylines are
    lists of 3D points (the component along proj_dir is ignored); only vertices facing proj_dir are painted, so a line on the
    front does not show through the back. Eyebrows, mouth, seams, stripes, whisker marks, hatching."""
    out = colors.copy(); d = np.asarray(proj_dir, float); d /= np.linalg.norm(d)
    idx = np.nonzero(mask & ((normals @ d) > facing))[0]
    P = verts[idx] - np.outer(verts[idx] @ d, d)
    hit = np.zeros(len(idx), bool)
    for pl in polylines:
        pl = np.asarray(pl, float); pl = pl - np.outer(pl @ d, d)
        for a, b in zip(pl[:-1], pl[1:]):
            ab = b - a; t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
            hit |= np.linalg.norm(P - (a + t[:, None] * ab), axis=1) < width
    out[idx[hit]] = color
    return out


def paint_box(verts, colors, mask, lo, hi, color, soft=0.0):
    """Colour every masked vertex inside an axis box (use None for open sides). Panels, collars, stripes, bands."""
    m = mask.copy()
    for k in range(3):
        if lo[k] is not None: m &= verts[:, k] >= lo[k]
        if hi[k] is not None: m &= verts[:, k] <= hi[k]
    out = colors.copy(); out[m] = color
    return out


def paint_gradient(verts, colors, mask, axis, v0, v1, c0, c1):
    """Blend the colour along an axis between two values: roots to tips, base to top, near to far."""
    t = np.clip((verts @ np.asarray(axis, float) - v0) / (v1 - v0), 0, 1)[:, None]
    out = colors.copy(); out[mask] = (np.asarray(c0)[None] * (1 - t) + np.asarray(c1)[None] * t)[mask]
    return out


def apply_paint(verts, normals, colors, group_of, rules):
    """Run a list of paint rules (dicts with kind = rings | curves | box | gradient and an `object`), in order. group_of maps an
    object name to a boolean mask over verts. All parameters are data."""
    for r in rules:
        mask = group_of(r['object']); k = r['kind']
        if k == 'rings': colors = paint_rings(verts, colors, mask, r['axis'], r['rings'], r.get('split'), r.get('spot'))
        elif k == 'curves': colors = paint_curves(verts, normals, colors, mask, r['polylines'], r['width'], r['color'], r.get('proj_dir', (1, 0, 0)))
        elif k == 'box': colors = paint_box(verts, colors, mask, r['lo'], r['hi'], r['color'])
        elif k == 'fn': colors = r['fn'](verts, normals, colors, mask)
        elif k == 'gradient': colors = paint_gradient(verts, colors, mask, r['axis'], r['v0'], r['v1'], r['c0'], r['c1'])
    return colors
