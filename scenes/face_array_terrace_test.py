# The tower's actual twist, as the parent described it: four drums, each turning continuously through 36 deg, with a 36 deg step at each
# terrace. Both readings of that sentence are measured, because the arithmetic differs: a 36 deg ramp per drum plus a 36 deg step per
# terrace totals 252 deg, while "the next drum starts where the last ended" is one 144 deg ramp with no step at all.
# python3 -u scenes/face_array_terrace_test.py
import os, sys, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, surfpat1 as S, layout1 as L
from surf_view import render
from PIL import Image

R, H, ND, STEP = 5.0, 8.0, 4, 0.5
DH = H / ND                     # 2.0 m per drum
TURN = 36.0                     # deg per drum


def ring(rad=R, h=H, nu=96, nv=48):
    th = np.linspace(-np.pi, np.pi, nu); z = np.linspace(0, h, nv)
    V = np.array([[rad * np.sin(t), -rad * np.cos(t), zz] for t in th for zz in z])
    F = np.array([[i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1] for i in range(nu - 1) for j in range(nv - 1)]); return V, F


def band(k, rad=R, nu=96, nv=13):
    """One drum on its own, z from k*DH to (k+1)*DH, so a per-drum call has no face straddling a terrace."""
    th = np.linspace(-np.pi, np.pi, nu); z = np.linspace(k * DH, (k + 1) * DH, nv)
    V = np.array([[rad * np.sin(t), -rad * np.cos(t), zz] for t in th for zz in z])
    F = np.array([[i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1] for i in range(nu - 1) for j in range(nv - 1)]); return V, F


def dir_at(deg):
    return lambda z: (np.sin(np.radians(deg(z))), -np.cos(np.radians(deg(z))), 0.0)


def ang_ramp(z, turn=TURN, dh=DH, nd=ND):                       # one continuous ramp: 0 -> 144, no step anywhere
    return turn * z / dh


def ang_step(z, turn=TURN, dh=DH, nd=ND):                       # ramp 36 inside each drum, step 36 at each terrace: 0 -> 252
    k = min(int(np.floor(z / dh + 1e-9)), nd - 1)
    return turn * k + turn * (z - k * dh) / dh + turn * k


def centre_az(P):
    v = P / np.maximum(np.linalg.norm(P[:, :2], axis=1), 1e-12)[:, None]
    return float(np.degrees(np.arctan2(v[:, 0].mean(), -v[:, 1].mean())))


out = []
def line(s):
    print(s); out.append(s)


def examine(name, g, ang, terraces=True):
    P, M = g.points, g.mats
    ang_err = np.degrees(np.arccos(np.clip((M[:, :3, 2] * S._n(g.normal)).sum(1), -1, 1)))
    rows = sorted({int(r) for r in g.row}); det = []
    for r in rows:
        m = g.row == r; zz = float(P[m][:, 2].mean())
        det.append((zz, abs((centre_az(P[m]) - ang(zz) + 180.0) % 360.0 - 180.0)))
    worst = max(d[1] for d in det)
    near = [d for d in det if min(abs(d[0] - k * DH) for k in range(1, ND)) <= 0.5]
    on = [d for d in det if min(abs(d[0] - k * DH) for k in range(1, ND)) < 1e-6]
    line('%s: %d placements, %d rows x cols %s; z-vs-normal worst %.2f deg; tracking worst %.2f deg overall, %.2f deg at rows within 0.5 m of a terrace%s' % (
        name, len(P), len(rows), sorted({int(r['n']) for r in g.rows}), ang_err.max(), worst,
        max([d[1] for d in near]) if near else 0.0,
        (', %.2f deg at rows sitting exactly on a terrace (z = %s)' % (max(d[1] for d in on), ', '.join('%.2f' % d[0] for d in on))) if on else ', no row sits exactly on a terrace'))
    return M, det


Vc, Fc = ring()
for nm, ang in (('ramp+step (36 deg per drum + 36 deg step per terrace, 252 deg total)', ang_step),
                ('one ramp (144 deg over the height, no step)', ang_ramp)):
    for u0, tag in ((0.5, 'rows at cell centres'), (0.0, 'rows starting on the low edge')):
        g = S.face_array(Vc, Fc, side=dir_at(ang), up=(0, 0, 1), spacing=(STEP, STEP), n_cols='auto', u_start=u0)
        M, det = examine('  ' + nm + ', ' + tag, g, ang)
        line('    per row (z -> tracking error): ' + '; '.join('%.2f -> %.2f' % d for d in det))
        if u0 == 0.5 and ang is ang_step:
            Mstep = M

# the natural construction: four drums, one call each, each drum's own ramp, no face straddling a terrace
tot, cols = 0, []
for k in range(ND):
    Vk, Fk = band(k)
    gk = S.face_array(Vk, Fk, side=dir_at(lambda z, k=k: ang_ramp(z)), up=(0, 0, 1), spacing=(STEP, STEP), n_cols='auto')
    Mk, det = examine('  drum %d on its own (z %.1f..%.1f, side ramp 36 deg inside the drum)' % (k, k * DH, (k + 1) * DH), gk, ang_ramp)
    tot += len(gk.points); cols.append(sorted({int(r['n']) for r in gk.rows}))
line('four per-drum calls: %d placements, columns per drum %s, every drum tracking its own ramp' % (tot, cols))

Vb, Fb = L.box(0.30, 0.40, 0.12)
Vi, Fi = L.Instances((Vb, Fb), Mstep).bake()
Vm, Fm = L.merge((Vc, L._tri(Fc)), (Vi, Fi))
os.makedirs('scenes/renders', exist_ok=True)
for tag, kw in (('', dict()), ('_clay', dict(flat=True))):
    im = render(Vm, Fm, size=(820, 660), az=0, el=8, fov=30, **kw)
    h = hashlib.sha256(im.tobytes()).hexdigest()[:8]
    fn = 'scenes/renders/face_array_terrace_p1_%s%s.png' % (h, tag); Image.fromarray(im).save(fn); line('saved ' + fn)
open('scenes/renders/face_array_terrace_last.txt', 'w').write('\n'.join(out) + '\n')
