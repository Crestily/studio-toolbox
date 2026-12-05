"""ONE OPERATOR, TWO VALUES OF ONE PARAMETER: a hoof and a claw out of the same bone sweep.

The general-primitive condition, stated as a test rather than as a claim: a bone may name a CAP
PLANE (point, outward normal) in world space. Name the ground and the sweep is cut flat there -
that is a load-bearing sole, and it is a hoof, a boot, a shoe, a pad or a ski. Name nothing and
the cap follows the curve, which is what a claw, a thorn, a beak tip and a needle all need.

There is no hoof flag and no claw flag. The scene supplies two bones, two sections, two paths and
one optional argument, and it prints what each one came out as:

  python3 scenes/hoof_claw.py          # measurements
  HVIEW unused: the camera is this file's CAM
"""
import sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), ROOT, HERE]
import skin1 as S           # noqa: E402
from core12 import mesh_normals   # noqa: E402

H = float(os.environ.get('HH', '0.002'))


def hoof_section(u):
    """Short, round, flaring toward the sole: the same shape the horse's hoof bone carries."""
    u = np.asarray(u, float)
    w = 0.030 + 0.012 * u ** 1.2
    return (w, w * 1.10, 2.0 + 1.2 * u)


def claw_section(u):
    """A claw: a taper to a point, flattened across, so it is not a cone."""
    u = np.asarray(u, float)
    r = 0.010 * (1.0 - u) ** 0.75 + 0.0006
    return (r, r * 0.72, 2.3)


GROUND = (np.zeros(3), np.array([0.0, 0.0, -1.0]))   # point on the plane, outward normal

# A: the hoof. A 46 mm path, near-vertical, its end at the ground, and THE PLANE NAMED.
HOOF = [(0.0, 0.0, 0.046), (0.004, 0.0, 0.002)]
# B: the claw. A curved path, tip forward and down, and NO PLANE NAMED - the cap follows the curve.
CLAW = [(0.0, 0.0, 0.075), (0.020, 0.0, 0.068), (0.040, 0.0, 0.050)]


def build():
    net = S.Network([S.Bone('hoof', HOOF, hoof_section, up=(0, 1, 0), cap='flat', cap_plane=GROUND),
                     S.Bone('claw', CLAW, claw_section, up=(0, 1, 0), cap='round')], h=H)
    V, F = net.mesh()
    return net, V, F


def scan(f, z, xr, yr):
    xs = np.arange(*xr, 0.0004)
    ins = np.asarray(f(np.c_[xs, np.full_like(xs, 0.0), np.full_like(xs, z)])).ravel() < 0
    if not ins.any():
        return None
    i = np.nonzero(ins)[0]; fa = 1000 * (xs[i[-1]] - xs[i[0]]); xm = 0.5 * (xs[i[0]] + xs[i[-1]])
    ys = np.arange(*yr, 0.0004)
    iy = np.nonzero(np.asarray(f(np.c_[np.full_like(ys, xm), ys, np.full_like(ys, z)])).ravel() < 0)[0]
    return fa, 1000 * (ys[iy[-1]] - ys[iy[0]])


if __name__ == '__main__':
    net, V, F = build()
    print('mesh %d v / %d f at h=%.4f, %d bones, 1 named plane, 0 flags' % (len(V), len(F), H, len(net.bones)))
    fh = net.fields[0]
    print('A hoof (plane named, z = 0, outward (0,0,-1)):')
    for z in (0.001, 0.010, 0.025):
        fa, ac = scan(fh, z, (-0.08, 0.08), (-0.08, 0.08))
        print('   z=%4.1f mm  fore-aft %6.1f  across %6.1f  ratio %.2f   (window x,y -80..80 mm)' % (1000 * z, fa, ac, fa / ac))
    fc = net.fields[1]
    p0 = np.array(CLAW[-1], float)
    print('B claw (no plane named, cap follows the curve):')
    for z in (0.050, 0.060, 0.068):
        r = scan(fc, z, (0.0, 0.09), (-0.03, 0.03))
        print('   z=%4.1f mm  fore-aft %6.1f  across %6.1f' % (1000 * z, r[0], r[1]) if r else '   z=%4.1f mm  none' % (1000 * z))
    d = (np.array(CLAW[-1], float) - np.array(CLAW[-2], float)); d /= np.linalg.norm(d)
    # the claw's OWN vertices: on the claw's surface and well outside the hoof's. V holds both bodies,
    # and a filter on x alone would take half the hoof with it - which is how this line first read 35 mm.
    Vc = V[(np.abs(np.asarray(net.fields[1](V))).ravel() < 1e-4) & (np.asarray(net.fields[0](V)).ravel() > 0.002)]
    t = (Vc - p0) @ d
    near = t > t.max() - 0.001
    rr = np.linalg.norm((Vc - p0) - np.outer(t, d), axis=1)
    print('   tip: material reaches %.1f mm past the last control point; half-width within 1 mm of it %.2f mm' % (1000 * t.max(), 1000 * rr[near].max()))
    PARTS = [dict(verts=V, normals=mesh_normals(V, F), colors=(0.7, 0.7, 0.7), rough=0.6, metal=0.0, spacing=H * 1.05)]
else:
    net, V, F = build()
    PARTS = [dict(verts=V, normals=mesh_normals(V, F), colors=(0.7, 0.7, 0.7), rough=0.6, metal=0.0, spacing=H * 1.05)]

# Two framings for the sheet: the hoof low enough to see its sole, the claw side on to show the point.
_VIEW = os.environ.get('HCVIEW', 'both')
_CAMS = dict(
    both=dict(pos=(0.075, -0.34, 0.115), target=(0.005, 0.0, 0.045), fov=30),
    hoof=dict(pos=(0.075, -0.225, 0.003), target=(0.0, 0.0, 0.032), fov=30),
    claw=dict(pos=(0.095, -0.150, 0.080), target=(0.021, 0.0, 0.064), fov=30),
)
CAM = _CAMS.get(_VIEW, _CAMS['both'])
