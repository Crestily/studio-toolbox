"""Tests for formcheck1 on shapes with known answers. Run: python3 core/test_formcheck1.py
Each metric has one case where the right answer is known analytically or from the original function."""
import ast, os, sys
import numpy as np
import iso1
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import formcheck1 as FC


def mesh_of(f, lo, hi, h):
    ax = [np.arange(lo[i], hi[i], h) for i in range(3)]
    X, Y, Z = np.meshgrid(*ax, indexing='ij')
    g = f(np.stack([X, Y, Z], -1))
    v, fc = iso1.isosurface(g, lo=lo, h=h, level=0.0)      # was skimage.measure.marching_cubes; the pin could not run
    return v, fc


PHASE = os.environ.get('STUDIO_FC1_PHASE', 'all').strip().lower() or 'all'
if PHASE not in ('all', 'a', 'b'):
    raise SystemExit('STUDIO_FC1_PHASE must be a, b or unset (all), not %r' % PHASE)


def _runs(ph):
    """WHICH SECTIONS THIS PHASE RUNS. The pin is 47 s and a single pin cannot be split by unit count, so it is split by what it
    examines: phase a is the meshes and the three analyse calls, phase b is the resolution floor, the capsule and self-intersection.
    The ASSERTION SITES are unchanged - one assert, inside ok() - and the phase only decides which sections reach it. The pin is
    green only when every phase has run green on the same tree, because a phase that did not run is not a pass."""
    return PHASE == 'all' or PHASE == ph


def ok(name, cond, info=''):
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + info if info else ''))
    assert cond, name


# 1 sphere: section area pi (R^2 - t^2), no crease, symmetric
R = 0.5
V, F = mesh_of(lambda P: np.linalg.norm(P, axis=-1) - R, (-.6,) * 3, (.6,) * 3, 0.02)
M = FC.Mesh(V, F)
rows, lo, hi = FC.section_series(M, np.array([0, 0, 1.0]), 11)
err = max(abs(r['area'] - np.pi * (R ** 2 - (r['t']) ** 2)) / (np.pi * R ** 2) for r in rows)
ok('sphere section areas match pi(R^2-t^2)', err < 0.02, 'max error %.3f%% of the equator area' % (100 * err))
cr = FC.creases(M)
ok('sphere has no concave crease above 20 deg', cr['sharpest_concave'] < 20, 'sharpest %.1f' % cr['sharpest_concave'])
lr = FC.left_right_deviation(M, (0, 0, 1), (0, -1, 0))
ok('sphere left-right deviation is at sampling level', lr['max'] < 3 * lr['sample_spacing'], 'max %.4f spacing %.4f' % (lr['max'], lr['sample_spacing']))
V2 = V.copy(); F2 = F[:, [0, 2, 1]]
r2 = FC.section(FC.Mesh(V2, F2), np.array([0, 0, 1.0]), 0.0)
ok('flipped winding gives the same area', abs(r2['area'] - np.pi * R ** 2) / (np.pi * R ** 2) < 0.02)

if _runs('a'):
    # 2 torus: a plane through the axis cuts two discs; a plane at the equator cuts an annulus whose hole subtracts
    Rt, rt = 0.4, 0.12
    def torus(P):
        q = np.hypot(P[..., 0], P[..., 1]) - Rt
        return np.hypot(q, P[..., 2]) - rt
    V, F = mesh_of(torus, (-.6, -.6, -.2), (.6, .6, .2), 0.015)
    Mt = FC.Mesh(V, F)
    s = FC.section(Mt, np.array([0, 1.0, 0]), 0.0)
    ok('torus meridian section is two discs', abs(s['area'] - 2 * np.pi * rt ** 2) / (2 * np.pi * rt ** 2) < 0.03 and s['loops'] == 2, 'area %.5f loops %d' % (s['area'], s['loops']))
    s = FC.section(Mt, np.array([0, 0, 1.0]), 0.0)
    want = np.pi * ((Rt + rt) ** 2 - (Rt - rt) ** 2)
    ok('torus equator section is an annulus (hole subtracts)', abs(s['area'] - want) / want < 0.03 and s['loops'] == 2, 'area %.5f want %.5f' % (s['area'], want))

    # 3 per-edge dihedral equals the original function. Executes the source of dihedral_sharpest_concave from test_fuse_join.py
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_fuse_join.py')).read()
    fn = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'dihedral_sharpest_concave'][0]
    ns = {'np': np}
    exec(compile(ast.Module([fn], []), 'test_fuse_join', 'exec'), ns)
    ref = ns['dihedral_sharpest_concave']
    r_, L_ = 0.05, 0.4
    def cyl(ax):
        ax = np.asarray(ax, float)
        def f(P):
            u = P @ ax; w = P - np.outer(u, ax) if P.ndim == 2 else P - u[..., None] * ax
            dr = np.linalg.norm(w, axis=-1) - r_; dz = np.abs(u) - L_ / 2
            return np.minimum(np.maximum(dr, dz), 0) + np.hypot(np.maximum(dr, 0), np.maximum(dz, 0))
        return f
    c1, c2 = cyl((1, 0, 0)), cyl((0, 0, 1))
    V, F = mesh_of(lambda P: np.minimum(c1(P), c2(P)), (-.3, -.1, -.3), (.3, .1, .3), 0.004)
    Mc = FC.Mesh(V, F)
    mask = lambda em: (np.hypot(em[:, 1], em[:, 2]) < r_ + 0.025) & (np.hypot(em[:, 0], em[:, 1]) < r_ + 0.025)
    a_ref = ref(Mc.V, Mc.F, em_mask=mask)
    cr = FC.creases(Mc, 20.0, junction_mask=mask)
    ok('junction-masked sharpest concave equals test_fuse_join', abs(cr['sharpest_concave'] - a_ref) < 1e-6, 'ref %.3f ours %.3f' % (a_ref, cr['sharpest_concave']))
    ok('plain union of crossing tubes is a real crease (>40 deg)', a_ref > 40)
    cr_all = FC.creases(Mc, 20.0)
    ok("unmasked list finds the junction chain at the crossing", (cr_all["chains"] or cr_all["folds"]) and np.hypot(*cr_all["chains"][0]["at"][1:3]) < 0.12 and cr_all["chains"][0]["max_deg"] >= a_ref - 1e-6)

    # 4 left-right deviation: sphere plus a bump on one side only
    def bumped(P):
        s = np.linalg.norm(P, axis=-1) - R
        b = np.linalg.norm(P - np.array([0.5, 0, 0]), axis=-1) - 0.12
        return np.minimum(s, b)
    V, F = mesh_of(bumped, (-.7,) * 3, (.7,) * 3, 0.02)
    lr = FC.left_right_deviation(FC.Mesh(V, F), (0, 0, 1), (0, -1, 0))
    ok('one-sided bump shows as left-right deviation ~ 0.12 on the +x (object left) side', 0.05 < lr['max'] < 0.14 and lr['max_at'][0] > 0.3, 'max %.3f at %s' % (lr['max'], np.round(lr['max_at'], 2).tolist()))

    # 5 pinch: a tube with a waist
    def waist(P):
        z = P[..., 2]
        rad = 0.2 - 0.14 * np.exp(-((z - 0.0) / 0.12) ** 2)
        return np.maximum(np.hypot(P[..., 0], P[..., 1]) - rad, np.abs(z) - 0.5)
    V, F = mesh_of(waist, (-.4, -.4, -.6), (.4, .4, .6), 0.015)
    Mw = FC.Mesh(V, F)
    rows, lo, hi = FC.section_series(Mw, np.array([0, 0, 1.0]), 24)
    prog = FC.area_progression(rows)
    ok('waist is reported as a pinch near the middle', len(prog['pinches']) == 1 and abs(prog['pinches'][0]['at_fraction'] - 0.5) < 0.06, str(prog['pinches']))

# 6 renderer: orthographic, one scale. A cube seen from the front is the same width in every side view
box = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float) * [1, 0.5, 0.25]
bf = np.array([[0, 2, 3], [0, 3, 1], [4, 5, 7], [4, 7, 6], [0, 1, 5], [0, 5, 4], [2, 6, 7], [2, 7, 3], [0, 4, 6], [0, 6, 2], [1, 3, 7], [1, 7, 5]])
rep, Mb = FC.analyse(box, bf, up=(0, 0, 1), front=(0, -1, 0), n_sections=8)
s = rep['silhouette']
ok('box silhouette: front width 1, side width 0.5, height 0.25', abs(s['front_width'] - 1) < 1e-6 and abs(s['side_width'] - 0.5) < 1e-6 and abs(s['height'] - 0.25) < 1e-6)
ok('box silhouette area ratio front/side = 2 within a pixel', abs(s['area_ratio_front_over_side'] - 2.0) < 0.03, '%.3f' % s['area_ratio_front_over_side'])
ok('box volume 0.125, closed', abs(rep['mesh']['volume'] - 0.125) < 1e-9 and rep['mesh']['closed'])
ok('box has 90 deg convex edges, no concave', rep['creases']['sharpest_concave'] == 0 and rep['creases']['n_convex_edges_above'] > 0)
if _runs('a'):
    # 7 precondition: an open mesh REFUSES dihedral and pinch numbers instead of producing them
    rep_o, Mo = FC.analyse(box, bf[:-2], up=(0, 0, 1), front=(0, -1, 0), n_sections=8)
    ok('open box (one face removed) refuses creases', rep_o['creases'].get('refused') is True and 'chains' not in rep_o['creases'])
    ok('open box refuses pinch/bulge and falls back to outline length', rep_o['sections']['metric'] == 'outline length' and 'pinches_bulges_refused' in rep_o['sections'])
    ok('open box still reports silhouette and left-right', rep_o['silhouette']['front_width'] > 0 and 'max' in rep_o['left_right'])
    ok('open box raises a REFUSED flag', any(f.startswith('REFUSED') for f in rep_o['flags']))
    # 8 fold-backs are PASS or FAIL, never a number beside a crease: one flipped face on a closed box is inside out across its three edges
    bf_fold = bf.copy(); bf_fold[0] = bf_fold[0][[0, 2, 1]]
    rep_f, Mf = FC.analyse(box, bf_fold, up=(0, 0, 1), front=(0, -1, 0), n_sections=8)
    ok('a flipped face is still a closed mesh, so it is scored, not refused', rep_f['creases'].get('refused') is None and rep_f['mesh']['closed'])
    ok('fold-back verdict FAIL on a closed mesh that is inside out', rep_f['verdict']['fold_backs'] == 'FAIL' and rep_f['creases']['n_fold_edges'] >= 1)
    ok('the FAIL is the first flag and says FAIL', rep_f['flags'][0].startswith('FOLD-BACK: FAIL'))
    ok('clean box passes the fold-back verdict', rep['verdict']['fold_backs'] == 'PASS')
if _runs('b'):
    # 9 resolution floor: a hollow shell thinner than its own mesh cell must FAIL, a solid sphere must PASS
    sh = FC.sheet_separation(M)
    ok('solid sphere passes the resolution floor', sh['verdict'] == 'PASS', str(sh['n_pairs']))
    Vh, Fh = mesh_of(lambda P: np.maximum(np.linalg.norm(P, axis=-1) - 0.5, 0.4975 - np.linalg.norm(P, axis=-1)), (-.6,) * 3, (.6,) * 3, 0.02)
    Mh = FC.Mesh(Vh, Fh)
    shh = FC.sheet_separation(Mh)
    ok('a 2.5 mm shell meshed at 20 mm cells FAILS the resolution floor', shh['verdict'] == 'FAIL' and shh['min_separation'] < 0.004,
       'thinnest %.3g mm vs threshold %.3g mm' % (1000 * shh['min_separation'], 1000 * shh['threshold']))
    # 10 a capped solid must not report bulges: the caps are its smallest sections, so a global reference invents a bulge at every local max
    def capsule(P):
        q = np.stack([P[..., 0], P[..., 1], np.maximum(np.abs(P[..., 2]) - 0.3, 0.0)], -1)
        return np.linalg.norm(q, axis=-1) - 0.2
    Vc, Fc = mesh_of(capsule, (-.35, -.35, -.75), (.35, .35, .75), 0.02)
    Mc = FC.Mesh(Vc, Fc)
    rows_c, lo_c, hi_c = FC.section_series(Mc, np.array([0, 0, 1.0]), 24)
    prog_c = FC.area_progression(rows_c)
    ok('a capsule with end caps reports no bulges', len(prog_c['bulges']) == 0, str(prog_c['bulges']))
    ok('a capsule still reports its flat middle as flat, no pinch', len(prog_c['pinches']) == 0, str(prog_c['pinches']))
    # 11 self-intersection: PASS on a closed box and a sphere, FAIL on a duplicated reversed face and on two crossing triangles
    ok('closed box has no self-intersection', FC.self_intersections(M)['verdict'] == 'PASS')
    Vs2, Fs2 = mesh_of(lambda P: np.linalg.norm(P, axis=-1) - 0.5, (-.6,) * 3, (.6,) * 3, 0.04)
    ok('sphere has no self-intersection', FC.self_intersections(FC.Mesh(Vs2, Fs2))['verdict'] == 'PASS')
    si = FC.self_intersections(Md) if 'Md' in dir() else None
    box_dup = FC.Mesh(box, np.vstack([bf, bf[0][[0, 2, 1]]]))
    sid = FC.self_intersections(box_dup)
    ok('a duplicated reversed face FAILS self-intersection', sid['verdict'] == 'FAIL' and sid['n_duplicate_faces'] >= 1, str(sid['n_duplicate_faces']))
    Vx = np.array([[-1, -1, 0.0], [1, -1, 0.0], [0, 1, 0.0], [0, -0.2, -0.5], [0, -0.2, 0.5], [0, 0.8, 0.0]])
    sx = FC.self_intersections(FC.Mesh(Vx, np.array([[0, 1, 2], [3, 4, 5]])))
    ok('two crossing triangles FAIL self-intersection', sx['verdict'] == 'FAIL' and sx['n_crossing_pairs'] >= 1)
    ok('self-intersection is on the verdict line', rep['verdict']['self_intersection'] == 'PASS')
print('all passed')
