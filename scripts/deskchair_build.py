"""deskchair_build: assemble the desk chair from the parts in deskchair_parts. Writes renders/desk_chair/build.npz and prints
the per-part and per-union check lines. Units mm."""
import os, sys, time, hashlib, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
import deskchair_parts as P
import bool1
import shell_wall as sw

OUT = os.path.join(ROOT, 'renders', 'desk_chair')
os.makedirs(OUT, exist_ok=True)
LOG = []


def say(*a):
    s = ' '.join(str(x) for x in a)
    print(s); sys.stdout.flush(); LOG.append(s)


def chk(name, M):
    c = bool1.check(M)
    say('%-14s tris %6d  vol %12.1f  closed %s  bnd %d  nm %d  flip %d' % (
        name, len(M[1]), c['volume'], c['closed'], c['boundary_edges'], c['nonmanifold_edges'], c['flipped_edges']))
    return c


SEAT_T = 24.0
BACK_T = 24.0
parts = {}
meta = {}

# ------------------------------------------------------------- seat: freeform surface, then a real wall
SA, SB, SN = 240.0, 230.0, 3.0
def zseat(x, y, s, t):
    rho = (np.abs(x / SA) ** SN + np.abs(y / SB) ** SN) ** (1 / SN)
    r2 = (x / SA) ** 2 + ((y - 15) / SB) ** 2
    dish = -9 * (1 - np.minimum(r2, 1))
    front = 6 * np.clip(y / SB, 0, 1) ** 2      # a slight lift of the front edge is not wanted; the waterfall is the front
    e = np.maximum(rho - 0.60, 0) / 0.40      # rim B: roll-off starts at rho 0.60 (decision 10:52), drop 38
    return 500 + dish - 38 * P._smooth(e) - front * 0
S_seat, V, F = P.freeform_patch(zseat, SA, SB, SN, nctrl=25, nu=72, name='seat')
V, F = P.face_up(V, F, (0, 0, 1))
V, F, fo = P.cushion(V, F, SEAT_T)
parts['seat'] = (V, F)
meta['seat_fold_min_cos'] = fo['min_cos']
meta['seat_fold_onset'] = float(sw.fold_onset(*P.face_up(*S_seat.mesh(72, 72), (0, 0, 1)), lo=4, hi=60, iters=8))

# ------------------------------------------------------------- back: freeform surface in a tilted frame, then a wall
TILT = np.radians(10.0)
ex = np.array([1.0, 0, 0]); eh = np.array([0, -np.sin(TILT), np.cos(TILT)]); en = np.cross(ex, eh)
en = en if en[1] > 0 else -en
BA, BB, BN = 212.0, 235.0, 3.2
BC = np.array([0.0, -255.0, 800.0])            # centre of the surface
def wback(x, h, s, t):
    wrap = x ** 2 / (2 * 600.0)
    lumbar = 22 * np.exp(-((h + 70) / 110.0) ** 2)
    rho = (np.abs(x / BA) ** BN + np.abs(h / BB) ** BN) ** (1 / BN)
    edge = -14 * P._smooth((rho - 0.75) / 0.25)   # back rim B: roll-off starts at rho 0.75, drop 14 (onset 31.34 at nu 576)
    return wrap + lumbar + edge
S_back, V, F = P.freeform_patch(wback, BA, BB, BN, nctrl=25, nu=72, name='back')
# local (x, h, w) -> world
Vw = BC + V[:, :1] * ex + V[:, 1:2] * eh + V[:, 2:3] * en
V, F = P.face_up(Vw, F, en)
V, F, fo = P.cushion(V, F, BACK_T)
parts['back'] = (V, F)
meta['back_fold_min_cos'] = fo['min_cos']
# a point inside the back wall low on its centre line, for the spine to end in
Pl = S_back.point(0.5, 0.5)
Pc0 = BC + Pl[0] * ex + Pl[1] * eh + Pl[2] * en

def back_pt(h):
    # surface point at local (0, h) from the NURBS, found by nearest sample
    us, vs, X = S_back.grid_fast(61, 61)
    d = (X[..., 0] ** 2 + (X[..., 1] - h) ** 2)
    i, j = np.unravel_index(d.argmin(), d.shape)
    Q = X[i, j]
    return BC + Q[0] * ex + Q[1] * eh + Q[2] * en

# ------------------------------------------------------------- spine: a flat bar from the mechanism up into the back's wall
pa = np.array([0.0, -70.0, 455.0])
pb = back_pt(-120.0) - (BACK_T * 0.5) * en
pm = np.array([0.0, -165.0, 520.0])
tt = np.linspace(0, 1, 40)[:, None]
# quadratic bezier through a bend
path = (1 - tt) ** 2 * pa + 2 * (1 - tt) * tt * pm + tt ** 2 * pb
Vs, Fs = P.sweep(path, np.full(40, 30.0), np.full(40, 9.0), n=3.0, k=40, up=en)
parts['spine'] = (Vs, Fs)
meta['spine_end'] = pb.tolist()

# ------------------------------------------------------------- mechanism plate, column, hub
parts['mech'] = P.rbox((0, -15, 452), (250, 210, 48))
parts['column'] = P.revolve([(34, 138), (40, 158), (40, 168), (33, 180), (31, 300), (31, 306), (24, 312), (22, 330), (22, 445)], k=40)
parts['hub'] = P.revolve([(46, 78), (60, 86), (64, 104), (64, 126), (58, 140), (44, 154)], k=40)

# ------------------------------------------------------------- five arms with casters
arm_parts = []
for k in range(5):
    ang = np.radians(90 + 72 * k)
    rr = np.linspace(30, 330, 26)
    zc = 118 - 38 * ((rr - 30) / 300) ** 0.9
    pth = np.stack([rr, np.zeros_like(rr), zc], -1)
    w = 34 - 15 * ((rr - 30) / 300)
    h = 25 - 12 * ((rr - 30) / 300)
    A = P.sweep(pth, w, h, n=3.0, k=24, up=(0, 0, 1))
    # caster in the arm's frame, radial = +x
    cx = 330.0
    housing = bool1.cylinder((cx, 0, 49), (cx, 0, 84), 15, 28)
    bridge = P.rbox((cx, 0, 56), (44, 50, 8))
    pl1 = P.rbox((cx, 15, 40), (40, 6, 36))
    pl2 = P.rbox((cx, -15, 40), (40, 6, 36))
    wheel = bool1.cylinder((cx, -10, 24), (cx, 10, 24), 24, 40)
    axle = bool1.cylinder((cx, -19, 24), (cx, 19, 24), 5, 20)
    comp = [A, housing, bridge, pl1, pl2, wheel, axle]
    R = P.rot_z(ang)
    arm_parts.append([P.transform(m, R) for m in comp])
parts['arms'] = arm_parts

for k, v in parts.items():
    if k != 'arms':
        chk(k, v)
for i, g in enumerate(arm_parts):
    for j, m in enumerate(g):
        c = bool1.check(m)
        if not (c['closed'] and c['manifold']):
            say('ARM PART OPEN', i, j, c)
say('operand checks done')

import pickle
pickle.dump(dict(parts=parts, meta=meta, BC=BC, en=en, eh=eh), open('/tmp/chair_parts.pkl', 'wb'))
say(json.dumps(meta))
