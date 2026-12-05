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

# MAIN'S AUDIT-SCOPE LAW (6:54 PM): a change validated on the scenes in the audit is validated on the audit and on nothing else. Two
# bodies in this tree were outside it and both were carrying defects the audit could not see: the spiral stair, which builds with the
# repair on and refuses with it off, and the perm test's own operand, which is an invalid solid at every commit and gets 960 boundary
# edges from a flag the audit never ran. Both are scenes now, and both report their boundary count AND the first bad edge.
def spiral_stair():
    import importlib.util
    spec = importlib.util.spec_from_file_location('ss', os.path.join(ROOT, 'scenes', 'stair_spiral.py'))
    ss = importlib.util.module_from_spec(spec); spec.loader.exec_module(ss)
    M = ss.build('coarse', cache_dir='/tmp/audit_nocache_%d' % os.getpid())
    return M if (isinstance(M, tuple) and len(M) == 2) else M[0]

def perm_operand():
    import importlib.util
    spec = importlib.util.spec_from_file_location('st', os.path.join(ROOT, 'core', 'test_bool1_stack.py'))
    st = importlib.util.module_from_spec(spec); spec.loader.exec_module(st)
    st.NU, st.NV, st.LIFT = 28, 10, 1.6
    _, grids = st.build_row()
    ms = [st.solid(P, np.full(P.shape[:2], st.TH)) for P, U, V in grids][:3]
    return B.union(ms[0], ms[1], allow_defect=True)

def hollow_into_union():
    # A HOLLOW BODY ENTERING A BOOLEAN (main, 7:08 PM). No scene in this audit had one, so this defect had no row: _bool_once opens with
    # orient() on both operands, and orient() flips every shell whose own signed volume is negative, so a cavity surface is turned outward
    # at the door of every boolean. Closed form: 20-cube minus 14-cube = 5256, plus an 8-cube inside the cavity = 5768 in 144 faces.
    # Measured 7:08 PM: 96 faces, volume 10744.0000, 0 nm / 0 flip / 0 boundary - the 8-cube dropped and the cavity counted as material.
    # A VALID-LOOKING SOLID THAT IS WRONG BY 4976 OF VOLUME. This row must read 5768 / 144 when orient() is fixed; until then it is a
    # pinned wrong number with its expected value beside it, which is the only honest way to put a known bug in a baseline.
    o = B.box(center=(0, 0, 0), size=(20, 20, 20), div=(2, 2, 2))
    c1 = B.box(center=(0, 0, 0), size=(14, 14, 14), div=(2, 2, 2))
    s3 = B.box(center=(0, 0, 0), size=(8, 8, 8), div=(2, 2, 2))
    return B.union(B.subtract(o, c1, allow_defect=True), s3, allow_defect=True)

def shade1_building():
    # A REAL SCENE THAT FAILS IN THE WILD (main, 7:21 PM). The buildings scene reached through scenes/shade1_building.py dies inside
    # union_many at level 7 with a hole out, and the only reason nobody noticed is a cache key broad enough to serve a stale mesh.
    # KNOWN BAD, AND THIS ROW RECORDS THE STATE ONLY - it carries no intention and no fix. Four columns, 7:14-7:21 PM, union_many
    # level 7, 1850 faces in: origin/main 66e67e5 0 nm / 0 flip / 21 bnd / 5395 faces out; d84a124 0 / 4 / 66 / 5384; HEAD bb2389d
    # 0 / 0 / 27 / 5389; HEAD with RESTORE_REFUSED on 0 / 0 / 78 / 5380. First bad edge at (-3.71, -18.2, 63.4) in three of the four.
    # THE COORDINATE IS TREE-SPECIFIC: 39bfc0d alone puts the first bad edge at (-11.305266, -17.245808, 52.485714) and the pushed tip
    # puts it at (-3.71, -17.70, 61.63) - the duplicate-separation change MOVED the hole rather than adding edges to the same one, so a fix
    # written at a coordinate taken from another tree fixes nothing and reports success.
    # STANDING INSTRUCTION, not a note: the six extra edges are the classification channel's OFF state still costing seven per commit in
    # that area (39bfc0d +7, 43dc296 +7). RE-MEASURE THIS ROW AFTER ANY FUTURE CLASSIFICATION WORK - a third commit there could cost
    # another seven and nobody would know unless the number is taken each time.
    for _p in (os.path.join(ROOT, 'subjects'), os.path.join(ROOT, 'scenes')):
        if _p not in sys.path: sys.path.insert(0, _p)
    import bldg1
    name, (v, f) = max(bldg1.MESHES.items(), key=lambda kv: len(kv[1][1]))
    return (np.asarray(v, float), np.asarray(f, np.int64))

def _first_bad(M):
    from collections import defaultdict
    V, F = M
    em = defaultdict(int)
    for f in F:
        for a, b in ((int(f[0]), int(f[1])), (int(f[1]), int(f[2])), (int(f[2]), int(f[0]))):
            em[(min(a, b), max(a, b))] += 1
    for e, n in em.items():
        if n != 2:
            return 'first bad edge %s (degree %d)' % (np.round(V[e[0]], 6).tolist(), n)
    return 'no bad edge'

SCENES = [
    ('pair union, 64x18 lift 1.6 (blades 0,1)', stack_pair),
    ('eagle four-blade, pair A (blades 0,1)', lambda: eagle_pair(0, 1)),
    ('eagle four-blade, pair B (blades 2,3)', lambda: eagle_pair(2, 3)),
    ('fin pair, 64x18 blades78', fin_pair),
    ('hollow then cut (subtract)', hollow_cut),
    ('spiral stair, coarse build (in the tree, was outside the audit)', spiral_stair),
    ('perm operand A, 28x10 stack union(0,1) (in the tree, was outside the audit)', perm_operand),
    ('hollow shell into a union with an interior solid (EXPECTED 5768 in 144 faces)', hollow_into_union),
    ('shade1_building largest part (KNOWN BAD: union_many level 7, 21-78 bnd depending on tree, 4 columns in the code comment)', shade1_building),
]

def one(fn, repair):
    B.REPAIR_ON_DEFECT = repair
    B.LAST.clear()
    t = time.time()
    try:
        M = fn()
    except Exception as e:
        return dict(err='%s: %s' % (type(e).__name__, str(e)[:320]), t=time.time() - t)
    c = B.check(M)
    rep = B.LAST.get('repair')
    raw = (rep['before'] if rep else (c['nonmanifold_edges'], c['flipped_edges'], c['boundary_edges']))
    rawf = (len(M[1]) - rep['faces']) if rep else len(M[1])
    bad = _first_bad(M) if (c['nonmanifold_edges'] or c['flipped_edges'] or c['boundary_edges']) else ''
    return dict(faces=len(M[1]), vol=B.volume(M), nm=c['nonmanifold_edges'], flip=c['flipped_edges'], bnd=c['boundary_edges'],
                raw_nm=raw[0], raw_flip=raw[1], raw_bnd=raw[2], raw_faces=rawf,
                repair=rep, bad=bad, t=time.time() - t)


# A CUT-OFF RUN MUST ANSWER WHERE IT DIED (main, 6:31 PM). The wrapper arms SIGALRM and, on the alarm, prints the scene and the counters
# as they stand, so 112 seconds produces a measurement instead of an absence. --from/--to make the audit resumable in slices rather than
# restartable from zero, and every line is flushed so a cut-off run leaves its completed rows behind.
import argparse, signal, json
_ap = argparse.ArgumentParser()
_ap.add_argument('--from', dest='i0', type=int, default=0)
_ap.add_argument('--to', dest='i1', type=int, default=len(SCENES))
_ap.add_argument('--repair', dest='rep', default='both', choices=['off', 'on', 'both'])
_ap.add_argument('--alarm', dest='alarm', type=int, default=100)
_ap.add_argument('--write-baseline', dest='wbase', action='store_true')
_ap.add_argument('--contain', dest='contain', default='material', choices=['material', 'closure'],
                 help='which containment oracle _classify uses: inside() with its own material control, or the orientation-free count')
_ARGS = _ap.parse_args()
_CUR = {'scene': None, 'tag': None, 't0': time.time()}
B.CONTAIN_ORACLE = _ARGS.contain

def _on_alarm(signum, frame):
    print('LAST: alarm after %ds in scene %r repair=%r; LAST counters %s'
          % (_ARGS.alarm, _CUR['scene'], _CUR['tag'], json.dumps({k: (v if not isinstance(v, dict) else v) for k, v in B.LAST.items() if k in
             ('op', 'tris', 'pieces', 'pairs', 't_broad', 't_split', 't_classify', 't_total', 'retries', 'inside_unresolved')}, default=str)),
          flush=True)
    raise SystemExit(3)

signal.signal(signal.SIGALRM, _on_alarm)
signal.alarm(_ARGS.alarm)

# THE AUDIT WAS GREEN ON A 1768-BOUNDARY BODY (main, 7:01 PM). It printed the boundary count and the repair then removed it, so a body
# with 1768 holes read as a row like any other and every "the audit is unchanged" tonight was a statement about POST-REPAIR counts.
# A repaired count can never be the number a regression is judged on. So every line now prints RAW (the build's own counts, before any
# repair) beside POST (what the repair left), and the RAW column is compared against scripts/audit_baseline.json and any scene whose raw
# counts moved is NAMED. --write-baseline records the current raw column.
#
# WORKED EXAMPLE, the reason this exists: the audit's own pair union printed 1768 boundary edges in its raw column and 0 after the
# repair, with RESTORE_REFUSED on, and read as a clean row. With the flag off the same build carries 51. Same scene, same audit, one
# flag, and the audit was green on both - because it never compared its raw column to anything. That is the worked example; the row
# below is 51 now and 1768 is what it was at 6:59 PM with the flag on.
#
# NEW LAW (main, 7:01 PM): A FIX THAT RESTORES THE APPEARANCE OF A REFUSED OPERATION HIDES THE REFUSAL. If a split is refused the face
# must stay missing, because the missing face is the evidence. It is the exact opposite of "a refusal that deletes the thing it declined
# to fix is not a refusal", and both are the same mistake: making the surface look right instead of making the state true.
import json as _json
BASE_PATH = os.path.join(ROOT, 'scripts', 'audit_baseline.json')
try:
    _BASE = _json.load(open(BASE_PATH))
except Exception:
    _BASE = {}
_RAWSEEN = {}
print('%-42s %-6s %8s %6s %6s %6s | %8s %6s %6s %6s | %s' % ('scene', 'repair', 'RAWfaces', 'nm', 'flip', 'bnd', 'POSTfaces', 'nm', 'flip', 'bnd', 'note'), flush=True)
for _i, (name, fn) in enumerate(SCENES):
    if _i < _ARGS.i0 or _i >= _ARGS.i1: continue
    tags = [('off', False), ('on', True)] if _ARGS.rep == 'both' else [(('on' if _ARGS.rep == 'on' else 'off'), _ARGS.rep == 'on')]
    _CUR['scene'] = name
    rows = {}
    for tag, rep in tags:
        _CUR['tag'] = tag
        r = one(fn, rep); rows[tag] = r
        if 'err' in r:
            print('%-42s %-6s RAISED %s' % (name, tag, r['err']), flush=True); continue
        _b = _BASE.get(name)
        _now = [r['raw_faces'], r['raw_nm'], r['raw_flip'], r['raw_bnd']]
        if _b is None:
            _cmp = 'no baseline'
        elif list(_b) == _now:
            _cmp = 'raw same as baseline'
        else:
            _cmp = 'MOVED raw %s -> %s' % (_b, _now)
        print('%-42s %-6s %8d %6d %6d %6d | %8d %6d %6d %6d | %s %s' % (name, tag, r['raw_faces'], r['raw_nm'], r['raw_flip'], r['raw_bnd'],
              r['faces'], r['nm'], r['flip'], r['bnd'],
              ('repair %+d faces, |dV| %.2e rel' % (r['repair']['faces'], r['repair']['rel'])) if r.get('repair') else 'no repair applied',
              _cmp), flush=True)
        if tag == 'on' or _ARGS.rep == 'off':
            _RAWSEEN[name] = _now
    if 'off' in rows and 'on' in rows and 'err' not in rows['off'] and 'err' not in rows['on']:
        off, on = rows['off'], rows['on']
        dv = abs(on['vol'] - off['vol']) / max(abs(off['vol']), 1e-300)
        print('%-42s DELTA    %+7d faces, |dV| %.3e relative, repair finished: %s' % ('', on['faces'] - off['faces'], dv,
              'yes' if (on['nm'] == 0 and on['flip'] == 0 and on['bnd'] == 0) else 'NO (%d/%d/%d)' % (on['nm'], on['flip'], on['bnd'])), flush=True)
signal.alarm(0)
print('DONE: scenes %d..%d audited' % (_ARGS.i0, min(_ARGS.i1, len(SCENES))), flush=True)

if _ARGS.wbase:
    # MERGE, never overwrite: a slice run must not delete the rows it did not run. A baseline that shrinks is a baseline that stopped
    # being the list of what can break silently.
    _merged = dict(_BASE); _merged.update(_RAWSEEN)
    _json.dump(_merged, open(BASE_PATH, 'w'), indent=1, sort_keys=True)
    print('baseline written: %d scenes in this slice, %d total -> %s' % (len(_RAWSEEN), len(_merged), BASE_PATH), flush=True)
