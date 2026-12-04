"""core17: structure controls on any assembled field. General: figure, creature, plant, machine.
  joint_bend(field, pivot, axis, angle, n, soft, side)   rotate the part beyond a plane about a pivot (an elbow, a hip, a spine bend)
  region_warp(field, regions)                             local scale and shift with a smooth falloff (sphere or half-space):
                                                          head size, eye size and spacing, waist, limb length
Joints are applied child first, then parent (a forearm, then the upper arm). Everything is an inverse point warp: the field is
evaluated at the un-moved point, so it works on SDFs, thin shells and anything else that is a field."""
import numpy as np


def _smooth(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def _rot(axis, deg):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a); t = np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * (K @ K)


def joint_bend(field, pivot, axis, angle, n, soft=0.04, side=None, limit=None):
    """Rotate everything on the +n side of the plane through `pivot` by `angle` degrees about `axis` (through pivot).
    limit = (a, b, radius, soft): only points near the capsule (segment a-b) move, which picks one limb out of a crowd.
    soft = width of the blend across the plane. side = optional (axis index, sign, offset, soft): only the part with
    sign*coord > offset moves (picks one arm or one leg out of a pair)."""
    p = np.asarray(pivot, float); n = np.asarray(n, float); n = n / np.linalg.norm(n)
    Rinv = _rot(axis, -angle)
    def f(P):
        P = np.asarray(P, float)
        w = _smooth(((P - p) @ n) / soft + 0.5)
        if side is not None:
            k, sg, off, ss = side
            w = w * _smooth((sg * P[:, k] - off) / ss + 0.5)
        if limit is not None:
            a, b, rad, ls = (np.asarray(limit[0], float), np.asarray(limit[1], float), limit[2], limit[3])
            ab = b - a; t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
            dist = np.linalg.norm(P - (a + t[:, None] * ab), axis=1)
            w = w * (1 - _smooth((dist - rad) / ls + 0.5))
        Q = (P - p) @ Rinv.T + p
        return field(P + (Q - P) * w[:, None])
    return f


def region_warp(field, regions):
    """regions: list of dicts. kind 'sphere' (center, radius) or 'half' (n, offset, soft); scale = 1 or (sx, sy, sz) about
    `about` (default the centre or the plane point); shift = (dx, dy, dz). Weight falls smoothly to 0 outside."""
    regs = []
    for r in regions:
        r = dict(r); r['scale'] = np.broadcast_to(np.asarray(r.get('scale', 1.0), float), (3,)).copy()
        r['shift'] = np.asarray(r.get('shift', (0, 0, 0)), float); regs.append(r)
    def f(P):
        Q = np.array(P, float)
        for r in regs:
            if r['kind'] == 'sphere':
                c = np.asarray(r['center'], float); d = np.linalg.norm(Q - c, axis=1) / r['radius']
                w = (1 - np.clip(d, 0, 1) ** 2) ** 2; about = c
            else:
                n = np.asarray(r['n'], float); n = n / np.linalg.norm(n)
                w = _smooth(((Q @ n) - r['offset']) / r['soft'] + 0.5)
                about = np.asarray(r.get('about', n * r['offset']), float)
            s = 1 + w[:, None] * (r['scale'][None] - 1)
            Q = about + (Q - about) / s - w[:, None] * r['shift'][None]
        return field(Q)
    return f


# ---- the same controls as forward point transforms: pose a finished mesh instead of the field (no distortion, seconds) ----
def _capsule_gate(P, limit):
    a, b, rad, ls = np.asarray(limit[0], float), np.asarray(limit[1], float), limit[2], limit[3]
    ab = b - a; t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
    return 1 - _smooth((np.linalg.norm(P - (a + t[:, None] * ab), axis=1) - rad) / ls + 0.5)


def pose_points(V, spec, name=None):
    """Forward pose of points. spec = {'joints': [...child first...], 'warps': [...], 'shear': {...pose_warp knots...}}.
    Joint weights are measured on the rest positions, then the rotations are applied child first, parent last (forward
    kinematics), so a forearm follows its upper arm. Order: regional scale/shift (proportions), joints, then the height-curve shear (gesture)."""
    V = np.array(V, float)
    for r in spec.get('warps', []):
        s_ = np.broadcast_to(np.asarray(r.get('scale', 1.0), float), (3,)); sh = np.asarray(r.get('shift', (0, 0, 0)), float)
        if r['kind'] == 'sphere':
            c = np.asarray(r['center'], float); d = np.linalg.norm(V - c, axis=1) / r['radius']; w = (1 - np.clip(d, 0, 1) ** 2) ** 2; about = c
        else:
            n = np.asarray(r['n'], float); n = n / np.linalg.norm(n); w = _smooth(((V @ n) - r['offset']) / r['soft'] + 0.5)
            about = np.asarray(r.get('about', n * r['offset']), float)
        s = 1 + w[:, None] * (s_[None] - 1)
        V = about + (V - about) * s + w[:, None] * sh[None]
    W = []; rest = V.copy()
    for j in spec.get('joints', []):
        if j.get('only') and name not in j['only']: W.append(None); continue
        w = _smooth(((rest - np.asarray(j['pivot'])) @ (np.asarray(j['n']) / np.linalg.norm(j['n']))) / j.get('soft', 0.04) + 0.5)
        if j.get('limit'):
            lim = list(j['limit']); lim[2] = j.get('radius_by', {}).get(name, lim[2])     # an inner layer needs a thinner capsule than the cloth over it
            w = w * _capsule_gate(rest, lim)
        W.append(w)
    for j, w in zip(spec.get('joints', []), W):
        if w is None: continue
        p = np.asarray(j['pivot'], float); R = _rot(j['axis'], j['angle'])
        V = V + ((V - p) @ R.T + p - V) * w[:, None]
    k = spec.get('shear')
    if k:
        z = np.asarray(k['z'], float)
        cv = lambda key: (lambda h: np.interp(h, z, np.asarray(k.get(key, np.zeros(len(z))), float)))
        dx, dy, tw, rl = cv('dx'), cv('dy'), cv('twist'), cv('roll')
        h = V[:, 2].copy()
        a = np.radians(tw(h)); c, s_ = np.cos(a), np.sin(a)
        x, y = V[:, 0] * c - V[:, 1] * s_, V[:, 0] * s_ + V[:, 1] * c
        V[:, 0], V[:, 1] = x + dx(h), y + dy(h)
        cz = k.get('roll_center', 1.45); b = np.radians(rl(h)); c, s_ = np.cos(b), np.sin(b)
        y, zz = V[:, 1], V[:, 2] - cz
        V[:, 1], V[:, 2] = y * c - zz * s_, y * s_ + zz * c + cz
    return V


def pose_normals(V, N, spec, eps=0.01, name=None):
    """Normals of a posed point set: pose the points and the points offset along the normal, take the difference."""
    a = pose_points(V, spec, name); b = pose_points(V + N * eps, spec, name); d = b - a
    return d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
