"""The aggregation, measured on every tie we know about: the four hollow-body points and the rim case i=466.

Each row prints the converter's own sign (the path that shipped), the plain sign vote over the near set, and the angle-weighted
sum with the tolerance derived from the mesh's own weld tolerance. A near-zero sum is reported as undefined, not as a side.
"""
import sys, os, pickle
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import sdf1

PTS = [
    ('hollow i=576',  [-35.375, -18.225, 56.13],   -8.69011),
    ('hollow i=1297', [-50.19, -32.745, 52.183],   -24.37554),
    ('hollow i=1383', [-33.938, -19.408, 58.306],  -10.48070),
    ('hollow i=1763', [-43.525, -9.68, 56.114],    -1.55524),
    ('rim i=466',     [-36.258584, 10.542758, 58.516532], -1.592840),
]

def main():
    V, F = pickle.load(open('/tmp/shade_local.pkl', 'rb'))
    f = sdf1.MeshField(V, F, 0.34)
    tol = f.mesh_tol()
    print('mesh %d v %d f  h 0.34  mesh_tol %.3e mm  load %s' % (len(V), len(F), tol, np.round(os.getloadavg(), 2)))
    P = np.array([p for _, p, _ in PTS], float)
    d = f(P)
    sg, tot, nn, vt = f.sign_aggregate(P, tol)
    print('%-14s %12s %10s %6s %10s %6s %8s' % ('point', 'converter', 'vote', 'n_near', 'sum', 'sign', 'expected'))
    for k, (nm, p, exp) in enumerate(PTS):
        print('%-14s %12.6f %10.0f %6d %10.4f %6s %8.1f' % (nm, d[k], vt[k], nn[k], tot[k],
              'undef' if sg[k] == 0.0 else '%+.0f' % sg[k], exp))

if __name__ == '__main__':
    main()
