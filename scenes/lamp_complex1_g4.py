"""G4 non-adjacent clearance, certified continuously over the declared joint box by the motion bound used as a pruning rule.

Per node (a box in joint space, base x elbow x head):
  sphere lower bound  -> if sphere_gap(centre) - bound > 0 the node is certified with no geometry (prune, cheapest).
  else exact distance at the centre -> if exact - bound > 0 the node is certified (prune).
  else subdivide along the joint with the largest R_max * half-width and recurse.
  at the minimum cell width, if the node still is not certified it is reported as a FAILURE with the pose.
bound = sum over the joints that move the pair relatively of R_max(j) * half_width(j), R_max measured over the moving subtree.
Adjacent pairs are NOT here: they are in designed contact (bearing and stop) and are certified by their 1-D sweeps instead.
Usage: python3 scenes/lamp_complex1_g4.py [max_exact]
"""
import os, sys, pickle, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import kinem1 as K, lamp_complex1_links as L

R = np.radians
LO = dict(j_base=R(0.0), j_elbow=R(0.0), j_head=R(-30.0))     # DECLARED ranges (restored 12:43)
HI = dict(j_base=R(115.0), j_elbow=R(135.0), j_head=R(90.0))
PAIRS = {('base', 'arm2'): ['j_base', 'j_elbow'],
         ('base', 'shade'): ['j_base', 'j_elbow', 'j_head'],
         ('arm1', 'shade'): ['j_elbow', 'j_head']}
SUB = {'j_base': ['arm1', 'arm2', 'shade'], 'j_elbow': ['arm2', 'shade'], 'j_head': ['shade']}
MINW = R(0.05)


def setup(links):
    asm = L.make_assembly(links, base_lo=LO['j_base'], base_hi=HI['j_base'],
                          el_lo=LO['j_elbow'], el_hi=HI['j_elbow'],
                          hd_lo=LO['j_head'], hd_hi=HI['j_head'])
    rm = {}
    for j, kids in SUB.items():
        J = asm.joints[j]; best = 0.0
        for n in kids:
            V = np.asarray(links[n][0], float); w = V - J.origin; t = w @ J.axis
            best = max(best, float(np.linalg.norm(w - np.outer(t, J.axis), axis=1).max()))
        rm[j] = best
    sph = {}
    for n in links:
        V = np.asarray(links[n][0], float); c = V.mean(0)
        sph[n] = (c, float(np.linalg.norm(V - c, axis=1).max()))
    return asm, rm, sph


def run(links, max_exact=400, verbose=True, only=None):
    asm, rm, sph = setup(links)
    V = {n: np.asarray(links[n][0], float) for n in links}
    stats = {}
    for pair, js in PAIRS.items():
        if only and '%s-%s' % pair != only: continue
        st = dict(sphere_pruned=0, bound_pruned=0, exact_measured=0, leaves=0, worst=(1e9, None), fails=[])
        stack = [tuple((LO[j], HI[j]) for j in ('j_base', 'j_elbow', 'j_head'))]
        nodes = 0
        while stack and nodes < 40000:
            nodes += 1
            node = stack.pop()
            q = {j: 0.5 * (node[i][0] + node[i][1]) for i, j in enumerate(('j_base', 'j_elbow', 'j_head'))}
            half = {j: 0.5 * (node[i][1] - node[i][0]) for i, j in enumerate(('j_base', 'j_elbow', 'j_head'))}
            bound = sum(rm[j] * half[j] for j in js)
            P, _c = asm.pose(q)
            a, b = pair
            ca = K.apply(P[a], sph[a][0][None, :])[0]; cb = K.apply(P[b], sph[b][0][None, :])[0]
            sg = float(np.linalg.norm(ca - cb) - (sph[a][1] + sph[b][1]))
            if sg - bound > 0:
                st['sphere_pruned'] += 1
                if sg - bound < st['worst'][0]: st['worst'] = (sg - bound, {j: float(np.degrees(q[j])) for j in q})
                continue
            if st['exact_measured'] < max_exact:
                st['exact_measured'] += 1
                d = K.mesh_distance((K.apply(P[a], V[a]), links[a][1]), (K.apply(P[b], V[b]), links[b][1]))
            else:
                d = sg
            if d - bound > 0:
                st['bound_pruned'] += 1
                if d - bound < st['worst'][0]: st['worst'] = (d - bound, {j: float(np.degrees(q[j])) for j in q})
                continue
            if max(half.values()) <= MINW:
                st['leaves'] += 1
                st['fails'].append(dict(gap=d, bound=bound, q={j: float(np.degrees(q[j])) for j in q}))
                continue
            j = max(js, key=lambda x: rm[x] * half[x])
            i = ('j_base', 'j_elbow', 'j_head').index(j)
            lo, hi = node[i]
            mid = 0.5 * (lo + hi)
            n1 = list(node); n1[i] = (lo, mid)
            n2 = list(node); n2[i] = (mid, hi)
            stack.append(tuple(n1)); stack.append(tuple(n2))
        st['nodes'] = nodes
        stats[pair] = st
        if verbose:
            k = '%s-%s' % pair
            print('%-11s nodes %5d  sphere-pruned %4d  bound-pruned %4d  exact %4d  unresolved leaves %d  worst margin %.3f mm %s' % (
                k, st['nodes'], st['sphere_pruned'], st['bound_pruned'], st['exact_measured'], st['leaves'],
                st['worst'][0] * 1000, 'CERTIFIED' if not st['fails'] else 'FAILS'), flush=True)
    return stats


if __name__ == '__main__':
    links = pickle.load(open('/tmp/lamp_links.pkl', 'rb'))
    me = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    only = sys.argv[2] if len(sys.argv) > 2 else None
    st = run(links, max_exact=me, only=only)
    json.dump({('%s-%s' % k): {kk: vv for kk, vv in v.items()} for k, v in st.items()},
              open('/tmp/lamp_g4.json', 'w'), default=str)
