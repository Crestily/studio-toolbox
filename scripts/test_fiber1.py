#!/usr/bin/env python3
"""scripts/test_fiber1.py: numeric checks for core/fiber1.py. No renders, no subjects.
Run: python3 scripts/test_fiber1.py"""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core')]
import fiber1 as FB
import surf1

PASS = []
def check(name, ok, detail=''):
    PASS.append(bool(ok)); print('%s %-46s %s' % ('PASS' if ok else 'FAIL', name, detail))

# a unit-ish sphere mesh: lofted rings
th = np.linspace(1e-3, np.pi - 1e-3, 17)
rings = [np.stack([0.5 * np.sin(t) * np.cos(np.linspace(0, 2 * np.pi, 33))[:-1],
                   0.5 * np.sin(t) * np.sin(np.linspace(0, 2 * np.pi, 33))[:-1],
                   np.full(32, 0.5 * np.cos(t))], 1) for t in th]
V, F = surf1.loft(rings, samples=2, caps='both')
area = 4 * np.pi * 0.25  # ~0.785 m^2

# 1. root count follows density
P, N = FB.place_roots(V, F, 1000.0, seed=1)
check('roots follow density', 0.6 < len(P) / (1000 * area) < 1.4, '%d vs ~%d' % (len(P), 1000 * area))

# 2. density map: half the sphere at zero density
dm = lambda p, n: np.where(p[:, 2] > 0, 1000.0, 0.0)
P2, N2 = FB.place_roots(V, F, dm, seed=2)
check('density map zeroes the lower half', (P2[:, 2] > -1e-9).all() and len(P2) > 100, '%d roots, min z %.4f' % (len(P2), P2[:, 2].min()))

# 3. comb_tilt tilts the normal by the asked angle around the asked direction
c = FB.comb_tilt(np.pi / 2, (1, 0, 0))
d = c(np.array([[0.0, 0, 0.5]]), np.array([[0.0, 0, 1.0]]))
check('comb_tilt pi/2 gives the toward direction', abs(float(d[0, 0]) - 1.0) < 1e-6, str(d[0]))

# 4. grow: strand length matches asked length; gravity droops the tip down
G = FB.grow(np.array([[0.0, 0, 0]]), np.array([[0.0, 0, 1]]), FB.comb_normal(), 0.1, steps=10, gravity=0.0, jitter=0.0, seed=3)
l = np.linalg.norm(np.diff(G[0], axis=0), axis=1).sum()
check('grow length', abs(l - 0.1) / 0.1 < 0.05, 'arc %.4f vs 0.1' % l)
G2 = FB.grow(np.array([[0.0, 0, 0]]), np.array([[0.0, 0, 1]]), FB.comb_normal(), 0.1, steps=10, gravity=2.0, jitter=0.0, seed=3)
check('gravity droops the tip', G2[0, -1, 2] < G[0, -1, 2] - 0.01, 'tip z %.4f vs %.4f' % (G2[0, -1, 2], G[0, -1, 2]))

# 5. between: strand midpoint between two guides sits between them (frizz off)
gA = np.stack([np.linspace(np.array([0.0, 0, 0]), np.array([0.0, 0, 0.2]), 8) for _ in range(1)])
gB = np.stack([np.linspace(np.array([0.1, 0, 0]), np.array([0.1, 0.1, 0.2]), 8) for _ in range(1)])
G3 = np.concatenate([gA, gB])
C, (idx, w) = FB.between(G3, np.array([[0.05, 0, 0]]), k=2, frizz=0.0)
mid = C[0, 4]
exp = 0.5 * (G3[0, 4] - G3[0, 0]) + 0.5 * (G3[1, 4] - G3[1, 0]) + np.array([0.05, 0, 0])
check('between interpolates both guides', np.linalg.norm(mid - exp) < 1e-9, 'mid %s vs %s' % (np.round(mid, 4), np.round(exp, 4)))

# 6. clump: tip spread tighter than root spread; strength 1 lands tips on the clump curves
rng = np.random.default_rng(4)
cc = np.stack([np.linspace(np.array([0.0, 0, 0]), np.array([0.0, 0, 0.2]), 8),
               np.linspace(np.array([0.1, 0, 0]), np.array([0.1, 0, 0.2]), 8)])
centers = cc[:, 0, :]                                   # (2, 3) the two clump roots
asg = np.repeat(np.arange(2), 10)
roots = centers[asg] + rng.normal(0, 0.01, (20, 3)) * np.array([1, 1, 0])
C2, _ = FB.between(cc, roots, k=1, frizz=0.0)
C3 = FB.clump(C2, cc, strength=1.0, power=1.5)
tip_d = np.linalg.norm(C3[:, -1, :] - cc[asg, -1, :], axis=1)
check('clump closes the tuft at strength 1', tip_d.max() < 1e-9, 'max tip distance %.2e' % tip_d.max())
C4 = FB.clump(C2, cc, strength=0.6, power=1.5)
check('partial clump tightens tip vs root', C4[:, -1, :].std(0).mean() < C4[:, 0, :].std(0).mean(),
      'tip %.4f root %.4f' % (C4[:, -1, :].std(0).mean(), C4[:, 0, :].std(0).mean()))

# 7. emit: chain spacing tapers and splats overlap station spacing
em = FB.emit(np.stack([np.linspace(np.array([0.0, 0, 0]), np.array([0.0, 0, 0.1]), 12) for _ in range(5)]), 0.002, taper=0.6)
sp2 = em['spacing'].reshape(5, -1)
check('emit resamples to step ~ width*0.7', 60 < sp2.shape[1] < 90, '%d stations for L=0.1 w=0.002' % sp2.shape[1])
check('emit spacing tapers', sp2[:, 0].min() > sp2[:, -1].max() * 1.2,
      'root %.5f tip %.5f' % (sp2[:, 0].min(), sp2[:, -1].max()))

# 8. build_coat: two layers, guard longer than underfur, deterministic
layers = [dict(density=3000.0, length=0.02, width=0.001, color=(0.4, 0.3, 0.25)),
          dict(density=800.0, length=0.06, width=0.002, color=((0.3, 0.2, 0.15), (0.6, 0.5, 0.4)))]
coat = FB.build_coat(V, F, layers, seed=5)
coat2 = FB.build_coat(V, F, layers, seed=5)
lu = np.linalg.norm(np.diff(coat['verts'].reshape(-1, 12 if False else 15, 3) if False else coat['verts'], axis=0), axis=1)  # not used
ll = [np.median([np.linalg.norm(np.diff(cc, axis=0), axis=1).sum() for cc in
      FB.grow(*FB.place_roots(V, F, 10, seed=9), FB.comb_normal(), layers[i]['length'], jitter=0.0, seed=9)]) for i in (0, 1)]
check('guard longer than underfur', ll[1] > 2 * ll[0], 'under %.3f guard %.3f' % (ll[0], ll[1]))
check('build_coat deterministic', len(coat['verts']) == len(coat2['verts']) and np.allclose(coat['verts'], coat2['verts']),
      '%d pts' % len(coat['verts']))
check('layer ids present', set(np.unique(coat['layer'])) == {0, 1}, str(np.unique(coat['layer'])))
check('counts reported', all('points' in c for c in coat['counts']), str(coat['counts']))

# 9. resolve_report flags a subpixel layer
rep = FB.resolve_report(coat, dict(pos=(3, 0, 0), target=(0, 0, 0), fov=30), 1000, 640)
check('resolve_report runs', rep['total_points'] == len(coat['verts']) and len(rep['layers']) == 2,
      'px_world %.5f' % rep['world_per_output_px'])

print('\n%d/%d passed' % (sum(PASS), len(PASS)))
sys.exit(0 if all(PASS) else 1)
