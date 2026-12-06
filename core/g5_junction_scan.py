"""The G5 body-level blend's junction scan, as a resumable slab job.

WHY THIS EXISTS: blend1.junction_points builds a 0.5h lattice over the intersect of the two bboxes and evaluates both fields on
every lattice point. On the real post-bore shade at the gate's h=0.34 that lattice is 245 x 137 x 277 = 9,297,505 points and the
measured rate on this box is 4,880 points/s, so the scan alone is 1,905 s - half an hour, which cannot be one call and must not
be one silent run. This runs it in slabs, saves after every slab, and can be resumed with the slab index it prints.

Usage: python3 core/g5_junction_scan.py START COUNT
       (no arguments prints the lattice, the saved state and the rate, and does nothing else)
State: /tmp/g5_hits.npz  (pts float64 (N,3), next_slab int64)
"""
import os, sys, time, pickle
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import sdf1 as S

STATE = '/tmp/g5_hits.npz'
H = 0.34
MESH = '/tmp/shade_local.pkl'


def build():
    exec(open('/tmp/g5.py').read().split('A = shade_field()')[0], globals())
    V, F = pickle.load(open(MESH, 'rb'))
    A = S.mesh_field(V, F, H)
    Bf = collar_field()
    band = 1.5 * H
    lo = np.maximum(A.bmin, Bf.bmin) - band; hi = np.minimum(A.bmax, Bf.bmax) + band
    n = np.maximum(np.ceil((hi - lo) / (0.5 * H)).astype(int) + 1, 2)
    ax = [lo[i] + np.arange(n[i]) * 0.5 * H for i in range(3)]
    return A, Bf, ax, band, int(np.prod(n))


def main():
    A, Bf, ax, band, total = build()
    print('lattice %d x %d x %d = %d points at h %.2f, band %.3f mm' % (len(ax[0]), len(ax[1]), len(ax[2]), total, H, band))
    st = dict(pts=np.zeros((0, 3)), next_slab=np.int64(0))
    if os.path.exists(STATE):
        z = np.load(STATE); st = dict(pts=z['pts'], next_slab=np.int64(z['next_slab']))
    print('state: %d slab(s) done, %d band hit(s) saved' % (int(st['next_slab']), len(st['pts'])))
    if len(sys.argv) < 3:
        return
    start, count = int(sys.argv[1]), int(sys.argv[2])
    if start != int(st['next_slab']):
        print('REFUSED: the saved state is at slab %d, not %d; resuming elsewhere would silently drop slabs' % (int(st['next_slab']), start))
        return 1
    pts = st['pts']; t0 = time.time()
    for k in range(start, min(start + count, len(ax[0]))):
        G = np.stack(np.meshgrid([ax[0][k]], ax[1], ax[2], indexing='ij'), -1).reshape(-1, 3)
        a = A(G); b = Bf(G)
        m = (np.abs(a) < band) & (np.abs(b) < band)
        if m.any():
            pts = np.vstack([pts, G[m]])
        np.savez_compressed(STATE, pts=pts, next_slab=np.int64(k + 1))
        dt = time.time() - t0
        print('slab %d/%d: %d points, %.2f s, %.0f points/s, hits %d, saved %d'
              % (k + 1, len(ax[0]), len(G), dt, len(G) / dt, int(m.sum()), len(pts)), flush=True)
        t0 = time.time()
    done = min(start + count, len(ax[0]))
    print('DONE %d/%d slabs, %d band hits; next call: python3 core/g5_junction_scan.py %d %d'
          % (done, len(ax[0]), len(pts), done, count))


if __name__ == '__main__':
    sys.exit(main() or 0)
