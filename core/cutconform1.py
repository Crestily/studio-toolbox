"""A conformal cut: one region cut by a parameter line, with the two sides sharing their seam EDGES, not just their points.

docs/CONFORMALITY.md: a stage that makes two surfaces meet must produce a shared representation that is refinable on both
sides at once and is a function of the cell, not of whichever patch owns it. The seam route broke that in a way that measured
clean per patch and failed only at the meeting: each cap meshed alone has ZERO bowtie vertices (refine 2 and 3, both halves,
and the whole loop), and welding the two caps produced 4, 44 and 240 bowtie vertices at refine 2, 3 and 4 - every one of them
on the seam, every one two-fan. The two sides agreed on the seam POINTS and disagreed about which boundary EDGES they use at
them, so their fans sat at the same vertex without joining.

The contract, stated by main 2026-12-05 9:04: the boundary edge set along the shared curve is identical on both sides - the
same vertex sequence in the same order, neither side introducing a vertex between two shared ones nor dropping one.

This builds the two sides the other way round: triangulate the WHOLE region once, then cut that one triangulation by the
parameter line. Every crossing is computed ONCE, keyed by the EDGE it lies on (not by coordinates, which two triangles sharing
the edge can compute to different floats), so both sides take the same vertex id and the same segment along the line. The
seam is shared by construction, which is exactly the property the fan count measures.

It knows nothing about caps or bases: a surface, a region in parameter space, a parameter axis and a value.
"""
import numpy as np


def rim_plane_solver(S, z0, iters=60):
    """The exact crossing of the seam with a rim that LIES ON THE PLANE z = z0, for cut(..., rim_solve=...).

    A crossing on a rim edge is not the chord's crossing with the seam line. The chord cuts the corner of the rim curve, so the
    point sits off the rim by O(chord^2): measured on the hills loop at refine 2, the two crossings land +2.48e-02 and +1.13e-02
    mm OFF the plane, and that is exactly why the body stayed open - the top sheet's crossing vertex and its base copy were two
    vertices 2.5e-2 mm apart, so the rim edges at each crossing did not pair (8 boundary edges, four per crossing).

    The rim lies on the surface AND on the plane, so the point that is on both the seam and the rim solves two equations in the
    two parameters: the parameter on the seam axis equals the seam value, and z(u,v) = z0. One Newton coordinate is exact by
    construction; the other is solved on the SURFACE, not interpolated along a chord.
    """

    def solve(p, q, axis, value):
        p = np.asarray(p, float); q = np.asarray(q, float)
        t = (value - p[axis]) / (q[axis] - p[axis])
        X = p + t * (q - p)
        X[axis] = value
        other = 1 - axis
        for _ in range(iters):
            Z = float(S.point(float(X[0]), float(X[1]))[2]) - z0
            if abs(Z) < 1e-14:
                break
            h = 1e-7
            Xp = X.copy(); Xp[other] += h
            Xm = X.copy(); Xm[other] -= h
            dZ = (float(S.point(float(Xp[0]), float(Xp[1]))[2]) - float(S.point(float(Xm[0]), float(Xm[1]))[2])) / (2 * h)
            if dZ == 0.0:
                break
            X[other] -= Z / dZ
        X[axis] = value
        return X

    return solve


def cut(S, loop, axis, value, refine=2, rim_solve=None, chord_crossing_open_body=False):
    """Return dict(V, uv, FA, FB, seam, segA, segB).

    `rim_solve(p, q, axis, value) -> uv` is called for a crossing that lands on a RIM edge (an edge of the triangulation used by
    one triangle) and must return the point where the seam meets the BOUNDARY CURVE. Without it the crossing is the chord's
    crossing with the seam line, which is off the rim curve by O(chord^2) - see rim_plane_solver for the measured consequence.

    THE PLAIN CALL NEVER RETURNS THE OPEN BODY. With rim_solve=None: if every rim vertex lies on one plane z = z0 (to 1e-9 mm,
    the loop's own samples are on it to 1e-12) rim_plane_solver(S, z0) is used, so a plain call returns the closed body. If a
    crossing lands on a rim edge and the rim is NOT on one such plane, no rim solver exists for it and the call raises
    ValueError naming the crossing; it does not fall back to the chord. The chord crossing, which returns an OPEN body (8
    boundary edges on the hills loop), is reachable only by chord_crossing_open_body=True, kept as the control the pin needs.

    V is shared: a seam vertex belongs to both sides as the same index. segA and segB are the sets of seam edges each side
    uses, and the contract is that they are equal - the function checks it and raises rather than returning a cut that only
    looks shared."""
    import trimbool1 as tb
    base = tb.patch_tri(S, loop, refine=refine)
    Vuv = np.asarray(base['uv'], float)
    F = np.asarray(base['F'], int)
    uvlist = [Vuv[i].copy() for i in range(len(Vuv))]
    # the rim: the triangulation's boundary edges, used by exactly one triangle
    from collections import Counter as _C
    _ec = _C()
    for tri in F:
        for e in range(3):
            a, b = int(tri[e]), int(tri[(e + 1) % 3])
            _ec[(min(a, b), max(a, b))] += 1
    rim_edges = {k for k, v in _ec.items() if v == 1}
    cross = {}
    _auto = [None]
    fa, fb = [], []
    segA, segB = set(), set()

    def crossing(a, b):
        """The crossing of edge (a,b) with the line, keyed by the edge in canonical order so that the two triangles that
        share the edge compute the SAME id and the SAME coordinates."""
        k = (min(int(a), int(b)), max(int(a), int(b)))
        if k in cross:
            return cross[k]
        p, q = uvlist[k[0]], uvlist[k[1]]
        if k in rim_edges and rim_solve is None and not chord_crossing_open_body:
            rim_ids = sorted({i for e in rim_edges for i in e})
            zs = np.array([float(S.point(float(uvlist[i][0]), float(uvlist[i][1]))[2]) for i in rim_ids])
            if float(zs.max() - zs.min()) <= 1e-9:
                _auto[0] = rim_plane_solver(S, float(zs.mean()))
            else:
                raise ValueError('cut: the seam crosses the rim at uv (%.6f, %.6f) on edge %r and the rim is not on one plane '
                                 '(z spans %.3e mm over %d rim vertices), so the rim solver cannot resolve this crossing; the '
                                 'chord crossing would return an open body and is not used. Pass rim_solve=, or '
                                 'chord_crossing_open_body=True to ask for the open body.'
                                 % (p[0] + (value - p[axis]) / (q[axis] - p[axis]) * (q[0] - p[0]) if axis == 1 else value,
                                    p[1] + (value - p[axis]) / (q[axis] - p[axis]) * (q[1] - p[1]) if axis == 0 else value,
                                    k, float(zs.max() - zs.min()), len(rim_ids)))
        solver = rim_solve if rim_solve is not None else _auto[0]
        if solver is not None and k in rim_edges:
            P = np.asarray(solver(p, q, axis, value), float)
        else:
            t = (value - p[axis]) / (q[axis] - p[axis])
            P = p + t * (q - p)
        P[axis] = value
        i = len(uvlist)
        uvlist.append(P)
        cross[k] = i
        return i

    for tri in F:
        ids = [int(x) for x in tri]
        vals = [uvlist[i][axis] for i in ids]
        for keep_le, out, seg in ((True, fa, segA), (False, fb, segB)):
            poly = []
            for e in range(3):
                a, b = ids[e], ids[(e + 1) % 3]
                ain = (uvlist[a][axis] <= value) if keep_le else (uvlist[a][axis] >= value)
                bin_ = (uvlist[b][axis] <= value) if keep_le else (uvlist[b][axis] >= value)
                if ain:
                    poly.append(a)
                if ain != bin_:
                    poly.append(crossing(a, b))
            ded = []
            for i in poly:
                if not ded or ded[-1] != i:
                    ded.append(i)
            if len(ded) > 2 and ded[0] == ded[-1]:
                ded.pop()
            for t in range(1, len(ded) - 1):
                out.append((ded[0], ded[t], ded[t + 1]))
            # the seam edges this side uses: consecutive vertices of the polygon that lie ON the line
            for t in range(len(ded)):
                a, b = ded[t], ded[(t + 1) % len(ded)]
                if abs(uvlist[a][axis] - value) <= 1e-12 and abs(uvlist[b][axis] - value) <= 1e-12:
                    seg.add((min(a, b), max(a, b)))
    if segA != segB:
        only_a = sorted(segA - segB)[:4]
        only_b = sorted(segB - segA)[:4]
        raise ValueError('the two sides do not use the same seam edges: %d only on A %r, %d only on B %r'
                         % (len(segA - segB), only_a, len(segB - segA), only_b))
    Vuv = np.array(uvlist, float)
    V = np.array([S.point(float(u), float(v)) for u, v in Vuv], float)
    return dict(V=V, uv=Vuv, FA=np.array(fa, int), FB=np.array(fb, int), seam=sorted(cross.values()),
                segA=segA, segB=segB)


def pair_bowties(V, FA, FB):
    """Bowtie vertices of the two sides together. Both sides already index the same V, so this IS the welded pair; the pass
    condition is zero, measured with the same detector the gate uses on the eagle."""
    import fanbowtie1 as fb
    F = np.vstack([np.asarray(FA, int), np.asarray(FB, int)])
    nfan, bow = fb.fans(V, F)
    return len(list(bow)), list(bow), nfan
