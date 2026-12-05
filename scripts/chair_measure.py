"""Build and measure, NO RENDERS. usage: python3 scripts/chair_measure.py SCENE NAME PASS ; env HS=0.004,0.003  HL=0.0015,0.001
Needs the scene to expose mesh(h, box=, return_normals=) and shell() -> (shell_field, body_field) and P."""
import sys, os, json, hashlib, importlib, time
import numpy as np
from scipy.spatial import cKDTree
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import formcheck1 as FC, core14 as K14
mod, name, PASS = sys.argv[1], sys.argv[2], int(sys.argv[3])
S = importlib.import_module(mod)
HS = [float(x) for x in os.environ.get('HS', '0.004,0.003').split(',')]
HL = [float(x) for x in os.environ.get('HL', '0.0015,0.001').split(',')]
THR = 25.0; t0 = time.time()
shell_f, body_f = S.shell()
WALL = S.P['wall']
def mhash(V, F): return hashlib.sha256(np.round(V, 6).astype(np.float32).tobytes() + F.astype(np.int32).tobytes()).hexdigest()[:8]
def pop(V, F, inner=None):
    M = FC.Mesh(V, F); ang, mid, a, b, ok = FC.edge_dihedrals(M)
    if inner is not None:
        k = np.all((mid >= np.array(inner[0])) & (mid <= np.array(inner[1])), 1); ang = ang[k]
    ov = np.abs(ang) > THR
    return dict(edges=int(len(ang)), over=int(ov.sum()), fraction=float(ov.mean()) if len(ang) else 0.0, concave_over=int((ang < -THR).sum()),
                convex_over=int((ang > THR).sum()), peak=float(np.abs(ang).max()) if len(ang) else 0.0, median_edge_mm=1000 * M.edge_median)
R = dict(name=name, pass_=PASS, units='mm unless named'); meshes = {}
for h in HS:
    V, F, N = S.mesh(h, return_normals=True); meshes[h] = (V, F, N); print('h=%g V=%d F=%d %.0fs' % (h, len(V), len(F), time.time() - t0), flush=True)
href = min(HS); V, F, N = meshes[href]; R['hash'] = mhash(V, F); R['h_ref_mm'] = 1000 * href
M = FC.Mesh(V, F)
R['mesh'] = dict(V=len(V), F=len(F), components=int(M.n_comp), closed=bool(M.all_closed), boundary_edges=int(M.n_boundary_edges), nonmanifold_edges=int(M.n_nonmanifold_edges), volume_m3=float(M.volume), bbox_min=M.bmin.tolist(), bbox_max=M.bmax.tolist())
cr = FC.creases(M); R['fold_backs'] = cr.get('verdict', 'REFUSED') if not cr.get('refused') else 'REFUSED: ' + cr.get('reason', '')
sh = FC.sheet_separation(M); R['resolution_floor'] = dict(verdict=sh['verdict'], min_sep_mm=1000 * (sh.get('min_separation') or 0), n_pairs=sh['n_pairs'], median_edge_mm=1000 * M.edge_median)
si = FC.self_intersections(M); R['self_intersection'] = dict(verdict=si['verdict'], arm=FC.arm_label(si), crossing=si['n_crossing_pairs'], plane_straddle_only=si['n_plane_straddle_pairs'], dup_faces=si['n_duplicate_faces'])
R['creases_global'] = {'%.1f mm' % (1000 * h): pop(v, f) for h, (v, f, n) in meshes.items()}
# joint patch (front-left leg into the seat underside) at the two global cells and at finer local cells
lo, hi = (-0.30, -0.30, 0.30), (-0.05, -0.05, 0.48); inner = ((-0.26, -0.26, 0.32), (-0.08, -0.08, 0.46))
R['creases_leg_joint_patch'] = {'%.1f mm (global)' % (1000 * h): pop(v, f, inner) for h, (v, f, n) in meshes.items()}
for h in HL:
    v, f = S.mesh(h, box=(lo, hi)); R['creases_leg_joint_patch']['%.2f mm (local)' % (1000 * h)] = pop(v, f, inner)
# wall thickness, own conditions: outer vertices (body field ~ 0) to nearest cavity vertex (body field ~ -wall), and field march along -normal
fb = body_f(V); outer = np.abs(fb) < 0.6 * href; cav = np.abs(fb + (S.wall_at(V) if callable(getattr(S, 'wall_at', None)) else WALL)) < 0.6 * href
tree = cKDTree(V[cav]); dnn = np.full(len(V), np.nan); dnn[outer] = tree.query(V[outer])[0]
tm = np.full(len(V), np.nan); idx = np.nonzero(outer)[0]; tm[idx] = K14.mesh_thickness(V[idx], N[idx], shell_f, max_t=0.06, step=0.0005)
x, y, z = V[:, 0], V[:, 1], V[:, 2]
regions = {
 'seat underside, centre (|x|,|y|<0.15)': outer & (z > 0.39) & (z < 0.43) & (np.abs(x) < 0.15) & (np.abs(y) < 0.15) & (N[:, 2] < -0.7),
 'seat top, centre (dish)': outer & (z > 0.43) & (np.abs(x) < 0.15) & (np.abs(y) < 0.15) & (N[:, 2] > 0.7),
 'seat edge band (|x|>0.20 or |y|>0.19, z 0.40-0.46)': outer & (z > 0.40) & (z < 0.46) & ((np.abs(x) > 0.20) | (np.abs(y) > 0.19)),
 'leg shaft (z<0.25)': outer & (z < 0.25),
 'leg-seat fillet (z 0.30-0.40, near a leg)': outer & (z > 0.30) & (z < 0.40) & (np.abs(x) > 0.12) & (np.abs(y) > 0.12) & (y < 0.02),
 'seat-back fillet (y>0.15, z 0.40-0.55)': outer & (y > 0.15) & (z > 0.40) & (z < 0.55),
 'back panel (z>0.6)': outer & (z > 0.60) & (z < 0.80),
 'back top edge (z>0.80)': outer & (z > 0.80),
 'all outer vertices': outer}
def st(a, X=None):
    k = np.nonzero(~np.isnan(a))[0]
    if not len(k): return dict(n=0)
    v = a[k]; d = dict(n=int(len(k)), min=1000 * float(v.min()), p5=1000 * float(np.percentile(v, 5)), median=1000 * float(np.median(v)), p95=1000 * float(np.percentile(v, 95)), max=1000 * float(v.max()),
                    n_below_10mm=int((v < 0.010).sum()), n_below_11mm=int((v < 0.011).sum()))
    if X is not None: d['min_at'] = [round(float(c), 4) for c in X[k[int(np.argmin(v))]]]
    return d
R['wall_mm_nearest_cavity_vertex'] = {k: st(np.where(m, dnn, np.nan), V) for k, m in regions.items()}
R['wall_mm_field_march_along_normal'] = {k: st(np.where(m, tm, np.nan), V) for k, m in regions.items()}
# declared dimensions
P = S.P; rim = V[(z > 0.40) & (z < 0.47) & (np.abs(x) > 0.12) & (np.abs(x) < 0.17) & (np.abs(y) < 0.12)]; ctr = V[(z > 0.40) & (z < 0.47) & (np.abs(x) < 0.01) & (np.abs(y) < 0.01)]
R['measured'] = dict(max_z_mm=1000 * z.max(), seat_top_rim_z_mm=1000 * rim[:, 2].max(), seat_top_centre_z_mm=1000 * ctr[:, 2].max(), dish_mm=1000 * (rim[:, 2].max() - ctr[:, 2].max()),
                     width_mm=1000 * np.ptp(x), y_extent_mm=1000 * np.ptp(y))
# every window-sensitive number carries its window, beside the number rather than in a log
R['measured']['windows'] = {
    'seat_top_rim_z_mm': 'rim window |x| 120-170 mm, |y| < 120 mm, z 400-470 mm. It reaches into the seat-back cove, where the seat top rises to 467 mm, so this is NOT the rim; do not quote it as one.',
    'dish_mm': 'computed from the rim above, so it inherits that window. The cove-free read is 8.02 mm: centre 442.05 mm, rim 450.07 mm at |x| 150-180 mm and |y| < 100 mm.',
    'back_rake_deg_rear_face_fit': 'fit over z 600-800 mm, |x| < 150 mm, on the rear face only (normal y > 0.7).'}
sel = V[(z > 0.60) & (z < 0.80) & (np.abs(x) < 0.15) & (N[:, 1] > 0.7)]   # back panel rear face (normal toward +y)
sl = np.polyfit(sel[:, 2], sel[:, 1], 1)[0]; R['measured']['back_rake_deg_rear_face_fit'] = float(np.degrees(np.arctan(sl)))
cg = R['creases_global']; k1, k2 = '%.1f mm' % (1000 * min(HS)), '%.1f mm' % (1000 * max(HS)); a, b = cg[k1], cg[k2]
R['verdict_line'] = ('VERDICT pass %d %s | fold-backs: %s | resolution floor: %s | self-intersection: %s (%d pairs) | creases: %d of %d edges (%.2f%%) over %g deg at h=%s, %d of %d (%.2f%%) at h=%s; concave over %d / %d; peaks %.0f / %.0f deg' % (
    PASS, R['hash'], R['fold_backs'], R['resolution_floor']['verdict'], R['self_intersection']['verdict'] + ' [' + R['self_intersection']['arm'] + ']', R['self_intersection']['crossing'], a['over'], a['edges'], 100 * a['fraction'], THR, k1, b['over'], b['edges'], 100 * b['fraction'], k2, a['concave_over'], b['concave_over'], a['peak'], b['peak']))
D = os.path.join(ROOT, 'renders', 'chair', 'measure_%s_p%d_%s' % (name, PASS, R['hash'])); os.makedirs(D, exist_ok=True)
json.dump(R, open(os.path.join(D, 'numbers.json'), 'w'), indent=1, default=float); open(os.path.join(D, 'verdict.txt'), 'w').write(R['verdict_line'] + '\n')
np.savez_compressed(os.path.join(D, 'mesh_h%.1fmm.npz' % (1000 * href)), V=V.astype(np.float32), F=F.astype(np.int32))
print(R['verdict_line']); print(json.dumps({k: R[k] for k in ('mesh', 'resolution_floor', 'measured', 'creases_leg_joint_patch', 'wall_mm_nearest_cavity_vertex', 'wall_mm_field_march_along_normal')}, indent=1, default=float)); print(D, '%.0fs' % (time.time() - t0))
