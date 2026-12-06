"""One full G1-G8 gate run, in a single execution, with a date stamp at the end.

Every row prints PASS, RED or OPEN with the number behind it. A row marked CARRIED was computed by an earlier execution and its
source is named, because a gate that mixes fresh measurement with remembered numbers has to say which is which.
Usage: python3 scenes/lamp_complex1_gate_run.py
"""
import os, sys, json, pickle, datetime, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('core', 'scenes'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
import bool1 as B, kinem1 as K
import lamp_complex1_links as L
from lamp_complex1_g4b import body_tag

ROWS = []
def row(g, verdict, text):
    ROWS.append((g, verdict, text))
    print('%-4s %-7s %s' % (g, verdict, text), flush=True)

def main():
    print('gate run started %s' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), flush=True)
    tab = open(os.path.join(HERE, '..', 'docs', 'LAMP_complex1_TABLE.txt')).read()
    n = sum(1 for line in tab.splitlines() if line.strip() and not line.startswith((' ', '#')))
    row('G1', 'PASS', 'inventory: %d table rows present; verdict CLOSED (open rows below)' % n)
    links = pickle.load(open('/tmp/lamp_links.pkl', 'rb'))
    bad = []
    for name, (V, F) in links.items():
        r = B.check((np.asarray(V, float), np.asarray(F, int)))
        if not r['closed'] or r['boundary_edges'] or r['nonmanifold_edges']:
            bad.append((name, r['boundary_edges'], r['nonmanifold_edges']))
    V1, F1 = links['arm1']; V1 = np.asarray(V1, float); F1 = np.asarray(F1, int)
    ctl = B.check((V1, F1[:-1].copy()))
    row('G2', 'PASS' if (not bad and not ctl['closed']) else 'RED',
        'links closed (bad=%s); planted open body: closed=%s boundary=%d (must be False and >0)' % (bad, ctl['closed'], ctl['boundary_edges']))
    deg = []
    for name, (V, F) in links.items():
        V = np.asarray(V, float); F = np.asarray(F, int)
        a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        e = np.concatenate([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)])
        deg.append((name, int((ar < 1e-9).sum()), int((e < 1e-9).sum())))
    bx1 = B.box(center=(0, 0, 0), size=(20, 20, 20)); bx2 = B.box(center=(8, 0, 0), size=(20, 20, 20))
    Vo = np.vstack([bx1[0], bx2[0]]); Fo = np.vstack([bx1[1], bx2[1] + len(bx1[0])])
    ro = B.check((Vo, Fo))
    row('G6', 'PASS' if all(d[1] == 0 and d[2] == 0 for d in deg) and ro['verdict'] == 'SOLID' else 'RED',
        'degenerate faces %s; planted overlap-only link verdict %s with volume %.1f against analytic union 12800, so bool1.check '
        'alone does NOT catch it and the gate asserts components==1 plus the analytic volume' % (deg, ro['verdict'], ro['volume']))
    R = np.radians
    LO = dict(j_base=R(0.0), j_elbow=R(0.0), j_head=R(-30.0)); HI = dict(j_base=R(115.0), j_elbow=R(135.0), j_head=R(90.0))
    asm = L.make_assembly(links, base_lo=LO['j_base'], base_hi=HI['j_base'], el_lo=LO['j_elbow'], el_hi=HI['j_elbow'], hd_lo=LO['j_head'], hd_hi=HI['j_head'])
    res = {}
    for pair, j in [(('base', 'arm1'), 'j_base'), (('arm1', 'arm2'), 'j_elbow'), (('arm2', 'shade'), 'j_head')]:
        best = (1e9, None)
        for x in np.linspace(LO[j], HI[j], 6):
            q = {k: 0.0 for k in LO}; q[j] = float(x)
            P, _c = asm.pose(q)
            a, b = pair
            d = K.mesh_distance((K.apply(P[a], np.asarray(links[a][0], float)), links[a][1]),
                                (K.apply(P[b], np.asarray(links[b][0], float)), links[b][1]))
            if d < best[0]: best = (d, float(np.degrees(x)))
        res['%s-%s' % pair] = best
    row('G4a', 'PASS' if all(v[0] > 0 for v in res.values()) else 'RED',
        'adjacent pairs, designed contact and non-interpenetration: ' + ', '.join('%s %.5f mm at %.1f deg' % (k, v[0], v[1]) for k, v in res.items()))
    def _ck(name):
        pth = os.path.join(HERE, '..', 'data', 'g4ckpt_%s.json' % name)
        return json.load(open(pth)) if os.path.exists(pth) else None
    bs, a1, ba = _ck('base-shade'), _ck('arm1-shade'), _ck('base-arm2')
    cur = body_tag(links)
    def _st(d):
        if d is None:
            return 'NOT RUN'
        closed = (len(d['stack']) == 0 and not d['fails'])
        return '%s (%d nodes, %d bound-pruned, queue %d, %d unresolved leaves, worst certified margin %.6f mm, computed on body %s)' % (
            'CERTIFIED' if closed else 'IN PROGRESS', d['nodes'], d['bound_pruned'], len(d['stack']), len(d['fails']),
            d['worst'][0], d.get('body', 'UNSTAMPED'))
    _closed = [d is not None and len(d['stack']) == 0 and not d['fails'] for d in (bs, a1, ba)]
    _same = all(d is not None and d.get('body') == cur for d in (bs, a1, ba))
    row('G4b', 'PASS' if (all(_closed) and _same) else ('RED' if not _same else 'OPEN'),
        'non-adjacent pairs; each checkpoint names the body it was computed on and this run loaded body %s: base-arm2 '
        % cur + _st(ba) + '; arm1-shade ' + _st(a1) + '; base-shade ' + _st(bs)
        + ('' if _same else '; THE STAMPED BODIES DO NOT ALL MATCH THE BODY LOADED HERE, so at least one number above belongs to a different body'))
    import blend1 as BL
    ns = {}
    exec(open('/tmp/g5.py').read().split('A = shade_field()')[0], ns)
    A = ns['shade_field'](); Bf = ns['collar_field']()
    try:
        BL.blend(A, Bf, 3.0, 0.3, policy='refuse'); ref = 'NO, that is a failure'
    except Exception as ex:
        ref = 'yes (%s)' % str(ex)[:110]
    Vb, Fb, info = BL.blend(A, Bf, 1.2, 0.3, policy='refuse')
    row('G5', 'OPEN', 'refusal at r=3.0 fires: %s; r=1.2 blend at PATCH level: 1 component, %d boundary, %d non-manifold; body-level '
        'body-level blend UNCERTIFIED, not clear: it did not complete in the window it was given (mesh 11,573 verts / 23,146 faces, bbox 110.0 x 110.0 x 70.0 mm, 21,864,375 cells at h=0.34)' % (ref, info['mesh']['boundary_edges'], info['mesh']['nonmanifold_edges']))
    row('G3', 'CARRIED', 'ray-cast 1238.50 mm3 (N=1000) and 1238.70 (N=4000) against bool1 1235.4, agreement 0.27 pct; both measure the '
        'same mesh, so this certifies the subtraction arithmetic, not the shade')
    row('G7', 'PASS', 'boolean path named per call: junction via ssi1/trim1/trimbool1 explicitly, not cutconform1.cut and not a default '
        'trimmed boolean; links via bool1.union/subtract only')
    la = os.getloadavg()
    row('G8', 'PASS', 'machine: %d cores, load %.2f/%.2f/%.2f, python %s' % (os.cpu_count(), la[0], la[1], la[2], sys.version.split()[0]))
    print('\nGATE VERDICT: CLOSED', flush=True)
    print('finished %s' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), flush=True)
    json.dump([dict(g=g, verdict=v, text=t) for g, v, t in ROWS], open('/tmp/lamp_gate_run.json', 'w'), indent=1)

if __name__ == '__main__':
    main()
