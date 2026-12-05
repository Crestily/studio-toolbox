"""THE TAIL FAN: WHAT 295 IS, AND WHETHER THE OPERATOR CAN EXPRESS A FAN ON A STRONGLY CURVED CARRIER.

Three questions, in order:
  1. Is the built fan's 295 mm the same QUANTITY as the declared 330 mm? (a projection is not a length)
  2. Does inherit1.from_carrier express a tail fan at all - bands at +-20 deg on a carrier as wide as the fan?
  3. Does the per-sheet law cross here, as it does on the wing? (the wing's per-sheet lift used a DIFFERENT normal at
     each root; the tail's uses ONE normal for every vane - that difference is the curvature threshold's real content)

Geometry is taken from scenes/eagle.py's own tail frame (TAIL_BASE, the tail axis, 12 deg droop) but re-derived here so
this probe does not import the scene, which is heavy.
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]
import inherit1 as I                                   # noqa: E402

TAIL_BASE = (-0.095, 0.0, 0.235)
N = 9
L = 0.330
W = 0.058
TH = 0.0012
GAP = 0.0002
SPREAD = 40.0          # total fan angle, so +-20 deg
DROOP = 12.0
STAGGER = 0.22


def frame():
    p0 = np.array(TAIL_BASE, float)
    p1 = np.array([-0.410, 0.0, 0.108])
    ax = (p1 - p0) / np.linalg.norm(p1 - p0)
    up = np.array([0.0, 0.0, 1.0])
    wid = up - (up @ ax) * ax
    wid /= np.linalg.norm(wid)
    lat = np.cross(up, ax)
    lat /= np.linalg.norm(lat)
    axd = ax * np.cos(np.radians(DROOP)) - wid * np.sin(np.radians(DROOP))
    axd /= np.linalg.norm(axd)
    return p0, axd, wid, lat


def fanw():
    return 2.0 * L * np.sin(np.radians(0.5 * SPREAD)) + W


def lengths():
    return [L * (1.0 - STAGGER * abs(k - 0.5 * (N - 1)) / (0.5 * (N - 1))) for k in range(N)]


def angles():
    return [np.radians(-0.5 * SPREAD + SPREAD * k / (N - 1.0)) for k in range(N)]


def extents():
    """The fan's extent ALONG ITS OWN AXIS and its X-EXTENT, both analytic from the construction - no mesh."""
    p0, axd, wid, lat = frame()
    Ls, As = lengths(), angles()
    along = max(Lk * (np.cos(a) * axd + np.sin(a) * wid) @ axd for Lk, a in zip(Ls, As))
    xext = max(-(Lk * (np.cos(a) * axd + np.sin(a) * wid))[0] for Lk, a in zip(Ls, As))
    xext_mid = max(-(Lk * (np.cos(a) * axd + np.sin(a) * wid))[0] for Lk, a in zip([L] * N, As))
    k_along = int(np.argmax([Lk * (np.cos(a) * axd + np.sin(a) * wid) @ axd for Lk, a in zip(Ls, As)]))
    k_x = int(np.argmax([-(Lk * (np.cos(a) * axd + np.sin(a) * wid))[0] for Lk, a in zip(Ls, As)]))
    return dict(along=1000 * along, xext=1000 * xext, xext_nostagger=1000 * xext_mid, k_along=k_along, k_x=k_x,
                Ls=Ls, As=As)


def carrier(nu=40, nv=24, camber=0.006):
    """The fan's own plane as a surface: u along the drooped tail axis, v across the fan, cambered across v."""
    p0, axd, wid, lat = frame()
    FW = fanw()
    u = np.linspace(0.0, 1.0, nu)
    v = np.linspace(-1.0, 1.0, nv)
    U, V = np.meshgrid(u, v, indexing='ij')
    P = (p0[None, None, :] + (U * L)[..., None] * axd[None, None, :]
         + (V * 0.5 * FW)[..., None] * wid[None, None, :]
         + (camber * (1.0 - V ** 2))[..., None] * lat[None, None, :])
    return dict(P=P, T=TH)


def row_inherited(C, nu=26, nv=8):
    FW = fanw()
    half = (0.5 * W) / (0.5 * FW)
    rects = []
    for k in range(N):
        a = angles()[k]
        def band(uu, a=a, half=half):
            c = np.asarray(uu, float) * L * np.sin(a) / (0.5 * FW)
            return c - half, c + half
        rects.append((0.02, 1.0, band))
    grids, rep = I.from_carrier(C, rects, gap=GAP, nu=nu, nv=nv)
    return grids, rep


def per_sheet():
    """The scene's CURRENT law: each vane a rectangle from the tail root, fanned, lifted by rank*(th+gap) along ONE
    normal (the fan plane's). Every vane therefore lies in a plane parallel to the same plane - they cannot cross."""
    p0, axd, wid, lat = frame()
    out = []
    for k in range(N):
        a = angles()[k]
        d = np.cos(a) * axd + np.sin(a) * wid
        side = np.cross(lat, d); side /= np.linalg.norm(side)
        rank = abs(k - 0.5 * (N - 1))
        out.append(dict(c=p0 + lat * (rank * (TH + GAP)), n=lat, d=d, side=side, L=lengths()[k], W=W))
    return out


def containment_flat(vanes, ns=61, nq=13):
    """Exact membership for flat slabs - three inequalities, no mesh, no parity, no cell."""
    tot = 0
    for k in range(len(vanes) - 1):
        cnt = []
        for i, j in ((k, k + 1), (k + 1, k)):
            v = vanes[i]
            ss = np.linspace(0.0, 1.0, ns); qq = np.linspace(-0.5, 0.5, nq)
            Q = (v['c'][None, None, :] + (ss[:, None, None] * v['L']) * v['d'][None, None, :]
                 + (qq[None, :, None] * v['W']) * v['side'][None, None, :]).reshape(-1, 3)
            Q = np.concatenate([Q + 0.5 * TH * v['n'], Q - 0.5 * TH * v['n']])
            w = vanes[j]
            r = Q - w['c']
            ins = ((np.abs(r @ w['n']) <= 0.5 * TH) & (r @ w['d'] >= 0) & (r @ w['d'] <= w['L'])
                   & (np.abs(r @ w['side']) <= 0.5 * w['W']))
            cnt.append((int(ins.sum()), len(Q)))
        tot += cnt[0][0] + cnt[1][0]
        print('  vane %d-%d: %d of %d inside the other; %d of %d the other way%s'
              % (k, k + 1, cnt[0][0], cnt[0][1], cnt[1][0], cnt[1][1],
                 '   CROSSING' if (cnt[0][0] or cnt[1][0]) else ''))
    return tot


def clearance_exact():
    FW = fanw()
    half = (0.5 * W) / (0.5 * FW)
    cen = [np.sin(a) * L / (0.5 * FW) for a in angles()]
    worst = None
    for k in range(N - 1):
        slope = cen[k] - cen[k + 1]
        ustar = 1.0 if slope <= 1e-12 else min(1.0, 2.0 * half / slope)
        if ustar > 0:
            print('  vane %d-%d: bands overlap over u = 0..%.2f (%.0f%%) -> separation exactly %.3f mm, clearance '
                  '%.3f mm = 1.00x' % (k, k + 1, ustar, 100 * ustar, 1000 * (TH + GAP), 1000 * GAP))
        else:
            print('  vane %d-%d: bands never overlap -> edge to edge, above the declared gap (floor, not a miss)'
                  % (k, k + 1))


def main():
    p0, axd, wid, lat = frame()
    E = extents()
    print('tail frame: axis (%.3f, %.3f, %.3f), drooped %.0f deg; fan %.0f deg total, %d rectrices, %.0f mm long, '
          '%.0f mm wide, stagger %.0f%%' % (axd[0], axd[1], axd[2], DROOP, SPREAD, N, 1000 * L, 1000 * W, 100 * STAGGER))
    print('\nWHAT 295 IS (analytic, from the construction)')
    print('  extent ALONG the fan axis        : %.1f mm   (longest vane, k=%d)' % (E['along'], E['k_along']))
    print('  X-EXTENT (a projection, world x) : %.1f mm   (outermost vane, k=%d)' % (E['xext'], E['k_x']))
    print('  X-extent if every vane were full length: %.1f mm' % E['xext_nostagger'])
    print('  declared vane length             : %.1f mm' % (1000 * L))
    print('\nCLEARANCE FROM THE BAND FUNCTIONS (carrier, exact by construction)')
    clearance_exact()
    C = carrier()
    grids, rep = row_inherited(C)
    V = np.vstack([np.asarray(g['P'], float).reshape(-1, 3) for g in grids])
    d = V - p0
    print('\nBUILT ON THE CARRIER THROUGH inherit1.from_carrier: %d grids, lift to %.3f mm'
          % (len(grids), 1000 * rep['lift_last']))
    print('  extent along the fan axis        : %.1f mm' % (1000 * (d @ axd).max()))
    print('  x-extent                         : %.1f mm' % (1000 * (-d[:, 0]).max()))
    print('  fan width across (lateral)       : %.1f mm' % (1000 * np.abs(d @ lat).max() * 2))
    print('\nCROSSING, PER-SHEET LAW ON THE TAIL (exact flat slabs, no mesh)')
    tot = containment_flat(per_sheet())
    print('  TOTAL %d sample points inside a neighbour  (%s)' % (tot, 'crossing' if tot else 'no crossing'))
    print('  and why: every vane is lifted along ONE normal (the fan plane\'s), so all lie in parallel planes.')


if __name__ == '__main__':
    main()
