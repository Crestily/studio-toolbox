"""Make a welded multi-region mesh consistently oriented.

The seams between regions share coordinates but not indices, so the mesh is welded
first, orientation is flood-filled across welded edges, and the result is split back
into the original per-region arrays.
"""
import numpy as np
from collections import defaultdict, deque


def orient(regs):
    keys = list(regs)
    V = np.vstack([regs[k][0] for k in keys])
    voff, foff = {}, {}
    nv = nf = 0
    for k in keys:
        voff[k] = nv
        foff[k] = nf
        nv += len(regs[k][0])
        nf += len(regs[k][1])
    F = np.vstack([regs[k][1] + voff[k] for k in keys])

    key = np.round(V, 7)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    Fw = inv[F]

    em = defaultdict(list)
    for t, (a, b, c) in enumerate(Fw):
        for u, v in ((a, b), (b, c), (c, a)):
            em[(min(u, v), max(u, v))].append((t, u < v))

    flip = np.zeros(len(Fw), bool)
    seen = np.zeros(len(Fw), bool)
    for seed in range(len(Fw)):
        if seen[seed]:
            continue
        seen[seed] = True
        q = deque([seed])
        while q:
            t = q.popleft()
            a, b, c = Fw[t]
            for u, v in ((a, b), (b, c), (c, a)):
                for s, same in em[(min(u, v), max(u, v))]:
                    if s == t or seen[s]:
                        continue
                    flip[s] = (not flip[t]) if (same == (u < v)) else flip[t]
                    seen[s] = True
                    q.append(s)

    Ff = F.copy()
    Ff[flip] = Ff[flip][:, ::-1]
    T = V[Ff]
    vol = np.einsum('ij,ij->', T[:, 0], np.cross(T[:, 1], T[:, 2])) / 6
    if vol < 0:
        Ff = Ff[:, ::-1]
    out = {k: (regs[k][0], Ff[foff[k]:foff[k] + len(regs[k][1])] - voff[k]) for k in keys}
    return out, abs(vol), int(flip.sum())
