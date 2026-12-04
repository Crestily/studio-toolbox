import sys, os, json, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import numpy as np, blend1 as BL

RC, ZT, N = 0.110, 3.040, 16
RISE, TH, ROUT, SPAN, STEP = ZT / N, 0.040, 0.45, np.radians(28), np.radians(22.5)

def cyl(P):
    return np.maximum(np.hypot(P[:, 0], P[:, 1]) - RC, np.maximum(-P[:, 2], P[:, 2] - ZT))
cyl.bmin = np.array([-RC, -RC, 0.0]); cyl.bmax = np.array([RC, RC, ZT])

def tread(i):
    a0 = i * STEP; z0 = 0.08 + i * (ZT - 0.2) / N
    def f(P):
        rho = np.hypot(P[:, 0], P[:, 1]); ang = np.arctan2(P[:, 1], P[:, 0]) - a0 - SPAN / 2
        ang = (ang + np.pi) % (2 * np.pi) - np.pi          # signed angle from the sector centre
        dang = (np.abs(ang) - SPAN / 2) * rho              # arc-length distance to the side planes
        dz = np.abs(P[:, 2] - z0 - TH / 2) - TH / 2
        q = np.stack([rho - ROUT, 0.02 - rho, dang, dz]); return np.linalg.norm(np.maximum(q, 0), axis=0) + np.minimum(q.max(0), 0)
    f.bmin = np.array([-ROUT, -ROUT, z0]); f.bmax = np.array([ROUT, ROUT, z0 + TH])
    return f
treads = [tread(i) for i in range(N)]

def tread_interior(m):
    rho = np.hypot(m[:, 0], m[:, 1]); ok = np.zeros(len(m), bool)
    for i in range(N):
        a0 = i * STEP; z0 = 0.08 + i * (ZT - 0.2) / N
        ang = (np.arctan2(m[:, 1], m[:, 0]) - a0 - SPAN / 2 + np.pi) % (2 * np.pi) - np.pi
        ok |= ((np.abs(m[:, 2] - z0) < 0.003) | (np.abs(m[:, 2] - z0 - TH) < 0.003)) & (rho > 0.2) & (rho < ROUT - 0.03) & ((SPAN / 2 - np.abs(ang)) * rho > 0.03)
    return ok

def run(h, r):
    import blend1 as BL
    rho = lambda m: np.hypot(m[:, 0], m[:, 1])
    # junction population: within 0.035 of the newel wall, away from the newel's own end caps (convex, not a junction)
    near = lambda m: (np.abs(rho(m) - RC) < 0.035) & (m[:, 2] > 0.05) & (m[:, 2] < ZT - 0.05)
    far = tread_interior
    V0, F0 = BL.plain_union(cyl, treads, h)
    V1, F1, info = BL.blend(cyl, treads, r, h)
    out = dict(h=h, r=info['r'], cap=info['cap'], lfs=info['lfs']['lfs_min'])
    for tag, (V, F) in (('before', (V0, F0)), ('after', (V1, F1))):
        c, n = BL.crease_pop(V, F, 25, near, 'concave'); cx, _ = BL.crease_pop(V, F, 25, near, 'convex'); cf, nf = BL.crease_pop(V, F, 25, far, 'any')
        out[tag] = dict(near_concave_over25=c, near_convex_over25=cx, near_edges=n, pct=100 * c / max(n, 1), tread_over25=cf, tread_edges=nf, **BL.mesh_report(V, F))
    th = np.arccos(-1) * 0 + SPAN
    A_f = (1 - np.pi / 4) * info['r'] ** 2
    ana = N * 2 * BL.pappus_arc_volume(info['r'], RC, SPAN) + N * 2 * TH * A_f   # top+bottom arcs by Pappus, plus the two vertical end-face lines per tread
    out['dvol'] = out['after']['volume'] - out['before']['volume']; out['analytic_dvol'] = ana
    # control: lone cylinder, no junction
    Vc, Fc = BL.plain_union(cyl, cyl, h)
    out['control_lone_cyl_near_over25'] = BL.crease_pop(Vc, Fc, 25, near, 'concave')
    return out, (V0, F0, V1, F1)

if __name__ == '__main__':
    import blend1 as BL
    res = []
    for h in (0.0047, 0.0041):
        o, M = run(h, 0.02); res.append(o); print(json.dumps(o, indent=1, default=float), flush=True)
        np.savez('/tmp/stair_%g.npz' % h, V0=M[0], F0=M[1], V1=M[2], F1=M[3])
    # refusal controls
    for r in (0.03, 0.021):
        try: BL.blend(cyl, treads, r, 0.005); print('NOT REFUSED', r)
        except BL.BlendRefused as e: print('refused', r, str(e))
    far = lambda P: cyl(P + np.array([5, 0, 0])); far.bmin = cyl.bmin - [5, 0, 0]; far.bmax = cyl.bmax - [5, 0, 0]
    try: BL.blend(cyl, far, 0.02, 0.005); print('NOT REFUSED far')
    except BL.BlendRefused as e: print('refused no-junction control:', e)
