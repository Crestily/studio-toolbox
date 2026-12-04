"""Corinthian capital, pass 1: STRUCTURE only (bell, abacus, four volute spirals as swept tubes). No leaves.
An exam of the toolbox, not a product: this file only holds numbers and calls general tools
(mass1.column, form1.Mass, layout1 rotations, mass1.fillet_fuse). No capital-specific tool exists.
Dimensions from the brief (metres): column dia 0.90, capital 0.90 tall, abacus 1.05 square x 0.12, bell 0.90 -> 0.72 dia.
z up, the capital sits on z = 0."""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core')]
import mass1, form1 as F, core as K, core41 as K41

H_TOTAL, ABACUS_T, ABACUS_W = 0.90, 0.12, 1.05
R_BASE, R_TOP = 0.45, 0.36
Z_ABACUS = H_TOTAL - ABACUS_T          # 0.78: underside of the abacus = top of the bell
BELL_OVERLAP = 0.04                    # the bell runs this far into the abacus so the union has no coincident faces

# volute: an Archimedean spiral in a vertical plane containing the corner diagonal. s = distance out along the diagonal.
V_CENTRE = (0.50, 0.60)                # (s, z) of the spiral centre
V_R0, V_R1, V_TURNS = 0.17, 0.05, 1.75
V_TUBE0, V_TUBE1 = 0.022, 0.012        # tube radius at the outer end and at the eye
V_START_DEG = 90.0                     # start at the top of the spiral, run outward then down (clockwise seen with s to the right)


def bell():
    zs = [0.0, Z_ABACUS + BELL_OVERLAP]
    r = lambda z: R_BASE + (R_TOP - R_BASE) * z / Z_ABACUS
    return mass1.column(zs, [r(z) for z in zs], [r(z) for z in zs], [0.0, 0.0])


def abacus():
    c = np.array([0.0, 0.0, H_TOTAL - ABACUS_T / 2]); half = np.array([ABACUS_W / 2, ABACUS_W / 2, ABACUS_T / 2])
    f = lambda P: K.box(np.asarray(P, float), c, half, 0.004)
    f.bmin = c - half - 1e-3; f.bmax = c + half + 1e-3
    return f


def spiral_ctrl(corner_deg, n=72):
    th = np.radians(V_START_DEG - np.linspace(0, 360.0 * V_TURNS, n))
    rho = np.linspace(V_R0, V_R1, n)
    s = V_CENTRE[0] + rho * np.cos(th); z = V_CENTRE[1] + rho * np.sin(th)
    a = np.radians(corner_deg)
    return np.stack([s * np.cos(a), s * np.sin(a), z], 1)


def volute(corner_deg, polygon_section=False):
    """The spiral as a swept tube. Default: the kernel's superellipse section (n=2), tapering w = h = tube radius.
    polygon_section=True routes through form1.Mass (96-point outline), kept only to reproduce the seam fault (pass 1 finding)."""
    ctrl = spiral_ctrl(corner_deg)
    a = np.radians(corner_deg)
    up = (-np.sin(a), np.cos(a), 0.0)                    # the spiral plane's normal: the section frame is held off it
    if polygon_section:
        round_ = F.modes_from_radius(lambda t: 1.0 + 0 * t)
        m = F.Mass(ctrl, [F.Key(0.0, round_, V_TUBE0, V_TUBE0), F.Key(1.0, round_, V_TUBE1, V_TUBE1)], up=up, cap='round')
        m.check_feasible()
        return m.field()
    def section(u):
        r = V_TUBE0 + (V_TUBE1 - V_TUBE0) * np.asarray(u)
        return r, r, np.full(np.shape(r), 2.0)
    return K41.sweep_field(ctrl, section, up=up, cap='round')


def fields():
    return [bell(), abacus()] + [volute(a) for a in (45, 135, 225, 315)]


def clearances():
    """Distances between the masses, from the fields themselves (not the mesh): volute centre line to bell surface, minus the local tube radius.
    Negative = the tube is buried in the bell. Also the volute's reach in s against the abacus corner (0.742 m on the diagonal)."""
    b = bell(); c = spiral_ctrl(45, n=400); r = V_TUBE0 + (V_TUBE1 - V_TUBE0) * np.linspace(0, 1, len(c))
    gap = b(c) - r
    s_out = (c[:, 0] ** 2 + c[:, 1] ** 2) ** 0.5 + r
    return {'min_gap_volute_to_bell_mm': float(1e3 * gap.min()), 'max_reach_s_m': float(s_out.max()), 'abacus_corner_s_m': ABACUS_W / 2 * 2 ** 0.5,
            'top_of_tube_z_m': float((c[:, 2] + r).max()), 'abacus_underside_z_m': Z_ABACUS}


def build(h=0.004, fillet_bell_abacus=0.02, fillet_volute=0.025):
    fs = fields()
    radii = [0, fillet_bell_abacus] + [fillet_volute] * 4
    return mass1.fillet_fuse(fs, radii, h=h)


if __name__ == '__main__':
    h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.006
    V, Fc = build(h=h)
    out = sys.argv[2] if len(sys.argv) > 2 else '/tmp/capital_h%g.npz' % (h * 1e3)
    np.savez(out, V=V, F=Fc)
    print(out, len(V), len(Fc), V.min(0), V.max(0))
