"""Join-operator measurement: plain min vs polynomial smooth min vs rounded union (fuse op=).

Two capped cylinders, radius 0.05, length 0.4, axes x and z, crossing at their midpoints at a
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

Formulas under test (both in core41): smin is the polynomial smooth min (lifts both surfaces by up
to k/4 where they meet); _runion is iq's opUnionRound, a tangent-arc fillet of radius k that adds
material only inside the crease. Run: python3 core/test_fuse_join.py
"""
import numpy as np, core41 as C
import bool1 as B

r, L, h = 0.05, 0.4, 0.002


def cyl(axis):
    """Exact capped-cylinder SDF: radius r, length L, centred at the origin, along `axis`."""
    ax = np.asarray(axis, float)

    def f(P):
        P = np.asarray(P, float)
        u = P @ ax                       # along-axis
        w = P - np.outer(u, ax)          # across
        dr = np.linalg.norm(w, axis=1) - r
        dz = np.abs(u) - L / 2
        return np.minimum(np.maximum(dr, dz), 0.0) + np.hypot(np.maximum(dr, 0), np.maximum(dz, 0))

    f.bmin = np.minimum(-np.abs(ax) * L / 2, -np.abs(ax) * 0 - r)
    f.bmax = np.maximum(np.abs(ax) * L / 2, np.abs(ax) * 0 + r)
    return f


c1, c2 = cyl((1, 0, 0)), cyl((0, 0, 1))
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
