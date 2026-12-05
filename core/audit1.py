"""A MESH AUDIT THAT TAKES ANY V/F PAIR. Repair lists, not opinions.

Every body in this toolbox has to answer the same five questions before anyone argues about its shape, because a
body that is not closed, or that carries zero-area triangles, can fail a view for reasons that are not the shape:

  boundary edges          edges used by exactly one face  -> the surface has holes or open rims
  non-manifold edges      edges used by more than two     -> the surface is not a surface there
  degenerate triangles    zero-area faces (or a repeated vertex index)
  connected components    face groups joined through shared vertices, with face counts and bboxes
  Euler characteristic    V - E + F per component (2 for a closed genus-0 solid)

Nothing here knows what a bird is. Use it on a boolean result, a building, a horse, or a feather.

  python3 core/audit1.py scenes/eagle.py        audit a scene's V/F and every extra part
  from audit1 import audit; audit(V, F)         in code
"""
import sys
import numpy as np


def _edges(F):
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    E = np.sort(E, axis=1)
    u, c = np.unique(E, axis=0, return_counts=True)
    return u, c


def _components(nv, F):
    """Face groups joined through shared vertices. scipy if present, else a union-find."""
    try:
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        r = np.concatenate([F[:, 0], F[:, 1], F[:, 2]])
        c = np.concatenate([F[:, 1], F[:, 2], F[:, 0]])
        g = coo_matrix((np.ones(len(r)), (r, c)), shape=(nv, nv))
        n, lab = connected_components(g, directed=False)
        fl = lab[F[:, 0]]
        return [np.where(fl == k)[0] for k in range(n) if (fl == k).any()]
    except Exception:
        par = np.arange(nv)

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for a, b, c2 in F:
            ra, rb, rc = find(a), find(b), find(c2)
            par[rb] = ra
            par[find(rc)] = ra
        lab = np.array([find(i) for i in range(nv)])
        fl = lab[F[:, 0]]
        return [np.where(fl == k)[0] for k in np.unique(fl)]


def pinches(F, nv):
    """VERTICES WHERE TWO SURFACE SHEETS MEET AT A SINGLE POINT. Such a vertex has an incident-face fan that is not
    one cycle, and it makes Euler characteristic ODD - which is the tell, because a clean closed surface always has
    chi = 2 - 2g, an even number. Two spheres touching at one vertex read as one component with chi 3."""
    from collections import defaultdict
    inc = defaultdict(list)
    for fi, (a, b, c) in enumerate(F):
        inc[int(a)].append(fi); inc[int(b)].append(fi); inc[int(c)].append(fi)
    edge_faces = defaultdict(list)
    for fi, (a, b, c) in enumerate(F):
        for u, v in ((a, b), (b, c), (c, a)):
            edge_faces[(min(u, v), max(u, v))].append(fi)
    out = []
    for v, fs in inc.items():
        if len(fs) < 2:
            continue
        par = {f: f for f in fs}
        def find(x):
            while par[x] != x:
                par[x] = par[par[x]]; x = par[x]
            return x
        for f in fs:
            a, b, c = F[f]
            for u, w in ((a, b), (b, c), (c, a)):
                if v in (u, w):
                    for g in edge_faces[(min(u, w), max(u, w))]:
                        if g in par:
                            par[find(g)] = find(f)
        if len({find(f) for f in fs}) > 1:
            out.append(int(v))
    return out


def audit(V, F, name='mesh', quiet=False):
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    if len(F) == 0:
        out = dict(name=name, verts=len(V), faces=0, boundary=0, nonmanifold=0, degenerate=0, components=0, closed=False)
        if not quiet:
            print('  %-22s EMPTY (no faces)' % name)
        return out
    E, C = _edges(F)
    boundary = int((C == 1).sum())
    nonmanifold = int((C > 2).sum())
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    degen = int((area <= 1e-14).sum())
    # BOUNDARY LOOPS: a boundary edge count says how many edges are open; the loop count says how many HOLES there
    # are, which is what decides whether it is one rim or twenty pinpricks.
    holes, loop_sizes = [], []
    if boundary:
        BE = E[C == 1]
        nv = len(V)
        par = np.arange(nv)

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for a, b in BE:
            par[find(b)] = find(a)
        lab = np.array([find(a) for a in BE[:, 0]])
        for k in np.unique(lab):
            loop_sizes.append(int((lab == k).sum()))
        holes = loop_sizes
    comps = _components(len(V), F)
    pinch = pinches(F, len(V)) if boundary == 0 and nonmanifold == 0 else []
    if not quiet:
        print('  %-22s %6d V %6d F | boundary %4d | non-manifold %3d | degenerate %4d | components %3d'
              % (name, len(V), len(F), boundary, nonmanifold, degen, len(comps)))
        if boundary:
            print('    %d boundary loop(s), sizes %s' % (len(loop_sizes), sorted(loop_sizes, reverse=True)[:12]))
        if pinch:
            print('    %d PINCH vertex/vertices (two sheets meeting at one point): %s'
                  % (len(pinch), ', '.join('%d at (%+.3f, %+.3f, %+.3f)' % (i, *V[i]) for i in pinch[:6])))
        for i, fc in enumerate(comps):
            vs = np.unique(F[fc].ravel())
            lo, hi = V[vs].min(0), V[vs].max(0)
            Ee, Cc = _edges(F[fc])
            chi = len(vs) - len(Ee) + len(fc)
            # CHI MUST BE VALIDATED BEFORE IT IS INTERPRETED. A closed surface has chi = 2 - 2g, which is EVEN. An odd
            # chi is not a genus - it is impossible for a closed surface - so it is a DETECTOR: it says the component
            # has pinch vertices (sheets meeting at one point) and no handle count may be read from it. The eagle
            # measured chi -9 at STAGE=3 and was reported as a genus; it was a fault indicator.
            tag = ''
            if boundary == 0 and nonmanifold == 0:
                tag = '  chi VALID (2 - 2g)' if chi % 2 == 0 else '  chi INVALID: ODD -> %d pinch vertex/vertices, NOT a genus' % len(pinch)
            print('    comp %2d  %6d F %6d V  chi %+4d%s  bbox %.3f x %.3f x %.3f m  at (%+.3f, %+.3f, %+.3f)'
                  % (i, len(fc), len(vs), chi, tag, hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], *lo))
    return dict(name=name, verts=len(V), faces=len(F), boundary=boundary, nonmanifold=nonmanifold,
                degenerate=degen, components=len(comps), holes=len(holes), pinches=len(pinch),
                closed=(boundary == 0 and nonmanifold == 0))


def provenance(scene, export=None):
    """WHAT WAS AUDITED, IN BYTES: the scene file, its sha256, the commit that produced it, and the sha256 of the
    exported mesh. A number that does not say which file it came from is not a measurement of anything - the first
    audit of this eagle was taken on a pre-rebuild file at 36,937 triangles while the current build is 23,640."""
    import hashlib, os, subprocess
    def sha(p):
        h = hashlib.sha256()
        with open(p, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
        return h.hexdigest()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        commit = subprocess.check_output(['git', '-C', root, 'rev-parse', 'HEAD'], text=True).strip()
        dirty = subprocess.check_output(['git', '-C', root, 'status', '--porcelain', '--untracked-files=no'], text=True).strip()
        commit = commit + (' +UNCOMMITTED CHANGES' if dirty else '')
    except Exception as e:
        commit = 'unknown (%s)' % e
    print('  file      %s' % os.path.abspath(scene))
    print('  scene sha256 %s' % sha(scene))
    print('  commit    %s' % commit)
    if export:
        print('  export    %s' % os.path.abspath(export))
    return sha
        print('  export sha256 %s' % sha(export))
        print('  NOTE: the mesh audited below IS this exported array set, not a re-export. A viewer that packs a')
        print('        different mesh must be checked against this hash, or the audit is of a body nobody saw.')


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('scene', nargs='?', default='scenes/eagle.py')
    ap.add_argument('--export', default=None, help='write the audited mesh here (npz) and print its sha256')
    ap.add_argument('--quiet-parts', action='store_true')
    a = ap.parse_args()
    # A DUPLICATED DEFINITION IS REFUSED BEFORE ANYTHING IS BUILT: a fix applied to the dead copy of a function looks
    # applied and does nothing, so a green audit of such a scene is a green audit of code nobody ran.
    try:
        import dup1
        d = dup1.duplicates(a.scene)
    except Exception:
        d = {}
    if d:
        for nm, spans in d.items():
            print('REFUSED: %s defines %s %d times at lines %s - only the last one runs'
                  % (a.scene, nm, len(spans), ', '.join('%d..%d' % sp for sp in spans)))
        return 2
    import importlib.util
    spec = importlib.util.spec_from_file_location('scened', a.scene)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    V, F = np.asarray(m.V, float), np.asarray(m.F, int)
    parts = getattr(m, 'EXTRA_PARTS', None) or []
    # THE WHOLE THING AS ONE ARRAY SET: the body, then every part, with the face indices offset. This is the exact
    # geometry a viewer packs, so auditing it and hashing it is auditing the body rather than a description of it.
    Vs, Fs, spans = [V], [F], [(0, len(V), len(F), 'body')]
    off = len(V)
    for i, (P, Q) in enumerate(parts):
        Vs.append(np.asarray(P, float)); Fs.append(np.asarray(Q, int) + off)
        spans.append((off, off + len(P), len(Q), 'part %d' % i))
        off += len(P)
    Vall, Fall = np.vstack(Vs), np.vstack(Fs)
    if a.export:
        np.savez(a.export, V=Vall, F=Fall,
                 spans=np.array([[s0, s1, s2] for (s0, s1, s2, _) in spans], int),
                 labels=np.array([s3 for (_, _, _, s3) in spans]))
    print('AUDIT')
    provenance(a.scene, a.export)
    # A CONTENT HASH OF THE ARRAYS, not of the npz file: an npz is a zip and carries timestamps, so the same mesh
    # saved twice can hash differently. The file hash says which bytes were audited; this one says which GEOMETRY.
    import hashlib
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(Vall, dtype=np.float64).tobytes())
    h.update(np.ascontiguousarray(Fall, dtype=np.int64).tobytes())
    print('  geometry sha256 %s  (arrays only: stable across saves, unlike the npz file hash)' % h.hexdigest())
    print('  mesh      %d V %d F  (%d part entries)' % (len(Vall), len(Fall), len(parts)))
    r = audit(Vall, Fall, 'whole build')
    print('  parts, one solid each:')
    bad = []
    for i, (P, Q) in enumerate(parts):
        rp = audit(P, Q, 'part %d' % i, quiet=a.quiet_parts)
        if rp['boundary'] or rp['nonmanifold'] or rp['degenerate'] or rp['components'] != 1:
            bad.append((i, rp))
    if a.quiet_parts:
        print('    %d of %d parts have a fault (boundary, non-manifold, degenerate, or not one component)'
              % (len(bad), len(parts)))
        for i, rp in bad:
            print('      part %2d  boundary %3d  non-manifold %2d  degenerate %4d  components %2d'
                  % (i, rp['boundary'], rp['nonmanifold'], rp['degenerate'], rp['components']))
    print('  GATE boundary edges %d (limit 0) | non-manifold edges %d (limit 0) | degenerate triangles %d (limit 0)'
          % (r['boundary'], r['nonmanifold'], r['degenerate']))
    return 0 if (r['boundary'] == 0 and r['nonmanifold'] == 0 and r['degenerate'] == 0) else 1


if __name__ == '__main__':
    sys.exit(main())
