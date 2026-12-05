"""Run the tower's pass-through subtract on SAVED operands and characterise every bad edge in the cutter's own frame.

    python3 cut_tower_operands.py op_stone.npz op_cutter_h100.npz op_meta_h100.json

No scene build, no rebuild of the operands: the recipe is the meshes on disk, so a case reported here can be reproduced
by anyone holding the two files. Prints wall time, the volume change, the component count (the mass count), and for every
boundary edge its distance ALONG the cutter axis from the entry point (entry 0, exit at the ray-cast distance) and
PERPENDICULAR to it - because a plan-view "far away" is not a frame, and the frame is what tells entry from exit from
mid-tunnel.
"""
import sys, json, time
import numpy as np
sys.path.insert(0, '/downloads/core')
import bool1 as B

stone_p, cut_p, meta_p = (sys.argv[1:4] + ['op_meta_h100.json'])[:3]
s = np.load(stone_p); c = np.load(cut_p); meta = json.load(open(meta_p))
stone = (np.asarray(s['v'], float), np.asarray(s['f'], int))
cut = (np.asarray(c['v'], float), np.asarray(c['f'], int))
P0 = np.array(meta['P0']); n0 = np.array(meta['n0'])
u = -n0 / np.linalg.norm(n0)

t0 = time.time()
res = B.subtract(stone, cut, allow_defect=True)   # allow_defect: the mesh, so the bad edges can be located
wall = time.time() - t0
V, F = res
chk = B.check(res)
vol0, vol1 = B.volume(stone), B.volume(res)
print('[cut] wall %.1f s  faces %d  closed %s manifold %s boundary %d non-manifold %d  volume %.2f -> %.2f (drop %.3f)'
      % (wall, len(F), chk.get('closed'), chk.get('manifold'), chk.get('boundary_edges', -1),
         chk.get('nonmanifold_edges', -1), vol0, vol1, vol0 - vol1), flush=True)

# boundary edges: an edge used by exactly one triangle
E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
E.sort(axis=1)
key = E[:, 0].astype(np.int64) * (len(V) + 1) + E[:, 1]
uk, cnt = np.unique(key, return_counts=True)
bad = uk[cnt == 1]
if len(bad):
    a = (bad // (len(V) + 1)).astype(np.int64); b = (bad % (len(V) + 1)).astype(np.int64)
    M = (V[a] + V[b]) * 0.5
    d = M - P0
    along = d @ u
    perp = np.linalg.norm(d - along[:, None] * u[None, :], axis=1)
    o = np.argsort(along)
    print('[cut] %d boundary edges; along %.2f..%.2f m, perpendicular %.2f..%.2f m'
          % (len(bad), along.min(), along.max(), perp.min(), perp.max()))
    for i in o[:6]:
        print('[cut]   along %7.2f m  perp %6.2f m  at (%.3f, %.3f, %.3f)' % (along[i], perp[i], *M[i]))
    if len(o) > 6:
        print('[cut]   ... %d more, last along %.2f m perp %.2f m' % (len(o) - 6, along[o[-1]], perp[o[-1]]))
else:
    print('[cut] no boundary edges')

# the mass count: connected components of the result, by shared vertices
from collections import defaultdict
parent = np.arange(len(V))
def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
for e0, e1 in F[:, [0, 1]]:
    r0, r1 = find(e0), find(e1)
    if r0 != r1: parent[r0] = r1
for e0, e1 in F[:, [1, 2]]:
    r0, r1 = find(e0), find(e1)
    if r0 != r1: parent[r0] = r1
used = np.unique(F)
comps = len({find(int(v)) for v in used})
print('[cut] MASS COUNT: %d connected component(s)' % comps)
np.savez('/tmp/op_result.npz', v=V, f=F)
print('[cut] result saved to /tmp/op_result.npz')
