"""Anchor for core/joincheck_mesh1.py: two UV-sphere MESHES (r 50 mm, 96x48), exact nu = acos(1 - D^2/(2 r^2)). Must reproduce before chair numbers are quoted."""
import sys, math, numpy as np; sys.path[:0] = ['core']
import joincheck1 as J, joincheck_mesh1 as M
def uv(cen, r, nu=96, nv=48):
    V = [[0, 0, r], [0, 0, -r]]
    for j in range(1, nv):
        t = math.pi * j / nv
        for i in range(nu):
            p = 2 * math.pi * i / nu; V.append([r * math.sin(t) * math.cos(p), r * math.sin(t) * math.sin(p), r * math.cos(t)])
    F = []
    idx = lambda j, i: 2 + (j - 1) * nu + (i % nu)
    for i in range(nu): F.append([0, idx(1, i), idx(1, i + 1)]); F.append([1, idx(nv - 1, i + 1), idx(nv - 1, i)])
    for j in range(1, nv - 1):
        for i in range(nu):
            a, b, c, d = idx(j, i), idx(j, i + 1), idx(j + 1, i), idx(j + 1, i + 1)
            F.append([a, c, b]); F.append([b, c, d])
    return np.array(V) + np.array(cen), np.array(F)
r = 0.05
for D, name in ((0.12, 'separated'), (math.sqrt(2) * r, 'knife nu 90'), (r * math.sqrt(2 * (1 - 0.7295)), 'nu 43.2')):
    VA, FA = uv([-D / 2, 0, 0], r); VB, FB = uv([D / 2, 0, 0], r)
    rows = M.mesh_join_report(VA, FA, VB, FB, levels=3)
    print(name, 'exact nu %s' % (round(J.psi_exact(r, D), 1) if D < 2 * r else '-'), '| verdict', J.classify(rows)[0],
          '| nu median per level', [q['nu'] and round(q['nu'], 1) for q in rows], 'flips', [q['flips'] for q in rows], 'min|d|', [round(q['mind'], 2) for q in rows])
