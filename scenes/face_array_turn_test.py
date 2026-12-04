# face_array where the face direction TURNS with height: the tower's rounded-square plan, 8 deg per drum, 32 deg over four drums.
# Also pins where the 1.5% column error on the constant-side cylinder came from. python3 -u scenes/face_array_turn_test.py
import os, sys, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, surfpat1 as S, layout1 as L
from surf_view import render
from PIL import Image

R, H, TURN, STEP = 5.0, 8.0, 32.0, 0.5


def half(rad=R, h=H, nu=80, nv=48, span=0.8 * np.pi):
    th = np.linspace(-span / 2, span / 2, nu); z = np.linspace(0, h, nv)
    V = np.array([[rad * np.sin(t), -rad * np.cos(t), zz] for t in th for zz in z])
    F = np.array([[i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1] for i in range(nu - 1) for j in range(nv - 1)]); return V, F


def ring(rad=R, h=H, nu=96, nv=48):
    """Full cylinder, seam column duplicated: a band 120 deg wide never reaches the seam, so the row chains are clean arcs."""
    th = np.linspace(-np.pi, np.pi, nu); z = np.linspace(0, h, nv)
    V = np.array([[rad * np.sin(t), -rad * np.cos(t), zz] for t in th for zz in z])
    F = np.array([[i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1] for i in range(nu - 1) for j in range(nv - 1)]); return V, F


def side_at(turn, offset=0.0):
    """Face direction as a function of height: turns `turn` degrees bottom to top, starting at azimuth `offset`."""
    return lambda z: (np.sin(np.radians(offset + turn * z / H)), -np.cos(np.radians(offset + turn * z / H)), 0.0)


def centre_az(P):
    """Azimuth of the band centre from the mean unit vector, so it wraps cleanly (0 = -y, +90 = +x, matching the cylinder parameter)."""
    v = P / np.maximum(np.linalg.norm(P[:, :2], axis=1), 1e-12)[:, None]
    return float(np.degrees(np.arctan2(v[:, 0].mean(), -v[:, 1].mean())))


out = []
def line(s):
    print(s); out.append(s)


def examine(name, g, turn, offset=0.0):
    if not hasattr(g, 'mats'):
        line('%s: NOTHING SELECTED (%s)' % (name, g.report[0]['message'])); return None, 9e9, 0.0
    P, M = g.points, g.mats
    ang = np.degrees(np.arccos(np.clip((M[:, :3, 2] * S._n(g.normal)).sum(1), -1, 1)))
    rows = sorted({int(r) for r in g.row})
    ns = sorted({int(r['n']) for r in g.rows})
    dev, steps = [], []
    for r in rows:
        m = np.where(g.row == r)[0]; zz = float(P[m][:, 2].mean())
        dev.append(abs((centre_az(P[m]) - (offset + turn * zz / H) + 180.0) % 360.0 - 180.0))
        m = m[np.argsort(g.col[m])]
        if len(m) > 2: steps.append(np.linalg.norm(np.diff(P[m], axis=0), axis=1))
    dev = np.array(dev); st = np.concatenate(steps)
    spread = max((d.max() - d.min()) / max(d.mean(), 1e-12) for d in steps)
    line('%s: %d placements, %d rows x cols %s; z-vs-normal worst %.2f deg; band centre azimuth vs the direction the height asks for: worst %.2f deg (bottom %.2f, top %.2f); '
         'column step placed mean %.4f vs requested %.4f (%.2f%% off), within-row spread %.2g%% (chord measured; on R=%.0f a %.2f step has chord/arc %.6f)' % (
             name, len(P), len(rows), ns, ang.max(), dev.max(), centre_az(P[g.row == rows[0]]), centre_az(P[g.row == rows[-1]]),
             st.mean(), STEP, 100 * abs(st.mean() / STEP - 1), 100 * spread, R, STEP, 2 * R * np.sin(STEP / (2 * R)) / STEP))
    return M, float(dev.max()), float(st.mean())


# ---- 0. CONTROL: the constant-side half-cylinder from the earlier test, both step_fit modes: where the 1.5% came from
Vh, Fh = half()
gc = S.face_array(Vh, Fh, side=(0, -1, 0), up=(0, 0, 1), spacing=(STEP, STEP))
line('control half-cylinder constant side, count mode: ' + [r for r in gc.report if r['name'] == 'column_step'][0]['message'])
for r in sorted(gc.rows, key=lambda r: -abs(r['step'] / STEP - 1))[:2]:
    line('  worst row %d: length %.4f, n %d, step %.4f (%.2f%% off %.2f; length/step = %.3f, so the count rounds to %d)' % (
        r['row'], r['length'], r['n'], r['step'], 100 * abs(r['step'] / STEP - 1), STEP, r['length'] / STEP, r['n']))
gs = S.face_array(Vh, Fh, side=(0, -1, 0), up=(0, 0, 1), spacing=(STEP, STEP), step_fit='step')
line('control half-cylinder constant side, step mode: ' + [r for r in gs.report if r['name'] == 'column_step'][0]['message'])

# ---- 1. THE TOWER CASE: a full ring, face direction turning 32 deg bottom to top (a half-cylinder clips the band at the top:
#         the band is 120 deg wide, so at the top it runs past the mesh edge and the row centre is pulled in; the tower is a closed body)
Vc, Fc = ring()
g1 = S.face_array(Vc, Fc, side=side_at(TURN), up=(0, 0, 1), spacing=(STEP, STEP))
M1, dv1, sm1 = examine('turning side 32 deg, count mode', g1, TURN)
line('  face report: ' + g1.report[0]['message'])
g2 = S.face_array(Vc, Fc, side=side_at(TURN), up=(0, 0, 1), spacing=(STEP, STEP), step_fit='step')
M2, dv2, sm2 = examine('turning side 32 deg, step mode', g2, TURN)
g3 = S.face_array(Vc, Fc, side=side_at(TURN), up=(0, 0, 1), spacing=(STEP, STEP), n_cols='auto')
M3, dv3, sm3 = examine("turning side 32 deg, n_cols=auto (one count on every row, the tower's case)", g3, TURN)
line('  auto report: ' + [r for r in g3.report if r['name'] == 'column_step'][0]['message'])
# the band-centre deviation against mesh resolution: if it halves when the faces halve, it is the selection boundary quantising, not a lag
for nu in (96, 192):
    Vr, Fr = ring(nu=nu); gr = S.face_array(Vr, Fr, side=side_at(TURN), up=(0, 0, 1), spacing=(STEP, STEP), n_cols='auto')
    _, dvr, smr = examine('  tracking check, %.2f deg of azimuth per face' % (360.0 / (nu - 1)), gr, TURN)

# ---- 2. the opposite face: a second call turned 180 deg, NOT a mirror (the band turns with height)
gb = S.face_array(Vc, Fc, side=side_at(TURN, 180.0), up=(0, 0, 1), spacing=(STEP, STEP), n_cols='auto')
Mb, dvb, smb = examine('opposite face, side turned 180 deg', gb, TURN, 180.0)
d180 = []
for r in sorted({int(r) for r in g3.row}):
    d180.append(abs(((centre_az(gb.points[gb.row == r]) - centre_az(g3.points[g3.row == r])) - 180.0 + 180.0) % 360.0 - 180.0))
line('  front-to-back band offset per row: worst %.2f deg off 180' % max(d180))

# ---- 3. why the mirror is NOT the far side here: mirror the front band across the plane through the axis and the bottom-face direction.
#         A mirror maps azimuth a -> -a, so the mirrored band sits at -a(z) while the back band sits at 180 + a(z): the gap is 180 + 2a(z).
nrm = np.array([0.0, -1.0, 0.0]); Pf = M3[:, :3, 3]
Pm = Pf - 2 * (Pf @ nrm)[:, None] * nrm
off, near = [], 0
for r in sorted({int(r) for r in g3.row}):
    m = g3.row == r
    Pmr = Pm[m]; mB = Mb[:, :3, 3][gb.row == r]
    off.append(abs(((centre_az(Pmr) - centre_az(mB)) + 180.0) % 360.0 - 180.0))
    near += int((np.linalg.norm(Pmr[:, None, :] - mB[None], axis=2).min(1) < 0.01).sum())
line('  mirror across y=0 against the true back face: the mirrored band sits %.1f deg (bottom) to %.1f deg (top) away from the back band in azimuth, %d of %d placements land within 1 cm. '
     'A turning band is not its own mirror: the far side is a second call with the side turned 180 deg, which lands %.2f deg off 180 on every row.' % (
         off[0], off[-1], near, len(Pf), max(d180)))

# ---- 4. THE REAL PLAN: a rounded square (corner radius 0.18 w) twisting 8 deg per drum over four drums, side = the front face direction at each height
def tower(w=6.0, h=8.0, cr=0.18, nk=160, nv=48, turn=TURN):
    a, b = w / 2, w / 2; r = cr * w
    # rounded square outline, counter-clockwise from the front-centre, corner arcs of radius r
    P = []
    for (cx, cy, a0) in ((a - r, -(b - r), -90.0), (a - r, b - r, 0.0), (-(a - r), b - r, 90.0), (-(a - r), -(b - r), 180.0)):
        for t in np.linspace(a0, a0 + 90.0, max(int(nk / 4), 4), endpoint=False):
            P.append([cx + r * np.cos(np.radians(t)), cy + r * np.sin(np.radians(t))])
    P = np.array(P)
    # the outline above starts at the +x corner: rotate so index 0 sits at the front centre (azimuth 0 = -y) for a clean seam
    P = np.roll(P, -int(np.argmin(np.abs(((np.degrees(np.arctan2(P[:, 0], -P[:, 1])) + 180) % 360) - 180))), 0)
    zs = np.linspace(0, h, nv); V = []
    for zz in zs:
        c, s_ = np.cos(np.radians(turn * zz / h)), np.sin(np.radians(turn * zz / h))
        V.append(np.c_[P[:, 0] * c - P[:, 1] * s_, P[:, 0] * s_ + P[:, 1] * c, np.full(len(P), zz)])
    V = np.concatenate(V); nP = len(P)
    F = np.array([[j * nP + k, j * nP + (k + 1) % nP, (j + 1) * nP + (k + 1) % nP, (j + 1) * nP + k]      # outward normals (CCW outline x up is inward)
                  for j in range(nv - 1) for k in range(nP)]); return V, F

Vt, Ft = tower()
gt = S.face_array(Vt, Ft, side=side_at(TURN), up=(0, 0, 1), spacing=(STEP, STEP), side_cos=0.9, n_cols='auto')
line('  rounded-square tower, flat front face (side_cos 0.9): ' + gt.report[0]['message'])
Mt, dvt, smt = examine('rounded-square tower, front face, n_cols=auto', gt, TURN)
line('  ' + [r for r in gt.report if r['name'] == 'column_step'][0]['message'])
gtc = S.face_array(Vt, Ft, side=side_at(TURN), up=(0, 0, 1), spacing=(STEP, STEP), side_cos=0.9)
line('  same tower, count mode: %d placements, cols %s' % (len(gtc.points), sorted({int(r['n']) for r in gtc.rows})))
gts = S.face_array(Vt, Ft, side=side_at(TURN), up=(0, 0, 1), spacing=(STEP, STEP), side_cos=0.9, step_fit='step')
line('  same tower, step mode: ' + [r for r in gts.report if r['name'] == 'column_step'][0]['message'])
gtb = S.face_array(Vt, Ft, side=side_at(TURN, 180.0), up=(0, 0, 1), spacing=(STEP, STEP), side_cos=0.9, n_cols='auto')
examine('  tower far face, side turned 180 deg', gtb, TURN, 180.0)

# ---- clay render: the ring with the opening box instanced on both bands
Vb, Fb = L.box(0.30, 0.40, 0.12)
Vi, Fi = L.Instances((Vb, Fb), np.concatenate([M3, Mb])).bake()
Vm, Fm = L.merge((Vc, L._tri(Fc)), (Vi, Fi))
os.makedirs('scenes/renders', exist_ok=True)
for tag, kw in (('', dict()), ('_clay', dict(flat=True))):
    im = render(Vm, Fm, size=(820, 660), az=0, el=10, fov=30, **kw)
    h = hashlib.sha256(im.tobytes()).hexdigest()[:8]
    fn = 'scenes/renders/face_array_turn_p1_%s%s.png' % (h, tag); Image.fromarray(im).save(fn); line('saved ' + fn)
# the tower render: openings on the front face and the far face, the plan turning with height
Mtf = S.face_array(Vt, Ft, side=side_at(TURN, 180.0), up=(0, 0, 1), spacing=(STEP, STEP), side_cos=0.9, n_cols='auto').mats
Vbox, Fbox = L.box(0.30, 0.40, 0.14)
Vi2, Fi2 = L.Instances((Vbox, Fbox), np.concatenate([Mt, Mtf])).bake()
Vt2, Ft2 = L.merge((Vt, L._tri(Ft)), (Vi2, Fi2))
for tag, kw in (('', dict()), ('_clay', dict(flat=True))):
    im = render(Vt2, Ft2, size=(760, 720), az=0, el=8, fov=30, **kw)
    h = hashlib.sha256(im.tobytes()).hexdigest()[:8]
    fn = 'scenes/renders/face_array_tower_p1_%s%s.png' % (h, tag); Image.fromarray(im).save(fn); line('saved ' + fn)
# ---- 5. the drum-by-drum twist, two builds. The face direction is CONSTANT inside a drum and jumps 8 deg at each joint (four drums, 32 deg).
#         a) each drum a RIGID prism rotated by 8k deg (how four twisted drums are actually built): the band should sit exactly on the face.
#         b) one continuously twisted mesh with the same step side: the body turns inside the drum while the side does not, so the band's
#            footprint slides across the face. Same tool, different build - worth knowing before the buildings agent picks one.
DR, ND = 2.0, 4
def side_drums(z, turn=8.0, drum=DR):
    k = min(int(np.floor(z / drum + 1e-9)), ND - 1)
    return (np.sin(np.radians(turn * k)), -np.cos(np.radians(turn * k)), 0.0)

def tower_drums(w=6.0, cr=0.18, nk=160, nv=14, turn=8.0, drum=DR, nd=ND):
    a = b = w / 2; r = cr * w; P0 = []
    for (cx, cy, a0) in ((a - r, -(b - r), -90.0), (a - r, b - r, 0.0), (-(a - r), b - r, 90.0), (-(a - r), -(b - r), 180.0)):
        for t in np.linspace(a0, a0 + 90.0, max(int(nk / 4), 4), endpoint=False):
            P0.append([cx + r * np.cos(np.radians(t)), cy + r * np.sin(np.radians(t))])
    P0 = np.array(P0); V, F, nP = [], [], len(P0); o = 0
    for k in range(nd):
        c, s_ = np.cos(np.radians(turn * k)), np.sin(np.radians(turn * k)); P = np.c_[P0[:, 0] * c - P0[:, 1] * s_, P0[:, 0] * s_ + P0[:, 1] * c]
        for zz in np.linspace(k * drum, (k + 1) * drum, nv):
            V.append(np.c_[P, np.full(nP, zz)])
        F += [[o + j * nP + q, o + j * nP + (q + 1) % nP, o + (j + 1) * nP + (q + 1) % nP, o + (j + 1) * nP + q] for j in range(nv - 1) for q in range(nP)]
        o += nv * nP
    return np.concatenate(V), np.array(F)

Vr, Fr = tower_drums()
for build, (Vx, Fx) in (('rigid drums', (Vr, Fr)), ('one continuously twisted mesh', (Vt, Ft))):
    for u0, tag in ((0.5, 'rows at cell centres'), (0.0, 'rows starting on the low edge')):
        gd = S.face_array(Vx, Fx, side=side_drums, up=(0, 0, 1), spacing=(STEP, STEP), side_cos=0.9, n_cols='auto', u_start=u0)
        rows = sorted({int(r) for r in gd.row}); det = []
        for r in rows:
            m = gd.row == r; zz = float(gd.points[m][:, 2].mean()); k = min(int(np.floor(zz / DR + 1e-9)), ND - 1)
            det.append((zz, centre_az(gd.points[m]), 8.0 * k))
        worst = max(abs((a - b + 180) % 360 - 180) for _, a, b in det)
        line('drum twist, %s, %s: %d placements, cols %s, %d rows; band centre vs its drum face direction worst %.2f deg; rows nearest a joint: %s' % (
            build, tag, len(gd.points), sorted({int(r['n']) for r in gd.rows}), len(rows), worst,
            ', '.join('%.2f' % d[0] for d in sorted(det, key=lambda d: min(abs(d[0] - k * DR) for k in range(1, ND)))[:3])))
        line('  ' + [r['message'][:150] for r in gd.report if r['name'] == 'columns'][0])


open('scenes/renders/face_array_turn_last.txt', 'w').write('\n'.join(out) + '\n')
