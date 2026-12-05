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


def cut(S, loop, axis, value, refine=2):
    """Return dict(V, uv, FA, FB, seam, segA, segB).

    V is shared: a seam vertex belongs to both sides as the same index. segA and segB are the sets of seam edges each side
    uses, and the contract is that they are equal - the function checks it and raises rather than returning a cut that only
    looks shared."""
    import trimbool1 as tb
    base = tb.patch_tri(S, loop, refine=refine)
    Vuv = np.asarray(base['uv'], float)
    F = np.asarray(base['F'], int)
    uvlist = [Vuv[i].copy() for i in range(len(Vuv))]
    cross = {}
    fa, fb = [], []
    segA, segB = set(), set()

    def crossing(a, b):
        """The crossing of edge (a,b) with the line, keyed by the edge in canonical order so that the two triangles that
        share the edge compute the SAME id and the SAME coordinates."""
        k = (min(int(a), int(b)), max(int(a), int(b)))
        if k in cross:
            return cross[k]
        p, q = uvlist[k[0]], uvlist[k[1]]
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
