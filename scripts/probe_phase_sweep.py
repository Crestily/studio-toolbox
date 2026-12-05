# THE PHASE SWEEP AT A FIXED MODULE. Each drum keeps its rule module; only the arc offset of the first opening moves. If the welded body's
# non-manifold count is 0 at some phases and not at others, the defect IS the phase and the fix is choosing it. If it is never 0, the phase is
# not the whole story.  python3 -u scripts/probe_phase_sweep.py 0.0 0.5      (phases as fractions of the module)
import os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, formcheck1 as FC, layout1 as LAY
src = open('scenes/tower_openings.py').read(); g = {'__file__': os.path.join(ROOT, 'scenes/tower_openings.py'), '__name__': 'head'}
exec(compile(src[:src.index('def build(')], 'head', 'exec'), g)
g['PLAN_STEP'] = 0.50
drum_plan, prism, ring_placements = g['drum_plan'], g['prism'], g['ring_placements']
OPEN, SPACING, WALL, ROWS, U0 = g['OPEN'], g['SPACING'], g['WALL'], g['ROWS'], g['U0']
B, inner_prism, ND, DRUM_H, Vb, Fb = g['B'], g['inner_prism'], g['ND'], g['DRUM_H'], g['Vb'], g['Fb']

def scene_build():
    """The SAME call the sheet makes: build(0.50, 20, 'plumb') from the scene itself, not a re-implementation of it."""
    src2 = open('scenes/tower_openings.py').read()
    g2 = {'__file__': os.path.join(ROOT, 'scenes/tower_openings.py'), '__name__': 'head2'}
    exec(compile(src2[:src2.index("os.makedirs('scenes/renders'")], 'head2', 'exec'), g2)
    body, rows = g2['build'](0.50, 20, 'plumb')
    mm = FC.Mesh(np.asarray(body[0], float), np.asarray(body[1])); si = B.self_intersection_report(body)
    return int(mm.n_nonmanifold_edges), si['n_duplicate_faces'], len(body[1]), sum(r['near'] + r['far'] for r in rows)

def build_at(phase):
    meshes = []
    for K in range(ND):
        Vo, Fo = prism(drum_plan(K), K*DRUM_H, (K+1)*DRUM_H, 20, K); solid = B.merge((Vo, Fo))
        P, Q, seg, s, Lp = g['plan_arc'](K)
        rm = LAY.ring_module(Lp, OPEN[0], SPACING[1]-OPEN[0], SPACING[1])
        rz = [K*DRUM_H + U0*SPACING[0] + i*SPACING[0] for i in range(ROWS)]
        mn, _ = ring_placements(K, rm, rz, 0.0, phase*rm['module']); mf, _ = ring_placements(K, rm, rz, 180.0, phase*rm['module'])
        mats = np.array(mn + mf)
        holed = B.subtract(solid, [(Vb @ M[:3, :3].T + M[:3, 3], Fb) for M in mats])
        meshes.append(B.subtract(holed, inner_prism(K, WALL, 18)))
    body = meshes[0]
    for m in meshes[1:]: body = B.merge(body, m)
    mm = FC.Mesh(np.asarray(body[0], float), np.asarray(body[1])); si = B.self_intersection_report(body)
    return int(mm.n_nonmanifold_edges), si['n_duplicate_faces'], si['n_crossing_pairs'], len(body[1])

def scene_sweep(phases):
    """The scene's OWN build, with a phase: the only path whose numbers are the sheet's numbers."""
    src2 = open('scenes/tower_openings.py').read()
    g2 = {'__file__': os.path.join(ROOT, 'scenes/tower_openings.py'), '__name__': 'head3'}
    exec(compile(src2[:src2.index("os.makedirs('scenes/renders'")], 'head3', 'exec'), g2)
    for ph in phases:
        t0 = time.time(); body, rows = g2['build'](0.50, 20, 'plumb', ph)
        mm = FC.Mesh(np.asarray(body[0], float), np.asarray(body[1])); si = B.self_intersection_report(body)
        print('SCENE phase %.2f: welded non-manifold %d | duplicate faces %d | crossing %d | faces %d | placements %d  (%.0f s)'
              % (ph, int(mm.n_nonmanifold_edges), si['n_duplicate_faces'], si['n_crossing_pairs'], len(body[1]),
                 sum(r['near'] + r['far'] for r in rows), time.time() - t0), flush=True)

if sys.argv[1:2] == ['sweep']:
    scene_sweep([float(a) for a in sys.argv[2:]]); sys.exit(0)
if sys.argv[1:] == ['scene']:
    t0 = time.time(); nm_, dup, nf, np_ = scene_build()
    print('SCENE build(0.50, 20, plumb): welded non-manifold %d | duplicate faces %d | faces %d | placements %d  (%.0f s)' % (nm_, dup, nf, np_, time.time()-t0), flush=True)
    sys.exit(0)
for ph in [float(a) for a in sys.argv[1:]]:
    t0 = time.time(); nm_, dup, cr, nf = build_at(ph)
    print('phase %.2f of the module: welded non-manifold %d | duplicate faces %d | crossing %d | faces %d  (%.0f s)' % (ph, nm_, dup, cr, nf, time.time()-t0), flush=True)
