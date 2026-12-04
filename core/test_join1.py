"""End-to-end suite for join1. Run: python3 core/test_join1.py   (about a minute)
1. input validation names the fault; 2. the plain union of every fixed junction meshes within 3% of a Monte Carlo
union volume (ground truth, fixed seed) and every joined mesh is closed and manifold; 3. the fixed-junction table
(crease angle, material cost, lift area, worst aspect, count over limit) for op='round' and op='smin' is printed
and compared with core/join1_baseline.json (tolerances: crease 4 deg, dvol 0.3 points, because the crease is a
mesh-scale measurement good to about 1.5 deg). `--rebaseline` rewrites the baseline file."""
import sys, os, json
import numpy as np
import join1 as J

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, 'join1_baseline.json')
rng = np.random.default_rng(3)
fail = []

# 1. validation
f2 = J._two_cyl(90.0)
for label, call in (("op missing/invalid", lambda: J.join(f2, 0.02, 'bogus')),
                    ("k = 0", lambda: J.join(f2, 0.0, 'round')),
                    ("k count", lambda: J.join(f2, [0.02], 'round')),
                    ("one field", lambda: J.join(f2[:1], 0.02, 'round')),
                    ("no bbox", lambda: J.join([f2[0], (lambda P: P[:, 0])], 0.02, 'round'))):
    try:
        call(); fail.append("validation: %s did not raise" % label)
    except J.JoinError as e:
        print("validation ok: %-18s -> %s" % (label, e))

# 1b. grid coincidence check: child wall at y=+-0.1 with h=0.0025 must warn (the measured 1358-aspect case), h=0.003 must not
import warnings
ff = J._child_in(J._sphere(0.25), 45.0)
dec = J.tangent_planes((0, 0, 0), 0.1)[2:4]    # the y = -0.1, +0.1 planes of the child wall
for hh, want in ((0.0025, True), (0.003, False)):
    gc = J.grid_coincidences(dec, ff, 0.05, hh)
    print("grid check h=%g: %s" % (hh, gc or 'none'))
    if bool(gc) != want: fail.append("grid check at h=%g gave %r, wanted coincidence=%s" % (hh, gc, want))
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter('always'); J.join(J._two_cyl(90.0)[:1] + J._two_cyl(90.0)[1:], 0.02, 'round', h=0.01, declared=[(1, 0.05)])
    print("join() warning raised when declared plane on a node:", any('grid node' in str(x.message) for x in w))

# 2. ground truth and validity
for name, (build, kk) in J.FIXED_JUNCTIONS.items():
    fields = build()
    bmin = np.min([f.bmin for f in fields], axis=0); bmax = np.max([f.bmax for f in fields], axis=0)
    P = rng.random((2_000_000, 3)) * (bmax - bmin) + bmin
    v_mc = float(np.any([f(P) < 0 for f in fields], axis=0).mean() * np.prod(bmax - bmin))
    V0, F0, i0 = J.join(fields, 1e-9, 'smin', h=0.003)
    err = (J.volume(V0, F0) - v_mc) / v_mc
    print("ground truth %-20s plain %+.2f%% vs MC, valid %s" % (name, err * 100, i0['valid']))
    if abs(err) > 0.03: fail.append("%s: plain union off MC by %.2f%%" % (name, err * 100))
    if not i0['valid']: fail.append("%s: plain union mesh invalid %s" % (name, i0))

# 3. fixed table + baseline
tab = {op: J.run_fixed(op) for op in ('round', 'smin')}
print()
print("%-20s %-6s %6s %9s %8s %10s %9s %7s %6s" % ('junction', 'op', 'k', 'crease', 'dvol%', 'maxout', 'lift', 'aspect', 'over'))
for name in J.FIXED_JUNCTIONS:
    for op in ('round', 'smin'):
        r = tab[op][name]
        print("%-20s %-6s %6.3f %8.1f° %+8.2f %10.3e %8.1f%% %7.1f %6d%s" % (
            name, op, r['k'], r['crease_deg'], r['dvol_pct'], r['maxout'], r['lift_area'] * 100,
            r['worst_aspect'], r['n_aspect_over'], '' if r['valid'] else '  INVALID') + "  junction aspect %.1f (%d over)" % (r['junction_worst_aspect'], r['junction_n_aspect_over']))
        if not r['valid']: fail.append("%s %s: joined mesh not closed and manifold" % (name, op))
if '--rebaseline' in sys.argv:
    json.dump({op: {n: {k: v for k, v in r.items() if k in ('crease_deg', 'dvol_pct', 'maxout', 'lift_area')}
                    for n, r in tab[op].items()} for op in tab}, open(BASE, 'w'), indent=1)
    print("baseline written", BASE)
elif os.path.exists(BASE):
    base = json.load(open(BASE))
    for op in tab:
        for n, r in tab[op].items():
            b = base[op][n]
            if abs(r['crease_deg'] - b['crease_deg']) > 4.0: fail.append("%s %s crease %.1f vs baseline %.1f" % (n, op, r['crease_deg'], b['crease_deg']))
            if abs(r['dvol_pct'] - b['dvol_pct']) > 0.3: fail.append("%s %s dvol %.2f vs baseline %.2f" % (n, op, r['dvol_pct'], b['dvol_pct']))
    print("baseline compared")
else:
    fail.append("no baseline file; run with --rebaseline")
print()
print("FAIL" if fail else "ALL OK")
for f in fail: print("  -", f)
sys.exit(1 if fail else 0)
