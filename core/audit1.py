"""A MESH AUDIT THAT TAKES ANY V/F PAIR. Repair lists, not opinions.

Every body in this toolbox has to answer the same five questions before anyone argues about its shape, because a
body that is not closed, or that carries zero-area triangles, can fail a view for reasons that are not the shape:

  boundary edges          edges used by exactly one face  -> the surface has holes or open rims
  non-manifold edges      edges used by more than two     -> the surface is not a surface there
  degenerate triangles    zero-area faces (or a repeated vertex index)
  connected components    face groups joined through shared vertices, with face counts and bboxes
  Euler characteristic    V - E + F per component (2 for a closed genus-0 solid)

Nothing here knows what a bird is. Use it on a boolean result, a building, a horse, or a feather.

  python3 core/audit1.py scenes/eagle.py        audit a scene's V/F and every extra part
  from audit1 import audit; audit(V, F)         in code
"""
import sys
import numpy as np


def _edges(F):
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    E = np.sort(E, axis=1)
    u, c = np.unique(E, axis=0, return_counts=True)
    return u, c


def _components(nv, F):
    """Face groups joined through shared vertices. scipy if present, else a union-find."""
    try:
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        r = np.concatenate([F[:, 0], F[:, 1], F[:, 2]])
        c = np.concatenate([F[:, 1], F[:, 2], F[:, 0]])
        g = coo_matrix((np.ones(len(r)), (r, c)), shape=(nv, nv))
        n, lab = connected_components(g, directed=False)
        fl = lab[F[:, 0]]
        return [np.where(fl == k)[0] for k in range(n) if (fl == k).any()]
    except Exception:
        par = np.arange(nv)

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for a, b, c2 in F:
            ra, rb, rc = find(a), find(b), find(c2)
            par[rb] = ra
            par[find(rc)] = ra
        lab = np.array([find(i) for i in range(nv)])
        fl = lab[F[:, 0]]
        return [np.where(fl == k)[0] for k in np.unique(fl)]


def audit(V, F, name='mesh', quiet=False):
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    if len(F) == 0:
        out = dict(name=name, verts=len(V), faces=0, boundary=0, nonmanifold=0, degenerate=0, components=0, closed=False)
        if not quiet:
            print('  %-22s EMPTY (no faces)' % name)
        return out
    E, C = _edges(F)
    boundary = int((C == 1).sum())
    nonmanifold = int((C > 2).sum())
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    degen = int((area <= 1e-14).sum())
    # BOUNDARY LOOPS: a boundary edge count says how many edges are open; the loop count says how many HOLES there
    # are, which is what decides whether it is one rim or twenty pinpricks.
    holes, loop_sizes = [], []
    if boundary:
        BE = E[C == 1]
        nv = len(V)
        par = np.arange(nv)

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for a, b in BE:
            par[find(b)] = find(a)
        lab = np.array([find(a) for a in BE[:, 0]])
        for k in np.unique(lab):
            loop_sizes.append(int((lab == k).sum()))
        holes = loop_sizes
    comps = _components(len(V), F)
    if not quiet:
        print('  %-22s %6d V %6d F | boundary %4d | non-manifold %3d | degenerate %4d | components %3d'
              % (name, len(V), len(F), boundary, nonmanifold, degen, len(comps)))
        if boundary:
            print('    %d boundary loop(s), sizes %s' % (len(loop_sizes), sorted(loop_sizes, reverse=True)[:12]))
        for i, fc in enumerate(comps):
            vs = np.unique(F[fc].ravel())
            lo, hi = V[vs].min(0), V[vs].max(0)
            Ee, Cc = _edges(F[fc])
            chi = len(vs) - len(Ee) + len(fc)
            print('    comp %2d  %6d F %6d V  chi %+4d  bbox %.3f x %.3f x %.3f m  at (%+.3f, %+.3f, %+.3f)'
                  % (i, len(fc), len(vs), chi, hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], *lo))
    return dict(name=name, verts=len(V), faces=len(F), boundary=boundary, nonmanifold=nonmanifold,
                degenerate=degen, components=len(comps), holes=len(holes),
                closed=(boundary == 0 and nonmanifold == 0))


def main():
    scene = sys.argv[1] if len(sys.argv) > 1 else 'scenes/eagle.py'
    import importlib.util
    spec = importlib.util.spec_from_file_location('scened', scene)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    print('AUDIT %s' % scene)
    r = audit(m.V, m.F, 'body')
    tot = dict(boundary=r['boundary'], nonmanifold=r['nonmanifold'], degenerate=r['degenerate'])
    parts = getattr(m, 'EXTRA_PARTS', None) or []
    for i, (P, Q) in enumerate(parts):
        rp = audit(P, Q, 'part %d' % i)
        for k in tot:
            tot[k] += rp[k]
    print('  %-22s %d parts audited' % ('parts', len(parts)))
    print('  GATE boundary edges %d (limit 0) | non-manifold edges %d (limit 0) | degenerate triangles %d (limit 0)'
          % (tot['boundary'], tot['nonmanifold'], tot['degenerate']))
    return 0 if (tot['boundary'] == 0 and tot['nonmanifold'] == 0 and tot['degenerate'] == 0) else 1


if __name__ == '__main__':
    sys.exit(main())
