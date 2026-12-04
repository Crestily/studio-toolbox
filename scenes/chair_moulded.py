"""MOULDED chair exam, pass 1. One hollow shell: seat, back and four legs are a single blended solid (skin1.fillet_union with large radii),
then the wall is the band between the surface and a surface WALL(P) inside it, open at the feet. Tools: core.box, core11.warp_taper(+scale),
core.rotate, core.sphere, core.smooth_subtract, skin1.fillet_union, core14.round_cut, core12.mesh_extract. z up, faces -y, metres.
WALL is a scalar or a function of position P (N,3) -> (N,) metres; the toolbox's own shell_offset/thin_shell take a scalar only (named gap)."""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'core')]
import core as K, core11 as K11, core14 as K14, skin1
from core12 import mesh_extract

P = dict(
    seat_h=0.450, seat_w=0.46, seat_d=0.44, seat_t=0.044, r_edge=0.014, dish=0.008, dish_half=0.19, dish_k=0.03,
    leg_top=0.056, leg_foot=0.036, leg_in_x=0.202, leg_in_y=0.192, r_leg=0.016, leg_fillet=0.050,
    rake=12.0, back_top=0.85, back_w=0.46, back_t=0.046, back_base_z=0.43, r_back=0.014, back_fillet=0.075,
    wall=0.012,
)
if os.environ.get('WALLVAR') == '1':     # pass 3's variable wall: 12 mm min, 18 mm under the seat centre, 12 on the back
    def _wallvar(Q):
        z, r = Q[:, 2], np.hypot(Q[:, 0], Q[:, 1])
        return 0.012 + 0.002 * np.clip(1 - (r / 0.16) ** 2, 0, 1) * ((z > 0.35) & (z < 0.60))
    P['wall'] = _wallvar
    import offset1 as _o1
    # budget check before building: the seat centre is seat_t less the dish, and the wall is two-sided
    _o1.wall_budget(P['seat_t'] - P['dish'], 0.014, 0.008)   # 36 mm - 2*14 = 8 mm core, exactly at the limit
A = lambda *v: np.array(v, float)
WALL = P['wall']
GATE = os.environ.get('GATE', '1') == '1'
FADE = float(os.environ.get('FADE', '0'))    # gap-4 workaround: metres of gate field to fade the cove in over; 0 = hard gate (the honest build)
def wall_at(Q):
    return WALL(Q) if callable(WALL) else WALL

def seat():
    t, h = P['seat_t'], P['seat_h']; zc = h - t / 2; hx, hy = P['seat_w'] / 2, P['seat_d'] / 2
    slab = lambda Q: K.box(Q, A(0, 0, zc), A(hx, hy, t / 2), P['r_edge'])
    R = (P['dish_half'] ** 2 + P['dish'] ** 2) / (2 * P['dish'])
    dishf = lambda Q: K.sphere(Q, A(0, 0, h + R - P['dish']), R)
    return lambda Q: K.subtract(slab(Q), dishf(Q))     # hard subtract: smooth_subtract(k) LOWERS the whole top by about k/4 (measured: rim 445.6 mm at k=30 mm)

def leg(cx, cy):
    z1 = P['seat_h'] - P['seat_t']; zt = z1 + 0.020; s0 = P['leg_foot'] / P['leg_top']; hw = P['leg_top'] / 2
    zlo = -0.040                                   # runs below the floor so the foot can be opened by a clip
    zc = (zt + zlo) / 2; hh = (zt - zlo) / 2
    def f(Q):
        W = K11.warp_taper(Q, 'z', 0.0, z1, s0, 1.0, center=(cx, cy))
        return K.box(W, A(cx, cy, zc), A(hw, hw, hh), P['r_leg']) * K11.warp_taper_scale(Q, 'z', 0.0, z1, s0, 1.0)
    return f

def back():
    L = (P['back_top'] - P['back_base_z']) / np.cos(np.radians(P['rake'])) + 0.05
    box = lambda Q: K.box(Q, A(0, 0, L / 2), A(P['back_w'] / 2, P['back_t'] / 2, L / 2), P['r_back'])
    piv = A(0, P['seat_d'] / 2 - P['back_t'] / 2 - 0.004, P['back_base_z'])
    f = lambda Q: box(K.rotate(Q - piv, 'x', -P['rake']))
    return lambda Q: K14.round_cut(f, (0, 0, 1), P['back_top'], 0.012)(Q)

def gated_fillet(a, b, r, gate, fade=None):
    """skin1.fillet_union, but the cove is only allowed where gate < 0 (a third field). Without the gate the cove flares OUTSIDE both parts
    at the end of the crease curve, by up to about 0.3 r (measured on this chair: 22 mm each side at r = 75 mm).
    FADE (metres) is the WORKAROUND for gap 4: instead of cutting the cove flat at the gate plane, which leaves a visible step and a
    knife edge, the cove is faded in over `fade` metres of the gate field with a smoothstep. A scene expression on an existing blend,
    NOT a toolbox primitive; the gap stays open."""
    fu, hard = skin1.fillet_union(a, b, r), np.minimum(a, b)
    if not fade:
        return np.where(gate < 0, fu, hard)
    t = np.clip(-gate / fade, 0.0, 1.0)
    t = t * t * (3.0 - 2.0 * t)
    return hard + t * (fu - hard)

def body():
    s, b = seat(), back()
    legs = [leg(sx * P['leg_in_x'], sy * P['leg_in_y']) for sx in (-1, 1) for sy in (-1, 1)]
    hx, hy = P['seat_w'] / 2, P['seat_d'] / 2
    zm = P['seat_h'] - P['seat_t'] / 2        # seat mid-plane
    g_back = lambda Q: np.maximum(np.abs(Q[:, 0]) - hx, zm - Q[:, 2])        # cove only above the mid-plane: no web under the seat from the back's lower end
    g_leg = lambda Q: np.maximum(np.maximum(np.abs(Q[:, 0]) - hx, np.abs(Q[:, 1]) - hy), Q[:, 2] - zm)   # cove only below the mid-plane: no web above the seat top where a leg ends inside it
    def f(Q):
        d = s(Q)
        d = gated_fillet(d, b(Q), P['back_fillet'], g_back(Q), FADE) if GATE else skin1.fillet_union(d, b(Q), P['back_fillet'])
        for l in legs: d = gated_fillet(d, l(Q), P['leg_fillet'], g_leg(Q), FADE) if GATE else skin1.fillet_union(d, l(Q), P['leg_fillet'])
        return d
    return f

_G = {}
def shell():
    f = body()
    REDIST = os.environ.get('REDIST', '1') == '1'
    if REDIST:
        if 'g' not in _G:
            import offset1
            _G['g'] = offset1.redistance(f, (-0.30, -0.28, -0.06), (0.30, 0.40, 0.87), h_surface=float(os.environ.get('HSURF', '0.002')))
        f = _G['g']                       # a true distance: the wall is the declared thickness at coves and corners, not only on the flats
    def d(Q):
        fb = f(Q)
        return np.maximum(np.maximum(fb, -(fb + wall_at(Q))), -Q[:, 2] - 0.0)    # wall band, open at the feet (z >= 0)
    return d, f

BMIN = A(-0.30, -0.28, -0.002); BMAX = A(0.30, 0.40, 0.87)
def mesh(h, coarse=4, box=None, return_normals=False):
    lo, hi = (BMIN, BMAX) if box is None else (A(*box[0]), A(*box[1]))
    d, _ = shell()
    if not callable(P['wall']):
        import offset1 as _o1
        _o1.cell_coincidence(P['wall'], h, 'wall')      # a wall that divides evenly by the cell lands on grid nodes
    r = mesh_extract(d, lo, hi, h=h, coarse=coarse)
    V, F = np.asarray(r[0], float), np.asarray(r[1], int)
    if os.environ.get('PINCH', '1') == '1':    # surface-nets checkerboard pinch (core41.fix_pinch); kept only if non-manifold/flipped counts do not grow
        import core41
        V, F, info = core41.fix_pinch(V, F, field=d)
        if info['repaired']: print('  fix_pinch repaired %d, kept=%s' % (info['repaired'], info['kept']), flush=True)
    return (V, F, np.asarray(r[2], float)) if return_normals else (V, F)

if __name__ == '__main__':
    import time
    h = float(sys.argv[1]); t = time.time(); V, F = mesh(h); np.savez(sys.argv[2], V=V, F=F)
    print('h=%.4g V=%d F=%d bbox %s %s %.1fs' % (h, len(V), len(F), V.min(0).round(4), V.max(0).round(4), time.time() - t))
