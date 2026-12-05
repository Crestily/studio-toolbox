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
    C = TV[TF].mean(axis=1)
    N = np.cross(TV[TF[:, 1]] - TV[TF[:, 0]], TV[TF[:, 2]] - TV[TF[:, 0]])
    area = np.linalg.norm(N, axis=1)
    keep = area > 1e-14
    N = N[keep] / area[keep][:, None]
    C, area = C[keep], area[keep]
    d = np.linalg.norm(C - Q, axis=1)
    sel = (d < radius) & (N[:, 2] > 0.5)
    if not sel.any():
        return None
    n = (N[sel] * area[sel][:, None]).sum(axis=0)
    return n / np.linalg.norm(n)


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
    groups = [('newel', parts['stair_parts']['newel'], 0),
              ('treads', parts['stair_parts']['treads'], 2),
              ('rail', parts['rail'], 0)]
    for name, (V, F), own in groups:
        V2, F2, g2, inf = SP2.section_part(V, F, (0, 0, 0), n, max_edge)
        info[name] = inf
        out.append((V2, F2, np.where(g2, 10 + own, own)))
    return out, info, n


def measure(png, scale, P, rc, Rm, ctr, expect_m, R_C=1.188):
    """Read the nosing-to-rail-top distance back out of the saved pixels.

    Both edges are in the same section plane, so both are visible: the rail's cut face is neutral grey, the tread's is
    tan (blue below green). The vertical gap between the rail's topmost cut-face row and the nosing's row is the height.
    """
    a = np.asarray(Image.open(png).convert('RGB')).astype(int)
    bg = np.abs(a - np.array([0.95, 0.95, 0.95]) * 255).max(axis=2) < 8
    solid = ~bg
    solid[:40] = False
    solid[a.shape[0] - 130:] = False

    def proj(p):
        q = np.asarray(p, float)
        return float(q @ Rm[0]), float(q @ Rm[1])

    cx = a.shape[1] / 2.0
    cy = a.shape[0] / 2.0
    base = proj(ctr)
    ph = np.arctan2(P[1], P[0])
    p_rail = np.array([R_C * np.cos(ph), R_C * np.sin(ph), 0.0])   # rc is a HEIGHT; the centreline radius is R_C
    x_nose = int(round(cx + (proj(P)[0] - base[0]) * scale))
    x_rail = int(round(cx + (proj(p_rail)[0] - base[0]) * scale))

    # The tread's top is FLAT, so its edge can be read in any column inside the tread and outside the rail: r = 0.90.
    x_mid = int(round(cx + (float(np.array([0.90 * np.cos(ph), 0.90 * np.sin(ph), 0.0]) @ Rm[0]) - base[0]) * scale))
    nz = np.nonzero(solid[:, x_mid])[0]
    if not len(nz):
        print('  READ-BACK FAILED: no solid pixels in the tread column %d - the sheet exists, the number does not' % x_mid)
        return None
    nose_row = int(nz.min())
    rr = np.nonzero(solid.any(axis=1))[0]        # the rail is the highest thing in the frame
    if not len(rr):
        print('  READ-BACK FAILED: nothing drawn')
        return None
    rail_top_row = int(rr.min())
    gap = nose_row - rail_top_row
    got = gap / scale
    print('  station read-back: tread top row %d, rail top row %d, gap %d px = %.4f m (mesh says %.4f m = %.1f px)'
          % (nose_row, rail_top_row, gap, got, expect_m, expect_m * scale))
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
        out, inf, n = cut_all(parts, ph, a.max_edge)
        Rm = np.stack([np.cross(np.array([0.0, 0, 1.0]), n), np.array([0.0, 0, 1.0]), n])
        R_C = float(parts['specs'][0]['r'])          # rail centreline radius, not the rail's own radius
        incl = np.arctan2(info_b['dz_dth'], R_C)     # the inclination is set by the centreline, not by RAIL_R
        # The highest point of a cylinder whose axis is inclined at alpha is C_z + R*cos(alpha), NOT C_z + R/cos(alpha):
        # the vertical crown is the projection of the radius onto the vertical plane, so it is SMALLER than R.
        # R = 0.025, alpha = 9.724 deg -> 24.641 mm, and 1.825000 + 0.024641 - 0.950000 = 0.899641 m.
        top_z = rc + R.RAIL_R * np.cos(incl)
        expect = float(top_z - P[2])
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
        Q = np.array([0.90 * np.cos(ph), 0.90 * np.sin(ph), P[2]])
        nt = tread_normal(TV, TF, Q)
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
        got = measure(png, s, P, rc, Rm, ctr, expect, R_C)
        if got is None or abs(got - expect) > 0.0015:
            raise SystemExit('CONTACT SHEET IS NOT EVIDENCE: station %d read back %s against %.4f m, bound 1.5 mm'
                             % (st, 'nothing' if got is None else '%.4f m' % got, expect))


if __name__ == '__main__':
    main()
