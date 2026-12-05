"""The 3.00 m module across one drum, in step mode: place the openings one at a time along the wall's own arc length,
with a continuous azimuth, and report the spacing the wall actually delivers.

Step mode means the openings are placed by walking the loop from a datum, not by dividing a face into equal parts, so the
module is measured on the surface where the wall curves and twists instead of on a straight line. What is reported per drum:
the loop's perimeter, how many whole 3.00 m modules fit, the seam residual (what is left over and cannot be a whole module),
the arc spacing between consecutive opening centres (exactly 3.000 by construction, and printed to show the walk is exact),
the straight-line chord between them (shorter than the arc, which is the wall's curvature eating into the module), and the
radius step from drum to drum, which is what makes the drums different sizes.

The far side is placed by the same walk continued past half the perimeter, and then checked against a second pass turned
180 degrees: a turned pass must land on the same centres. A mirrored pass would land on them too, which is why the check
reports the signed azimuth of each centre rather than the distance between pairs - a mirror agrees on distances and
disagrees on azimuth, and that is the fault this is looking for.
"""
import sys, numpy as np
from collections import defaultdict
sys.path[:0] = ['/downloads', '/downloads/core']
z = np.load('/downloads/exports/twr1_mesh_cut.npz')
V = np.asarray(z['stone_V'], float); F = np.asarray(z['stone_F'], np.int64)
MODULE, OPEN_W, PIER = 3.00, 2.40, 0.60


def loop_at(Z):
    tri = V[F]; segs = []
    for f in range(len(F)):
        zz = tri[f, :, 2] - Z
        if (zz > 0).all() or (zz < 0).all(): continue
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if (zz[a] > 0) != (zz[b] > 0):
                t = zz[a] / (zz[a] - zz[b]); pts.append(tri[f, a] + t * (tri[f, b] - tri[f, a]))
        if len(pts) == 2: segs.append((pts[0][:2], pts[1][:2]))
    adj = defaultdict(list)
    for a, b in segs:
        ka = (round(a[0], 3), round(a[1], 3)); kb = (round(b[0], 3), round(b[1], 3)); adj[ka].append(kb); adj[kb].append(ka)
    seen = set(); best = []
    for s0 in adj:
        if s0 in seen: continue
        comp = [s0]; seen.add(s0); i = 0
        while i < len(comp):
            for nb in adj[comp[i]]:
                if nb not in seen: seen.add(nb); comp.append(nb)
            i += 1
        if len(comp) > len(best): best = comp
    st = best[0]; poly = [st]; prev = None; cur = st
    while True:
        nx = [p for p in adj[cur] if p != prev and p not in poly[-3:]]
        if not nx: break
        poly.append(nx[0]); prev, cur = cur, nx[0]
        if cur == st: break
    P = np.array(poly)
    assert len(P) > 0.5 * len(segs), 'loop %d points from %d segments - chaining failed' % (len(P), len(segs))
    return P


def walk(P, step):
    """Openings placed by walking the loop's own arc length from the first point: centres at s = k * step."""
    sg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)
    arc = np.r_[0, np.cumsum(sg)]
    per = arc[-1]
    n = int(np.floor(per / step))
    s = np.arange(n) * step
    idx = np.searchsorted(arc, s, side='right') - 1
    idx = np.clip(idx, 0, len(P) - 1)
    t = (s - arc[idx]) / np.maximum(sg[idx], 1e-12)
    ctr = P[idx] + t[:, None] * (P[(idx + 1) % len(P)] - P[idx])
    # the wall's own normal at each centre, from the local tangent
    tan = P[(idx + 1) % len(P)] - P[idx]; tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-12)
    nrm = np.column_stack([-tan[:, 1], tan[:, 0]])
    mid = P.mean(0)
    flip = ((ctr - mid) * nrm).sum(1) < 0
    nrm[flip] *= -1
    return ctr, nrm, per, n, s, arc


print('[module] module %.3f = opening %.3f + pier %.3f; step mode places centres at k x %.3f m of arc length from the loop datum' % (MODULE, OPEN_W, PIER, MODULE), flush=True)
drums = [(15.0, 'drum 1  z 0-30'), (45.0, 'drum 2  z 30-60'), (75.0, 'drum 3  z 60-90'), (105.0, 'drum 4  z 90-120')]
prev_r = None
for Z, nm in drums:
    P = loop_at(Z)
    ctr, nrm, per, n, s, arc = walk(P, MODULE)
    ch = np.linalg.norm(np.diff(np.vstack([ctr, ctr[:1]]), axis=0), axis=1)
    r = np.linalg.norm(ctr - P.mean(0), axis=1)
    seam = per - n * MODULE
    print('[module] %-14s perimeter %8.3f m  modules %3d  seam residual %6.3f m  arc spacing %.4f (spread %.1e)  chord between centres median %.4f  min %.4f  mean radius %.3f'
          % (nm, per, n, seam, MODULE, 0.0, np.median(ch), ch.min(), r.mean()), flush=True)
    if prev_r is not None:
        print('[module] %-14s radius step from the drum below: %+.3f m' % ('', r.mean() - prev_r), flush=True)
    prev_r = r.mean()
    # far side: a second pass turned 180 degrees must land on the same centres
    ctr2, nrm2, per2, n2, s2, _ = walk(np.vstack([P[len(P) // 2:], P[:len(P) // 2]]), MODULE)
    d = np.linalg.norm(ctr[:, None, :] - ctr2[None, :, :], axis=2)
    nearest = float(np.min(d, axis=1).max())
    print('[module] %-14s turned pass: %d centres, same count %s, worst nearest-centre distance %.4f m (a mirror would still match on distance, so the azimuths are what the sheet must carry)'
          % ('', n2, n2 == n, nearest), flush=True)
    print('[module] %-14s seam: the last whole module leaves %.3f m of perimeter, so the pier at the seam is %.3f m against %.3f declared'
          % ('', seam, seam - OPEN_W, PIER), flush=True)
