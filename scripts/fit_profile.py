# Fit the profile automatically: the goals are numbers in the target file, the parameters are numbers in
# the same file, and a coordinate search moves them until the measured profile meets the goals.
# python3 scripts/fit_profile.py [SCENE.py] [--target PATH] [--rounds N] [--write]
import sys, os, json, importlib.util
import numpy as np
sys.path[:0] = ['/downloads/core', '/downloads/subjects', '/downloads/scenes', '/downloads']
os.chdir('/downloads')
from core22 import numeric_params, goal_error, coordinate_fit

args = sys.argv[1:]
SP = '/downloads/scenes/skull.py'
if args and not args[0].startswith('--'):
    SP = args.pop(0)
ROUNDS = 4; WRITE = False; TP = None
while args:
    a = args.pop(0)
    if a == '--rounds': ROUNDS = int(args.pop(0))
    elif a == '--write': WRITE = True
    elif a == '--target': TP = args.pop(0)
os.environ.setdefault('STAGE', 'skull')
spec = importlib.util.spec_from_file_location('fit_scene', SP); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
TP = TP or getattr(M, 'TARGET_PATH')
T = json.load(open(TP))
GOALS = T['profile']; SPECS = T['fit']


def table(rows, label):
    print(label)
    print('  %-7s %9s %9s %9s %9s' % ('z mm', 'front', 'want', 'back', 'want'))
    for z, wf, f, wb, b, e in rows:
        print('  %-7.0f %9.1f %9s %9.1f %9s' % (z * 1000, f * 1000, ('%.1f' % (wf * 1000)) if wf is not None else '-',
                                                b * 1000, ('%.1f' % (wb * 1000)) if wb is not None else '-'))


params = numeric_params(T, SPECS)
cost = lambda: goal_error(M.rebuild(T), GOALS)[0]
e0, rows0 = goal_error(M.rebuild(T), GOALS)
table(rows0, 'before  (mm)')
print('  error %.3f mm^2' % (e0 * 1e6))
best, hist = coordinate_fit(cost, params, rounds=ROUNDS)
e1, rows1 = goal_error(M.rebuild(T), GOALS)
table(rows1, 'after  (mm)')
print('  error %.3f mm^2' % (e1 * 1e6))
print('  fitted:', {p['path']: round(p['get'](), 4) for p in params})
if WRITE:
    json.dump(T, open(TP, 'w'), indent=1)
    print('  wrote', TP)
