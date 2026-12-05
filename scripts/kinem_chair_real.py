#!/usr/bin/env python3
"""Run the chair-joint CCD claim on the chair lane's REAL parts.

usage: python3 scripts/kinem_chair_real.py DATA_DIR [TOL_M]      DATA_DIR holds spec.json and one npz (V, F) per part
Reads the chair lane's own spec.json (parts -> link, joints with origin_m / axis / range_m). Parts of one link are separate bodies
joined by fixed joints (they overlap by design), so only CROSS-LINK pairs are checked. TOL_M defaults to 1e-4 (0.1 mm), below the
chair's two 0.5 mm rest clearances: a margin above 0.5 mm would report contact at rest.
Prints: rest-pose gaps below 5 mm, then per motion either contacts (pair, first t) or the certificate.
"""
import sys, os, json, time
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import bool1, kinem1 as K

D = sys.argv[1]
TOL = float(sys.argv[2]) if len(sys.argv) > 2 else 1e-4
spec = json.load(open(os.path.join(D, 'spec.json')))
A = K.Assembly()
bad = False
rep = {}
for n, p in spec['parts'].items():
    z = np.load(os.path.join(D, n + '.npz'))
    M = (z['V'].astype(float), z['F'].astype(np.int64))
    c = bool1.check(M)
    if not (c['closed'] and c['manifold'] and c['volume'] > 0):
        print('OPEN BODY', n, c['verdict']); bad = True
    A.add_body(n, M)
    rep.setdefault(p['link'], n)
root_rep = rep[spec['root']]
# root first
order = [root_rep] + [n for n in spec['parts'] if n != root_rep]
A.root = root_rep
link_rep = rep
for n, p in spec['parts'].items():
    if n != link_rep[p['link']]:
        A._pending = getattr(A, '_pending', [])
J = {j['child']: j for j in spec['joints']}
# movable joints between link representatives
for j in spec['joints']:
    lo, hi = (j.get('range_m') or [None, None])
    A.add_joint(j['name'], link_rep[j['parent']], link_rep[j['child']], {'prismatic': 'prismatic', 'continuous': 'continuous', 'revolute': 'revolute'}[j['type']],
                j['origin_m'], j['axis'], lo, hi)
for n, p in spec['parts'].items():
    if n != link_rep[p['link']]:
        A.add_joint('fix_' + n, link_rep[p['link']], n, 'fixed')
A.check_connected()
print('bodies', len(A.bodies), 'dof', A.dof(), 'tol %g m' % TOL, flush=True)
mov = lambda b: frozenset(x for x in A.chain(b) if A.joints[x].kind != 'fixed')
names = list(A.bodies)
pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if mov(a) != mov(b)]
print('cross-link pairs', len(pairs), flush=True)
t0 = time.time()
rest = {}
if os.environ.get('SKIPREST'):
    print('rest pass: SKIPPED (SKIPREST is set) - no rest-gap result. This line is NOT a pass and the list below is NOT empty because the gaps are fine.', flush=True)
for a, b in ([] if os.environ.get('SKIPREST') else pairs):
    # BOTH directions: a one-way min|d| is a BOUND, because each direction can reach its closest point on a different grid.
    dab = K.tree_distance(A.tree(a), np.eye(4), A.tree(b), np.eye(4), rel=0.25)
    dba = K.tree_distance(A.tree(b), np.eye(4), A.tree(a), np.eye(4), rel=0.25)
    if min(dab, dba) < 8e-3:
        dab = K.tree_distance(A.tree(a), np.eye(4), A.tree(b), np.eye(4))
        dba = K.tree_distance(A.tree(b), np.eye(4), A.tree(a), np.eye(4))
    rest[(a, b)] = (dab, dba)
if not os.environ.get('SKIPREST'):
    low = sorted((min(v), p) for p, v in rest.items() if min(v) < 5e-3)
    rows = []
    for d, (a, b) in low:
        dab, dba = rest[(a, b)]
        agree = abs(dab - dba) <= 1e-9
        rows.append('%s<->%s %.3f mm (a->b %.3f, b->a %.3f, %s)' % (a, b, min(dab, dba) * 1e3, dab * 1e3, dba * 1e3, 'both directions agree = measured' if agree else 'directions differ = BOUND, true gap <= %.3f' % (min(dab, dba) * 1e3)))
    print('rest pass: RAN over %d pairs, both directions each - gaps < 5 mm: %d (%.1fs)' % (len(rest), len(rows), time.time() - t0), flush=True)
    for r in rows: print('   ' + r, flush=True)
TWO = 2 * np.pi
def seg(joint, base=None, n=4):
    return [dict(base or {}, **{joint: TWO * k / n}) for k in range(n + 1)]
motions = [('column travel 0 -> 0.1 m', [{}, {'column_travel': 0.1}]),
           ('seat swivel 360 deg, column at 0', seg('seat_swivel')),
           ('seat swivel 360 deg, column at 0.1', seg('seat_swivel', {'column_travel': 0.1}))]
for k in range(5):
    motions.append(('caster %d swivel 360' % k, seg('swivel%d' % k)))
    motions.append(('caster %d roll 360' % k, seg('roll%d' % k)))
def comb(joints, base=None, n=8):
    """COMBINED motion: every joint in `joints` turns its full 360 deg at the SAME time on each straight segment (n segments)."""
    return [dict(base or {}, **{j: TWO * k / n for j in joints}) for k in range(n + 1)]
for k in range(5):
    motions.append(('combined seat swivel + caster %d roll 360, column at 0.1' % k, comb(['seat_swivel', 'roll%d' % k], {'column_travel': 0.1})))
allj = ['seat_swivel'] + ['swivel%d' % k for k in range(5)] + ['roll%d' % k for k in range(5)]
motions.append(('combined EVERYTHING: column 0->0.1, seat swivel, 5 caster swivels, 5 rolls, all 360 at once',
                [dict({j: TWO * k / 8 for j in allj}, column_travel=0.1 * k / 8) for k in range(9)]))
only = os.environ.get('MOTIONS')
for label, path in motions:
    if only and only not in label:
        continue
    t = time.time()
    r = K.ccd_path(A, pairs, path, tol=TOL)
    hits = {p: (v['segment'], round(v['t_global'], 5)) for p, v in r.items() if v['hit']}
    it = sum(int(v.get('iterations', 0)) for v in r.values())
    zero = sum(1 for v in r.values() if int(v.get('iterations', 0)) == 0)
    prof = sum(1 for v in r.values() if v.get('certificate') == 'profile')
    print('%-40s %s  %s  iterations %d over %d pairs, %d pairs at 0 iterations (%d by profile bound, %d static/no motion) (%.1fs)' % (
        label, 'CONTACT' if hits else 'CLEAR (>= %g m certified)' % TOL, hits, it, len(r), zero, prof, zero - prof, time.time() - t), flush=True)
    bad = bad or bool(hits)
sys.exit(1 if bad else 0)
