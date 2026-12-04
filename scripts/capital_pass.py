"""One pass of a scene: build at two cell sizes, run the generic checks, write the report into renders/<scene>/pNN_<hash8>/.
python3 scripts/capital_pass.py PASS_NUMBER [h1 h2]   (default 0.005 0.0035). The hash is the first 8 hex of sha256 over the primary mesh V,F.
Only general checks are called: formcheck.py, exact_crossings.py, section_plane.py, skin1.edge_dihedral. Nothing here knows the capital except the scene import."""
import sys, os, json, hashlib, subprocess
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), os.path.join(ROOT, 'scripts')]
import capital as S, skin1, formcheck1 as FC, exact_crossings as EX

NUM = int(sys.argv[1]); HS = [float(x) for x in sys.argv[2:4]] or [0.005, 0.0035]
if len(HS) < 2: HS = [0.005, 0.0035]
meshes = {}
for h in HS:
    V, F = S.build(h=h, slabs=max(1, int(round(0.06 / h))), leaves=bool(os.environ.get("LEAVES")))
    meshes[h] = (np.asarray(V, float), np.asarray(F, int))
V0, F0 = meshes[HS[0]]
hsh = hashlib.sha256(np.ascontiguousarray(np.round(V0, 6)).tobytes() + np.ascontiguousarray(F0).tobytes()).hexdigest()[:8]
tag = 'p%02d_%s' % (NUM, hsh)
D = os.path.join(ROOT, 'renders', 'capital', tag); os.makedirs(D, exist_ok=True)
res = {'pass': NUM, 'hash': hsh, 'h': {}}
for h in HS:
    V, F = meshes[h]
    name = 'capital_%s_h%gmm' % (tag, h * 1e3)
    npz = os.path.join(D, name + '.npz'); np.savez_compressed(npz, V=V, F=F)
    subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'formcheck.py'), npz, '--out', D, '--axis', 'up', '--crease', '25', '--cell', '200'],
                   stdout=open(os.path.join(D, name + '_formcheck.txt'), 'w'), check=True)
    rep = json.load(open(os.path.join(D, name + '_report.json')))
    M = FC.Mesh(V, F)
    H = EX.candidates(M); R = EX.exact_crossings(V, F, H)
    ang, sang, mid = skin1.edge_dihedral(V, F)
    r = {'verts': len(V), 'faces': len(F), 'median_edge_mm': 1e3 * M.edge_median, 'edges_measured': int(len(ang)),
         'concave_over_25': int((sang > 25).sum()), 'convex_over_25': int((sang < -25).sum()),
         'concave_peak_deg': float(sang.max()), 'closed': rep['mesh']['closed'], 'verdict': rep['verdict'],
         'plane_straddle_pairs': int(len(H)), 'exact_crossings': int(len(R)), 'volume': rep['mesh']['volume'],
         'closest_approach_mm': (1e3 * rep['sheets']['min_separation']) if (rep.get('sheets') and rep['sheets'].get('min_separation') is not None) else None,
         'closest_approach_cells': (rep['sheets']['min_separation'] / M.edge_median) if (rep.get('sheets') and rep['sheets'].get('min_separation') is not None) else None,
         'fold_edges': rep['creases'].get('n_fold_edges'), 'fold_chains': len(rep['creases'].get('folds', [])),
         'sharpest_nonfold_concave_deg': rep['creases'].get('sharpest_concave')}
    r['concave_frac_pct'] = 100.0 * r['concave_over_25'] / max(1, r['edges_measured'])
    r['any_over_25_frac_pct'] = 100.0 * (r['concave_over_25'] + r['convex_over_25']) / max(1, r['edges_measured'])
    res['h'][str(h)] = r
    ttl = 'capital %s  h=%g mm' % (tag, h * 1e3)
    for nm, origin, normal, win in [('section_diagonal', '0,0,0', '1,-1,0', '-0.9,0.9,-0.05,0.95'), ('section_axial_x', '0,0,0', '0,1,0', '-0.6,0.6,-0.05,0.95')]:
        subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'section_plane.py'), npz, os.path.join(D, '%s_%s_h%gmm.png' % (tag, nm, h * 1e3)),
                        '--origin', origin, '--normal', normal, '--title', ttl + '  ' + nm, '--window=' + win], check=True)
res['clearance'] = S.clearances()
json.dump(res, open(os.path.join(D, 'pass.json'), 'w'), indent=1)
print(tag); print(json.dumps(res, indent=1))
