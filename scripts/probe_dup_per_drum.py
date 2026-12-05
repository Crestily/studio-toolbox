# Duplicate faces per drum at the SHIPPING configuration (plan step 0.50 m, nv 20 -> inner ring 18, normal wall), and their sum against the
# merged body's count. Answers: is the sheet of record's 26 the sum of four per-drum counts that each sit inside the swept 0 to 13?
# python3 -u scripts/probe_dup_per_drum.py
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals())
PLAN_STEP = 0.50; NV = 20
meshes = []; tot = 0; totx = 0
for K in range(ND):
    Vo, Fo = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, NV, K); solid = B.merge((Vo, Fo))
    kw = dict(side_cos=SIDE_COS, n_cols='auto', u_start=U0, axis='plumb', min_gap=min(OPEN[0], OPEN[1]), u_range=(K*DRUM_H, K*DRUM_H+U_SPAN))
    gf = S.face_array(Vo, Fo, side=side_dir(K), spacing=SPACING, **kw); gb = S.face_array(Vo, Fo, side=side_dir(K, 180.0), spacing=SPACING, **kw)
    mats = np.concatenate([gf.mats, gb.mats]); holed = B.subtract(solid, [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in mats])
    sh = B.subtract(holed, inner_prism(K, WALL, max(NV-2, 4)))
    si = B.self_intersection_report(sh)
    print('drum %d: %d openings, duplicate faces %2d, crossing %d' % (K, len(mats), si['n_duplicate_faces'], si['n_crossing_pairs']), flush=True)
    tot += si['n_duplicate_faces']; totx += si['n_crossing_pairs']; meshes.append(sh)
body = meshes[0]
for m in meshes[1:]: body = B.merge(body, m)
sb = B.self_intersection_report(body)
print('sum of per-drum duplicates %d, crossing %d; MERGED duplicate faces %d, crossing %d' % (tot, totx, sb['n_duplicate_faces'], sb['n_crossing_pairs']), flush=True)
# WHERE the merged-only duplicates sit: bool1's own duplicate test, re-run here only to keep the FACE INDICES (same hash nomination, same
# 10%-of-shortest-edge confirmation), then the z of every flagged face, so the count is attributed to a drum seam or an opening by its
# coordinate instead of by assumption.
import itertools
Vb_, Fb_ = body; tri = Vb_[Fb_]; C = tri.mean(1)
el = np.linalg.norm(tri - tri[:, [1, 2, 0]], axis=2); med = float(np.median(el)); tol = 0.02 * med
q = np.round(Vb_ / max(tol, 1e-12)).astype(np.int64); keys = np.sort(q[Fb_], axis=1)
_, inv, cnt = np.unique(keys, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel()
dup = np.zeros(len(Fb_), bool)
for g in np.nonzero(cnt > 1)[0]:
    mem = np.nonzero(inv == g)[0]
    for a_, b_ in itertools.combinations(mem[:50], 2):
        tol_p = 0.1 * min(el[a_].min(), el[b_].min())
        if min(np.linalg.norm(tri[a_] - tri[b_][list(p)], axis=1).max() for p in itertools.permutations(range(3))) <= tol_p:
            dup[a_] = dup[b_] = True
print("duplicate faces by bool1's own test: %d (report said %d)" % (int(dup.sum()), sb['n_duplicate_faces']), flush=True)
zs = sorted(round(float(C[i, 2]), 3) for i in np.nonzero(dup)[0])
print('their z: %s' % zs, flush=True)
print('drum boundaries at z %s' % [round(k * DRUM_H, 3) for k in range(1, ND)], flush=True)
