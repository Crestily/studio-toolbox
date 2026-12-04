"""core16: stylised (non-photo) drawing. General: any mesh cloud with normals and per-vertex colour.
  splat_buffers(...)  depth, normal, vertex-id buffers from a vertex cloud (depth-tested round splats, per-vertex radius)
  toon_render(...)    flat colour with N hard light bands (cel ramp), per-vertex colour, tinted shadow, ink outline
                      from depth jumps, normal jumps and colour/material changes, with separate widths for the outer
                      silhouette and inner lines. Numbers only: bands, band edges, shadow tint, line widths, thresholds."""
import numpy as np
from scipy import ndimage
from core12 import _cam


def splat_buffers(verts, normals, cam, W, H, spacing=0.005, ss=2):
    pos, fw, rt, up, sc = _cam(W, H, cam['pos'], cam['target'], cam['fov'])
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
    zbuf = np.full(Hf * Wf, np.inf); vid = np.full(Hf * Wf, -1, np.int64)
    for rr in np.unique(rv):
        g = rv == rr; gpx, gpy, gz, gsel = px[g], py[g], z[g], sel[g]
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
        elif k == 'gradient': colors = paint_gradient(verts, colors, mask, r['axis'], r['v0'], r['v1'], r['c0'], r['c1'])
    return colors
