"""Does reach 1.5 open the creases the fillet exists for? (one knob: Network reach, 1.5 vs 4.0)

WHY. core/reach1.py showed the muzzle's width is set by reach: at 4.0 the mask is 0.91 at a muzzle tip
215 mm from the joint, and at 1.5 the tip is outside the sphere and the width is exactly raw. Before any
change to reach, the question is what a smaller reach costs at the joints it is for.

INSTRUMENT. At a joint point q, in the plane through q that contains the crook direction (skin1's `bis`)
and the child's axis, the distance from q to the surface is found along every direction at 1 degree steps:
first crossing from inside outward, bisected to a 0.4 micrometre bracket. r_min on the crook half (within
90 deg of bis) is how much material there is at the inside of the bend; a fillet raises it, no fillet
leaves the V's vertex. r at 90 deg is the side of the limb, which no fillet of this size should touch.
THE CORNER. The outline is the polyline P(phi) = q + r(phi) d(phi). Its turning angle between consecutive
segments, in degrees per 1 degree step, is ~1 deg on a smooth surface and spikes where the surface has a
corner. The crease is the largest such turning on the circle; a fillet lowers it, no fillet leaves it.
INSTRUMENT FAULT, caught in the first run and fixed here: I first measured the outline angle as the angle
subtended at q by P(phi-6) and P(phi+6). That angle IS the 12 degree window, for any r(phi) whatsoever -
a tautology that printed 12.0 at every joint. It measured the window, not the shape. The turning angle
below is a real corner detector; the r_min column of the first run is unaffected by the fault.

PREDICTION, written before the run:
 P1. r_min at the crook and the outline angle are THE SAME at reach 1.5 and at 4.0, within 0.2 mm and
     1 degree, at every joint tested. Reason: the crease lies within about 2 rho of q, and the mask
     smoothstep((reach - |P-q|) / (0.35 reach)) is exactly 1 wherever |P-q| < 0.65 reach; the tightest
     reach here is 113 mm, so 0.65 reach = 73 mm, far beyond any crease. Reach is a distance from the
     joint, and a crease is AT the joint - that is why the same knob fixes the muzzle and leaves the
     crease alone.
 P2. FALSIFIER: any joint whose r_min moves by more than 0.5 mm between the settings names a crease
     farther from q than 0.65 reach, and then this mask model is wrong at that joint.
 P3. jaw<-head is included and is expected NOT to move either: its problem is at 215 mm from q, not at
     the crease. If it moves, the crease and the muzzle are one thing and reach is not the separator.
 WHAT MUST NOT MOVE: r_min and r at 90 deg. If they move, the answer is not a cap.

ALSO, the arithmetic main asked for: a cap at k x the CHILD's own length, min(4.0 x max(rp, rc, rho),
k x Lc), joint by joint - how many joints it changes, by how much, and how many it does not touch.

USAGE  python3 core/crease1.py
"""
import sys, os, math
import numpy as np
sys.path[:0] = ['core', 'scenes']
import skin_horse as HH, skin1 as S, core41 as C

H = float(os.environ.get('HH', '0.010'))
REACHES = (1.5, 4.0)
KP = float(os.environ.get('KCAP', '1.5'))
TEST = [('trunk', 'foreArmR'), ('foreArmR', 'foreCannonR'), ('foreCannonR', 'forePasternR'),
        ('forePasternR', 'foreHoofR'), ('hindFemurR', 'hindTibiaR'), ('hindTibiaR', 'hindCannonR'),
        ('trunk', 'neck'), ('neck', 'head'), ('head', 'jaw'),
        ('trunk', 'tail'), ('head', 'earR'), ('hindPasternR', 'hindHoofR'),
        ('hindCannonR', 'hindPasternR'),
        ('trunk', 'hindFemurR')]   # ADDED 20:49: the HIP was missing from this set. It has the largest rho (95.2 mm)
                                   # and the largest reach (795.0 mm) of any joint in the body, and the set was
                                   # written without being checked against the scene's own joint list (24 joints,
                                   # 14 distinct pair types). Found by the prediction-constant sweep.
PHI = np.arange(0.0, 360.0, 1.0)


def build(reach):
    net = S.Network(HH.bones(), h=H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP,
                    joint_k=HH.JOINT_K, cap_follow=True, reach=reach)
    pose, soles = HH.plant(net)
    net.pose(pose)
    return net


def blen(b):
    P = C.spline(np.asarray(b.ctrl, float), b.ds)
    return float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())


def profile(net, i, j):
    """r(phi) from q, 1 deg steps, first inside-out crossing."""
    for (a, b_, rho, q, reach, gate, bis, rm) in net.joints:
        if a == i and b_ == j:
            break
    tc = S._tangent(net.bones[j].ctrl, 0.0)
    u1 = tc / max(np.linalg.norm(tc), 1e-12)          # the child's axis at its root
    if bis is not None:                               # chain: the plane must contain the crook
        u2 = bis - (bis @ u1) * u1
    else:                                             # branch: the fillet goes all the way round
        u2 = np.cross(u1, np.array([0.0, 0.0, 1.0]))
    u2 = u2 / max(np.linalg.norm(u2), 1e-12)
    ph = np.radians(PHI)
    D = np.cos(ph)[:, None] * u1 + np.sin(ph)[:, None] * u2
    lo = np.full(len(PHI), 1e-3); hi = np.full(len(PHI), 0.40)
    fhi = np.asarray(net.field(q + 0.40 * D)).ravel()
    void = fhi < 0
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        fm = np.asarray(net.field(q + mid[:, None] * D)).ravel()
        inside = fm < 0
        lo = np.where(inside, mid, lo); hi = np.where(inside, hi, mid)
    r = 0.5 * (lo + hi)
    r[void] = np.nan
    return r, q, reach, rho, u1, D


def mask_at(q, reach, P):
    m = np.clip((reach - np.linalg.norm(P - q)) / max(reach * 0.35, 1e-9), 0, 1)
    return (m * m * (3 - 2 * m))


print('crease test, one knob: reach 1.5 vs 4.0. h=%.4f (field is h-independent), FILLET=%.3f' % (H, HH.FILLET))
print('r = distance from the joint point q to the surface, mm; crook = within 90 deg of bis')
res = {}
for R in REACHES:
    net = build(R)
    idx = net.index
    for (pn, cn) in TEST:
        i, j = idx[pn], idx[cn]
        r, q, reach, rho, u1, D = profile(net, i, j)
        k = int(np.nanargmin(r))                       # closest the surface comes to q, all round
        kc = int(np.nanargmin(np.where((PHI <= 90.0) | (PHI >= 270.0), r, np.inf)))
        side = int(np.nanargmin(np.abs(PHI - 90.0)))
        P = q + r[:, None] * D
        seg = np.roll(P, -1, axis=0) - P
        nxt = np.roll(seg, -1, axis=0)
        cs = (seg * nxt).sum(1) / np.maximum(np.linalg.norm(seg, axis=1) * np.linalg.norm(nxt, axis=1), 1e-18)
        turn = np.degrees(np.arccos(np.clip(cs, -1, 1)))
        turn[np.isnan(r)] = np.nan
        # LOCAL only: the corner must be inside the region a fillet of this radius can act on.
        # Unrestricted, the sharpest corner on a 400 mm circle is usually another limb or the ground
        # (measured: 108.9 deg/step at 333 mm from the pastern joint), which is not this joint's crease.
        loc = r <= 2.5 * rho
        if not np.any(loc):
            loc = r <= 4.0 * rho
            widen = 4.0
        else:
            widen = 2.5
        if not np.any(loc):
            loc = np.isfinite(r); widen = -1.0
        turn = np.where(loc, turn, np.nan)
        kk = int(np.nanargmax(turn))
        ang = turn[kk]; kphi = PHI[kk]
        Pk = P[k]
        Pc = P[kk]
        res[(R, pn, cn)] = dict(rmin=1000 * r[k], rcrook=1000 * r[kc], side=1000 * r[side], ang=ang,
                                dist=1000 * np.linalg.norm(Pk - q), mask=mask_at(q, reach, Pk),
                                phi=PHI[k], reach=1000 * reach, rho=1000 * rho,
                                cr=1000 * r[kk], cmask=mask_at(q, reach, Pc), cphi=kphi, widen=widen,
                                cdist=1000 * np.linalg.norm(Pc - q))

hdr = ' %-30s | r_min 1.5   4.0    d | corner 1.5   4.0  d | r@corner 1.5   4.0 | mask 1.5 / 4.0' % 'joint (parent <- child)'
print(hdr); print('-' * len(hdr))
worst = 0.0
for (pn, cn) in TEST:
    a = res[(1.5, pn, cn)]; b = res[(4.0, pn, cn)]
    worst = max(worst, abs(a['rmin'] - b['rmin']))
    print(' %-30s | %6.2f %6.2f %+6.2f | %6.1f %6.1f %+5.1f | %8.1f %6.1f | %.2f / %.2f'
          % ('%s <- %s' % (pn, cn), a['rmin'], b['rmin'], b['rmin'] - a['rmin'],
             a['ang'], b['ang'], b['ang'] - a['ang'], a['cr'], b['cr'], a['cmask'], b['cmask'])
          + ('' if abs(a['cr'] - b['cr']) < 1.0 else '  <- DIFFERENT PLACE'))
nz = [t for t in TEST if abs(res[(1.5, *t)]['rmin'] - res[(4.0, *t)]['rmin']) < 0.005]
print('\njoints measured: %d distinct types (left and right share). r_min UNCHANGED (to 0.005 mm) at %d of them.'
      % (len(TEST), len(nz)))
for t in TEST:
    a = res[(1.5, *t)]; b = res[(4.0, *t)]
    d = b['rmin'] - a['rmin']
    if abs(d) >= 0.005:
        print('  moves: %-30s %+.2f mm on a %.1f mm feature (%.1f%%)'
              % ('%s <- %s' % t, d, a['rmin'], 100 * d / a['rmin']))
print('largest |r_min(4.0) - r_min(1.5)|: %.2f mm  (falsifier was 0.5 mm)' % worst)
wc = max(abs(res[(1.5, p, c)]['ang'] - res[(4.0, p, c)]['ang']) for (p, c) in TEST)
print('largest |corner(4.0) - corner(1.5)|: %.2f deg per 1 deg step (a smooth surface reads ~1.0)' % wc)
print('that difference is the two-setting spread; the bisection bracket is 0.4 micrometre, so any')
print('difference above 0.01 mm would be real and not the instrument.')

print('\nCAP ARITHMETIC  cap = min(4.0 x max(rp, rc, rho), k x Lc), k = %.2f, Lc = the child bone path length' % KP)
net = build(4.0)
by = {b.name: b for b in net.bones}
L = {n: blen(by[n]) for n in by}
rows = []
for (a, b_, rho, q, reach, gate, bis, rm) in net.joints:
    pn, cn = net.bones[a].name, net.bones[b_].name
    cap = min(reach, KP * L[cn])
    rows.append((pn, cn, reach, L[cn], cap, cap / reach))
rows.sort(key=lambda t: t[5])
chg = [t for t in rows if t[4] < t[2] - 1e-9]
print(' %-14s <- %-14s reach mm  child L mm  cap mm  cap/reach' % ('parent', 'child'))
for (pn, cn, reach, Lc, cap, ratio) in rows:
    print(' %-14s <- %-14s %7.1f  %9.1f  %7.1f  %.2f%s'
          % (pn, cn, 1000 * reach, 1000 * Lc, 1000 * cap, ratio, '   <- CHANGED' if cap < reach - 1e-9 else ''))
print('\nHOW MANY JOINTS DOES A CAP AT k x CHILD LENGTH CHANGE?  (the count is the safety argument)')
print('  k     joints changed / 24   smallest cap/reach   head<-jaw reach mm')
for kk_ in (1.5, 1.2, 1.0, 0.9, 0.86, 0.8, 0.6):
    ch = [(pn, cn, reach, Lc, min(reach, kk_ * Lc)) for (pn, cn, reach, Lc, cap, ratio) in rows if min(reach, kk_ * Lc) < reach - 1e-9]
    jaw = [t for t in rows if t[0] == 'head' and t[1] == 'jaw'][0]
    print('  %.2f   %2d / 24              %.2f                %.1f'
          % (kk_, len(ch), min([t[4] / t[2] for t in ch]) if ch else 1.0, 1000 * min(jaw[2], kk_ * jaw[3])))
print('  the muzzle tip is 215.2 mm from the jaw joint, so a cap only touches the muzzle below')
print('  k = 215.2 / 248.8 = %.2f x the jaw length. At k = 1.5 the muzzle is UNCHANGED.' % (215.2 / 248.8))
print('\n%d of %d joints changed by the cap at k = %.2f; %d untouched.'
      % (len(chg), len(rows), KP, len(rows) - len(chg)))
if chg:
    print('changed, largest reduction first:')
    for (pn, cn, reach, Lc, cap, ratio) in chg:
        d = 1000 * (reach - cap)
        rr = res[(4.0, pn, cn)]['cdist'] if (4.0, pn, cn) in res else None
        keep = ('crease %.1f mm vs 0.65 x cap %.1f mm: %s'
                % (rr, 0.65 * 1000 * cap, 'inside' if rr < 0.65 * 1000 * cap else 'OUTSIDE')) if rr is not None else None
        print('  %-14s <- %-14s reach %.1f -> %.1f mm (-%.1f mm, x%.2f)  %s'
              % (pn, cn, 1000 * reach, 1000 * cap, d, cap / reach, keep if keep else 'crease not measured'))
