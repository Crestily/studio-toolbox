"""Raw (head ∪ jaw) vs BLENDED field at x stations: extents and the underside, per FILLET (HFILLET env).
PREDICTION (written before running): if the fillet hides the jaw, then at FILLET 0.75 the blended underside zmin is HIGHER than
the raw union's at stations where the jaw hangs below the head (it fills the step: blended underside between the head's edge and
the jaw's), the step between adjacent stations' undersides is smaller than raw, and at FILLET 0.0 blended == raw union to 1 mm.
If FILLET 0.0 leaves the underside as smooth as 0.75, the fillet is not the hider."""
import sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import profile1 as P
net = P.build(); idx = net.index
fh, fj = net.fields[idx['head']], net.fields[idx['jaw']]
raw = lambda G: np.minimum(np.asarray(fh(G)).ravel(), np.asarray(fj(G)).ravel())
ys = np.arange(-0.15, 0.15, 0.002); zs = np.arange(1.30, 1.75, 0.001)
Y, Z = np.meshgrid(ys, zs, indexing='ij')
print('FILLET=%.3f h=%.4f  grid y 2 mm, z 1 mm; underside = lowest z with material; "centre" = lowest z at y=0 (the jawline lives there)' % (net.fillet, P.H))
print(' x m | RAW zmin  wid | BLENDED zmin wid | B-R zmin | centre-line underside raw -> blended')
prev = None
for x in np.arange(0.94, 1.20, 0.02):
    G = np.c_[np.full(Y.size, x), Y.ravel(), Z.ravel()]
    mr = raw(G) < 0; mb = np.asarray(net.field(G)).ravel() < 0
    zr, zb = 1000*G[mr, 2].min(), 1000*G[mb, 2].min(); wr, wb = 1000*np.ptp(G[mr, 1]), 1000*np.ptp(G[mb, 1])
    c = np.abs(G[:, 1]) < 0.001
    print('%.2f | %7.1f %5.0f | %7.1f %5.0f | %+6.1f | %7.1f -> %7.1f' % (x, zr, wr, zb, wb, zb-zr, 1000*G[mr & c, 2].min(), 1000*G[mb & c, 2].min()))
