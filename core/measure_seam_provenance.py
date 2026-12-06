import sys, os, json
import numpy as np
from collections import Counter
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scenes')]
import bool1 as B
import lamp_complex1_links as L

B.RECORD_DUPE_GEOMETRY = True
Z = L.ARM2_L + L.NECK
KNUCKLE = L.cyl((0, L.HUB_L / 2 + 0.6, 0), (0, L.HUB_L / 2 + 19.0, 0), L.HUB_R)
TUBE = L.cyl((0, L.ARM2_Y, 0), (0, L.ARM2_Y, Z), L.TUBE_R)
ROUND_BAR = B.cylinder((-7.5, L.ARM2_Y, Z), (37.5, L.ARM2_Y, Z), 8.5, 48)

A = B.union(KNUCKLE, TUBE)
org = np.minimum(np.asarray(A[0], float).min(0), np.asarray(ROUND_BAR[0], float).min(0))
B.STRICT_OUTPUT = False
M = B._bool2(A, ROUND_BAR, 'union')
V = np.asarray(M[0], float); F = np.asarray(M[1], int)
c = B.check(M)
print('## boundary_edges %d nonmanifold %d verts %d faces %d' % (c['boundary_edges'], c['nonmanifold_edges'], len(V), len(F)))
print('## shift org (mm) %s' % np.round(org, 6).tolist())

cnt = Counter()
for f in F:
    for i in range(3):
        cnt[(int(f[i]), int(f[(i + 1) % 3]))] += 1
open_e = [e for e in cnt if (e[1], e[0]) not in cnt]
print('## open half-edges %d' % len(open_e))
mids = np.array([(V[a] + V[b]) / 2.0 for a, b in open_e]) if open_e else np.zeros((0, 3))
lens = [float(np.linalg.norm(V[a] - V[b])) for a, b in open_e]
if open_e:
    print('## open edge lengths mm: %s' % ['%.4f' % x for x in lens[:12]])
    for a, b in open_e[:12]:
        print('##   edge %s -> %s' % (np.round(V[a], 4).tolist(), np.round(V[b], 4).tolist()))

dg = B.FIX_LAST.get('dupe_geometry', [])
stuck = B.FIX_LAST.get('stuck', [])
lost = B.FIX_LAST.get('lost', [])
print('## FIX_LAST keys %s' % sorted(B.FIX_LAST.keys()))
print('## dupe_geometry %d, stuck %d, lost %d' % (len(dg), len(stuck), len(lost)))

def area(t):
    t = np.asarray(t, float)
    return 0.5 * float(np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])))

# every refused piece, in world mm, nearest open edge
rows = []
for d in dg:
    tri = np.asarray(d['tri_xyz'], float) + org
    cen = tri.mean(axis=0)
    dmin = float(np.min(np.linalg.norm(mids - cen, axis=1))) if len(mids) else float('inf')
    mat = np.asarray(d['matched_xyz'], float) + org if d.get('matched_xyz') else None
    rows.append(dict(dmin=dmin, cen=cen, tri=tri, mat=mat, area=area(tri),
                     area_m=(area(mat) if mat is not None else None),
                     ids_tri=d['tri'], ids_mat=d.get('matched'), ids_face=d['face'], ids_matface=d.get('matched_face')))
rows.sort(key=lambda r: r['dmin'])
print('## refused pieces within 5 mm of an open edge, nearest first:')
for r in rows[:8]:
    sep = None
    if r['mat'] is not None:
        sep = max(float(np.min(np.linalg.norm(r['tri'] - v, axis=1))) for v in r['mat'])
    print('##   d_to_open_edge %.4f mm  centroid %s  area %.6e  matched area %s  max vertex separation to matched %s'
          % (r['dmin'], np.round(r['cen'], 3).tolist(), r['area'],
             ('%.6e' % r['area_m']) if r['area_m'] else 'none', ('%.4e' % sep) if sep is not None else 'none'))
    print('##     tri ids %s  matched ids %s  shared ids %s' % (r['ids_tri'], r['ids_mat'],
          sorted(set(r['ids_tri']) & set(r['ids_mat'] or []))))

near = [r for r in rows if r['dmin'] < 5.0]
print('## SUMMARY: %d refused pieces total, %d within 5 mm of an open edge, their total area %.6e mm2'
      % (len(rows), len(near), sum(r['area'] for r in near)))
json.dump([dict(dmin=r['dmin'], cen=r['cen'].tolist(), tri=r['tri'].tolist(), area=r['area'],
                area_m=r['area_m'], ids_tri=r['ids_tri'], ids_mat=r['ids_mat']) for r in rows],
          open('/tmp/seam_refused.json', 'w'), indent=1)
