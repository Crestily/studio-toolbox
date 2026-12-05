"""deskchair_assemble: union the chair's parts stage by stage, a check after every step. Reads /tmp/chair_parts.pkl (written by
deskchair_build.py); STAGE = arms | base | top | all. Results cached in /tmp/chair_<stage>.pkl."""
import os, sys, time, pickle
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, bool1
d = pickle.load(open('/tmp/chair_parts.pkl', 'rb')); parts = d['parts']
stage = sys.argv[1]

OFFS = [(0, 0, 0), (0.21, 0.13, 0.37), (-0.17, 0.29, -0.11), (0.07, -0.23, 0.19), (0.31, 0.05, -0.27), (-0.13, -0.31, 0.23)]
WORKAROUND = []   # every operand that had to be moved (mm) before bool1 returned a valid solid: a capability defect, not a modelling choice


def step(name, acc, m):
    t = time.time(); u = None
    for k, o in enumerate(OFFS):
        mm = m if k == 0 else (np.asarray(m[0]) + np.asarray(o), m[1])
        try:
            u = bool1.union(acc, mm)
            if k:
                WORKAROUND.append((name, k, o)); print('WORKAROUND %s: attempt %d, operand moved by %s mm after %d refused attempts' % (name, k + 1, o, k), flush=True)
            break
        except bool1.OutputError as e:
            print('REFUSED %s attempt %d: %s' % (name, k + 1, str(e)[:110]), flush=True)
    if u is None:
        raise RuntimeError('union %s refused at every attempt' % name)
    c = bool1.check(u)
    print('%-14s +%-8s %5.1fs tris %6d vol %12.1f closed %s bnd %d nm %d flip %d' % (name, '', time.time() - t, len(u[1]), c['volume'], c['closed'], c['boundary_edges'], c['nonmanifold_edges'], c['flipped_edges']), flush=True)
    return u

if stage == 'casters':
    out = []
    for i, g in enumerate(parts['arms']):
        acc = g[1]
        for j, m in enumerate(g[2:]):
            acc = step('caster%d.%d' % (i, j + 1), acc, m)
        out.append(acc)
    pickle.dump(out, open('/tmp/chair_casters.pkl', 'wb'))
elif stage == 'arms':
    arms = []
    for i, g in enumerate(parts['arms']):
        acc = g[0]
        for j, m in enumerate(g[1:]):
            acc = step('arm%d.%d' % (i, j + 1), acc, m)
        arms.append(acc)
    pickle.dump(arms, open('/tmp/chair_arms.pkl', 'wb'))
elif stage == 'base':
    arms = [g[0] for g in parts['arms']]; cas = pickle.load(open('/tmp/chair_casters.pkl', 'rb'))
    prog = '/tmp/chair_base_prog.pkl'
    done, acc = (pickle.load(open(prog, 'rb')) if os.path.exists(prog) else (0, parts['hub']))
    t0 = time.time()
    for i, a in enumerate(arms):
        if i < done:
            continue
        if time.time() - t0 > 60:
            print('PAUSE at arm', i); sys.exit(3)
        acc = step('hub+arm%d' % i, acc, a); acc = step('+caster%d' % i, acc, cas[i]); pickle.dump((i + 1, acc), open(prog, 'wb'))
    acc = step('+column', acc, parts['column'])
    pickle.dump(acc, open('/tmp/chair_base.pkl', 'wb'))
    print('WORKAROUNDS', WORKAROUND)
elif stage == 'top':
    acc = parts['mech']
    acc = step('mech+spine', acc, parts['spine'])
    acc = step('+back', acc, parts['back'])
    acc = step('+seat', acc, parts['seat'])
    pickle.dump(acc, open('/tmp/chair_top.pkl', 'wb'))
elif stage == 'all':
    base = pickle.load(open('/tmp/chair_base.pkl', 'rb')); top = pickle.load(open('/tmp/chair_top.pkl', 'rb'))
    acc = step('base+top', base, top)
    pickle.dump(acc, open('/tmp/chair_all.pkl', 'wb'))
