"""G4 non-adjacent clearance, resumable: motion bound as the pruning rule, EXACT distance at every node.

The certificate at a node is exact_gap(centre) - sum_j R_max(j) * half_width(j) > 0. Only that inequality certifies; a bounding
sphere is a cheap pre-filter and does NOT improve the certificate, because the governing term is how far a vertex can travel
(R_max * dtheta), not how well the body's location is known. So when the pre-filter cannot prune, this spends the exact
distance instead of subdividing on a loose bound. State checkpoints every 20 nodes to /tmp/g4ckpt_<pair>.pkl and a re-run
resumes, so one pair can be split across calls.
Usage: python3 scenes/lamp_complex1_g4b.py <pair> [node_budget]
"""
import os, sys, json, pickle, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import kinem1 as K, lamp_complex1_links as L
import fastdist1 as FD          # same distance, candidate pairs prefiltered: 0.027 s near contact against 1.5 s

R = np.radians
LO = dict(j_base=R(0.0), j_elbow=R(0.0), j_head=R(-30.0))
HI = dict(j_base=R(115.0), j_elbow=R(135.0), j_head=R(90.0))
AX = ('j_base', 'j_elbow', 'j_head')
PAIRS = {('base', 'arm2'): ['j_base', 'j_elbow'],
         ('base', 'shade'): ['j_base', 'j_elbow', 'j_head'],
         ('arm1', 'shade'): ['j_elbow', 'j_head']}
SUB = {'j_base': ['arm1', 'arm2', 'shade'], 'j_elbow': ['arm2', 'shade'], 'j_head': ['shade']}
MINW = R(0.05)   # overridable: python3 ... <pair> <budget> <minw_deg>


def body_tag(links):
    """A short hash of the geometry this checkpoint was computed on. A checkpoint carries it so a verdict line can read
    the body off its own evidence instead of restating which body someone believed it was."""
    import hashlib
    h = hashlib.sha256()
    for name in sorted(links):
        V = np.asarray(links[name][0], float); F = np.asarray(links[name][1], int)
        h.update(name.encode()); h.update(np.round(V, 6).tobytes()); h.update(F.astype(np.int64).tobytes())
    return h.hexdigest()[:12]


def mirror(st, ckpt, tag, k):
    """Write the data/ copy the gate reads, stamped with the body it was computed on."""
    import datetime
    jp = ckpt.replace('.pkl', '.json').replace('/tmp/', os.path.join(HERE, '..', 'data') + '/')
    json.dump(dict(nodes=st['nodes'], bound_pruned=st['bound_pruned'], leaves=st['leaves'],
                   worst=[st['worst'][0], st['worst'][1]], fails=st['fails'],
                   stack=[[list(x) for x in node] for node in st['stack']],
                   body=tag, pair=k, disc_r=float(getattr(L, 'DISC_R', float('nan'))),
                   saved_at=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
              open(jp, 'w'))


def setup(links):
    asm = L.make_assembly(links, base_lo=LO['j_base'], base_hi=HI['j_base'],
                          el_lo=LO['j_elbow'], el_hi=HI['j_elbow'], hd_lo=LO['j_head'], hd_hi=HI['j_head'])
    rm = {}
    for j, kids in SUB.items():
        J = asm.joints[j]; best = 0.0
        for n in kids:
            V = np.asarray(links[n][0], float); w = V - J.origin; t = w @ J.axis
            best = max(best, float(np.linalg.norm(w - np.outer(t, J.axis), axis=1).max()))
        rm[j] = best
    return asm, rm


OLDW = 0.05
def run(links, pair, budget=80, ckpt=None, minw=None):
    global MINW, OLDW
    if minw: MINW = R(minw)
    asm, rm = setup(links)
    js = PAIRS[pair]; k = '%s-%s' % pair
    ckpt = ckpt or '/tmp/g4ckpt_%s.pkl' % k
    jp = ckpt.replace('.pkl', '.json').replace('/tmp/', 'data/')
    if not os.path.exists(ckpt) and os.path.exists(jp):
        d = json.load(open(jp))
        st = dict(nodes=d['nodes'], bound_pruned=d['bound_pruned'], leaves=d['leaves'],
                  worst=(d['worst'][0], d['worst'][1]), fails=d['fails'],
                  stack=[tuple((a, b) for (a, b) in node) for node in d['stack']])
        pickle.dump(st, open(ckpt, 'wb'))
        print('loaded checkpoint from data/ (%d nodes, queue %d)' % (st['nodes'], len(st['stack'])), flush=True)
    if os.path.exists(ckpt):
        st = pickle.load(open(ckpt, 'rb'))
        print('resuming %s: %d nodes done, queue %d' % (k, st['nodes'], len(st['stack'])), flush=True)
    else:
        st = dict(nodes=0, bound_pruned=0, leaves=0, worst=(1e9, None), fails=[],
                  stack=[tuple((LO[j], HI[j]) for j in AX)])
    st['stack'] = [tuple((max(LO[j], a), min(HI[j], b)) for j, (a, b) in zip(AX, node)) for node in st['stack']]
    st['stack'] = [node for node in st['stack'] if all(hi > lo for lo, hi in node)]
    if minw and st['fails']:
        # leaves recorded at a coarser cell width are re-opened at the finer one: each is re-pushed as a cell of the OLD width
        old = R(sys.argv[4] if len(sys.argv) > 4 else 0.05)
        for f in st['fails']:
            st['stack'].append(tuple((max(LO[j], R(f['q'][j]) - old), min(HI[j], R(f['q'][j]) + old)) for j in AX))
        print('re-opened %d leaves recorded at 0.05 deg for refinement at %g deg' % (len(st['fails']), minw), flush=True)
        st['fails'] = []
        st['leaves'] = 0
    a, b = pair
    tag = body_tag(links)
    V = {n: np.asarray(links[n][0], float) for n in links}
    done = 0
    while st['stack'] and done < budget:
        node = st['stack'].pop(); st['nodes'] += 1; done += 1
        q = {j: 0.5 * (node[i][0] + node[i][1]) for i, j in enumerate(AX)}
        half = {j: 0.5 * (node[i][1] - node[i][0]) for i, j in enumerate(AX)}
        bound = sum(rm[j] * half[j] for j in js)
        P, _c = asm.pose(q)
        d = FD.mesh_distance_culled((K.apply(P[a], V[a]), links[a][1]), (K.apply(P[b], V[b]), links[b][1]))
        if d - bound > 0:
            st['bound_pruned'] += 1
            if d - bound < st['worst'][0]:
                st['worst'] = (d - bound, {j: float(np.degrees(q[j])) for j in q})
            continue
        if max(half.values()) <= MINW:
            st['leaves'] += 1
            st['fails'].append(dict(gap=d, bound=bound, q={j: float(np.degrees(q[j])) for j in q}))
            continue
        j = max(js, key=lambda x: rm[x] * half[x]); i = AX.index(j)
        lo, hi = node[i]; mid = 0.5 * (lo + hi)
        n1 = list(node); n1[i] = (lo, mid)
        n2 = list(node); n2[i] = (mid, hi)
        st['stack'].append(tuple(n1)); st['stack'].append(tuple(n2))
        if st['nodes'] % 20 == 0:
            pickle.dump(st, open(ckpt, 'wb'))
            mirror(st, ckpt, tag, k)
    pickle.dump(st, open(ckpt, 'wb'))
    mirror(st, ckpt, tag, k)
    left = len(st['stack'])
    print('%s nodes %d  bound-pruned %d  unresolved leaves %d  queue %d  worst margin %.3f mm at %s  %s' % (
        k, st['nodes'], st['bound_pruned'], st['leaves'], left, st['worst'][0], st['worst'][1],
        'CERTIFIED' if (left == 0 and not st['fails']) else ('IN PROGRESS' if left else 'FAILS')), flush=True)
    return st


if __name__ == '__main__':
    links = pickle.load(open('/tmp/lamp_links.pkl', 'rb'))
    pair = tuple(sys.argv[1].split('-')) if len(sys.argv) > 1 else ('base', 'shade')
    budget = int(sys.argv[2]) if len(sys.argv) > 2 else 80
    minw = float(sys.argv[3]) if len(sys.argv) > 3 else None
    if len(sys.argv) > 4:
        import builtins; builtins.OLDW = float(sys.argv[4])
    run(links, pair, budget, minw=minw)
