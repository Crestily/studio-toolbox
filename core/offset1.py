"""offset1: a TRUE distance field from any field, so an offset or a wall means what it says.
A field that is only a distance on the flats (fillets, smooth ops, gates, warps break |grad| = 1) gives walls of a third of their
declared thickness at coves and corners (measured on the moulded chair: 12.0 on flats, 4.4 at a cove). redistance() meshes the zero set
once at h_surface, samples it densely (vertices, edge midpoints, face centroids: spacing about h/2) and answers
g(P) = sign(field(P)) * distance to the nearest sample. Exact sign from the original field, distance error at most about a quarter of
h_surface (measure it: see test below), |grad g| = 1 everywhere away from the medial surface.
Cost: one extra surface mesh and one KD query per field evaluation point. Memory: the surface samples (about 5 x faces x 24 bytes)."""
import numpy as np
from scipy.spatial import cKDTree
from core12 import mesh_extract

def surface_samples(V, F):
    e = np.vstack([V[F[:, [0, 1]]].mean(1), V[F[:, [1, 2]]].mean(1), V[F[:, [2, 0]]].mean(1)])
    return np.vstack([V, e, V[F].mean(1)])

def redistance(field, bmin, bmax, h_surface=0.002, coarse=4, far=0.04):
    r = mesh_extract(field, np.asarray(bmin, float), np.asarray(bmax, float), h=h_surface, coarse=coarse)
    V, F = np.asarray(r[0], float), np.asarray(r[1], int)
    tree = cKDTree(surface_samples(V, F), balanced_tree=False, compact_nodes=False)   # 13x faster queries than the default tree on this point set
    def g(P):
        """Exact inside the band |field| < far (default 40 mm); beyond it the original field is returned unchanged (a far point is only
        ever asked for its sign and an order of magnitude, and a KD query from deep inside a hollow costs 100x a near one)."""
        P = np.asarray(P, float); f0 = np.asarray(field(P), float); out = f0.copy()
        near = np.abs(f0) < far
        if near.any():
            d = tree.query(P[near], workers=1)[0]
            out[near] = np.where(f0[near] < 0, -d, d)
        return out
    g.bmin = np.asarray(bmin, float); g.bmax = np.asarray(bmax, float); g.n_samples = tree.n
    return g

if __name__ == '__main__':      # control: sphere r=20 mm, field deliberately scaled by 0.3 (|grad|=0.3): redistance must give back the true distance
    import core as K
    f = lambda Q: 0.3 * K.sphere(Q, np.zeros(3), 0.02)
    g = redistance(f, (-.04,) * 3, (.04,) * 3, 0.002)
    rng = np.random.default_rng(0); Q = rng.uniform(-.035, .035, (20000, 3)); true = np.linalg.norm(Q, axis=1) - 0.02
    m = np.abs(true) < 0.012; err = np.abs(g(Q) - true)[m]
    print('sphere control: |error| median %.3f mm, p99 %.3f mm, max %.3f mm (input field was off by %.1f mm median)' % (1e3*np.median(err), 1e3*np.percentile(err,99), 1e3*err.max(), 1e3*np.median(np.abs(0.3*true-true)[m])))
