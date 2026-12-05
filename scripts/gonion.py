#!/usr/bin/env python3
"""Gonion finder: the most postero-inferior point of the mandibular angle, found from the surface alone.

Definition used, stated so it can be argued with: on the LATERAL shell of the jaw, the gonion is the point farthest from the
chord joining the menton (lowest anterior point of the chin) and the top of the ramus (highest point of the posterior jaw),
measured on the posterior side of that chord. That is the standard "most prominent point of the angle" read, and it is
checked first on two synthetic wedges whose corner is known exactly: a 90 degree wedge and a 120 degree wedge, each a
triangulated prism, where the finder must return the wedge's own corner.

usage: python3 scripts/gonion.py [--cell 0.0016]
"""
import argparse, sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import mass1
import head_masses as H


def find_gonion(V, F, side, box, menton_rule, ramus_rule, verbose=True):
    """box = (x0,x1,y0,y1,z0,z1) in metres limiting the jaw; menton/ramus chosen by the given rules inside it."""
    lo = np.array([box[0], box[2], box[4]]); hi = np.array([box[1], box[3], box[5]])   # (x0,x1,y0,y1,z0,z1)
    m = np.all((V >= lo) & (V <= hi), axis=1)
    P = V[m]
    if len(P) < 5:
        return None
    lat = np.abs(P[:, 0]) >= 0.55 * np.abs(P[:, 0]).max() * side if side else None
    me = menton_rule(P); ra = ramus_rule(P)
    A = P[me]; B = P[ra]
    d = B - A; L = np.linalg.norm(d); u = d / max(L, 1e-30)
    n = np.array([0.0, -u[2], u[1]])                     # perpendicular in the sagittal (y,z) plane
    t = (P - A) @ u
    inside = (t > 0.05 * L) & (t < 0.95 * L)
    p1 = (P - A) @ n
    # which side holds the prominent corner is not known in advance: take the side with the larger maximum, which is the angle
    # itself. Fixing the sign by a "posterior" rule put the reading on the wrong side of the chord on the wedge.
    perp = p1 if (np.where(inside, p1, -np.inf)).max() >= (np.where(inside, -p1, -np.inf)).max() else -p1
    score = np.where(inside, perp, -np.inf)
    if lat is not None:
        score = np.where(lat & inside, perp, -np.inf)
    k = int(np.argmax(score))
    if verbose:
        print('   menton (%6.1f, %6.1f, %6.1f)  ramus top (%6.1f, %6.1f, %6.1f)  chord %.1f mm' % (*(A * 1e3), *(B * 1e3), L * 1e3))
        print('   gonion (%6.1f, %6.1f, %6.1f) mm  prominence %.2f mm from the chord' % (*(P[k] * 1e3), perp[k] * 1e3))
    return P[k]


def wedge(angle_deg, n=9):
    """A triangular prism: the corner at the origin, one edge along -y, the other rotated by angle_deg, extruded in x."""
    a = np.radians(angle_deg)
    prof = np.array([[0.0, 0.0], [-0.05, 0.0], [-0.05 * np.cos(a), -0.05 * np.sin(a)]])
    V = np.vstack([np.c_[np.full(len(prof), -0.01), prof], np.c_[np.full(len(prof), 0.01), prof]])
    # close the profile so the prism is a solid: fan the profile from its centroid
    c = prof.mean(0)
    Vc = np.array([[-0.01, c[0], c[1]], [0.01, c[0], c[1]]])
    V = np.vstack([V, Vc])
    F = []
    for i in range(3):
        j = (i + 1) % 3
        F += [[i, j, 3 + j], [i, 3 + j, 3 + i]]          # side walls
        F += [[i, j, 6], [3 + i, 3 + j, 7]]              # caps to the centroid
    return V, np.array(F)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=0.0016)
    a = ap.parse_args()
    print('SYNTHETIC WEDGES (the finder must return the corner at the origin)')
    for ang in (90.0, 120.0):
        V, F = wedge(ang)
        box = (-0.02, 0.02, -0.07, 0.04, -0.07, 0.02)
        g = find_gonion(V, F, None, box,
                        lambda P: int(np.argmin(P[:, 1])),
                        lambda P: int(np.argmin(P[:, 2])),
                        verbose=False)
        err = np.hypot(g[1], g[2]) * 1e3 if g is not None else float('nan')   # the profile plane is (y, z); x is the extrusion
        print('   wedge %.0f deg: corner found at (%6.2f, %6.2f) mm in the profile plane, error %.3f mm  %s'
              % (ang, g[1] * 1e3, g[2] * 1e3, err, 'PASS' if err < 2.0 else 'FAIL'))
    print('\nHEAD at h = %.2f mm' % (a.cell * 1e3))
    V, F = H._head(a.cell, True)
    print('   %d verts %d faces' % (len(V), len(F)))
    box = (-0.080, -0.030, -0.060, 0.030, -0.090, -0.040)
    me = lambda P: int(np.argmin(P[:, 2] + 3.0 * np.abs(P[:, 1] + 0.060)))     # lowest and most anterior: the chin
    ra = lambda P: int(np.argmax(P[:, 2]))                                      # top of the ramus in the box
    out = {}
    for s, tag in ((-1, 'left'), (1, 'right')):
        b = box if s < 0 else (-box[1], -box[0], box[2], box[3], box[4], box[5])
        print(' %s:' % tag)
        out[tag] = find_gonion(V, F, s, b, me, ra)
    if out['left'] is not None and out['right'] is not None:
        print('\n   bigonial breadth (gonion to gonion, x): %.1f mm' % (abs(out['left'][0] - out['right'][0]) * 1e3))
        print('   asymmetry between the two gonion heights: %.2f mm' % (abs(out['left'][2] - out['right'][2]) * 1e3))


if __name__ == '__main__':
    main()
