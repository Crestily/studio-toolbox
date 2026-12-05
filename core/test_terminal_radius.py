"""Pin for engine/graph.terminal_radius: a walk or growth chain that terminated early is invisible as a shape and obvious as a
ratio. The tree agent's blunt stub was one leaf at 0.329 m on a 0.454 m trunk (ratio 0.725); the check is what found it."""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')]
import graph as G

ok = True
def chk(name, cond, extra=''):
    global ok
    print(('PASS ' if cond else 'FAIL ') + name + (' ' + str(extra) if extra else ''))
    ok = ok and bool(cond)

def tree(leaf_r):
    g = G.Graph()
    t = g.add('trunk', 'seg', (0, 0, 0), (0, 0, 0.454), r0=0.454, r1=0.454)
    g.add('stub', 'seg', (0, 0, 0.454), (0, 0, 0.1), r0=leaf_r, r1=leaf_r, parent=t.id, rel='branch')
    return g

r = G.terminal_radius(tree(0.329))          # the measured case
chk('the blunt stub FAILS', r['verdict'].startswith('FAIL'), r['verdict'][:70])
chk('the offender carries its radius, its parent radius, the ratio and the coordinate',
    r['offenders'] and abs(r['offenders'][0]['radius'] - 0.329) < 1e-12 and abs(r['offenders'][0]['parent_radius'] - 0.454) < 1e-12
    and abs(r['offenders'][0]['ratio'] - 0.329 / 0.454) < 1e-9 and r['offenders'][0]['at'] == [0.0, 0.0, 0.454], r['offenders'][0])
chk('the report line names all four', 'radius 0.329' in G.report_terminal(r) and 'ratio 0.725' in G.report_terminal(r), G.report_terminal(r)[:80])

chk('a tapering leaf PASSES', G.terminal_radius(tree(0.1))['verdict'].startswith('PASS'), G.terminal_radius(tree(0.1))['verdict'])
chk('the fraction is a declared threshold, not a constant', G.terminal_radius(tree(0.329), frac=0.8)['verdict'].startswith('PASS'))
chk('an absolute threshold can accept a thin leaf whatever its ratio',
    G.terminal_radius(tree(0.329), frac=0.1, abs_max=0.4)['verdict'].startswith('PASS'))

g = G.Graph(); g.add('solo', 'seg', (0, 0, 0), (0, 0, 1), r0=0.5, r1=0.5)
chk('a structure with no leaves says so and does not pass', G.terminal_radius(g)['verdict'].startswith('NO LEAVES FOUND'),
    G.terminal_radius(g)['verdict'])

# a chain of three: only the terminal one is a leaf, and the ratio is against ITS parent, not the trunk
g = G.Graph()
a = g.add('a', 'seg', (0, 0, 0), (0, 0, 1), r0=1.0, r1=1.0)
b = g.add('b', 'seg', (0, 0, 1), (0, 0, 1), r0=0.5, r1=0.5, parent=a.id, rel='connect')
c = g.add('c', 'seg', (0, 0, 2), (0, 0, 1), r0=0.45, r1=0.45, parent=b.id, rel='connect')
rr = G.terminal_radius(g)
chk('only the end of a chain is a leaf', rr['leaves'] == 1, rr['leaves'])
chk('the ratio is against the leaf\'s own parent', rr['verdict'].startswith('FAIL') and abs(rr['worst']['parent_radius'] - 0.5) < 1e-12,
    rr['worst'])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
