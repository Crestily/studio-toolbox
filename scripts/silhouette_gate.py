# Silhouette gate: judge the built figure against the rig's own proportions before anything is sent.
# usage: python3 silhouette_gate.py
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'subjects'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scenes'))
from core import camera_rays
import naruto3 as MOD
from human_rig import rig_landmarks

W, H = 300, 460
RIG = MOD.RIG
L = rig_landmarks(RIG)
H_TOT = float(RIG['total_height_m'])


def silhouette(view, scene=None):
    cam = MOD.VIEWS[view]
    o, D = camera_rays(W, H, cam['pos'], cam['target'], cam['fov'])
    t = (scene or MOD.scene).march(o, D)
    m = np.isfinite(t).reshape(H, W)
    P3 = (o[None] + D * np.where(np.isfinite(t), t, 0.0)[:, None]).reshape(H, W, 3)
    dist = float(np.linalg.norm(np.asarray(cam['pos'], float) - np.asarray(cam['target'], float)))
    mpp = 2.0 * dist * np.tan(np.radians(cam['fov']) / 2) / H
    return m, mpp, float(cam['target'][2]), P3


def measured(view, scene=None):
    m, mpp, zc, P3 = silhouette(view, scene)
    prof = {}
    for row in range(H):
        xs = np.nonzero(m[row])[0]
        if xs.size:
            a = P3[row, xs[0]]
            b = P3[row, xs[-1]]
            prof[round(0.5 * (a[2] + b[2]), 4)] = 0.5 * float(np.linalg.norm(b - a))
    return prof, mpp


def _interp(x, xs, ys):
    return float(np.interp(x, xs, ys))


HEAD_F = [(0.00, 0.30), (0.08, 0.52), (0.19, 0.74), (0.34, 0.92), (0.52, 1.00),
          (0.68, 0.97), (0.82, 0.82), (0.93, 0.55), (1.00, 0.24)]
HEAD_S = [(0.00, 0.40), (0.08, 0.60), (0.19, 0.80), (0.34, 0.94), (0.52, 1.00),
          (0.68, 0.97), (0.82, 0.86), (0.93, 0.60), (1.00, 0.28)]


def expected_front(z):
    parts = []
    if L['chin'][2] <= z <= L['crown'][2]:
        t = (z - L['chin'][2]) / L['head_h']
        parts.append(L['head_w'] / 2 * _interp(t, [a for a, _ in HEAD_F], [b for _, b in HEAD_F]))
    if L['crotch_z'] <= z <= L['neck'][2] + 0.05:
        fz = [L['crotch_z'], L['hip'][2], L['waist'][2], L['chest'][2], L['shoulder'][2], L['neck'][2]]
        fw = [L['hip_w'] * 0.92 / 2, L['hip_w'] / 2, L['waist_w'] / 2, L['chest_w'] / 2,
              L['shoulder_w'] * 0.94 / 2, L['neck_w'] * 0.90 / 2]
        parts.append(_interp(z, fz, fw) + 0.011)
    if L['wrist'][2] <= z <= L['shoulder_joint'][2] + 0.05:
        az = [L['wrist'][2], L['elbow'][2], L['shoulder_joint'][2]]
        ay = [abs(L['wrist'][1]), abs(L['elbow'][1]), abs(L['shoulder_joint'][1])]
        ar = [L['radii']['wrist'] + 0.008, L['radii']['elbow'] + 0.010, L['radii']['upper_arm'] + 0.008]
        parts.append(_interp(z, az, ay) + _interp(z, az, ar))
    if z <= L['ankle_joint'][2] + 0.01:
        parts.append(abs(L['ankle_joint'][1]) + 0.16 * L['hu'])
    if L['wrist'][2] - 0.185 <= z <= L['wrist'][2] + 0.01:
        parts.append(abs(L['wrist'][1]) + 0.165 * L['hu'])
    if L['ankle_joint'][2] <= z <= L['hip_joint'][2] + 0.02:
        lz = [L['ankle_joint'][2], L['knee_joint'][2], L['hip_joint'][2]]
        ly = [abs(L['ankle_joint'][1]), abs(L['knee_joint'][1]), abs(L['hip_joint'][1])]
        lr = [L['radii']['ankle'] + 0.016, L['radii']['knee'] + 0.018, L['radii']['thigh'] + 0.020]
        parts.append(_interp(z, lz, ly) + _interp(z, lz, lr))
    return max(parts) if parts else 0.0


def expected_side(z):
    parts = []
    if L['chin'][2] <= z <= L['crown'][2]:
        t = (z - L['chin'][2]) / L['head_h']
        parts.append(L['head_d'] / 2 * _interp(t, [a for a, _ in HEAD_S], [b for _, b in HEAD_S]))
    if L['crotch_z'] <= z <= L['neck'][2] + 0.05:
        so = np.asarray(RIG['side_outline'], float) * L['hu']
        parts.append(_interp(z, so[:, 0], so[:, 1]) + abs(_interp(z, so[:, 0], so[:, 2])) + 0.011)
    if L['wrist'][2] <= z <= L['shoulder_joint'][2] + 0.05:
        az = [L['wrist'][2], L['elbow'][2], L['shoulder_joint'][2]]
        ar = [L['radii']['wrist'] + 0.008, L['radii']['elbow'] + 0.010, L['radii']['upper_arm'] + 0.008]
        parts.append(_interp(z, az, ar) + 0.02)
    if L['ankle_joint'][2] <= z <= L['hip_joint'][2] + 0.02:
        lz = [L['ankle_joint'][2], L['knee_joint'][2], L['hip_joint'][2]]
        lr = [L['radii']['ankle'] + 0.016, L['radii']['knee'] + 0.018, L['radii']['thigh'] + 0.020]
        parts.append(_interp(z, lz, lr))
    if z <= 0.06:
        parts.append(0.58 * L['hu'])
    return max(parts) if parts else 0.0


def worst_dev(prof, fn):
    rows = []
    for f in np.arange(0.04, 0.97, 0.02):
        z = f * H_TOT
        if z > L['chin'][2]:
            continue                      # above the chin the rig models no hair and no headband
        k = min(prof.keys(), key=lambda a: abs(a - z))
        rows.append((f, z, prof[k], fn(z), prof[k] - fn(z)))
    return rows, max(rows, key=lambda r: abs(r[4]))


def straight_side(prof):
    zs = np.arange(L['hip'][2], L['shoulder'][2], 0.01)
    pts = np.asarray([prof[min(prof.keys(), key=lambda a: abs(a - z))] for z in zs])
    line = np.linspace(pts[0], pts[-1], len(pts))
    return float(np.max(np.abs(pts - line)))


def waist_taper(prof):
    def w(z):
        return prof[min(prof.keys(), key=lambda a: abs(a - z))]
    return w(L['waist'][2]) / max(min(w(L['chest'][2]), w(L['hip'][2])), 1e-6)


def width_at(field, z, x=0.02):
    ys = np.arange(0.0, 0.45, 0.0015)
    P = np.stack([np.full_like(ys, x), ys, np.full_like(ys, z)], axis=1)
    v = field(P)
    idx = np.where((v[:-1] <= 0) & (v[1:] > 0))[0]
    return float(ys[idx[-1]]) if len(idx) else 0.0


def step_at(field, z0, half=0.035, dz=0.002):
    zs = np.arange(z0 - half, z0 + half, dz)
    ws = [width_at(field, z) for z in zs]
    return max(abs(ws[i + 1] - ws[i]) for i in range(len(ws) - 1))


def cuff_ridge():
    zs = np.arange(L['wrist'][2] - 0.06, L['wrist'][2] + 0.002, 0.002)
    ws = [width_at(MOD.jacket, z) for z in zs]
    return max(ws) - ws[0]


def steps(prof):
    hem = width_at(MOD.jacket, L['hip'][2] + 0.006) - width_at(MOD.pants, L['hip'][2] - 0.006)
    cuff = width_at(MOD.jacket, L['wrist'][2] + 0.012) - width_at(MOD.jacket, L['wrist'][2] - 0.030)
    return hem, cuff


from core11 import Obj, Scene, shell_offset


def torso_shell(P):
    t = MOD.torso(P)
    reg = np.maximum(P[:, 2] - (L['neck'][2] + 0.030), L['hip'][2] - P[:, 2])
    return shell_offset(t, P, 0.011, region=reg, rim=0.004, rim_h=0.003)


TORSO = Scene([Obj('torso', torso_shell, MOD.CLAY)], MOD.lights,
              bbox=((-0.4, -0.4, 0.5), (0.4, 0.4, 1.6)), floor_pool=0.0, floor_gloss=0.0)
tf, mpp = measured('fullfront', TORSO)
ts, _ = measured('fullside', TORSO)
pf, mpp = measured('fullfront')
ps, _ = measured('fullside')
rows_f, wf = worst_dev(pf, expected_front)
rows_s, ws = worst_dev(ps, expected_side)
st = straight_side(ts)
tap = waist_taper(tf)
hem, cuff = steps(pf)

print('figure %.3f m, scale %.4f m/px, rows front %d side %d' % (H_TOT, mpp, len(pf), len(ps)))
print('front worst %+6.1f mm at %.0f%% height (measured %.1f, rig %.1f)'
      % (wf[4] * 1000, wf[0] * 100, wf[2] * 1000, wf[3] * 1000))
print('side  worst %+6.1f mm at %.0f%% height (measured %.1f, rig %.1f)'
      % (ws[4] * 1000, ws[0] * 100, ws[2] * 1000, ws[3] * 1000))
print('torso-only: side hip-to-shoulder residual %.1f mm' % (st * 1000))
print('torso-only: waist / min(chest, hip) = %.3f' % tap)
print('hem step %.1f mm, cuff step %.1f mm' % (hem * 1000, cuff * 1000))
flags = []
if st * 1000 < 8.0:
    flags.append('SIDE IS A STRAIGHT LINE between hip and shoulder (residual %.1f mm)' % (st * 1000))
if tap > 0.97:
    flags.append('NO WAIST TAPER (ratio %.3f)' % tap)
if hem * 1000 < 2.0:
    flags.append('NO HEM STEP (%.1f mm)' % (hem * 1000))
if cuff * 1000 < 1.5:
    flags.append('NO CUFF STEP (%.1f mm)' % (cuff * 1000))
if abs(wf[4]) * 1000 > 25.0 or abs(ws[4]) * 1000 > 25.0:
    flags.append('PROFILE OFF THE RIG by more than 25 mm')
print('VERDICT:', 'PASS' if not flags else 'FAIL')
for f in flags:
    print('  -', f)
