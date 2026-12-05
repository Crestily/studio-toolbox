"""slab1: the same surface-nets mesh as core12.mesh_extract, built in slabs along one axis so peak memory is divided by the slab count.

DESIGN RULE, and it cost three faults in one night to learn: ANY DECISION TAKEN PER SLAB FROM A LOCAL QUANTITY WILL DISAGREE
ACROSS A SEAM. Every decision a slab makes must come from a quantity that is IDENTICAL BY CONSTRUCTION - computed once for the
whole grid and passed in - so the pad is a MEMORY BOUND and never a correctness argument. The three that were here:
  1. FACE OWNERSHIP, by the largest cell index among a face's vertices, read off a position whose origin was the slab's own
     bmin: a vertex on a cell boundary was read into the wrong cell by both owners and the face was dropped by both - an open
     surface, no error (8 to 32 boundary edges, 10 of 24 configurations, on a sphere at R/h = 150 cells).
  2. THE VERTEX MERGE KEY, a position rounded to 1e-7 h: at a node-exact surface the key sits on a rounding boundary and two
     slabs key the same vertex differently.
  3. THE COARSE CULL, `near = |vc| < diag`, computed from a coarse block that stopped at the slab's own pad.
And a fourth sat behind them: THE NODE POSITION ITSELF, because the field value at a node decides the discrete sign in `ins`,
so two grids that place the same node a ulp apart can disagree about whether the surface crosses it. Fixed by computing every
node as org + (off + i) * h from ONE shared origin - exact, no tolerance. With all four fixed, a sphere at R/h = 150 exactly
comes back chi 2 with 0 boundary edges and 0 edges used by more than two faces, and its area matches the analytic value to
3e-8 relative. core/test_slab1_seam.py is the gate.

WHY: mesh_extract holds the whole fine grid at once. On the capital at h 3.5 mm that is about 2 GB, over the box limit (measured peak RSS
1008 MB at h 5 mm, 382 MB at 8 mm). The surface mesh itself is a function of the grid only: a vertex is a function of its cell's eight corner
values, a quad is a function of its crossed grid edge and the four cells round it. So cutting the grid into slabs that share the SAME node
positions gives, face for face, the mesh the whole grid gives. No symmetry is assumed and no seam is created.

RULE: a face belongs to the slab that owns the largest x-cell index among its vertices. Each slab is meshed with `pad` ghost cells either side so
every face it owns is complete. Vertices are merged across slabs by position (rounded to 1e-7 of h, the same float arithmetic gives the same
position). The result is checked against the whole-grid mesh in test_slab1.py (same vertex count, same face count, same volume).
"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from core12 import mesh_extract, mesh_extract_ci, coarse_cull


MEM_CEILING_BYTES = 1.0e9     # what this box actually carries; an allocation past it is killed with nothing on stdout
MEM_BYTES_PER_CELL = 22.0     # V float32 + its repeat temporary + the contiguous copy + mask + ins + eight corner copies
MEM_BYTES_PER_VERTEX = 250.0  # the accumulation: a dict key per vertex, a list slot, and the position array


def memory_requirement(bmin, bmax, h, coarse=4, slabs=1, pad=None, cull=None):
    """What this extraction will ask for, before it asks for it. AN OOM KILL IS NOT A REFUSAL: a refusal names the requirement,
    a kill names nothing, and without this a caller cannot tell whether it needed 4 GB or 47 TB.

    Two numbers, because two different things bound it: the FINE ARRAY of one slab (cells x MEM_BYTES_PER_CELL, the
    per-slab working set) and the ACCUMULATION over the whole surface (vertices x MEM_BYTES_PER_VERTEX, the dict and the
    vertex list, which no slab count divides). The vertex count comes from the surface area the cull already measured, so
    this needs no extra field evaluations."""
    bmin = np.asarray(bmin, float); bmax = np.asarray(bmax, float)
    pad = 2 * coarse if pad is None else pad
    n = np.ceil((bmax - bmin) / h).astype(int) + 1
    n = ((n + coarse - 1) // coarse) * coarse + 1
    axis = int(np.argmax(n))
    other = [i for i in range(3) if i != axis]
    per = (float(n[axis]) / max(slabs, 1) + 2 * pad + 1) * float(n[other[0]]) * float(n[other[1]])
    fine = per * MEM_BYTES_PER_CELL
    if cull is not None:
        area = float(cull['cell'].sum()) * (coarse * h) ** 2
        verts = area / h ** 2
        acc = verts * MEM_BYTES_PER_VERTEX
    else:
        verts, acc = float('nan'), 0.0
    return dict(n=n, cells=float(np.prod(n.astype(float))), per_slab_cells=per, fine_bytes=fine,
                verts=verts, acc_bytes=acc, need=max(fine, acc))


def mesh_extract_slabs(field, bmin, bmax, h=0.005, coarse=4, slabs=4, axis=0, pad=None, audit=None, workdir=None):
    """workdir=None: unchanged, everything in memory. workdir=<dir>: each slab's chunk (its merge keys, its vertex positions
    and its faces in chunk-local index space) is written to workdir as it finishes, and a slab whose chunk is already there is
    READ instead of recomputed. The merge, the face dedupe and the returned mesh are the same code on both paths, so a resumed
    run returns the mesh the whole build would have returned, in the same vertex order: chunks are merged in slab order and, in
    each, in the order the slab emitted its vertices, which is the order the in-memory accumulation uses."""
    # pad defaults to 2 * coarse ghost cells. pad=3 with coarse=4 DROPPED 2 faces at one slab seam on a thin swept sheet (capital leaf, h 4.5 mm, slabs 13: 25,202 faces against 25,204 whole-grid; pad 6 and 9 give 25,204). Cause: the coarse-grid culling decides which fine cells are sampled, so a face next to the seam depends on the coarse block beyond it. scripts/slab_face_equal.py reproduces it with pad=3.
    if pad is None:
        pad = 2 * coarse
    bmin = np.asarray(bmin, float); bmax = np.asarray(bmax, float)
    if slabs <= 1:
        r = mesh_extract(field, bmin, bmax, h=h, coarse=coarse)
        return np.asarray(r[0], float), np.asarray(r[1], int)
    N = int(np.ceil((bmax[axis] - bmin[axis]) / h)) + 1            # nodes along the axis
    edges = np.linspace(0, N - 1, slabs + 1).round().astype(int)    # owned cell index ranges [e_k, e_k+1)
    allV, allF, key2id = [], [], {}
    scale = 1.0 / (1e-7 * h)
    # ONE CULL FOR THE WHOLE GRID, sliced into every slab. The decision that picks which fine cells get sampled must be
    # identical by construction on both sides of a seam, or two slabs triangulate the same cells differently and the union
    # is non-manifold while each side is closed. Computed once here, read by every slab through mesh_extract_ci(cull=...).
    cpath = None
    if workdir is not None:
        # THE PLAN IDENTITY. A resume that keys on a slab number and not on the plan that produced it is a cache, and a cache
        # that cannot refuse is a lie with a hash: 5 chunks from h 30 mm would stitch happily into a request for 13 at h 8 mm
        # and the hash gate could not catch it, because that gate compares a clean run against a resumed run and never
        # compares a resumed run against its PARAMETERS. So the plan is written once, carries h, coarse, pad, slabs, axis,
        # bounds and a hash of the owned-cell list, and every chunk file NAME carries its id as well as the directory holding it.
        import hashlib as _hl, json as _js
        _edges = np.linspace(0, N - 1, slabs + 1).round().astype(np.int64)
        _plan = dict(h=float(h), coarse=int(coarse), pad=int(pad), slabs=int(slabs), axis=int(axis),
                     bmin=[float(x) for x in bmin], bmax=[float(x) for x in bmax], edges=_edges.tolist())
        _pid = _hl.sha256(_js.dumps(_plan, sort_keys=True).encode()).hexdigest()[:12]
        os.makedirs(workdir, exist_ok=True)
        _pf = os.path.join(workdir, 'plan.json')
        if os.path.exists(_pf):
            _old = _js.load(open(_pf))
            if _old.get('id') != _pid:
                _diff = ', '.join('%s %r -> %r' % (k, _old.get('plan', {}).get(k), _plan[k])
                                  for k in ('h', 'slabs', 'axis', 'coarse', 'pad') if _old.get('plan', {}).get(k) != _plan[k])
                raise ValueError('slab1 REFUSES this workdir: it holds a plan that is not this one (%s; plan %s against %s). '
                                 'Stitching it would return a mesh made of another plan\'s slabs. Use a fresh workdir or delete %s.'
                                 % (_diff or 'bounds or owned-cell list differ', _old.get('id'), _pid, workdir))
        else:
            _stale = [f for f in os.listdir(workdir) if f.startswith('slab_')]
            if _stale:
                raise ValueError('slab1 REFUSES this workdir: it holds %d chunk(s) and no plan file, so their plan cannot be '
                                 'checked. Chunks from an unknown plan are not readable. Delete %s or use a fresh workdir.'
                                 % (len(_stale), workdir))
            _js.dump(dict(id=_pid, plan=_plan), open(_pf, 'w'))
        cpath = [os.path.join(workdir, 'slab_%03d_of_%03d_%s.npz' % (k, slabs, _pid)) for k in range(slabs)]
    pending = [k for k in range(slabs) if cpath is None or not os.path.exists(cpath[k])]
    if not pending:
        # EVERY CHUNK IS ON DISK: stitch and return. No field evaluation, no coarse cull, no memory contract - that is the
        # whole point of resuming, and it is why this branch sits before the cull.
        allV, allF, key2id = [], [], {}
        for k in range(slabs):
            z = np.load(cpath[k]); P = np.asarray(z['P'], float); Fl = z['F']
            keys = np.floor((P - bmin) / h + 1e-9).astype(np.int64)   # the key is a function of the POSITION, so a chunk's plan
                                                                      # cannot disagree with a neighbour's about identity
            gid = np.empty(len(keys), np.int64)
            for j, kk in enumerate(map(tuple, keys)):
                g = key2id.get(kk)
                if g is None:
                    g = len(allV); key2id[kk] = g; allV.append(P[j])
                gid[j] = g
            if len(Fl):
                allF.append(gid[Fl])
        F = np.concatenate(allF) if allF else np.zeros((0, 3), np.int64)
        if len(F):
            _, first = np.unique(np.sort(F, 1), axis=0, return_index=True)
            if len(first) != len(F):
                F = F[np.sort(first)]
        print('slab1: stitched %d chunks from %s, no field evaluated' % (slabs, workdir), flush=True)
        return np.asarray(allV, float), F
    cull = coarse_cull(field, bmin, bmax, h=h, coarse=coarse)
    # THE MEMORY CONTRACT, before anything allocates. Same shape as the renderer's pre-flight refusal: print the requirement,
    # refuse with the number, name what would fit. Measured on the pair this was written for: at h = 0.05 mm the fine array of
    # one slab is 4.95e7 cells (1.1 GB) at slabs=8 and the accumulation is ~1.4e6 vertices, and the process was KILLED at both
    # slabs=8 and slabs=48 with nothing on stdout - which is why the ceiling is not a guess but the box's own limit.
    req = memory_requirement(bmin, bmax, h, coarse=coarse, slabs=slabs, pad=pad, cull=cull)
    print('slab1: grid %d x %d x %d = %.3g cells at h=%.4g m; one slab of %d = %.3g cells = %.2f GB; accumulation %.3g '
          'vertices = %.2f GB; need %.2f GB against a %.2f GB ceiling'
          % (req['n'][0], req['n'][1], req['n'][2], req['cells'], h, slabs, req['per_slab_cells'],
             req['fine_bytes'] / 1e9, req['verts'], req['acc_bytes'] / 1e9, req['need'] / 1e9, MEM_CEILING_BYTES / 1e9),
          flush=True)
    if req['need'] > MEM_CEILING_BYTES:
        if req['acc_bytes'] > MEM_CEILING_BYTES:
            fix = ('NO SLAB COUNT FIXES THIS: the accumulation is %.3g vertices and no slab count divides it. Only a smaller '
                   'window or a coarser h reduces it.' % req['verts'])
        else:
            fix = 'Raise slabs to at least %d.' % int(np.ceil(req['fine_bytes'] / MEM_CEILING_BYTES * slabs))
        raise MemoryError('slab1 refuses before allocating: need %.2f GB (fine array %.2f GB per slab at slabs=%d, '
                          'accumulation %.2f GB over %.3g vertices), ceiling %.2f GB. %s'
                          % (req['need'] / 1e9, req['fine_bytes'] / 1e9, slabs, req['acc_bytes'] / 1e9, req['verts'],
                             MEM_CEILING_BYTES / 1e9, fix))
    for k in range(slabs):
        i0, i1 = int(edges[k]), int(edges[k + 1])
        lo = max(0, (i0 - pad) // coarse * coarse); hi = min(N - 1, i1 + pad)   # lo on a coarse multiple so the coarse grid is the whole-grid one
        sb, sx = bmin.copy(), bmax.copy()
        sb[axis] = bmin[axis] + lo * h; sx[axis] = bmin[axis] + hi * h
        if cpath is not None and os.path.exists(cpath[k]):
            z = np.load(cpath[k]); P = np.asarray(z['P'], float); Fl = np.asarray(z['F'], np.int64)
            keys = np.floor((P - bmin) / h + 1e-9).astype(np.int64)
            gid = np.empty(len(keys), np.int64)
            for j, kk in enumerate(map(tuple, keys)):
                g = key2id.get(kk)
                if g is None:
                    g = len(allV); key2id[kk] = g; allV.append(P[j])
                gid[j] = g
            if len(Fl):
                allF.append(gid[Fl])
            continue
        r = mesh_extract_ci(field, sb, sx, h=h, coarse=coarse, cull=cull)
        V = np.asarray(r[0], np.float64); F = np.asarray(r[1], np.int64); CL = r[3]
        if len(F) == 0:
            if cpath is not None:
                np.savez(cpath[k], keys=np.zeros((0, 3), np.int64), P=np.zeros((0, 3)), F=np.zeros((0, 3), np.int64))
            continue
        cx = np.floor((V[:, axis] - bmin[axis]) / h + 1e-9).astype(np.int64)    # cell index of each vertex along the axis
        # OWNERSHIP BY OVERLAP. A face is kept by every slab its cell span overlaps, so it can be emitted twice and removed by
        # the face dedupe below, but it can no longer be DROPPED BY BOTH neighbours. The old rule kept a face for the slab
        # owning the largest cell index among its vertices - a decision taken from a position-derived index - so a vertex on a
        # cell boundary could be read into the wrong cell by both owners and the face vanished, leaving an open surface with no
        # error anywhere. Measured on a sphere at R/h = 150 cells exactly: whole grid closed, slabbed 8 to 32 boundary edges in
        # 10 of 24 (slabs, pad, axis) configurations; R/h 149.63 and 150.37 are clean. core/test_slab1_seam.py holds the sweep.
        # The `or last` clause is GONE: overlap ownership already keeps every face the last slab owns, and the clause was
        # letting through faces whose cells sit BEYOND the global grid (mesh_extract rounds its node count up to a multiple of
        # coarse + 1, so the last sub-box grid runs past bmax). Those faces are not in the whole-grid mesh, which is why the
        # first version of this fix closed the surface but came back +6 vertices and +20 faces against the whole grid.
        lo_f = cx[F].min(1); hi_f = cx[F].max(1)
        keep = (hi_f >= i0) & (lo_f < i1)
        F = F[keep]
        used = np.unique(F)
        remap = -np.ones(len(V), np.int64)
        # ONE KEY FOR EVERY SLAB, DERIVED FROM THE POSITION ONLY. This was two keys: the cell index when the checkerboard repair
        # did not run, the rounded position when it did. A plan where SOME slabs take one path and some the other keys the same
        # vertex two different ways, so it is emitted twice and never merged. Measured on the capital at h 4.5, slabs 13: 4,364
        # vertex pairs, ALL of them in the two adjacent chunks that straddled the change of path, welding into 8,728 non-manifold
        # edges and refusing every crease and fold-back number on a body that is in fact closed and manifold. With the key below,
        # that stitch gives 323,593 V / 647,252 F with 0 duplicate positions, 0 edges used once and 0 used more than twice.
        # The floor is exact: every node is computed from the shared origin, so the same node is the same float in every slab, and
        # the same position floors to the same cell in every slab. The +1e-9 only moves a vertex sitting exactly on a node off the
        # boundary, and it moves it the same way in every slab, which is what makes it safe where a rounded position was not.
        keys = np.floor((V[used] - bmin) / h + 1e-9).astype(np.int64)
        # THE OLD TWO-KEY BRANCH IS GONE. It used the cell index when the checkerboard repair did not run and the rounded
        # position when it did; a plan that takes both paths keys one vertex two ways, emits it twice and never merges it.
        # The cell index is kept for the AUDIT only, because it is the exact cell this slab sampled.
        if audit is not None:
            CLk = np.asarray(CL, np.int64)[used].copy() if CL is not None else None
            if CLk is not None:
                CLk[:, axis] += lo
            audit.append(dict(slab=k, i0=i0, i1=i1, axis=axis, cells=CLk if CLk is not None else keys))
        gid = np.empty(len(used), np.int64)
        for j, kk in enumerate(map(tuple, keys)):
            g = key2id.get(kk)
            if g is None:
                g = len(allV); key2id[kk] = g; allV.append(V[used[j]])
            gid[j] = g
        remap[used] = gid
        allF.append(remap[F])
        if cpath is not None:
            local = -np.ones(len(V), np.int64); local[used] = np.arange(len(used), dtype=np.int64)
            np.savez(cpath[k], keys=np.asarray(keys, np.int64), P=V[used], F=local[F])
        del V, F, r
    F = np.concatenate(allF) if allF else np.zeros((0, 3), np.int64)
    if len(F):
        # FACE DEDUPE: overlap ownership lets both slabs that share a seam face emit it; after the vertex merge the two copies
        # carry the same vertex ids, so a sorted-row unique removes the duplicate exactly. Emitted twice is removable; dropped
        # twice is an invisible hole, which is what this ordering buys.
        _, first = np.unique(np.sort(F, 1), axis=0, return_index=True)
        if len(first) != len(F):
            F = F[np.sort(first)]
    return np.asarray(allV, float), F
