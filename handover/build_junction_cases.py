"""Handover meshes for the junction-blend agent: the horse's head-neck with the collar on and off, and the ear.

Each .npz holds V, F, joint_centre, rho, h, collar. Reload:
    import numpy as np; d = np.load('handover/horse_headneck_collar_on.npz'); V, F = d['V'], d['F']

    horse_headneck_collar_on.npz   collar 0.040, h 0.010, head box x 0.70-1.24: 18 edges >25deg (0.41%), fold-backs 0
    horse_headneck_collar_off.npz  collar 0,     h 0.010, same box:             64 edges >25deg (1.31%), fold-backs 5
    horse_ear.npz                  ear junction alone, h 0.004, collar on:      10 edges >25deg (0.30%), fold-backs 0

Run: python3 -u handover/build_junction_cases.py
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import prov1 as prov
from _notes import PHASE_NOTE
import skin1 as S
import skin_horse as HH

BOX = dict(headneck=(np.array([0.70, -0.10, 1.30]), np.array([1.24, 0.10, 1.82])),
           ear=(np.array([0.84, -0.09, 1.60]), np.array([1.02, 0.09, 1.84])))


def build(name, box, h, collar):
    # A number from a dirty tree has no provenance: refuse before building anything.
    out_path = os.path.join(HERE, name + '.npz')
    # Ignore every npz this script writes, not just this one: rebuilding case 2 must not refuse because case 1's
    # output is still uncommitted. Everything else in the tree still has to be clean.
    own = [os.path.relpath(os.path.join(HERE, c[0] + '.npz'), ROOT) for c in CASES]
    prov.assert_clean(None, 'handover/build_junction_cases.py', ignore=own)
    # collar is the MULTIPLIER on the head-root collar: 1.0 = the shipped 0.040 collar, 0.0 = collar off.
    HH.COLLAR = collar
    net = S.Network(HH.bones(), h=h, fillet=HH.FILLET, muscle=HH.MUSCLE, cap=HH.HORSE_CAP, joint_k=HH.JOINT_K, cap_follow=True)
    pose, soles = HH.plant(net)
    net.pose(pose)
    lo, hi = BOX[box]
    net.bounds = lambda pad=0.02: (lo, hi)
    V, F = net.mesh()
    j = [x for x in net.joints if net.bones[x[1]].name in ('head', 'earR')][0]
    p = out_path
    st = prov.stamp_fields(ignore=own)
    np.savez(p, V=V, F=F, joint_centre=j[3], rho=j[2], h=h, collar=collar, **st)
    print('wrote %s  %d verts  %d faces  h %.4f  collar %.3f  %s' % (p, len(V), len(F), h, collar, prov.stamp(prov.snapshot(), ph=prov.phase(lo, h)) + '; ' + PHASE_NOTE), flush=True)


# One case per PROCESS. Building two cases in one process leaks module state: with collar-on built first, the
# collar-off build came out 5,488 verts / 59 edges / 0 fold-backs instead of the true 5,494 / 64 / 5. Same script,
# fresh process, two runs, identical hashes (V 4066d2c17a73, F 396b6f75e3a2), so the build is deterministic and
# the difference was state leakage, not noise.
CASES = [('horse_headneck_collar_on', 'headneck', 0.010, 1.0),
         ('horse_headneck_collar_off', 'headneck', 0.010, 0.0),
         ('horse_ear', 'ear', 0.004, 1.0)]
if __name__ == '__main__' and len(sys.argv) > 1:
    n = sys.argv[1]
    for c in CASES:
        if c[0] == n: build(*c)
    sys.stdout.flush(); os._exit(0)
if __name__ == '__main__':
    import subprocess
    for c in CASES:
        subprocess.run([sys.executable, '-u', os.path.abspath(__file__), c[0]], check=True)
    sys.exit(0)
sys.stdout.flush()
os._exit(0)
