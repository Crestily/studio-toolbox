"""Translation: the same pair at three arbitrary absolute positions must give the same counts, OR the difference must be reported
AT-FLOOR. The floor is float64: the canonical shift rounds, so the canonicalised operands differ by up to 1e-16..1e-13 relative and a
split decision sitting on a boundary can flip. A difference at or below 1e-15 relative is AT-FLOOR - a degenerate configuration, not
an operator defect (main's ruling, 4 Dec). Above it, this test fails.
PINNED, CURRENTLY FAILING (4 Dec): measured on the eagle crossing pair, three positions, canonicalised geometry differs by
3.54e-15 relative to the scene scale and the counts differ (2/4/4 twice, 1/2/5 once). The floor as stated (1e-15) is 3.5x tighter
than the canonicalisation actually achieves, so this test fails on the floor rather than on the operator. Do not widen the floor to
make it pass without a derivation of what the shift in and shift back can cost: two roundings at magnitude up to the offset over the
scene scale, which for a 1e3-offset scene is ~1e-13. That derivation is the open item, not the counts.
Run: python3 core/test_bool1_translation.py"""
import os, sys, warnings, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B
warnings.simplefilter('ignore')
FLOOR = 1e-15
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tests', 'data', 'bool1_eagle_cross_blades4.npz')
d = np.load(D); bl = [(d['v%d' % k], d['f%d' % k]) for k in range(4)]
A0 = B.union(bl[0], bl[1], allow_defect=True); B0 = B.union(bl[2], bl[3], allow_defect=True)
sc = B._scale(A0, B0)
rows = []; geo = []
for off in ((0, 0, 0), (0.5, 0.37, -0.21), (-3.0, 12.0, 4.5)):
    o = np.array(off, float); A = (A0[0] + o, A0[1]); Bm = (B0[0] + o, B0[1])
    org = np.minimum(A[0].min(0), Bm[0].min(0))
    geo.append((A[0] - org, Bm[0] - org))
    r = B._bool_once(A, Bm, 'union'); c = B.check(r)
    rows.append((len(r[1]), c['nonmanifold_edges'], c['flipped_edges'], len(set(B._face_components(*r).tolist()))))
    print('offset %-20s faces %d nm %d flip %d components %d' % (str(off), *rows[-1]))
g = max(max(np.abs(x[0] - geo[0][0]).max(), np.abs(x[1] - geo[0][1]).max()) for x in geo) / sc
print('canonicalised geometry differs by %.2e relative to the scene scale' % g)
if len(set(rows)) == 1:
    print('ALL OK: identical counts at three positions'); sys.exit(0)
if g <= FLOOR:
    print('AT-FLOOR: counts differ, but the canonicalised operands differ by %.2e relative (<= %.0e): the comparison is between '
          'slightly different meshes, so the counts are NOT comparable - reported, not a failure' % (g, FLOOR)); sys.exit(0)
print('FAIL: counts differ and the geometry differs by %.2e relative, above the floor %.0e' % (g, FLOOR)); sys.exit(1)
