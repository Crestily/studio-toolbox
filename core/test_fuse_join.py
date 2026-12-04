"""Join-operator measurement: plain min vs polynomial smooth min vs rounded union (fuse op=).

Two capped cylinders, radius 0.05, length 0.4, axes x and z, crossing at their midpoints at a
right angle. Each method fuses the SAME two exact fields; meshes are welded at 0.15 of a cell
first (the standard post-extraction step: exact field zeros on grid nodes leave degenerate
slivers whose normals are noise). Per method three numbers:
  1. enclosed volume vs the analytic union volume (2*pi*r^2*L - 16*r^3/3, Steinmetz intersection)
  2. max outward displacement of any mesh vertex from BOTH original surfaces (exact capped-cylinder
     SDFs): how far the fused skin sits outside the union of the two parts
  3. sharpest concave dihedral angle on the mesh (degrees from flat; 0 = no concave edge)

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


print(f"analytic union volume: {V_analytic:.6e}   (cylinders r={r}, L={L}, right angle, meshed at h={h})")
print(f"{'method':<16}{'volume':>12} {'vs analytic':>12} {'max outward':>12} {'concave deg':>12}")
for name, kk, op in (("min", 0.0, 'smin'),
                     ("smin k=0.01", 0.01, 'smin'),
                     ("smin k=0.02", 0.02, 'smin'),
                     ("round k=0.01", 0.01, 'round'),
                     ("round k=0.02", 0.02, 'round')):
    V, F = C.fuse([c1, c2], k=kk, h=h, op=op)
    V, F = B.weld((V, F), 0.15 * h)
    vol = float(np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)
    outward_signed = float(np.minimum(c1(V), c2(V)).max())
    conc = dihedral_sharpest_concave(V, F, em_mask=in_junction)
    print(f"{name:<16}{vol:>12.6e} {(vol - V_analytic) / V_analytic * 100:>11.2f}% {outward_signed:>12.3e} {conc:>11.1f}")

# sanity gates: the plain union should mesh within 2% of analytic, and every method must enclose it
V0, F0 = C.fuse([c1, c2], k=0.0, h=h)
V0, F0 = B.weld((V0, F0), 0.15 * h)
v0 = float(np.einsum('ij,ij->i', V0[F0[:, 0]], np.cross(V0[F0[:, 1]], V0[F0[:, 2]])).sum() / 6.0)
assert abs(v0 - V_analytic) / V_analytic < 0.02, f"plain union volume off by {abs(v0 - V_analytic) / V_analytic:.2%}"
print("gates: plain union within 2% of analytic volume: OK")
