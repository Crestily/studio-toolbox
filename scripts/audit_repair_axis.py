"""Per-scene audit of the repair axis (main, 6:07 PM): every boolean scene in this tree run through BOTH paths, one line per scene:
faces, volume, defects, and - when the repair is on - its face delta and volume delta. The axis is part of the build's identity: a mesh
measured with REPAIR_ON_DEFECT False is not comparable with one measured with it True, so every number published for a scene carries the
flag it was measured under.

Run: python3 scripts/audit_repair_axis.py
"""
import os, sys, time, warnings
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core'))
import numpy as np
import bool1 as B
warnings.simplefilter('ignore')
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
DATA = os.path.join(ROOT, 'tests', 'data')

def _npz(n):
    return np.load(os.path.join(DATA, n))

def stack_pair():
    import importlib.util
    spec = importlib.util.spec_from_file_location('st', os.path.join(ROOT, 'core', 'test_bool1_stack.py'))
    st = importlib.util.module_from_spec(spec); spec.loader.exec_module(st)
    st.NU, st.NV, st.LIFT = 64, 18, 1.6
    _, grids = st.build_row()
    m = [st.solid(P, np.full(P.shape[:2], st.TH)) for P, U, V in grids]
    return B.union(m[0], m[1], allow_defect=True)

def eagle_pair(k0, k1):
    d = _npz('bool1_eagle_cross_blades4.npz')
    return B.union((d['v%d' % k0], d['f%d' % k0]), (d['v%d' % k1], d['f%d' % k1]), allow_defect=True)

def fin_pair():
    d = _npz('bool1_fin_64x18_blades78.npz')
    return B.union((d['av'], d['af']), (d['bv'], d['bf']), allow_defect=True)

def hollow_cut():
    d = _npz('bool1_hollow_then_cut.npz')
    return B.subtract((d['A_V'], d['A_F']), (d['B_V'], d['B_F']), allow_defect=True)

SCENES = [
    ('pair union, 64x18 lift 1.6 (blades 0,1)', stack_pair),
    ('eagle four-blade, pair A (blades 0,1)', lambda: eagle_pair(0, 1)),
    ('eagle four-blade, pair B (blades 2,3)', lambda: eagle_pair(2, 3)),
    ('fin pair, 64x18 blades78', fin_pair),
    ('hollow then cut (subtract)', hollow_cut),
]

def one(fn, repair):
    B.REPAIR_ON_DEFECT = repair
    B.LAST.clear()
    t = time.time()
    try:
        M = fn()
    except Exception as e:
        return dict(err='%s: %s' % (type(e).__name__, str(e)[:90]), t=time.time() - t)
    c = B.check(M)
    return dict(faces=len(M[1]), vol=B.volume(M), nm=c['nonmanifold_edges'], flip=c['flipped_edges'], bnd=c['boundary_edges'],
                repair=B.LAST.get('repair'), t=time.time() - t)

print('%-42s %-8s %7s %-22s %5s %5s %5s %s' % ('scene', 'repair', 'faces', 'volume', 'nm', 'flip', 'bnd', 'note'))
for name, fn in SCENES:
    off = one(fn, False); on = one(fn, True)
    for tag, r in (('off', off), ('on', on)):
        if 'err' in r:
            print('%-42s %-8s RAISED %s' % (name, tag, r['err'])); continue
        print('%-42s %-8s %7d %-22.12e %5d %5d %5d %s' % (name, tag, r['faces'], r['vol'], r['nm'], r['flip'], r['bnd'],
              ('repair %+d faces, |dV| %.2e rel' % (r['repair']['faces'], r['repair']['rel'])) if r.get('repair') else 'no repair applied'))
    if 'err' not in off and 'err' not in on:
        dv = abs(on['vol'] - off['vol']) / max(abs(off['vol']), 1e-300)
        print('%-42s DELTA    %+7d faces, |dV| %.3e relative, repair finished: %s' % ('', on['faces'] - off['faces'], dv,
              'yes' if (on['nm'] == 0 and on['flip'] == 0 and on['bnd'] == 0) else 'NO (%d/%d/%d)' % (on['nm'], on['flip'], on['bnd'])))
