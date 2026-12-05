"""Complex lamp gate runner. Usage: python3 scenes/lamp_complex1_gate.py build | clearance [N]
build: builds the four links once (about 40 s on one core) into /tmp/lamp_links.pkl.
STOPS: lug yaws SOLVED by measurement (tab-vs-lug mesh distance, bisection to 1e-3 mm gap, scripts in the report), then moved 0.25 deg
past the limit so the limit itself is certified clear."""
import os, sys, time, pickle, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import bool1 as B, kinem1 as K
import lamp_complex1_links as L, lamp_complex1_junction as J

LUG_A, LUG_B = -24.1936 - 0.25, 139.1936 + 0.25      # SOLVED (hit at 0.000 and 115.000 deg at 1e-3 mm gap), then 0.25 deg margin each
PKL = '/tmp/lamp_links.pkl'


def build():
    t0 = time.time()
    S = J.build_shade_assembly(verbose=False)
    pc, d = J.collar_axis(); bc = pc + 14 * d
    bore = B.cylinder(bc - np.array([0, 20, 0]), bc + np.array([0, 20, 0]), L.HEAD_BORE_R, 48)
    sh = B.subtract((S['V'], S['F']), bore)
    links = L.world_links([LUG_A, LUG_B], sh)
    pickle.dump(links, open(PKL, 'wb'))
    print('built %.1f s' % (time.time() - t0)); return links


def grid_poses(n=5):
    qs = []
    for a in np.linspace(0, np.radians(115), n):
        for b in np.linspace(0, np.radians(135), n):
            for c in np.linspace(np.radians(-30), np.radians(90), n):
                qs.append(dict(j_base=float(a), j_elbow=float(b), j_head=float(c)))
    return qs


def clearance(links, qs, out):
    asm = L.make_assembly(links)
    names = ['base', 'arm1', 'arm2', 'shade']
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
    skip = {('base', 'arm1'), ('arm1', 'arm2'), ('arm2', 'shade')}   # joint-adjacent pairs: held by bores, reported separately with their rest gaps
    res = {p: (1e9, None) for p in pairs}
    t0 = time.time()
    for k, q in enumerate(qs):
        P, _cl = asm.pose(q)
        for p in pairs:
            if p in skip: continue
            a, b = p
            Va = K.apply(P[a], asm.bodies[a][0]); Vb = K.apply(P[b], asm.bodies[b][0])
            dist = K.mesh_distance((Va, asm.bodies[a][1]), (Vb, asm.bodies[b][1]))
            if dist < res[p][0]: res[p] = (dist, q)
        if k % 10 == 0:
            print(k, len(qs), '%.0f s' % (time.time() - t0), {'%s-%s' % p: round(v[0], 3) for p, v in res.items() if v[1]}, flush=True)
    json.dump({'%s-%s' % p: dict(min_mm=v[0], q=v[1]) for p, v in res.items() if v[1]}, open(out, 'w'))
    return res


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'build': build()
    if mode == 'clearance':
        links = pickle.load(open(PKL, 'rb')); n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
        print(clearance(links, grid_poses(n), '/tmp/lamp_clearance_%d.json' % n))
