"""Head vs jaw FIELDS at x stations: extents of each separately, and the jaw's material outside the head's.
PREDICTION (written before running): if the jaw is a mass that contains the head's side (candidate 1), then at every station the
jaw's across width >= the head's, and the jaw's material below the head's lower edge is small (< 10 mm) - one underside, no step."""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import profile1 as P
net = P.build(); idx = net.index
fh, fj = net.fields[idx['head']], net.fields[idx['jaw']]
print('h=%.4f  HJAW_SCALE/ROOTX from env; fields = raw per-bone (head, jaw), s = 1 mm, window y +/-0.15, z 1.30..1.75' % P.H)
print(' x m | head: wid(y) zmin zmax mm | jaw: wid(y) zmin zmax mm | jaw below head edge | jaw outside head (mm2 cells)')
ys = np.arange(-0.15, 0.15, 0.001); zs = np.arange(1.30, 1.75, 0.001)
Y, Z = np.meshgrid(ys, zs, indexing='ij')
for x in (0.94, 0.98, 1.02, 1.06, 1.10, 1.14, 1.18):
    G = np.c_[np.full(Y.size, x), Y.ravel(), Z.ravel()]
    mh = np.asarray(fh(G)).ravel() < 0; mj = np.asarray(fj(G)).ravel() < 0
    def ext(m):
        return (1000*np.ptp(G[m, 1]), 1000*G[m, 2].min(), 1000*G[m, 2].max()) if m.any() else (np.nan,)*3
    eh, ej = ext(mh), ext(mj)
    out = int((mj & ~mh).sum())
    print('%.2f | %6.1f %7.1f %7.1f | %6.1f %7.1f %7.1f | %+6.1f | %d' % (x, *eh, *ej, ej[1]-eh[1], out))
