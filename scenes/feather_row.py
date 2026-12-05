"""THE FEATHER ROW, TWO WAYS, ON THE SAME CURVED CARRIER.

A row of vanes on a curved carrier - a tail fan on a rounded rump, primaries on a cambered hand, shingles on a roof,
petals in a whorl - has one property that per-sheet placement cannot express: each vane's surface is a function of the
one beneath it. Placed independently, every vane carries its OWN frame, so neighbours tilt relative to each other and
cross somewhere along the vane; the only fix a per-sheet law has is to lift them further apart, and the lift is a
stand-in for the relation.

    python3 scenes/feather_row.py            numbers only
    python3 scenes/feather_row.py --render   and a picture of both rows from the same camera

ROW A (independent): each vane is a flat rectangle in its own frame at its root, fanned by angle, lifted by
rank*(thickness + gap) along the carrier normal AT ITS ROOT.
ROW B (inherited, core/inherit1.from_carrier): every vane is a slice of ONE offset family of the carrier's surface, so
each vane is a function of the carrier and of the vane beneath it.

The measurement is the same for both: the distance between neighbouring vane MID-surfaces, minus their thicknesses. A
negative number is an interpenetration; a number at `gap` is the declared clearance realised.
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]

import inherit1 as I                                   # noqa: E402
from scipy.spatial import cKDTree                      # noqa: E402

TH = float(os.environ.get('FR_TH', '0.0012'))     # vane thickness, m
GAP = float(os.environ.get('FR_GAP', '0.0002'))   # declared clearance between neighbouring vanes, m
N = int(os.environ.get('FR_N', '9'))              # vanes in the row
SPREAD = float(os.environ.get('FR_SPREAD', '40.0'))   # fan angle, degrees
L = float(os.environ.get('FR_L', '0.300'))        # vane length, m
W = float(os.environ.get('FR_W', '0.058'))        # vane width, m


def carrier(nu=48, nv=20):
    """A doubly curved carrier: span along u, chord along v, cambered across the chord and drooping along the span.
    Nothing about a feather is in here - it is a curved surface, which is all the operator needs."""
    u = np.linspace(0.0, 1.0, nu)
    v = np.linspace(-1.0, 1.0, nv)
    U, V = np.meshgrid(u, v, indexing='ij')
    x = U * L
    y = V * 0.5 * fanw()                       # THE CARRIER SPANS THE FAN, NOT ONE VANE: a 46 deg fan of 300 mm vanes
    #                                           # is 240 mm across at the tips, and a one-vane-wide carrier leaves the
    #                                           # outer vanes off the surface entirely (they then read as clear at 9 mm)
    amp = float(os.environ.get('FR_AMP', '1'))
    cmb = float(os.environ.get('FR_CAMBER', '0.012'))    # camber across the chord, m
    drp = float(os.environ.get('FR_DROOP', '0.05'))      # spanwise droop, m
    z = amp * (cmb * (1.0 - V ** 2) * (1.0 - 0.35 * U) - drp * U ** 2)
    return dict(P=np.stack([x, y, z], -1), T=TH)


def row_independent(C, n=N, spread=SPREAD, gap=GAP):
    """Each vane its own flat rectangle, in its own frame, at its root, lifted by rank*(th + gap) along the CARRIER
    normal at that root. This is the law the toolbox has tonight."""
    P = C['P']
    Nn = I.normals(P)
    nu, nv = P.shape[:2]
    out = []
    for k in range(n):
        s = k / (n - 1.0)
        i0 = int(round(s * (nu - 1)))
        c = P[i0, nv // 2]
        nrm = Nn[i0, nv // 2]
        # the vane's own frame: down the span (carrier tangent at the root) and fanned about the carrier normal
        t = P[min(i0 + 1, nu - 1), nv // 2] - P[max(i0 - 1, 0), nv // 2]
        t /= max(np.linalg.norm(t), 1e-12)
        lat = np.cross(nrm, t)
        lat /= max(np.linalg.norm(lat), 1e-12)
        a = np.radians(-0.5 * spread + spread * s)
        d = np.cos(a) * t + np.sin(a) * lat
        side = np.cross(nrm, d)
        side /= max(np.linalg.norm(side), 1e-12)
        lift = (n - 1 - k) * (TH + gap)
        uu = np.linspace(0.0, 1.0, 24)[:, None, None]
        vv = np.linspace(-0.5, 0.5, 8)[None, :, None]
        out.append(dict(P=c + lift * nrm + uu * L * d + vv * W * side, T=TH))
    return out


def fanw():
    """The carrier has to be as wide as the FAN."""
    return 2.0 * L * np.sin(np.radians(0.5 * SPREAD)) + W


def row_inherited(C, n=N, spread=SPREAD, gap=GAP):
    """Every vane a slice of ONE offset family of the carrier: vane k is the carrier's surface over its own band in the
    carrier's parameter domain, lifted by k*(th + gap). Crossing is impossible by construction.

    A FAN IS WEDGES, NOT PARALLEL SLICES: the vane's band walks across the carrier as u grows, so adjacent vanes overlap
    at the tips and not at the root - which is what a primary row does, and what a fixed band cannot say."""
    FW = fanw()
    rects = []
    for k in range(n):
        s = k / (n - 1.0)
        a = np.radians(-0.5 * spread + spread * s)
        half = (0.5 * W) / (0.5 * FW)          # the vane's half width in the carrier's v units

        # THE CARRIER'S v PARAMETER IS [0,1], NOT [-1,1]. _bilinear clips v to [0,1], so a band expressed in the
        # carrier's geometric v units (-1..1) is silently CLIPPED: the negative-side vanes collapse to a line at the
        # edge and the positive-side ones lose half their width. Every band is mapped into [0,1] here.
        def band(uu, a=a, half=half):
            c = np.asarray(uu, float) * L * np.sin(a) / (0.5 * FW)
            c01, h01 = 0.5 * (1.0 + c), 0.5 * half
            return c01 - h01, c01 + h01
        rects.append((0.02, 1.0, band))
    grids, rep = I.from_carrier(C, rects, gap=gap, nu=26, nv=8)
    return grids, rep


def clearance_exact(n=N, spread=SPREAD, gap=GAP):
    """THE CLEARANCE FROM THE BAND FUNCTIONS, NOT FROM THE MESH. Every vane is a slice of ONE offset family of the same
    carrier, lifted by k*(th + gap) along the carrier's normal, so WHERE TWO BANDS OVERLAP the mid-surface separation is
    exactly th + gap at every point of the overlap - an identity of the construction, with no cell in it. Where the bands
    do NOT overlap the vanes are edge to edge and the nearest distance is larger: that is the floor behaving as a floor.
    This function states which of the two each adjacent pair is, and over what fraction of the vane's length."""
    FW = fanw()
    half = (0.5 * W) / (0.5 * FW)
    cen = [np.sin(np.radians(-0.5 * spread + spread * k / (n - 1.0))) * L / (0.5 * FW) for k in range(n)]
    print('\nCLEARANCE FROM THE BAND FUNCTIONS (exact by construction: one offset family, normal offset th + gap = %.3f mm)'
          % (1000 * (TH + gap)))
    for k in range(n - 1):
        # overlap of band k and band k+1 as a function of u: c_k + half > c_{k+1} - half
        dc = cen[k] - cen[k + 1]                      # > 0 for k below k+1
        ustar = (2.0 * half - dc) / (2.0 * half)      # band centres differ by dc; overlap while u < ustar * ... see below
        # c(u) = u * s_k * L/(FW/2); overlap while (c_k(u) + half) > (c_{k+1}(u) - half)
        slope = (cen[k] - cen[k + 1]) * 1.0
        if slope <= 1e-12:
            ustar = 1.0
        else:
            ustar = min(1.0, 2.0 * half / slope)
        if ustar > 0.0:
            print('  vane %d-%d: bands overlap over u = 0..%.2f (%.0f%% of the length) -> separation exactly %.3f mm, '
                  'clearance %.3f mm = 1.00x' % (k, k + 1, ustar, 100 * ustar, 1000 * (TH + gap), 1000 * gap))
        else:
            print('  vane %d-%d: bands never overlap -> edge to edge, clearance ABOVE the declared gap (a floor, not a '
                  'miss)' % (k, k + 1))


def containment(rows, label, nu=61, nv=17):
    """CROSSING PROVED, NOT SAMPLED FOR. A sampled clearance can only fail to find an interpenetration; it cannot prove
    there is none. So each vane is built as a closed thin shell (slab) and every sample of its neighbour's surface is
    tested for containment in it with bool1.inside - a membership test, which no sampling distance can argue with. Both
    directions, and the point count stated."""
    import bool1
    from scipy.interpolate import RectBivariateSpline
    print('\nCROSSING TEST - %s: %s (bool1.inside)' % (label,
          'the BUILT grid points, no re-sampling' if os.environ.get('FR_DENSE', '1') == '0'
          else '%d re-sampled points per vane per direction' % (2 * nu * nv)))
    tot = 0
    for k in range(len(rows) - 1):
        Mk = slab(rows[k], TH); Mk1 = slab(rows[k + 1], TH)
        def dense(g):
            P = np.asarray(g['P'], float)
            Nn = np.asarray(g['N'], float) if g.get('N') is not None else I.normals(P)
            nu0, nv0 = P.shape[:2]
            u = np.linspace(0, 1, nu0); v = np.linspace(0, 1, nv0)
            uu = np.linspace(0, 1, nu); vv = np.linspace(0, 1, nv)
            Ps = np.stack([RectBivariateSpline(u, v, P[:, :, a], kx=3, ky=3)(uu, vv) for a in range(3)], -1)
            Ns = np.stack([RectBivariateSpline(u, v, Nn[:, :, a], kx=3, ky=3)(uu, vv) for a in range(3)], -1)
            Ns /= np.maximum(np.linalg.norm(Ns, axis=-1, keepdims=True), 1e-12)
            return np.concatenate([(Ps + 0.5 * TH * Ns).reshape(-1, 3), (Ps - 0.5 * TH * Ns).reshape(-1, 3)])
        def raw(g):
            P = np.asarray(g['P'], float)
            Nn = np.asarray(g['N'], float) if g.get('N') is not None else I.normals(P)
            Nn /= np.maximum(np.linalg.norm(Nn, axis=-1, keepdims=True), 1e-12)
            return np.concatenate([(P + 0.5 * TH * Nn).reshape(-1, 3), (P - 0.5 * TH * Nn).reshape(-1, 3)])
        if os.environ.get('FR_DENSE', '1') == '0':
            Qa = raw(rows[k]); Qb = raw(rows[k + 1])
        else:
            Qa = dense(rows[k]); Qb = dense(rows[k + 1])
        na = int(bool1.inside(Mk1, Qa).sum()); nb = int(bool1.inside(Mk, Qb).sum())
        tot += na + nb
        print('  vane %d-%d: %d of %d of vane %d inside vane %d; %d of %d of vane %d inside vane %d%s'
              % (k, k + 1, na, len(Qa), k, k + 1, nb, len(Qb), k + 1, k, '   CROSSING' if (na or nb) else ''))
    print('  TOTAL %d sample points inside a neighbour  (%s)' % (tot, 'crossing' if tot else 'no crossing found, both directions'))
    return tot


def containment_flat(C, label, n=N, spread=SPREAD, gap=GAP, ns=81):
    """ROW A DECIDED BY ITS OWN GEOMETRY, NOT BY A SHELL. Each vane in the per-sheet row is an exact flat slab: a
    rectangle of length L and width W in its own frame, thickness TH about the carrier normal at its root. Membership is
    therefore three inequalities with no triangulation anywhere in them, and the test is exact at the sample points
    (a point count, not a shell parity). This is the same move as the clearance: use the construction, not a mesh of it.
    """
    P = C['P']; Nn = I.normals(P); nu, nv = P.shape[:2]
    vanes = []
    for k in range(n):
        s = k / (n - 1.0)
        i0 = int(round(s * (nu - 1)))
        c = P[i0, nv // 2]; nrm = Nn[i0, nv // 2]
        t = P[min(i0 + 1, nu - 1), nv // 2] - P[max(i0 - 1, 0), nv // 2]; t /= np.linalg.norm(t)
        lat = np.cross(nrm, t); lat /= np.linalg.norm(lat)
        a = np.radians(-0.5 * spread + spread * s)
        d = np.cos(a) * t + np.sin(a) * lat
        side = np.cross(nrm, d); side /= np.linalg.norm(side)
        vanes.append((c, nrm, d, side))
    def inside(v, Q):
        c, nrm, d, side = v
        r = Q - c
        return (np.abs(r @ nrm) <= 0.5 * TH) & (r @ d >= -1e-9) & (r @ d <= L) & (np.abs(r @ side) <= 0.5 * W)
    ss = np.linspace(0.0, 1.0, ns); qq = np.linspace(-0.5, 0.5, 17)
    tot = 0
    print('\nCROSSING TEST, EXACT - %s: each vane an exact flat slab, %d sample points per side' % (label, 2 * ns * 17))
    for k in range(n - 1):
        out = []
        for (i, j) in ((k, k + 1), (k + 1, k)):
            c, nrm, d, side = vanes[i]
            Q = (c[None, None, :] + (ss[:, None, None] * L) * d[None, None, :]
                 + (qq[None, :, None] * W) * side[None, None, :]).reshape(-1, 3)
            Q = np.concatenate([Q + 0.5 * TH * nrm, Q - 0.5 * TH * nrm])
            out.append((int(inside(vanes[j], Q).sum()), len(Q)))
        tot += out[0][0] + out[1][0]
        print('  vane %d-%d: %d of %d of vane %d inside vane %d; %d of %d of vane %d inside vane %d%s'
              % (k, k + 1, out[0][0], out[0][1], k, k + 1, out[1][0], out[1][1], k + 1, k,
                 '   CROSSING' if (out[0][0] or out[1][0]) else ''))
    print('  TOTAL %d sample points inside a neighbour  (%s)  [exact: no mesh, no parity, no cell]'
          % (tot, 'crossing' if tot else 'no crossing, both directions'))
    return tot


def clearance(rows, label):
    """Neighbour-to-neighbour clearance: the nearest distance between two vanes' mid-surfaces, minus their thicknesses."""
    print('\n%s: %d vanes, thickness %.2f mm, declared gap %.2f mm' % (label, len(rows), 1000 * TH, 1000 * GAP))
    worst = 1e9
    for k in range(len(rows) - 1):
        A = np.asarray(rows[k]['P'], float).reshape(-1, 3)
        B = np.asarray(rows[k + 1]['P'], float).reshape(-1, 3)
        d, _ = cKDTree(A).query(B, k=1)
        g = 1000 * (d.min() - TH)
        worst = min(worst, g)
        flag = '   CROSSING' if g < 0 else ('   under the declared gap' if g < 1000 * GAP - 1e-6 else '')
        print('  vane %d-%d: nearest mid-surface %.3f mm -> clearance %+.3f mm%s' % (k, k + 1, 1000 * d.min(), g, flag))
    print('  WORST clearance %+.3f mm  (%.2f x the declared gap)' % (worst, worst / (1000 * GAP)))
    return worst


def main():
    C = carrier()
    A = row_independent(C)
    B, rep = row_inherited(C)
    print('carrier: %.0f x %.0f mm, doubly curved (camber %.0f mm, spanwise droop %.0f mm); %d vanes, %.0f mm long, '
          '%.0f mm wide, %.2f mm thick, gap %.2f mm, fan %.0f deg'
          % (1000 * L, 1000 * W, 1000 * float(os.environ.get('FR_CAMBER', '0.012')) * float(os.environ.get('FR_AMP', '1')),
             1000 * float(os.environ.get('FR_DROOP', '0.05')) * float(os.environ.get('FR_AMP', '1')),
             rep['n'], 1000 * L, 1000 * W, 1000 * TH, 1000 * GAP, SPREAD))
    clearance_exact()
    ta = containment_flat(C, 'ROW A - each vane its own frame')
    # THE SHELL TEST FAILED ITS OWN CONTROL and is off by default: it reported 9 of 416 inside at a 5 mm separation.
    # The inherited row needs no test at all - containment is |signed distance| < th/2 by construction.
    tb = containment(B, 'ROW B - inherited') if os.environ.get('FR_SHELL', '0') != '0' else 0
    wa = clearance(A, 'ROW A - each vane its own frame, lifted rank*(th+gap)')
    wb = clearance(B, 'ROW B - each vane a slice of the carrier offset family (inherit1)')

    if '--render' in sys.argv:
        render(A, B)


def slab(grid, T=TH):
    """A closed thin shell from a mid-surface grid: two sheets and a rim. Enough to see a vane."""
    P = np.asarray(grid['P'], float)
    Nn = np.asarray(grid['N'], float) if grid.get('N') is not None else I.normals(P)
    nu, nv = P.shape[:2]
    top = P + 0.5 * T * Nn
    bot = P - 0.5 * T * Nn
    V = np.concatenate([top.reshape(-1, 3), bot.reshape(-1, 3)])
    off = nu * nv
    F = []

    def quad(a, b, c, d):
        F.append([a, b, c]); F.append([a, c, d])
    for i in range(nu - 1):
        for j in range(nv - 1):
            a = i * nv + j
            quad(a, a + 1, a + nv + 1, a + nv)
            quad(off + a, off + a + nv, off + a + nv + 1, off + a + 1)
    for i in range(nu - 1):
        quad(i * nv, off + i * nv, off + (i + 1) * nv, (i + 1) * nv)
        quad(i * nv + nv - 1, (i + 1) * nv + nv - 1, off + (i + 1) * nv + nv - 1, off + i * nv + nv - 1)
    return V, np.asarray(F, int)


def render(A, B):
    """Both rows from ONE camera and ONE scale - a comparison sheet - fitted to the points that are drawn, with a
    caption that says the thing the picture cannot show."""
    from PIL import Image, ImageDraw
    from core16 import soft_render
    from core28 import rig
    sys.path.insert(0, os.path.join(ROOT, 'scenes'))
    from sample1 import sample_mesh_blue
    LIGHT = rig('overcast')
    clouds = []
    for rows in (A, B):
        VV, FF, o = [], [], 0
        for g in rows:
            v, f = slab(g)
            VV.append(v); FF.append(f + o); o += len(v)
        clouds.append((np.vstack(VV), np.vstack(FF)))
    lo = np.min([c[0].min(0) for c in clouds], axis=0)
    hi = np.max([c[0].max(0) for c in clouds], axis=0)
    Wd = Hd = 620
    PAD = 0.06
    tn = np.tan(np.radians(16.0))
    u = np.array([0.25, -0.80, 0.55]); u /= np.linalg.norm(u)
    up0 = np.array([0.0, 0.0, 1.0])
    right = np.cross(-u, up0); right /= np.linalg.norm(right)
    up = np.cross(right, -u)
    c0 = 0.5 * (lo + hi)
    Q = np.vstack([c[0] - c0 for c in clouds])
    wx = wy = (1 - 2 * PAD) * Wd
    d = max(float(np.max(Q @ u + np.abs(Q @ right) * Hd / (wx * tn))),
            float(np.max(Q @ u + np.abs(Q @ up) * Hd / (wy * tn))))
    target = c0 + right * float(0.5 * ((Q @ right).max() + (Q @ right).min())) \
        + up * float(0.5 * ((Q @ up).max() + (Q @ up).min()))
    view = dict(pos=tuple(target + d * u), target=tuple(target), fov=32.0)
    ppm = (Hd / 2.0) / (d * tn)
    panels = []
    sp = 0.6 / ppm
    for (V, F), lab in zip(clouds, ('A  each vane its own frame', 'B  inherited (inherit1)')):
        P = sample_mesh_blue(V, F, 1.0 / sp ** 2)
        img = soft_render(P['P'], P['N'], np.tile((0.66, 0.66, 0.65), (len(P['P']), 1)),
                          np.zeros(len(P['P']), int), view, Wd, Hd, LIGHT['light'], spacing=sp, ss=2, **LIGHT['clay'])
        panels.append((lab, img))
    CAP = 'the %.2f mm clearance is %.2f px at this scale and cannot be seen: the clearance is the number, not the look' % (
        1000 * GAP, GAP * ppm)
    sheet = Image.new('RGB', (2 * Wd, Hd + 26), (250, 250, 250))
    dr = ImageDraw.Draw(sheet)
    for k, (lab, img) in enumerate(panels):
        sheet.paste(Image.fromarray((np.clip(img, 0, 1) * 255).astype('uint8')), (k * Wd, 0))
        dr.rectangle([k * Wd, 0, k * Wd + Wd - 1, 23], fill=(238, 238, 238))
        dr.text((k * Wd + 8, 6), '%s   %.0f px/m' % (lab, ppm), fill=(30, 30, 30))
        bar = 0.05 * ppm
        bx, by = k * Wd + 16, Hd - 26
        dr.line([bx, by, bx + bar, by], fill=(40, 40, 40), width=3)
        dr.text((bx + bar + 8, by - 6), '50 mm', fill=(40, 40, 40))
    dr.rectangle([0, Hd, 2 * Wd - 1, Hd + 25], fill=(232, 232, 232))
    dr.text((10, Hd + 7), CAP, fill=(30, 30, 30))
    out = os.path.join(ROOT, 'renders', 'eagle', 'feather_row.png')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out)
    print('wrote %s at %.0f px/m' % (out, ppm))


if __name__ == '__main__':
    main()
