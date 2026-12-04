"""core14: fine and thin detail. One capability under hair, fingers, eyelids, ears, leaves, fabric edges, grass:
make very small, very thin, well rounded geometry, and draw it cleanly.
  thin_shell(f, offset, thickness)        a wall of given thickness at an offset from any field
  round_cut(f, normal, offset, r)         cut by a plane with a rounded edge of radius r (a lid margin, a leaf edge, a cuff)
  rounded(f, r)                           inflate a field built r smaller: every edge gets radius r
  extract_local(field, lo, hi, h)         mesh only a small box at a fine cell size (adaptive resolution)
  mesh_thickness / check_thin             wall thickness at every vertex, flag walls under min or over max
  curve_guides(points, steps)             a smooth guide curve through explicit points (a finger, a stem, a wire)
  strands_to_cloud(..., tip=)             tube or ribbon with a round tip (core13)
  render_fine                             supersampled draw with a coverage estimate for features under a pixel
Nothing here names a subject."""
import numpy as np
from core12 import mesh_extract, mesh_normals, _eval_chunks, mesh_render
from core8 import smax_safe


def thin_shell(f, offset, thickness):
    """Distance field of a wall `thickness` thick whose middle sits `offset` from the surface of f."""
    return lambda P: np.abs(f(P) - offset) - 0.5 * thickness


def round_cut(f, normal, offset, r):
    """Keep f where n.p < offset, with the cut edge rounded by radius r (smooth max, never overestimates distance)."""
    n = np.asarray(normal, float); n = n / np.linalg.norm(n)
    return lambda P: smax_safe(f(P), P @ n - offset, r)


def rounded(f_shrunk, r):
    """A field built r smaller on every side, inflated by r: sharp edges and tips become radius r."""
    return lambda P: f_shrunk(P) - r


def extract_local(field, lo, hi, h, **kw):
    """Fine mesh inside a small box only. Cheap because cells outside the surface are never refined."""
    return mesh_extract(field, tuple(lo), tuple(hi), h=h, **kw)


def mesh_thickness(verts, normals, field, max_t=0.03, step=0.0005):
    """Wall thickness at each vertex: march inward along -normal until the field turns positive again (the far wall)."""
    n = len(verts); t = np.full(n, max_t); alive = np.ones(n, bool); s = 2 * step
    while s < max_t and alive.any():
        idx = np.nonzero(alive)[0]
        v = _eval_chunks(field, verts[idx] - normals[idx] * s)
        hit = v > 0
        t[idx[hit]] = s; alive[idx[hit]] = False
        s += step
    return t


def check_thin(verts, normals, field, min_wall=0.001, max_wall=0.02):
    t = mesh_thickness(verts, normals, field, max_t=max_wall * 1.5)
    return {'min_mm': float(t.min() * 1000), 'under_min': int((t < min_wall).sum()), 'over_max': int((t > max_wall).sum()),
            'median_mm': float(np.median(t) * 1000)}


def curve_guides(points, steps=12):
    """Catmull-Rom curve through explicit points, resampled to steps+1 points. points: (m, 3) or a list of such."""
    P = np.asarray(points, float)
    if P.ndim == 2: P = P[None]
    out = []
    for c in P:
        pad = np.vstack([2 * c[0] - c[1], c, 2 * c[-1] - c[-2]])
        u = np.linspace(0, len(c) - 1, steps + 1); i = np.minimum(u.astype(int), len(c) - 2); t = (u - i)[:, None]
        p0, p1, p2, p3 = pad[i], pad[i + 1], pad[i + 2], pad[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.stack(out)


def render_fine(verts, normals, cam, W, H, lights, ss=4, **kw):
    """Supersampled mesh render: features thinner than a pixel are averaged over ss*ss sub-samples, so they fade to a
    soft line instead of dropping out or shimmering."""
    return mesh_render(verts, normals, cam, W, H, lights, ss=ss, **kw)
