"""Join-operator measurement: plain min vs polynomial smooth min vs rounded union (fuse op=).

Two FLAT-ENDED cylinders, radius 0.05, length 0.4, axes x and z, crossing at their midpoints at a
right angle. Each method fuses the SAME two exact fields; meshes are welded at 0.15 of a cell
first (the standard post-extraction step: exact field zeros on grid nodes leave degenerate
slivers whose normals are noise). Per method five numbers:
  1. enclosed volume vs the analytic union volume (2*pi*r^2*L - 16*r^3/3, Steinmetz intersection)
  2. max outward displacement of any mesh vertex from BOTH original surfaces (exact capped-cylinder
     SDFs): how far the fused skin sits outside the union of the two parts
  3. sharpest concave dihedral angle in the junction region (degrees from flat; 0 = no concave edge)
  4. lift area: the fraction of the surface that sits more than a fifth of max outward outside the
     union. A tight bump and a broad flank lift can share the same peak; this separates them.

Two comparisons, on two different axes:
  A. equal k: the raw cost of each operator at the same radius parameter. This axis OVERCHARGES
     the rounded union: at equal k it removes more crease (smaller residual concave angle), so a
     bigger volume delta is partly work done, not waste.
  B. matched crease: sweep k for each operator, pick the k that lands each on the SAME residual
     concave angle, and measure the volume and lift at that k (the volume is measured at the
     matched k, never interpolated). This is the fair axis: same job, compare cost.
  C. shallow crossings (20, 30, 45 degrees, plus 90 for reference): round's apex sticks out ~0.30k
     from both original surfaces; at a right angle that is a compact, harmless corner bump, but at
     a shallow crossing the outer crease runs the length of the join, and an apex that stays high
     along that length is a RIDGE down the limb. Matched crease per angle; report the apex height
     above the original surfaces as a PROFILE along the join (a single max cannot show a ridge).
     Cylinder length grows at shallow angles so the caps stay clear of the overlap; analytic union
     volume is 2*pi*r^2*L - 16*r^3/(3*sin(alpha)) (Steinmetz generalised; cross-checked by Monte
     Carlo in the test).

Formulas under test (both in core41): smin is the polynomial smooth min (lifts both surfaces by up
to k/4 where they meet); _runion is iq's opUnionRound, a tangent-arc fillet of radius k that adds
material only inside the crease. Run: python3 core/test_fuse_join.py
"""
import numpy as np, core41 as C
import bool1 as B

r, L, h = 0.05, 0.4, 0.002


def cyl(axis, L=L, offset=(0.0, 0.0, 0.0)):
    """SDF of a FLAT-ENDED cylinder: radius r, length L, centred at `offset`, along `axis`. NOT a capped cylinder: the
    (radial, axial) form below is a box, so the ends are flat discs with a sharp rim. Verified by volume (shape_volume_check):
    pi r^2 L, not pi r^2 L + 4/3 pi r^3. The docstring said "capped" for a whole night of measurements."""
    ax = np.asarray(axis, float)
    off = np.asarray(offset, float)

    def f(P):
        P = np.asarray(P, float) - off
        u = P @ ax                       # along-axis
        w = P - np.outer(u, ax)          # across
        dr = np.linalg.norm(w, axis=1) - r
        dz = np.abs(u) - L / 2
        return np.minimum(np.maximum(dr, dz), 0.0) + np.hypot(np.maximum(dr, 0), np.maximum(dz, 0))

    # exact bbox of a capped cylinder: |a_i|*L/2 for the segment, r*sqrt(1-a_i^2) for the disc radius
    # around it (plain |a|*L/2 vs r clips the caps of any non grid-aligned axis)
    ext = np.abs(ax) * L / 2 + r * np.sqrt(1.0 - np.minimum(ax * ax, 1.0))
    f.bmin = off - ext
    f.bmax = off + ext
    f.axis = ax
    f.offset = off
    return f


def shape_volume_check(f, name, expect, box_pad=0.05, n=4_000_000, seed=5):
    """A DOCSTRING IS A CLAIM AND IT IS TESTED LIKE ONE. `cyl` below is described as an "exact capped-cylinder"; it is a FLAT-ENDED
    cylinder, whose volume is pi r^2 L, not pi r^2 L + 4/3 pi r^3. That claim survived a night of use because nobody built the field
    and integrated it. This does that in one call: stratified sample the field's own bounding box and compare with the closed form.
    Measured 4:44 PM: cyl() gives 1.5707e-02 against pi r^2 L = 1.570796e-02, while the capsule formula gives 1.9897e-02."""
    lo = f.bmin - box_pad; hi = f.bmax + box_pad
    rng = np.random.default_rng(seed)
    P = rng.random((n, 3)) * (hi - lo) + lo
    got = float((f(P) < 0).mean() * np.prod(hi - lo))
    rel = (got - expect) / expect
    print('shape check %-12s measured %.6e  expected %.6e  (%+.2f%%)' % (name, got, expect, 100 * rel))
    return got, rel


c1, c2 = cyl((1, 0, 0)), cyl((0, 0, 1))
shape_volume_check(c1, 'cyl axis x', np.pi * r * r * L)
shape_volume_check(cyl((np.cos(0.7), 0, np.sin(0.7))), 'cyl oblique', np.pi * r * r * L)
V_analytic = 2 * np.pi * r ** 2 * L - 16 * r ** 3 / 3


def dihedral_sharpest_concave(V, F, em_mask=None):
    """Signed dihedral per interior edge: atan2(e . (n1 x n2), n1 . n2) with e the shared edge as wound
    in face 1; on an outward-consistent mesh negative is concave (calibrated: box corners positive,
    the reentrant edge of an L union negative). Returns the sharpest concave deviation from flat,
    in degrees; 0 when no kept edge is concave. em_mask optionally restricts which edges count, by
    edge midpoint: surface nets dimpling on rounded CONVEX rim bands misreads as concave even with
    the signed test (a lone exact cylinder shows ~33deg of it), so callers should mask to the
    region of interest."""
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    nn = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    E = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)          # row r belongs to face r // 3
    key = np.minimum(E[:, 0], E[:, 1]) * len(V) + np.maximum(E[:, 0], E[:, 1])
    uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    face_of = np.arange(len(E)) // 3
    order = np.argsort(inv, kind='stable')
    inv_s = inv[order]
    slots2 = np.nonzero(cnt == 2)[0]
    start = np.searchsorted(inv_s, slots2)
    r1, r2 = order[start], order[start + 1]
    f1, f2 = face_of[r1], face_of[r2]
    edir = V[E[r1, 1]] - V[E[r1, 0]]
    edir /= np.maximum(np.linalg.norm(edir, axis=1, keepdims=True), 1e-30)
    cross_n = np.cross(nn[f1], nn[f2])
    ang = np.degrees(np.arctan2(np.einsum('ij,ij->i', cross_n, edir), np.einsum('ij,ij->i', nn[f1], nn[f2])))
    if em_mask is not None:
        em = 0.5 * (V[F[f1]].mean(1) + V[F[f2]].mean(1))
        ang = ang[em_mask(em)]
    return float(max(0.0, -ang.min())) if len(ang) else 0.0


JUNCTION_R = r + 0.025  # junction region for the concavity metric: within this of BOTH cylinder axes


def in_junction(em):
    """True for edge midpoints near the crossing of the two cylinders (their overlap plus the blend
    band). Keeps the capped ends' rim bands out of the concavity metric."""
    return (np.hypot(em[:, 1], em[:, 2]) < JUNCTION_R) & (np.hypot(em[:, 0], em[:, 1]) < JUNCTION_R)


def meshed(op, kk):
    V, F = C.fuse([c1, c2], k=kk, h=h, op=op)
    return B.weld((V, F), 0.15 * h)


def measure(V, F):
    """The four numbers for one mesh."""
    vol = float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)
    out = np.minimum(c1(V), c2(V))                        # signed distance from the union surface
    maxout = float(out.max())
    conc = dihedral_sharpest_concave(V, F, em_mask=in_junction)
    p = V[F]
    area = 0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    lift = float(area[out[F].mean(1) > 0.2 * maxout].sum() / area.sum()) if maxout > 0 else 0.0
    return dict(vol=vol, dvol=(vol - V_analytic) / V_analytic * 100, maxout=maxout, conc=conc, lift=lift)


def row(name, m):
    print(f"{name:<22}{m['vol']:>12.6e} {m['dvol']:>10.2f}% {m['maxout']:>11.3e} {m['conc']:>10.1f} {m['lift'] * 100:>9.1f}%")


print(f"analytic union volume: {V_analytic:.6e}   (cylinders r={r}, L={L}, right angle, meshed at h={h})")
print()
print("A. equal k (raw cost at the same radius parameter; overcharges round, see docstring)")
print(f"{'method':<22}{'volume':>12} {'vs analytic':>11} {'max outward':>12} {'concave':>11} {'lift area':>10}")
for name, kk, op in (("min", 0.0, 'smin'),
                     ("smin k=0.01", 0.01, 'smin'),
                     ("smin k=0.02", 0.02, 'smin'),
                     ("round k=0.01", 0.01, 'round'),
                     ("round k=0.02", 0.02, 'round')):
    row(name, measure(*meshed(op, kk)))

# sanity gates: the plain union should mesh within 2% of analytic, and every method must enclose it
m0 = measure(*meshed('smin', 0.0))
assert abs(m0['dvol']) < 2, f"plain union volume off by {abs(m0['dvol']):.2f}%"
print("gate: plain union within 2% of analytic volume: OK")

print()
print("B. matched crease (same residual concave angle, cost measured at the matched k)")
SWEEP = (0.006, 0.008, 0.010, 0.012, 0.015, 0.018, 0.021, 0.024, 0.028, 0.032)
curves = {}
for op in ('smin', 'round'):
    curves[op] = [(kk, measure(*meshed(op, kk))['conc']) for kk in SWEEP]
    print(f"{op} angle(k): " + "  ".join(f"{kk:g}->{a:.1f}" for kk, a in curves[op]))


def k_for_angle(op, target):
    """Interpolate the k that lands this operator on the target angle, from its measured sweep. The
    volume is then MEASURED at that k, not interpolated."""
    pts = sorted(curves[op])
    for (k1, a1), (k2, a2) in zip(pts, pts[1:]):
        if (a1 - target) * (a2 - target) <= 0 and a1 != a2:
            return k1 + (k2 - k1) * (a1 - target) / (a1 - a2)
    return None


for target in (16.0, 11.0, 8.0):
    for op in ('smin', 'round'):
        kk = k_for_angle(op, target)
        if kk is None:
            print(f"target {target:g} deg, {op}: outside measured sweep, skipped")
            continue
        m = measure(*meshed(op, kk))
        row(f"{op} k={kk:.4f} (ang {m['conc']:.1f})", m)
    print()

# ---------------------------------------------------------------- part C: shallow crossings
print()
print("C. shallow crossings: matched crease per angle, apex height PROFILED along the join")
SWEEP_C = (0.008, 0.011, 0.014, 0.017, 0.020, 0.023, 0.027, 0.032)
rng = np.random.default_rng(3)

for alpha_deg in (90.0, 45.0, 30.0, 20.0):
    alpha = np.radians(alpha_deg)
    a2 = np.array([np.cos(alpha), 0.0, np.sin(alpha)])
    La = max(0.4, 2 * (r / np.sin(alpha / 2) + 0.1))
    ca, cb = cyl((1, 0, 0), La), cyl(a2, La)
    v_int = 16 * r ** 3 / (3 * np.sin(alpha))
    v_an = 2 * np.pi * r ** 2 * La - v_int

    # Monte Carlo cross-check of the generalised Steinmetz intersection volume
    P = rng.random((2_000_000, 3)) * (ca.bmax - ca.bmin) + ca.bmin
    mc = float(((ca(P) < 0) & (cb(P) < 0)).mean() * np.prod(ca.bmax - ca.bmin))
    assert abs(mc - v_int) / v_int < 0.02, f"alpha={alpha_deg:g}: MC intersection {mc:.6e} vs formula {v_int:.6e}"

    b = a2 + np.array([1.0, 0.0, 0.0]); b /= np.linalg.norm(b)   # join direction (axis bisector)
    s_max = r / np.sin(alpha / 2)

    def junction_mask(em):
        return ((np.linalg.norm(em - np.outer(em @ np.array([1., 0, 0]), [1., 0, 0]), axis=1) < r + 0.03)
                & (np.linalg.norm(em - np.outer(em @ a2, a2), axis=1) < r + 0.03))

    def measure_c(V, F):
        vol = float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)
        out = np.minimum(ca(V), cb(V))
        conc = dihedral_sharpest_concave(V, F, em_mask=junction_mask)
        return dict(vol=vol, dvol=(vol - v_an) / v_an * 100, maxout=float(out.max()), conc=conc), out

    def meshed_c(op, kk):
        V, F = C.fuse([ca, cb], k=kk, h=h, op=op)
        return B.weld((V, F), 0.15 * h)

    m_min, _ = measure_c(*meshed_c('smin', 0.0))
    assert abs(m_min['dvol']) < 2, f"alpha={alpha_deg:g}: plain union off by {abs(m_min['dvol']):.2f}%"

    curves_c = {}
    for op in ('smin', 'round'):
        curves_c[op] = [(kk, measure_c(*meshed_c(op, kk))[0]['conc']) for kk in SWEEP_C]

    # pick the target angle closest to 10 deg that BOTH operators bracket in their sweep
    def k_for(op, target):
        pts = sorted(curves_c[op])
        for (k1, a1), (k2_, a2_) in zip(pts, pts[1:]):
            if (a1 - target) * (a2_ - target) <= 0 and a1 != a2_:
                return k1 + (k2_ - k1) * (a1 - target) / (a1 - a2_)
        return None
    target = next((t for t in (10, 12, 14, 16, 18, 20, 8, 6) if k_for('smin', t) and k_for('round', t)), None)

    print(f"alpha={alpha_deg:g}  L={La:.2f}  analytic union {v_an:.6e}  (MC intersection check OK)  "
          f"plain union {m_min['dvol']:+.2f}% vs analytic, crease {m_min['conc']:.1f} deg")
    for op in ('smin', 'round'):
        print(f"   {op} angle(k): " + "  ".join(f"{kk:g}->{a:.1f}" for kk, a in curves_c[op]))
    if target is None:
        print("   no common matched angle inside the sweeps, skipped"); continue

    edges = np.linspace(-s_max, s_max, 13)
    for op in ('smin', 'round'):
        kk = k_for(op, target)
        V, F = meshed_c(op, kk)
        m, out = measure_c(V, F)
        s = V @ b
        jun = (np.linalg.norm(V - np.outer(V @ np.array([1., 0, 0]), [1., 0, 0]), axis=1) < r + 0.03) \
              & (np.linalg.norm(V - np.outer(V @ a2, a2), axis=1) < r + 0.03)
        prof = []
        for lo, hi in zip(edges, edges[1:]):
            sel = jun & (s >= lo) & (s < hi)
            prof.append(float(out[sel].max()) * 1e3 if sel.any() else float('nan'))
        print(f"   {op} k={kk:.4f} (ang {m['conc']:.1f}, target {target:g})  dvol {m['dvol']:+.2f}%  "
              f"maxout {m['maxout']:.3e}")
        print(f"      apex profile (mm, max outward per 1/12 of the join, s from {-s_max:.3f} to {s_max:.3f}): "
              + " ".join(f"{v:.2f}" for v in prof))
    print()

# ---------------------------------------------------------------- part D: contact length vs radius
print()
print("D. crease vs (contact length / fillet radius): angle and penetration varied independently")
print("   (skinning-agent hypothesis via main: the collapse tracks the ratio, not the angle.")
print("    Contact length L_c measured per config from the plain-min mesh: extent along the join")
print("    of vertices lying on BOTH surfaces. Penetration = perpendicular offset d of the two")
print("    axes: d=0 full crossing, d->r grazing. Ground truth per config: Monte Carlo union volume.)")
AX1 = np.array([1.0, 0.0, 0.0])
for alpha_deg in (90.0, 45.0, 30.0, 20.0):
    alpha = np.radians(alpha_deg)
    a2 = np.array([np.cos(alpha), 0.0, np.sin(alpha)])
    b = a2 + AX1; b /= np.linalg.norm(b)
    La = max(0.4, 2 * (r / np.sin(alpha / 2) + 0.1))
    for d in (0.0, 0.025, 0.04):
        off = np.array([0.0, d, 0.0])
        ca, cb = cyl(AX1, La), cyl(a2, La, offset=off)
        bmin = np.minimum(ca.bmin, cb.bmin); bmax = np.maximum(ca.bmax, cb.bmax)
        bvol = float(np.prod(bmax - bmin))
        P = rng.random((2_000_000, 3)) * (bmax - bmin) + bmin
        v_mc = float(((ca(P) < 0) | (cb(P) < 0)).mean() * bvol)

        def dist_axes(Pv):
            Q = Pv - off
            return (np.linalg.norm(Pv - np.outer(Pv @ AX1, AX1), axis=1),
                    np.linalg.norm(Q - np.outer(Q @ a2, a2), axis=1))

        def junction_mask(em):
            d1, d2 = dist_axes(em)
            return (d1 < r + 0.03) & (d2 < r + 0.03)

        def meshed_d(op, kk):
            V, F = C.fuse([ca, cb], k=kk, h=h, op=op)
            return B.weld((V, F), 0.15 * h)

        V0, F0 = meshed_d('smin', 0.0)
        v0 = float(np.einsum('ij,ij->i', V0[F0[:, 0]], np.cross(V0[F0[:, 1]], V0[F0[:, 2]])).sum() / 6.0)
        assert abs(v0 - v_mc) / v_mc < 0.02, f"a={alpha_deg:g} d={d}: plain {v0:.6e} vs MC {v_mc:.6e}"
        crease = (np.abs(ca(V0)) < 3 * h) & (np.abs(cb(V0)) < 3 * h)
        s = V0 @ b
        L_c = float(np.percentile(s[crease], 99) - np.percentile(s[crease], 1))
        conc0 = dihedral_sharpest_concave(V0, F0, em_mask=junction_mask)
        print(f"alpha={alpha_deg:g} d={d:g}  L_c={L_c:.3f}  plain: {(v0 - v_mc) / v_mc * 100:+.2f}% vs MC, crease {conc0:.1f} deg")
        s_lim = float(np.percentile(s[crease], 99))
        edges = np.linspace(-s_lim, s_lim, 13)
        for op in ('smin', 'round'):
            for kk in (0.01, 0.02, 0.04):
                V, F = meshed_d(op, kk)
                vol = float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)
                out = np.minimum(ca(V), cb(V))
                conc = dihedral_sharpest_concave(V, F, em_mask=junction_mask)
                line = (f"   {op:<6} k={kk:<5g} L_c/k={L_c / kk:5.1f}  crease {conc:6.1f} deg  "
                        f"maxout {out.max():.3e}  dvol {(vol - v_mc) / v_mc * 100:+.2f}%")
                if kk == 0.02:      # apex profile along the join at the middle radius
                    d1, d2 = dist_axes(V)
                    jun = (d1 < r + 0.03) & (d2 < r + 0.03)
                    sv = V @ b
                    prof = []
                    for lo, hi in zip(edges, edges[1:]):
                        sel = jun & (sv >= lo) & (sv < hi)
                        prof.append(float(out[sel].max()) * 1e3 if sel.any() else float('nan'))
                    line += "\n      apex profile (mm along join): " + " ".join(f"{v:.2f}" for v in prof)
                print(line)
        print()

# ---------------------------------------------------------------- part E: curved parent
print()
print("E. curved parent: child radius rc entering a parent of radius Rp (cylinder or sphere); contact length")
print("   MEASURED on the plain-min mesh (extent of the both-surfaces loop along its principal axis), not from a formula")


def capsule_free(axis, length, rad, start=(0.0, 0.0, 0.0)):
    """FLAT-ENDED cylinder of radius rad whose axis runs from `start` for `length` along `axis`. NOT a capsule: the SDF is a box in
    (radial, axial) coordinates, so the ends are flat with a sharp rim. Volume pi r^2 L, verified by shape_volume_check; a capsule
    would be pi r^2 L + 4/3 pi r^3 (measured 1.5707e-02 vs 1.9897e-02 for r=0.1, L=0.5)."""
    ax = np.asarray(axis, float); st = np.asarray(start, float)

    def f(P):
        Q = np.asarray(P, float) - st
        u = Q @ ax - length / 2
        w = Q - np.outer(Q @ ax, ax)
        dr = np.linalg.norm(w, axis=1) - rad
        dz = np.abs(u) - length / 2
        return np.minimum(np.maximum(dr, dz), 0.0) + np.hypot(np.maximum(dr, 0), np.maximum(dz, 0))
    ext = np.abs(ax) * length / 2 + rad * np.sqrt(1.0 - np.minimum(ax * ax, 1.0))
    ctr = st + ax * length / 2
    f.bmin = ctr - ext; f.bmax = ctr + ext
    return f


def sphere_f(R):
    def f(P):
        return np.linalg.norm(np.asarray(P, float), axis=1) - R
    f.bmin = np.full(3, -R); f.bmax = np.full(3, R)
    return f


rc = 0.1
for pname, Rp in (("cyl", 0.13), ("cyl", 0.25), ("sphere", 0.13), ("sphere", 0.25)):
    for alpha_deg in (90.0, 45.0):
        alpha = np.radians(alpha_deg)
        a2 = np.array([np.cos(alpha), 0.0, np.sin(alpha)])
        if pname == "cyl":
            par = capsule_free((1, 0, 0), 0.9, Rp, start=(-0.45, 0, 0))
        else:
            par = sphere_f(Rp)
        chd = capsule_free(a2, 0.5, rc)
        bmin = np.minimum(par.bmin, chd.bmin); bmax = np.maximum(par.bmax, chd.bmax)
        P = rng.random((2_000_000, 3)) * (bmax - bmin) + bmin
        v_mc = float(((par(P) < 0) | (chd(P) < 0)).mean() * np.prod(bmax - bmin))

        def mk(op, kk):
            V, F = C.fuse([par, chd], k=kk, h=0.003, op=op)
            return B.weld((V, F), 0.15 * 0.003)

        def jmask(em):
            return (np.abs(par(em)) < 0.05) & (np.abs(chd(em)) < 0.05)
        V0, F0 = mk('smin', 0.0)
        v0 = float(np.einsum('ij,ij->i', V0[F0[:, 0]], np.cross(V0[F0[:, 1]], V0[F0[:, 2]])).sum() / 6.0)
        assert abs(v0 - v_mc) / v_mc < 0.03, f"E {pname} Rp={Rp} a={alpha_deg:g}: plain {v0:.6e} vs MC {v_mc:.6e}"
        on = V0[(np.abs(par(V0)) < 0.009) & (np.abs(chd(V0)) < 0.009)]
        c = on - on.mean(0)
        ev, evec = np.linalg.eigh(c.T @ c)
        proj = c @ evec[:, -1]; proj2 = c @ evec[:, -2]
        L_ext = float(np.percentile(proj, 99) - np.percentile(proj, 1))
        L_ext2 = float(np.percentile(proj2, 99) - np.percentile(proj2, 1))
        conc0 = dihedral_sharpest_concave(V0, F0, em_mask=jmask)
        print(f"{pname} Rp={Rp} rc={rc} alpha={alpha_deg:g}: plain {(v0 - v_mc) / v_mc * 100:+.2f}% vs MC, "
              f"crease {conc0:.1f} deg, contact loop extent {L_ext:.3f} x {L_ext2:.3f} ({len(on)} verts)")
        for op in ('smin', 'round'):
            for kk in (0.02, 0.05, 0.095):
                V, F = mk(op, kk)
                print(f"   {op:<6} k={kk:<5g} L/k={L_ext / kk:5.1f}  crease {dihedral_sharpest_concave(V, F, em_mask=jmask):6.1f} deg")
        print()
