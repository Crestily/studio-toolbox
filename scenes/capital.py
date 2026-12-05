"""Corinthian capital, pass 1: STRUCTURE only (bell, abacus, four volute spirals as swept tubes). No leaves.
An exam of the toolbox, not a product: this file only holds numbers and calls general tools
(mass1.column for the solids, core41.sweep_field for the swept tubes, core.polar_fold for the four- and
eight-fold arrays, mass1.fillet_fuse for the union). No capital-specific tool exists.
Dimensions from the brief (metres): column dia 0.90, capital 0.90 tall, abacus 1.05 square x 0.12, bell 0.90 -> 0.72 dia.
z up, the capital sits on z = 0."""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core')]
import mass1, core as K, core41 as K41

H_TOTAL, ABACUS_T, ABACUS_W = 0.90, 0.12, 1.05
R_BASE, R_TOP = 0.45, 0.50          # kalathos: flares from the shaft's 0.90 diameter to 1.00 under the abacus (brief corrected by Main: 0.72 was an error)
Z_ABACUS = H_TOTAL - ABACUS_T          # 0.78: underside of the abacus = top of the bell
BELL_OVERLAP = 0.04                    # the bell runs this far into the abacus so the union has no coincident faces

# volute: an Archimedean spiral in a vertical plane containing the corner diagonal. s = distance out along the diagonal.
V_CENTRE = (0.585, 0.616)                # (s, z) of the spiral centre
V_R0, V_R1, V_TURNS = 0.15, 0.045, 1.5
V_TUBE0, V_TUBE1 = 0.024, 0.012        # tube radius at the outer end and at the eye
V_START_DEG = 90.0                     # start at the top of the spiral, run outward then down (clockwise seen with s to the right)


def bell():
    zs = [0.0, Z_ABACUS + BELL_OVERLAP]
    r = lambda z: R_BASE + (R_TOP - R_BASE) * z / Z_ABACUS
    return mass1.column(zs, [r(z) for z in zs], [r(z) for z in zs], [0.0, 0.0])


ABACUS_SAG, ABACUS_CLIP = 0.040, 0.035   # concave side: mid-face 40 mm in from the straight face; corners clipped 35 mm


def abacus_outline(m=100, sag=ABACUS_SAG, clip=ABACUS_CLIP, half=ABACUS_W / 2):
    """Plan of the abacus as a caller-supplied closed outline (m points, unit section coordinates, extremes about 1): four sides bowed
    inward by `sag` at mid-face, each side ending `clip` short of the corner, so the corner is clipped. Section options tried in
    docs: superellipse n<1 gives a four-pointed star (corners on the axes, no sag control), n=4 gives rounded sides (no concave, no
    corner radius argument). Only a supplied outline gave both."""
    pts = []; c = clip / half
    for k in range(4):
        a = np.pi / 2 * k; R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        t = np.linspace(-(1 - c), (1 - c), m // 4)          # both ends included: the side, and so the corner clip, is mirror symmetric (p04: endpoint=False shifted every side by half a step, 20 mm left-right deviation at both h)
        side = np.stack([np.ones_like(t) - sag / half * (1 - (t / (1 - c)) ** 2), t], 1)
        pts.append(side @ R.T)
    return np.vstack(pts)


def abacus():
    half = ABACUS_W / 2
    ctrl = np.array([[0, 0, Z_ABACUS], [0, 0, H_TOTAL]], float)
    sec = lambda u: (np.full(np.shape(u), half), np.full(np.shape(u), half), np.full(np.shape(u), 2.0))
    return K41.sweep_field(ctrl, sec, up=(1, 0, 0), cap='flat', shape=abacus_outline())


def spiral_ctrl(corner_deg, n=72):
    th = np.radians(V_START_DEG - np.linspace(0, 360.0 * V_TURNS, n))
    rho = np.linspace(V_R0, V_R1, n)
    s = V_CENTRE[0] + rho * np.cos(th); z = V_CENTRE[1] + rho * np.sin(th)
    a = np.radians(corner_deg)
    return np.stack([s * np.cos(a), s * np.sin(a), z], 1)


def volute(corner_deg):
    """The spiral as a swept tube through the kernel's superellipse section (n=2), tapering w = h = tube radius.
    RETIRED 5 Dec 2026: the polygon_section=True branch (form1.Mass, 96-point outline) is gone. It was kept to
    reproduce the p01 seam fault, but it could not execute - form1 defines no Mass, Key or modes_from_radius, so
    any call to it would have raised AttributeError. A branch that cannot execute reproduces nothing, and while it
    sat there the scene read as if form1 were exercised. The fault it named is tracked in LOG_capital.md under
    "FAULT NAMED: form1.Mass sections are a 96-point polygon distance (found on the capital, p00/p01)".
    What the capital uses instead: core41.sweep_field with the superellipse section below."""
    ctrl = spiral_ctrl(corner_deg)
    a = np.radians(corner_deg)
    up = (-np.sin(a), np.cos(a), 0.0)                    # the spiral plane's normal: the section frame is held off it
    def section(u):
        r = V_TUBE0 + (V_TUBE1 - V_TUBE0) * np.asarray(u)
        return r, r, np.full(np.shape(r), 2.0)
    return K41.sweep_field(ctrl, section, up=up, cap='round')


def volutes():
    """ONE volute built on the +x axis (corner_deg 0), repeated four times about z by core.polar_fold, the general field-level radial array.
    phase = -45 deg puts the first copy on the 45 deg diagonal; no hand-rotated spines."""
    one = volute(0)
    def f(P):
        return one(K.polar_fold(np.asarray(P, float), 'z', 4, phase=-np.pi / 4))
    R = ABACUS_W / 2 * 2 ** 0.5
    f.bmin = np.array([-R, -R, one.bmin[2]]); f.bmax = np.array([R, R, one.bmax[2]])
    return f


# ---- acanthus leaves (p06): a leaf is a thin cupped sheet swept along a rail, two rows of eight by polar_fold. Numbers only.
LEAF_THICK = 0.010          # sheet thickness, 2.9 cells at h 3.5 mm: the leaf is meant to be resolvable, not a sheet thinner than a cell
LEAF_CUP = 0.030            # sag of the cup at mid-width, metres
LEAF_CAP = 'flat'           # sweep end cap, FLAT per Main 4:26 pm (round cap is wrong for a crescent; the round cap is a half-ellipsoid of the section's bounding box (measured p08: 56 mm thick lens on a 10 mm wall))
LEAF_OUTLINE_SHIFT = 0.0     # section y shift in units of LEAF_CUP: 0 = p06/p07 (crescent 20-30 mm off the rail axis); 0.8333 puts the centre of the wall on the rail
LEAF_SCALLOP = 0.16         # edge lobe depth as a fraction of width
LEAF_ROWS = {   # (rail control points (radius, z), half width at the widest, lobes, angular offset deg)
    # rails pulled in (p07) after the envelope check: p06 rails reached built r 0.627 (102 mm = 22.7 cells over the +-0.525 box). Design error, not a toolbox fault.
    'lower': ([(0.465, 0.04), (0.485, 0.14), (0.500, 0.25), (0.515, 0.34), (0.525, 0.40)], 0.155, 5, 0.0),
    'upper': ([(0.480, 0.28), (0.495, 0.38), (0.505, 0.50), (0.520, 0.60), (0.530, 0.66)], 0.140, 5, 22.5),
}


def leaf_outline(m=100, thick=None, cup=None):
    thick = LEAF_THICK if thick is None else thick; cup = LEAF_CUP if cup is None else cup
    """Closed crescent section in unit coordinates (x across, extremes +-1; y scaled by h = cup): top y = 1 - x^2, bottom y = top - thick/cup."""
    x = np.concatenate([np.linspace(-1, 1, m // 2), np.linspace(1, -1, m // 2)])
    top = 1 - x[:m // 2] ** 2
    bot = (1 - x[m // 2:] ** 2) - thick / cup
    return np.stack([x, np.concatenate([top, bot]) - LEAF_OUTLINE_SHIFT], 1)


LEAF_KEYS = 81                # shape keys along the rail. One number, used by leaf_keys AND by the sole_R derivation in leaf(), so an instrument never holds its own copy of a parameter (a hardcoded 81 here described the old subject when the key count moved).
LEAF_NORMAL_OFFSET = True    # wall defined along the outline NORMAL (p08: vertical offset thins the wall to 10*cos(slope) at the rim and the extractor gets multi-sheet cells; normal offset: 0/0 over 7 phases)


def _leaf_w(u, w0, lobes):
    u = np.asarray(u, float)
    env = np.clip(np.sin(np.pi * np.clip(u * 0.9 + 0.04, 0, 1) ** 0.7), 0.12, 1.0)      # widens from the base, narrows to the tip
    return w0 * env * (1 + LEAF_SCALLOP * np.cos(2 * np.pi * lobes * u))                  # scalloped edge: `lobes` lobes along the rail


def leaf_keys(w0, lobes, nkeys=LEAF_KEYS, m=100, sole=None, cup=None, x0=0.80, sole_R=None):
    """Shape keys (u, outline, w, h): the crescent top y = cup(1 - x^2) with the inner surface LEAF_THICK below it along the true metre-space normal.
    sole=None keeps the lens (back parallel to the front, so the back curves away from a convex host at the edges). sole=S metres puts the back on a
    FLAT plane S inboard of the rail - the leaf lies on its host - and puts the cup on the outward face only, tapering to a thin edge over the last
    (1 - x0) of the half width. A flat sole on a rail that follows the host is parallel to a cone of revolution across the whole width."""
    keys = []
    cup = LEAF_CUP if cup is None else cup
    us = np.linspace(0, 1, nkeys)
    for iu, u in enumerate(us):
        w = float(_leaf_w(u, w0, lobes)); x = np.linspace(-1, 1, m // 2); X = x * w
        if sole is None:
            Y = cup * (1 - x ** 2)
            n = np.stack([-np.gradient(Y, X), np.ones_like(X)], 1); n /= np.linalg.norm(n, axis=1, keepdims=True)
            top = np.stack([X, Y], 1); bot = top - LEAF_THICK * n
            P = np.concatenate([top, bot[::-1]], 0) - np.array([0, LEAF_OUTLINE_SHIFT * LEAF_CUP])
        else:
            ramp = np.clip((np.abs(x) - x0) / (1.0 - x0), 0.0, 1.0)      # 0 over the sole, 1 at the edge: the edge lifts off the host
            R0 = float(sole_R[iu]) if np.ndim(sole_R) else float(sole_R)   # host radius under the sole: the sole must sag with the host across the width
            ytop = sole + (X ** 2) / (2.0 * R0) - LEAF_THICK * ramp
            yout = sole - LEAF_THICK - cup * (1 - x ** 2) * (1.0 - ramp)
            P = np.concatenate([np.stack([X, ytop], 1), np.stack([X, yout], 1)[::-1]], 0)
        keys.append((float(u), np.stack([P[:, 0] / w, P[:, 1] / LEAF_CUP], 1), w, LEAF_CUP))
    return keys


def bell_r(z):
    """Radius of the kalathos at height z: the host the leaves lie on."""
    return R_BASE + (R_TOP - R_BASE) * np.asarray(z, float) / Z_ABACUS


def leaf(row, fold=True, sole=None, cup=None, x0=0.80, sole_R=None, rail_off=None):
    pts, w0, lobes, off = LEAF_ROWS[row]
    if rail_off is not None:      # rail follows the host: the leaf lies on the bell instead of outrunning it (measured: the drawn rail climbs 0.167 against the bell's 0.0641 and stands the leaf 49 mm off at the top)
        pts = [(float(bell_r(z)) + rail_off, z) for r, z in pts]
    ctrl = np.array([[r, 0.0, z] for r, z in pts])
    def section(u):
        u = np.asarray(u, float)
        return _leaf_w(u, w0, lobes), np.full(np.shape(u), LEAF_CUP), np.full(np.shape(u), 2.0)
    if sole is not None and sole_R is None:       # host radius under the sole, from the rail itself: the rail follows the host
        rr = ctrl[:, 0]; idx = np.linspace(0, len(rr) - 1, LEAF_KEYS)
        sole_R = np.interp(idx, np.arange(len(rr)), rr) - sole
    shape = leaf_keys(w0, lobes, sole=sole, cup=cup, x0=x0, sole_R=sole_R) if LEAF_NORMAL_OFFSET else leaf_outline()
    one = K41.sweep_field(ctrl, section, up=(0, 1, 0), cap=LEAF_CAP, shape=shape)
    if not fold:
        return one
    def f(P):
        return one(K.polar_fold(np.asarray(P, float), 'z', 8, phase=-np.radians(off)))
    R = 0.75
    f.bmin = np.array([-R, -R, one.bmin[2]]); f.bmax = np.array([R, R, one.bmax[2]])
    return f


def fields(leaves=False, sole=None, cup=None, x0=0.80, rail_off=None):
    fs = [bell(), abacus(), volutes()]
    return fs + ([leaf('lower', sole=sole, cup=cup, x0=x0, rail_off=rail_off), leaf('upper', sole=sole, cup=cup, x0=x0, rail_off=rail_off)] if leaves else [])


def clearances():
    """Distances between the masses, from the fields themselves (not the mesh): volute centre line to bell surface, minus the local tube radius.
    Negative = the tube is buried in the bell. Also the volute's reach in s against the abacus corner (0.742 m on the diagonal)."""
    b = bell(); c = spiral_ctrl(45, n=400); r = V_TUBE0 + (V_TUBE1 - V_TUBE0) * np.linspace(0, 1, len(c))
    gap = b(c) - r
    s_out = (c[:, 0] ** 2 + c[:, 1] ** 2) ** 0.5 + r
    return {'min_gap_volute_to_bell_mm': float(1e3 * gap.min()), 'max_reach_s_m': float(s_out.max()), 'abacus_corner_s_m': ABACUS_W / 2 * 2 ** 0.5,
            'reach_gap_to_corner_mm': float(1e3 * (ABACUS_W / 2 * 2 ** 0.5 - s_out.max())), 'eye_over_outer_diameter': float(2 * (V_R1 - V_TUBE1) / (2 * (V_R0 + V_TUBE0))), 'eye_clear_diameter_mm': float(1e3 * 2 * (V_R1 - V_TUBE1)), 'outer_diameter_mm': float(1e3 * 2 * (V_R0 + V_TUBE0)), 'top_of_tube_z_m': float((c[:, 2] + r).max()), 'abacus_underside_z_m': Z_ABACUS}


def build(h=0.004, fillet_bell_abacus=0.02, fillet_volute=0.025, slabs=1, leaves=False, fillet_leaf=0.012, sole=None, cup=None, x0=0.80, rail_off=None, workdir=None):
    fs = fields(leaves, sole=sole, cup=cup, x0=x0, rail_off=rail_off)
    radii = [0, fillet_bell_abacus, fillet_volute] + ([fillet_leaf] * 2 if leaves else [])
    return mass1.fillet_fuse(fs, radii, h=h, slabs=slabs, workdir=workdir)


if __name__ == '__main__':
    h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.006
    V, Fc = build(h=h, slabs=int(os.environ.get("SLABS", "1")))
    out = sys.argv[2] if len(sys.argv) > 2 else '/tmp/capital_h%g.npz' % (h * 1e3)
    np.savez(out, V=V, F=Fc)
    print(out, len(V), len(Fc), V.min(0), V.max(0))


ENVELOPE = ((-0.56, -0.56, 0.0), (0.56, 0.56, 0.91))   # declared capital box: abacus half 0.525, base z 0, top z 0.90 (volute reach is inside the abacus corner)


def envelope_check(V, h):
    """Print the excess of the mesh bbox outside ENVELOPE in mm and in cells; returns the max excess in metres."""
    lo, hi = np.array(ENVELOPE[0]), np.array(ENVELOPE[1])
    ex = np.maximum(lo - V.min(0), 0).tolist() + np.maximum(V.max(0) - hi, 0).tolist()
    worst = max(ex)
    print('envelope excess (mm, cells): -x %.1f -y %.1f -z %.1f +x %.1f +y %.1f +z %.1f ; worst %.1f mm = %.2f cells at h %g' % (*[e * 1e3 for e in ex], worst * 1e3, worst / h, h))
    return worst
