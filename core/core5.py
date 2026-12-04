# core5: sculpting tools on top of core3. General: nothing here knows about cars.
from core3 import *

@tool('shape')
def section_loft(P, lo, hi, top, bottom, w_belly, w_shoulder, shoulder_z, w_roof, cap_h=0.16, r=0.2, rx=0.14, safety=0.6, z_wide=0.80, drop=0.06, crown=0.07, lean=2.0, roof_r=None):
    """Station loft with tumblehome. Each argument after hi is a curve of x. Section: rounded bottom edge, belly width -> shoulder width
    at shoulder_z, then the upper section narrows to w_roof and closes in a dome of height cap_h (greenhouse). Rounded caps at lo/hi."""
    x, y, z = P[:, 0], np.abs(P[:, 1]), P[:, 2]
    zt = top(x); zb = bottom(x); zs = np.minimum(shoulder_z(x), zt - 0.14); wb = w_belly(x); ws = w_shoulder(x); wr = w_roof(x)
    zw = np.minimum(z_wide, zs - 0.02); lowt = smoothstep(zb, np.maximum(zw, zb + 0.05), z)   # 0 at bottom edge -> 1 at widest point
    w = wb + (ws - wb) * lowt ** 1.0 - drop * smoothstep(zw, zs, z)
    ws = ws - drop
    wr = ws - (ws - wr) * smoothstep(0.05, 0.35, zt - shoulder_z(x))   # crown only where a greenhouse exists
    rad_top = cap_h if roof_r is None else roof_r
    up = clamp((z - zs) / np.maximum(zt - rad_top - zs, 0.05))
    w = np.where(z > zs, ws + (wr - ws) * (1 - (1 - up) ** lean), w)
    zt = zt - crown * clamp(y / np.maximum(w, 0.1)) ** 2      # lateral crown: centre higher than the edges
    zc = (zb + zt) / 2; rad = np.where(z > zc, rad_top, r)                 # rounded box: big radius on top, smaller below
    qy = y - (w - rad); qz = np.maximum((zb + rad) - z, z - (zt - rad))
    mid = (hi + lo) / 2; hl = (hi - lo) / 2; qx = np.abs(x - mid) - (hl - rad)
    m = np.maximum(np.maximum(qx, qy), qz)
    d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2) + np.minimum(m, 0) - rad
    return d * safety

@tool('op')
def fender_flare(d, P, c, r_in, r_out, amount, y_from=0.7):
    """Grow the surface outward in |y| around a wheel centre c=(x,z): a haunch bulge that fades between r_in and r_out."""
    rho = np.hypot(P[:, 0] - c[0], P[:, 2] - c[1]); f = 1 - smoothstep(r_in, r_out, rho)
    return d - amount * f * smoothstep(y_from, y_from + 0.15, np.abs(P[:, 1]))

@tool('op')
def groove(d, dist_to_line, width, depth):
    """Cut a narrow groove where dist_to_line (signed distance to any curve/plane) is near zero: panel gaps, shut lines."""
    return d - depth * np.exp(-(dist_to_line / width) ** 2)

@tool('op')
def dish(d, P, c, radii, amount, gate=None):
    """A smooth concave (amount>0) or convex (amount<0) lens centred at c with ellipsoidal falloff.
    gate is an optional mask so the lens only acts on one region (e.g. one side of a body)."""
    q = (P - np.array(c, float)) / np.array(radii, float)
    g = amount * np.exp(-(q * q).sum(1))
    return d + (g * gate if gate is not None else g)

@tool('op')
def rake(d, P, x_end, z_ref, slope, side=1):
    """Cut an end face on a slanted plane: the face leans back by `slope` per unit of height.
    side=1 cuts the front (+x), side=-1 the rear (-x). A real car's bumper leads and its hood trails."""
    lim = x_end - side * slope * (P[:, 2] - z_ref)
    return np.maximum(d, side * (P[:, 0] - lim))
