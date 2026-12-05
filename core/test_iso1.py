"""Pin for iso1: numpy-only isosurfaces. The sphere is the easy case and the torus is the one that catches a wrong grid
stride - a symmetric field looks right even when the flattening is wrong, and an asymmetric one does not."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso1

ok = True
def chk(name, cond, extra=''):
    global ok
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    ok = ok and bool(cond)

def field(f, lo, hi, h):
    ax = [np.arange(lo[i], hi[i], h) for i in range(3)]
    X, Y, Z = np.meshgrid(*ax, indexing='ij')
    return f(np.stack([X, Y, Z], -1))

def area(V, F):
    tri = V[F]
    return float(np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1).sum() / 2)

# 1. sphere: closed, outward, area and volume near analytic, and converging as h shrinks
res = {}
for h in (0.04, 0.02):
    g = field(lambda P: np.linalg.norm(P, axis=-1) - 0.5, (-0.6,) * 3, (0.6,) * 3, h)
    V, F = iso1.isosurface(g, lo=(-0.6,) * 3, h=h, level=0.0)
    res[h] = dict(V=V, F=F, a=area(V, F), vol=iso1._volume(V, F), c=iso1.edges_closed(F))
chk('sphere surface is closed and manifold', res[0.02]['c'] == dict(boundary=0, nonmanifold=0), res[0.02]['c'])
chk('sphere is wound outward (positive volume)', res[0.02]['vol'] > 0)
chk('sphere area within 0.5%', abs(res[0.02]['a'] - np.pi) / np.pi < 0.005, '%.4f vs %.4f' % (res[0.02]['a'], np.pi))
chk('sphere volume within 1%', abs(res[0.02]['vol'] - 4 / 3 * np.pi * 0.125) / (4 / 3 * np.pi * 0.125) < 0.01, round(res[0.02]['vol'], 4))
chk('finer h moves both toward the analytic value',
    abs(res[0.02]['a'] - np.pi) < abs(res[0.04]['a'] - np.pi) and
    abs(res[0.02]['vol'] - 4 / 3 * np.pi * 0.125) < abs(res[0.04]['vol'] - 4 / 3 * np.pi * 0.125))

# 2. torus: the asymmetric case. A wrong C-order stride in the grid indexing left 70318 of 82470 vertices off the surface
#    while the sphere still looked perfect, so this is the case that proves the field is read at the right grid points.
Rt, rt = 0.4, 0.12
tor = lambda P: np.hypot(np.hypot(P[..., 0], P[..., 1]) - Rt, P[..., 2]) - rt
g = field(tor, (-0.6, -0.6, -0.2), (0.6, 0.6, 0.2), 0.015)
V, F = iso1.isosurface(g, lo=(-0.6, -0.6, -0.2), h=0.015, level=0.0)
chk('every torus vertex is on the surface it came from', np.abs(tor(V)).max() < 0.015 / 10, '%.5f' % np.abs(tor(V)).max())
chk('torus is closed and manifold', iso1.edges_closed(F) == dict(boundary=0, nonmanifold=0), iso1.edges_closed(F))
chk('torus volume within 1% of 2 pi^2 R r^2', abs(iso1._volume(V, F) - 2 * np.pi ** 2 * Rt * rt ** 2) / (2 * np.pi ** 2 * Rt * rt ** 2) < 0.01,
    round(iso1._volume(V, F), 5))

# 3. a level that is not zero is the surface of that offset
g = field(lambda P: np.linalg.norm(P, axis=-1) - 0.5, (-0.6,) * 3, (0.6,) * 3, 0.02)
V2, F2 = iso1.isosurface(g, lo=(-0.6,) * 3, h=0.02, level=-0.1)      # |P| - 0.5 = -0.1 -> radius 0.4, inside the box
r = 0.4
chk('a non-zero level gives the sphere of that offset radius', abs(area(V2, F2) - 4 * np.pi * r ** 2) / (4 * np.pi * r ** 2) < 0.01,
    '%.4f vs %.4f' % (area(V2, F2), 4 * np.pi * r ** 2))

# 4. an OPEN surface stays open: a half space has a boundary, and a closure test that has never seen an open mesh is untested
g = field(lambda P: P[..., 0], (-0.5, -0.5, -0.5), (0.5, 0.5, 0.5), 0.05)
Vo, Fo = iso1.isosurface(g, lo=(-0.5,) * 3, h=0.05, level=0.0)
chk('a half space gives an open sheet with a boundary', iso1.edges_closed(Fo)['boundary'] > 0 and iso1.edges_closed(Fo)['nonmanifold'] == 0,
    iso1.edges_closed(Fo))

# 5. refusals
for bad, why in ((dict(g=np.zeros((2, 2, 2)), level=5.0), 'level outside the field range'),
                 (dict(g=np.zeros((4, 4)), level=0.0), 'a 2-D field'),
                 (dict(g=np.zeros((1, 4, 4)), level=0.0), 'an axis with one sample')):
    try:
        iso1.isosurface(bad['g'], level=bad['level']); chk('refuses ' + why, False)
    except ValueError:
        chk('refuses ' + why, True)

# THE GLOBAL WINDING CORRECTION: the same surface with the field's SIGN INVERTED. Every other case here is built with the
# inside negative, and per-tet orientation happens to come out outward for those, so deleting the correction survived the whole
# pin. A field whose inside is POSITIVE is the case that needs it - found by mutation.
n = 61                                                  # the grid has to SPAN the sphere: at n = 48 the box stops at +0.34 m and
x = np.linspace(-0.6, 0.6, n)                           # the surface is cut, which reads as a closed lens of half the volume
X, Y, Z = np.meshgrid(x, x, x, indexing='ij')
g_inv = 0.5 - np.sqrt(X ** 2 + Y ** 2 + Z ** 2)          # inside is positive: the opposite sign convention
Vi, Fi = iso1.isosurface(g_inv, lo=(-0.6,) * 3, h=0.02, level=0.0)
voli = iso1._volume(Vi, Fi)
chk('an inverted field still gives a POSITIVE volume (the correction is doing the work)', voli > 0, round(voli, 5))
chk('and the same sphere volume as the normal sign, to 2%', abs(voli - 4.0 / 3.0 * np.pi * 0.5 ** 3) / (4.0 / 3.0 * np.pi * 0.5 ** 3) < 0.02,
    round(voli, 5))
tri = Vi[Fi]
nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
cen = tri.mean(axis=1)
chk('its faces point OUTWARD, not merely consistently',
    float(np.mean(np.einsum('ij,ij->i', nrm, cen))) > 0, float(np.mean(np.einsum('ij,ij->i', nrm, cen))))

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
