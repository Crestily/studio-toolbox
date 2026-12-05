"""Plane cut with a capped section face - a reference implementation for notes/toolbox-request-plane-cut.md.

A per-triangle keep/drop test is not a cut: it leaves a ragged perforated boundary and cannot produce a section face.
This cuts triangles AT the plane, creates new vertices on the crossing edges, chains those seam edges into closed loops,
and fans a cap over each loop, so the result is a closed solid whose new face is the section.

General, not stair-specific: nothing here knows what a stair is. The only inputs are a mesh and a plane.

How the seam is found (this is the part the first attempts got wrong):
  * a triangle that crosses the plane is clipped at the plane, and its in-plane edge is recorded as a DIRECTED edge in
    the winding order of the kept polygon - so no tolerance-based graph search is needed to walk the loop;
  * the cap uses the reversed loop, which is what closes the surface (the kept surface traverses the seam one way, the
    cap the other);
  * cap vertices are the same indices the clipped triangles use (matched by coordinate, not duplicated), so `check()`
    can verify closure by index;
  * the reported edge count is taken after dropping collinear points, because a faceted wall crossed by a plane gives
    two collinear segments per facet - the raw seam is 48 edges for a 24-gon section, the true cross-section is 24.
"""
import numpy as np


def _clip_tri(p, d):
    """Clip one triangle to d <= 0, keeping the polygon in the triangle's own winding order.

    Returns (polygon vertices, [q0, q1]) where q0 -> q1 is the in-plane edge **in the polygon's own direction**.

    The direction is read off the polygon, not off the order the crossing points were created: when one vertex is
    outside and two are inside, the two crossing points end up adjacent through the polygon's CLOSING edge, so their
    creation order is the reverse of their order along the boundary. Taking the creation order made the seam graph
    inconsistent - two seams leaving one corner and none arriving - which is what broke the loops.
    """
    out, flag = [], []
    for k in range(3):
        a, b = p[k], p[(k + 1) % 3]
        da, db = d[k], d[(k + 1) % 3]
        if da <= 0.0:
            out.append(a)
            flag.append(False)
        if (da < 0.0 < db) or (db < 0.0 < da):
            t = da / (da - db)
            out.append(a + t * (b - a))
            flag.append(True)
    if not out:
        return np.zeros((0, 3)), []
    P = np.array(out)
    idx = [i for i, f in enumerate(flag) if f]
    if len(idx) != 2:
        return P, []
    m = len(P)
    i, j = idx
    if (j - i) % m == 1:
        return P, [P[i], P[j]]
    if (i - j) % m == 1:
        return P, [P[j], P[i]]
    return P, []


def _drop_collinear(L, eps=1e-9):
    """Drop points lying on the straight line between their neighbours (count only, never for capping)."""
    if len(L) < 4:
        return L
    keep, m = [], len(L)
    for i in range(m):
        a, b, c = L[(i - 1) % m], L[i], L[(i + 1) % m]
        u, v = b - a, c - b
        cr = np.linalg.norm(np.cross(u, v))
        if cr > eps * max(np.linalg.norm(u) * np.linalg.norm(v), 1e-30):
            keep.append(b)
    return np.array(keep) if len(keep) >= 3 else L


def _chain(seam):
    """Walk directed seam edges head-to-tail into loops, tracking used EDGES (not nodes).

    A pinch (a node with two outgoing seam edges) is reported rather than hidden: it is a real feature of the section,
    and the count of loops would be wrong if it were silently merged.
    """
    loops, used_edges, open_walks, pinches = [], set(), 0, 0
    total = sum(len(v) for v in seam.values())
    for s0 in seam:
        if not any((s0, q) not in used_edges for q in seam[s0]):
            continue
        loop, cur, ok = [s0], s0, False
        for _ in range(total + 2):
            outs = [q for q in seam.get(cur, []) if (cur, q) not in used_edges]
            if not outs:
                break
            if len(outs) > 1:
                pinches += 1
            nxt = outs[0]
            used_edges.add((cur, nxt))
            if nxt == s0:
                ok = True
                break
            loop.append(nxt)
            cur = nxt
        if ok and len(loop) >= 3:
            loops.append(loop)
        else:
            open_walks += 1
    return loops, open_walks, pinches


def cut(V, F, point, normal, want_cap=True, tol=1e-6):
    """Keep the side where (x - point) . n <= 0; cut the crossing triangles and cap the section with normal +n."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    n = np.asarray(normal, float)
    n = n / np.linalg.norm(n)
    d = (V - np.asarray(point, float)) @ n
    # A vertex lying exactly ON the plane is a degenerate configuration: it belongs to neither side, and a cap triangle
    # that meets the plane only at that vertex records a seam point with no partner, which breaks the loop. Nudging
    # exact zeros to a hair inside keeps every such vertex on the kept side, so the seam stays a closed 1-in-1-out graph.
    # The nudge is 1e-12 of the mesh extent - six orders below the 1e-6 m vertex-merge tolerance.
    ext = float(np.linalg.norm(V.max(0) - V.min(0))) or 1.0
    d = np.where(d == 0.0, -1e-12 * ext, d)

    Vout = [np.asarray(v, float) for v in V]
    # seed the merge table with the INPUT vertices: a clipped polygon keeps the original inside vertices, and
    # re-creating them as new indices leaves the untouched part of the mesh stitched to a duplicate ring - which shows
    # up as a boundary on the far side of the solid, nowhere near the cut.
    key = {}
    for i, v in enumerate(V):
        key.setdefault(tuple(np.round(v / tol).astype(np.int64)), i)

    def vid(q):
        k = tuple(np.round(np.asarray(q, float) / tol).astype(np.int64))
        if k in key:
            return key[k]
        Vout.append(np.asarray(q, float))
        key[k] = len(Vout) - 1
        return key[k]

    Fout, seam = [], {}
    for tri in F:
        dd = d[tri]
        if (dd <= 0.0).all():
            Fout.append([int(tri[0]), int(tri[1]), int(tri[2])])
        elif (dd >= 0.0).all():
            continue
        else:
            poly, sg = _clip_tri(V[tri], dd)
            if len(poly) < 3:
                continue
            ids = [vid(q) for q in poly]
            for k in range(1, len(ids) - 1):
                if ids[0] != ids[k] and ids[k] != ids[k + 1] and ids[0] != ids[k + 1]:
                    Fout.append([ids[0], ids[k], ids[k + 1]])
            if len(sg) == 2 and np.linalg.norm(sg[1] - sg[0]) > 1e-12:
                a, b = vid(sg[0]), vid(sg[1])
                if a != b:
                    seam.setdefault(a, []).append(b)

    loops, open_walks, pinches = _chain(seam)
    cap = []
    if want_cap:
        for loop in loops:
            P = np.array([Vout[i] for i in loop])
            c = P.mean(axis=0)
            ci = vid(c)
            m = len(loop)
            for k in range(m):
                a, b = loop[k], loop[(k + 1) % m]
                # the kept surface traverses a->b along the seam, so the cap must traverse b->a to close the surface
                cap.append([ci, b, a])

    V2 = np.array(Vout)
    F2 = np.array(Fout + cap, int) if Fout else np.zeros((0, 3), int)

    true_loops, area, signs = [], 0.0, []
    for loop in loops:
        P = _drop_collinear(np.array([Vout[i] for i in loop]))
        true_loops.append(P)
        c = P.mean(axis=0)
        av = 0.5 * np.cross(P - c, np.roll(P, -1, axis=0) - c).sum(axis=0)
        area += float(np.linalg.norm(av))
        signs.append(float(av @ n))

    return V2, F2, dict(loops=true_loops, n_cut_edges=sum(len(v) for v in seam.values()),
                        n_cap_tris=len(cap), section_area=area, open_walks=open_walks, pinches=pinches,
                        n_loop_edges=[len(P) for P in true_loops],
                        n_seam_edges=[len(L) for L in loops],
                        n_inner_loops=sum(1 for v in signs if v < 0.0),
                        mixed_orientation=(len(signs) > 1 and min(signs) < 0.0 < max(signs)))


if __name__ == '__main__':
    import os, sys
    sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'core')]
    import bool1 as B

    def report(name, V, F, pt, nrm, expect_edges, expect_area, expect_volume=None):
        V2, F2, info = cut(V, F, pt, nrm)
        ch = B.check((V2, F2))
        ok = (len(info['loops']) == 1 and info['n_loop_edges'][0] == expect_edges
              and abs(info['section_area'] - expect_area) < 1e-6 * max(expect_area, 1e-9) + 1e-9 and ch['closed']
              and info['open_walks'] == 0 and info['pinches'] == 0 and not info['mixed_orientation']
              and (expect_volume is None or abs(ch['volume'] - expect_volume) < 1e-9))
        print('%-22s loops %d  edges %s (seam %s)  cap %2d  area %.6f (exact %.6f)  closed %s  boundary %d  %s'
              % (name, len(info['loops']), info['n_loop_edges'], info['n_seam_edges'], info['n_cap_tris'],
                 info['section_area'], expect_area, ch['closed'], ch['boundary_edges'], 'PASS' if ok else 'FAIL'))
        if not ok:
            print('   open walks %d  pinches %d  volume %.6f' % (info['open_walks'], info['pinches'], ch['volume']))
        return ok

    # 1. a box: 4 edges, area = the two other extents multiplied
    poly = np.array([[0.0, 0.0], [0.4, 0.0], [0.4, 0.3], [0.0, 0.3]])
    BV, BF = B.prism(poly, (0, 0, 0.0), (0, 0, 0.2))
    ext = BV.max(0) - BV.min(0)
    ax = int(np.argmax(ext))
    pt = 0.5 * (BV.min(0) + BV.max(0))
    pt[ax] += 0.037          # off the mid plane: the cap fan's centroid lies exactly there, a degenerate case
    nrm = np.zeros(3); nrm[ax] = 1.0
    others = [k for k in range(3) if k != ax]
    full = float(np.prod(ext))
    keep_frac = (pt[ax] - BV[:, ax].min()) / ext[ax]
    ok1 = report('box, off-mid axis %d' % ax, BV, BF, pt, nrm, 4,
                 float(ext[others[0]] * ext[others[1]]), full * keep_frac)

    # 2/3. a cylinder: axis-parallel cut gives a rectangle, a cross-section gives the n-gon itself
    CV, CF = B.cylinder((0, 0, 0), (0, 0, 0.886), 0.012, n=24)
    ring = CV[np.abs(CV[:, 2]) < 1e-9][:, :2]
    ang = np.arctan2(ring[:, 1], ring[:, 0])
    ring = ring[np.argsort(ang)]
    xs = 0.003
    ys = []
    for k in range(len(ring)):
        a, b = ring[k], ring[(k + 1) % len(ring)]
        if (a[0] - xs) * (b[0] - xs) <= 0 and a[0] != b[0]:
            t = (xs - a[0]) / (b[0] - a[0])
            ys.append(a[1] + t * (b[1] - a[1]))
    width = max(ys) - min(ys)          # exact for the faceted prism: the section is a rectangle
    ok2 = report('cylinder, axis-parallel', CV, CF, (xs, 0, 0.4), (1, 0, 0), 4, width * 0.886)

    A24 = 0.5 * 24 * 0.012 ** 2 * np.sin(2 * np.pi / 24)
    ok3 = report('cylinder, cross-section', CV, CF, (0, 0, 0.4), (0, 0, 1), 24, A24)

    # 4. TWO disjoint solids cut by one plane: the section is two loops, and this is the case a real assembly makes.
    #    The stair's section through treads, rail and posts is exactly this, only with more components.
    BV2, BF2 = B.prism(poly + np.array([0.6, 0.0]), (0, 0, 0.0), (0, 0, 0.2))
    TV = np.vstack([BV, BV2])
    TF = np.vstack([BF, BF2 + len(BV)])
    # cut both boxes across x instead: prism maps the polygon's x to -y, so shifting the polygon moves the copy in y
    pt4, nrm4 = np.array([-0.15, 0.5, 0.1]), np.array([1.0, 0.0, 0.0])
    V4, F4, i4 = cut(TV, TF, pt4, nrm4)
    ch4 = B.check((V4, F4))
    area4 = 2 * 0.4 * 0.2
    ok4 = (len(i4['loops']) == 2 and sorted(i4['n_loop_edges']) == [4, 4]
           and abs(i4['section_area'] - area4) < 1e-9 and ch4['closed']
           and abs(ch4['volume'] - full) < 1e-9 and not i4['mixed_orientation'])
    print('%-22s loops %d  edges %s (seam %s)  cap %2d  area %.6f (exact %.6f)  closed %s  boundary %d  %s'
          % ('two boxes, one plane', len(i4['loops']), i4['n_loop_edges'], i4['n_seam_edges'], i4['n_cap_tris'],
             i4['section_area'], area4, ch4['closed'], ch4['boundary_edges'], 'PASS' if ok4 else 'FAIL'))

    print('ALL PASS' if (ok1 and ok2 and ok3 and ok4) else 'SOME FAILED')
