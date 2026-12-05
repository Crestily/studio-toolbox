"""core/formcheck1.py _nesting_depth (one pass per representative) must give EXACTLY the depths the per-pair ray cast gave.

component_roles was vectorised because a hollow shell that fragments into 624 components cost 61.8 s in Mesh() (388,752 per-pair calls).
The algorithm is kept; this pin is what keeps it honest: on meshes whose depths are NOT all zero (concentric spheres, a sphere in a
sphere, siblings, a cavity in a cavity) the new function must equal the reference loop over _inside_component, component by
component, and component_roles(M) must return the same depths. An all-zero depth column would pass a function that returns zeros, so
every case asserts the depths it expects to see as well as the agreement."""
import os
import sys
import numpy as np

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import iso1
import formcheck1 as FC


def chk(label, cond):
    print(('PASS ' if cond else 'FAIL ') + label)
    assert cond, label


def sph(c, r, h=0.03):
    lo = np.array(c) - r - 0.1
    hi = np.array(c) + r + 0.1
    ax = [np.arange(lo[i], hi[i], h) for i in range(3)]
    X, Y, Z = np.meshgrid(*ax, indexing='ij')
    g = np.linalg.norm(np.stack([X, Y, Z], -1) - np.array(c), axis=-1) - r
    return iso1.isosurface(g, lo=lo, h=h, level=0.0)


def merged(parts):
    V, F, o = [], [], 0
    for c, r in parts:
        v, f = sph(c, r)
        V.append(v)
        F.append(f + o)
        o += len(v)
    return FC.Mesh(np.vstack(V), np.vstack(F))


def reference(M, reps):
    n = len(M.comp_closed)
    out = np.zeros(n, int)
    for c in range(n):
        for o in range(n):
            if o != c and M.comp_closed[o]:
                out[c] += int(FC._inside_component(M.V, M.F[M.face_comp == o], reps[c]))
    return out


CASES = [('four concentric spheres', [((0, 0, 0), r) for r in (0.2, 0.4, 0.6, 0.8)], [3, 2, 1, 0]),
         ('nested plus siblings', [((0, 0, 0), 0.9), ((0.4, 0, 0), 0.25), ((-0.4, 0, 0), 0.25), ((0.4, 0, 0), 0.1), ((3, 0, 0), 0.3)],
          [0, 1, 1, 2, 0]),
         ('cavity in a cavity', [((0, 0, 0), 1.0), ((0, 0, 0), 0.8), ((0, 0, 0), 0.6), ((0.1, 0, 0), 0.3), ((2.5, 0, 0), 0.2),
                                 ((2.5, 0, 0), 0.1)], [0, 1, 2, 3, 0, 1])]
for name, parts, want in CASES:
    M = merged(parts)
    n = len(M.comp_closed)
    reps = np.array([M.V[np.unique(M.F[M.face_comp == c][:, 0])[0]] for c in range(n)])
    ref = reference(M, reps)
    new = FC._nesting_depth(M.V, M.F, M.face_comp, M.comp_closed, reps)
    chk('%s: the depths are the expected %s, not all zero' % (name, want), sorted(ref.tolist()) == sorted(want) and ref.max() > 0)
    chk('%s: _nesting_depth equals the per-pair reference on all %d components' % (name, n), bool((new == ref).all()))
    chk('%s: component_roles(M) returns those depths' % name, bool((FC.component_roles(M)['depth'] == ref).all()))
    chk('%s: role is cavity exactly where the depth is odd' % name,
        bool((np.array(FC.component_roles(M)['role']) == np.where(ref % 2 == 0, 'solid', 'cavity')).all()))
# THE COMPONENT'S OWN CROSSING MUST NOT COUNT. A point on a sphere whose fixed ray heads INTO the sphere crosses its own surface once,
# so a version that forgets to exclude o == c reads one deeper. The representatives above never did that (a mutation that dropped
# the exclusion passed), so here each representative is the vertex whose ray goes inward.
d = np.random.default_rng(7).normal(size=3)
d /= np.linalg.norm(d)
M = merged(CASES[0][1])
n = len(M.comp_closed)
inward = []
for c in range(n):
    vids = np.unique(M.F[M.face_comp == c])
    inward.append(M.V[vids[np.argmin((M.V[vids] - M.V[vids].mean(0)) @ d)]])
inward = np.array(inward)
own = [int(FC._inside_component(M.V, M.F[M.face_comp == c], inward[c])) for c in range(n)]
ref = reference(M, inward)
new = FC._nesting_depth(M.V, M.F, M.face_comp, M.comp_closed, inward)
chk('the inward-ray representatives DO cross their own sphere (own parity %s), so the exclusion is exercised' % own, all(o == 1 for o in own))
chk('and the depths are still %s: the own crossing is excluded (new %s, reference %s)' % (CASES[0][2], new.tolist(), ref.tolist()),
    bool((new == ref).all()) and new.tolist() == CASES[0][2])
# an open (non-closed) component must not count as a container, as in the pair loop's `comp_closed[o]` test
Vo, Fo = sph((0, 0, 0), 0.5)
Vi, Fi = sph((0, 0, 0), 0.2)
keep = np.nonzero(np.arange(len(Fo)) % 7 != 0)[0]          # punch holes: the outer shell is now open
Mo = FC.Mesh(np.vstack([Vo, Vi]), np.vstack([Fo[keep], Fi + len(Vo)]))
nO = len(Mo.comp_closed)
repsO = np.array([Mo.V[np.unique(Mo.F[Mo.face_comp == c][:, 0])[0]] for c in range(nO)])
refO = reference(Mo, repsO)
chk('an OPEN outer shell is not a container: reference and new agree (%s, closed=%s)' % (refO.tolist(), list(Mo.comp_closed)),
    bool((FC._nesting_depth(Mo.V, Mo.F, Mo.face_comp, Mo.comp_closed, repsO) == refO).all()) and not all(Mo.comp_closed))
print('all passed')
