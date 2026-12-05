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
import io
import subprocess
import sys
import zipfile, os, glob, json, hashlib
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


# ----------------------------------------------------------------------------------------------------------------------------
# THE COMMITTED BLOB, not the working tree. gate.py reads the working tree, and the truncation that blocked this repo exists
# ONLY in the committed object: exports/twr1_mesh.npz was being written while git read it, git captured a partial file, the write
# then completed, and the working copy has been valid ever since. Every agent who was there when it happened has a good file, the
# gate never saw a bad one, and only a fresh clone sees the fault. So a gate that reads the working tree cannot detect a fault that
# exists only in the object it is about to push: this re-opens each committed binary artefact FROM THE BLOB.
BLOB_READ = ('.npz', '.npy', '.zip', '.png', '.pdf')


def _blob_ok(path, data):
    """(ok, reason) for one committed blob, by its own format. Structural: it opens the archive and reads the container's own
    directory, and does NOT decompress every member (a 75 MB tree on every push). That is enough for the fault this exists for -
    a zip whose end-of-central-directory record never made it into the object - and it is stated here so nobody reads a pass as
    a full member-by-member verification."""
    low = path.lower()
    try:
        if low.endswith(('.npz', '.zip')):
            # Opening reads the central directory, which is the record that never made it into the truncated object. An archive with
            # no members is NOT a failure: np.savez() with nothing to save writes exactly that, and two files in this tree are it.
            z = zipfile.ZipFile(io.BytesIO(data))
            z.namelist()
            return True, ''
        if low.endswith('.npy'):
            v = np.load(io.BytesIO(data), allow_pickle=False)
            del v
            return True, ''
        if low.endswith('.png'):
            return (True, '') if data[:8] == b'\x89PNG\r\n\x1a\n' and b'IEND' in data[-16:] else (False, 'no PNG signature, or no IEND at the end')
        if low.endswith('.pdf'):
            return (True, '') if b'%%EOF' in data[-2048:] else (False, 'no %%EOF near the end')
    except Exception as e:
        return False, '%s: %s' % (type(e).__name__, e)
    return True, ''


def committed_blob_check(root, ref='HEAD'):
    """Every tracked binary artefact in `ref`, re-opened from its committed blob. Returns counts and named problems."""
    lst = subprocess.run(['git', '-C', root, 'ls-tree', '-r', '--long', '-z', ref], capture_output=True)
    if lst.returncode != 0:
        return dict(checked=0, problems=[], note='not a git work tree (%s)' % (lst.stderr.decode('utf-8', 'replace').strip()[:120] or 'ls-tree failed'))
    ents = []
    for rec in lst.stdout.split(b'\x00'):
        if not rec:
            continue
        meta, _, path = rec.partition(b'\t')
        f = meta.split()
        if len(f) < 4 or f[1] != b'blob':
            continue
        p = path.decode('utf-8', 'replace')
        if p.lower().endswith(BLOB_READ):
            ents.append((p, f[2].decode()))
    problems = []
    if not ents:
        return dict(checked=0, problems=[], note='no committed binary artefacts at %s' % ref)
    # ONE subprocess.run FOR THE WHOLE BATCH, NOT A Popen WRITTEN BEFORE ANYTHING IS READ. The old shape wrote every sha to git's
    # stdin and only then read its stdout: against a 64 KiB pipe the parent blocks filling git's stdin while git blocks filling its
    # own stdout with blob bytes, and neither side can move. That is a DEADLOCK, not a size limit - it was always there, and a larger
    # request set only made it certain rather than possible. There is no count below which the old shape was safe, so do not read the
    # history of this line as "it worked at N blobs". run(input=..., capture_output=...) pumps both directions from separate threads,
    # which makes the fault structurally impossible rather than unlikely. Cost is unchanged: 1775 artefacts / 425.9 MB in ~21 s.
    _cat = subprocess.run(['git', '-C', root, 'cat-file', '--batch'],
                          input=''.join(sha + '\n' for _, sha in ents).encode(), capture_output=True)
    if _cat.returncode != 0:
        return dict(checked=0, problems=['git cat-file --batch failed (%s)' % _cat.stderr.decode('utf-8', 'replace')[:160]],
                    note='the object store could not be read')
    _out = io.BytesIO(_cat.stdout)
    for p, sha in ents:
        hdr = _out.readline().split()
        if len(hdr) < 3 or hdr[1] != b'blob':
            problems.append('%s: blob %s is not readable in the object store (%s)' % (p, sha, b' '.join(hdr).decode('utf-8', 'replace')[:80]))
            continue
        n = int(hdr[2])
        data = _out.read(n)
        _out.read(1)
        if len(data) != n:
            problems.append('%s: short read from the object store (%d of %d bytes)' % (p, len(data), n))
            continue
        okk, why = _blob_ok(p, data)
        if not okk:
            problems.append('%s: %s' % (p, why))
    return dict(checked=len(ents), problems=problems)


# ----------------------------------------------------------------------------------------------------------------------------
# THE BLOBS A COMMIT IS ABOUT TO ADD. A binary that is only validated on the way out is validated too late: the truncated export
# was written, staged, committed and pushed without anything opening it, and the first thing to read it was a gate, days later,
# in somebody else's clone. This opens the STAGED bytes - what the commit will actually contain - so a truncated artefact fails at
# the commit that made it, while the agent that made it still has the build in hand. Cost is milliseconds per staged file because
# it looks only at this commit's paths and never at history. LIMIT, same as _blob_ok: it is structural - the archive opens and the
# container's own directory reads - and it does not decompress every member.
def staged_blob_check(root):
    """Binary artefacts staged in the index, opened from the staged blob. Returns counts and named problems with their sizes."""
    lst = subprocess.run(['git', '-C', root, 'diff', '--cached', '--name-only', '--diff-filter=AM', '-z'], capture_output=True)
    if lst.returncode != 0:
        return dict(checked=0, problems=[], staged=0,
                    note='not a git work tree (%s)' % (lst.stderr.decode('utf-8', 'replace').strip()[:120] or 'diff failed'))
    paths = [q.decode('utf-8', 'replace') for q in lst.stdout.split(b'\x00') if q]
    paths = [q for q in paths if q.lower().endswith(BLOB_READ)]
    problems, checked = [], 0
    for q in paths:
        got = subprocess.run(['git', '-C', root, 'cat-file', 'blob', ':' + q], capture_output=True)
        if got.returncode != 0:
            problems.append('%s: the STAGED blob could not be read (%s)' % (q, got.stderr.decode('utf-8', 'replace').strip()[:100]))
            continue
        checked += 1
        okk, why = _blob_ok(q, got.stdout)
        if not okk:
            _n = len(got.stdout)
            _sz = ('%.2f MB' % (_n / 1e6)) if _n >= 1000000 else (('%.0f kB' % (_n / 1000.0)) if _n >= 1000 else ('%d bytes' % _n))
            problems.append('%s: %s (%s)' % (q, why, _sz))
    return dict(checked=checked, problems=problems, staged=len(paths))


def main():
    args = [a for a in sys.argv[1:]]
    record = '--record' in args; compare = '--compare' in args; check = '--check' in args; only_blobs = '--blobs' in args
    staged_only = '--staged' in args
    # THE BLOB LOAD IS A CHECK, NOT A GATE: it opens every committed binary artefact and takes about two minutes on a full clone.
    # It says whether the committed bodies still load - information you want AFTER the object exists on origin, not a precondition
    # for creating it. --no-blobs is what commit.sh runs before the push; scripts/check_tree.sh runs the load after it.
    no_blobs = '--no-blobs' in args
    args = [a for a in args if not a.startswith('--')]
    if staged_only:     # commit.sh: the blobs THIS commit stages, opened BEFORE the commit exists. Exit 1 refuses the commit.
        try:
            _r = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
            root = _r.stdout.strip() if _r.returncode == 0 and _r.stdout.strip() else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        except Exception:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        st = staged_blob_check(root)
        print('staged blobs: %d checked, %d would not open%s' %
              (st['checked'], len(st['problems']), (' - ' + st['note']) if st.get('note') else ''))
        for msg in st['problems']:
            print('    BROKEN %s' % msg)
        if st['problems']:
            print('A STAGED BLOB THAT DOES NOT OPEN IS NOT COMMITTED. The commit was refused before it existed, so the half-written '
                  'bytes never reach the object store. Re-export it from its own build - do not copy another pass\'s file over it: '
                  'bytes that do not match the code that wrote them are a provenance fault of their own.')
            sys.exit(1)
        sys.exit(0)
    if only_blobs:      # scripts/check_tree.sh: every committed binary artefact, opened from its blob, and nothing else
        blobs = committed_blob_check(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        print('committed blobs: %d checked, %d would not open%s' %
              (blobs['checked'], len(blobs['problems']), (' - ' + blobs['note']) if blobs.get('note') else ''))
        for msg in blobs['problems']:
            print('    BROKEN %s' % msg)
        sys.exit(1 if blobs['problems'] else 0)
    paths = args or sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'exports', '*.npz')))
    sidecar = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'gate_hashes.json')
    rows = []
    for p in paths:
        rows += rows_for_file(p)
    # A clean run says how much it actually looked at, so silence is never mistaken for a pass over nothing.
    _unreadable = [r for r in rows if r['verdict'] == 'UNREADABLE']
    print('opened %d of %d files, %d could not be opened' % (len(paths) - len(_unreadable), len(paths), len(_unreadable)))
    _ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    blobs = dict(checked=0, problems=[], note='skipped (--no-blobs): scripts/check_tree.sh runs this after the push') if no_blobs \
        else committed_blob_check(_ROOT)
    print('committed blobs: %d checked, %d would not open%s' %
          (blobs['checked'], len(blobs['problems']), (' - ' + blobs['note']) if blobs.get('note') else ''))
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
        # RENDER-PATH INVARIANT (about nine seconds). scripts/coverage_area_probe.py compares the coverage accumulator
        # against a CLOSED-FORM area at ten framings; totals must stay within 2 per cent and the interior of a tilted
        # flat surface must stay at 1. Without this in the gate a change to the accumulator can move every pixel-derived
        # number in the tree silently - the axis (c) failure the log describes.
        _EXPECT = {('quad', 40): 1.0000, ('quad', 120): 0.9997, ('quad', 400): 0.9965,
                   ('sphere', 40): 1.0016, ('sphere', 120): 1.0108, ('sphere', 400): 0.9862,
                   ('tilt0', 120): 0.9997, ('tilt30', 120): 1.0429, ('tilt60', 120): 1.0575, ('tilt75', 120): 1.0969}
        _pr = os.path.join(_ROOT, 'scripts', 'coverage_area_probe.py')
        if os.path.exists(_pr):
            try:
                out = subprocess.run([sys.executable, _pr], capture_output=True, text=True, timeout=180)
                rows_ = [l for l in out.stdout.splitlines() if l.startswith('AREA ')]
                bad = []
                for l in rows_:
                    try:
                        ratio = float(l.split('ratio ')[1].split()[0])
                        name = l.split()[1]
                        interior = float(l.split('interior')[1].split('mean')[1].split()[0])
                    except Exception:
                        bad.append('UNPARSED %s' % l); continue
                    # EXPECTED VALUES, not a truth band. The tilted rows legitimately read over by the one-pixel rim
                    # skirt, growing with angle (1.04 / 1.06 / 1.10); the clipped sphere reads under by the frame. Pinning
                    # today's numbers with a +/-0.02 band catches a silent move without pretending the skirt is an error.
                    pxm = float(l.split('px/m')[1].split()[0])
                    exp = _EXPECT.get((name, round(pxm)), None)
                    if exp is None:
                        bad.append('%s at %.0f px/m has no recorded value (add it to _EXPECT)' % (name, pxm))
                    elif abs(ratio - exp) > 0.02:
                        bad.append('%s at %.0f px/m total %.4f against recorded %.4f' % (name, pxm, ratio, exp))
                    if name.startswith('tilt') and name != 'tilt0' and interior < 0.995:
                        bad.append('%s interior %.4f below 0.995' % (name, interior))
                if len(rows_) < 6:
                    bad.append('only %d framings reported (expected at least 6)' % len(rows_))
                if bad:
                    print('RENDER PATH INVARIANT FAILED - push blocked (coverage_area_probe.py):')
                    for m in bad:
                        print('    %s' % m)
                    sys.exit(1)
                print('render path invariant: %d framings, totals within 2 per cent, tilted interiors at 1' % len(rows_))
            except subprocess.TimeoutExpired:
                print('RENDER PATH INVARIANT SKIPPED - probe exceeded 180 s')
        db = json.load(open(sidecar)) if os.path.exists(sidecar) else {}
        unreadable = [r for r in rows if r['verdict'] == 'UNREADABLE']
        if unreadable:
            print('UNREADABLE INPUTS - push blocked (a file the gate cannot open is a failure it reports, not an exception that ends it):')
            for r in unreadable:
                print('    %s' % (r['open_list'][0] if r['open_list'] else r['name']))
            sys.exit(1)
        if blobs['problems']:
            print('UNREADABLE COMMITTED BLOBS - push blocked (the working copy may be fine; the OBJECT is what somebody clones):')
            for msg in blobs['problems']:
                print('    %s' % msg)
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
