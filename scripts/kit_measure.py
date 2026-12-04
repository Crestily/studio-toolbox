# Measure any target file with the kit itself, no scene needed.
# python3 scripts/kit_measure.py targets/shoe.json [rounds] [w,d,ball,...]
import sys, json
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
from core11 import *
from core20 import *
path = sys.argv[1]
rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 0
knob_names = (sys.argv[3].split(',') if len(sys.argv) > 3 else ['w', 'd'])
T = form_target(path)
lo = np.asarray(T['start']['lo'], float); hi = np.asarray(T['start']['hi'], float)
def block(P): return box(P, (lo + hi) / 2.0, (hi - lo) / 2.0, float(T['start'].get('r', 0.004)))
build = lambda kn: (lambda P: form_solid(P, T, kn, block))
knobs = {k: 1.0 for k in knob_names}
knobs.update({k: float(v) for k, v in (T.get('knobs') or {}).items() if k in knobs})
def show(rows, kn):
    print('  %-12s %8s %8s %8s' % ('name', 'got', 'want', 'err'))
    for n, g, w, e in rows:
        print('  %-12s %8s %8s %8s' % (n, g, w, e))
    print('  knobs', {k: round(v, 4) for k, v in kn.items()})
if rounds:
    kn, err, rows, hist = solve(build, T, knobs, lo, hi, rounds=rounds)
    show(rows, kn)
    print('  error %.6f' % err)
    print(json.dumps({k: round(v, 4) for k, v in kn.items()}))
else:
    show(*[(lambda g: ([ (q['name'], None if g.get(q['name']) is None else round(g[q['name']],4),
                          q.get('want'), None if g.get(q['name']) is None or 'want' not in q else round(g[q['name']]-float(q['want']),4))
                        for q in T['measure']], knobs))(measure(build(knobs), T, lo, hi))][0])
