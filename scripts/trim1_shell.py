"""The four-patch shell (cap half A + cap half B + base half A + base half B) measured per refinement level.

The seam is the straight parameter line u = u_seam, and each crossing of the loop with that line is SOLVED ON THE SURFACE by
trimbool1.split_loop, not interpolated along the loop's chord in uv. That is the whole difference from the run that reported 8
boundary edges at every level: the chord interpolation put the cap's seam endpoints at z - 10 = +0.00778 and +0.02159 mm,
four orders of magnitude above the 1e-6 weld tolerance, while the base's seam endpoints sat at z = 10 exactly.

Reference for the volume is the independent quadrature of the same surface over the same loop, 1892.3590 mm3 (docs/LOG_trimbool1.md,
07:27) - a route that shares none of this mesher's machinery. The lens reference 1885.902 is retired (defect family F3).

Usage: python3 scripts/trim1_shell.py [levels...]     e.g. 0 1 2 3 4 5 6 7
"""
import os
import sys
import time
import pickle
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scenes'))
import trimbool1 as tb          # noqa: E402
import bool1                    # noqa: E402
from trimbool1_bodies import hills, height_patch, closed_uvs   # noqa: E402

Z0 = 10.0
V_QUAD = 1892.3590
K_BASE = 10


def load_loop(path='out/ssi1_state.pkl'):
    st = pickle.load(open(path, 'rb'))
    store, saddle = st['C']['store'], st['C']['saddle']
    Q = store[round(Z0 - saddle, 3)]
    return closed_uvs(Q)[0]


def seam_u(S, v_mid, x_plane=22.0):
    """u such that the surface's x at that u is x_plane, plus the check that x does not depend on v there."""
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if S.point(mid, v_mid)[0] < x_plane:
            lo = mid
        else:
            hi = mid
    u = 0.5 * (lo + hi)
    spread = max(abs(S.point(u, v)[0] - x_plane) for v in np.linspace(0.2, 0.8, 25))
    return u, spread


def seam_samples(sp, n):
    """The seam as a SAMPLED polyline in parameter space, interior samples only, running from the second crossing back to the
    first (the closing side of the region). A single chord is not the seam: the seam is a real 3D curve on the cap (z from 10
    up to 19.886 and back), and its chord lies in the base plane, which is exactly the base's own seam edge - so a chord makes
    the seam edge shared by FOUR faces and the audit reports it as non-manifold. Sampled, the cap's seam is a curve above the
    base and the two are separate edges, each shared by two faces."""
    if n < 3:
        return np.zeros((0, 2))
    a, b = sp['crossings'][1], sp['crossings'][0]
    w = np.linspace(1.0, 0.0, n)[1:-1]
    q = a[None, :] + w[:, None] * (b - a)[None, :]
    q[:, sp['axis']] = sp['value']
    return q


N_SEAM = int(os.environ.get('NSEAM', '24'))


def build(S, loop, u_seam, refine, n_seam=None, k_base=K_BASE):
    n_seam = N_SEAM if n_seam is None else n_seam
    t0 = time.time()
    sp = tb.split_loop(S, loop, lambda q: float(S.point(float(q[0]), float(q[1]))[2]) - Z0,
                       axis=0, value=u_seam, tol=1e-12, label='cap z=10 level set')
    sA = seam_samples(sp, n_seam)
    regA = np.vstack([sp['A'], sA])
    regB = np.vstack([sp['B'], sA[::-1]])
    topA = tb.patch_tri(S, regA, refine=refine)
    topB = tb.patch_tri(S, regB, refine=refine)
    # THE BASES ARE patch_tri AT refine 0, not patch_open's concentric rings. patch_open shrinks every ring toward ONE
    # interior seed, which is only valid for a star-shaped region, and a half-loop is not: measured here, patch_open on the
    # two halves gives 35 non-manifold edges and a volume of 1.52 mm3 at refine 0 - the rings self-intersect. A base is flat,
    # so its volume is exactly minus ten times its footprint whatever its triangulation, and patch_tri has no seed.
    botA = tb.patch_tri(S, regA, refine=0, z=Z0); botA['F'] = botA['F'][:, ::-1]
    botB = tb.patch_tri(S, regB, refine=0, z=Z0); botB['F'] = botB['F'][:, ::-1]
    V, F, merged = tb.weld_and_check([topA, topB, botA, botB])
    t_build = time.time() - t0
    t1 = time.time()
    chk = bool1.check((V, F))
    t_check = time.time() - t1
    return dict(sp=sp, merged=merged, chk=chk, t_build=t_build, t_check=t_check,
                faces=int(chk['tris']), verts=int(chk['verts']), vol=float(chk['volume']))


def build_whole(S, loop, refine):
    """The SAME body with no seam at all: the cap is one patch over the whole loop and the base is one patch under it.

    The four-patch split was a workaround for patch_open's concentric rings, which need a star-shaped region; patch_tri has no
    such requirement, so a seam is not needed to build this body. That matters because a seam is not free: a straight seam line
    carries collinear boundary samples, patch_tri reinserts them, and the triangles between them have zero area in parameter
    space - which is where the first-order volume rate came from.
    """
    t0 = time.time()
    top = tb.patch_tri(S, loop, refine=refine)
    bot = tb.patch_tri(S, loop, refine=0, z=Z0)
    bot['F'] = bot['F'][:, ::-1]
    V, F, merged = tb.weld_and_check([top, bot])
    t_build = time.time() - t0
    t1 = time.time()
    chk = bool1.check((V, F))
    t_check = time.time() - t1
    return dict(merged=merged, chk=chk, t_build=t_build, t_check=t_check, faces=int(chk['tris']),
                verts=int(chk['verts']), vol=float(chk['volume']))


def main(argv):
    levels = [int(a) for a in argv[1:]] or [0, 1, 2, 3, 4]
    h2 = hills()
    S = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    loop = load_loop()
    u_mid = 0.5 * (loop[:, 0].min() + loop[:, 0].max())
    v_mid = 0.5 * (loop[:, 1].min() + loop[:, 1].max())
    u22, spread = seam_u(S, v_mid)
    print('loop: %d samples, u %.6f..%.6f, v %.6f..%.6f' % (len(loop), loop[:, 0].min(), loop[:, 0].max(),
                                                           loop[:, 1].min(), loop[:, 1].max()))
    print('seam: the plane x = 22 is u = %.9f (x varies by %.2e over v at that u, so the seam is that parameter line)' % (u22, spread))
    print('seam: u = mid of the loop range would be %.9f, which is NOT the x = 22 cut; this run uses the plane cut.' % u_mid)
    sp0 = tb.split_loop(S, loop, lambda q: float(S.point(float(q[0]), float(q[1]))[2]) - Z0,
                        axis=0, value=u22, tol=1e-12, label='cap z=10 level set')
    print('seam crossings solved on the surface:')
    for i in range(2):
        q = sp0['crossings'][i]
        p = S.point(float(q[0]), float(q[1]))
        print('   uv (%+.6f, %+.6f) -> 3D [%.4f, %.4f, %.6f]  z - 10 = %+.3e  resid %.3e  (%d bisections)'
              % (q[0], q[1], p[0], p[1], p[2], p[2] - Z0, sp0['resid'][i], sp0['iterations'][i]))
    print('   residual at the loop own samples: %.3e   (the loop IS on the level set; the chord interpolation was not)' % sp0['loop_resid'])
    print('')
    print('| refine | faces | volume | error vs quadrature %.4f | %% | boundary | non-manifold | flipped | closed | build s | check s |'
          % V_QUAD)
    print('|---|---|---|---|---|---|---|---|---|---|---|')
    loopn = int(os.environ.get('LOOPN', '0') or 0)
    if loopn:
        import trim1_loop_density as tld
        import ssi1
        from ssi1_bodies import plane_patch
        PL = plane_patch(Z0)
        d1 = S.domain() if hasattr(S, 'domain') else ((0.0, 1.0), (0.0, 1.0))
        d2 = PL.domain() if hasattr(PL, 'domain') else ((0.0, 1.0), (0.0, 1.0))
        st = pickle.load(open('out/ssi1_state.pkl', 'rb'))
        Q = st['C']['store'][round(Z0 - st['C']['saddle'], 3)]
        br = [b for b in Q['branches'] if b['kind'] == 'closed'][0]
        prm = np.asarray(br['params'], float)
        if np.allclose(prm[0], prm[-1]):
            prm = prm[:-1]
        while len(prm) < loopn:
            prm, _w = tld.densify(S, PL, prm, d1, d2)
        loop = prm[:, :2]
        print('loop densified to %d samples' % len(loop))
    whole = os.environ.get('WHOLE', '') not in ('', '0')
    if whole:
        print('MODE: whole-loop patches, no seam (the split is not needed with patch_tri)')
    for lv in levels:
        r = build_whole(S, loop, lv) if whole else build(S, loop, u22, lv)
        chk = r['chk']
        print('| %d | %d | %.4f | %+.4f | %+.4f | %d | %d | %d | %s | %.2f | %.2f |'
              % (lv, r['faces'], r['vol'], r['vol'] - V_QUAD, 100.0 * (r['vol'] - V_QUAD) / V_QUAD,
                 int(chk['boundary_edges']), int(chk['nonmanifold_edges']), int(chk['flipped_edges']),
                 chk['closed'], r['t_build'], r['t_check']))
        sys.stdout.flush()


if __name__ == '__main__':
    main(sys.argv)
