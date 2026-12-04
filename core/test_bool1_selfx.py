"""Pinned: a closed, manifold, consistently wound mesh that passes through itself must be caught by bool1.validate() and refused
by union/subtract/intersect. Detector borrowed from formcheck1.self_intersections (crossing and duplicate counted separately).
Also: no false positive on legitimate operands and on our own results; cost of the check is measured and printed."""
import sys, time, warnings, numpy as np
sys.path.insert(0, '.')
import bool1 as B
warnings.simplefilter('ignore')
a = B.box((0, 0, 0), (1, 1, 1)); b = B.box((0.37, 0.31, 0.23), (1, 1, 1))
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)
m = B.merge(a, b)
try: B.validate(m, 'two overlapping boxes as one mesh'); chk('overlapping boxes caught by validate', False)
except B.InputError as e: chk('overlapping boxes caught by validate', 'passes through itself' in str(e), str(e)[:140])
for op in (B.union, B.subtract, B.intersect):
    try: op(m, B.box((3, 3, 3), (1, 1, 1))); chk(op.__name__ + ' refuses', False)
    except B.InputError: chk(op.__name__ + ' refuses', True)
# duplicate class: two identical boxes in one mesh
d = B.merge(a, a); r = B.self_intersection_report(d)
chk('exact duplicate shell counted as duplicate', r['n_duplicate_faces'] > 0, 'dup faces %d crossing %d' % (r['n_duplicate_faces'], r['n_crossing_pairs']))
r = B.self_intersection_report(m)
chk('crossing class reported separately', r['n_crossing_pairs'] > 0 and r['n_duplicate_faces'] == 0, 'crossing %d dup %d' % (r['n_crossing_pairs'], r['n_duplicate_faces']))
# no false positives
for nm, M in (('box', a), ('union box/box', B.union(a, b)), ('subtract', B.subtract(a, b))):
    r = B.self_intersection_report(M); chk('clean: ' + nm, r['verdict'] == 'PASS', 'crossing %d dup %d' % (r['n_crossing_pairs'], r['n_duplicate_faces']))
# cost
V, F = B._asmesh(B.union(a, b))
for n in (1, ):
    t = time.time(); B.validate((V, F), 'x', self_intersection=False); t0 = time.time() - t
    t = time.time(); B.validate((V, F), 'x'); t1 = time.time() - t
    print('cost small mesh: validate %.4fs without, %.4fs with (%d tris)' % (t0, t1, len(F)))
# memory on a mixed-size mesh (96% small triangles, 4% large): the single-radius broad phase peaked at 1.2 GB here
import resource
S = B.sphere((0, 0, 0), 10.0, 200, 100); X = B.box((60, 0, 0), (40, 40, 40), (30, 30, 30)); M = B.merge(S, X)
r0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024; t = time.time(); rep = B.self_intersection_report(M)
r1 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
chk('mixed-size mesh (50,400 tris) checked within 500 MB peak', r1 < 500 and rep['verdict'] == 'PASS', 'peak %.0f MB (was %.0f before the call), %.2fs' % (r1, r0, time.time() - t))
print('ALL OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
