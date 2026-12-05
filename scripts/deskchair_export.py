"""deskchair_export: the desk chair as separate closed REST-POSE parts, METRES, plus a joint spec, for the kinematic lane.
Reads renders/desk_chair/state/chair_parts.pkl (deskchair_build.py). Writes data/desk_chair/<part>.npz (V, F) and spec.json.
Parts are NOT unioned: the capability 3 residue is open, and a kinematic chair needs the moving bodies separate anyway.
Rigid links: base = hub + 5 arms + column sleeve; column_inner; seat_assy = mech + spine + back + seat; fork_i; wheel_i.
Same-link parts overlap on purpose (an arm runs into the hub); only parts on different links must stay apart."""
import os, sys, json, pickle
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, bool1, deskchair_parts as P
d = pickle.load(open(os.path.join(ROOT, 'renders/desk_chair/state/chair_parts.pkl'), 'rb')); parts = d['parts']
OUT = os.path.join(ROOT, 'data', 'desk_chair'); os.makedirs(OUT, exist_ok=True)
M = 1e-3
P_ = {}; link = {}
def put(name, mesh, lk):
    V, F = mesh; c = bool1.check((V, F))
    assert c['closed'] and c['manifold'] and c['volume'] > 0, (name, c)
    np.savez(os.path.join(OUT, name + '.npz'), V=np.asarray(V, float) * M, F=np.asarray(F, np.int64))
    P_[name] = dict(link=lk, tris=int(len(F)), volume_m3=float(c['volume'] * M ** 3), closed=True, boundary=int(c['boundary_edges']), nonmanifold=int(c['nonmanifold_edges']), flipped=int(c['flipped_edges']))
put('hub', parts['hub'], 'base')
for i in range(5):
    put('arm%d' % i, parts['arms'][i][0], 'base')
sleeve = P.revolve([(34, 138), (40, 158), (40, 168), (33, 180), (31, 300), (31, 306)], k=40)
rod = P.revolve([(22, 307), (22, 427.5)], k=40)
put('sleeve', sleeve, 'base')
put('column_inner', rod, 'column_inner')
for k in ('mech', 'spine', 'back', 'seat'):
    put(k, parts[k], 'seat_assy')
joints = [dict(name='column_travel', type='prismatic', parent='base', child='column_inner', origin_m=[0, 0, 0.307], axis=[0, 0, 1], range_m=[0.0, 0.100],
               note='the rod rises out of the sleeve top; downward travel is not modelled (the sleeve is a solid, not a bore)'),
          dict(name='seat_swivel', type='continuous', parent='column_inner', child='seat_assy', origin_m=[0, 0, 0.428], axis=[0, 0, 1])]
cx = 330.0
for i in range(5):
    ang = np.radians(90 + 72 * i); R = P.rot_z(ang)
    local = dict(
        housing=bool1.cylinder((cx, 0, 49), (cx, 0, 66.5), 15, 28), bridge=P.rbox((cx, 0, 56), (44, 50, 8)),
        pl1=P.rbox((cx, 15, 40), (40, 6, 36)), pl2=P.rbox((cx, -15, 40), (40, 6, 36)), axle=bool1.cylinder((cx, -19, 24), (cx, 19, 24), 5, 20))
    acc = local['housing']
    for k in ('bridge', 'pl1', 'pl2', 'axle'):
        acc = bool1.union(acc, local[k])
    put('fork%d' % i, P.transform(acc, R), 'fork%d' % i)
    wheel = bool1.cylinder((cx, -10, 24), (cx, 10, 24), 24, 40)
    bore = bool1.cylinder((cx, -14, 24), (cx, 14, 24), 6, 20)
    wheel = bool1.subtract(wheel, bore)
    put('wheel%d' % i, P.transform(wheel, R), 'wheel%d' % i)
    pos = (R @ np.array([cx, 0, 0])) * M; tang = R @ np.array([0, 1.0, 0])
    joints.append(dict(name='swivel%d' % i, type='continuous', parent='base', child='fork%d' % i, origin_m=[float(pos[0]), float(pos[1]), 0.0], axis=[0, 0, 1]))
    joints.append(dict(name='roll%d' % i, type='continuous', parent='fork%d' % i, child='wheel%d' % i, origin_m=[float(pos[0]), float(pos[1]), 0.024], axis=[float(tang[0]), float(tang[1]), float(tang[2])]))
spec = dict(units='metres', pose='rest', z_up=True, front='+y', root='base', parts=P_, joints=joints,
            clearance_mm=dict(axle_to_bore=1.0, wheel_to_plate=2.0, rod_to_sleeve=1.0),
            notes=['MESH vs SURFACE, do not confuse the two. MESH: seat and back are meshed at nu=72, 20716 triangles each, 0 folded faces at t=24, own fold onset 58.47 (seat START 0.60 drop 38 SN 3) and 59.78 (back START 0.75 drop 14) AT THAT GRID. SURFACE: the same NURBS net sampled at nu 288 to 576, onset 34.19 to 33.09 on the seat and 33.97 to 31.34 on the back, 0 folded faces at t=24 at every rung. A coarse mesh detects a fold LATER, so the nu=72 numbers are a floor on the sampling, not a property of the design; the 24 mm wall is certified by the 288 to 576 ladder, not by 58.47.',
                   'the four parameter corners of each patch have their singular cell collapsed (deskchair_parts.collapse_corners): the corner vertex is folded into its neighbour along one parameter edge, trimming the corner by 0.91 and 0.89 mm at nu=288 and 3.74 and 3.66 mm at nu=72, losing one triangle per corner (4.92e-3 mm2 at nu=288)',
                   'parts of one link overlap by design (arms into hub, spine into back wall, mech into seat); only cross-link pairs must clear',
                   'the seat is a shell of wall 24 mm, closed; wheels are bored annuli subtracted with bool1; forks are unions of 5 pieces (closed)'])
json.dump(spec, open(os.path.join(OUT, 'spec.json'), 'w'), indent=1)
print(len(P_), 'parts', len(joints), 'joints', all(p['closed'] and p['boundary'] == 0 and p['nonmanifold'] == 0 and p['flipped'] == 0 for p in P_.values()))
