"""LOCAL REFINEMENT: subdivide a region to a stated cell without refining the whole mesh.

Two exams needed this on the same night, for the same reason: a feature smaller than three cells is a sampling limit, not a
defect, and changing the object to clear a sampling limit measures nothing.
  - capital: a leaf rim notch at 2 to 3 cells that tears on a handful of edges; thickening the rim and changing the scallop
    were both tested and rejected.
  - buildings: a 600 mm reveal on 375 mm cells (1.60 cells), which precond1 refuses outright with its two ways out named.
So the answer is to refine the region around the feature, not the object.

The rule this serves: every count measured on a locally refined mesh has to say WHICH cell it was measured at. `info` carries
the base cell, the refined cell, the level between them and the extent of the refined region, and `report()` prints all of it
with the fraction of the mesh's faces that were touched.

    import refine1
    V2, F2, info = refine1.refine(V, F, features, base_cell=0.375, target_cell=0.0938)
    print(refine1.report(info))

How it refines: a face whose centroid is within `radius` of a feature location is split 1-to-4 (its three edge midpoints), and
every neighbour that shares one of those new midpoints is split along it too, so the transition is a stitch and not a
T-junction. The check that it is a stitch and not a tear is `closed_after`: a mesh that was closed before must be closed
after, and the pin asserts it, along with the volume, which refinement must not change at all - a midpoint on an edge lies on
the old surface, so the shape is identical and only the sampling changed.

IT REFINES A SOUND MESH; IT DOES NOT REPAIR A BROKEN ONE, AND SINCE THE CAPITAL'S LEAF IT REFUSES A BROKEN ONE. A midpoint
lies on the old surface, so splitting the faces of an already torn mesh splits the tear instead of closing it: the capital agent
ran this on a leaf with 103 non-manifold edges from extraction and got 206 - exactly twice, the signature of a repair that
doubles the defect - boundary still 0, with a verdict that said OPEN. A tool that doubles a defect while reporting a number is
worse than one that declines, so refine() now checks closure and manifoldness of its INPUT before it plans anything and raises
ValueError naming the defect: the boundary edge count and the non-manifold edge count. Fix the extraction or the weld first.
`allow_unsound=True` exists only so a caller can measure a defect deliberately (the pin does, to reproduce the doubling), and it
records the defect in `info['input_defect']` so no downstream count can claim a sound input.

LIMIT: the refinement is isotropic and face-based, so the refined cell is base_cell / 2**level whatever the feature's own shape
wants; a sliver feature narrower than the refined cell still needs a coarser cell or a thicker feature, and this module says so
in `info['verdict']` rather than pretending. It also cannot refine a feature that is not near a face centroid, which is why
`radius` is required to be at least one base cell.
"""
import numpy as np


def plan(base_cell, target_cell, max_level=6):
    """Which 1-to-4 level lands at or below target_cell, and what cell it actually achieves."""
    if target_cell <= 0 or base_cell <= 0:
        raise ValueError('cells must be positive: base %r target %r' % (base_cell, target_cell))
    if target_cell >= base_cell:
        raise ValueError('target cell %r is not finer than the base cell %r - nothing to refine'
                         % (target_cell, base_cell))
    level = int(np.ceil(np.log2(base_cell / target_cell)))
    if level > max_level:
        raise ValueError('target cell %r needs level %d, above max_level %d (achieved cell would be %r)'
                         % (target_cell, level, max_level, base_cell / 2.0 ** level))
    return dict(level=level, cell=base_cell / 2.0 ** level, base_cell=base_cell,
                ratio=2.0 ** level, requested=target_cell)


def _edge_key(i, j):
    return (i, j) if i < j else (j, i)


def _faces_near(V, F, features, radius):
    """Faces whose centroid is within radius of any feature location."""
    feats = np.atleast_2d(np.asarray(features, float))
    if feats.shape[1] != 3:
        raise ValueError('features must be (n, 3) points, got shape %r' % (feats.shape,))
    cent = V[F].mean(axis=1)
    d = np.min(np.linalg.norm(cent[:, None, :] - feats[None, :, :], axis=2), axis=1)
    return d <= radius, d


def refine(V, F, features, base_cell, target_cell=None, level=None, radius=None, max_level=6, min_cells=3.0,
           feature_size=None, allow_unsound=False):
    """Refine around `features` to `target_cell` (or an explicit `level`), stitching the transition.

    Returns (V2, F2, info). `info` reports the refined region's extent, both cells, the level, the touched fraction of the
    face population and whether the result is still closed and the same volume.
    """
    V = np.asarray(V, float)
    F = np.asarray(F, np.int64)
    V_orig, F_orig = V, F
    sound = _closed(F)
    if not sound['closed'] and not allow_unsound:
        raise ValueError(_unsound(sound))
    if target_cell is not None and level is None:
        p = plan(base_cell, target_cell, max_level=max_level)
        level, cell = p['level'], p['cell']
    elif level is not None:
        cell = base_cell / 2.0 ** level
        p = dict(level=level, cell=cell, base_cell=base_cell, ratio=2.0 ** level, requested=target_cell)
    else:
        raise ValueError('give target_cell or level')
    if radius is None:
        radius = base_cell
    if radius < base_cell:
        raise ValueError('radius %r is under one base cell %r: a feature between face centroids cannot be found, so the '
                         'refinement would silently miss it' % (radius, base_cell))

    marked, dist = _faces_near(V, F, features, radius)
    if not marked.any():
        raise ValueError('no face centroid is within %r of any feature: the refinement would be empty' % radius)

    faces_before, verts_before = len(F), len(V)
    for _ in range(level):          # level 2 means two 1-to-4 passes, so the reported cell is the cell that was built
        V, F, split = _split_once(V, F, features, radius)
    marked_final, _ = _faces_near(V, F, features, radius)
    refined = int(marked_final.sum())

    info = dict(p, base_cell=base_cell, cell=cell, level=level, radius=radius,
                faces_before=int(faces_before), faces_after=int(len(F)), verts_before=int(verts_before), verts_after=int(len(V)),
                refined_faces=refined, fraction_refined=float(refined) / float(len(F)),
                extent=_extent(V[F[marked_final]]), closed_before=sound, closed_after=_closed(F),
                input_defect=None if sound['closed'] else _unsound(sound, short=True),
                volume_before=_volume(V_orig, F_orig), volume_after=_volume(V, F))
    info['stitched_faces'] = info['faces_after'] - info['faces_before'] - 3 * refined
    info['nonmanifold_before'] = info['closed_before']['nonmanifold']
    info['nonmanifold_after'] = info['closed_after']['nonmanifold']
    info['cell_measured'] = _measured_cell(V, F, features, radius, cell)
    info['verdict'] = _verdict(info, feature_size, min_cells)
    return V, F, info


def _split_once(V, F, features, radius):
    """One 1-to-4 pass over the faces near the features, with every neighbour sharing a new midpoint split along it."""
    marked, _ = _faces_near(V, F, features, radius)
    if not marked.any():
        raise ValueError('no face centroid is within %r of any feature: the refinement would be empty' % radius)
    mids = {}
    newV = [V]

    def mid(i, j):
        k = _edge_key(i, j)
        if k not in mids:
            mids[k] = len(V) + len(newV) - 1
            newV.append(0.5 * (V[i] + V[j])[None, :])
        return mids[k]

    for f in np.nonzero(marked)[0]:
        a, b, c = F[f]
        mid(a, b); mid(b, c); mid(c, a)

    out = []
    for (a, b, c) in F:
        m_ab = mids.get(_edge_key(a, b))
        m_bc = mids.get(_edge_key(b, c))
        m_ca = mids.get(_edge_key(c, a))
        n = (m_ab is not None) + (m_bc is not None) + (m_ca is not None)
        if n == 0:
            out.append((a, b, c))
        elif n == 3:
            out += [(a, m_ab, m_ca), (m_ab, b, m_bc), (m_ca, m_bc, c), (m_ab, m_bc, m_ca)]
        elif n == 1:
            if m_ab is not None:
                out += [(a, m_ab, c), (m_ab, b, c)]
            elif m_bc is not None:
                out += [(b, m_bc, a), (m_bc, c, a)]
            else:
                out += [(c, m_ca, b), (m_ca, a, b)]
        else:  # exactly two midpoints: three triangles, split across the middle one
            if m_ab is not None and m_bc is not None:
                out += [(a, m_ab, m_bc), (a, m_bc, c), (m_ab, b, m_bc)]
            elif m_bc is not None and m_ca is not None:
                out += [(b, m_bc, m_ca), (b, m_ca, a), (m_bc, c, m_ca)]
            else:
                out += [(c, m_ca, m_ab), (c, m_ab, b), (m_ca, a, m_ab)]

    return np.vstack(newV), np.array(out, np.int64), marked


def _closed(F):
    from collections import Counter
    c = Counter()
    for a, b, cc in F:
        for e in ((a, b), (b, cc), (cc, a)):
            c[_edge_key(*e)] += 1
    return dict(closed=all(v == 2 for v in c.values()),
                boundary=sum(1 for v in c.values() if v == 1), nonmanifold=sum(1 for v in c.values() if v > 2))


def _unsound(c, short=False):
    """The refusal message: which defect, how much of it, and what it would do if refined anyway."""
    parts = []
    if c['boundary']:
        parts.append('%d boundary edge%s (faces on one side only)' % (c['boundary'], '' if c['boundary'] == 1 else 's'))
    if c['nonmanifold']:
        parts.append('%d non-manifold edge%s (more than two faces on an edge)'
                     % (c['nonmanifold'], '' if c['nonmanifold'] == 1 else 's'))
    what = ' and '.join(parts) or 'not closed'
    if short:
        return what
    return ('input mesh is not sound: %s. refine1 refines a sound mesh and does not repair a torn one - a midpoint lies on the '
            'old surface, so splitting a torn edge splits the tear instead of closing it (the capital leaf went 103 '
            'non-manifold in and 206 out, exactly twice). Fix the extraction or the weld first; pass allow_unsound=True only '
            'to measure the defect deliberately, which records it in info[\'input_defect\'].' % what)


def _volume(V, F):
    tri = V[F]
    return float(np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0)


def _extent(P):
    """The refined region's bounding-box size, in metres: the extent of the touched faces."""
    P = P.reshape(-1, 3)
    return (P.max(0) - P.min(0)).tolist()


def _measured_cell(V, F, features, radius, cell):
    """The cell the refined region ACTUALLY got: median edge length of the faces the refinement produced.

    Only faces whose every edge is at or under 1.5 cells count. A stitch face keeps one base-length edge by design, and letting
    it into the median reported 0.125 m for a region that really was at 0.0625 m - the same "a number computed over the wrong
    population" fault this module exists to stop, so the population is stated instead of widened.
    """
    marked, _ = _faces_near(V, F, features, radius)
    if not marked.any():
        return cell
    tri = V[F[marked]]
    el = np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2)
    fine = el.max(axis=1) <= 1.5 * cell
    if not fine.any():
        return float(np.median(el))
    return float(np.median(el[fine]))


def _verdict(info, feature_size, min_cells):
    if not info['closed_after']['closed']:
        return ('OPEN after refinement (boundary %d, non-manifold %d, was %d before) - refine1 refines a sound mesh and does '
                'not repair a torn one: a midpoint lies on the old surface, so the tear splits instead of closing. Fix the '
                'extraction first; do not measure on this.' % (info['closed_after']['boundary'], info['closed_after']['nonmanifold'],
                                                               info['nonmanifold_before']))
    if abs(info['volume_after'] - info['volume_before']) > 1e-9 * max(1.0, abs(info['volume_before'])):
        return 'VOLUME CHANGED %.3e m3 - refinement must not move the surface' % (
            info['volume_after'] - info['volume_before'])
    if feature_size is not None and feature_size < min_cells * info['cell']:
        return 'STILL UNDERSAMPLED: feature %.4g m is %.2f cells at the refined cell %.4g m, under %.1f - refine again or ' \
               'state the limit' % (feature_size, feature_size / info['cell'], info['cell'], min_cells)
    return 'OK'


def report(info):
    """One line a sheet or a log can carry: both cells, the extent, the touched fraction, and the verdict."""
    ext = info['extent']
    return ('refined %d of %d faces (%.1f%% of the population) around the feature: region %.3f x %.3f x %.3f m, '
            'cell %.4g m measured %.4g m at level %d from base %.4g m (x%g); closed %s, volume %+.2e m3; %s'
            % (info['refined_faces'], info['faces_before'], 100.0 * info['fraction_refined'],
               ext[0], ext[1], ext[2], info['cell'], info['cell_measured'], info['level'], info['base_cell'],
               info['ratio'], info['closed_after']['closed'], info['volume_after'] - info['volume_before'],
               info['verdict']))
