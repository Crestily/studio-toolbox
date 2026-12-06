"""Real head against ours, in the same clay: a controlled comparison, one camera, one renderer.

OURS is scenes/skin_face.py unchanged (the head body from scenes/head_masses.py with its eyeballs and its relief).
THE REAL HEAD is the Infinite-Realities / Lee Perry-Smith 3D head scan (Creative Commons Attribution 3.0 Unported,
based on a work at triplegangers.com, distributed by Morgan McGuire and Guedis Cardenas, graphics.cs.williams.edu).
The asset and its licence text sit in data/scan/. Nothing about it is retouched: 8,844 vertices, 8,842 quads,
converted to triangles and given vertex normals. It is the low-resolution distribution of the scan.

Both are put on ONE camera and ONE clay material (render with --clay). The scan is rotated upright (it is stored
lying at 60 deg), scaled so its chin-to-crown height equals ours, and set so its chin and its nose tip sit where
ours do, so the two frames differ in SHAPE and in nothing else.

Env: FVS_WHICH = ours | scan (default ours).
"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]

CHIN_Z, CROWN_Z, NOSE_Z = -0.095, 0.123, -0.026          # ours: chin and crown, metres, from head_masses
NOSE_Y = -0.1135                          # ours: nose tip, metres (LOG_face: tip y -114.4 mm at z -26)
HEAD_H = CROWN_Z - CHIN_Z

def load_obj(p):
    V, F = [], []
    for line in open(p):
        if line.startswith('v '):
            V.append([float(x) for x in line.split()[1:4]])
        elif line.startswith('f '):
            idx = [int(t.split('/')[0]) - 1 for t in line.split()[1:]]
            for k in range(1, len(idx) - 1):
                F.append([idx[0], idx[k], idx[k + 1]])
    return np.array(V, float), np.array(F, int)

def scan():
    """The scan, upright, on the same two anchors as ours: nose tip and crown.

    The scan is stored lying at 62 deg (measured by rotating until the face stands level, then checked in a render).
    Its own scale is unknown, so it is set by ONE measure both heads have and both are sharp at: nose tip to crown,
    149 mm on ours. Then the nose tips are put on the same point. Nothing else is moved, and no shape is altered.
    """
    V, F = load_obj(os.path.join(ROOT, 'data/scan/lee_perry_smith_head.obj'))
    th = np.radians(62.0)
    c, s_ = np.cos(th), np.sin(th)
    R = np.array([[1, 0, 0], [0, c, -s_], [0, s_, c]])
    V = V @ R.T
    mid = V[(np.abs(V[:, 0]) < 0.015) & (V[:, 2] > V[:, 2].max() - 0.20)]   # midline of the HEAD, not of the chest
    nose = mid[np.argmin(mid[:, 1])]                      # nose tip: the frontmost point on the head's midline
    crown_z = float(V[:, 2].max())
    k = (CROWN_Z - NOSE_Z) / (crown_z - nose[2])
    V = V * k
    nose = nose * k
    V[:, 2] += NOSE_Z - nose[2]
    V[:, 1] += NOSE_Y - nose[1]
    hz = V[np.abs(V[:, 0]) < 0.09]
    print('scan: rotation 62 deg, scale %.4f, nose tip (%.1f, %.1f) mm, crown %.1f mm, head width %.1f mm, %d verts %d tris'
          % (k, V[:, 1].min() * 1e3, NOSE_Z * 1e3, CROWN_Z * 1e3, (hz[:, 0].max() - hz[:, 0].min()) * 1e3, len(V), len(F)))
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    N = np.cross(B - A, C - A)
    NV = np.zeros_like(V)
    for i in range(3):
        np.add.at(NV, F[:, i], N)
    NV /= np.maximum(np.linalg.norm(NV, axis=1, keepdims=True), 1e-12)
    return V, F, NV

WHICH = os.environ.get('FVS_WHICH', 'ours')
CAM = dict(pos=(0.0, -0.60, 0.012), target=(0.0, -0.020, -0.004), fov=22.0)
LIGHTS = [dict(dir=(0.35, -0.7, 0.6), color=(1.0, 0.97, 0.92), intensity=1.0, shadow=True),
          dict(dir=(-0.6, -0.4, 0.2), color=(0.7, 0.7, 0.75), intensity=0.35, shadow=False)]
ENV = {}; EXPOSURE = 1.0

if WHICH == 'ours':
    # OUR HEAD AS IT IS NOW: skin_face's own multiscale mesh (macro masses + the meso/micro relief), given as a MESH so it
    # goes through the same pixel-rule densify path as the scan. Its two eyeball point parts ride along unchanged.
    import skin_face as S
    A, Bv, C = S.R.V[S.R.F[:, 0]], S.R.V[S.R.F[:, 1]], S.R.V[S.R.F[:, 2]]
    N = np.cross(Bv - A, C - A); NV = np.zeros_like(S.R.V)
    for i in range(3):
        np.add.at(NV, S.R.F[:, i], N)
    NV /= np.maximum(np.linalg.norm(NV, axis=1, keepdims=True), 1e-12)
    PARTS = [dict(verts=S.R.V, faces=S.R.F, normals=NV, colors=(0.72, 0.60, 0.52), rough=0.55)]
    PARTS += [dict(p) for p in S.PARTS[1:]]
else:
    V, F, NV = scan()
    PARTS = [dict(verts=V, faces=F, normals=NV, colors=(0.72, 0.60, 0.52), rough=0.55)]
print('scene: %s, %d parts, %d verts' % (WHICH, len(PARTS), sum(len(p['verts']) for p in PARTS)))
