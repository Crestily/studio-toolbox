# core5: sculpting tools on top of core3. General: nothing here knows about cars.
from core3 import *

@tool('shape')
def section_loft(P, lo, hi, top, bottom, w_belly, w_shoulder, shoulder_z, w_roof, cap_h=0.16, r=0.09, rx=0.12, safety=0.78):
    """Station loft with tumblehome. Each argument after hi is a curve of x. Section: rounded bottom edge, belly width -> shoulder width
    at shoulder_z, then the upper section narrows to w_roof and closes in a dome of height cap_h (greenhouse). Rounded caps at lo/hi."""
    x, y, z = P[:, 0], np.abs(P[:, 1]), P[:, 2]
    zt = top(x); zb = bottom(x); zs = np.minimum(shoulder_z(x), zt - 0.14); wb = w_belly(x); ws = w_shoulder(x); wr = w_roof(x)
    lowt = smoothstep(zb, np.maximum(zs, zb + 0.05), z)                      # 0 at bottom edge -> 1 at shoulder
    w = wb + (ws - wb) * lowt ** 0.8
    up = clamp((z - zs) / np.maximum(zt - cap_h - zs, 0.05))
    w = np.where(z > zs, ws + (wr - ws) * (1 - (1 - up) ** 2), w)
    hc = np.minimum(cap_h, np.maximum(zt - zs, 0.02)); u = clamp((z - (zt - hc)) / hc)
    w = w * np.sqrt(np.maximum(1 - u * u, 0.0)) if True else w
    qy = y - (w - r); qz = np.maximum((zb + r) - z, z - zt)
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
