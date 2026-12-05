"""multires3: a cage edit that CHANGES TOPOLOGY, and what a re-projection does to the detail.

Run: python3 scripts/multires3_topo.py
Unit-free: every length is a model unit, every number a ratio or a count.

THE DESIGN, stated in LOG_multires1.md before this file existed. The hierarchy rests on one premise: a primary-form edit moves
cage VERTICES and leaves the face set alone, so the level-L mesh of the edited cage has the same vertices in the same order and
a per-vertex field has a home. A topology-changing edit removes that premise. Vertex identity is gone, so the only surviving
correspondence is SPATIAL: a point on the old detailed surface maps to a point on the new one, and the field has to be
TRANSFERRED. That makes the transfer part of the measurement, and it is reported in two pieces so a projection's own loss
cannot read as the hierarchy's:

  FLOOR   the same transfer run with no topology change (old detailed surface -> the OLD base): the projection machinery alone
  TOTAL   the transfer run across the topology change (old detailed surface -> the NEW base)
  EDIT    the difference between them is what the topology change itself contributes

  transfer(Vd_old, F_old, Vb, Fb)   for each vertex p of the new base, the nearest point q on the old detailed surface, and
                                    the offset (q - p) . n_new(p) - the field the new base must carry to reproduce the old
                                    detail where the surfaces agree, and a projection of it where they do not.

The edit is a real topology change on the cage: one quad face is replaced by a roof (4 new vertices, 5 faces, the face set
grows). The affected region is the part of the new base near that roof, and the detail there is measured separately from the
rest, because "detail survives everywhere except where you edited" and "detail survives everywhere" are different claims.

Predictions, committed in 56c1aff before this file existed: the floor is below 1e-2 relative on the broad band, above 0.5 on
the 0.09 band, and of order 1e-1 on the 0.25 band.
"""
import importlib.util
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import numpy as np
import multires1 as MR
import subdiv1 as SD
import spatial1 as SP
import thick1 as TK
import bool1

_spec = importlib.util.spec_from_file_location('subdiv1_chain', os.path.join(HERE, 'subdiv1_chain.py'))
CH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CH)

_spec2 = importlib.util.spec_from_file_location('multires2_chain', os.path.join(HERE, 'multires2_chain.py'))
M2 = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(M2)

LEVELS = (2, 3)
AFFECT_R = 0.45          # model units: "affected" is the new base within this distance of the roof's top centre


def extrude(V, Q, fi, h=0.35):
    """Replace face `fi` with a roof: its four corners are copied outward along the face normal, the face is removed, a top
    quad and four side quads take its place. A real topology change - the face set grows and four vertices did not exist."""
    V = np.asarray(V, float)
    Q = np.asarray(Q, int)
    f = Q[fi]
    n = np.cross(V[f[1]] - V[f[0]], V[f[3]] - V[f[0]])
    n = n / max(np.linalg.norm(n), 1e-300)
    top = V[f] + h * n
    base = len(V)
    V2 = np.vstack([V, top])
    keep = np.delete(Q, fi, axis=0)
    newf = [[base, base + 1, base + 2, base + 3]]
    for i in range(4):
        a, b = f[i], f[(i + 1) % 4]
        newf.append([a, b, base + (i + 1) % 4, base + i])
    Q2 = np.vstack([keep, np.asarray(newf, int)])
    return V2, Q2, dict(face=f.tolist(), normal=n, top_centre=top.mean(0), h=h)


def transfer(Vd, Fd, Vb, Fb):
    """The field the new base must carry: nearest point on the old detailed surface, offset along the new base normal."""
    Vb = np.asarray(Vb, float)
    nb = TK.vertex_normals(Vb, Fb)
    A, B, C = Vd[Fd[:, 0]], Vd[Fd[:, 1]], Vd[Fd[:, 2]]
    d = np.empty(len(Vb))
    for i, p in enumerate(Vb):
        d2, cp = SP.point_tri_dist2(p, A, B, C)
        q = cp[int(np.argmin(d2))]
        d[i] = float(np.dot(q - p, nb[i]))
    return d


def bands(V):
    return M2.band1(V) + M2.band2(V) + M2.band3(V)


def region(V, centre, r=AFFECT_R):
    return np.linalg.norm(np.asarray(V, float) - np.asarray(centre, float), axis=1) < r


def main():
    t_all = time.time()
    V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
    c0 = SD.cage_check(V, Q)
    print('cage before: %d quads, %d verts, euler %+d, %s'
          % (Q.shape[0], V.shape[0], V.shape[0] - Q.shape[0] * 1, 'CLOSED' if c0['closed'] else 'NOT CLOSED'), flush=True)

    # the face to extrude: the one whose centroid is highest, so the roof is on the top and nothing else is near it
    cen = V[Q].mean(1)
    fi = int(np.argmax(cen[:, 2]))
    V2, Q2, info = extrude(V, Q, fi)
    c1 = SD.cage_check(V2, Q2)
    print('cage after:  %d quads, %d verts, %s, %s; roof over face %d, h %.3f, top centre [%.3f %.3f %.3f]'
          % (Q2.shape[0], V2.shape[0], 'CLOSED' if c1['closed'] else 'NOT CLOSED',
             'MANIFOLD' if c1['manifold'] else 'NON-MANIFOLD', fi, info['h'], *info['top_centre']), flush=True)
    print('topology change: faces %+d, verts %+d - vertex identity is gone by construction, so the correspondence below is a '
          'projection and nothing else' % (Q2.shape[0] - Q.shape[0], V2.shape[0] - V.shape[0]), flush=True)
    print('')

    print('TRANSFER, per carrier and per band. THREE numbers, because two of them are geometry and one is detail:')
    print('   raw      the transferred field as-is - it carries the surface own displacement, which is not detail')
    print('   geom     the same transfer of the UNDETAILED old base: the pure geometry term')
    print('   detail   raw - geom, compared against the authored band at the new carrier: what detail the new base carries')
    print('   floor    the detail term with NO topology change, so the projection own error is visible on its own')
    print('   L  band   floor rel   detail rel  detail corr  amplitude   raw rel   geom max   t_floor s  t_total s')
    for L in LEVELS:
        Vb, Fb = MR.base(V, Q, L)
        Vn, Fn = MR.base(V2, Q2, L)
        m = region(Vn, info['top_centre'])
        d_geom = transfer(MR.apply(Vb, Fb, np.zeros(len(Vb)))[0], Fb, Vn, Fn)
        for name, fn in (('broad', M2.band1), ('0.25', M2.band2), ('0.09', M2.band3)):
            Vd_old, Fd_old = MR.apply(Vb, Fb, fn(Vb))
            t0 = time.perf_counter(); d_floor = transfer(Vd_old, Fd_old, Vb, Fb); t_floor = time.perf_counter() - t0
            t0 = time.perf_counter(); d_tot = transfer(Vd_old, Fd_old, Vn, Fn); t_tot = time.perf_counter() - t0
            d_detail = d_tot - d_geom
            sf = MR.survival(fn(Vb), d_floor)
            st = MR.survival(fn(Vn), d_detail)
            sr = MR.survival(fn(Vn), d_tot)
            print('   L%d %-6s %9.2e  %9.2e  %10.3f  %9.3f  %8.2e  %8.4f  %9.3f %9.3f'
                  % (L, name, sf['rel'], st['rel'], st['corr'], st['amplitude'], sr['rel'], np.abs(d_geom).max(), t_floor, t_tot),
                  flush=True)
            for nm, sel in (('AFFECTED', m), ('REST', ~m)):
                s2 = MR.survival(fn(Vn)[sel], d_detail[sel])
                print('        %-8s %4d of %4d verts: detail rel %8.3f  corr %6.3f  amplitude %6.3f'
                      % (nm, int(sel.sum()), len(sel), s2['rel'], s2['corr'], s2['amplitude']), flush=True)
            rn = bool1.check(MR.apply(Vn, Fn, d_tot))
            print('        the new detailed body with the transferred field: %s' % rn['verdict'], flush=True)
        print('        edit locality: the new base stands off the old surface by max %.4f overall and %.4f in the rest '
              '(%d of %d verts inside the affected radius)' % (np.abs(d_geom).max(), np.abs(d_geom[~m]).max(), int(m.sum()),
                                                               len(m)), flush=True)
        t0 = time.perf_counter(); _ = bands(Vn); t_syn_all = time.perf_counter() - t0
        t0 = time.perf_counter(); _ = bands(Vn[m]); t_syn_reg = time.perf_counter() - t0
        print('        re-synthesis measured: all %d verts %.5f s, the %d affected %.6f s (%.2f per cent of the vertices)'
              % (len(Vn), t_syn_all, int(m.sum()), t_syn_reg, 100.0 * m.sum() / len(m)), flush=True)
        print('', flush=True)

    print('NOT COVERED: one extrusion at one face; the transfer is nearest-point on the old DETAILED surface, which is the '
          'cheapest correspondence and not the only one; detail is re-synthesised analytically here (the bands are closed '
          'forms), so the re-synthesis cost is a lower bound on a sculpted band; no boolean in this run; no unit.')
    print('total %.2f s' % (time.time() - t_all))


if __name__ == '__main__':
    main()
