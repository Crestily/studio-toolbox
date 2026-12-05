"""Each HALF of the seam route as its own closed body, so the seam assembly is separated from the meshing.

The seam route converges at ~0.40 per doubling after the boundary fix while the same region as ONE patch converges at 0.25
(the square in scripts/trim1_straightedge.py: 0.248 / 0.252 / 0.260, and the whole-loop route at 0.26). Two explanations are
still open: the half region itself (a curved arc plus a straight seam line in one boundary) meshes first order, or each half
meshes second order and the loss happens in the ASSEMBLY - the weld of the two caps' seam curves and the base's seam chord.

This measures it directly: each half as cap + base + a wall around its whole boundary, closed on its own, against the exact
volume of that half region. No weld between the halves at all.

The cross-check that makes both references trustworthy: the two halves' references must SUM to the whole loop's reference,
1892.369709189 mm3, because they are adjacent polygons integrated by the same rule. If they do not sum to it, the split is
wrong and no rate below means anything.

Usage: python3 scripts/trim1_halfbody.py [levels...]   (default 2 3 4 5)
"""
import os
import sys
import time
import pickle
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('core', 'scenes', 'scripts'):
    sys.path.insert(0, os.path.join(HERE, d))
import trimbool1 as tb          # noqa: E402
import bool1                    # noqa: E402
import trim1_quad as tq         # noqa: E402
from trimbool1_bodies import hills, height_patch, closed_uvs   # noqa: E402

Z0 = 10.0
V_WHOLE = 1892.369709189        # the whole loop, conforming quadrature, independent of N
N_SEAM = int(os.environ.get('NSEAM', '24'))
N_REF = int(os.environ.get('NREF', '80'))


def load_loop(path='out/ssi1_state.pkl'):
    st = pickle.load(open(os.path.join(HERE, path), 'rb'))
    Q = st['C']['store'][round(Z0 - st['C']['saddle'], 3)]
    return closed_uvs(Q)[0]


def seam_u(S, v_mid, x_plane=22.0):
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if S.point(mid, v_mid)[0] < x_plane:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def seam_samples(sp, n):
    if n < 3:
        return np.zeros((0, 2))
    a, b = sp['crossings'][1], sp['crossings'][0]
    w = np.linspace(1.0, 0.0, n)[1:-1]
    q = a[None, :] + w[:, None] * (b - a)[None, :]
    q[:, sp['axis']] = sp['value']
    return q


def half_body(S, reg, refine):
    """cap + base at z0 + a wall around the half's whole boundary (the seam included), wound outward."""
    top = tb.patch_tri(S, reg, refine=refine)
    bot = tb.patch_tri(S, reg, refine=0, z=Z0)
    rt = [int(i) for i in top['rim']]
    rb = [int(i) for i in bot['rim']]
    if len(rt) != len(rb):
        raise ValueError('rims differ in length: %d vs %d' % (len(rt), len(rb)))
    V = np.vstack([top['V'], bot['V']])
    F = [tuple(int(x) for x in f) for f in top['F']]
    F += [tuple(int(x) + len(top['V']) for x in f[::-1]) for f in bot['F']]
    for k in range(len(rt)):
        a, b = rt[k], rt[(k + 1) % len(rt)]
        c, d = rb[(k + 1) % len(rt)] + len(top['V']), rb[k] + len(top['V'])
        out = np.array([V[b][1] - V[a][1], -(V[b][0] - V[a][0]), 0.0])
        if float(np.dot(np.cross(V[b] - V[a], V[d] - V[a]), out)) < 0.0:
            F.append((a, b, c)); F.append((a, c, d))
        else:
            F.append((a, c, b)); F.append((a, d, c))
    return np.array(V, float), np.array(F, int), top


def main(argv):
    levels = [int(a) for a in argv[1:]] or [2, 3, 4, 5]
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    loop = load_loop()
    v_mid = 0.5 * (loop[:, 1].min() + loop[:, 1].max())
    u22 = seam_u(S, v_mid)
    sp = tb.split_loop(S, loop, lambda q: float(S.point(float(q[0]), float(q[1]))[2]) - Z0,
                       axis=0, value=u22, tol=1e-12, label='cap z=10 level set')
    sA = seam_samples(sp, N_SEAM)
    regA = np.vstack([sp['A'], sA])
    regB = np.vstack([sp['B'], sA[::-1]])
    print('loop %d samples, seam %d interior samples, halves of %d and %d boundary samples'
          % (len(loop), len(sA), len(regA), len(regB)))

    refs = {}
    for name, reg in (('A', regA), ('B', regB)):
        t0 = time.time()
        v, _t, nc = tq.quad_conforming(S, reg, z0=Z0, N=N_REF)
        refs[name] = float(v)
        print('half %s reference %.9f mm3 (%d cells, %.1f s)' % (name, refs[name], nc, time.time() - t0))
        sys.stdout.flush()
    tot = refs['A'] + refs['B']
    print('sum of the two halves %.9f vs the whole loop %.9f -> difference %.2e (a split that does not sum is not a split)'
          % (tot, V_WHOLE, tot - V_WHOLE))
    print('')

    print('| half | refine | faces | volume | error | ratio | bnd | nonmf | closed | build s |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    prev = {}
    for name, reg in (('A', regA), ('B', regB)):
        for lv in levels:
            t0 = time.time()
            V, F, _top = half_body(S, reg, lv)
            chk = bool1.check((V, F))
            dt = time.time() - t0
            e = float(chk['volume']) - refs[name]
            r = abs(e / prev[name]) if prev.get(name) else None
            print('| %s | %d | %d | %.6f | %+.6f | %s | %d | %d | %s | %.2f |'
                  % (name, lv, int(chk['tris']), float(chk['volume']), e,
                     ('%.3f' % r) if r else '-', int(chk['boundary_edges']),
                     int(chk['nonmanifold_edges']), chk['closed'], dt))
            sys.stdout.flush()
            prev[name] = e
    print('')
    print('0.25 per doubling here means each half meshes second order on its own, so the seam ASSEMBLY is what is left.')
    print('0.40 here means the half region itself is first order and the assembly is innocent.')


if __name__ == '__main__':
    main(sys.argv)
