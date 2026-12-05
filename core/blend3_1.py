"""Three columns: RAW per-bone union, BLENDED network field (what mesh() extracts), MESH cut. One foot."""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import profile1 as P
net = P.build(); V, F = net.mesh(); M = net.transforms()
bmin, bmax = net.bounds()
print('config h=%.4f mesh %d v / %d f  mesh_extract bmin %s bmax %s' % (P.H, len(V), len(F), np.round(bmin, 4), np.round(bmax, 4)))
nm = 'foreHoofL'; b = [x for x in net.bones if x.name == nm][0]
p = (M[nm] @ np.r_[np.asarray(b.ctrl, float)[-1], 1.0])[:3]
print('real grid phase of %s (frac of (pos-bmin)/h): x %.3f y %.3f z %.3f' % (nm, ((p[0]-bmin[0])/P.H) % 1, ((p[1]-bmin[1])/P.H) % 1, ((p[2]-bmin[2])/P.H) % 1))
raw = P.side_field(net, 'L')
def ext(f, z, s=0.001):
    xs = np.arange(p[0]-P.HALF, p[0]+P.HALF, s); ys = np.arange(p[1]-P.HALF, p[1]+P.HALF, s)
    X, Y = np.meshgrid(xs, ys, indexing='ij'); G = np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)]
    m = np.asarray(f(G)).ravel() < 0
    return (1000*np.ptp(G[m, 0]), 1000*np.ptp(G[m, 1])) if m.any() else (np.nan, np.nan)
print(' z mm | RAW fa ac | BLENDED fa ac | MESH fa ac | B-R fa ac | M-B fa ac    (field grid s = 1 mm)')
for z in P.HEIGHTS:
    r = ext(raw, z); bl = ext(net.field, z); m = P.mesh_cut(V, F, z, p[0], p[1], P.HALF)
    print('%5.1f | %5.1f %5.1f | %5.1f %5.1f | %5.1f %5.1f | %+5.1f %+5.1f | %+5.1f %+5.1f' % (1000*z, *r, *bl, m[0], m[1], bl[0]-r[0], bl[1]-r[1], m[0]-bl[0], m[1]-bl[1]))
