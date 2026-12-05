"""gate.py: repo-wide mesh gate. Measures, never changes geometry.

  python3 scripts/gate.py [paths...]      default: every exports/*.npz. One row per array:
  name, n_verts, n_faces, components, boundary_edges, non_manifold_edges, inconsistent_winding_edges,
  min_edge_m, max_edge_m, bbox_m, volume_m3 (blank unless closed), content hash.
  Exit 1 if any array is not a closed manifold; failing names print first.
  --record   write per-array content hash and verdict to gate_hashes.json (repo root)
  --compare  re-hash and name any array whose content changed since --record (the stage-order assertion:
             a later stage silently overwriting an earlier stage's array shows up here by name)
  --check    regression gate for commit.sh: exit 1 only if an array is OPEN that was NOT open at --record
             (a known-open array being fixed is progress, not a failure; a NEW open array blocks the push).
             Known-open arrays are printed loudly so nobody mistakes the pass for a clean repo.

DECLARED VALUES, second half: scenes print, before building, every number they rely on, name and unit.
Use declare(name, value, unit) from this file - a printed block, not a framework:
  from gate import declare        # or copy the three lines; scripts is already on the scene path
  declare('crown radius', 7.5, 'm')
A number in a report that is not in the header is a guess, and anyone can see it.
"""
import sys, os, glob, json, hashlib
import numpy as np


DECLARED = []


def declare(name, value, unit=''):
    """Print a declared number and record it, so sheet1 can put the block on the picture."""
    DECLARED.append((name, value, unit))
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


def _component_ids(nv, F):
    parent = list(range(nv))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for a, b, c in F:
        ra, rb, rc = find(a), find(b), find(c)
        if ra != rb: parent[rb] = ra
        if ra != rc: parent[rc] = ra
    fid = np.array([find(int(a)) for a in F[:, 0]])       # face -> component root (any of its vertices)
    return fid


def _components(nv, F):
    return len(np.unique(_component_ids(nv, F)))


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
    # per-component closedness: name the open component, not just the group
    fid = _component_ids(len(V), F)
    roots = list(np.unique(fid))
    ekey = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    _, inv_e, cnt_e = np.unique(ekey, axis=0, return_inverse=True, return_counts=True)
    open_bnd = np.zeros(len(roots), int)
    # boundary edge -> owning component (both directed instances belong to the same face)
    face_of_edge = np.concatenate([np.arange(len(F))] * 3)
    bo = cnt_e[inv_e.ravel()] == 1
    for fi in face_of_edge[bo]:
        cid = fid[fi]
        open_bnd[roots.index(cid)] += 1
    comp_closed = open_bnd == 0
    open_list = []
    for ci, cid in enumerate(roots):
        if not comp_closed[ci]:
            sel = fid == cid
            cv = V[np.unique(F[sel])]
            cb = cv.max(0) - cv.min(0)
            open_list.append('component %d open, %d boundary edges, bbox %s' % (ci, open_bnd[ci], 'x'.join('%.3g' % x for x in cb)))
    if not comp_closed.all():
        verdict = 'OPEN'
    elif len(roots) > 1:
        verdict = 'ASSEMBLY'
    else:
        verdict = 'CLOSED'
    ratio = el.max() / max(el.min(), 1e-300)
    med = float(np.median(el))
    ue = np.linalg.norm(V[np.unique(ekey, axis=0)[:, 0]] - V[np.unique(ekey, axis=0)[:, 1]], axis=1)
    sliver = int((ue < 0.01 * med).sum())
    ok = closed and same_dir == 0
    return dict(name=name, nv=len(V), nf=len(F), comps=comps, boundary=boundary, nonman=nonman,
                winding=same_dir, emin='%.3g' % el.min(), emax='%.3g' % el.max(),
                ratio='%.3g' % ratio, sliver=sliver, ncomp=len(roots), nclosed=int(comp_closed.sum()),
                open_list=open_list, verdict=verdict,
                bbox='%.3gx%.3gx%.3g' % tuple(bb), volume=vol, hash=h, ok=ok)


def unreadable_row(path, e):
    """A file the gate cannot open, as a NAMED failure. A gate that dies cannot report its own reason: an unreadable input is
    exactly the class of fault the gate exists to find, so it is a row like any other and it blocks, in the open.
    How this was found: exports/twr1_mesh.npz was written and committed in the same step (eee6c78) and git stored it
    half-written - PK header intact, no end-of-central-directory record, 5,891,720 bytes in the committed object - so
    np.load raised BadZipFile at the top of this file and the gate exited with no reason attached."""
    return dict(name=os.path.basename(path), nv=0, nf=0, comps=0, boundary=0, nonman=0, winding=0,
                emin='-', emax='-', ratio='-', sliver=0, ncomp=0, nclosed=0,
                open_list=['%s could not be opened (%s: %s) - the bytes are not a readable npz. A file written and committed in '
                           'the same step can be committed half-written: write it, close it, open it, then commit it.'
                           % (path, type(e).__name__, e)],
                verdict='UNREADABLE', bbox='-', volume='', hash='-', ok=False)


def rows_for_file(path):
    out = []
    try:
        z = np.load(path)
        files = list(z.files)
        # Merged/pieces invariant: a file carrying both forms that disagrees between them never reaches main.
        try:
            from mesh_npz import check_npz, MeshConsistencyError
            check_npz(path)
        except MeshConsistencyError as e:
            out.append(dict(name=os.path.basename(path), nv=0, nf=0, comps=0, boundary=0, nonman=0,
                            winding=0, emin='-', emax='-', ratio='-', sliver=0, ncomp=0, nclosed=0,
                            open_list=[str(e)], verdict='MERGE-MISMATCH', bbox='-', volume='', hash='-', ok=False))
        for k in files:
            if k.endswith('_F'):
                g = k[:-2]
                out.append(array_row(os.path.basename(path) + ':' + g, z[g + '_V'], z[k]))
    except Exception as e:                      # any failure to read is the same named failure
        out.append(unreadable_row(path, e))
    return out


def main():
    args = [a for a in sys.argv[1:]]
    record = '--record' in args; compare = '--compare' in args; check = '--check' in args
    args = [a for a in args if not a.startswith('--')]
    paths = args or sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'exports', '*.npz')))
    sidecar = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'gate_hashes.json')
    rows = []
    for p in paths:
        rows += rows_for_file(p)
    # A clean run says how much it actually looked at, so silence is never mistaken for a pass over nothing.
    _unreadable = [r for r in rows if r['verdict'] == 'UNREADABLE']
    print('opened %d of %d files, %d could not be opened' % (len(paths) - len(_unreadable), len(paths), len(_unreadable)))
    if record:
        db = json.load(open(sidecar)) if os.path.exists(sidecar) else {}
        for r in rows: db[r['name']] = dict(hash=r['hash'], verdict=r['verdict'])
        json.dump(db, open(sidecar, 'w'), indent=1, sort_keys=True)
        print('recorded %d hashes -> %s' % (len(rows), sidecar))
    if compare:
        db = json.load(open(sidecar)) if os.path.exists(sidecar) else {}
        for r in rows:
            old = db.get(r['name'])
            oldh = old.get('hash') if isinstance(old, dict) else old
            if oldh is None: print('NEW     %s (no recorded hash)' % r['name'])
            elif oldh != r['hash']: print('CHANGED %s  %s -> %s' % (r['name'], oldh, r['hash']))
    if check:
        db = json.load(open(sidecar)) if os.path.exists(sidecar) else {}
        unreadable = [r for r in rows if r['verdict'] == 'UNREADABLE']
        if unreadable:
            print('UNREADABLE INPUTS - push blocked (a file the gate cannot open is a failure it reports, not an exception that ends it):')
            for r in unreadable:
                print('    %s' % (r['open_list'][0] if r['open_list'] else r['name']))
            sys.exit(1)
        mismatch = [r for r in rows if r['verdict'] == 'MERGE-MISMATCH']
        if mismatch:
            print('MERGED/PIECES MISMATCH - push blocked (the file disagrees with itself; no recorded state grandfathers this):')
            for r in mismatch:
                print('    %s: %s' % (r['name'], r['open_list'][0] if r['open_list'] else ''))
            sys.exit(1)
        new_bad = [r for r in rows if r['verdict'] == 'OPEN'
                   and (db.get(r['name']) or {}).get('verdict') != 'OPEN']
        known = [r for r in rows if r['verdict'] == 'OPEN' and r not in new_bad]
        if known:
            print('KNOWN-OPEN (recorded as open; not blocking): %s' % ', '.join(r['name'] for r in known))
        if new_bad:
            print('NEW OPEN ARRAYS - push blocked: %s' % ', '.join(r['name'] for r in new_bad))
            for r in new_bad:
                print('    %s: %d boundary edges, %d non-manifold, %d flipped, %s' %
                      (r['name'], r['boundary'], r['nonman'], r['winding'], '; '.join(r['open_list']) or 'no per-component detail'))
            sys.exit(1)
        sys.exit(0)
    bad = [r for r in rows if not r['ok']]
    if bad:
        print('FAILING ARRAYS: %s' % ', '.join(r['name'] for r in bad))
    print('%-34s %8s %8s %5s %5s %5s %5s %8s %8s %8s %6s %-22s %10s %-8s %s' %
          ('array', 'verts', 'faces', 'comp', 'bnd', 'nonm', 'wind', 'min_e', 'max_e', 'ratio', 'sliv', 'bbox_m', 'vol_m3', 'verdict', 'hash'))
    for r in rows:
        print('%-34s %8d %8d %5d %5d %5d %5d %8s %8s %8s %6d %-22s %10s %-8s %s' %
              (r['name'], r['nv'], r['nf'], r['comps'], r['boundary'], r['nonman'], r['winding'],
               r['emin'], r['emax'], r['ratio'], r['sliver'], r['bbox'], r['volume'], r['verdict'], r['hash']))
        if r['open_list']:
            print('    %d of %d components closed; %s' % (r['nclosed'], r['ncomp'], '; '.join(r['open_list'])))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
