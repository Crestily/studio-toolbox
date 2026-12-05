"""The inward-wound faces, counted exactly, in one box.

A face whose winding disagrees with the field's gradient is a defect whether or not it shows in a picture: anything that
renders backfaces, clips against the solid or integrates a volume will see it. The field is the judge because a test that
uses the mesh's own convention to judge the mesh's orientation can be fooled by the mesh.

No stride here: the sweep's 1-of-8,055 was a sample and this is the count, over a box small enough to test every face.

    python3 -u core/winding_probe.py <h> <cx> <cy> <cz> <r>
Reported: how many faces in the box wind into the material, where they are, how far each centroid is from the surface,
and whether they form one patch or scattered singles.
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scenes')]
import prov1 as prov
import skin1 as S
import skin_horse as HH

prov.assert_clean(None, 'core/winding_probe.py')
st = prov.stamp_fields()
H = float(sys.argv[1]); c = np.array([float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])]); R = float(sys.argv[5])
CFG = dict(h=H, cap_follow=True, cap=HH.HORSE_CAP, tip_search=__import__('core41').SWEEP_TIP_SEARCH,
           fillet=HH.FILLET, muscle=HH.MUSCLE, collar_d=HH.COLLAR_D, collar_w=HH.COLLAR_W,
           joint_k_head=HH.JOINT_K['head'], joint_k_jaw=HH.JOINT_K.get('jaw', 'derived'))
print('config ' + ' '.join('%s=%s' % kv for kv in sorted(CFG.items())), flush=True)

CACHE = '/tmp/seam_mesh_%s.npz' % ('%.4f' % H).replace('.', '')
z = np.load(CACHE); V, F = z['V'], z['F']
net = S.Network(HH.bones(), h=H, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K,
                cap_follow=True)
pose, _ = HH.plant(net); net.pose(pose)
Fld = net.field

fc = V[F].mean(1)
box = np.linalg.norm(fc - c, axis=1) < R
Fb = F[box]; fcb = fc[box]
print('box %.3f m around (%.3f, %.3f, %.3f): %d faces of %d' % (R, c[0], c[1], c[2], len(Fb), len(F)), flush=True)
fn = np.cross(V[Fb[:, 1]] - V[Fb[:, 0]], V[Fb[:, 2]] - V[Fb[:, 0]])
area = 0.5 * np.linalg.norm(fn, axis=1)
fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-30)
e = 2e-4
gr = np.stack([np.asarray(Fld(fcb + e * v), float) - np.asarray(Fld(fcb - e * v), float) for v in np.eye(3)], 1) / (2 * e)
gmag = np.linalg.norm(gr, axis=1)
gr = gr / np.maximum(gmag, 1e-30)[:, None]
dotp = np.einsum('ij,ij->i', fn, gr)
# A face on a sharp CONVEX edge has its centroid inside the material and its normal nearly orthogonal to the gradient, so
# the sign of the dot is noise there: 14 of these read dot -0.00 to -0.13 against |grad| 1.03. Reversed means opposed,
# not "not quite positive". The test is a threshold on the dot, and the count of near-ties is reported separately.
bad = dotp < -0.5
tie = (dotp >= -0.5) & (dotp < 0)
print('near-ties (dot in [-0.5, 0), the sign is noise there): %d of %d in the box' % (int(tie.sum()), len(Fb)), flush=True)
print('inward-wound faces: %d of %d in the box (%.2f%%); dot of face normal with field gradient, median %.2f, min %.2f'
      % (int(bad.sum()), len(Fb), 100.0 * bad.mean(), float(np.median(dotp)), float(dotp.min())), flush=True)
if bad.any():
    fval = np.asarray(Fld(fcb[bad]), float)
    print('  the field at the centroid of each inward face (negative = inside the material): %s'
          % ', '.join('%+.5f' % x for x in fval[:12]), flush=True)
    print('  total area of the inward faces: %.6f m2 of %.4f m2 in the box' % (float(area[bad].sum()), float(area.sum())), flush=True)
    for i in np.where(bad)[0][:12]:
        print('  (%.4f, %.4f, %.4f)  area %.2e m2  field %.5f  dot %+.2f  |grad| %.2f'
              % (*fcb[i], area[i], float(np.asarray(Fld(fcb[i][None, :]), float)[0]), dotp[i], gmag[i]), flush=True)
try:
    print(prov.stamp(prov.snapshot()), flush=True)
except Exception as e2:
    print('(stamp unavailable: %s)' % e2, flush=True)
sys.stdout.flush(); os._exit(0)
