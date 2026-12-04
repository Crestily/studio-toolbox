# Check that parts sit on each other the way the scene says they must.
# python3 scripts/check_parts.py scenes/fig_new.py
# The scene declares CONTACTS: list of dicts(a, b, at, radius, want='inside'|'outside', margin).
# For each, sample the surface of part a near the point and report the median distance to part b:
# inside means a's surface sits under b's surface by at least margin (no gap shows).
import sys, os, importlib.util
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
sp = sys.argv[1]
spec = importlib.util.spec_from_file_location('m', sp); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
O = {o.name: o for o in m.scene.objs}
rows = []
rng = np.random.RandomState(0)
for c in getattr(m, 'CONTACTS', []):
    a, b = c['a'], c['b']
    if a not in O or b not in O:
        rows.append((a, b, 'missing part', None, False)); continue
    ctr = np.asarray(c['at'], float); rad = float(c.get('radius', 0.06))
    P = ctr + rng.normal(0.0, rad * 0.5, (6000, 3))
    da = O[a].sdf(P); db = O[b].sdf(P)
    surf = np.abs(da) < 0.0025
    if surf.sum() < 25:
        rows.append((a, b, 'no surface of %s near the point' % a, None, False)); continue
    pick = c.get('pick', 'median')
    med = float(np.min(db[surf])) if pick == 'min' else float(np.median(db[surf]))
    want = c.get('want', 'inside'); mar = float(c.get('margin', 0.004))
    ok = (med <= -mar) if want == 'inside' else (med >= mar)
    rows.append((a, b, '%s %.1f mm %s' % ('under' if med < 0 else 'clear of', abs(med) * 1000.0, b), med, ok))
bad = 0
for a, b, note, v, ok in rows:
    if not ok: bad += 1
    print('%-9s vs %-9s  %-34s %s' % (a, b, note, 'pass' if ok else 'FAIL'))
print('%d of %d contacts pass' % (len(rows) - bad, len(rows)))
