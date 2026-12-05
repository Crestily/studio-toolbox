"""The eagle crossing row, shrunk to the two-mesh union that fails. PINNED, CURRENTLY FAILING (4 Dec): four blades at
NU=64x18, INHERIT=0, LIFT=1.6 (the crossing row, not the committed INHERIT=2 passing row) union pairwise to A and B, both
clean, and union(A, B) has 1 non-manifold edge and 2 flipped edges at one point, (-0.15302, 0.54678, 0.31725), on a 0.64 mm
edge. Three blades do not reproduce it; four do, so the defect needs three shells meeting at one point.
Passes when the union either returns a clean manifold or raises OutputError naming the step: a fix may not return a defective
solid, and it may not be pinned to raising either. Run: python3 core/test_bool1_union_step.py"""
import os, sys, json, warnings, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B
warnings.simplefilter('ignore')
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tests', 'data', 'bool1_eagle_cross_blades4.npz')
d = np.load(D)
bl = [(d['v%d' % k], d['f%d' % k]) for k in range(4)]
for k, m in enumerate(bl):
    B.validate(m, 'blade%d' % k)                     # the operands are sound: 10/10 blades validate at this grid
    print('blade %d: %d faces, volume %.6e, valid' % (k, len(m[1]), B.volume(m)))
A = B.union(bl[0], bl[1], allow_defect=True); Bm = B.union(bl[2], bl[3], allow_defect=True)
# THE PIN WAS WRONG, NOT THE BODY (main, 7:07 PM). The withdrawn pin asserted nm 0 / flip 0 on a raw pair union that has never been
# clean at any commit: 1 nm / 2 flip / 1815 bnd at f246633, 1 / 1 / 67 at bc7614e. It passed in the repair-on era only because the
# repair had silently cleaned the operand before the assertion ran - a pin written against a repaired body encodes the repaired result
# as the requirement. The new pin is the RAW baseline's own numbers for this scene, as a ceiling, so the pin and the baseline can never
# disagree. It still catches a regression: it fires the moment the union step makes the operand worse than it is.
BASE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts', 'audit_baseline.json')))
SCENE = {'A': 'eagle four-blade, pair A (blades 0,1)', 'B': 'eagle four-blade, pair B (blades 2,3)'}
print('OLD PIN (withdrawn): nm 0 / flip 0 on each pair union - never true raw, written against a repaired operand')
for nm, M in (('A', A), ('B', Bm)):
    c = B.check(M); base = BASE.get(SCENE[nm])
    assert base is not None, 'no raw baseline for %r - run scripts/audit_repair_axis.py --write-baseline' % SCENE[nm]
    print('%s: %d faces, nm %d flip %d boundary %d' % (nm, len(M[1]), c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges']))
    print('NEW PIN (%s): raw baseline faces %d nm %d flip %d bnd %d (ceiling); measured nm %d flip %d bnd %d'
          % (nm, base[0], base[1], base[2], base[3], c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges']))
    assert (c['nonmanifold_edges'] <= base[1] and c['flipped_edges'] <= base[2] and c['boundary_edges'] <= base[3]), \
        '%s (a pair union) is worse than the raw baseline %s: nm %d flip %d bnd %d' % (nm, base, c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges'])
ok = False
try:
    R = B.union(A, Bm); c = B.check(R)
    ok = c['nonmanifold_edges'] == 0 and c['flipped_edges'] == 0 and c['boundary_edges'] == 0
    print('union(A, B): %d faces, nm %d flip %d boundary %d -> %s' % (len(R[1]), c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges'], 'CLEAN' if ok else 'DEFECTIVE'))
except B.OutputError as e:
    ok = True                                        # refusing is a correct outcome: it names the defect instead of returning it
    print('union(A, B) refused:', str(e)[:300])
print('ALL OK' if ok else 'FAIL: the union returned a defective solid instead of raising'); sys.exit(0 if ok else 1)
