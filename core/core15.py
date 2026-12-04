"""core15: controls for organic tubes and joints. General: a limb, finger, stem, tail, branch, tentacle.
  limb_sections(path, r_root, r_end, bulges, ratio)   section table with a taper, bulges (+) and creases (-) by length, elliptical sections
  blend_chain(fields, ks)                              join fields one after another with a different fillet radius per join
Landmarks are bulges: a knuckle, a muscle belly, a malleolus is (t, amount as a fraction of the radius, width as a fraction of length)."""
import numpy as np


def limb_sections(path, r_root, r_end, bulges=(), ratio=1.0, power=2.2, n=24, round_end=0.0):
    """Stations (i, x, y, z, hu, hv, 0, power) for swept_loft along a path of 3D points that runs steadily up or down in z.
    Radius r(t) = lerp(r_root, r_end, t) * (1 + sum amount * exp(-((t - t0) / width)^2)). hv = hu * ratio (flat limb sections).
    round_end > 0 closes the last fraction of the length like a hemisphere (a finger tip, a stem tip)."""
    P = np.asarray(path, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1); s = np.r_[0, np.cumsum(seg)] / seg.sum()
    t = np.linspace(0, 1, n)
    C = np.stack([np.interp(t, s, P[:, k]) for k in range(3)], 1)
    r = r_root + (r_end - r_root) * t
    for t0, a, w in bulges:
        r = r * (1 + a * np.exp(-((t - t0) / max(w, 1e-6)) ** 2))
    if round_end > 0:
        q = np.clip((t - (1 - round_end)) / round_end, 0, 1); r = r * np.sqrt(np.clip(1 - q * q * 0.98, 0.02, 1))
    return [(i, float(C[i, 0]), float(C[i, 1]), float(C[i, 2]), float(r[i]), float(r[i] * ratio), 0, power) for i in range(n)]


def blend_chain(fields, ks):
    """fields[0] joined to fields[1] with ks[0], that to fields[2] with ks[1], and so on. A hip wants a wide k, a wrist a tight one."""
    from core11 import blend
    def f(P):
        d = fields[0](P)
        for g, k in zip(fields[1:], ks):
            d = blend(d, g(P), k)
        return d
    return f


def facet_cut(field, center, dirs, depths, k=0.006, reach=0.25):
    """Planar form pass: shave a field with flat planes so the surface reads as a few planes with soft edges between them.
    Each plane faces direction dirs[i] (unit vector from `center`) and sits depths[i] metres inside the surface along that
    direction (found by a ray march on the field). The result is a smooth max of the field with each plane, so a plane only
    removes material where the surface sticks out past it. k = edge softness. General: any field, any number of planes."""
    c = np.asarray(center, float); planes = []
    t = np.linspace(0, reach, 400)
    for d, dep in zip(dirs, depths):
        d = np.asarray(d, float); d = d / np.linalg.norm(d)
        v = field(c[None, :] + t[:, None] * d[None, :])
        idx = np.nonzero(v > 0)[0]
        r = t[idx[0]] if len(idx) else reach
        planes.append((d, float(d @ c + r - dep)))
    def f(P):
        out = field(P)
        for d, off in planes:
            g = P @ d - off
            h = np.clip(0.5 + 0.5 * (g - out) / k, 0, 1)
            out = out * (1 - h) + g * h + k * h * (1 - h)   # polynomial smooth max
        return out
    return f


def pose_warp(field, knots):
    """Gesture: one smooth deformation of a whole assembled figure. `knots` maps a height z to an offset set:
    {'z': [..], 'dx': [..], 'dy': [..], 'twist': [deg..], 'roll': [deg..]} (any key optional, linear-interpolated, smoothed).
    Points are shifted sideways, turned about the vertical axis (twist) and tilted about the front axis (roll) by amounts that
    depend on height only, so a spine curve, a pelvis/ribcage counter-tilt, a weight shift or a head tilt are all a few numbers.
    Keep z=0 values at 0 to keep the feet planted. Applied by evaluating the field at the inverse-warped point."""
    z = np.asarray(knots['z'], float)
    def curve(key):
        v = np.asarray(knots.get(key, np.zeros(len(z))), float)
        return lambda h: np.interp(h, z, v)
    dx, dy, tw, rl = curve('dx'), curve('dy'), curve('twist'), curve('roll')
    cz = knots.get('roll_center', 1.45)
    def f(P):
        Q = np.array(P, float)
        h = Q[:, 2]
        Q[:, 0] -= dx(h); Q[:, 1] -= dy(h)
        a = np.radians(-tw(h)); c, s = np.cos(a), np.sin(a)
        x, y = Q[:, 0] * c - Q[:, 1] * s, Q[:, 0] * s + Q[:, 1] * c
        Q[:, 0], Q[:, 1] = x, y
        b = np.radians(-rl(h)); c, s = np.cos(b), np.sin(b)
        y, zz = Q[:, 1], Q[:, 2] - cz
        Q[:, 1], Q[:, 2] = y * c - zz * s, y * s + zz * c + cz
        return field(Q)
    return f
