"""gate.py: repo-wide mesh gate. Measures, never changes geometry.

  python3 scripts/gate.py [paths...]      default: every exports/*.npz. One row per array:
  name, n_verts, n_faces, components, boundary_edges, non_manifold_edges, inconsistent_winding_edges,
  min_edge_m, max_edge_m, bbox_m, volume_m3 (blank unless closed), content hash.
  Exit 1 if any array is not a closed manifold; failing names print first.
  --record   write per-array content hashes to gate_hashes.json (repo root)
  --compare  re-hash and name any array whose content changed since --record (the stage-order assertion:
             a later stage silently overwriting an earlier stage's array shows up here by name)

DECLARED VALUES, second half: scenes print, before building, every number they rely on, name and unit.
Use declare(name, value, unit) from this file - a printed block, not a framework:
  from gate import declare        # or copy the three lines; scripts is already on the scene path
  declare('crown radius', 7.5, 'm')
A number in a report that is not in the header is a guess, and anyone can see it.
"""
import sys, os, glob, json, hashlib
import numpy as np


def declare(name, value, unit=''):
    print('DECLARE %-28s %s %s' % (name, value, unit))


def _edge_stats(F):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    key = np.sort(e, 1)
    key, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    boundary = int((cnt == 1).sum())
    nonman = int((cnt > 2).sum())
    # winding: for 2-count edges, the two directed instances must run opposite ways
    same_dir = 0
    if (cnt == 2).any():
        d = {}
        for i, (a, b) in enumerate(e):
            d.setdefault(tuple(sorted((a, b))), []).append(1 if a < b else -1)
        same_dir = sum(1 for v in d.values() if len(v) == 2 and v[0] == v[1])
    return boundary, nonman, same_dir


def _components(nv, F):
    parent = list(range(nv))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for a, b, c in F:
        ra, rb, rc = find(a), find(b), find(c)
        if ra != rb: parent[rb] = ra
        if ra != rc: parent[rc] = ra
    used = np.unique(F)
    return len({find(int(u)) for u in used})


def array_row(name, V, F):
    V = np.asarray(V, float); F = np.asarray(F, np.int64)
    boundary, nonman, same_dir = _edge_stats(F)
    comps = _components(len(V), F)
    el = np.linalg.norm(V[F[:, 0]] - V[F[:, 1]], axis=1)
    el = np.concatenate([el, np.linalg.norm(V[F[:, 1]] - V[F[:, 2]], axis=1), np.linalg.norm(V[F[:, 2]] - V[F[:, 0]], axis=1)])
    bb = V.max(0) - V.min(0)
    closed = boundary == 0 and nonman == 0
    vol = ''
    if closed:
        a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        vol = '%.4g' % abs((a * np.cross(b, c)).sum() / 6.0)
    h = hashlib.sha1(np.ascontiguousarray(V).tobytes() + np.ascontiguousarray(F).tobytes()).hexdigest()[:10]
    ok = closed and same_dir == 0
    return dict(name=name, nv=len(V), nf=len(F), comps=comps, boundary=boundary, nonman=nonman,
                winding=same_dir, emin='%.3g' % el.min(), emax='%.3g' % el.max(),
                bbox='%.3gx%.3gx%.3g' % tuple(bb), volume=vol, hash=h, ok=ok)


def rows_for_file(path):
    z = np.load(path)
    out = []
    for k in z.files:
        if k.endswith('_F'):
            g = k[:-2]
            out.append(array_row(os.path.basename(path) + ':' + g, z[g + '_V'], z[k]))
    return out


def main():
    args = [a for a in sys.argv[1:]]
    record = '--record' in args; compare = '--compare' in args
    args = [a for a in args if not a.startswith('--')]
    paths = args or sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'exports', '*.npz')))
    sidecar = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'gate_hashes.json')
    rows = []
    for p in paths:
        rows += rows_for_file(p)
    if record:
        db = json.load(open(sidecar)) if os.path.exists(sidecar) else {}
        for r in rows: db[r['name']] = r['hash']
        json.dump(db, open(sidecar, 'w'), indent=1, sort_keys=True)
        print('recorded %d hashes -> %s' % (len(rows), sidecar))
    if compare:
        db = json.load(open(sidecar)) if os.path.exists(sidecar) else {}
        for r in rows:
            old = db.get(r['name'])
            if old is None: print('NEW     %s (no recorded hash)' % r['name'])
            elif old != r['hash']: print('CHANGED %s  %s -> %s' % (r['name'], old, r['hash']))
    bad = [r for r in rows if not r['ok']]
    if bad:
        print('FAILING ARRAYS: %s' % ', '.join(r['name'] for r in bad))
    print('%-34s %8s %8s %5s %5s %5s %5s %8s %8s %-22s %10s %s' %
          ('array', 'verts', 'faces', 'comp', 'bnd', 'nonm', 'wind', 'min_e', 'max_e', 'bbox_m', 'vol_m3', 'hash'))
    for r in rows:
        print('%-34s %8d %8d %5d %5d %5d %5d %8s %8s %-22s %10s %s' %
              (r['name'], r['nv'], r['nf'], r['comps'], r['boundary'], r['nonman'], r['winding'],
               r['emin'], r['emax'], r['bbox'], r['volume'], r['hash']))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
