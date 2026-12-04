# rig12.py - a rig is data, not a tool. This module turns a rig into body shapes.
# Every character number lives in rigs/<name>.json; the shapes built here are general.
import json, os
import numpy as np
from core11 import *


def _scale(rig):
    """metres per head unit"""
    return float(rig['total_height_m']) / float(rig['head_units'])


@tool('data')
def rig_default():
    """The general humanoid template: 6.5 heads, shoulders 1.6 head units, waist narrow, legs about half the height.
    Used when a build has no rig of its own."""
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'rigs', 'humanoid.json')) as f:
        return json.load(f)


@tool('data')
def rig_load(path):
    """Read a rig file: proportions in head units, total_height_m sets the scale."""
    with open(path) as f:
        return json.load(f)


def rig_landmarks(rig):
    """Every landmark of a rig in metres: head box, neck, shoulder, chest, waist, hip, joints, radii."""
    s = _scale(rig)
    V = lambda v: np.asarray(v, float) * s
    h = rig['head']
    hc = V(h['centre'])
    H = float(h['height']) * s
    L = {'hu': s, 'head_centre': hc, 'head_h': H,
         'head_w': float(h['width']) * s, 'head_d': float(h['depth']) * s,
         'crown': np.array([hc[0], hc[1], hc[2] + H / 2]),
         'chin': np.array([hc[0], hc[1], hc[2] - H / 2])}
    for k in ('neck', 'shoulder', 'chest', 'waist', 'hip'):
        st = rig[k]
        L[k] = V([st.get('x', 0.0), st.get('y', 0.0), st['z']])
        L[k + '_w'] = float(st['width']) * s
        L[k + '_d'] = float(st['depth']) * s
    L['crotch_z'] = float(rig['crotch_z']) * s
    for k in ('shoulder_joint', 'elbow', 'wrist', 'hip_joint', 'knee_joint', 'ankle_joint'):
        L[k] = V(rig[k])
    L['radii'] = {k: float(v) * s for k, v in rig['radii'].items()}
    return L


def rig_face_points(rig):
    """Face landmarks in metres, from the head box and the face fractions: eyes, brow, mouth, nose."""
    L = rig_landmarks(rig)
    f = rig['face']
    hc, H, W, D = L['head_centre'], L['head_h'], L['head_w'], L['head_d']
    chin = L['chin'][2]
    eyes = [np.array([hc[0] + D * 0.34, hc[1] + sy * W * float(f['eye_sep']) / 2,
                      chin + H * float(f['eye_z'])]) for sy in (1, -1)]
    return {'eye': eyes,
            'brow': np.array([hc[0] + D * 0.36, hc[1], chin + H * float(f['brow_z'])]),
            'mouth': np.array([hc[0] + D * 0.38, hc[1], chin + H * float(f['mouth_z'])]),
            'nose': np.array([hc[0] + D * 0.40, hc[1], chin + H * float(f['nose_z'])])}


@tool('shape')
def rig_head(P, rig):
    """Skull from the rig's two outlines: the front view gives half-width per height, the side view
    gives half-depth and its own x centre (chin forward, skull back), and the exponent changes from a
    flat face at the eye line to a round crown. Every station is a fraction of the head box."""
    L = rig_landmarks(rig)
    chin = L['chin']
    hw, hd = L['head_w'] / 2, L['head_d'] / 2
    prof = [(0.00, 0.30, 0.40, 0.10, 2.2), (0.10, 0.56, 0.62, 0.06, 2.3),
            (0.25, 0.78, 0.82, 0.03, 2.5), (0.42, 0.94, 0.96, 0.00, 2.7),
            (0.60, 0.99, 1.00, -0.02, 2.6), (0.75, 0.94, 0.95, -0.04, 2.4),
            (0.88, 0.78, 0.82, -0.05, 2.2), (0.97, 0.48, 0.55, -0.05, 2.1),
            (1.00, 0.22, 0.28, -0.05, 2.0)]
    st = []
    for (t, fw, fd, cx, pw) in prof:
        st.append((chin[2] + t * L['head_h'], chin[0] + cx * hd, chin[1],
                   hd * fd, hw * fw, pw))
    return two_view_loft(P, 'z', st, cap=0.030, smooth=1)


def _interp1(x, xs, ys):
    return np.interp(x, xs, ys)


@tool('shape')
def rig_torso(P, rig):
    """Torso from the rig's two outlines. The front outline gives half-width per height, the side
    outline gives half-depth and its own x centre per height (chest forward, shoulder blade back,
    lumbar in), and the section exponent changes station by station. Both outlines are sampled at
    every station of either, so a depth station need not be a width station."""
    L = rig_landmarks(rig)
    z = lambda k: L[k][2]
    hw = lambda k: L[k + '_w'] / 2
    hd = lambda k: L[k + '_d'] / 2
    pw = rig.get('torso_power', {})
    p = lambda k, d=2.4: float(pw.get(k, d))
    front = [(L['crotch_z'], hw('hip') * 0.92, p('hip', 2.4)),
             (z('hip'), hw('hip'), p('hip', 2.4)),
             (z('waist'), hw('waist'), p('waist', 2.0)),
             (z('chest'), hw('chest'), p('chest', 3.0)),
             (z('shoulder'), hw('shoulder') * 0.94, p('shoulder', 2.8)),
             (0.5 * (z('shoulder') + z('neck')), hw('neck') * 2.45, p('neck', 2.2)),
             (z('neck') + 0.02 * L['hu'], hw('neck') * 0.90, p('neck', 2.2))]
    side = rig.get('side_outline')
    if side:
        side = np.asarray(side, float) * L['hu']
        side[:, 0] = side[:, 0]          # already metres after the multiply
    else:
        side = np.asarray([[a, hd('hip'), 0.0] for a in (L['crotch_z'], z('hip'))] +
                          [[z('waist'), hd('waist'), 0.0], [z('chest'), hd('chest'), 0.0],
                           [z('shoulder'), hd('shoulder') * 0.94, 0.0],
                           [z('neck') + 0.02 * L['hu'], hd('neck') * 0.84, 0.0]], float)
    fz = np.asarray([a for a, _, _ in front], float)
    fw = np.asarray([b for _, b, _ in front], float)
    fp = np.asarray([c for _, _, c in front], float)
    zs = np.unique(np.concatenate([fz, side[:, 0]]))
    st = []
    for zz in zs:
        st.append((zz, float(_interp1(zz, side[:, 0], side[:, 2])),
                   0.0, float(_interp1(zz, side[:, 0], side[:, 1])),
                   float(_interp1(zz, fz, fw)), float(_interp1(zz, fz, fp))))
    return two_view_loft(P, 'z', st, cap=0.030, smooth=1)


@tool('shape')
def rig_arm(P, rig, sy=1):
    """One arm from the rig: a chain from the shoulder joint through the elbow to the wrist."""
    L = rig_landmarks(rig)
    r = L['radii']
    p = lambda k: tuple(np.array(L[k]) * np.array([1.0, sy, 1.0]))
    return jointed_chain(P, [p('shoulder_joint'), p('elbow'), p('wrist')],
                         [r['upper_arm'], r['elbow'], r['forearm'], r['wrist']], k=0.014)


@tool('shape')
def rig_leg(P, rig, sy=1):
    """One leg from the rig: a chain from the hip joint through the knee to the ankle."""
    L = rig_landmarks(rig)
    r = L['radii']
    p = lambda k: tuple(np.array(L[k]) * np.array([1.0, sy, 1.0]))
    return jointed_chain(P, [p('hip_joint'), p('knee_joint'), p('ankle_joint')],
                         [r['thigh'], r['knee'], r['calf'], r['ankle']], k=0.014)


@tool('shape')
def rig_hand(P, rig, sy=1):
    """One hand from the rig: a flat palm under the wrist landmark, four fingers and a thumb,
    every length a fraction of the head unit so the hand scales with the rig."""
    L = rig_landmarks(rig)
    u = L['hu']
    w = L['wrist'] * np.array([1.0, sy, 1.0])
    px, py, pz = w[0], w[1], w[2]
    palm = loft_sections(P, 'z', [
        (pz - 0.02 * u, px, py, 0.062 * u, 0.125 * u),
        (pz - 0.15 * u, px + 0.008 * u, py, 0.072 * u, 0.152 * u),
        (pz - 0.28 * u, px + 0.006 * u, py, 0.064 * u, 0.140 * u)],
        power=3.2, cap=0.018 * u)
    d = palm
    for fy in (-0.072, -0.024, 0.024, 0.072):
        y0 = py + sy * fy * u
        d = np.minimum(d, jointed_chain(P, [
            (px + 0.004 * u, y0, pz - 0.25 * u),
            (px + 0.010 * u, y0, pz - 0.40 * u),
            (px + 0.008 * u, y0, pz - 0.53 * u),
            (px + 0.000 * u, y0, pz - 0.64 * u)],
            [0.029 * u, 0.026 * u, 0.023 * u, 0.018 * u],
            crease=0.004 * u, crease_w=0.010 * u))
    d = np.minimum(d, jointed_chain(P, [
        (px + 0.010 * u, py - sy * 0.120 * u, pz - 0.09 * u),
        (px + 0.070 * u, py - sy * 0.150 * u, pz - 0.16 * u),
        (px + 0.085 * u, py - sy * 0.158 * u, pz - 0.27 * u)],
        [0.034 * u, 0.030 * u, 0.023 * u], crease=0.004 * u, crease_w=0.010 * u))
    return d


@tool('shape')
def rig_foot(P, rig, sy=1):
    """One foot from the rig: a sole at the ankle landmark, pointed along the facing axis."""
    L = rig_landmarks(rig)
    u = L['hu']
    a = L['ankle_joint'] * np.array([1.0, sy, 1.0])
    xh, xt = a[0] - 0.13 * u, a[0] + 0.55 * u        # heel back, toe front
    def sec(x, hy, hz):
        return (x, a[1], hz, hy, hz)                  # sole sits on the floor
    st = [sec(xh, 0.105 * u, 0.055 * u),
          sec(a[0] - 0.01 * u, 0.130 * u, 0.085 * u),
          sec(a[0] + 0.20 * u, 0.125 * u, 0.062 * u),
          sec(xt, 0.092 * u, 0.042 * u)]
    return loft_sections(P, 'x', st, power=2.2, cap=0.0)


@tool('shape')
def rig_head_loft(P, rig, power=2.8):
    """A head from a section table: under-jaw, chin, jaw, mouth, cheekbone, eye, brow, crown, each
    half size a fraction of the head box. power>2 flattens the sides so the face reads as planes."""
    L = rig_landmarks(rig)
    hc, H, W, D = L['head_centre'], L['head_h'], L['head_w'], L['head_d']
    z0 = hc[2] - H / 2.0
    # (height fraction, front fraction of the head's depth, back fraction, half width, exponent)
    # the front is held at one number across the face so the face is a wall, not a bulge
    tab = [(-0.10, 0.20, 0.02, 0.06, 2.0), (0.00, 0.46, 0.06, 0.10, 2.1), (0.08, 0.50, 0.24, 0.22, 2.6),
           (0.18, 0.52, 0.38, 0.34, 3.1), (0.32, 0.53, 0.45, 0.42, 3.3), (0.46, 0.53, 0.50, 0.47, 3.0),
           (0.62, 0.53, 0.50, 0.48, 2.6), (0.78, 0.50, 0.47, 0.45, 2.3), (0.90, 0.42, 0.38, 0.35, 2.1),
           (0.99, 0.24, 0.20, 0.18, 2.0)]
    st = [(z0 + f * H, hc[0] + (fr - bk) * 0.5 * D, hc[1], (fr + bk) * 0.5 * D, wf * W, pw)
          for f, fr, bk, wf, pw in tab]
    return loft_sections(P, 'z', st, power=power, cap=0.016 * H)


@tool('shape')
def rig_mass(P, d, rig, at='chest', offset=(0.0, 0.0, 0.0), radii=(0.04, 0.04, 0.04),
             k=0.02, bound=0.06, sy=1):
    """An anatomy mass placed on a rig landmark: an ellipsoid at that landmark plus an offset, blended
    into the field `d` only inside a sphere of radius `bound`, so it reads as a muscle rather than
    welding into the body. General: a deltoid, a pectoral, a pelvis, a shoulder blade, a kneecap."""
    L = rig_landmarks(rig)
    c = np.array(L[at], float) * np.array([1.0, sy, 1.0]) + np.asarray(offset, float) * L['hu']
    m = ellipsoid(P, V3(*c), V3(*(np.asarray(radii, float) * L['hu'])))
    b = sphere(P, V3(*c), float(bound) * L['hu'])
    return bound_blend(d, m, k * L['hu'], bound=b)
