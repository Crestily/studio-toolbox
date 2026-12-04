"""core26: surface relief and small forms. General, parameters only, no object names.

  ridge_disp(d, P, axis, scale, amp, sharp, stretch, seed)
        displacement whose ridges run along an axis: furrows down a vertical form, flutes on a column,
        grain along a plank. The noise is squashed along the axis so its contours become long ridges, and
        the fold 1-|2n-1| gives sharp valleys between rounded ridges.
  flare(P, base, height, radius, ribs, rib_amp, rib_sharp, taper, seed)
        a widening at the foot of a vertical form, with radial ribs: a flared base, a buttressed trunk, a
        column foot. Fades to nothing at `height` and runs slightly below `base`.
  leaf_blade(P, length, width, curl, cup, stalk, stalk_r, thick, twist)
        a thin blade on a stalk: widens then tapers, bends along its length (`curl`), cups across its width
        (`cup`). Local +z is the stalk direction, +y across the blade, +x through it.
  midrib(P, length, rise, thick)
        a raised line down the middle of a blade, so its two halves read as two halves.
"""
import numpy as np
from core import vnorm, fbm


def _perp(a):
    a = vnorm(np.asarray(a, float))
    o = np.array([0.0, 0.0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    return vnorm(np.cross(a, o))


def ridge_disp(d, P, axis=(0.0, 0.0, 1.0), scale=0.20, amp=0.02, sharp=1.5, stretch=5.0, seed=0.0, octaves=3):
    """Push a surface in and out with ridges that run along `axis`. `scale` is the ridge spacing across the
    axis, `stretch` how much longer a ridge is than its spacing, `amp` how deep it goes, `sharp` how narrow
    the valleys are. Two scales of this stacked is what bark and rock look like."""
    a = vnorm(np.asarray(axis, float))
    u = _perp(a); w = np.cross(a, u)
    P = np.asarray(P, float)
    pu = P @ u; pw = P @ w; pa = P @ a
    q = np.stack([pu / scale + seed, pw / scale + seed * 0.7, pa / (scale * stretch)], 1)
    n = fbm(q, o=int(octaves))
    r = 1.0 - np.abs(2.0 * n - 1.0)
    return d - float(amp) * (r ** float(sharp) - 0.45)


def flare(P, base=(0.0, 0.0, 0.0), height=0.7, radius=0.55, ribs=7, rib_amp=0.10, rib_sharp=2.0,
          taper=2.2, seed=0.0, below=0.06):
    """A widening at the foot of a vertical form with radial ribs, fading out at `height`: the flared,
    buttressed base every heavy vertical thing has. Union it with the form it belongs to."""
    P = np.asarray(P, float)
    rel = P - np.asarray(base, float)
    z = np.clip(rel[:, 2] / max(float(height), 1e-9), 0.0, 1.0)
    ang = np.arctan2(rel[:, 1], rel[:, 0])
    rib = (0.5 + 0.5 * np.cos(ang * float(ribs) + float(seed) * 6.283)) ** float(rib_sharp)
    r = float(radius) * (1.0 - z) ** float(taper) * (1.0 + float(rib_amp) * rib)
    rad = np.sqrt(rel[:, 0] ** 2 + rel[:, 1] ** 2)
    return np.maximum(np.maximum(rad - r, rel[:, 2] - float(height)), -rel[:, 2] - float(below))


def midrib(P, length=0.09, rise=0.004, thick=0.0016):
    """A raised line down the middle of a blade, from the stalk end to `length`."""
    P = np.asarray(P, float)
    x = P[:, 0]; y = P[:, 1]; z = P[:, 2]
    s = np.clip(z / max(float(length), 1e-9), 0.0, 1.0)
    h = float(rise) * (1.0 - s) ** 0.6
    d = np.maximum(np.abs(y) - float(thick), np.abs(x - h) - float(thick) * 0.9)
    return np.maximum(np.maximum(d, -z), z - float(length))


def leaf_blade(P, length=0.095, width=0.042, curl=0.35, cup=0.45, stalk=0.020, stalk_r=0.0032,
               thick=0.0022, twist=0.0, tip_round=0.55, lobes=0, lobe_depth=0.0):
    """A leaf as one field: a blade that starts at a stalk, widens, then tapers to a tip, bending along its
    length (`curl`), cupping across its width (`cup`), optionally twisting (`twist`). Local +z runs from the
    stalk end to the tip, +y across the blade, +x through its thickness. The stalk is part of the same
    field, so one call gives a leaf that can be repeated thousands of times."""
    P = np.asarray(P, float)
    x = P[:, 0]; y = P[:, 1]; z = P[:, 2] - float(stalk)
    s = np.clip(z / max(float(length), 1e-9), 0.0, 1.0)
    w = float(width) * (np.sin(np.pi * np.clip(s, 0.0, 1.0) ** 0.62) ** 0.85)
    if lobes:
        w = w * (1.0 - float(lobe_depth) * (0.5 - 0.5 * np.cos(2.0 * np.pi * float(lobes) * s)))
    w = w * (1.0 - float(tip_round) * 0.25 * np.clip((s - 0.85) / 0.15, 0.0, 1.0))
    bx = float(curl) * float(length) * (s ** 2) + float(cup) * float(width) * (y / max(float(width), 1e-9)) ** 2
    t = float(thick) * (1.0 - 0.45 * s)
    blade = np.maximum(np.abs(x - bx) - t, np.abs(y) - w)
    blade = np.maximum(blade, np.maximum(-z, z - float(length)))
    st = np.maximum(np.sqrt(x ** 2 + y ** 2) - float(stalk_r), np.maximum(-P[:, 2], P[:, 2] - float(stalk)))
    d = np.minimum(blade, st)
    if twist:
        ang = float(twist) * s
        c, sn = np.cos(ang), np.sin(ang)
        d = np.minimum(d, np.maximum(np.abs(x * c - y * sn) - t, np.abs(y * c + x * sn) - w))
    return d


def envelope(P, centre, radii, power=2.0, wobble=0.0, seed=0.0, feather=0.0):
    """A smooth closed boundary for a cloud of points: inside is 1, outside is 0.
    A superellipsoid about `centre` with semi-axes `radii`; `power` 2 is an ellipsoid and higher powers
    square the corners off toward a rounded box. `wobble` pushes the boundary in and out along the radius
    by that fraction, so an outline is never a machined surface, and `feather` returns a soft edge in
    0..1 instead of a hard test. Numbers only: this knows nothing about what the points are."""
    c = np.asarray(centre, float); r = np.asarray(radii, float)
    d = (np.asarray(P, float) - c) / np.maximum(r, 1e-9)
    q = (np.abs(d) ** float(power)).sum(1) ** (1.0 / float(power))
    if wobble:
        u = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        n = (np.sin(7.1 * u[:, 0] + 3.3 * u[:, 1] + float(seed)) * np.sin(5.7 * u[:, 1] - 2.1 * u[:, 2] + 1.7 * float(seed))
             * np.sin(6.3 * u[:, 2] + 4.4 * u[:, 0] - 0.9 * float(seed)))
        q = q * (1.0 + float(wobble) * n)
    if feather:
        return np.clip((1.0 + float(feather) - q) / float(feather), 0.0, 1.0)
    return (q <= 1.0).astype(float)
