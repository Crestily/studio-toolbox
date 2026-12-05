"""The volume of the closed shell against the DENSITY OF THE INPUT LOOP, at a fixed refinement.

Why this exists: the shell claim compares the mesh volume to an independent quadrature, and the quadrature integrates over the
SAME loop the mesh is built from. That makes the claim conditional on the loop. Check 2 showed the volume moving with loop
density and not converged, so the honest sentence is not "the shell is correct" but "the mesher is correct for this loop, and
the loop itself is not converged". This measures the second half: densify the loop by Newton-projecting the midpoint of every
chord onto the intersection curve, rebuild the same body at a fixed refinement, and report the volume against loop density
with the ratio between successive densities.

Usage: REFINE=4 python3 scripts/trim1_loop_density.py
"""
import os
import sys
import time
import pickle
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'core'))
sys.path.insert(0, os.path.join(HERE, 'scenes'))
import trimbool1 as tb          # noqa: E402
import bool1                    # noqa: E402
import ssi1                     # noqa: E402
from trimbool1_bodies import hills, height_patch, closed_uvs   # noqa: E402
from ssi1_bodies import plane_patch                            # noqa: E402

Z0 = 10.0
REFINE = int(os.environ.get('REFINE', '4'))


def densify(S1, S2, params, d1, d2):
    """Insert the chord midpoints, each projected onto the intersection curve, so the new loop is on the SAME curve as the
    old one rather than on its chords."""
    n = len(params)
    out, worst = [], 0.0
    for i in range(n):
        a, b = params[i], params[(i + 1) % n]
        out.append(a)
        x, r, ok = ssi1._newton(S1, S2, 0.5 * (a + b), d1, d2)
        if not ok:
            raise RuntimeError('densify: Newton failed on the chord from sample %d' % i)
        worst = max(worst, float(abs(r)))
        out.append(x)
    return np.array(out, float), worst


def shell(S, loop, refine):
    t0 = time.time()
    top = tb.patch_tri(S, loop, refine=refine)
    bot = tb.patch_tri(S, loop, refine=0, z=Z0)
    bot['F'] = bot['F'][:, ::-1]
    V, F, merged = tb.weld_and_check([top, bot])
    t_build = time.time() - t0
    t1 = time.time()
    chk = bool1.check((V, F))
    return dict(faces=int(chk['tris']), vol=float(chk['volume']), boundary=int(chk['boundary_edges']),
                nonman=int(chk['nonmanifold_edges']), closed=chk['closed'], t_build=t_build,
                t_check=time.time() - t1)


def main():
    h2 = hills()
    H = height_patch(lambda x, y: float(h2(x, y)), name='hills')
    PL = plane_patch(Z0)
    d1 = H.domain() if hasattr(H, 'domain') else ((0.0, 1.0), (0.0, 1.0))
    d2 = PL.domain() if hasattr(PL, 'domain') else ((0.0, 1.0), (0.0, 1.0))
    st = pickle.load(open(os.path.join(HERE, 'out/ssi1_state.pkl'), 'rb'))
    Q = st['C']['store'][round(Z0 - st['C']['saddle'], 3)]
    br = [b for b in Q['branches'] if b['kind'] == 'closed'][0]
    params = np.asarray(br['params'], float)
    if np.allclose(params[0], params[-1]):
        params = params[:-1]
    # the intersection curve lives in the FOUR-DIMENSIONAL parameter of the pair: columns 0:2 are the hills surface's uv,
    # columns 2:4 the plane's. The loop handed to the mesher is the first pair.
    loop = params[:, :2]
    print('shell at refine %d, bases at refine 0, whole-loop patches (no seam)' % REFINE)
    print('| loop samples | projection residual | faces | volume | change from the previous density | ratio | boundary | non-manifold | closed | build s | check s |')
    print('|---|---|---|---|---|---|---|---|---|---|---|')
    vols = []
    for level in range(4):
        if level:
            params, worst = densify(H, PL, params, d1, d2)
            loop = params[:, :2]
        else:
            worst = float(max(abs(float(H.point(float(a), float(b))[2]) - Z0) for a, b in loop))
        r = shell(H, loop, REFINE)
        vols.append(r['vol'])
        if len(vols) == 1:
            change, ratio = '-', '-'
        else:
            d = vols[-1] - vols[-2]
            change = '%+.4f' % d
            if len(vols) >= 3 and (vols[-2] - vols[-3]) != 0.0:
                ratio = '%.3f' % abs(d / (vols[-2] - vols[-3]))
            else:
                ratio = '-'
        print('| %d | %.2e | %d | %.4f | %s | %s | %d | %d | %s | %.2f | %.2f |'
              % (len(loop), worst, r['faces'], r['vol'], change, ratio,
                 r['boundary'], r['nonman'], r['closed'], r['t_build'], r['t_check']))
        sys.stdout.flush()

if __name__ == '__main__':
    main()
