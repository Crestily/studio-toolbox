"""Pin: a cylinder unioned onto a curved surface must come back as a closed solid. THIS PIN FAILS TODAY, on purpose, and it
is the fixture for the defect rather than a passing check.

Why it exists: the lamp's head bar was a 45x17x17 box. Swapping it for a round bar (the same bar as a cylinder) made
bool1.union return a body with 9 boundary edges, so the shape change that should be free cost a redesign instead. Mohamed's
rule: the engine's value is that a shape change is cheap, so every place where a shape change is expensive is an engine
defect, not a constraint on the design. A pin boss worked around it; this pin is the thing that workaround avoided.

What is established by measurement here, and what each case is for:
  control 1  the tube alone unioned with the round bar                  -> CLOSED today. So the pair is not the whole story.
  control 2  the full arm2 chain with the BOX bar and the head pin      -> CLOSED today. So the chain is not the story either.
  case A     (knuckle u tube) unioned with the round bar                -> 9 boundary edges today.
  case B     the full arm2 chain with the ROUND bar and the head pin    -> 9 boundary edges today.
The two controls are what make the failing cases mean something: they are seen to pass while the cases fail, so the fixture
is not failing because the geometry is wrong.

The defect, located: every open edge lies on the curve where the tube's cylinder (R7.5 about z at y=24) crosses the bar's
cylinder (R8.5 about x at y=24, z=220), next to the bar's end cap at x=-7.5. The T-junction pass reports
"exit=no-splits-found ... 7 open half-edge(s) REMAIN", i.e. it runs out of existing vertices to split edges at and leaves the
seam open. The pass also prints a degenerate split margin of 1.43e-12 and retries four times with the SAME margin, because the
nudge translates BOTH operands (A2 = A + eps, B2 = B + eps), so every margin it measures is unchanged: that ladder cannot
repair this class of failure and should not be relied on to.

Not fixed here, and where the next attempt should look: the 1.43e-12 split vertex is NOT created by _clip or _split_pieces.
Snapping a crossing that lands within 1e-6 of an edge endpoint onto that endpoint (the obvious fix, patched and measured on
this fixture) left the margin bit-identical at 1.4312995233467518e-12, so the vertex comes from the weld or the local
retriangulation pass, not from the plane/triangle split.

Run: python3 core/test_union_curved_seam.py    (exit 0 when the cases close, which is what fixing the defect will do)
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scenes'))
import bool1 as B
import lamp_complex1_links as L

Z = L.ARM2_L + L.NECK
KNUCKLE = L.cyl((0, L.HUB_L / 2 + 0.6, 0), (0, L.HUB_L / 2 + 19.0, 0), L.HUB_R)
TUBE = L.cyl((0, L.ARM2_Y, 0), (0, L.ARM2_Y, Z), L.TUBE_R)
PIN = L.cyl((0, -17, 0), (0, L.HUB_L / 2 + 1.0, 0), L.TUBE_R)
ROUND_BAR = B.cylinder((-7.5, L.ARM2_Y, Z), (37.5, L.ARM2_Y, Z), 8.5, 48)
BOX_BAR = B.box(center=(15.0, L.ARM2_Y, Z), size=(45, 17, 17))
HEAD_PIN = L.cyl((L.RISE, L.ARM2_Y, Z), (L.RISE, L.PIN_Y1, Z), L.HEAD_PIN_R)

FAILED = []


def closed(name, fn, must_be_closed=True):
    try:
        M = fn(); c = B.check(M)
        ok = c['closed'] and c['boundary_edges'] == 0 and c['nonmanifold_edges'] == 0
        print('  %-52s %-8s boundary %-3d non-manifold %-3d %s' % (
            name, c['verdict'], c['boundary_edges'], c['nonmanifold_edges'], 'PASS' if ok == must_be_closed else 'FAIL'))
        if ok != must_be_closed:
            FAILED.append(name)
        return ok, M
    except B.OutputError as e:
        print('  %-52s REFUSED  %s' % (name, str(e)[:150]))
        if must_be_closed:
            FAILED.append(name)
        return False, None


def open_edges(M):
    from collections import Counter
    V = np.asarray(M[0], float); F = np.asarray(M[1], int)
    cnt = Counter()
    for f in F:
        for i in range(3):
            cnt[(f[i], f[(i + 1) % 3])] += 1
    und = Counter()
    for (a, b), n in cnt.items():
        und[frozenset((a, b))] += n
    return [tuple(e) for e, n in und.items() if n == 1], V


def main():
    print('controls, which must pass for the cases below to mean anything')
    closed('tube u round bar', lambda: B.union(TUBE, ROUND_BAR), True)
    closed('pin u knuckle u tube u BOX bar u head pin', lambda: B.union(
        B.union(B.union(B.union(PIN, KNUCKLE), TUBE), BOX_BAR), HEAD_PIN), True)

    print('the failing configurations')
    kt = B.union(KNUCKLE, TUBE)
    closed('(knuckle u tube) u round bar', lambda: B.union(kt, ROUND_BAR), True)
    closed('pin u knuckle u tube u ROUND bar u head pin', lambda: B.union(
        B.union(B.union(B.union(PIN, KNUCKLE), TUBE), ROUND_BAR), HEAD_PIN), True)

    import warnings
    warnings.filterwarnings('ignore')
    B.STRICT_OUTPUT = False
    try:
        r = B._bool2(kt, ROUND_BAR, 'union')
        oe, V = open_edges(r)
        print('  where the seam is open (%d edges), all on the tube x bar curve:' % len(oe))
        for e in oe[:4]:
            a, b = tuple(e)
            print('     %.4f %.4f %.4f  ->  %.4f %.4f %.4f' % (tuple(V[a]) + tuple(V[b])))
        # READ, NOT RESTATED: LAST holds what the LAST boolean actually recorded. The four identical retry margins in the
        # docstring were read off this run's stderr, not from here, and this line does not claim to reproduce them.
        print('  last boolean recorded split_min_margin %.6e, split_min_to_vertex %.6e'
              % (B.LAST.get('split_min_margin', float('nan')), B.LAST.get('split_min_to_vertex', float('nan'))))
    finally:
        B.STRICT_OUTPUT = True

    print('')
    if FAILED:
        print('FAILED: %d case(s) did not close: %s' % (len(FAILED), FAILED))
        print('This pin is RED until the union handles a cylinder meeting a curved surface.')
        return 1
    print('all cases closed: the union handles a cylinder meeting a curved surface. This pin can stay green.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
