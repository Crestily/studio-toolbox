# Place a feature target between two landmark heights, and scale it to a width.
# The landmarks live in the head target's `proportions` block as ratios of head height, so a feature
# is never positioned by hand: the numbers say where its base, its top and its width sit.
# Every section is normalised to the explicit form (t, cu, cv, hu, hv) first, so the same code works
# whichever axis the body runs along.
# python3 scripts/fit_features.py [passes]
import sys, json
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
import core20
from core11 import *
from core20 import *
HEAD = form_target('targets/anime_head.json')
P = HEAD['proportions']
chin, H = float(P['chin']), float(P['H'])
LM = P['landmarks']
def z_of(name): return chin + float(LM[name]) * H
# which normalised key holds world y and world z, per body axis
MAP = {'z': ('cv', 't'), 'y': ('t', 'cv'), 'x': ('cu', 'cv')}
def normalise(T):
    ax = T.get('axis', 'z'); yk, zk = MAP[ax]
    for s in T['sections']:
        t = s.get('t', s.get('z')); cu = s.get('cu', s.get('cx', 0.0)); cv = s.get('cv', s.get('cy', 0.0))
        if 'hu' in s or 'hv' in s: hu, hv = s.get('hu', s.get('hv')), s.get('hv', s.get('hu'))
        else:
            w = s.get('w', s.get('d')); d = s.get('d', s.get('w')); h = s.get('h', s.get('w'))
            hu, hv = (d, w) if ax == 'z' else ((w, h) if ax == 'x' else (d, h))
        s.clear(); s.update(t=t, cu=cu, cv=cv, hu=hu, hv=hv)
    return T
def bounds(T, step=0.0012):
    a = np.asarray(T['start']['lo'], float); b = np.asarray(T['start']['hi'], float)
    n = np.maximum(((b - a) / step).astype(int) + 1, 3)
    G = np.stack(np.meshgrid(*[np.linspace(a[i], b[i], n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3)
    v = G[form_solid(G, T) < 0]
    return None if len(v) == 0 else (v.min(0), v.max(0))
def apply(T, ay, by, az, bz):
    ax = T.get('axis', 'z'); yk, zk = MAP[ax]
    yh, zh = {'z': ('hv', None), 'y': (None, 'hv'), 'x': ('hu', 'hv')}[ax]
    for s in T['sections']:
        s[yk] = ay + by * s[yk]; s[zk] = az + bz * s[zk]
        if yh: s[yh] = s[yh] * by
        if zh: s[zh] = s[zh] * bz
    for op in T.get('brush', []):
        if op.get('at'): op['at'] = [op['at'][0], ay + by * op['at'][1], az + bz * op['at'][2]]
        if op.get('pts'): op['pts'] = [[q[0], ay + by * q[1], az + bz * q[2]] for q in op['pts']]
        if op.get('size'):
            s2 = list(op['size'])
            if len(s2) > 1: s2[1] = s2[1] * bz
            op['size'] = s2
    for pt in T.get('parts', []):
        pt['at'] = [pt['at'][0], ay + by * pt['at'][1], az + bz * pt['at'][2]]
        if pt.get('to'): pt['to'] = [pt['to'][0], ay + by * pt['to'][1], az + bz * pt['to'][2]]
    lo = T['start']['lo']; hi = T['start']['hi']
    T['start']['lo'] = [lo[0], ay + by * lo[1], az + bz * lo[2]]
    T['start']['hi'] = [hi[0], ay + by * hi[1], az + bz * hi[2]]
    return T
passes = int(sys.argv[1]) if len(sys.argv) > 1 else 2
for spec in P['features']:
    path = spec['target']
    for it in range(passes):
        core20._TARGETS.clear()
        T = normalise(json.loads(json.dumps(form_target(path))))
        b = bounds(T)
        if b is None:
            print('no solid in', path); break
        mn, mx = b
        if 'z0' in spec:
            tz0, tz1 = z_of(spec['z0']), z_of(spec['z1'])
        else:
            c = z_of(spec['centre']); half = float(LM[spec['h']]) * H / 2.0
            tz0, tz1 = c - half, c + half
        bz = (tz1 - tz0) / max(mx[2] - mn[2], 1e-9)
        az = tz0 - bz * mn[2]
        ay, by = 0.0, 1.0
        if spec.get('w'):
            want = float(LM[spec['w']]) * H; cur = mx[1] - mn[1]
            by = want / max(cur, 1e-9); ay = (mn[1] + mx[1]) / 2.0 * (1 - by)
        T = apply(T, ay, by, az, bz)
        json.dump(T, open(path, 'w'), indent=1)
        if it == passes - 1:
            core20._TARGETS.clear()
            b2 = bounds(T)
            print('%-26s z %.4f..%.4f (want %.4f..%.4f)  w %.4f (want %s)' % (
                path, b2[0][2], b2[1][2], tz0, tz1, b2[1][1] - b2[0][1],
                round(float(LM[spec['w']]) * H, 4) if spec.get('w') else '-'))
