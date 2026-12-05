"""Cost of the coverage path and the density floor on a real scene, against the current path.
usage: python3 scripts/subpixel_profile.py <scene module> [W H] [ss] [budget]
Prints wall seconds and point counts per configuration at ONE framing."""
import os, sys, time, importlib
sys.path[:0] = ['/tmp/studio-toolbox/scenes', '/tmp/studio-toolbox/core', '/tmp/studio-toolbox/subjects']
import numpy as np, shade1
mod = sys.argv[1] if len(sys.argv) > 1 else 'shade1_tree'
W = int(sys.argv[2]) if len(sys.argv) > 2 else 480
H = int(sys.argv[3]) if len(sys.argv) > 3 else 600
SS = int(sys.argv[4]) if len(sys.argv) > 4 else 1
BUD = int(sys.argv[5]) if len(sys.argv) > 5 else 1_200_000
DENS = 0.0005
t0=time.time(); S = importlib.import_module(mod); print('PROF %s scene built in %.1f s, %d parts' % (mod, time.time()-t0, len(S.PARTS)), flush=True)
kw = dict(S.ENV); kw.update(dict(ss=SS, lights=S.LIGHTS, exposure=S.EXPOSURE, point_budget=BUD, bloom=0.0))
def run(cov, dens):
    shade1.LAST_ALLOCATION.clear() if hasattr(shade1, 'LAST_ALLOCATION') else None
    t = time.time()
    shade1.render_parts(S.PARTS, S.CAM, W, H, subpixel_coverage=cov, min_density_m=(DENS if dens else None), **kw)
    print('   done %s' % name, flush=True)
    dt = time.time() - t
    pts = sum(r.get('points', 0) for r in getattr(shade1, 'LAST_ALLOCATION', []) or [])
    return dt, pts
for cov, dens, name in ((False, False, 'current'), (True, False, 'coverage'), (False, True, 'density'), (True, True, 'both')):
    try:
        dt, pts = run(cov, dens)
        print('PROF %-14s %-9s %7.1f s  %9d points' % (mod, name, dt, pts))
    except Exception as e:
        print('PROF %-14s %-9s FAILED %s' % (mod, name, repr(e)[:160]))
