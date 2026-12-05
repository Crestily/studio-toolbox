"""The occlusion test for a hollow: is the inner sheet visible because the outer sheet has a hole?

A sheet render of a hollow shows a circle inside the silhouette in the axial views. Two readings: the outer
sheet has a hole (the geometry is wrong) or the renderer draws what lies behind the near sheet (the geometry
is fine). The image alone cannot tell them apart, so this asks the surface instead of the picture:

  1. render the OUTER COMPONENT ALONE at the same camera - the same analyse() call, same axis, same sections;
  2. edge manifoldness per component - a closed sheet has every edge shared by exactly two faces;
  3. ray parity - from far outside, a ray crossing a closed sheet crosses it an even number of times. An odd
     count means the ray entered and never left: a hole.

Rule this establishes: a sheet is not evidence of occlusion. Any "does something show through" question is
answered by closure and ray parity, not by the picture.

Usage: python3 scripts/form1_offset_occlusion.py
"""
import os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/core']
import formcheck1 as K

OUT = ROOT + '/renders/form1'
d = np.load(OUT + '/offset.npz')
V, F = np.asarray(d['V'], float), np.asarray(d['F'], int)
M = K.Mesh(V, F)
lab = np.asarray(M.face_comp)
roles = K.component_roles(M)['role']
print('components %d, roles %s, faces per component %s' % (M.n_comp, roles.tolist(), np.bincount(lab).tolist()))
print('comp_closed %s' % (M.comp_closed,))

# --- 2. edge manifoldness per component --------------------------------------------------------------------------------
for c in range(M.n_comp):
    Fc = F[lab == c]
    e = np.sort(np.concatenate([Fc[:, [0, 1]], Fc[:, [1, 2]], Fc[:, [2, 0]]]), axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    print('comp %d (%s): %d faces, %d edges, %d edges not shared by exactly two faces'
          % (c, roles[c], len(Fc), len(cnt), int((cnt != 2).sum())))

# --- 3. ray parity -----------------------------------------------------------------------------------------------------
def crossings(Fs, origin, dirn):
    A, B, C = V[Fs[:, 0]], V[Fs[:, 1]], V[Fs[:, 2]]
    e1, e2 = B - A, C - A
    h = np.cross(dirn, e2)
    a = (e1 * h).sum(1)
    ok = np.abs(a) > 1e-14
    f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
    s = origin - A
    u = f * (s * h).sum(1)
    q = np.cross(s, e1)
    v = f * (q @ dirn)
    t = f * (q * e2).sum(1)
    m = ok & (u >= 0) & (u <= 1) & (v >= 0) & (u + v <= 1) & (t > 0)
    return t[m]

cent = V[F[lab == 0].reshape(-1)].mean(0)
L = float(np.linalg.norm(V.max(0) - V.min(0)))
rng = np.random.default_rng(0)
for name, Fs, n in (('outer sheet alone', F[lab == 0], 400), ('both components', F, 200)):
    odd = 0
    for _ in range(n):
        dirn = rng.normal(size=3)
        dirn /= np.linalg.norm(dirn)
        odd += (len(crossings(Fs, cent + dirn * 2 * L, -dirn)) % 2 == 1)
    print('ray parity, %s: %d/%d directions odd (0 = closed, no holes)' % (name, odd, n))

# --- 1. the outer component alone, same camera -------------------------------------------------------------------------
rep, Mo = K.analyse(V, F[lab == 0], up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=18,
                    out_prefix=OUT + '/offset_outeronly', title='outer component ALONE: the occlusion test', h=0.004)
print('outer-only topology %s' % (rep['topology'],))
print('outer-only verdict %s' % (rep['verdict'],))
