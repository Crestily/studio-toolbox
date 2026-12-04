"""TIMBER chair exam, pass 1. Only general toolbox calls: box (rounded), warp_taper, rotate/translate, union, subtract,
smooth_subtract, round_cut, mesh_extract. No chair-specific tool. z up, the chair faces -y, x is width, units metres.
Every number the chair is built from is in P below."""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import core as K, core11 as K11, core14 as K14
from core12 import mesh_extract

P = dict(
    seat_h=0.450, seat_w=0.46, seat_d=0.44, seat_t=0.032, r_top=0.006, r_under=0.003, dish=0.008, dish_half=0.20,
    leg_top=0.032, leg_foot=0.024, leg_in_x=0.200, leg_in_y=0.190, r_leg=0.002,
    str_z=0.16, str_sec=0.020, r_str=0.002,
    rake=12.0, back_top=0.85, post_w=0.032, post_t=0.032, post_base_z=0.446, r_back=0.002,
    rail_top=0.052, rail_t=0.020, rail_low_z=0.50, rail_low_h=0.040, n_slat=7, slat_w=0.020, slat_t=0.012,
)
A = lambda *v: np.array(v, float)

def rbox(c, h, r):
    return lambda Q: K.box(Q, A(*c), A(*h), r)

def leg(cx, cy, to_seat_top=False):
    z1 = P['seat_h'] - P['seat_t']            # seat underside
    zt = P['seat_h'] if to_seat_top else z1 + 0.012   # rear legs run to the seat top and the raked post starts there: one member                           # runs 12 mm into the seat so the joint is a true overlap
    s1, s0 = 1.0, P['leg_foot'] / P['leg_top']
    hw = P['leg_top'] / 2
    zc = zt / 2
    base = lambda Q: K.box(Q, A(cx, cy, zc), A(hw, hw, zc), P['r_leg'])
    def f(Q):
        W = K11.warp_taper(Q, 'z', 0.0, z1, s0, s1, center=(cx, cy))
        return base(W) * K11.warp_taper_scale(Q, 'z', 0.0, z1, s0, s1)
    return f

def seat():
    t, h = P['seat_t'], P['seat_h']
    zc = h - t / 2
    hx, hy = P['seat_w'] / 2, P['seat_d'] / 2
    top = lambda Q: K.box(Q, A(0, 0, h - 0.040), A(hx, hy, 0.040), P['r_top'])       # 6 mm round on the top edge, tall so its bottom is out of play
    under = lambda Q: K.box(Q, A(0, 0, zc + 0.010), A(hx, hy, t / 2 + 0.010), P['r_under'])  # 3 mm round underneath, top 10 mm above seat plane
    slab = lambda Q: K.intersect(top(Q), under(Q))
    R = (P['dish_half'] ** 2 + P['dish'] ** 2) / (2 * P['dish'])                       # spherical dish of 8 mm depth
    dishf = lambda Q: K.sphere(Q, A(0, 0, h + R - P['dish']), R)
    return lambda Q: K.smooth_subtract(slab(Q), dishf(Q), 0.004)

def stretcher(a, b):
    a, b = A(*a), A(*b); c = (a + b) / 2; h = np.abs(b - a) / 2 + P['str_sec'] / 2
    h = np.maximum(h, P['str_sec'] / 2)
    return rbox(c, h, P['r_str'])

def back():
    # built upright in its own frame (origin at the post base on the chair's centre line), then raked about the x axis
    sx = P['leg_in_x']; L0 = 0.0
    zt = (P['back_top'] - P['post_base_z']) / np.cos(np.radians(P['rake'])) + 0.05   # a little long, cut flat at back_top afterwards
    parts = []
    for sgn in (-1, 1):
        parts.append(rbox((sgn * sx, 0, zt / 2), (P['post_w'] / 2, P['post_t'] / 2, zt / 2), P['r_back']))
    # top rail
    ztop = zt - 0.05 - 0.010
    parts.append(rbox((0, 0, ztop - P['rail_top'] / 2), (sx, P['rail_t'] / 2, P['rail_top'] / 2), P['r_back']))
    # low rail
    zl = P['rail_low_z'] - P['post_base_z']
    parts.append(rbox((0, 0, zl + P['rail_low_h'] / 2), (sx, P['rail_t'] / 2, P['rail_low_h'] / 2), P['r_back']))
    # slats between the rails
    zlo, zhi = zl + P['rail_low_h'] - 0.004, ztop - P['rail_top'] + 0.004
    inner = sx - P['post_w'] / 2
    gap = (2 * inner - P['n_slat'] * P['slat_w']) / (P['n_slat'] + 1)
    for i in range(P['n_slat']):
        x = -inner + gap * (i + 1) + P['slat_w'] * (i + 0.5)
        parts.append(rbox((x, 0, (zlo + zhi) / 2), (P['slat_w'] / 2, P['slat_t'] / 2, (zhi - zlo) / 2), P['r_back']))
    up = lambda Q: K.union(*[p(Q) for p in parts])
    piv = A(0, P['leg_in_y'], P['post_base_z'])
    def world(Q):
        L = K.rotate(Q - piv, 'x', -P['rake'])      # sign checked by bbox: the top leans toward +y (backwards)
        return up(L)
    return world

def build():
    legs = [leg(sx * P['leg_in_x'], sy * P['leg_in_y'], to_seat_top=(sy > 0)) for sx in (-1, 1) for sy in (-1, 1)]
    zs = P['str_z']; x, y = P['leg_in_x'], P['leg_in_y']
    strs = [stretcher((-x, -y, zs), (x, -y, zs)), stretcher((-x, y, zs), (x, y, zs)),
            stretcher((-x, -y, zs), (-x, y, zs)), stretcher((x, -y, zs), (x, y, zs)),
            stretcher((-x, -y, zs + 0.11), (-x, y, zs + 0.11)), stretcher((x, -y, zs + 0.11), (x, y, zs + 0.11))]
    s = seat(); b = back()
    cutz = lambda Q: Q[:, 2] - P['back_top']
    def field(Q):
        bk = K14.round_cut(lambda R: b(R), (0, 0, 1), P['back_top'], 0.003)(Q)
        return K.union(s(Q), *[l(Q) for l in legs], *[t(Q) for t in strs], bk)
    return field

BMIN = A(-0.30, -0.28, -0.002); BMAX = A(0.30, 0.38, 0.87)

def mesh(h, coarse=4, box=None):
    lo, hi = (BMIN, BMAX) if box is None else (A(*box[0]), A(*box[1]))
    r = mesh_extract(build(), lo, hi, h=h, coarse=coarse)
    return np.asarray(r[0], float), np.asarray(r[1], int)

if __name__ == '__main__':
    import time
    h = float(sys.argv[1]); t = time.time()
    V, F = mesh(h)
    np.savez(sys.argv[2], V=V, F=F)
    print('h=%.4g  V=%d F=%d  bbox %s %s  %.1fs' % (h, len(V), len(F), V.min(0).round(4), V.max(0).round(4), time.time() - t))
