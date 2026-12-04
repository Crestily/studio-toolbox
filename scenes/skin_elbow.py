"""Elbow test: the same limb, the same weights, three skinning methods, one clay frame.

  panel 1  linear blend skinning        (mesh, two rigid transforms blended per vertex)
  panel 2  dual quaternion skinning     (mesh, dual quaternion linear blending)
  panel 3  implicit skinning            (this engine: the surface is the level set of the posed field)

Rest pose: one straight limb, 2 bones, 0.30 m each, radius 0.05 m, round caps, section continuous across the joint.
Pose: the forearm rotated 90 degrees about its own root joint.

Nothing is tuned per method: the mesh and the weights for panels 1 and 2 are the rest surface and the inverse-distance
weights of the same skeleton that panel 3 meshes directly.
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]
import skin1 as S

H = float(os.environ.get('EH', '0.005'))
FILLET = float(os.environ.get('EFILLET', '0.8'))
ANGLE = float(os.environ.get('EANGLE', '-90'))
GAP = float(os.environ.get('EGAP', '0.40'))


def limb_section(u):
    u = np.asarray(u, float)
    return (0.050 - 0.004 * u, 0.050 - 0.004 * u, 2.0 + 0 * u)


def build():
    b1 = S.Bone('upper', [(0, 0, 0), (0.30, 0, 0)], limb_section)
    b2 = S.Bone('fore', [(0.30, 0, 0), (0.60, 0, 0)], limb_section, parent='upper')
    net = S.Network([b1, b2], h=H, fillet=FILLET)
    V, F = net.mesh()
    W = net.weights(V)
    net.pose({'fore': ((0, 1, 0), ANGLE)})       # forearm swings up in the xz plane
    Vp, Fp = net.mesh()
    M = net.transforms()
    Vl = S.skin(V, W, [M['upper'], M['fore']], 'lbs')
    Vd = S.skin(V, W, [M['upper'], M['fore']], 'dq')
    out = {}
    for k, (vv, ff) in (('lbs', (Vl, F)), ('dq', (Vd, F)), ('implicit', (Vp, Fp))):
        out[k] = (vv + np.array([0, 0, 0.0]), ff)
    return out, dict(rest=(V, F), weights=W, net=net)


PANELS, INFO = build()
_P = []
for i, k in enumerate(('lbs', 'dq', 'implicit')):
    v, f = PANELS[k]
    v = v + np.array([GAP * i, 0.0, 0.0])
    n = S.__dict__  # placeholder to keep flake quiet
    from core12 import mesh_normals
    _P.append(dict(verts=v, normals=mesh_normals(v, f), colors=(0.72, 0.72, 0.72), rough=0.62, metal=0.0,
                   spacing=H * 1.05))
PARTS = _P
if os.environ.get('ECAM') == 'close':
    CAM = dict(pos=(GAP + 0.15, -0.62, 0.30), target=(GAP + 0.15, 0.0, 0.10), fov=36)
else:
    CAM = dict(pos=(GAP + 0.15, -1.42, 0.36), target=(GAP + 0.15, 0.0, 0.14), fov=36)
LIGHTS = None
ENV = {}
EXPOSURE = 1.0

if __name__ == '__main__':
    net = INFO['net']
    bis = S._tangent(net.bones[0].ctrl, 1.0) + S._tangent(net.bones[1].ctrl, 0.0)
    bis = bis / np.linalg.norm(bis)
    q = np.array([0.30, 0, 0])
    rest_v, rest_f = INFO['rest']
    A0 = S.section_area(rest_v, rest_f, q, bis)
    print('panel areas at the joint plane (bisector), rest %.5f' % A0)
    for k in ('lbs', 'dq', 'implicit'):
        v, f = PANELS[k]
        a = S.section_area(v, f, q, bis)
        ang, c, _ = S.edge_dihedral(v, f)
        print('  %-9s area %.5f (%+.1f%%)  max concave %5.1f deg  edges>60 %d  vol %.6f'
              % (k, a, 100 * (a / A0 - 1), c.max(), int((c > 60).sum()), S.volume(v, f)))
