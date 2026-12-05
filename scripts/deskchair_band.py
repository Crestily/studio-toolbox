"""deskchair_band: operand_band(f, bmin, bmax, r, h) reports an operand's measured distance error over the band a fillet union visits (outside distance 0..r),
against an exact point-to-TRIANGLE distance to a mesh of its zero set (mesh chord error h^2/(8 Rmin) is the only bias, ~0.004 mm at h=0.5, Rmin=8; flat faces exact).
Test harness: lives in scripts/, the operator contract belongs to corner1."""
import sys, time, numpy as np
sys.path[:0] = ['core', 'scripts']
import core12
from scipy.spatial import cKDTree

def pt_tri_dist(P, A, B, C):
    """Ericson closest point on triangle, vectorised, returns distance."""
    ab = B - A; ac = C - A; ap = P - A
    d1 = (ab * ap).sum(1); d2 = (ac * ap).sum(1)
    bp = P - B; d3 = (ab * bp).sum(1); d4 = (ac * bp).sum(1)
    cp = P - C; d5 = (ab * cp).sum(1); d6 = (ac * cp).sum(1)
    vc = d1 * d4 - d3 * d2; vb = d5 * d2 - d1 * d6; va = d3 * d6 - d5 * d4
    Q = np.empty_like(P)
    # face region (default)
    den = va + vb + vc; den = np.where(np.abs(den) < 1e-300, 1e-300, den)
    v = vb / den; w = vc / den; Q[:] = A + ab * v[:, None] + ac * w[:, None]
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0); t = d1 / np.where(d1 - d3 == 0, 1, d1 - d3); Q[m] = (A + ab * t[:, None])[m]
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0); t = d2 / np.where(d2 - d6 == 0, 1, d2 - d6); Q[m] = (A + ac * t[:, None])[m]
    m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0); t = (d4 - d3) / np.where((d4 - d3) + (d5 - d6) == 0, 1, (d4 - d3) + (d5 - d6)); Q[m] = (B + (C - B) * t[:, None])[m]
    for mask, val in [((d1 <= 0) & (d2 <= 0), A), ((d3 >= 0) & (d4 <= d3), B), ((d6 >= 0) & (d5 <= d6), C)]:
        Q[mask] = np.broadcast_to(val, Q.shape)[mask]
    return np.linalg.norm(P - Q, axis=1)

def exact_dist(P, V, F, k=40):
    cen = V[F].mean(1); T = cKDTree(cen); _, nb = T.query(P, k=k)
    best = np.full(len(P), np.inf)
    for j in range(k):
        t = F[nb[:, j]]; best = np.minimum(best, pt_tri_dist(P, V[t[:, 0]], V[t[:, 1]], V[t[:, 2]]))
    return best

def operand_band(f, bmin, bmax, r, h=0.5, n=600, seed=0, region=None):
    """Return dict: max / mean / p99 of |f - true distance| over n points with 0 < f < r (outside only), and the same relative to f."""
    rng = np.random.default_rng(seed)
    V, F, _ = core12.mesh_extract(f, np.asarray(bmin) - r - 2, np.asarray(bmax) + r + 2, h=h); V = np.asarray(V, float); F = np.asarray(F, np.int64)
    lo = np.asarray(bmin) - r; hi = np.asarray(bmax) + r
    if region is not None: lo = np.maximum(lo, region[0]); hi = np.minimum(hi, region[1])
    S = lo + rng.random((200000, 3)) * (hi - lo); v = f(S); S = S[(v > 0.2) & (v < r)][:n]
    d = exact_dist(S, V, F); e = np.abs(f(S) - d)
    return dict(n=len(S), max=float(e.max()), mean=float(e.mean()), p99=float(np.percentile(e, 99)), max_pct_of_R=float(100 * e.max() / r), mean_pct_of_R=float(100 * e.mean() / r), worst=S[np.argmax(e)].tolist())

if __name__ == '__main__':
    import deskchair_junction as dj
    # method validation: hub is an exact SDF (|grad| = 1) so its error against this reference must be ~ chord bias only
    hub = dj.hub_field(); print('HUB (validation, should be ~0):', operand_band(hub, hub.bmin, hub.bmax, 10.0, n=400))
    arm = dj.arm_field(0.0)
    print('ARM, whole band, x 50..125:', operand_band(arm, arm.bmin, arm.bmax, 10.0, region=(np.array([50, -200, -200]), np.array([125, 200, 400]))))
    print('ARM, whole arm x 30..135:', operand_band(arm, arm.bmin, arm.bmax, 10.0))
    print('ARM, hub wall x 58..72 (the fillet):', operand_band(arm, arm.bmin, arm.bmax, 10.0, n=400, region=(np.array([58, -200, -200]), np.array([72, 200, 400]))))
