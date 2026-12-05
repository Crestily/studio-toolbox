"""deskchair_nway: HARNESS ONLY. N-way rolling-ball union by definition: f = min( singles, every pair field ), pair field = centre-solve operator of deskchair_rolling.rolling_union_C
applied only OUTSIDE all fields and only where both operands are within r. Optional GUARD: a pair blends at P only if its crease is exterior near P: some sample Q within RHO of P has
a_i(Q) < 0, a_j(Q) < 0 and every other field >= 0 (sampled, 26 directions x 3 radii + P)."""
import sys, itertools, numpy as np
sys.path[:0] = ['core', 'scripts']
import deskchair_rolling as DR

DIRS = np.array([d for d in itertools.product((-1, 0, 1), repeat=3) if any(d)], float); DIRS /= np.linalg.norm(DIRS, axis=1, keepdims=True)

def pair_field(fa, fb, P, r, K=3, e=1e-3):
    return DR.rolling_union_C(fa, fb, r, K=K, e=e)(P)

def nway(fs, r, K=3, guard=False, rho=1.5, skip=()):
    n = len(fs)
    def f(P):
        P = np.asarray(P, float); A = np.stack([g(P) for g in fs], 1); out = A.min(1)
        S = np.sort(A, 1); cand = np.where((S[:, 0] > 0) & (S[:, 1] < r))[0]
        if len(cand) == 0: return out
        Q = P[cand]; Ac = A[cand]
        for i, j in itertools.combinations(range(n), 2):
            if (i, j) in skip: continue
            m = (Ac[:, i] < r) & (Ac[:, j] < r)
            if not m.any(): continue
            idx = np.where(m)[0]; Qm = Q[idx]
            if guard:
                ok = np.zeros(len(idx), bool); others = [k for k in range(n) if k not in (i, j)]
                for rad in (0.0, 0.5 * rho * r, rho * r * 0.75, rho * r):
                    ds = DIRS if rad > 0 else np.zeros((1, 3))
                    for d in ds:
                        X = Qm + rad * d
                        o = (fs[i](X) < 0) & (fs[j](X) < 0)
                        for k in others: o &= fs[k](X) >= 0
                        ok |= o
                idx = idx[ok]; Qm = Qm[ok]
                if len(idx) == 0: continue
            v = pair_field(fs[i], fs[j], Qm, r, K)
            out[cand[idx]] = np.minimum(out[cand[idx]], v)
        return out
    f.bmin = np.min([g.bmin for g in fs], 0); f.bmax = np.max([g.bmax for g in fs], 0)
    return f

if __name__ == '__main__':
    import time, os, core12, bool1, deskchair_junction as J
    r = 10.0; mode = os.environ.get('MODE', 'noguard'); h = float(os.environ.get('H', '2.0'))
    fs = [J.hub_field(), J.column_field()] + [J.arm_field(np.radians(90 + 72 * k)) for k in range(5)]
    arm_pairs = tuple((i, j) for i, j in itertools.combinations(range(2, 7), 2))
    cfg = {'plain': None, 'noguard': dict(guard=False), 'noguard_noarmarm': dict(guard=False, skip=arm_pairs), 'guard': dict(guard=True)}[mode]
    F = (lambda P: np.min([g(P) for g in fs], 0)) if cfg is None else nway(fs, r, **cfg)
    F.bmin = np.min([g.bmin for g in fs], 0); F.bmax = np.max([g.bmax for g in fs], 0)
    t0 = time.time(); V, Fc, _ = core12.mesh_extract(F, F.bmin - 6, F.bmax + 6, h=h); V = np.asarray(V, float); Fc = np.asarray(Fc, np.int64)
    c = bool1.check((V, Fc)); import pickle; pickle.dump((V, Fc), open('/tmp/nway_%s_h%g.pkl' % (mode, h), 'wb'))
    print('MODE %s h %g: verts %d tris %d  closed %s manifold %s boundary %d nonmanifold %d flipped %d  volume %.1f mm3  (%.0f s)' % (mode, h, len(V), len(Fc), c['closed'], c['manifold'], c['boundary_edges'], c['nonmanifold_edges'], c['flipped_edges'], c['volume'], time.time() - t0), flush=True)
