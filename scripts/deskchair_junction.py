"""deskchair_junction: the hub / five arm stubs / column junction as ONE FIELD UNION with an equal-radius corner blend
(corner1.fillet_union_n), meshed by surface nets. No boolean. Capability 5 at EQUAL radii on a chair component. mm.
usage: deskchair_junction.py [h ...]"""
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
import core, core12, corner1, bool1

RAD = 10.0

def hub_field():
    c = np.array([0, 0, 116.0])
    f = lambda P: core.cylinder(P, 'z', c, 64.0, half=38.0, r=12.0)
    f.bmin = c - [64, 64, 38]; f.bmax = c + [64, 64, 38]; return f

def column_field():
    c = np.array([0, 0, 165.0])
    f = lambda P: core.cylinder(P, 'z', c, 33.0, half=35.0, r=3.0)
    f.bmin = c - [33, 33, 35]; f.bmax = c + [33, 33, 35]; return f

def arm_field(theta, x0=30.0, x1=135.0, rr=8.0):
    ct, st = np.cos(theta), np.sin(theta)
    def f(P):
        x = P[:, 0] * ct + P[:, 1] * st; y = -P[:, 0] * st + P[:, 1] * ct; z = P[:, 2]
        s = np.clip((x - 30.0) / 300.0, 0, 1)
        zc = 118 - 38 * s ** 0.9; w = 34 - 15 * s; h = 25 - 12 * s
        q = np.stack([np.abs(x - 0.5 * (x0 + x1)) - 0.5 * (x1 - x0) + rr, np.abs(y) - w + rr, np.abs(z - zc) - h + rr], 1)
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - rr
    R = np.array([[ct, -st, 0], [st, ct, 0], [0, 0, 1.0]])
    corners = np.array([[x0, -34, 90], [x1, 34, 145]], float)
    pts = np.array([[a, b, c] for a in corners[:, 0] for b in corners[:, 1] for c in corners[:, 2]]) @ R.T
    f.bmin = pts.min(0); f.bmax = pts.max(0); return f

def build(radius, h):
    fs = [hub_field(), column_field()] + [arm_field(np.radians(90 + 72 * k)) for k in range(5)]
    F = corner1.fillet_union_n(fs, radius) if radius > 0 else corner1._plain(fs)
    V, Fc, N = core12.mesh_extract(F, F.bmin - 6, F.bmax + 6, h=h)
    return F, np.asarray(V, float), np.asarray(Fc, np.int64)

if __name__ == '__main__':
    hs = [float(a) for a in sys.argv[1:]] or [3.0]
    for h in hs:
        t = time.time()
        res = {}
        for r in (RAD, 0.0):
            F, V, Fc = build(r, h)
            M = bool1.orient((V, Fc)) if False else (V, Fc)
            c = bool1.check(M)
            res[r] = (c, F, V)
            print('h %.2f  r %4.1f  verts %6d tris %6d  closed %s bnd %d nm %d flip %d  vol %.1f  [%.1fs]' % (
                h, r, len(V), len(Fc), c['closed'], c['boundary_edges'], c['nonmanifold_edges'], c['flipped_edges'], c['volume'], time.time() - t), flush=True)
        added = res[RAD][0]['volume'] - res[0.0][0]['volume']
        Fr = res[RAD][1]; V = res[RAD][2]
        print('   fillet material added (blend minus plain min-field, same h): %.1f mm3; field at the mesh vertices: max |f| %.4f (h/4 = %.3f)' % (added, np.abs(Fr(V)).max(), h / 4), flush=True)
