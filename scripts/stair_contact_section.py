"""The contact sheet: the rail's height above the nosing line, as a SECTION at two stations.

Why this sheet exists. The height claim has rested on bool1.inside - a membership test at 27 of 33 top-ring vertices -
and the instrument behind that test is being replaced. A height belongs on a drawing: a radial vertical plane through
the stair's axis cuts the rail and the tread it passes, and the vertical distance from the nosing to the rail's top is
then a straight line on the sheet, measured back out of the saved pixels.

Two stations, because the claim is that the height is CONSTANT along the run and one station cannot show constancy.

Camera: elevation 0, looking along the section plane's normal. At elevation 0 the image's vertical axis IS world z, so a
vertical distance on the sheet is undistorted and needs no foreshortening correction - which is the whole point of a
sheet whose subject is one vertical dimension.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE, os.path.join(ROOT, 'scenes')]

import repair_force            # noqa: E402  forces bool1's repair ON; see scripts/repair_force.py
from repair_capture import build_capturing, repair_line   # noqa: E402

import stair_rail as R                     # noqa: E402
import stair_spiral as S                   # noqa: E402
import stair_section_panels as SP2         # noqa: E402


def tread_normal(TV, TF, Q, radius=0.20):
    """The tread's top face, selected by CONTAINING the datum in plan - a membership test, not a proximity test.

    Returns (normal, area, centroid) of the largest upward-facing triangle whose plan projection contains Q's plan
    position. A proximity test (nearest centroid) can pick a face the datum is not on; containment cannot.
    """
    tri = TV[TF]
    N = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = 0.5 * np.linalg.norm(N, axis=1)
    ok = area > 1e-12
    tri, N, area = tri[ok], N[ok], area[ok]
    n = N / (2 * area)[:, None]
    q = np.asarray(Q[:2], float)
    a, b, c = tri[:, 0, :2], tri[:, 1, :2], tri[:, 2, :2]

    def side(p1, p2):
        return (q[0] - p2[:, 0]) * (p1[:, 1] - p2[:, 1]) - (p1[:, 0] - p2[:, 0]) * (q[1] - p2[:, 1])

    d = [side(a, b), side(b, c), side(c, a)]
    pos = (d[0] > 0) | (d[1] > 0) | (d[2] > 0)
    neg = (d[0] < 0) | (d[1] < 0) | (d[2] < 0)
    inside = ~(pos & neg)
    # CONTAINMENT IN PLAN IS NOT ENOUGH: every tread is stacked above the last, so the datum's plan position is inside
    # every tread's top face. The face must also be at the datum's height, which is a second membership test, not a
    # preference - the first version returned the tread at z = 2.09 m.
    cz = tri.mean(axis=1)[:, 2]
    cand = np.nonzero(inside & (n[:, 2] > 0.5) & (np.abs(cz - Q[2]) < 0.05))[0]
    if not len(cand):
        return None
    k = cand[np.argmax(area[cand])]
    return n[k], float(area[k]), tri[k].mean(axis=0)


def station(i):
    """Nosing azimuth, nosing point and rail-top point for tread i (the nosing is the leading edge at radius R_OUT)."""
    ph = i * S.DTH
    z_n = S.RISE * (i + 1)
    P = np.array([S.R_OUT * np.cos(ph), S.R_OUT * np.sin(ph), z_n])
    rc = R.z_rail_centre(ph)
    return ph, P, rc


def cut_all(parts, ph, max_edge):
    # n points AWAY from the tread at azimuth ph, so the tread's body is the half that is kept and its cut face
    # (which contains the nosing corner) faces the camera. Keeping the other half leaves only the nosing edge, a
    # zero-width sliver, because the tread occupies ph..ph+pitch.
    n = np.array([np.sin(ph), -np.cos(ph), 0.0])
    out, info = [], {}
    # EACH PART GETS ITS OWN CUT ID: two parts sharing one id makes the read-back unable to tell the newel's cut face
    # (which spans the whole height) from the rail's (a 50 mm disc over the nosing). 10 newel, 11 rail, 12 treads.
    groups = [('newel', parts['stair_parts']['newel'], 0, 10),
              ('treads', parts['stair_parts']['treads'], 2, 12),
              ('rail', parts['rail'], 0, 11)]
    for name, (V, F), own, cut in groups:
        V2, F2, g2, inf = SP2.section_part(V, F, (0, 0, 0), n, max_edge)
        info[name] = inf
        out.append((V2, F2, np.where(g2, cut, own)))
    return out, info, n


def measure(png, scale, P, rc, Rm, ctr, expect_m, R_C=1.188):
    """Read the nosing-to-rail-top distance back out of the saved file, by FACE IDENTITY, not by topmost solid.

    The previous version asked "what is the highest solid pixel", and on a section that keeps the WHOLE rail that is the
    far side of the rail sweeping overhead, not the rail over this nosing. The rasteriser already knows which face each
    pixel belongs to, so the read-back uses that: the rail's CUT face is group 10, the tread's cut faces are group 12.
    Both are read from the sidecar written beside the image, at the supersampled resolution the rasteriser used.
    """
    z = np.load(png.replace('.png', '_ids.npz'))
    ids, own, ss = z['idbuf'], z['own'], int(z['ss'])
    if ids.ndim == 2:
        S = ids.shape[0]
    else:
        S = int(round(np.sqrt(ids.size)))
        ids = ids.reshape(S, S)
    fid = np.where(ids >= 0, own[np.clip(ids, 0, len(own) - 1)], -1)
    band_top = int(z['band_top'])
    lo, hi = 40, band_top - 2
    scale_ss = scale * ss

    def bands(mask):
        rows = np.nonzero(mask.any(axis=1))[0]
        rows = rows[(rows >= lo) & (rows <= hi)]
        if not len(rows):
            return []
        out, s0, prev = [], rows[0], rows[0]
        for r in rows[1:]:
            if r != prev + 1:
                out.append((s0, prev)); s0 = r
            prev = r
        out.append((s0, prev))
        return out

    rb, tb = bands(fid == 11), bands(fid == 12)
    if not rb or not tb:
        print('  READ-BACK FAILED: rail cut face %d band(s), tread cut face %d band(s)' % (len(rb), len(tb)))
        return None
    rail_top = min(b[0] for b in rb)
    tops = [b[0] for b in tb]
    row_nose = min(tops, key=lambda r: abs(r - rail_top - expect_m * scale_ss))
    gap_px = row_nose - rail_top
    got = gap_px / scale_ss
    print('  bands: rail cut %d, tread cut %d at rows %s' % (len(rb), len(tb), tops))
    print('  station read-back (face id, %.0f px/m at ss=%d): rail cut top row %d, tread cut top row %d, gap %d px = '
          '%.4f m (mesh says %.4f m = %.1f px)' % (scale_ss, ss, rail_top, row_nose, gap_px, got, expect_m,
                                                   expect_m * scale_ss))
    if abs(got - expect_m) > 0.0015:
        print('   READ-BACK OUTSIDE THE BOUND: %.1f mm apart, bound 1.5 mm' % (1000 * abs(got - expect_m)))
    return got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--cell', type=int, default=900)
    ap.add_argument('--frame', type=float, default=0.0)
    ap.add_argument('--max-edge', type=float, default=0.02)
    ap.add_argument('--stations', default='4,12')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    (solid, info_b, parts), btext = build_capturing(lambda: R.build('coarse', union=False))
    REPAIR = repair_line(btext)
    print('REPAIR VERBATIM: ' + REPAIR)
    BH = SP2.build_hash(parts)
    fj = os.path.join(ROOT, 'renders', 'stair_rail', 'p01_1a8318f6', 'fourview', 'fourview.json')
    rec = json.load(open(fj))['hash8'] if os.path.exists(fj) else None
    print('build %s, four-view records %s -> %s' % (BH, rec, 'SAME BUILD' if rec == BH else 'DIFFERENT'))
    if rec and rec != BH:
        raise SystemExit('BUILD HASH DIFFERS FROM THE FOUR-VIEW SHEET')

    for st in [int(t) for t in a.stations.split(',')]:
        ph, P, rc = station(st)
        # THE PLANE MUST BE INSIDE THE TREAD, NOT ON ITS EDGE. At exactly the nosing azimuth the radial plane contains the
        # tread's LEADING FACE, so the datum tread has no cut face at all - the section cuts along its edge and the plate
        # never appears. Every earlier read-back failed on this, not on the frame: the tread cut bands were the treads at
        # other heights (0.76, 1.52, 2.07 m) and the one at 0.95 was absent. EPS_DEG moves the plane just inside the
        # plate, where the top face is the same height because the tread's top is flat. The rail RISES along the run at
        # dz/dth, so the rail top at the plane is that much higher than at the nosing; both numbers are printed.
        EPS_DEG = 0.2
        ph_sec = ph + np.radians(EPS_DEG)
        out, inf, n = cut_all(parts, ph_sec, a.max_edge)
        Rm = np.stack([np.cross(np.array([0.0, 0, 1.0]), n), np.array([0.0, 0, 1.0]), n])
        rise = float(info_b['dz_dth']) * np.radians(EPS_DEG)     # the rail's rise between the nosing and the cut plane
        R_C = float(parts['specs'][0]['r'])          # rail centreline radius, not the rail's own radius
        incl = np.arctan2(info_b['dz_dth'], R_C)     # the inclination is set by the centreline, not by RAIL_R
        # The highest point of a cylinder whose axis is inclined at alpha is C_z + R*cos(alpha), NOT C_z + R/cos(alpha):
        # the vertical crown is the projection of the radius onto the vertical plane, so it is SMALLER than R.
        # R = 0.025, alpha = 9.724 deg -> 24.641 mm, and 1.825000 + 0.024641 - 0.950000 = 0.899641 m.
        top_z = rc + R.RAIL_R * np.cos(incl)
        expect = float(top_z - P[2])
        expect_plane = expect + rise
        print('  plane %.2f deg inside the tread: rail top at the plane is %.4f m above the nosing height (%.2f mm), so the '
              'gap at the plane should be %.6f m' % (EPS_DEG, rise, 1000 * rise, expect_plane))
        # FRAME FROM THE TWO DATUMS AND NOTHING ELSE: the nosing and the rail's top, padded by the body half-thickness.
        pad = 2.0 * R.RAIL_R
        z_lo, z_hi = min(P[2], top_z) - pad, max(P[2], top_z) + pad
        width = S.R_OUT + pad                      # newel centre (r = 0) out to the nosing, plus padding
        frame_m = float(max(z_hi - z_lo, width))
        ctr_r = 0.5 * width
        ctr = np.array([ctr_r * np.cos(ph), ctr_r * np.sin(ph), 0.5 * (z_lo + z_hi)])
        for nm, q in (('nosing', P), ('rail top', np.array([R_C * np.cos(ph), R_C * np.sin(ph), top_z]))):
            dx = abs(float(q @ Rm[0]) - float(ctr @ Rm[0]))
            dy = abs(float(q @ Rm[1]) - float(ctr @ Rm[1]))
            if dx > 0.5 * frame_m - R.RAIL_R or dy > 0.5 * frame_m - R.RAIL_R:
                raise SystemExit('DATUM OUTSIDE THE FRAME: %s is %.3f, %.3f from the centre of a %.3f m frame'
                                 % (nm, dx, dy, frame_m))
        print('  frame %.3f m, both datums inside with margin >= %.3f m' % (frame_m, R.RAIL_R))
        # THE THREE NUMBERS, each measured, never assumed equal:
        #  (1) vertical: rail top z minus nosing z, both from the mesh.
        #  (2) perpendicular to the TREAD'S OWN TOP FACE - the normal is taken from the tread mesh near the datum, not
        #      from the claim that the tread is horizontal. This is the quantity a "0.90 above the tread" statement
        #      means, and it equals (1) only as far as that face is flat and level.
        #  (3) perpendicular to the RAIL'S AXIS: a different quantity. It is the clearance square to the rail, and it
        #      is NOT the height. Printed so the two cannot be mistaken for one another.
        TV, TF = parts['stair_parts']['treads']
        # The datum's plan position sits exactly on the tread's LEADING EDGE, so a containment test finds nothing there.
        # Ask 1 deg inside the plate instead: the top is flat, so the perpendicular is the same and the face is real.
        ph_q = ph + np.radians(1.0)
        Q = np.array([0.90 * np.cos(ph_q), 0.90 * np.sin(ph_q), P[2]])
        nt3 = tread_normal(TV, TF, Q)
        nt = nt3[0] if nt3 else None
        rail_top_pt = np.array([R_C * np.cos(ph), R_C * np.sin(ph), top_z])
        if nt is None:
            perp_t = None
            print('  perpendicular to the tread face: NO TREAD FACE FOUND within 80 mm of the datum - not claimed')
        else:
            perp_t = float((rail_top_pt - Q) @ nt)
            tilt = np.degrees(np.arccos(min(1.0, abs(float(nt[2])))))
            print('  vertical (rail top - nosing) %.6f m' % expect)
            print('  perpendicular to the tread\'s own top face (normal from the mesh, %.3f deg from +z) %.6f m '
                  '(%.3f mm from the vertical)' % (tilt, perp_t, 1000 * (perp_t - expect)))
            print('  the face it was measured to: normal (%.6f, %.6f, %.6f), area %.6f m2, centroid (%.4f, %.4f, %.4f)'
                  % (nt3[0][0], nt3[0][1], nt3[0][2], nt3[1], nt3[2][0], nt3[2][1], nt3[2][2]))
        T = np.array([-np.sin(ph), np.cos(ph), info_b['dz_dth']]); T /= np.linalg.norm(T)
        dvec = P - np.array([R_C * np.cos(ph), R_C * np.sin(ph), rc])
        perp_ax = float(np.linalg.norm(dvec - (dvec @ T) * T)) - R.RAIL_R
        print('  perpendicular to the RAIL AXIS %.6f m - a DIFFERENT quantity (clearance square to the rail, not a '
              'height); %.1f mm below the vertical' % (perp_ax, 1000 * (expect - perp_ax)))
        png = os.path.join(a.out, 'contact_station_%02d.png' % st)
        s, region = SP2.render(out, ctr, frame_m, a.cell, png,
                               'stair_rail   pass 01   CONTACT   rail over nosing, tread %d   build %s' % (st, BH),
                               [REPAIR,
                                'THIS SHEET HAS NOT PASSED ITS OWN READ-BACK. It is a drawing without a verified number on '
                                'it: the height it is meant to show is supported by the section panels and the four-view '
                                'height line, not by this file.',
                                'RADIAL SECTION at tread %d (azimuth %.2f deg): rail and tread cut and capped, '
                                'cut faces dark.' % (st, np.degrees(ph)),
                                'nosing top to rail top, measured back off this file: see the report; cell %.3f m '
                                '(coarse build), extracted not bisected.' % (a.max_edge,)],
                               Rm=Rm, bar_m=0.20)
        print('station %d  azimuth %.3f deg  nosing z %.5f  rail centre z %.5f  rail top %.5f  expected %.4f m'
              % (st, np.degrees(ph), P[2], rc, top_z, expect))
        print('  rail cut %d loops, tread cut %d loops, scale %.0f px/m' %
              (len(inf['rail']['loops']), len(inf['treads']['loops']), s))
        got = measure(png, s, P, rc, Rm, ctr, expect_plane, R_C)
        if got is None or abs(got - expect) > 0.0015:
            raise SystemExit('CONTACT SHEET IS NOT EVIDENCE: station %d read back %s against %.4f m, bound 1.5 mm'
                             % (st, 'nothing' if got is None else '%.4f m' % got, expect))


if __name__ == '__main__':
    main()
