"""closure_ray: is this surface closed? Answered by edge parity and ray parity, never by a render.

A render answers what something looks like; closure answers what it is. A renderer that draws what lies behind the
near sheet, or a splat pass without occlusion, will show a "hole" that is not a hole (measured: the offset scene's
axial views, resolved here) and will hide a pinhole that is one. These two tests cannot be argued with:

  edge_parity(V, F)      every edge of a closed sheet is shared by exactly two faces. Any other count is a boundary
                         or a non-manifold junction.
  ray_parity(V, F, n)    from far outside, a ray crossing a closed sheet crosses it an even number of times. An odd
                         count means the ray entered and never left: a hole, a missing cap, an open seam.

Both are renderer independent and cheap. Handover: the toolbox builder owns formcheck1, so this lives here as the
function to lift in, next to duplicate_triples and coincident_triangles.

Usage: python3 scripts/closure_ray.py renders/form1/offset.npz
"""
import sys
import numpy as np


def edge_parity(V, F):
    """Per-component edge sharing counts. Returns a list of dicts: component, faces, edges, not_two (count != 2)."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    out = []
    if not len(F):
        return out
    # label faces into components by shared edges
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    uniq, inv = np.unique(e, axis=0, return_inverse=True)
    lab = -np.ones(len(F), int)
    comp = 0
    # union-find over faces through shared edges
    parent = np.arange(len(F))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    order = np.argsort(inv, kind='stable')
    inv_s = inv[order]
    face_of_edge = order
    start = 0
    for i in range(1, len(inv_s) + 1):
        if i == len(inv_s) or inv_s[i] != inv_s[start]:
            fs = face_of_edge[start:i] % len(F)
            r0 = find(fs[0])
            for g in fs[1:]:
                rg = find(g)
                if rg != r0:
                    parent[rg] = r0
            start = i
    roots = np.array([find(i) for i in range(len(F))])
    for r in np.unique(roots):
        m = roots == r
        ee = np.sort(np.concatenate([F[m][:, [0, 1]], F[m][:, [1, 2]], F[m][:, [2, 0]]]), axis=1)
        _, cnt = np.unique(ee, axis=0, return_counts=True)
        out.append({'component': int(comp), 'faces': int(m.sum()), 'edges': int(len(cnt)),
                    'not_two': int((cnt != 2).sum())})
        comp += 1
    return out


def ray_parity(V, F, n=400, seed=0, centre=None):
    """Count rays from far outside whose crossing count is odd. 0 means closed. Uses every face given."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    e1, e2 = B - A, C - A
    if centre is None:
        centre = V[F.reshape(-1)].mean(0)
    L = float(np.linalg.norm(V.max(0) - V.min(0)))
    rng = np.random.default_rng(seed)
    odd = 0
    for _ in range(n):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        o = centre + d * 2.0 * L
        h = np.cross(-d, e2)
        a = (e1 * h).sum(1)
        ok = np.abs(a) > 1e-14
        f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
        s = o - A
        u = f * (s * h).sum(1)
        q = np.cross(s, e1)
        v = f * (q @ -d)
        t = f * (q * e2).sum(1)
        m = ok & (u >= 0) & (u <= 1) & (v >= 0) & (u + v <= 1) & (t > 0)
        odd += (int(m.sum()) % 2 == 1)
    return odd, n


def closure(V, F, n=400, seed=0):
    """Both tests in one call: {'edge': [...], 'odd_rays': int, 'n_rays': int, 'closed': bool}."""
    ep = edge_parity(V, F)
    odd, tot = ray_parity(V, F, n=n, seed=seed)
    return {'edge': ep, 'odd_rays': odd, 'n_rays': tot,
            'closed': bool(all(e['not_two'] == 0 for e in ep) and odd == 0)}


if __name__ == '__main__':
    d = np.load(sys.argv[1])
    r = closure(d['V'], d['F'])
    for e in r['edge']:
        print('component %d: %d faces, %d edges, %d edges not shared by exactly two faces'
              % (e['component'], e['faces'], e['edges'], e['not_two']))
    print('ray parity: %d/%d odd rays' % (r['odd_rays'], r['n_rays']))
    print('CLOSED' if r['closed'] else 'NOT CLOSED')
