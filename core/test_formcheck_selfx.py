"""Pinned: formcheck1.self_intersections broad phase is by SIZE CLASS and stays under 500 MB on a mixed mesh, with the
verdict unchanged. Before the port it used one query radius for every triangle (2 x the 99th percentile of radii), so on a
mesh whose small triangles are 96% of the count every small centroid found thousands of large-radius neighbours.
Measured on this box, same mesh, same verdict: 1546 MB / 3.92 s before, 189 MB / 0.50 s after (50,400 triangles).
Also pins the two corrections the boolean agent's copy carries: the pierce condition (plane straddle alone false-positives
on concave edges) and duplicate-hash confirmation against the triangles' own shortest edge."""
import sys, time, resource, numpy as np
sys.path.insert(0, '.')
import formcheck1 as FC
import bool1 as B
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

a = B.box((0, 0, 0), (1, 1, 1)); b = B.box((0.37, 0.31, 0.23), (1, 1, 1))
V, F = B._asmesh(B.merge(a, b))
r = FC.self_intersections(FC.Mesh(V, F))
chk('pass-through caught', r['verdict'] == 'FAIL' and r['n_crossing_pairs'] > 0, 'crossing %d' % r['n_crossing_pairs'])
d = B.merge(a, a); Vd, Fd = B._asmesh(d)
r = FC.self_intersections(FC.Mesh(Vd, Fd))
chk('exact duplicate caught', r['verdict'] == 'FAIL' and r['n_duplicate_faces'] > 0, 'dup %d' % r['n_duplicate_faces'])
for nm, M in (('box', a), ('union box/box', B.union(a, b)), ('subtract', B.subtract(a, b))):
    V, F = B._asmesh(M); r = FC.self_intersections(FC.Mesh(V, F))
    chk('clean: ' + nm, r['verdict'] == 'PASS', 'crossing %d dup %d' % (r['n_crossing_pairs'], r['n_duplicate_faces']))
# the false-positive class: a concave union edge is adjacency, not a crossing (plane straddle alone counted it 18 times)
V, F = B._asmesh(B.union(B.box((0, 0, 0), (2, 2, 2)), B.box((1, 1, 1), (2, 2, 2))))
r = FC.self_intersections(FC.Mesh(V, F))
chk('concave union edge not a crossing', r['verdict'] == 'PASS', 'plane-straddle pairs %d' % r.get('n_plane_straddle_pairs', -1))
# memory pin on the mixed mesh (96% small, 4% large)
S = B.sphere((0, 0, 0), 10.0, 200, 100); X = B.box((60, 0, 0), (40, 40, 40), (30, 30, 30)); M = B.merge(S, X)
V, F = B._asmesh(M)
r0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
t = time.time(); rep = FC.self_intersections(FC.Mesh(V, F)); dt = time.time() - t
r1 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
chk('mixed mesh (%d tris) checked within 500 MB' % len(F), r1 < 500 and rep['verdict'] == 'PASS',
    'peak %.0f MB (%.0f before the call), %.2fs' % (r1, r0, dt))
# THE CONFIRMATION IS THE DESIGN. The hash only NOMINATES, and on this mesh - a 200x100 sphere beside a 40 m box, a 100x edge-size
# range - it nominates generously; every one of those nominations has to be REJECTED against the faces' own shortest edge. Deleting
# the confirmation (accepting every nominated pair) survived this pin until this line existed, which certified a design the pin did
# not test - and it is the half the boolean agent's work depends on.
chk('the hash only nominates: not one nominated pair survives confirmation on a 100x edge-size range',
    rep['n_duplicate_faces'] == 0, 'dup faces %d' % rep['n_duplicate_faces'])
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
