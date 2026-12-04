"""Hybrid: thick parts as fields that blend, thin or crisp parts as mesh-space sweeps, one merged mesh with owner ids.

    h = hybrid(thick=[(field, k), ...], thin=[sweep_spec, ...], h=0.008)
    h.V, h.F            one triangle mesh
    h.owner             per-vertex part index: thick parts first (by nearest field), then thin parts in order
    h.names             part names, same order
    h.parts(colors, ...)   PARTS list for scripts/render2.py (colour from the owner array, no world-space rules)
    h.meshes()             MESHES dict for scripts/mesh_scene.py (one direct mesh per thin part, one for the fused body)

A thin spec is a dict: ctrl, section (core41 section(u) -> w, h, n, dx, dy), up, and optionally ds, n, name, root.
JOIN RULE (the craft): a thin part grows out of a blended body. Its root cap must sit INSIDE the fused body so no seam,
no flat disc, no gap shows. root='start'|'end'|'both'|None says which end meets the body. embed_root() slides that end
back along the path tangent until every vertex of the root ring is deeper than `margin` inside the fused body, then
re-cuts the sweep. If the ring cannot be buried within `max_len` the call reports it instead of leaving a visible cap.
Numbers only; no object knowledge. Mirror a part with surf1.mirror.
"""
import numpy as np
from scipy.spatial import cKDTree
import core41 as C
import surf1 as S


def sweep_part(ctrl, section, up=(0, 0, 1), ds=0.01, n=64, max_stations=90, rings=False):
    """Mesh-space sweep matching core41.sweep_field's frames and section; closed solid with flat end caps."""
    c = np.asarray(ctrl, float)
    P = C.spline(c, ds) if len(c) > 2 else C._resample(c, ds)[0]
    u = np.linspace(0, 1, len(P)); w, h, ne, dx, dy = C._sect(section, u)
    w = np.maximum(w, 1e-5); h = np.maximum(h, 1e-5); T, B, N = C._frames(P, up)
    step = max(1, len(P) // max_stations); idx = np.r_[np.arange(0, len(P) - 1, step), len(P) - 1]
    t = np.linspace(0, 2 * np.pi, n, endpoint=False); co, si = np.cos(t), np.sin(t)
    outl = np.stack([np.stack([dx[i] + w[i] * np.sign(co) * np.abs(co) ** (2 / ne[i]),
                               dy[i] + h[i] * np.sign(si) * np.abs(si) ** (2 / ne[i])], 1) for i in idx])
    V, F = S.ring_loft(P[idx], B[idx], N[idx], outl, samples=1, caps='both')
    if not rings: return V, F
    ring = lambda k: P[idx[k]] + outl[k][:, 0:1] * B[idx[k]] + outl[k][:, 1:2] * N[idx[k]]
    return V, F, (ring(0), ring(-1))


def _extend(ctrl, end, length):
    c = np.array(ctrl, float); d = c[0] - c[1] if end == 0 else c[-1] - c[-2]; d = d / max(np.linalg.norm(d), 1e-12)
    return np.vstack([c[0] + d * length, c]) if end == 0 else np.vstack([c, c[-1] + d * length])


def embed_root(spec, body, margin=0.004, step=0.01, max_len=0.12, n=64):
    """Return (V, F, info): spec's sweep with each root end buried in `body` (distance function, negative inside).
    The root end slides back along its tangent, holding the end section, until every root-ring vertex is deeper than
    `margin` inside. info['buried'] is False if max_len was not enough (report it, do not hide it)."""
    ctrl = np.asarray(spec['ctrl'], float); sec = spec['section']; up = spec.get('up', (0, 0, 1)); ds = spec.get('ds', 0.01)
    roots = {'start': (0,), 'end': (1,), 'both': (0, 1), None: ()}[spec.get('root')]
    added = {0: 0.0, 1: 0.0}; ok = True
    for e in roots:
        while True:
            V, F, rg = _sweep_hold(ctrl, sec, up, ds, n, added)
            if body(rg[e]).max() < -margin: break
            if added[e] >= max_len: ok = False; break
            added[e] += step
    V, F, rg = _sweep_hold(ctrl, sec, up, ds, n, added)
    return V, F, dict(buried=ok, root_depth={('start', 'end')[k]: float(v) for k, v in added.items()})


def _sweep_hold(ctrl, section, up, ds, n, added):
    """sweep_part with the path extended by added[0] at the start and added[1] at the end, end sections held constant."""
    c = np.asarray(ctrl, float)
    if added[0] > 0: c = _extend(c, 0, added[0])
    if added[1] > 0: c = _extend(c, 1, added[1])
    if added[0] == 0 and added[1] == 0: return sweep_part(c, section, up, ds, n, rings=True)
    Lt = np.linalg.norm(np.diff(C.spline(c, ds), axis=0), axis=1).sum(); a = added[0] / Lt; b = 1 - added[1] / Lt
    sec2 = lambda u: section(np.clip((np.asarray(u, float) - a) / max(b - a, 1e-9), 0, 1))
    return sweep_part(c, sec2, up, ds, n, rings=True)


class Hybrid:
    pass


def hybrid(thick, thin, h=0.008, coarse=4, names=None, thick_names=None, margin=0.004, n=64, fuse_fn=None):
    """thick: [(field, k)] fused with core41.fuse (or fuse_fn / adapt1.fuse_adaptive wrapper). thin: [spec dict]."""
    fuse_fn = fuse_fn or C.fuse
    fields = [f for f, _ in thick]; ks = [k for _, k in thick]
    Vb, Fb = fuse_fn(fields, k=ks, h=h, coarse=coarse)
    own_b = np.argmin(np.stack([f(Vb) for f in fields], 0), 0)                 # owner of a fused vertex = nearest field
    body = lambda P: np.min(np.stack([f(P) for f in fields], 0), 0)
    # inside the *fused* body is what matters; use the mesh itself via its fields' smooth-min (fields alone are conservative)
    parts = [(Vb, Fb)]; infos = []; owners = [own_b]; nm = list(thick_names or ['thick%d' % i for i in range(len(fields))])
    nm_thin = []
    for j, sp in enumerate(thin):
        V, F, info = embed_root(sp, body, margin=margin, n=n) if sp.get('root') else (*sweep_part(sp['ctrl'], sp['section'], sp.get('up', (0, 0, 1)), sp.get('ds', 0.01), n), dict(buried=True, root_depth={}))
        parts.append((V, F)); infos.append(info); owners.append(np.full(len(V), len(fields) + j)); nm_thin.append(sp.get('name', 'thin%d' % j))
    out = Hybrid(); out.V, out.F, _, _ = S.merge_owned(parts); out.owner = np.concatenate(owners)
    out.names = nm + nm_thin; out.info = infos; out.n_thick_parts = len(fields)
    out.body = (Vb, Fb); out.thin_meshes = parts[1:]; out.field_count = len(fields)
    out.parts = lambda colors, rough=0.85, metal=0.0, spacing=None, **kw: _as_parts(out, colors, rough, metal, spacing or h * 1.1, **kw)
    out.meshes = lambda: _as_meshes(out)
    return out


def _normals(V, F): return S.normals(V, F)


def _as_parts(hy, colors, rough, metal, spacing, **kw):
    """One PARTS entry for render2: colours looked up from the owner array. colors: {part name or index: (r,g,b)}, 'default' key ok."""
    col = np.array([colors.get(nm, colors.get(i, colors.get('default', (0.7, 0.7, 0.7)))) for i, nm in enumerate(hy.names)], float)
    V = hy.V; return [dict(verts=V, normals=_normals(V, hy.F), colors=col[hy.owner], rough=rough, metal=metal, spacing=spacing, **kw)]


def _as_meshes(hy):
    """MESHES dict for mesh_scene: the fused body, then each thin part by name."""
    d = {'body': hy.body}
    for nm, m in zip(hy.names[hy.field_count:], hy.thin_meshes): d[nm] = (m[0], S.tri(m[1]))
    return d
