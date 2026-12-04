"""Junction A/B: one limb leaving one trunk, three ways to join them, same skeleton, same camera, same measurement.

  min      plain min of the two bone fields: the exact union, and the crease is a hard concave line
  smin     polynomial smooth min at the same blend radius (what the toolbox used before skin1)
  fillet   skin1's rounded union: an arc tangent to both surfaces, material only inside the crease

The three are the same skeleton with one number changed. Renderer world is z-up.
  python3 scripts/render2.py scenes/skin_junction.py /tmp/junc 1600 900 --ss 2 --clay --flat-bg --no-bloom
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]
import core41 as C, skin1 as S

H = float(os.environ.get('JH', '0.004'))
RHO = 0.75
GAP = float(os.environ.get('JGAP', '0.75'))
Q = np.array([0.0, 0.0, 0.0])


def trunk_section(u):
    u = np.asarray(u, float)
    return (0.10 + 0 * u, 0.088 + 0 * u, 2.2 + 0 * u)


def limb_section(u):
    u = np.asarray(u, float)
    return (0.050 - 0.012 * u, 0.048 - 0.012 * u, 2.1 + 0 * u)


def bones():
    return [S.Bone('trunk', [(-0.30, 0, 0), (0.0, 0, 0), (0.30, 0, 0)], trunk_section),
            S.Bone('limb', [(0.0, 0, 0), (0.09, 0, -0.14), (0.13, 0, -0.30)], limb_section, up=(0, 0, 1),
                   parent='trunk')]


def variant(kind):
    if kind == 'min':
        net = S.Network(bones(), h=H, fillet=0.0)
    elif kind == 'smin':
        net = S.Network(bones(), h=H, fillet=RHO, blend='smoothmin')
    else:
        net = S.Network(bones(), h=H, fillet=RHO)
    V, F = net.mesh()
    return net, V, F


VARIANTS = {}
for k in ('min', 'smin', 'fillet'):
    VARIANTS[k] = variant(k)

from core12 import mesh_normals
_P = []
for i, k in enumerate(('min', 'smin', 'fillet')):
    V, F = VARIANTS[k][1], VARIANTS[k][2]
    _P.append(dict(verts=V + np.array([GAP * i, 0, 0]), normals=mesh_normals(V, F), colors=(0.72, 0.72, 0.72),
                   rough=0.62, metal=0.0, spacing=H * 1.05))
PARTS = _P
CAM = dict(pos=(GAP, -2.0, 0.10), target=(GAP, 0.0, -0.12), fov=34)
LIGHTS = None
ENV = {}
EXPOSURE = 1.0

if __name__ == '__main__':
    net0 = VARIANTS['fillet'][0]
    j = net0.joints[0]
    print('joint rho %.4f reach %.3f' % (j[2], j[4]))
    for k in ('min', 'smin', 'fillet'):
        V, F = VARIANTS[k][1], VARIANTS[k][2]
        ang, c, mid = S.edge_dihedral(V, F)
        near = np.linalg.norm(mid - Q, axis=1) < 0.13
        a08 = S.section_area(V, F, (-0.08, 0, 0), (1, 0, 0))
        a16 = S.section_area(V, F, (-0.16, 0, 0), (1, 0, 0))
        print('  %-6s vol %.6f  sharpest concave near joint %5.1f deg  trunk-only area x=-.08 %.5f x=-.16 %.5f  (nom %.5f)'
              % (k, S.volume(V, F), c[near].max() if near.any() else 0, a08, a16,
                 S.nominal_area(trunk_section, 0.6)))
