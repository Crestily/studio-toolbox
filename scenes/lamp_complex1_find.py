"""Contact finder on the lamp: sweep the declared joint box for every non-adjacent pair, then MINIMISE wherever the motion
bound admits a zero. A finder, not a certificate - but it runs BEFORE any certificate sweep, so that a fault cannot hide
outside the region the last fault happened to be in.

What was measured, and why this file does not use a cheap vertex surrogate:
  The intended cheap surrogate was the smallest vertex-to-vertex distance between the posed meshes. Its bias against the
  exact surface distance on this pair is the sum of the two bodies' longest triangle edges, which is 92.2 mm (base 72.0 +
  shade 20.2 mm). A 92 mm one-sided error cannot locate a contact whose true distance is a micron, so the surrogate was
  dropped. What replaced it is the same EXACT distance with a cheaper candidate-pair enumeration (core/fastdist1.py):
  0.027 s a pose within 50 mm of contact against 1.5 s for the unculled routine, identical values.

Two cheap prunes remain, and both are conservative in the direction that matters:
  * a coarse cell is SKIPPED when the gap between the two posed axis-aligned boxes already exceeds the cell's motion
    bound, because then no pose in the cell can touch (1 ms instead of a distance evaluation);
  * the distance is only ever evaluated where it is needed: cell centres, then the descent, then the distinct candidates.

CHUNKED AND RESUMABLE: state goes to /tmp/findstate_<pair>.json after every chunk, and a call that runs out of budget says
where to resume instead of losing the run.

Usage:
  python3 scenes/lamp_complex1_find.py [pair ...] [--budget SEC] [--chunk N] [--cells N] [--reset]
  python3 scenes/lamp_complex1_find.py base-shade --seeds-only 60,135,59.90     # minimiser self-check, no box sweep
"""
import os, sys, json, time, pickle, datetime, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import kinem1 as K, fastdist1 as FD, contactfind1 as CF
import lamp_complex1_g4b as G

R = np.radians
LO = dict(j_base=R(0.0), j_elbow=R(0.0), j_head=R(-30.0))
HI = dict(j_base=R(115.0), j_elbow=R(135.0), j_head=R(90.0))
PAIRS = [('base', 'arm2'), ('base', 'shade'), ('arm1', 'shade')]
COARSE = 30.0
MINSTEP = 0.01


def max_edge(V, F):
    """Longest triangle edge in the REST frame. Rigid motion preserves lengths, so this is the vertex surrogate's bias."""
    T = np.asarray(V, float)[np.asarray(F)]
    return float(max(np.linalg.norm(T[:, i] - T[:, j], axis=1).max() for i, j in ((0, 1), (1, 2), (2, 0))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pairs', nargs='*')
    ap.add_argument('--budget', type=float, default=80.0)
    ap.add_argument('--chunk', type=int, default=6)
    ap.add_argument('--cells', type=int, default=60)
    ap.add_argument('--max-sur', type=int, default=260)
    ap.add_argument('--max-ex', type=int, default=1, help='dist_sur IS dist_ex here, so the polish only confirms')
    ap.add_argument('--polish-step', type=float, default=2.0)
    ap.add_argument('--seeds-only', default=None, help='b,e,h in degrees: minimiser self-check from one pose, no box sweep')
    ap.add_argument('--reset', action='store_true')
    ap.add_argument('--links', default='/tmp/lamp_links.pkl', help='which body: the current one, or an archived one for a positive case')
    a = ap.parse_args()

    print('contact finder %s  box base 0-115, elbow 0-135, head -30-90 deg  coarse %g deg  load %s'
          % (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), COARSE,
             open('/proc/loadavg').read().split()[0]), flush=True)
    links = pickle.load(open(a.links, 'rb'))
    print('body: %s' % a.links, flush=True)
    asm, rm = G.setup(links)
    V = {n: np.asarray(links[n][0], float) for n in links}
    edge = {n: max_edge(V[n], links[n][1]) for n in links}

    want = a.pairs or ['%s-%s' % p for p in PAIRS]
    out = []
    for pa, pb in PAIRS:
        key = '%s-%s' % (pa, pb)
        if key not in want:
            continue
        print('%s  (vertex-surrogate bias would be %.2f mm: not used, see the header)'
              % (key, edge[pa] + edge[pb]), flush=True)

        def posed(q, pa=pa, pb=pb):
            P, _c = asm.pose(q)
            return K.apply(P[pa], V[pa]), K.apply(P[pb], V[pb])

        def dex(q, pa=pa, pb=pb):
            Va, Vb = posed(q)
            return FD.mesh_distance_culled((Va, links[pa][1]), (Vb, links[pb][1]))

        def bound(half, pa=pa, pb=pb):
            return sum(rm[j] * half[j] for j in G.PAIRS[(pa, pb)])

        def skip(q, bnd):
            """True only when the box gap alone already exceeds the cell's motion bound: then no pose in the cell touches."""
            Va, Vb = posed(q)
            gap = np.maximum(np.maximum(Vb.min(0) - Va.max(0), Va.min(0) - Vb.max(0)), 0.0)
            return float(np.linalg.norm(gap)) > bnd

        statepath = '/tmp/findstate_%s.json' % key
        st = None
        if a.seeds_only:
            b, e, h = [float(x) for x in a.seeds_only.split(',')]
            q = {'j_base': R(b), 'j_elbow': R(e), 'j_head': R(h)}
            print('  SELF-CHECK from base %.3f / elbow %.3f / head %.3f deg: exact distance there is %.6f mm'
                  % (b, e, h, dex(q)), flush=True)
            st = CF.new_state()
            st['coarse_done'] = True
            st['coarse_i'] = 1
            st['flagged'] = [[dex(q), q]]
            st['phase'] = 'starts'
        elif os.path.exists(statepath) and not a.reset:
            st = json.load(open(statepath))
            print('  resuming: phase %s, cells %d, starts %d/%d, polish %d'
                  % (st['phase'], st['coarse_i'], st['start_i'], len(st['flagged']), st['polish_i']), flush=True)
        t0 = time.time()
        while True:
            st, contacts, done = CF.find_contacts(dex, dex, bound, LO, HI, state=st, coarse_deg=COARSE,
                                                  min_step_deg=MINSTEP, bias_mm=0.0, max_sur_evals=a.max_sur,
                                                  max_ex_evals=a.max_ex, starts_per_chunk=a.chunk,
                                                  cells_per_chunk=a.cells, cheap_skip=skip, zero_is_floor=True,
                                                  polish_step_deg=a.polish_step)
            json.dump(st, open(statepath, 'w'))
            if done or time.time() - t0 > a.budget:
                break
        print('  %s  load %s' % ('FINISHED' if done else
                                'NOT FINISHED, resume from here (phase %s, cells %d, starts %d/%d, polish %d)'
                                % (st['phase'], st['coarse_i'], st['start_i'], len(st['flagged']), st['polish_i']),
                                open('/proc/loadavg').read().split()[0]), flush=True)
        out.append(dict(pair=key, done=done, contacts=st['contacts'], flagged=len(st['flagged']),
                        skipped=st['skipped'], evals_sur=st['evals_sur'], evals_ex=st['evals_ex']))
        if a.seeds_only:
            break

    if all(o['done'] for o in out) and not a.seeds_only:
        path = os.path.join(HERE, '..', 'data', 'lamp_contacts.json')
        json.dump(dict(when=datetime.datetime.now().isoformat(timespec='seconds'), coarse_deg=COARSE,
                       box=dict(base=[0.0, 115.0], elbow=[0.0, 135.0], head=[-30.0, 90.0]),
                       pairs=out), open(path, 'w'), indent=1)
        print('wrote %s' % os.path.relpath(path, os.path.join(HERE, '..')), flush=True)


if __name__ == '__main__':
    main()
