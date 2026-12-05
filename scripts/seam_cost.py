"""WHAT THE SEAM PIN'S TIME IS SPENT ON, MEASURED ON THE CLONE THAT RUNS IT.

    python3 scripts/seam_cost.py

core/test_slab1_seam.py is 78 s on one clone and does not finish in 180 s on another. That is not a slow test, it is a test whose
cost is the hardware's - and the fix depends on WHERE the cost is, which differs between a build that is expensive and an
accounting pass that is expensive. This wraps the two calls the pin makes, runs the pin unchanged through runpy, and prints one
line:

    SEAM COST: whole-grid extract 5 calls 6.1 s | slabbed 16 calls 41.1 s | everything else 28.7 s | total 75.9 s

MEASURED SO FAR, on the toolbox clone (75.9 s): build 47.2 s (62 per cent), chi / boundary / non-manifold accounting 28.7 s (38 per
cent). So the exact-equality demand is NOT the cost class there, and nothing about the strict comparison needs loosening. THE
MEASUREMENT THAT IS STILL MISSING IS THE SPLIT ON A CLONE THAT REPRODUCES 180 s: if the build dominates there too, the lever is fewer
or cheaper meshes (a cached reference, fewer R values); if the accounting dominates, it is the edge count. One run settles it.

It changes nothing it measures: the wrappers call the originals and return their results unchanged, and the pin's own exit code is
the process's exit code.
"""
import os
import runpy
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'core'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import core12                                     # noqa: E402
import slab1                                      # noqa: E402

T = {'extract': 0.0, 'slabs': 0.0}
N = {'extract': 0, 'slabs': 0}
_oe, _osl = core12.mesh_extract, slab1.mesh_extract_slabs


def _timed(fn, key):
    def call(*a, **k):
        t = time.time()
        r = fn(*a, **k)
        T[key] += time.time() - t
        N[key] += 1
        return r
    return call


core12.mesh_extract = _timed(_oe, 'extract')
slab1.mesh_extract_slabs = _timed(_osl, 'slabs')

t0 = time.time()
rc = 0
try:
    runpy.run_path(os.path.join(ROOT, 'core', 'test_slab1_seam.py'), run_name='__main__')
except SystemExit as e:
    rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
total = time.time() - t0
print('SEAM COST: whole-grid extract %d calls %.1f s | slabbed %d calls %.1f s | everything else %.1f s | total %.1f s'
      % (N['extract'], T['extract'], N['slabs'], T['slabs'], total - T['extract'] - T['slabs'], total))
sys.exit(rc)
