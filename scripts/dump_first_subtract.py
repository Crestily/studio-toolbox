"""Dump the operand pair of the FIRST subtract a scene performs, exactly as _bool2 receives it.

The pair is captured at the boolean's own entry, after the caller's cutter list has been merged, so it is the two meshes the operator actually
sees - not a reconstruction of them. The scene is aborted at the capture, so this works on a tree where the subtract itself refuses.

  python3 scripts/dump_first_subtract.py scenes/tower_openings.py tests/data/bool1_tower_first_subtract.npz
"""
import os, sys, runpy
import numpy as np

scene, out = sys.argv[1], sys.argv[2]
sys.path[:0] = [os.path.join(os.getcwd(), 'core')]
import bool1 as B

_orig = B._bool2

def hook(A, C, op, *a, **k):
    if op == 'subtract':
        np.savez(out, v0=np.asarray(A[0], float), f0=np.asarray(A[1], np.int64),
                 v1=np.asarray(C[0], float), f1=np.asarray(C[1], np.int64),
                 params=np.array('%s first subtract: v0/f0 operand A (%d verts %d faces), v1/f1 operand B after the caller\'s cutter merge (%d verts %d faces)'
                                 % (os.path.basename(scene), len(A[0]), len(A[1]), len(C[0]), len(C[1]))))
        print('saved %s: A %d verts %d faces, B %d verts %d faces' % (out, len(A[0]), len(A[1]), len(C[0]), len(C[1])))
        raise SystemExit(0)
    return _orig(A, C, op, *a, **k)

B._bool2 = hook
sys.argv = [scene]
try:
    runpy.run_path(scene, run_name='__main__')
except SystemExit:
    pass
