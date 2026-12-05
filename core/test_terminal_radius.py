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

# THE ROOT IS NOT A LEAF, and neither is the trunk ending: the population is stated, and what left says why
g = G.Graph()
g.add('trunk', 'seg', (0, 0, 0), (0, 0, 0.454), r0=0.454, r1=0.454)          # root: parent -1, never a twig
r0 = G.terminal_radius(g)
chk('the root alone is no twig at all', r0['verdict'].startswith('NO LEAVES FOUND') and r0['terminal_total'] == 0, r0['verdict'])

g = G.Graph()
t = g.add('trunk', 'seg', (0, 0, 0), (0, 0, 0.2), r0=0.4, r1=0.3)
g.add('trunk', 'seg', (0, 0, 0.2), (0, 0, 0.454), r0=0.3, r1=0.454, parent=t.id, rel='connect')   # trunk ending
r1_ = G.terminal_radius(g)
chk('a terminal node tagged trunk is excluded as structure, not flagged',
    r1_['verdict'].startswith('NO TWIGS EXAMINED') and len(r1_['excluded']) == 1 and 'structure' in r1_['excluded'][0]['why'],
    r1_['verdict'])
chk('the exclusion is not a pass', 'not a pass' in r1_['verdict'], r1_['verdict'])
chk('the population line says what left and why', '0 terminal twigs examined out of 1' in r1_['population']
    and 'excluded as structure' in r1_['population'], r1_['population'])

# trunk_frac is declared, and at half the trunk it throws away the very case that produced the check: 0.329 is 0.72 of 0.454
r_half = G.terminal_radius(tree(0.329), trunk_frac=0.5)
chk('trunk_frac 0.5 excludes the measured blunt stub, and the population says so',
    r_half['verdict'].startswith('NO TWIGS EXAMINED') and '0.72 of the trunk' in r_half['population'], r_half['population'])
chk('at the default it stays in the population and fails', G.terminal_radius(tree(0.329))['verdict'].startswith('FAIL'))

# ONE-INTERNODE SHORT SHOOTS: the branching agent's tree has 942 of 1492 branches with a single node in the path. They are not
# twigs (no segment to measure) and they are NOT silently dropped, and they are NOT a defect: they are the spurs a crown is made
# of. The population line states the population fact and stays counted.
g = G.Graph()
t = g.add('trunk', 'seg', (0, 0, 0), (0, 0, 0.454), r0=0.454, r1=0.454)
g.add('stub', 'seg', (0, 0, 0.454), (0, 0, 0.1), r0=0.329, r1=0.329, parent=t.id, rel='branch')
for k in range(3):
    g.add('dead', 'seg', (0, 0, 0.3), (0, 0, 0.0), r0=0.01, r1=0.01, parent=t.id, rel='branch')
rz = G.terminal_radius(g)
chk('a one-internode short shoot is out of the radius population', rz['terminal_total'] == 4 and rz['examined'] == 1,
    (rz['terminal_total'], rz['examined']))
chk('and it is counted, not absorbed', rz['no_segment'] == 3, rz['no_segment'])
chk('the population line states the population fact and does not call it a defect',
    '3 terminal nodes are one-internode short shoots' in rz['population'] and 'Legitimate geometry, not a defect' in rz['population']
    and 'defect, not' not in rz['population'].replace('Legitimate geometry, not a defect', ''), rz['population'])
chk('the verdict carries it too, so it is on the line people read',
    'short shoots' in rz['verdict'] and rz['verdict'].startswith('FAIL'), rz['verdict'][:90])
chk('the real twig is still tested', rz['offenders'] and rz['offenders'][0]['id'] == 1, rz['offenders'])

gz = G.Graph()
t = gz.add('trunk', 'seg', (0, 0, 0), (0, 0, 0.454), r0=0.454, r1=0.454)
for k in range(5):
    gz.add('dead', 'seg', (0, 0, 0.3), (0, 0, 0.0), r0=0.01, r1=0.01, parent=t.id, rel='branch')
rz2 = G.terminal_radius(gz)
chk('a graph of only short shoots says nothing was checked and says why',
    rz2['verdict'].startswith('NO TWIGS EXAMINED') and '5 terminal nodes are one-internode short shoots' in rz2['verdict'],
    rz2['verdict'])

# a chain of three: only the terminal one is a leaf, and the ratio is against ITS parent, not the trunk
g = G.Graph()
a = g.add('a', 'seg', (0, 0, 0), (0, 0, 1), r0=1.0, r1=1.0)
b = g.add('b', 'seg', (0, 0, 1), (0, 0, 1), r0=0.5, r1=0.5, parent=a.id, rel='connect')
c = g.add('c', 'seg', (0, 0, 2), (0, 0, 1), r0=0.45, r1=0.45, parent=b.id, rel='connect')
rr = G.terminal_radius(g)
chk('only the end of a chain is a leaf', rr['leaves'] == 1, rr['leaves'])
chk('the ratio is against the leaf\'s own parent', rr['verdict'].startswith('FAIL') and abs(rr['worst']['parent_radius'] - 0.5) < 1e-12,
    rr['worst'])

# THE PARENT'S RADIUS IS TAKEN WHERE THE PARENT ENDS (r1), not where it starts: on a tapering parent the two differ by a factor
# and the verdict flips. Found by mutation: swapping r1 for r0 survived every other case in this pin.
g = G.Graph()
a = g.add('trunk', 'seg', (0, 0, 0), (0, 0, 1), r0=0.5, r1=0.2)
g.add('twig', 'seg', (0, 0, 1), (0, 0, 1.2), r0=0.15, r1=0.05, parent=a.id, rel='branch')
rt = G.terminal_radius(g)
chk('a twig at 0.75 of a tapering parent FAILS (against r1, not r0)', rt['verdict'].startswith('FAIL'), rt['verdict'][:80])
chk('the offender quotes the parent END radius', abs(rt['worst']['parent_radius'] - 0.2) < 1e-12, rt['worst'])
chk('against the parent start radius it would have passed, so this case is the one that separates them',
    rt['worst']['radius'] / 0.5 < 0.6, rt['worst']['radius'] / 0.5)

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
