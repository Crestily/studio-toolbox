"""Pin for refine1: local refinement must not tear, must not move the surface, and must say which cell a count came from."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refine1 as R

ok = True
def chk(name, cond, extra=''):
    global ok
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    ok = ok and bool(cond)

def box(n=4, size=1.0):
    """Closed axis-aligned box surface, n segments per side, welded by coordinate."""
    pts, idx, faces = {}, [], []

    def vid(p):
        k = tuple(np.round(p, 9))
        if k not in pts:
            pts[k] = len(idx); idx.append(k)
        return pts[k]

    for axis in range(3):
        for s in (0.0, 1.0):
            for i in range(n):
                for j in range(n):
                    u0, u1 = i / n * size, (i + 1) / n * size
                    v0, v1 = j / n * size, (j + 1) / n * size
                    quad = []
                    for (u, v) in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
                        p = [0.0, 0.0, 0.0]
                        p[axis] = s * size
                        a, b = [x for x in range(3) if x != axis]
                        p[a], p[b] = u, v
                        quad.append(vid(p))
                    a, b, c, d = quad
                    # consistent OUTWARD winding, so the volume is 1.0 and not a mixed-winding zero: a vacuous volume
                    # invariant would have passed this pin while proving nothing
                    if (axis == 0 and s == 0.0) or (axis == 1 and s == 1.0) or (axis == 2 and s == 0.0):
                        faces += [(a, c, b), (a, d, c)]
                    else:
                        faces += [(a, b, c), (a, c, d)]
    return np.array(idx, float), np.array(faces, np.int64)

V, F = box()
cell = 0.25
V2, F2, info = R.refine(V, F, [[0.0, 0.0, 0.0]], base_cell=cell, target_cell=0.0625)
chk('closed before', info['closed_before']['closed'], info['closed_before'])
chk('closed after refinement (the stitch holds)', info['closed_after']['closed'], info['closed_after'])
chk('the test box is wound outward, so the volume invariant means something', abs(info['volume_before'] - 1.0) < 1e-12, info['volume_before'])
chk('volume unchanged - refinement does not move the surface',
    abs(info['volume_after'] - info['volume_before']) < 1e-12, '%+.3e' % (info['volume_after'] - info['volume_before']))
chk('level and achieved cell are reported', info['level'] == 2 and abs(info['cell'] - 0.0625) < 1e-12, (info['level'], info['cell']))
chk('the refined region really is finer: measured cell near target',
    abs(info['cell_measured'] - 0.0625) < 0.02, round(info['cell_measured'], 5))
chk('only part of the mesh was refined', 0.0 < info['fraction_refined'] < 0.5, round(info['fraction_refined'], 3))
chk('extent is the touched region, not the whole box', max(info['extent']) < 0.75, [round(x, 3) for x in info['extent']])
chk('verdict is OK', info['verdict'] == 'OK', info['verdict'])
line = R.report(info)
chk('report names both cells and the fraction', '0.0625' in line and '0.25' in line and '% of the population' in line, line)

V3, F3, i3 = R.refine(V, F, [[0.0, 0.0, 0.0]], base_cell=cell, level=1)
chk('explicit level also closed and volume-true', i3['closed_after']['closed'] and abs(i3['volume_after'] - 1.0) < 1e-12)

_, _, i4 = R.refine(V, F, [[0.0, 0.0, 0.0]], base_cell=cell, target_cell=0.0625, feature_size=0.05)
chk('an undersampled feature after refinement is NAMED, not silently passed', i4['verdict'].startswith('STILL UNDERSAMPLED'), i4['verdict'])

for bad, why in ((dict(base_cell=cell, target_cell=0.5), 'coarser target'), (dict(base_cell=cell, target_cell=0.001, max_level=3), 'max_level'),
                 (dict(base_cell=cell, target_cell=0.0625, radius=0.1), 'radius under a cell')):
    try:
        R.refine(V, F, [[0.0, 0.0, 0.0]], **bad); chk('refuses ' + why, False)
    except ValueError:
        chk('refuses ' + why, True)

try:
    R.refine(V, F, [[9.0, 9.0, 9.0]], base_cell=cell, target_cell=0.0625); chk('refuses a feature nowhere near the mesh', False)
except ValueError as e:
    chk('refuses a feature nowhere near the mesh', 'empty' in str(e), str(e)[:60])

# AN OPEN MESH IS REFUSED BY DEFAULT, and the refusal names the boundary count rather than saying "not closed"
cen = V[F].mean(axis=1)
Vb, Fb = V.copy(), F[cen[:, 0] < 0.999]
nb = R._closed(Fb)['boundary']
chk('the open test mesh really is open', nb > 0, nb)
try:
    R.refine(Vb, Fb, [[0.0, 0.0, 0.0]], base_cell=cell, target_cell=0.0625)
    chk('refuses an open mesh by default', False)
except ValueError as e:
    chk('refuses an open mesh by default', 'not sound' in str(e) and ('%d boundary edge' % nb) in str(e), str(e)[:90])
# declared, so the stitch can be measured on an open mesh at all: it must keep the boundary count exactly
_, _, ib = R.refine(Vb, Fb, [[0.0, 0.0, 0.0]], base_cell=cell, target_cell=0.0625, allow_unsound=True)
chk('an open mesh keeps its boundary count exactly', ib['closed_after']['boundary'] == ib['closed_before']['boundary'],
    (ib['closed_before']['boundary'], ib['closed_after']['boundary']))
chk('the declared case records the defect it was given', ib['input_defect'] and 'boundary' in ib['input_defect'], ib['input_defect'])

# A TORN MESH IS REFUSED, NOT REFINED (the capital leaf: 103 non-manifold in, 206 out, exactly twice)
Vt, Ft = V.copy(), F.copy()
Ft = np.vstack([Ft, np.array([[0, 1, 2], [0, 1, 2]], np.int64)])      # an edge with more than two faces
nt = R._closed(Ft)['nonmanifold']
chk('the torn test mesh really is torn', nt > 0, nt)
try:
    R.refine(Vt, Ft, [[0.0, 0.0, 0.0]], base_cell=cell, target_cell=0.0625)
    chk('refuses a torn mesh by default, naming the non-manifold count', False)
except ValueError as e:
    chk('refuses a torn mesh by default, naming the non-manifold count',
        'not sound' in str(e) and ('%d non-manifold edge' % nt) in str(e) and '206' in str(e), str(e)[:90])
_, _, it = R.refine(Vt, Ft, [[0.0, 0.0, 0.0]], base_cell=cell, target_cell=0.0625, allow_unsound=True)
chk('declared: the tear doubles instead of closing, and both counts are reported',
    it['nonmanifold_after'] >= it['nonmanifold_before'] > 0 and it['closed_after']['boundary'] == 0,
    (it['nonmanifold_before'], it['nonmanifold_after']))
chk('declared: the verdict still says refine1 does not repair a torn mesh', 'does not repair' in it['verdict'], it['verdict'][:80])
chk('declared: the input defect is on the record', it['input_defect'] and 'non-manifold' in it['input_defect'], it['input_defect'])

# EXACTLY THREE FACES ON ONE EDGE is the smallest tear there is, and it is the case a definition of "non-manifold" has to get
# right: > 2 counts it, > 3 misses it. Found by mutation - the > 3 definition survived the doubling case above, because that
# mesh happened to carry a four-face edge too.
V3_, F3_ = box()
edge = (int(F3_[0][0]), int(F3_[0][1]))
apex = int(np.argmax(np.linalg.norm(V3_ - V3_[edge[0]], axis=1)))     # a vertex away from the edge, so only that edge gains a face
Ft3 = np.vstack([F3_, np.array([[edge[0], edge[1], apex]], np.int64)])
c3 = R._closed(Ft3)
chk('a mesh with one three-face edge is non-manifold exactly once',
    c3['nonmanifold'] == 1 and c3['boundary'] > 0, c3)
try:
    R.refine(V3_, Ft3, [[0.0, 0.0, 0.0]], base_cell=cell, target_cell=0.0625)
    chk('three faces on one edge refuses, and the count is one', False)
except ValueError as e:
    chk('three faces on one edge refuses, and the count is one', '1 non-manifold edge ' in str(e), str(e)[:100])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
