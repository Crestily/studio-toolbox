#!/usr/bin/env python3
"""Run the chair-joint CCD checks (core/test_kinem1.py section F) on the REAL chair parts instead of the proxies.

usage: python3 scripts/kinem_chair.py SPEC.json
SPEC.json:
  {"tol": 0.001,
   "bodies": {"base": "parts_base.npz", "column": "parts_column.npz", ...},          # npz with V (n,3) and F (m,3), REST pose, metres
   "joints": [{"name": "height", "parent": "base", "child": "column", "kind": "prismatic", "origin": [0,0,0], "axis": [0,0,1], "lo": 0, "hi": 0.12},
              {"name": "seat_rot", "parent": "column", "child": "seat", "kind": "continuous", "origin": [0,0,0.54], "axis": [0,0,1]},
              {"name": "swivel0", ...}, {"name": "roll0", ...}],
   "motions": [{"label": "height travel", "path": [{}, {"height": 0.12}]},
               {"label": "seat 360", "path": [{"seat_rot": 0}, {"seat_rot": 1.5708}, {"seat_rot": 3.1416}, {"seat_rot": 4.7124}, {"seat_rot": 6.2832}]}]}
Every body must be a closed manifold (bool1.check). Every pair that can move relative to another is checked on every motion.
Prints per motion: contacts (pair, first t) or the certificate. Exit 1 on any contact or any open body.
"""
import sys, os, json
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'core'))
import bool1, kinem1 as K

spec = json.load(open(sys.argv[1]))
base = os.path.dirname(os.path.abspath(sys.argv[1]))
tol = spec.get('tol', 1e-3)
A = K.Assembly()
bad = False
for n, f in spec['bodies'].items():
    z = np.load(os.path.join(base, f))
    M = (z['V'].astype(float), z['F'].astype(np.int64))
    c = bool1.check(M)
    if not (c['closed'] and c['manifold']):
        print('OPEN BODY', n, c['verdict'], c['boundary_edges'], c['nonmanifold_edges'], c['flipped_edges']); bad = True
    A.add_body(n, M)
for j in spec['joints']:
    A.add_joint(j['name'], j['parent'], j['child'], j['kind'], j.get('origin', (0, 0, 0)), j.get('axis', (0, 0, 1)), j.get('lo'), j.get('hi'))
A.check_connected()
print('dof', A.dof(), 'free', A.free_joints())
names = list(A.bodies)
pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if set(A.chain(a)) ^ set(A.chain(b))]
for m in spec['motions']:
    r = K.ccd_path(A, pairs, m['path'], tol=tol)
    hits = {p: (v['segment'], round(v['t_global'], 5)) for p, v in r.items() if v['hit']}
    print(m['label'], 'CONTACT' if hits else 'CLEAR (certified gap >= %g m)' % tol, hits)
    bad = bad or bool(hits)
sys.exit(1 if bad else 0)
