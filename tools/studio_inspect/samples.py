"""Three self-built bodies with hand-written provenance. Units metre, z up."""
import numpy as np, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glbio import write_glb
from prov import sha256

def cube(s=1.0):
    h = s / 2; V = np.array([[x, y, z] for z in (-h, h) for y in (-h, h) for x in (-h, h)], float)
    F = np.array([[0,2,1],[1,2,3],[4,5,6],[5,7,6],[0,1,4],[1,5,4],[2,6,3],[3,6,7],[0,4,2],[2,4,6],[1,3,5],[3,7,5]])
    return V, F

def cylinder(r=0.4, h=1.2, n=96):
    th = np.arange(n) * 2 * np.pi / n; c = np.column_stack([r * np.cos(th), r * np.sin(th)])
    V = np.vstack([np.column_stack([c, np.full(n, -h / 2)]), np.column_stack([c, np.full(n, h / 2)])])
    F = []
    for i in range(n):
        j = (i + 1) % n; F += [[i, j, n + i], [j, n + j, n + i]]
    side = (V, np.array(F))
    cb = np.vstack([[0, 0, -h / 2], V[:n]]); cbF = np.array([[0, 1 + (i + 1) % n, 1 + i] for i in range(n)])
    ct = np.vstack([[0, 0, h / 2], V[n:]]); ctF = np.array([[0, 1 + i, 1 + (i + 1) % n] for i in range(n)])
    caps = (np.vstack([cb, ct]), np.vstack([cbF, ctF + len(cb)]))
    return side, caps

def block_with_hole(s=1.0, r=0.25, n=64):
    h = s / 2; th = np.arange(n) * 2 * np.pi / n; ca, sa = np.cos(th), np.sin(th)
    m = np.maximum(np.abs(ca), np.abs(sa)); P = np.column_stack([h * ca / m, h * sa / m]); C = np.column_stack([r * ca, r * sa])
    def ring(z): return np.column_stack([P, np.full(n, z)]), np.column_stack([C, np.full(n, z)])
    Pb, Cb = ring(-h); Pt, Ct = ring(h)
    V = np.vstack([Pb, Cb, Pt, Ct]); ob, ib, ot, it = 0, n, 2 * n, 3 * n
    outer = []; wall = []
    for i in range(n):
        j = (i + 1) % n
        outer += [[ob + i, ob + j, ib + j], [ob + i, ib + j, ib + i]]       # bottom annulus, facing down
        outer += [[ot + i, it + j, ot + j], [ot + i, it + i, it + j]]       # top annulus, facing up
        outer += [[ob + i, ot + j, ob + j], [ob + i, ot + i, ot + j]]       # outer walls
        wall += [[ib + i, ib + j, it + j], [ib + i, it + j, it + i]]        # hole wall, normals toward the axis
    Vi = V.copy(); Fo = np.array(outer); Fw = np.array(wall)
    return (V, Fo), (V, Fw)

def trim(V, F):
    u = np.unique(F); r = -np.ones(len(V), int); r[u] = np.arange(len(u)); return V[u], r[F]

def fix_orientation(regions):
    """flip every region so the whole body has positive signed volume, using the welded total"""
    allV = np.vstack([v for v, f in regions.values()]); tot = 0
    for v, f in regions.values():
        t = v[f]; tot += np.einsum('ij,ij->', t[:, 0], np.cross(t[:, 1], t[:, 2])) / 6
    return regions, tot

def git_state(repo):
    try:
        sha = subprocess.check_output(['git', '-C', repo, 'rev-parse', 'HEAD'], text=True).strip()
        dirty = bool(subprocess.check_output(['git', '-C', repo, 'status', '--porcelain'], text=True).strip())
    except Exception: sha, dirty = 'unknown', True
    return sha, not dirty

def make(outdir, repo='/tmp/studio-toolbox'):
    os.makedirs(outdir, exist_ok=True); sha, clean = git_state(repo); res = {}
    bodies = {}
    bodies['cube'] = {'regions': {'cube.form': cube(1.0)},
        'prov': [dict(id='cube.form', part='cube', state='user', rule=None, confidence=1.0, note='edge length 1.000 m given in the spec table row C1', location=None)],
        'gate': 'open', 'refusal': [], 'spec': 'sample-spec/cube-v1#C1'}
    side, caps = cylinder()
    bodies['cylinder'] = {'regions': {'cyl.side': side, 'cyl.caps': caps},
        'prov': [dict(id='cyl.side', part='cylinder', state='rule', rule='R-cyl-side', confidence=0.95, note='radius 0.40 m and height 1.20 m from the spec; 96 facets from the tessellation rule', location=None),
                 dict(id='cyl.caps', part='cylinder', state='assumed', rule=None, confidence=0.5, note='spec is silent on the end faces; flat discs assumed', location=None),
                 dict(id='cyl.fillet', part='cylinder', state='unresolved', rule=None, confidence=None, note='rim fillet radius not specified; proxy marks where it would go (top rim)', location=[[-0.4, -0.4, 0.5], [0.4, 0.4, 0.7]])],
        'gate': 'closed', 'refusal': ['cyl.fillet unresolved: rim fillet radius not in the spec table', 'cyl.caps assumed: flat end faces not confirmed'], 'spec': 'sample-spec/cylinder-v1#C2-C4'}
    form, wall = block_with_hole()
    bodies['block_hole'] = {'regions': {'blk.form': form, 'blk.hole': wall},
        'prov': [dict(id='blk.form', part='block', state='user', rule=None, confidence=1.0, note='1.00 m block with the flat top and bottom, per the spec', location=None),
                 dict(id='blk.hole', part='block', state='rule', rule='R-through-hole', confidence=0.9, note='through-hole 0.50 m diameter along z, centred; wall derived from the hole rule', location=None),
                 dict(id='blk.chamfer', part='block', state='unresolved', rule=None, confidence=None, note='edge treatment not specified and no location was given: listed, not drawn', location=None)],
        'gate': 'closed', 'refusal': ['blk.chamfer unresolved: edge treatment not in the spec table'], 'spec': 'sample-spec/block-hole-v1#C5-C7'}
    for name, b in bodies.items():
        d = os.path.join(outdir, name); os.makedirs(d, exist_ok=True)
        regs = {k: trim(*v) for k, v in b['regions'].items()}
        regs, vol = fix_orientation(regs)
        if vol < 0: regs = {k: (v, f[:, ::-1]) for k, (v, f) in regs.items()}
        glb = os.path.join(d, name + '.glb'); write_glb(glb, regs)
        parts = {}
        for r in b['prov']: parts.setdefault(r['part'], []).append(r['id'])
        P = {'schema': 'studio.provenance/0',
             'build': {'commit': sha, 'tree_clean': clean, 'mesh': name + '.glb', 'mesh_sha256': sha256(glb), 'spec_table': b['spec'], 'gate': b['gate'], 'gate_refusal': b['refusal']},
             'parts': [{'name': k, 'region_ids': v} for k, v in parts.items()], 'regions': b['prov']}
        json.dump(P, open(os.path.join(d, 'provenance.json'), 'w'), indent=1)
        res[name] = d
    return res
if __name__ == '__main__': print(make(sys.argv[1] if len(sys.argv) > 1 else '/tmp/si/samples'))
