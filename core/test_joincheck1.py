"""Pinned: core/joincheck1 (fields) and core/joincheck_mesh1 (meshes) keep their THREE VERDICTS on analytic anchors, in both directions.
A future edit that turns SEPARATED into UNRESOLVED, UNRESOLVED into CROSSING or SEPARATED, or a graze into SEPARATED is a red, not a shrug.
The UNRESOLVED graze (overlap 0.2 mm, flips 0/0/6) is asserted SPECIFICALLY: it is the verdict the classifier invents when the geometry
is neither separated nor resolved, and it must stay UNRESOLVED (never 'separated', never 'crossing'). Values are asserted as values:
flip counts exact, angles within 0.1 deg of the recorded reading (analytic truth in the note), distances within 0.01 mm."""
import sys, math
import numpy as np
sys.path[:0] = ['core', '.']
import joincheck1 as J
import joincheck_mesh1 as M
ok = True
def chk(name, cond, note=''):
    global ok; ok &= bool(cond); print(('PASS ' if cond else 'FAIL ') + name, note)

r = 0.05
BAND, GR = (-0.02, 0.02, -0.06, 0.06), [0.004, 0.002, 0.001]
D43 = r * math.sqrt(2 * (1 - 0.7295))
# name, D, verdict, flips per level, exact nu (analytic) or None
CASES = [('separated gap 20 mm', 0.12, 'SEPARATED', [0, 0, 0], None),
         ('graze overlap 0.2 mm (UNRESOLVED, specifically)', 0.0998, 'UNRESOLVED', [0, 0, 6], 172.75),
         ('graze overlap 1 mm', 0.099, 'CROSSING', [0, 6, 18], 163.78),
         ('crossing nu 43.2 (jaw-like)', D43, 'CROSSING', [28, 71, 135], 43.16),
         ('crossing nu 90 (perpendicular)', math.sqrt(2) * r, 'CROSSING', [25, 59, 109], 90.0)]
for name, D, verdict, flips, nu in CASES:
    fa, fb = J.spheres(r, D)
    for tag, (x, y) in (('A->B', (fa, fb)), ('B->A', (fb, fa))):
        rows = J.join_report(x, y, BAND, GR, 0.1)
        v = J.classify(rows)[0]
        chk('%s %s verdict %s' % (name, tag, verdict), v == verdict, 'got %s flips %s' % (v, [q['flips'] for q in rows]))
        if tag == 'A->B':
            chk('%s flip counts %s exactly' % (name, flips), [q['flips'] for q in rows] == flips)
            if nu is not None:
                last = [q['nu'] for q in rows if q['nu'] is not None][-1]
                chk('%s finest nu %.2f (analytic %.2f)' % (name, nu, J.psi_exact(r, D) if D < 2 * r else 0), abs(last - nu) < 0.1 or nu in (172.75, 163.78) and abs(last - nu) < 0.1, 'read %.2f' % last)
    if verdict == 'SEPARATED':
        # min|d| per grid, PER DIRECTION, as VALUES: the two directions reach the closest point on different grids, so
        # a single direction's finest grid is an UPPER bound on the gap (A->B reads 21.69 at 1 mm against a true 20.0).
        want = {'A->B': [23.3485, 20.0, 21.6938], 'B->A': [23.3485, 23.3485, 20.0]}[tag]
        got = [q['mind'] for q in rows]
        chk('separated min|d| per grid %s %s (values; min over grids+directions = the 20.0 gap)' % (tag, want),
            all(abs(a - b) < 0.001 for a, b in zip(got, want)), [round(g, 4) for g in got])
# the three verdicts are distinct and not collapsed
vs = {J.classify(J.join_report(*J.spheres(r, c[1]), BAND, GR, 0.1))[0] for c in CASES}
chk('all three verdicts occur on the anchors', vs == {'SEPARATED', 'UNRESOLVED', 'CROSSING'}, sorted(vs))

# MESH PATH: two UV-sphere meshes, 96x48
def uv(cen, rad, nu=96, nv=48):
    V = [[0, 0, rad], [0, 0, -rad]]
    for j in range(1, nv):
        t = math.pi * j / nv
        for i in range(nu):
            p = 2 * math.pi * i / nu; V.append([rad * math.sin(t) * math.cos(p), rad * math.sin(t) * math.sin(p), rad * math.cos(t)])
    F = []
    idx = lambda j, i: 2 + (j - 1) * nu + (i % nu)
    for i in range(nu): F.append([0, idx(1, i), idx(1, i + 1)]); F.append([1, idx(nv - 1, i + 1), idx(nv - 1, i)])
    for j in range(1, nv - 1):
        for i in range(nu):
            a, b, c, d = idx(j, i), idx(j, i + 1), idx(j + 1, i), idx(j + 1, i + 1)
            F.append([a, c, b]); F.append([b, c, d])
    return np.array(V) + np.array(cen), np.array(F)
def mrun(D):
    VA, FA = uv([-D / 2, 0, 0], r); VB, FB = uv([D / 2, 0, 0], r)
    return M.mesh_join_report(VA, FA, VB, FB, levels=3)
m = mrun(0.12)
chk('mesh separated SEPARATED', J.classify(m)[0] == 'SEPARATED' and all(q['flips'] == 0 for q in m))
chk('mesh separated min|d| 20.0 mm (exact gap, value not range)', all(abs(q['mind'] - 20.0) < 0.01 for q in m), [round(q['mind'], 3) for q in m])
for label, D, want_nu in (('knife nu 90', math.sqrt(2) * r, [90.6, 91.6, 91.6]), ('nu 43.2', D43, [43.2, 42.8, 42.8])):
    m = mrun(D)
    chk('mesh %s CROSSING' % label, J.classify(m)[0] == 'CROSSING')
    got = [round(q['nu'], 1) for q in m]
    chk('mesh %s nu per level %s (value; facets cost ~1.6 deg)' % (label, want_nu), all(abs(a - b) < 0.15 for a, b in zip(got, want_nu)), got)
# separated and identical-output guard: cases that should differ must differ
a, b = mrun(math.sqrt(2) * r), mrun(D43)
chk('IDENTICAL OUTPUTS ACROSS CASES THAT SHOULD DIFFER is a failure (the sphere-builder bug)', [q['flips'] for q in a] != [q['flips'] for q in b] and [q['nu'] for q in a] != [q['nu'] for q in b])
# SWEEP (the last section of scripts/joincheck1_controls.py, now pinned here): r 25/50/100 mm x exact psi 5-90 on the CREVICE
# branch, band z +-120 mm, tol 0.2. Pinned as a PATTERN, and what the pattern is NOT is stated with it: the single UNRESOLVED cell
# is lattice luck at the boundary (r 25 and r 100 at the same psi read CROSSING), not a monotone threshold and not a lower-bound
# measurement. It is here so a change in the classifier's resolution behaviour across 21 cells is a red.
SW = {}
for rr in (0.025, 0.05, 0.10):
    line = []
    for psi in (5, 10, 15, 20, 30, 45, 90):
        D = rr * math.sqrt(2 * (1 + math.cos(math.radians(psi))))
        rows = J.join_report(*J.spheres(rr, D), (-0.02, 0.02, -0.12, 0.12), [0.004, 0.002, 0.001], 0.2)
        line.append({'CROSSING': 'C', 'UNRESOLVED': 'u', 'SEPARATED': 's'}[J.classify(rows)[0]])
    SW[rr] = ''.join(line)
chk('sweep 3 radii x 7 psi (crevice branch) verdict pattern per radius',
    SW == {0.025: 'CCCCCCC', 0.05: 'uCCCCCC', 0.10: 'CCCCCCC'}, SW)
chk('sweep: the one non-CROSSING cell is UNRESOLVED, never SEPARATED',
    sum(v.count('u') for v in SW.values()) == 1 and sum(v.count('s') for v in SW.values()) == 0)
print('ASSERTIONS DONE; ALL OK' if ok else 'FAILED')
sys.exit(0 if ok else 1)
