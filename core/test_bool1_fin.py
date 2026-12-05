"""The fin drop is load-bearing FOR THE PAIR PINNED HERE, not in general: at 64x18 LIFT 1.6 the level-0 union of blades 7 and 8 leaves
one fin pair (two faces on the same three vertices with opposite orientation) when drop_fins is disabled. This pins that pair so
removing the unconditional fin drop fails here instead of in a scene.

SCOPE, measured 5:12 PM (docs/LOG_bool1.md): that is a statement about the level-0 pair, not about the row. On the full 64x18 LIFT 1.6
row of ten blades the chain dies at step 7 inside intersect, with drop_fins DISABLED and with it ENABLED, on the same defect class
(1 non-manifold edge, 2 inconsistent-winding edges). The drop changes only 2 faces at step 1 of that row, so it is not what decides
whether the chain completes.
Run: python3 core/test_bool1_fin.py"""
import os, sys, warnings, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bool1 as B
warnings.simplefilter('ignore')
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tests', 'data', 'bool1_fin_64x18_blades78.npz')
d = np.load(D); A = (d['av'], d['af']); Bm = (d['bv'], d['bf'])
def fins(M):
    V, F = B._asmesh(M)
    if len(F) == 0: return 0
    s = np.sort(F, axis=1); k = (s[:, 0] * len(V) + s[:, 1]) * len(V) + s[:, 2]
    par = np.where(((F[:, 0] > F[:, 1]) ^ (F[:, 1] > F[:, 2]) ^ (F[:, 0] > F[:, 2])), -1, 1)
    o = np.argsort(k, kind='stable'); ks = k[o]; n = 0
    for s_ in np.nonzero(ks[1:] == ks[:-1])[0]:
        i, j = o[s_], o[s_ + 1]
        if par[i] != par[j]: n += 1
    return n
_orig = B.drop_fins
B.drop_fins = lambda M: (M[0], M[1], 0)
raw = B.union(A, Bm, allow_defect=True); nf = fins(raw)
B.drop_fins = _orig
fixed = B.union(A, Bm, allow_defect=True)
print('drop_fins disabled: %d faces, %d fin pair(s)' % (len(raw[1]), nf))
print('drop_fins enabled:  %d faces, %d fin pair(s)' % (len(fixed[1]), fins(fixed)))
ok = nf >= 1 and fins(fixed) == 0
print('ALL OK' if ok else 'FAIL: the pair no longer shows a fin, or the drop did not remove it'); sys.exit(0 if ok else 1)
