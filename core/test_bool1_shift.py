"""The retry loop's nudge is DECLARED, and the boolean is deterministic.

A nudge moves the SECOND operand by 1e-5 x scene scale x attempt (at most 4e-5 x scale over four attempts) and is NOT undone, so
a result that came from one is the solid of the operand as passed in, MOVED. Before this pin that fact lived in stderr and in a
module-level LAST: a caller that read neither could not know its solid carried an undeclared shift. bool1.declared_shift() now
returns it unconditionally - zero when no nudge was taken, because a missing key reads as "no nudge" only to someone who knows
the key exists.

Determinism is pinned the way main asked for it: twice in one process (catches state leaking between calls) and in fresh
processes with different hash seeds (catches anything keyed to process state). Those are different failure modes.
"""
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1

PASS = []


def chk(name, ok, detail=''):
    print(('PASS  ' if ok else 'FAIL  ') + name + ('   ' + detail if detail else ''))
    PASS.append(bool(ok))


here = os.path.dirname(os.path.abspath(__file__))

cyl = bool1.cylinder((330.0, 0.0, 53.0), (330.0, 0.0, 84.0), 15.0, 28)
box = bool1.box((330.0, 5.0, 56.0), (22.0, 25.0, 4.0))
V, F = bool1.union(cyl, box)
sh = bool1.declared_shift()
chk('1 a clean union declares attempt 0 and magnitude 0',
    sh['attempt'] == 0 and sh['magnitude'] == 0.0 and sh['vector'] == [0.0, 0.0, 0.0], str(sh))
chk('2 the declared shift names the bound it is capped by', sh['retries'] == 4, 'retries = %d' % sh['retries'])

d = np.load(os.path.join(here, '..', 'tests', 'data', 'repro_hub_arm.npz'))
hub = (d['hubV'], d['hubF'])
arm = (d['armV'], d['armF'])


def once():
    try:
        bool1.union(hub, arm)
        return 'OK', bool1.declared_shift()
    except bool1.OutputError as e:
        s = str(e)
        i = s.find('boundary edges')
        return ('ERR:' + s[max(0, i - 12):i + 30], bool1.declared_shift())


r1 = once()
r2 = once()
chk('3 twice in one process: identical verdict and identical declared shift', r1[0] == r2[0] and r1[1] == r2[1],
    '%r vs %r' % (r1[0], r2[0]))
chk('4 the failing pair is refused with boundary edges named, and no shift is declared for a result that is not returned',
    r1[0].startswith('ERR') and 'boundary edges' in r1[0] and r1[1]['attempt'] == 0, r1[0][:90])

code = ('import sys,os; sys.path.insert(0,%r); import bool1, numpy as np;'
        'd=np.load(%r);'
        '\ntry:\n bool1.union((d["hubV"],d["hubF"]),(d["armV"],d["armF"])); print("OK")\n'
        'except bool1.OutputError as e:\n s=str(e); i=s.find("boundary edges"); print("ERR:"+s[max(0,i-12):i+30])\n'
        ) % (os.path.join(here), os.path.join(here, '..', 'tests', 'data', 'repro_hub_arm.npz'))
out = []
for seed in ('1', '2'):
    env = dict(os.environ, PYTHONHASHSEED=seed)
    p = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, env=env, timeout=120)
    out.append(p.stdout.strip().splitlines()[-1] if p.stdout.strip() else 'NO OUTPUT')
chk('5 fresh processes with PYTHONHASHSEED=1 and =2 give the same verdict as this process',
    out[0] == r1[0] and out[1] == r1[0], '%r / %r against %r' % (out[0][:60], out[1][:60], r1[0][:60]))

print('\nVERDICT: %d pass, %d failure(s)' % (sum(PASS), len(PASS) - sum(PASS)))
raise SystemExit(0 if all(PASS) else 1)
