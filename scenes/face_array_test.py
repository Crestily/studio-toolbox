# face_array + mirror, proven on a flat plate and a curved envelope before the tower needs it. python3 -u scenes/face_array_test.py
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, surfpat1 as S, layout1 as L
from surf_view import render
from PIL import Image, ImageDraw

def plate(sx, sy, n=40):
    x, y = np.meshgrid(np.linspace(-sx / 2, sx / 2, n), np.linspace(-sy / 2, sy / 2, n), indexing='ij')
    V = np.stack([x, np.zeros_like(x), y], -1).reshape(-1, 3)
    F = np.array([[i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1] for i in range(n - 1) for j in range(n - 1)]); return V, F

def curved(rad=5.0, h=8.0, nu=80, nv=48, span=np.pi * 0.8):
    th = np.linspace(-span / 2, span / 2, nu); z = np.linspace(0, h, nv)
    V = np.array([[rad * np.sin(t), -rad * np.cos(t), zz] for t in th for zz in z])
    F = np.array([[i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1] for i in range(nu - 1) for j in range(nv - 1)]); return V, F

def opening(w=0.3, h=0.4, d=0.1):
    return L.box(w, h, d)                                    # one opening cutter: a box for the test; the tower's is a bool1.subtract solid

out = []
def report(name, g, mirror_plane=None, expect=None):
    M = g.mats; z = M[:, :3, 2]; P = g.points
    ang = np.degrees(np.arccos(np.clip((z * S._n(g.normal)).sum(1), -1, 1)))   # placement z vs the surface normal at the point
    line = '%s: %d placements; z-vs-normal angle mean %.2f deg worst %.2f deg' % (name, len(P), ang.mean() if len(P) else 0, ang.max() if len(P) else 0)
    if expect: line += '; expected count %d (%s)' % (expect[0], 'MATCH' if len(P) == expect[0] else 'MISMATCH')
    if mirror_plane is not None:
        M2 = L.symmetrize_matrices(M, normal=mirror_plane[0], point=mirror_plane[1]); P2 = M2[:, :3, 3]
        nrm = L._n(np.asarray(mirror_plane[0])); refl = P - 2 * ((P - np.asarray(mirror_plane[1])) @ nrm)[:, None] * nrm
        err = np.linalg.norm(P2 - refl, axis=1).max(); line += '; mirrored positions match exact reflection to %.2g' % err
        M = np.concatenate([M, M2])
    print(line); out.append(line); return M

# 1. flat plate 10 x 6, spacing 0.5 x 0.5: expect about 11 rows x 19 columns (cell-centred)
V, F = plate(10, 6); g = S.face_array(V, F, side=(0, -1, 0), up=(0, 0, 1), spacing=(0.5, 0.5))
print('flat plate report:', '; '.join(r['name'] + (' OK' if r['ok'] else ' FAIL') for r in g.report))
M1 = report('flat plate 10x6, spacing 0.5', g, expect=(240,))
# 2. curved envelope (half-cylinder r=5, h=8), side = outward (-y at centre): rows follow height, columns along the arc
Vc, Fc = curved(); g2 = S.face_array(Vc, Fc, side=(0, -1, 0), up=(0, 0, 1), spacing=(0.5, 0.5))
M2 = report('curved envelope r=5 h=8', g2)
# 3. mirror the curved set across the y=0 plane (the tower's symmetry): positions must be exact reflections
M3 = report('curved envelope + mirror across y=0', g2, mirror_plane=((0, 1, 0), (0, 0, 0)))
# 4. spacing function: columns denser where curvature is high, on a wavy plate
Vw, Fw = plate(10, 6); Vw[:, 1] = 0.6 * np.sin(Vw[:, 0] * 1.2)
g4 = S.face_array(Vw, Fw, side=(0, -1, 0), up=(0, 0, 1), spacing=(0.5, 0.5), v_step_fn=lambda k: 0.5 / (1 + 3 * k), with_curvature=True)
M4 = report('wavy plate, columns denser at curvature', g4)
# clay render: the opening box instanced at every placement on the curved envelope + its mirror
Vb, Fb = opening(); Vi, Fi = L.Instances((Vb, Fb), M3).bake() if hasattr(L.Instances((Vb, Fb), M3), 'bake') else (None, None)
Vm, Fm = L.merge((Vc, L._tri(Fc)), (Vi, Fi)); im = render(Vm, Fm, size=(900, 620), az=-30, el=18, fov=30)
h = __import__('hashlib').sha256(im.tobytes()).hexdigest()[:8]; os.makedirs('scenes/renders', exist_ok=True)
fn = 'scenes/renders/face_array_p1_%s.png' % h; Image.fromarray(im).save(fn); print('saved', fn)
for q in (g, g2, g4):
    for r in q.report: print(' ', r['name'], 'OK' if r['ok'] else 'FAIL', '|', r['message'][:130])
