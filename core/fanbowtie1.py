"""BOWTIE test: a closed, edge-manifold body can still fail to be a solid.

Boundary-edge count 0 and non-manifold-edge count 0 are EDGE tests. A vertex where two or more
face fans meet at a single point passes both: every edge still has exactly two faces, and the
surface still closes, but a neighbourhood of that vertex is two cones joined at their apex, not a
disc. Nothing that counts edges can see it, and chi cannot either (the vertex and its fans are
each counted once, so chi is unchanged by the merge). The test is FAN CONNECTIVITY AT EVERY VERTEX:
take the faces incident to a vertex, join two of them when they share an edge that contains that
vertex, and count the components. A manifold vertex has exactly one; more than one is a bowtie.

Run from the repo root: python3 core/fanbowtie1.py
"""
import sys
import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np


def edge_keys(F):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    uk, inv = np.unique(np.sort(e, axis=1), axis=0, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(uk))
    return uk, cnt, inv.reshape(3, -1).T          # eid per face, three columns (v0v1, v1v2, v2v0)


def fans(V, F):
    """Return (fan_count_per_vertex, list of bowtie vertex ids).

    THE UNION-FIND MUST BE PER VERTEX. A global union-find over all faces, then counting roots per
    vertex, is WRONG: two faces in different fans at v can be joined through a path elsewhere in the
    mesh, so the two fans read as one. That version reported 0 bowties on a mesh that has 4, and its
    own selftest caught it. Each vertex gets its own union-find over only the faces incident to it.
    """
    F = np.asarray(F, np.int64)
    nV = int(F.max()) + 1
    nfan = np.zeros(nV, np.int64)
    # faces incident to each vertex, as a flat CSR-like structure
    order = np.argsort(F.ravel(), kind='stable')
    vids = F.ravel()[order]
    fid = (order // 3)
    # boundaries of each vertex's block
    brk = np.searchsorted(vids, np.arange(nV + 1))
    bad = []
    for v in range(nV):
        fl = fid[brk[v]:brk[v + 1]]
        k = len(fl)
        if k == 0:
            continue
        if k == 1:
            nfan[v] = 1
            continue
        par = list(range(k))

        def find(x):
            while par[x] != x:
                par[x] = par[par[x]]
                x = par[x]
            return x

        # group the faces by the edge at v that they contain
        groups = {}
        for i, f in enumerate(fl):
            tri = F[f]
            for a in range(3):
                if tri[a] == v:
                    for b in ((a + 1) % 3, (a + 2) % 3):
                        e = (v, tri[b]) if v < tri[b] else (tri[b], v)
                        groups.setdefault(e, []).append(i)
        for g in groups.values():
            for i in g[1:]:
                ra, rb = find(g[0]), find(i)
                if ra != rb:
                    par[rb] = ra
        n = len({find(i) for i in range(k)})
        nfan[v] = n
        if n > 1:
            bad.append(int(v))
    return nfan, sorted(bad)


def signed_volume(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def report(name, V, F, h=0.013):
    V = np.asarray(V, float)
    F = np.asarray(F, np.int64)
    uk, cnt, eid = edge_keys(F)
    bnd = int((cnt == 1).sum())
    nm = int((cnt > 2).sum())
    chi = len(V) - len(uk) + len(F)
    vol = signed_volume(V, F)
    nfan, bad = fans(V, F)
    print('%-14s V %6d F %6d  boundary %d  non-manifold-edge %d  chi %+d  signed volume %12.3f mm3'
          % (name, len(V), len(F), bnd, nm, chi, vol * 1e9))
    print('               edge tests say %s; vertex fans say %s'
          % ('manifold' if (bnd == 0 and nm == 0) else 'NOT manifold',
             'solid' if not bad else 'NOT A SOLID at %d vertices' % len(bad)))
    for v in bad:
        print('               bowtie vertex %6d at (%.4f, %.4f, %.4f)  fans %d  incident faces %d'
              % (v, V[v, 0], V[v, 1], V[v, 2], nfan[v], int((F == v).any(1).sum())))
    return dict(name=name, V=len(V), F=len(F), bnd=bnd, nm=nm, chi=chi, vol=vol,
                bowties=[(int(v), tuple(float(x) for x in V[v]), int(nfan[v])) for v in bad])


# ---------------------------------------------------------------- the test's own validation
def _selftest():
    """A known bowtie and a known solid, before either number is trusted.

    The first version of this selftest put the second tetrahedron at vertices 4-7, so the two solids
    shared NOTHING and the test passed a broken detector. The second tetrahedron must reuse vertex 0.
    """
    t1 = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.], [0., 0., 1.]])
    F1 = np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])
    t2 = np.array([[-1., 0., 0.], [0., -1., 0.], [0., 0., -1.]])
    V = np.vstack([t1, t2])                      # vertex 0 shared by both tetrahedra
    F2 = np.array([[0, 4, 5], [0, 5, 6], [0, 6, 4], [4, 5, 6]])
    F = np.vstack([F1, F2])
    uk, cnt, _ = edge_keys(F)
    nfan, bad = fans(V, F)
    print('SELFTEST two tetrahedra at one vertex: boundary %d, non-manifold-edge %d, chi %+d'
          % (int((cnt == 1).sum()), int((cnt > 2).sum()), len(V) - len(uk) + len(F)))
    print('SELFTEST bowtie vertices %s, fans at vertex 0 = %d -> %s'
          % (bad, nfan[0], 'PASS' if (bad == [0] and nfan[0] == 2) else 'FAIL'))
    nfan1, bad1 = fans(t1, F1)
    print('SELFTEST single tetrahedron: bowties %s -> %s' % (bad1, 'PASS' if not bad1 else 'FAIL'))
    return bad == [0] and nfan[0] == 2 and not bad1


if __name__ == '__main__':
    if os.environ.get('SELFTEST'):
        raise SystemExit(0 if _selftest() else 1)
    import scenes.eagle as E
    h = float(os.environ.get('EH', '0.013'))
    parts = [('body', E.V, E.F)] + [('part%d' % i, V, F) for i, (V, F) in enumerate(E.EXTRA_PARTS)]
    print('h %.3f mm; cell %.4g m' % (h * 1e3, h))
    tot = 0
    for name, V, F in parts:
        r = report(name, V, F, h)
        tot += len(r['bowties'])
    print('TOTAL bowtie vertices over %d parts: %d' % (len(parts), tot))
