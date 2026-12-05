"""formcheck1: multi-view form validator. The ruler for Bare Form Acceptance, not a deliverable that makes shapes.

Takes any triangle mesh (V, F), never a scene or a subject, and returns numbers plus clay images. Nothing in this
file knows what the object is. Orientation is two vectors the caller gives (up, front); everything else is measured.

Criteria it answers (the user's six):
  1 basic form without texture           IMAGE   clay contact sheet (no colour, no material, no texture channel exists)
  2 front and side silhouette proportional NUMBER  widths, depth, height, per-band width ratio, silhouette areas
  3 three-quarter view shows no deformity IMAGE   same sheet, orthographic three-quarter at the same scale
  4 connections between masses not cut    NUMBER+IMAGE  concave junction creases (location, angle) + clay close-ups
  5 cross sections proportional           NUMBER+IMAGE  section areas along the principal axis, outlines on one sheet
  6 local edits do not corrupt neighbours IMAGE   compare() puts before and after side by side; the eye decides

Also reported as numbers: largest left-right deviation between the two halves (mirror distance, with location).

Conventions. World is whatever the mesh is in. `up` and `front` are unit vectors: the object faces along +front, a
viewer in the front view sits at +front looking back. Viewer's right is up x front. All views are orthographic, share
one scale (pixels per world unit) and one light fixed to the camera, over one flat background.

Crease metric. The signed dihedral is the one in core/test_fuse_join.py (dihedral_sharpest_concave): per interior
edge atan2(e . (n1 x n2), n1 . n2), e the shared edge as wound in face 1, negative = concave on an outward mesh.
That function returns one scalar and takes a mask for a known junction; a universal tool has no known junction, so
the same per-edge angle is returned here for every edge, then edges above the threshold are grouped into connected
chains and short chains (noise from mesh dimpling) are dropped. test_formcheck1.py checks the per-edge angle
against the original function by executing its source.
"""
import os
import re
import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

# ----------------------------------------------------------------------------------------------------- thresholds
# ALL THRESHOLDS LIVE IN THIS BLOCK. Change a number here and the CLI, the report and the flags all follow.
FOLD_DEG = 150.0         # |dihedral| above this on an edge shared by two faces = fold-back (faces folded over each other), a mesh fault, not a crease
THIN_RATIO = 1.0         # a chain hosted on a closed component whose estimated radius (2 V / A) is under THIN_RATIO x the chain's own edge length is thin geometry
CLOSED_FRACTION_MIN = 0.9  # (kept for the area fallback) fewer closed faces than this: sections report outline length
# PRECONDITION, not a flag: dihedral measures (creases, fold-backs) and pinch/bulge need a closed manifold. Any boundary or non-manifold
# edge makes them REFUSED, with the reason, so the number cannot be quoted. Silhouette, section progression (outline length when open) and
# left-right deviation stay, they mean something on open geometry.
REFUSE_OPEN = True
CREASE_DEG = 25.0        # crease scoring is POPULATION based: count and fraction of concave edges above this angle, always with the cell size stated. Never a peak angle.
CHAIN_MIN_EDGES = 4      # a crease chain shorter than this many edges is dimpling noise, counted but not listed
LR_FLAG = 0.02           # left-right deviation above 2% of the bounding diagonal is flagged
PINCH_FLAG = 0.80        # a local minimum in the section area below this fraction of the lower neighbouring peak
BULGE_FLAG = 1.25        # a local maximum above this multiple of the higher neighbouring trough
WIDE = 3.0               # how far past the resolution threshold the closest-approach number is searched
PAIR_BLOCK = 20000       # query points per block in sheet_separation's pair enumeration: same pair SET, peak is one block's
PAIR_BLOCK_BYTES = 52000.0   # measured transient per query point inside a block: about 355 pairs x 145 B (the pair index
                             # arrays, the float64 vectors and the two fancy-indexed normal arrays). Only the BLOCK SIZE comes from this,
                             # never a verdict: any block size gives the identical pair set, so a bad estimate costs
                             # memory or time and cannot cost an answer. That is why this calibrates per run while a
                             # refusal threshold calibrated on the same estimate could not (see LOG_stair.md 21:18).
SHEET_FACTOR = 1.0       # two OPPOSITE-FACING sheets closer than this x the mesh's median edge are thinner than the mesh can resolve
SHEET_OPPOSED = -0.5     # normals must be at least this opposed (dot) to count as two sheets rather than one surface


# ---------------------------------------------------------------------------------------------------- mesh hygiene
def weld(V, F, tol):
    """Merge vertices closer than tol (grid snap), drop degenerate faces and unused vertices."""
    V = np.asarray(V, float)
    F = np.asarray(F, np.int64)
    q = np.round(V / tol).astype(np.int64)
    _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    V2 = V[first]
    F2 = inv[F]
    ok = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    F2 = F2[ok]
    used = np.zeros(len(V2), bool)
    used[F2.ravel()] = True
    remap = -np.ones(len(V2), np.int64)
    remap[used] = np.arange(used.sum())
    return V2[used], remap[F2]


def face_normals(V, F, unit=True):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    if unit:
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    return n


def components(F, nv):
    """Face component id by shared vertices."""
    A = sparse.coo_matrix((np.ones(F.size), (np.repeat(np.arange(len(F)), 3), F.ravel())), shape=(len(F), nv)).tocsr()
    g = (A @ A.T)
    n, lab = connected_components(g, directed=False)
    return n, lab


def edge_table(F):
    """Undirected edge table: (edge key rows, count per edge, face-of-row, first/second rows of 2-face edges)."""
    F = np.asarray(F, np.int64)      # int32 faces overflow the a*nv+b edge key above 46340 vertices
    nv = int(F.max()) + 1
    E = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    key = np.minimum(E[:, 0], E[:, 1]) * nv + np.maximum(E[:, 0], E[:, 1])
    uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    face_of = np.arange(len(E)) // 3
    order = np.argsort(inv, kind='stable')
    inv_s = inv[order]
    slots2 = np.nonzero(cnt == 2)[0]
    start = np.searchsorted(inv_s, slots2)
    return dict(E=E, cnt=cnt, inv=inv, face_of=face_of, r1=order[start], r2=order[start + 1], nv=nv)


def _inside_component(V, F, p, seed=7):
    """Ray-cast parity: is p inside the closed surface of faces F? Fixed pseudo-random direction, so the answer is reproducible."""
    rng = np.random.default_rng(seed)
    d = rng.normal(size=3); d /= np.linalg.norm(d)
    tri = V[F]
    e1 = tri[:, 1] - tri[:, 0]; e2 = tri[:, 2] - tri[:, 0]
    h = np.cross(d, e2); a = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(a) > 1e-18
    f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
    sv = p - tri[:, 0]
    u = f * np.einsum('ij,ij->i', sv, h)
    q = np.cross(sv, e1)
    v = f * (q @ d)
    t = f * np.einsum('ij,ij->i', e2, q)
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-12)
    return bool(hit.sum() % 2)


def _nesting_depth(V, F, lab, comp_closed, reps, seed=7):
    """depth[c] = how many OTHER closed components contain reps[c], by the SAME ray-cast parity as _inside_component.

    THE ALGORITHM IS UNCHANGED AND SO IS THE ARITHMETIC: one fixed pseudo-random direction (the same seed), the same Moller-Trumbore
    test on each triangle, hit when the parity of crossings through a component is odd. What changed is only that it is paid once per
    representative instead of once per (representative, component) pair. The per-pair form built F[lab == o] and ran ~10 numpy
    calls on it 624 x 623 = 388,752 times for a hollow shell that fragments into 624 components (61.8 s for one Mesh()); the
    triangle terms that do not depend on the point (e1, e2, h, 1/a) are now computed once, each representative tests ALL closed
    triangles in one pass, and the crossings are counted per component with a bincount. Parity per component, summed over the
    components other than c, is exactly what the pair loop summed. _inside_component is kept as the reference the pin compares with.
    """
    n = len(comp_closed)
    depth = np.zeros(n, int)
    closed = np.asarray(comp_closed, bool)
    keep = closed[lab]
    if n == 0 or not keep.any():
        return depth
    labc = lab[keep]
    rng = np.random.default_rng(seed)
    d = rng.normal(size=3); d /= np.linalg.norm(d)
    tri = V[F[keep]]
    e1 = tri[:, 1] - tri[:, 0]; e2 = tri[:, 2] - tri[:, 0]
    h = np.cross(d, e2); a = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(a) > 1e-18
    f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
    for c in range(n):
        sv = reps[c] - tri[:, 0]
        u = f * np.einsum('ij,ij->i', sv, h)
        q = np.cross(sv, e1)
        v = f * (q @ d)
        t = f * np.einsum('ij,ij->i', e2, q)
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-12)
        par = np.bincount(labc[hit], minlength=n) % 2
        depth[c] = int(par.sum()) - int(par[c])
    return depth


def component_roles(M, F=None, lab=None, comp_closed=None):
    """WHAT EACH COMPONENT IS: one fact, determined once, used by every consumer.

    Nesting depth: a component inside an EVEN number of other closed components is solid material; inside an ODD number it is a
    cavity. Measured by casting a ray from a representative vertex of each component through every other closed component, so no
    winding convention is involved - which matters, because the Mesh constructor orients every closed component outward, so a
    cavity and a skin look identical by winding.

    Why one function and not two fixes: nothing in the validator knew a component was a cavity, and that single missing fact
    produced two symptoms at once - the volume of a hollow summed to 0.11801 m3 where the material is 0.00843 m3 (14x), and
    sheet_separation could not see the two sheets of a wall because both were wound outward and so faced the same way, reading
    PASS on a 9.7 mm wall at a 4.0 mm cell. Fix the fact, not the symptoms.
    """
    if F is None:
        # THE STABLE ENTRY POINT, used outside this module (the boolean builder's validate() calls component_roles(M) and pins
        # it). Do not change this signature: if it has to move, say so in LOG_form.md so the pin moves deliberately.
        M_, F, lab, comp_closed = M, M.F, M.face_comp, M.comp_closed
        V = M_.V
    else:
        # the positional form: component_roles(V, F, lab, comp_closed), used by the Mesh constructor below. Without this
        # branch V was unbound on that path and every Mesh with more than one component raised UnboundLocalError - two
        # pins (test_formcheck_selfx, test_cellalign) were red from the commit that added the stable entry point. Found
        # twice independently in the same hour, from the chair side by a clipped local mesh at a 2.5 mm cell (two
        # components where the 1 mm clip was one) and from the pins by the agent that owns them; the fix is one line.
        V = np.asarray(M, float)
    n = len(comp_closed)
    reps = np.zeros((n, 3))
    for c in range(n):
        vids = np.unique(F[lab == c][:, 0])
        reps[c] = V[vids[0]]
    depth = _nesting_depth(V, F, lab, comp_closed, reps)
    role = np.where(depth % 2 == 0, 'solid', 'cavity')
    return dict(depth=depth, role=role, sign=np.where(depth % 2 == 0, 1.0, -1.0))


_CODE_COMMIT = None


def code_commit():
    """The commit this code came from, short, with -dirty when the tree it is running in is modified: '0f4f806',
    '0f4f806-dirty', or 'nogit' when git cannot answer. Cached once per process.

    WHY A VERDICT CARRIES IT: a verdict is only comparable with another verdict produced by the same code. A default can be
    changed back and a history can be rebased, so a verdict that names neither its arm nor its commit is a number with no
    instrument behind it - and tonight there was an eight-minute window in which the exact self-intersection arm existed
    WITHOUT its pierce filter, which no timestamp in a log can be trusted to sit outside."""
    global _CODE_COMMIT
    if _CODE_COMMIT is not None:
        return _CODE_COMMIT
    import subprocess
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        h = subprocess.run(['git', '-C', here, 'rev-parse', '--short', 'HEAD'],
                           capture_output=True, text=True, timeout=5).stdout.strip()
        if not h:
            _CODE_COMMIT = 'nogit'; return _CODE_COMMIT
        d = subprocess.run(['git', '-C', here, 'status', '--porcelain', '--untracked-files=no'],
                           capture_output=True, text=True, timeout=5).stdout.strip()
        _CODE_COMMIT = h + ('-dirty' if d else '')
    except Exception:
        _CODE_COMMIT = 'nogit'
    return _CODE_COMMIT


def arm_label(si):
    """The arm that produced a self-intersection verdict, with the code commit, in the form a verdict line prints:
    'exact+pierce@0f4f806'. AN UNSTATED ARM IS LOUD: a dict without one reads 'ARM UNSTATED', never '' and never a
    silent default, because a verdict whose arm is missing must not be quotable."""
    if not isinstance(si, dict):
        return 'ARM UNSTATED'
    a = si.get('arm')
    if not a:
        return 'ARM UNSTATED'
    c = si.get('code') or code_commit()
    return '%s@%s' % (a, c)


class Mesh:
    """Cleaned mesh with per-component orientation. closed[c] is True for a component whose every edge has two faces."""

    def __init__(self, V, F, weld_tol=None):
        V = np.asarray(V, float)
        F = np.asarray(F, np.int64)
        self.diag = float(np.linalg.norm(V.max(0) - V.min(0)))
        tol = weld_tol if weld_tol is not None else 1e-5 * self.diag
        V, F = weld(V, F, tol)
        self.n_comp, lab = components(F, len(V))
        self.edges = edge_table(F)
        cnt = self.edges['cnt']
        # a component is closed when none of its edges has fewer or more than 2 faces
        bad_rows = np.nonzero(cnt[self.edges['inv']] != 2)[0]
        bad_face = np.unique(self.edges['face_of'][bad_rows])
        self.comp_closed = np.ones(self.n_comp, bool)
        self.comp_closed[np.unique(lab[bad_face])] = False
        # orient each closed component outward by signed volume
        flip = np.zeros(len(F), bool)
        tri = V[F]
        vol_f = np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])) / 6.0
        self.comp_volume = np.bincount(lab, weights=vol_f, minlength=self.n_comp)
        for c in range(self.n_comp):
            if self.comp_closed[c] and self.comp_volume[c] < 0:
                flip |= (lab == c)
        F = F.copy()
        F[flip] = F[flip][:, [0, 2, 1]]
        self.comp_volume = np.abs(self.comp_volume)
        self.V, self.F, self.face_comp = V, F, lab
        self.edges = edge_table(F)
        self.n_boundary_edges = int((self.edges['cnt'] == 1).sum())
        self.n_nonmanifold_edges = int((self.edges['cnt'] > 2).sum())
        self.face_closed = self.comp_closed[lab]
        self.bmin, self.bmax = V.min(0), V.max(0)
        self.centre = 0.5 * (self.bmin + self.bmax)
        a = 0.5 * np.linalg.norm(face_normals(V, F, unit=False), axis=1)
        self.area = float(a.sum())
        self.face_area = a
        # roles decided once (nesting depth), then every consumer uses them: a cavity's volume is material REMOVED
        if self.n_comp > 1:
            _r = component_roles(V, F, lab, self.comp_closed)
            self.comp_depth, self.comp_role = _r['depth'], _r['role']
            self.volume = float((_r['sign'][self.comp_closed] * self.comp_volume[self.comp_closed]).sum())
        else:
            self.comp_depth, self.comp_role = np.zeros(1, int), np.array(['solid'])
            self.volume = float(self.comp_volume[self.comp_closed].sum())
        el = np.linalg.norm(V[F[:, [0, 1, 2]]] - V[F[:, [1, 2, 0]]], axis=2).ravel()
        self.edge_median = float(np.median(el))
        self.all_closed = bool(self.comp_closed.all())


def sample_surface(M, n, seed=0):
    """Area-weighted uniform surface samples (points, face ids)."""
    rng = np.random.default_rng(seed)
    p = M.face_area / M.face_area.sum()
    f = rng.choice(len(M.F), size=n, p=p)
    u, v = rng.random(n), rng.random(n)
    s = np.sqrt(u)
    a, b, c = M.V[M.F[f, 0]], M.V[M.F[f, 1]], M.V[M.F[f, 2]]
    P = (1 - s)[:, None] * a + (s * (1 - v))[:, None] * b + (s * v)[:, None] * c
    return P, f


# ------------------------------------------------------------------------------------------------------- frames
def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def frame(up, front):
    u = unit(up)
    f = unit(np.asarray(front, float) - u * (np.asarray(front, float) @ u))
    r = np.cross(u, f)
    return u, f, r


def camera(up, front, view):
    """Camera basis (x_c right, y_c up, z_c toward the viewer) for a named orthographic view."""
    u, f, r = frame(up, front)
    ang = {'front': 0, 'left': 90, 'back': 180, 'right': 270}   # r = up x front is the viewer's right in the front view, so the object's LEFT
    if view == 'top':
        d, cu = u, -f
    elif view == 'three_quarter':
        az, el = np.radians(35.0), np.radians(20.0)
        dh = np.cos(az) * f + np.sin(az) * r
        d = np.cos(el) * dh + np.sin(el) * u
        cu = u - (u @ d) * d
        cu = unit(cu)
    else:
        a = np.radians(ang[view])
        d = np.cos(a) * f + np.sin(a) * r
        cu = u
    d = unit(d)
    cr = np.cross(cu, d)
    return np.stack([cr, cu, d])          # rows: x_c, y_c, z_c


# --------------------------------------------------------------------------------------------------- rasteriser
BG = 0.94
CLAY = 0.80
LIGHT_KEY = unit([-0.45, 0.55, 0.70])      # in camera space: upper left, toward the viewer. Same in every view.
LIGHT_FILL = unit([0.60, -0.20, 0.50])


SHADING_MODES = ('flat', 'smooth', 'split')   # the three states of the flag; 'flat' is the pre-existing behaviour


def shading_split_deg(default=None):
    """The smoothing split angle: a PER-SHEET declaration, not a constant. It defaults to the angle the exam's own crease
    figure is quoted at (CREASE_DEG), and SPLIT_DEG overrides it for a sheet that needs a different one."""
    return float(os.environ.get('SPLIT_DEG', CREASE_DEG if default is None else default))


def sheet_normals(M, shading, split_deg=None):
    """Corner normals for one sheet's shading mode, built ONCE per mesh and reused by every view on that sheet.
    flat -> None (the rasteriser uses face normals); smooth -> a split at 180 deg, i.e. every incident face and no hard
    edges; split -> a split at the declared angle."""
    if shading == 'flat':
        return None
    if shading == 'smooth':
        return corner_normals(M, 180.0)
    if shading == 'split':
        return corner_normals(M, shading_split_deg(split_deg))
    raise ValueError('shading must be one of %s, not %r' % (SHADING_MODES, shading))


def hard_edges(M, angle_deg):
    """Edges a smoothing split at `angle_deg` leaves HARD, out of all interior edges. Both signs count, because the split
    test is |dihedral| > angle; the crease score counts concave only, so the two numbers are not the same number."""
    ang, mid, a, b, ok = edge_dihedrals(M)
    n = len(ang)
    hard = int((np.abs(ang) > float(angle_deg)).sum())
    return hard, n, (hard / float(n) if n else 0.0)


def shading_header(M, shading, split_deg=None):
    """The line a sheet prints about its own shading, so a reader can check a crease against the count instead of taking
    either on trust."""
    if shading == 'flat':
        return 'shading flat: face normals, every edge hard'
    if shading == 'smooth':
        hard, n, f = hard_edges(M, 180.0)
        return 'shading smooth: every edge blended (split 180 deg, %d edges hard of %d)' % (hard, n)
    a = shading_split_deg(split_deg)
    hard, n, f = hard_edges(M, a)
    return 'shading split %g deg, %d edges hard of %d (%.2f%%)' % (a, hard, n, 100 * f)


def rasterise(V, F, R, centre, scale, size, ss=2, shading='flat', Nc=None):
    """Orthographic z-buffer. R rows are camera axes. scale = pixels per world unit at final size. Returns dict(mask,
    zbuf, nrm) at size*ss. nrm is the camera-space normal turned toward the viewer: the face normal under 'flat', the
    interpolated corner normal under 'smooth' and 'split' (Nc, world space, aligned to F.ravel(), from sheet_normals)."""
    if shading not in SHADING_MODES:
        raise ValueError('shading must be one of %s, not %r' % (SHADING_MODES, shading))
    if shading != 'flat' and Nc is None:
        raise ValueError('shading %r needs corner normals from sheet_normals(); flat is the only mode that does not' % shading)
    S = size * ss
    s = scale * ss
    P = (V - centre) @ R.T
    px = S / 2 + s * P[:, 0]
    py = S / 2 - s * P[:, 1]
    pz = P[:, 2]
    tri_x, tri_y, tri_z = px[F], py[F], pz[F]
    x0 = np.floor(tri_x.min(1)).astype(int)
    y0 = np.floor(tri_y.min(1)).astype(int)
    x1 = np.floor(tri_x.max(1)).astype(int)
    y1 = np.floor(tri_y.max(1)).astype(int)
    keep = (x1 >= 0) & (y1 >= 0) & (x0 < S) & (y0 < S)
    wid = np.maximum(x1 - x0, y1 - y0) + 1
    nrm_f = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    nrm_f = nrm_f / np.maximum(np.linalg.norm(nrm_f, axis=1, keepdims=True), 1e-30)
    nrm_f = np.where((nrm_f[:, 2] < 0)[:, None], -nrm_f, nrm_f)
    zbuf = np.full(S * S, -np.inf)
    idbuf = np.full(S * S, -1, np.int64)
    cls = np.ceil(np.log2(np.maximum(wid, 1))).astype(int)
    for c in np.unique(cls[keep]):
        sel = np.nonzero(keep & (cls == c))[0]
        w = 1 << int(c)
        per = max(1, int(3_000_000 // (w * w)))
        gy, gx = np.meshgrid(np.arange(w), np.arange(w), indexing='ij')
        gx, gy = gx.ravel(), gy.ravel()
        for i in range(0, len(sel), per):
            t = sel[i:i + per]
            X = x0[t][:, None] + gx[None]
            Y = y0[t][:, None] + gy[None]
            cx, cy = X + 0.5, Y + 0.5
            ax, ay = tri_x[t, 0][:, None], tri_y[t, 0][:, None]
            bx, by = tri_x[t, 1][:, None], tri_y[t, 1][:, None]
            qx, qy = tri_x[t, 2][:, None], tri_y[t, 2][:, None]
            d = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
            ok_d = np.abs(d) > 1e-12
            d = np.where(ok_d, d, 1.0)
            l0 = ((by - qy) * (cx - qx) + (qx - bx) * (cy - qy)) / d
            l1 = ((qy - ay) * (cx - qx) + (ax - qx) * (cy - qy)) / d
            l2 = 1 - l0 - l1
            e = -1e-7
            ins = ok_d & (l0 >= e) & (l1 >= e) & (l2 >= e) & (X >= 0) & (X < S) & (Y >= 0) & (Y < S)
            z = l0 * tri_z[t, 0][:, None] + l1 * tri_z[t, 1][:, None] + l2 * tri_z[t, 2][:, None]
            ti, pi = np.nonzero(ins)
            if not len(ti):
                continue
            pix = Y[ti, pi] * S + X[ti, pi]
            zz = z[ti, pi]
            o = np.lexsort((-zz, pix))          # per pixel, nearest (largest z) first
            pix_o, z_o, t_o = pix[o], zz[o], t[ti[o]]
            first = np.r_[True, pix_o[1:] != pix_o[:-1]]
            pix_o, z_o, t_o = pix_o[first], z_o[first], t_o[first]
            better = z_o > zbuf[pix_o]
            zbuf[pix_o[better]] = z_o[better]
            idbuf[pix_o[better]] = t_o[better]
    mask = (idbuf >= 0).reshape(S, S)
    nrm = np.zeros((S * S, 3))
    hit = idbuf >= 0
    if shading == 'flat':
        nrm[hit] = nrm_f[idbuf[hit]]
    else:
        # INTERPOLATED normal at each pixel: the winning triangle's three corner normals, weighted by barycentrics
        # RECOMPUTED here from the winning triangle and the pixel centre. The candidate loop keeps only the winner's
        # triangle id; carrying 3 barycentrics per candidate pixel would cost more than the z-buffer itself.
        pix = np.nonzero(hit)[0]
        t = idbuf[pix]
        cx, cy = (pix % S) + 0.5, (pix // S) + 0.5
        ax, ay, bx, by, qx, qy = (tri_x[t, 0], tri_y[t, 0], tri_x[t, 1], tri_y[t, 1], tri_x[t, 2], tri_y[t, 2])
        d = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
        d = np.where(np.abs(d) > 1e-12, d, 1.0)
        l0 = ((by - qy) * (cx - qx) + (qx - bx) * (cy - qy)) / d
        l1 = ((qy - ay) * (cx - qx) + (ax - qx) * (cy - qy)) / d
        l2 = 1.0 - l0 - l1
        C = Nc.reshape(-1, 3, 3)[t] @ R.T          # corner normals of the winning triangle, world -> camera space
        nn = l0[:, None] * C[:, 0] + l1[:, None] * C[:, 1] + l2[:, None] * C[:, 2]
        nn = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-30)
        nn = np.where((nn[:, 2] < 0)[:, None], -nn, nn)     # same turn-toward-the-viewer rule as the face normals
        nrm[pix] = nn
    return dict(mask=mask, zbuf=zbuf.reshape(S, S), nrm=nrm.reshape(S, S, 3), ss=ss, size=size, scale=scale,
                fid=idbuf.reshape(S, S), shading=shading)


def shade(r):
    """Clay: one grey, key plus fill plus a little sky. Returns float image (size, size) in 0..1, flat background."""
    n = r['nrm']
    k = np.clip(n @ LIGHT_KEY, 0, 1)
    fl = np.clip(n @ LIGHT_FILL, 0, 1)
    sky = 0.5 + 0.5 * n[..., 1]
    v = CLAY * (0.28 + 0.62 * k + 0.14 * fl + 0.10 * sky)
    img = np.where(r['mask'], np.clip(v, 0, 1), BG)
    ss = r['ss']
    if ss > 1:
        S = img.shape[0] // ss
        img = img.reshape(S, ss, S, ss).mean((1, 3))
    return img


# ---------------------------------------------------------------------------------------------------- silhouettes
def silhouette_numbers(M, up, front, masks, scale, nbands=20):
    """Front against side, from the SAME-scale masks. Widths in world units."""
    u, f, r = frame(up, front)
    P = M.V
    H = float(np.ptp(P @ u))
    Wf = float(np.ptp(P @ r))        # width seen in the front view
    Ds = float(np.ptp(P @ f))        # width seen in the side view (depth)
    out = dict(height=H, front_width=Wf, side_width=Ds,
               front_w_over_h=Wf / H, side_w_over_h=Ds / H, front_over_side_width=Wf / max(Ds, 1e-30))
    ss = masks['front']['ss']
    s = masks['front']['scale'] * ss
    area = {}
    prof = {}
    for v in ('front', 'right'):
        m = masks[v]['mask']
        area[v] = float(m.sum()) / s ** 2
        rows = np.nonzero(m.any(1))[0]
        r0, r1 = rows.min(), rows.max() + 1
        edges = np.linspace(r0, r1, nbands + 1).astype(int)
        span, solid = [], []
        for b in range(nbands):
            blk = m[edges[b]:edges[b + 1]]
            cols = np.nonzero(blk.any(0))[0]
            span.append(float(cols.max() - cols.min() + 1) / s if len(cols) else 0.0)
            solid.append(float(blk.sum()) / max(blk.shape[0], 1) / s)
        prof[v] = (span, solid)
    out['front_silhouette_area'] = area['front']
    out['side_silhouette_area'] = area['right']
    out['area_ratio_front_over_side'] = area['front'] / max(area['right'], 1e-30)
    out['band_span_front'] = prof['front'][0]
    out['band_span_side'] = prof['right'][0]
    out['band_ratio_front_over_side'] = [a / b if b > 0 else float('nan') for a, b in zip(prof['front'][0], prof['right'][0])]
    out['band_solid_front'] = prof['front'][1]
    out['band_solid_side'] = prof['right'][1]
    out['bands_top_first'] = nbands
    return out


# -------------------------------------------------------------------------------------------------- cross sections
def principal_axis(M, seed=0):
    P, _ = sample_surface(M, 30000, seed)
    P = P - P.mean(0)
    w, v = np.linalg.eigh(np.cov(P.T))
    a = v[:, -1]
    k = np.argmax(np.abs(a))
    return a * np.sign(a[k]), np.sqrt(np.maximum(w[::-1], 0))


def plane_basis(a):
    a = unit(a)
    t = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = unit(np.cross(a, t))
    e2 = np.cross(a, e1)
    return e1, e2


def section(M, a, t):
    """Slice by the plane a . x = t. Returns segment endpoints (n,2,3), area of closed components, outline length,
    loop count. Area is the shoelace sum over segments oriented by the face normal, so holes subtract and no chaining
    is needed. It is exact only for closed outward components; open components add outline length but no area."""
    V, F = M.V, M.F
    d = V @ a - t
    dd = d[F]
    pos = dd > 0
    cross = pos.any(1) & (~pos).any(1)
    # a vertex exactly on the plane counts as below, so the cut is never degenerate
    idx = np.nonzero(cross)[0]
    if not len(idx):
        return dict(seg=np.zeros((0, 2, 3)), area=0.0, length=0.0, loops=0, open_length=0.0)
    Fi = F[idx]
    dI = dd[idx]
    pI = pos[idx]
    lone_pos = pI.sum(1) == 1
    # the lone vertex (on its own side) and the two others
    lone = np.where(lone_pos, np.argmax(pI, 1), np.argmax(~pI, 1))
    o1, o2 = (lone + 1) % 3, (lone + 2) % 3
    r_ = np.arange(len(idx))
    vl, v1, v2 = Fi[r_, lone], Fi[r_, o1], Fi[r_, o2]
    dl, d1, d2 = dI[r_, lone], dI[r_, o1], dI[r_, o2]
    t1 = dl / (dl - d1)
    t2 = dl / (dl - d2)
    p1 = V[vl] + (V[v1] - V[vl]) * t1[:, None]
    p2 = V[vl] + (V[v2] - V[vl]) * t2[:, None]
    n = face_normals(V, Fi)
    T = np.cross(a[None], n)                 # travel direction for counter-clockwise seen from +a
    flip = np.einsum('ij,ij->i', p2 - p1, T) < 0
    pa = np.where(flip[:, None], p2, p1)
    pb = np.where(flip[:, None], p1, p2)
    seg = np.stack([pa, pb], 1)
    closed = M.face_closed[idx]
    ar = 0.5 * np.einsum('ij,j->i', np.cross(pa, pb), a)
    length = np.linalg.norm(pb - pa, axis=1)
    area = float(ar[closed].sum())
    # loops: segments joined through the mesh edge they cut
    nv = len(V)
    ea = np.minimum(vl, v1) * nv + np.maximum(vl, v1)
    eb = np.minimum(vl, v2) * nv + np.maximum(vl, v2)
    ek, inv = np.unique(np.r_[ea, eb], return_inverse=True)
    m = len(idx)
    g = sparse.coo_matrix((np.ones(m), (inv[:m], inv[m:])), shape=(len(ek), len(ek)))
    nl, _ = connected_components(g, directed=False)
    return dict(seg=seg, area=area, length=float(length.sum()), loops=int(nl), open_length=float(length[~closed].sum()))


def loops_with_area(seg, close_tol=1e-9):
    """EACH LOOP OF ONE SECTION, WITH ITS ENCLOSED AREA. section() returns the loop count and the total signed area, which
    is the right number for a progression and useless for saying WHICH loop a reader is looking at. Chains the segments
    into closed polylines and takes the shoelace of each. Returns [(area, centroid_2d, n_points)] in the section plane's
    own coordinates, largest first."""
    from collections import defaultdict
    key = lambda q: (round(float(q[0]), 9), round(float(q[1]), 9))
    adj = defaultdict(list)
    for k, (p_, q_) in enumerate(seg):
        adj[key(p_)].append((k, q_)); adj[key(q_)].append((k, p_))
    used, out = set(), []
    for k, (p_, q_) in enumerate(seg):
        if k in used:
            continue
        used.add(k); poly = [p_, q_]; cur = q_
        while True:
            nxt = None
            for kk, r_ in adj[key(cur)]:
                if kk not in used:
                    nxt = (kk, r_); break
            if nxt is None:
                break
            used.add(nxt[0]); cur = nxt[1]; poly.append(cur)
            if np.linalg.norm(np.asarray(cur, float) - np.asarray(poly[0], float)) < close_tol:
                break
        P = np.asarray(poly, float)
        if len(P) < 3:
            continue
        A = 0.5 * abs(float(np.dot(P[:-1, 0], P[1:, 1]) - np.dot(P[1:, 0], P[:-1, 1])))
        out.append((A, P[:-1].mean(0), len(P)))
    return sorted(out, key=lambda t: -t[0])


def section_series(M, a, n=24, margin=0.03, extra=None):
    """n sections across the axis, plus `extra` fractions sampled on top of them. A 24-step series across a chair puts the
    seat's whole transition inside one step: the area goes 0.00763 at 40% to 0.1625 at 44%, so the feature that matters is
    under-resolved by a factor of a few while 80% of the samples sit on the legs and the back."""
    a = unit(a)
    pr = M.V @ a
    lo, hi = pr.min(), pr.max()
    ts = list(np.linspace(lo + margin * (hi - lo), hi - margin * (hi - lo), n))
    if extra:
        ts += [lo + float(f) * (hi - lo) for f in extra]
        ts = sorted(set(round(t, 12) for t in ts))
    rows = []
    for t in ts:
        s = section(M, a, t)
        s['t'] = float(t)
        s['frac'] = float((t - lo) / (hi - lo))
        rows.append(s)
    return rows, lo, hi


def area_progression(rows):
    A = np.array([r['area'] for r in rows])
    out = dict(areas=A.tolist(), fractions=[r['frac'] for r in rows], loops=[r['loops'] for r in rows])
    ratio = A[1:] / np.maximum(A[:-1], 1e-6 * max(A.max(), 1e-30))
    out['step_ratios'] = ratio.tolist()
    if len(ratio):
        j = int(np.argmax(ratio))
        k = int(np.argmin(ratio))
        out['largest_rise'] = dict(ratio=float(ratio[j]), at_fraction=float(0.5 * (rows[j]['frac'] + rows[j + 1]['frac'])))
        out['largest_drop'] = dict(ratio=float(ratio[k]), at_fraction=float(0.5 * (rows[k]['frac'] + rows[k + 1]['frac'])))
    # pinches and bulges: local extrema measured against the NEAREST local peak/trough on each side. The global extremes on each
    # side are wrong: a capped solid has its smallest sections at the caps, so every local maximum in the middle compares against a
    # cap and reports a bulge that is not there (a plain capsule reported 1.8x at three places). Walk out to the first local extremum
    # instead, and fall back to the global extreme only when the profile is monotone to the end.
    def nearest(i, step, want):
        j = i + step
        while 0 < j < len(A) - 1:
            a, b, c = A[j - 1], A[j], A[j + 1]
            if want == 'min' and b <= a and b <= c and (b < a or b < c):
                return b
            if want == 'max' and b >= a and b >= c and (b > a or b > c):
                return b
            j += step
        return None

    pinches, bulges = [], []
    lp = out['loops']
    for i in range(1, len(A) - 1):
        if not (lp[i - 1] == lp[i] == lp[i + 1]):
            continue            # the section topology changes here (a branch starts or ends): not judged as a pinch or bulge
        if A[i] <= A[i - 1] and A[i] <= A[i + 1] and (A[i] < A[i - 1] or A[i] < A[i + 1]):
            L = nearest(i, -1, 'max'); R_ = nearest(i, +1, 'max')
            cand = [v for v in (L, R_) if v is not None]
            ref = min(cand) if cand else min(A[:i + 1].max(), A[i:].max())
            if ref > 0 and A[i] / ref < PINCH_FLAG:
                pinches.append(dict(at_fraction=rows[i]['frac'], area=float(A[i]), ratio_to_lower_peak=float(A[i] / ref)))
        if A[i] >= A[i - 1] and A[i] >= A[i + 1] and (A[i] > A[i - 1] or A[i] > A[i + 1]):
            L = nearest(i, -1, 'min'); R_ = nearest(i, +1, 'min')
            cand = [v for v in (L, R_) if v is not None]
            ref = max(cand) if cand else max(A[:i + 1].min(), A[i:].min())
            if ref > 0 and A[i] / ref > BULGE_FLAG:
                bulges.append(dict(at_fraction=rows[i]['frac'], area=float(A[i]), ratio_to_higher_trough=float(A[i] / ref)))
    out['pinches'] = pinches
    out['bulges'] = bulges
    out['max_over_min_area'] = float(A.max() / max(A[A > 0].min(), 1e-30)) if (A > 0).any() else float('nan')
    return out


# ---------------------------------------------------------------------------------------------- symmetry halves
def left_right_deviation(M, up, front, n=60000, seed=1):
    """Mirror the surface across the plane normal to the viewer's right axis. The plane offset is searched within +-5%
    of the width around the bounding-box centre for the smallest median mirror distance (so a shape built off-centre
    is not punished for it). Deviation = distance from each mirrored sample to the nearest original surface sample;
    floor is the sample spacing. Returns max, p99, p95, mean, as fractions of the bounding diagonal, plus location."""
    u, f, r = frame(up, front)
    P, _ = sample_surface(M, n, seed)
    tree = cKDTree(P)
    pr = P @ r
    c0 = 0.5 * (M.V @ r).min() + 0.5 * (M.V @ r).max()
    ext = np.ptp(M.V @ r)
    sub = P[::max(1, n // 12000)]
    best = None
    for dc in np.linspace(-0.05, 0.05, 21) * ext:
        c = c0 + dc
        Q = sub - 2 * ((sub @ r) - c)[:, None] * r[None]
        d = tree.query(Q)[0]
        m = np.median(d)
        if best is None or m < best[0]:
            best = (m, c)
    c = best[1]
    Q = P - 2 * ((P @ r) - c)[:, None] * r[None]
    d = tree.query(Q)[0]
    j = int(np.argmax(d))
    spacing = float(np.sqrt(M.area / n))
    D = M.diag
    return dict(plane_offset_along_right=float(c), offset_from_bbox_centre=float(c - c0),
                max=float(d.max()), p99=float(np.quantile(d, 0.99)), p95=float(np.quantile(d, 0.95)), mean=float(d.mean()),
                max_frac_diag=float(d.max() / D), p99_frac_diag=float(np.quantile(d, 0.99) / D),
                p95_frac_diag=float(np.quantile(d, 0.95) / D), mean_frac_diag=float(d.mean() / D),
                sample_spacing=spacing, max_at=P[j].tolist(), max_side='left' if (P[j] @ r) > c else 'right')


# ------------------------------------------------------------------------------------------------------- creases
def edge_dihedrals(M):
    """Signed dihedral per interior (two-face) edge, degrees, and edge midpoints. Same formula as
    core/test_fuse_join.dihedral_sharpest_concave: atan2(e . (n1 x n2), n1 . n2), e the shared edge as wound in face 1.
    Returns ang, mid, a, b (vertex ids of the edge), signed_ok (False on edges of open components: orientation of an
    open sheet is arbitrary, so the sign there is not a concavity)."""
    V, F, ed = M.V, M.F, M.edges
    nn = face_normals(V, F)
    r1, r2 = ed['r1'], ed['r2']
    f1, f2 = ed['face_of'][r1], ed['face_of'][r2]
    E = ed['E']
    edir = V[E[r1, 1]] - V[E[r1, 0]]
    edir = edir / np.maximum(np.linalg.norm(edir, axis=1, keepdims=True), 1e-30)
    cross_n = np.cross(nn[f1], nn[f2])
    ang = np.degrees(np.arctan2(np.einsum('ij,ij->i', cross_n, edir), np.einsum('ij,ij->i', nn[f1], nn[f2])))
    mid = 0.5 * (V[E[r1, 0]] + V[E[r1, 1]])
    return ang, mid, E[r1, 0], E[r1, 1], M.face_closed[f1] & M.face_closed[f2]


CURV_STEP = 2.0        # a curvature step is flagged when it exceeds this multiple of the surface's median edge curvature
CURV_CHAIN = 4         # a chain shorter than this many edges is dimpling noise, counted but not listed
SIGN_DEG = 1.0         # a step must move the dihedral by more than this across one edge to count at all


def curvature_steps(M, ratio_thr=CURV_STEP, min_edges=CURV_CHAIN):
    """CURVATURE DISCONTINUITY, the row a crease angle cannot see.

    A crease angle is a C0 measure: it reports a jump in the TANGENT. A ridge between two key windows is a jump in
    CURVATURE - the surface is continuous, the tangent is continuous, and the curvature steps - and it is plainly visible
    as a band while every dihedral angle stays under 20 degrees. The envelope of a solved key fit scored zero creases and
    showed four visible bands, which is how this row came to exist.

    Measure: each interior edge carries a normal curvature k = dihedral / edge length. Its neighbours are the edges that
    share a face with it. A step is |k_e - mean(k of its neighbours)|, reported as a multiple of the surface's MEDIAN |k|,
    so the number is scale free: 1 is "same curvature as everywhere else", 2 is "the curvature doubles across one edge".
    Reported as a count and a fraction of interior edges, the longest chain, and the worst multiple. PASS or FAIL on chains
    at or above min_edges, so a single noisy edge cannot fail a surface and a real band cannot hide.
    """
    ang, mid, a, b, ok = edge_dihedrals(M)
    V, ed = M.V, M.edges
    E = ed['E']
    ne = len(E)
    L = np.linalg.norm(V[E[:, 0]] - V[:, :][E[:, 1]], axis=1)
    D = V[E[:, 1]] - V[E[:, 0]]
    D = D / np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-30)
    kk = np.full(ne, np.nan)
    kk[ed['r1']] = np.radians(ang) / np.maximum(L[ed['r1']], 1e-12)
    # neighbour pairs through shared faces, kept only where the two edges run PARALLEL: a curvature step shows up between
    # neighbouring rings, and averaging across the band as well as along it cancels the very thing being measured
    eid = ed['inv'].reshape(-1, 3)
    src = np.r_[eid[:, 0], eid[:, 0], eid[:, 1]]
    dst = np.r_[eid[:, 1], eid[:, 2], eid[:, 2]]
    perp = np.abs(np.einsum('ij,ij->i', D[src], D[dst])) < 0.4     # ACROSS the band, not along it
    src, dst = src[perp], dst[perp]
    valid = ~np.isnan(kk[src]) & ~np.isnan(kk[dst])
    src, dst = src[valid], dst[valid]
    num = np.bincount(src, weights=kk[dst], minlength=ne)
    cnt = np.bincount(src, minlength=ne).astype(float)
    absn = np.bincount(src, weights=np.abs(kk[dst]), minlength=ne)
    with np.errstate(invalid='ignore', divide='ignore'):
        nbr_mean = np.where(cnt > 0, num / np.maximum(cnt, 1), np.nan)
        nbr_scale = np.where(cnt > 0, absn / np.maximum(cnt, 1), np.nan)
    interior = ~np.isnan(kk)
    global_scale = float(np.nanmedian(np.abs(kk[interior]))) if interior.any() else 1.0
    local = np.maximum(nbr_scale, max(global_scale, 1e-9))
    step = np.abs(kk - nbr_mean)
    ratio = np.where(interior, step / local, 0.0)
    significant = (step * L) > np.radians(SIGN_DEG)
    hot = interior & significant & (ratio > ratio_thr)
    out = dict(verdict='NOT VALIDATED', ratio_threshold=ratio_thr, sign_deg=SIGN_DEG, scale=global_scale, n_edges=int(interior.sum()),
               n_hot=int(hot.sum()), frac_hot=float(hot.sum()) / max(int(interior.sum()), 1),
               max_ratio=float(np.nanmax(np.where(hot, ratio, 0.0))) if hot.any() else 0.0, at=None, chains=[])
    midall = np.zeros((ne, 3))
    midall[:] = 0.5 * (V[E[:, 0]] + V[E[:, 1]])
    if hot.any():
        # chains: connected runs of hot edges
        lab = -np.ones(ne, np.int64)
        hot_ids = np.nonzero(hot)[0]
        adj = {}
        for s_, d_ in zip(src, dst):
            if hot[s_] and hot[d_]:
                adj.setdefault(int(s_), []).append(int(d_))
        seen = set()
        for h0 in hot_ids:
            if int(h0) in seen:
                continue
            stack, comp = [int(h0)], []
            seen.add(int(h0))
            while stack:
                e = stack.pop()
                comp.append(e)
                for n_ in adj.get(e, []):
                    if n_ not in seen:
                        seen.add(n_)
                        stack.append(n_)
            lab[comp] = len(out['chains'])
            out['chains'].append(dict(edges=len(comp), max_ratio=float(np.max(ratio[comp])),
                                      at=midall[comp[int(np.argmax(ratio[comp]))]].tolist()))
        out['chains'] = [c for c in out['chains'] if c['edges'] >= min_edges]
        out['chains'].sort(key=lambda c: -c['edges'])
        if out['chains']:
            out['verdict'] = 'FAIL'
            out['at'] = out['chains'][0]['at']
    if out['at'] is not None:
        out['at'] = list(np.asarray(out['at']).ravel())
    return out


def _mem_available():
    """Bytes the OS says can be handed out without swapping, or None where there is no such file."""
    try:
        with open('/proc/meminfo') as f:
            for line in f:
                if line.startswith('MemAvailable:'):
                    return float(line.split()[1]) * 1024.0
    except OSError:
        pass
    return None


def sheet_separation(M, n=120000, factor=SHEET_FACTOR, opposed=SHEET_OPPOSED, seed=0):
    """THE RESOLUTION FLOOR. Minimum distance between two OPPOSITE-FACING sheets of the surface, against the mesh's own median edge.
    A feature thinner than the cell cannot be meshed: the two sheets get bridged and the mesh folds back on itself, so the fault
    shows up as a fold-back or a crease at a place whose field looks fine. Adjacent points on one smooth sheet have nearly parallel
    normals, so they are never mistaken for two sheets. PASS or FAIL, not a number to compare with an angle.
    Not meaningful on a mesh whose cell is a large fraction of the object (a coarse box): the check says so and stays PASS."""
    thr = factor * M.edge_median
    if thr > 0.05 * M.diag:
        return dict(verdict='PASS', not_meaningful=True, threshold=thr, factor=factor, median_edge=M.edge_median,
                    note='median edge is %.1f%% of the diagonal, so a cell-relative thinness test cannot say anything; '
                         'mesh finer than that and rerun' % (100 * thr / max(M.diag, 1e-30)))
    # sample densely enough to see a pair at the threshold, and no denser than the pair count allows
    n_eff = int(np.clip(8 * M.area / (thr * thr), 20000, n))
    n_eff = int(min(n_eff, np.sqrt(4e6 * M.area / (np.pi * thr * thr))))
    n_eff = max(n_eff, 2000)
    P, fid = sample_surface(M, n_eff, seed)
    N = face_normals(M.V, M.F)[fid]
    # faces that share a vertex are the same sheet one ring apart, not two sheets: exclude them before any distance is read
    nbr = _face_neighbours(M)
    out = dict(threshold=thr, factor=factor, median_edge=M.edge_median, samples=n_eff,
               sample_spacing=float(np.sqrt(M.area / max(n_eff, 1))), pairs_within_threshold=0,
               n_pairs=0, min_separation=None, at=None, searched_to=WIDE * thr)
    # CHUNKED ENUMERATION, SAME PAIR SET. query_pairs returns the whole set at once, and on a body whose walls are close to
    # the search radius that set is ~10^7 pairs: 21.2M at the default n on the stair, 351 MB for the index array alone at
    # 14.7M pairs, peak RSS 1.7 GB at 13.3M, OOM-killed at n >= 100000 on a 1.9 GB box - so the default n = 120000 was
    # never actually run there. Enumerating the SAME unique pairs (i < j, inside WIDE*thr) one block of query points at a
    # time gives the identical set, checked against query_pairs on the stair: 5,311,328 pairs at n 60000 and 21,200,369 at
    # n 120000, exact, with a peak that does not grow with n (803 MB at n 120000, 4.1 s) where the one-shot version died.
    tree = cKDTree(P)
    # THE BLOCK IS SIZED FROM WHAT IS AVAILABLE NOW, not from a constant, because this box is shared: a 20000-point block
    # peaks at 1260 MB on the stair at the default n, which fits alone and does not fit beside a second run. 20% of
    # MemAvailable per block leaves room for another caller doing the same thing.
    _avail = _mem_available()
    _blk_n = PAIR_BLOCK if _avail is None else int(np.clip(0.15 * _avail / PAIR_BLOCK_BYTES, 2000, 40000))
    _n_raw = _n_anti = _n_mat = _n_opp = 0
    _best = _best_thin = None
    for _s in range(0, n_eff, _blk_n):
        _blk = np.arange(_s, min(_s + _blk_n, n_eff))
        _lists = tree.query_ball_point(P[_blk], WIDE * thr)
        _lens = np.fromiter((len(_l) for _l in _lists), np.int64, len(_lists))
        if not _lens.sum():
            continue
        _i = np.repeat(_blk, _lens)
        _j = np.concatenate([np.asarray(_l, np.int64) for _l in _lists])
        _keep = _j > _i                    # each unordered pair once, exactly as query_pairs reports it
        i0, i1 = _i[_keep], _j[_keep]
        _n_raw += int(len(i0))
        keep = ~_is_neighbour(nbr, len(M.F), fid[i0], fid[i1])
        i0, i1 = i0[keep], i1[keep]
        if not len(i0):
            continue
        dv = P[i1] - P[i0]
        d = np.linalg.norm(dv, axis=1)
        u = dv / np.maximum(d, 1e-30)[:, None]
        # MATERIAL BETWEEN THE TWO SHEETS, which is what a wall is: each point lies behind the other's outward direction. Comparing
        # the normals with each other failed on a hollow, where the cavity shell is also wound outward so the two sheets face the
        # same way. This needs no winding convention and agrees with the role for every closed shell.
        ca = np.einsum('ij,ij->i', N[i0], u)
        cb = np.einsum('ij,ij->i', N[i1], -u)
        dot = np.einsum('ij,ij->i', N[i0], N[i1])
        # THREE CONDITIONS, ALL REQUIRED, because either one alone admits a class of pairs that is not a wall:
        #   ANTIPARALLEL - two faces of one wall point away from each other (dot < -0.5). Alone this missed a hollow's
        #     cavity shell, which is wound outward like the skin, so a wall read PASS on a 9.7 mm wall at a 4.0 mm cell.
        #   MATERIAL BETWEEN - each point lies behind the other's outward direction. Alone this admits a CORNER: across
        #     a sharp edge two faces are arbitrarily close and both point partly at each other (measured on this chair:
        #     3.78 mm at a foot clipped by z = 0, and 3.86 mm where the cove is cut at the gate plane, normals 76 deg
        #     apart, nothing between them).
        #   NOT ADJACENT - no shared vertex, so one sheet one ring away is not read as a second sheet.
        mat = (ca < -abs(opposed)) & (cb < -abs(opposed))
        anti = dot < -abs(opposed)
        opp = anti & mat
        _n_anti += int((anti & (d < thr)).sum())
        _n_mat += int((mat & (d < thr)).sum())
        _n_opp += int((opp & (d < thr)).sum())
        # THE NUMBER BESIDE THE COUNT: closest approach between two opposite-facing sheets, searched out to WIDE x the
        # threshold, so a clean mesh still carries a distance instead of a None. A count with no distance beside it cannot
        # tell "clean" from "not yet resolved" (the ear case: 0 fold-backs with the sheets 0.83 of a cell apart).
        if opp.any():
            j = int(np.argmin(d[opp]))
            if _best is None or d[opp][j] < _best[0]:
                _best = (float(d[opp][j]), int(i0[opp][j]), int(i1[opp][j]), float(dot[opp][j]))
        if (opp & (d < thr)).any():
            j = int(np.argmin(d[opp & (d < thr)]))
            if _best_thin is None or d[opp & (d < thr)][j] < _best_thin[0]:
                _best_thin = (float(d[opp & (d < thr)][j]), int(i0[opp & (d < thr)][j]), int(i1[opp & (d < thr)][j]))
        del dv, d, u, ca, cb, dot, i0, i1
    out['pairs_within_threshold'] = _n_raw
    if _n_raw:
        out['n_pairs_antiparallel'] = _n_anti
        out['n_pairs_material_between'] = _n_mat
        out['n_pairs'] = _n_opp
        if _best is not None:
            out.update(min_separation=_best[0], min_separation_median_edges=float(_best[0] / M.edge_median),
                       at=(0.5 * (P[_best[1]] + P[_best[2]])).tolist(), normals_dot=_best[3])
        if _best_thin is not None:
            out['thin_at'] = (0.5 * (P[_best_thin[1]] + P[_best_thin[2]])).tolist()
    # A THRESHOLD FINER THAN THE SAMPLE SPACING CANNOT FAIL. A pair at the threshold can sit between two samples and be
    # stepped over by every one of them, so a PASS on that spacing is a statement about the spacing and not about the mesh.
    # Measured on the head at h 1.60: threshold 1.600 mm searched at 1.523 mm spacing returned PASS, and an exact
    # point-to-triangle search (scripts/sheet_min_proved.py, coverage proved by a circumradius lower bound) found a
    # 0.9099 mm wall in the left ear and a 1.368 mm wall at the left lateral canthus. Two samples per threshold is the
    # condition for the test to be able to see a pair at its own threshold at all.
    sp = out['sample_spacing']
    if out['n_pairs']:
        out['verdict'] = 'FAIL'
    elif thr <= 2.0 * sp:
        out['verdict'] = 'UNPROVEN'
        out['note'] = ('threshold %.3f mm is not above twice the sample spacing %.3f mm, so a pair at the threshold can '
                       'sit between two samples and never be seen: this is not a pass. Search exactly '
                       '(scripts/sheet_min_proved.py) or sample finer than the threshold.' % (thr * 1e3, sp * 1e3))
    else:
        out['verdict'] = 'PASS'
    return out


def wall_between_components(M, h=None, factor=SHEET_FACTOR):
    """THIN WALLS BETWEEN COMPONENTS, driven by the geometry instead of by luck.

    Uniform sampling on two independent surfaces cannot be relied on to find a thin wall: at 6.7 mm sample spacing against a 6.5 to
    9.7 mm wall almost every close pair lies along a sheet rather than across the wall, which is what the old diagnostic showed
    (275,570 pairs inside 12 mm, median cosine -0.01, no cross-wall pair). So for every vertex of each component take its NEAREST
    vertex on each other component: linear, and it guarantees a cross-component pair for every vertex, so a wall cannot be missed
    by luck.

    Whether material lies between the two components is decided by ROLE, the one fact component_roles() determines: the material
    direction at a vertex is -sign * N, which is inward for a solid skin and outward for a cavity shell. The segment must run along
    the material direction at BOTH ends. Returns None for a single-component mesh.
    """
    if M.n_comp < 2:
        return None
    thr = factor * M.edge_median
    fn = face_normals(M.V, M.F)
    comps = [np.unique(M.F[M.face_comp == c]) for c in range(M.n_comp)]
    vn = {}
    for c in range(M.n_comp):
        f = M.face_comp == c
        acc = np.zeros((len(M.V), 3)); cnt = np.zeros(len(M.V))
        for k in range(3):
            np.add.at(acc, M.F[f, k], fn[f])
            np.add.at(cnt, M.F[f, k], 1.0)
        vn[c] = acc / np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-30)
    out = dict(threshold=thr, factor=factor, median_edge=M.edge_median, pairs=[])
    for a in range(M.n_comp):
        for b in range(M.n_comp):
            if a == b:
                continue
            Pa = M.V[comps[a]]
            d, j = cKDTree(M.V[comps[b]]).query(Pa)
            Pb = M.V[comps[b]][j]
            u = (Pb - Pa) / np.maximum(d, 1e-30)[:, None]
            ma = -_role_sign(M, a) * vn[a][comps[a]]
            mb = -_role_sign(M, b) * vn[b][comps[b]][j]
            along = (np.einsum('ij,ij->i', ma, u) > 0.5) & (np.einsum('ij,ij->i', mb, -u) > 0.5)
            rec = dict(a=a, b=b, n=int(along.sum()), facing=float(along.mean()), vertices=int(len(Pa)),
                       role_a=str(M.comp_role[a]), role_b=str(M.comp_role[b]), min=None)
            if along.any():
                dd = d[along]
                k = int(dd.argmin())
                rec.update(min=float(dd.min()), median=float(np.median(dd)),
                           at=(0.5 * (Pa[along][k] + Pb[along][k])).tolist(),
                           under_threshold=int((dd < thr).sum()),
                           min_cells=(float(dd.min() / h) if h else None),
                           min_median_edges=float(dd.min() / max(M.edge_median, 1e-30)))
            out['pairs'].append(rec)
    return out


def _role_sign(M, c):
    """+1 for solid, -1 for cavity, from the roles component_roles() decided once."""
    return 1.0 if str(M.comp_role[c]) == 'solid' else -1.0


def _face_neighbours(M):
    """Sorted int64 keys (fa * n_f + fb) for every pair of faces that share a vertex. Two faces one ring apart are the same
    sheet, so their distance is the cell size, not a separation. Sparse throughout: 200k faces would need 160 GB as a dense
    boolean matrix."""
    nf = len(M.F)
    A = sparse.csr_matrix((np.ones(M.F.size), (M.F.reshape(-1), np.repeat(np.arange(nf), 3))),
                          shape=(int(M.F.max()) + 1, nf))
    C = (A.T @ A).tocoo()
    k = C.row != C.col
    return np.sort(C.row[k].astype(np.int64) * nf + C.col[k])


def _is_neighbour(nbr, nf, fa, fb):
    """Which of the (fa, fb) pairs are one-ring neighbours, against the sorted key array from _face_neighbours."""
    if nbr is None or len(nbr) == 0:
        return np.zeros(len(fa), bool)
    key = fa.astype(np.int64) * nf + fb
    i = np.searchsorted(nbr, key)
    hit = np.zeros(len(key), bool)
    ok = i < len(nbr)
    hit[ok] = nbr[i[ok]] == key[ok]
    return hit


def _intervals_overlap(Ta, Tb, Na, Nb, db_on_a, da_on_b, tol):
    """Moller's interval test for pairs already known to straddle each other's planes. Ta, Tb: (m,3,3) triangles; db_on_a: (m,3) signed
    distances of Tb's vertices to Ta's plane, da_on_b: same the other way. Both triangles cross the line L = Na x Nb in an interval;
    the pair intersects only if the two intervals overlap. Plane straddle alone (the old test) is necessary, not sufficient: two
    separate, nearly coplanar triangles on a curved surface straddle each other's planes without touching."""
    D = np.cross(Na, Nb)
    Dn = np.linalg.norm(D, axis=1, keepdims=True)
    D = D / np.maximum(Dn, 1e-30)
    def interval(T, d):
        p = np.einsum('mkj,mj->mk', T, D)
        ts = []
        for a_, b_ in ((0, 1), (1, 2), (2, 0)):
            da, db = d[:, a_], d[:, b_]
            cr = (da * db) < 0
            t = np.where(cr, p[:, a_] + (p[:, b_] - p[:, a_]) * da / np.where(cr, da - db, 1.0), np.nan)
            ts.append(t)
        ts = np.stack(ts, 1)
        # a vertex lying on the plane (|d| tiny) is also an interval end
        on = np.abs(d) < 1e-12
        ts = np.concatenate([ts, np.where(on, p, np.nan)], 1)
        return np.nanmin(ts, 1), np.nanmax(ts, 1)
    with np.errstate(all='ignore'):
        a0, a1 = interval(Ta, da_on_b.T.T if False else np.stack([np.einsum('mj,mj->m', Nb, Ta[:, k] - Tb[:, 0]) for k in range(3)], 1))
        b0, b1 = interval(Tb, np.stack([np.einsum('mj,mj->m', Na, Tb[:, k] - Ta[:, 0]) for k in range(3)], 1))
    ok = (np.minimum(a1, b1) - np.maximum(a0, b0)) > tol
    return np.where(np.isnan(ok.astype(float)) | (Dn[:, 0] < 1e-12), False, ok)


def _bary_inside(T, X, eps):
    """Is X strictly inside triangle T (X assumed to lie in T's plane)? Barycentric all above eps. (m,3,3) and (m,3)."""
    v0 = T[:, 1] - T[:, 0]
    v1 = T[:, 2] - T[:, 0]
    v2 = X - T[:, 0]
    d00 = np.einsum('ij,ij->i', v0, v0)
    d01 = np.einsum('ij,ij->i', v0, v1)
    d11 = np.einsum('ij,ij->i', v1, v1)
    d20 = np.einsum('ij,ij->i', v2, v0)
    d21 = np.einsum('ij,ij->i', v2, v1)
    den = d00 * d11 - d01 * d01
    ok = np.abs(den) > 1e-30
    v = np.where(ok, (d11 * d20 - d01 * d21) / np.where(ok, den, 1), -1)
    w = np.where(ok, (d00 * d21 - d01 * d20) / np.where(ok, den, 1), -1)
    u = 1.0 - v - w
    return ok & (u > eps) & (v > eps) & (w > eps)


def _pierces(Ta, Tb, Na, Nb, eps):
    """Does an edge of one triangle pierce the INTERIOR of the other? (m,) bool."""
    m = len(Ta)
    out = np.zeros(m, bool)
    for S, O, No in ((Ta, Tb, Nb), (Tb, Ta, Na)):
        for k in range(3):
            P0 = S[:, k]
            P1 = S[:, (k + 1) % 3]
            d0 = np.einsum('ij,ij->i', No, P0 - O[:, 0])
            d1 = np.einsum('ij,ij->i', No, P1 - O[:, 0])
            cross = (d0 * d1) < 0
            if not cross.any():
                continue
            t = np.where(cross, d0 / np.where(np.abs(d0 - d1) > 1e-30, d0 - d1, 1.0), 0.0)
            X = P0 + t[:, None] * (P1 - P0)
            out |= cross & _bary_inside(O, X, eps)
    return out


def self_intersections(M, tol_factor=0.02, chunk=20000, max_hits=200000, exact=True):
    """SELF-INTERSECTION, the third validity fault. Two triangles of the same surface that pass through each other, or two faces in
    exactly the same place, make the object invalid: a boolean on it is undefined, a volume is wrong, a renderer fights itself.
    PASS or FAIL, not a score.

    Two classes, because they need different tests:
      crossing   : the two triangles cross the other's plane with vertices strictly on both sides (a tolerance of tol_factor x the
                   median edge keeps shared-edge neighbours out: their shared vertices sit on the plane, so they never straddle it).
      duplicate  : three vertices in the same places as another face's three, in any order and either winding. This is the tower's
                   terrace fault in miniature and the smallest mesh that can show it.
    Broad phase is one KDTree per SIZE CLASS (log2 of the circumradius), queried per class pair at the two classes' own
    maximum radii (ported from bool1, measured 1219 MB -> 197 MB on a 50,400-triangle mixed mesh); the pair tests are
    vectorised. A coplanar overlap that is NOT an exact duplicate (two faces in the same plane, partly overlapping, different vertices)
    is not detected: that needs a 2D polygon clip and is stated as a known limit rather than pretended.
    """
    V, F = M.V, M.F
    tol = tol_factor * M.edge_median
    tri = V[F]
    C = tri.mean(1)
    rad = np.linalg.norm(tri - C[:, None, :], axis=2).max(1)
    # duplicates: round the vertices to the tolerance and hash the sorted triple
    q = np.round(V / max(tol, 1e-12)).astype(np.int64)
    keys = np.sort(q[F], axis=1)
    _, inv, cnt = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    dup_groups = np.nonzero(cnt > 1)[0]
    # THE HASH ONLY NOMINATES. A collision is not a duplicate: with a tolerance of 2 per cent of the MEDIAN edge, any mesh
    # with a wide range of edge sizes puts distinct slivers in the same cell (the boolean agent measured 14 false duplicates
    # on a clean union). Each nominated group is confirmed against the faces' OWN shortest edge.
    dup_faces = []
    for g in dup_groups:
        idx = np.nonzero(inv == g)[0]
        if len(idx) < 2:
            continue
        tri_g = tri[idx]
        own = np.linalg.norm(np.stack([tri_g[:, 1] - tri_g[:, 0], tri_g[:, 2] - tri_g[:, 1],
                                       tri_g[:, 0] - tri_g[:, 2]], 1), axis=2).min(1)
        order = np.argsort(tri_g.sum(2), axis=1)
        tri_s = np.take_along_axis(tri_g, order[:, :, None], axis=1)
        for a_ in range(len(idx)):
            for b_ in range(a_ + 1, len(idx)):
                lim = 0.10 * min(own[a_], own[b_])
                if np.abs(tri_s[a_] - tri_s[b_]).max() <= lim:
                    dup_faces.extend([idx[a_], idx[b_]])
    dup_faces = sorted(set(dup_faces))
    n_dup_faces = len(dup_faces)
    # TWO DIFFERENT MEASUREMENTS THAT USED TO SHARE ONE NAME. "Duplicate faces" meant either (a) an exact duplicate vertex triple -
    # the same three INDICES, a structural fault a cold check finds - or (b) two triangles in the same place with DISTINCT
    # vertices, a geometry fault a tolerance check finds. The boolean agent had both reported under one name and they looked like
    # a disagreement between two checks when they were answering different questions. They are named and printed separately now.
    sk = np.sort(F, axis=1)
    _, inv2, cnt2 = np.unique(sk, axis=0, return_inverse=True, return_counts=True)
    exact_mask = cnt2[inv2] > 1
    n_exact_triple_groups = int((cnt2 > 1).sum())
    n_exact_faces = int(cnt2[cnt2 > 1].sum())
    n_coincident_distinct = len([f for f in dup_faces if not exact_mask[f]])
    dup_at = C[dup_faces[0]].tolist() if dup_faces else None
    # crossings
    N = face_normals(V, F)
    d0 = np.einsum('ij,ij->i', N, tri[:, 0, :])
    hits = []
    # Broad phase by SIZE CLASS (log2 of the triangle's circumradius), ported from bool1.self_intersection_report: one radius
    # for every triangle (2 x the 99th percentile of radii) makes every small centroid find thousands of large-radius
    # neighbours on a mixed mesh. Measured on a 50,400-triangle mixed mesh: 1219 MB / 4.3 s before, 197 MB / 0.5 s after,
    # same verdict. One tree per class, one query per class pair at the two classes' own maximum radii.
    cls = np.floor(np.log2(np.maximum(rad, 1e-300) / max(rad.min(), 1e-300))).astype(np.int64)
    uc = np.unique(cls)
    members = {c: np.nonzero(cls == c)[0] for c in uc}
    trees = {c: cKDTree(C[members[c]]) for c in uc}
    rmax = {c: float(rad[members[c]].max()) for c in uc}
    plane_only_total = 0
    for ca in uc:
        ma = members[ca]
        for cb in uc:
            if cb < ca:
                continue
            r_ab = rmax[ca] + rmax[cb] + tol
            for i0 in range(0, len(ma), chunk):
                idx = ma[i0:i0 + chunk]
                cand = trees[cb].query_ball_point(C[idx], r_ab)
                lens = np.fromiter((len(l) for l in cand), np.int64, len(cand))
                if lens.sum() == 0:
                    continue
                pi = np.repeat(idx, lens)
                pj = members[cb][np.fromiter((x for l in cand for x in l), np.int64, int(lens.sum()))]
                k = (pj > pi) if ca == cb else np.ones(len(pi), bool)
                pi, pj = pi[k], pj[k]
                if not len(pi):
                    continue
            close = np.linalg.norm(C[pi] - C[pj], axis=1) < (rad[pi] + rad[pj] + tol)
            pi, pj = pi[close], pj[close]
            if not len(pi):
                continue
            shared = np.zeros(len(pi), bool)
            for k in range(3):
                for m in range(3):
                    shared |= (F[pi, k] == F[pj, m])
            pi, pj = pi[~shared], pj[~shared]
            if not len(pi):
                continue
            dj = np.einsum('ij,ij->i', N[pi], tri[pj, 0, :] - tri[pi, 0, :])       # j's vertices against i's plane
            di = np.einsum('ij,ij->i', N[pj], tri[pi, 0, :] - tri[pj, 0, :])
            dj = np.stack([dj, np.einsum('ij,ij->i', N[pi], tri[pj, 1, :] - tri[pi, 0, :]),
                           np.einsum('ij,ij->i', N[pi], tri[pj, 2, :] - tri[pi, 0, :])], 1)
            di = np.stack([di, np.einsum('ij,ij->i', N[pj], tri[pi, 1, :] - tri[pj, 0, :]),
                           np.einsum('ij,ij->i', N[pj], tri[pi, 2, :] - tri[pj, 0, :])], 1)
            straddle_j = (dj.max(1) > tol) & (dj.min(1) < -tol)
            straddle_i = (di.max(1) > tol) & (di.min(1) < -tol)
            hit = np.nonzero(straddle_i & straddle_j)[0]
            n_plane_only = len(hit)
            if exact and len(hit):
                hit = hit[_intervals_overlap(tri[pi[hit]], tri[pj[hit]], N[pi[hit]], N[pj[hit]], dj[hit], di[hit], tol)]
            plane_only_total += n_plane_only
            if len(hit):
                hits.append(np.stack([pi[hit], pj[hit]], 1))
            if sum(len(h) for h in hits) > max_hits:
                break
    H = np.concatenate(hits, 0) if hits else np.zeros((0, 2), np.int64)
    n_straddle = int(len(H))
    if exact and len(H):
        keep = _pierces(tri[H[:, 0]], tri[H[:, 1]], N[H[:, 0]], N[H[:, 1]], eps=1e-9)
        H = H[keep]
    out = dict(verdict='FAIL' if (len(H) or n_dup_faces) else 'PASS', arm=('exact+pierce' if exact else 'plane-only'),
               code=code_commit(), tol=tol, tol_factor=tol_factor,
               median_edge=M.edge_median, n_crossing_pairs=int(len(H)), n_duplicate_faces=n_dup_faces,
               n_exact_duplicate_triples=n_exact_triple_groups, n_exact_duplicate_faces=n_exact_faces,
               n_coincident_distinct_vertex_faces=n_coincident_distinct,
               crossing_at=(C[H[0, 0]].tolist() if len(H) else None), duplicate_at=dup_at,
               exact=bool(exact), n_plane_straddle_pairs=int(plane_only_total),
               n_straddle_pairs_before_pierce=n_straddle,
               note='coplanar partial overlap that is not an exact duplicate is not detected (needs a 2D polygon clip)')
    return out


def refusal_reason(M):
    nb, nn = M.n_boundary_edges, M.n_nonmanifold_edges
    nopen = int((~M.comp_closed).sum())
    return ('mesh is not a closed manifold: %d boundary edges, %d non-manifold edges, %d of %d components not closed. Signed dihedral has no '
            'outward side on such faces, so crease, fold-back and pinch/bulge numbers are not produced. Close or fuse the mesh first.' % (nb, nn, nopen, M.n_comp))


def creases(M, thr=CREASE_DEG, min_edges=CHAIN_MIN_EDGES, junction_mask=None, fold_deg=FOLD_DEG, thin_ratio=THIN_RATIO):
    """Three classes, kept apart because they need different fixes:
      folds   : edges with |dihedral| > fold_deg. Two adjacent faces lie over each other: the mesh folds through itself.
      creases : concave edges between thr and fold_deg, chained, short chains dropped. Hosted on a normal component.
      thin    : chains hosted on a closed component thinner than the mesh edge (estimated radius 2 V / A under thin_ratio x
                the chain's edge length). Their angles are mesh resolution, not form, so they are counted, not ranked.
    junction_mask(mid)->bool optionally restricts edges by midpoint, as the original metric does."""
    if REFUSE_OPEN and not M.all_closed:
        return dict(refused=True, reason=refusal_reason(M), threshold_deg=thr, fold_deg=fold_deg)
    ang, mid, a, b, sok = edge_dihedrals(M)
    ed = M.edges
    f1 = ed['face_of'][ed['r1']]
    conc = -ang
    sel_all = (conc > thr) & sok
    if junction_mask is not None:
        sel_all &= junction_mask(mid)
    fold_sel = (np.abs(ang) > fold_deg) & sok
    if junction_mask is not None:
        fold_sel &= junction_mask(mid)
    sel = sel_all & ~fold_sel
    comp_area = np.bincount(M.face_comp, weights=M.face_area, minlength=M.n_comp)
    comp_r = np.where(M.comp_closed, 2 * M.comp_volume / np.maximum(comp_area, 1e-30), np.nan)
    out = dict(threshold_deg=thr, fold_deg=fold_deg, n_edges=len(ang), n_concave_edges=int(sel.sum()),
               n_convex_edges_above=int(((ang > thr) & sok & ~fold_sel).sum()),
               n_open_sheet_edges_above_unsigned=int(((np.abs(ang) > thr) & ~sok).sum()),
               sharpest_concave=float(max(0.0, conc[sok & ~fold_sel].max())) if (sok & ~fold_sel).any() else 0.0,
               chains=[], thin_chains=[], dropped_chains=0, folds=[])

    def chain(selmask, keep_short=False):
        if not selmask.any():
            return []
        ia, ib = a[selmask], b[selmask]
        nv = len(M.V)
        g = sparse.coo_matrix((np.ones(len(ia)), (ia, ib)), shape=(nv, nv))
        nc, lab = connected_components(g, directed=False)
        el = np.linalg.norm(M.V[ia] - M.V[ib], axis=1)
        cl = lab[ia]
        cnt = np.bincount(cl, minlength=nc)
        res = []
        m_all, ang_all, f_all = mid[selmask], conc[selmask], f1[selmask]
        sgn_all = ang[selmask]
        for c in np.nonzero(cnt)[0]:
            e = np.nonzero(cl == c)[0]
            if cnt[c] < min_edges and not keep_short:
                out['dropped_chains'] += 1
                continue
            m = m_all[e]
            angs = np.abs(sgn_all[e]) if keep_short else ang_all[e]
            j = int(np.argmax(angs))
            host = int(np.bincount(M.face_comp[f_all[e]]).argmax())
            res.append(dict(edges=int(cnt[c]), length=float(el[e].sum()), max_deg=float(angs.max()), mean_deg=float(angs.mean()),
                            at=m[j].tolist(), centroid=m.mean(0).tolist(), bbox_min=m.min(0).tolist(), bbox_max=m.max(0).tolist(),
                            mean_edge=float(el[e].mean()), host_component=host, host_radius=float(comp_r[host]),
                            host_closed=bool(M.comp_closed[host])))
        res.sort(key=lambda c: -c['max_deg'])
        return res

    allc = chain(sel)
    for c in allc:
        thin = c['host_closed'] and c['host_radius'] < thin_ratio * c['mean_edge']
        (out['thin_chains'] if thin else out['chains']).append(c)
    out['n_chains_before_thin_split'] = len(allc)
    out['folds'] = chain(fold_sel, keep_short=True)
    out['n_fold_edges'] = int(fold_sel.sum())
    # A fold-back is not a bad angle, it is a broken object: the surface is inside out across those edges, so its volume, its
    # normals and anything built on it are wrong. Creases are SCORED; fold-backs are PASS or FAIL and are never ranked beside a
    # crease angle. Kept as a separate verdict field so no reader can compare the two numbers.
    # A crease PEAK ANGLE is a faceting measurement, not a shape measurement: on a smooth joint it falls with the cell size
    # (15.4 deg at 8 mm, 7.6 at 5, 5.9 at 3.5, 4.2 at 2.5, 3.3 at 1.8, extrapolating to zero, with 0.0% of edges over 20 deg at
    # every one of those sizes). A real crease is a C1 discontinuity and holds its angle under refinement. So the score is the
    # POPULATION: how many edges sit over the threshold and what fraction of the region they are. The peak is reported separately
    # and means something only when it survives a second cell size.
    out['frac_above'] = float(out['n_concave_edges']) / max(out['n_edges'], 1)
    out['peak_is_faceting'] = True
    out['peak_note'] = ('peak angle falls with cell size on a smooth joint: score on the count and the fraction above the threshold, and quote the peak only when it survives a second cell size')
    out['verdict'] = 'FAIL' if out['folds'] else 'PASS'
    out['verdict_note'] = ('the surface is inside out across the fold-back edges: volume, normals and any downstream boolean are '
                           'wrong until they are gone. Fix the fold-back first, then read the creases.') if out['folds'] else ''
    return out


# ---------------------------------------------------------------------------------------------------- the sheets
def _font(size):
    from PIL import ImageFont
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/dejavu/DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


VIEW_ORDER = [('front', 'FRONT'), ('left', 'LEFT'), ('back', 'BACK'),
              ('right', 'RIGHT'), ('top', 'TOP'), ('three_quarter', 'THREE-QUARTER')]


def contact_sheet(M, up, front, cell=640, ss=2, title='', notes=None, footer=None, shading='flat', split_deg=None, unit_label='units', Nc=None):
    """Six orthographic clay views at one scale and one light on one flat background. Returns (PIL image, masks, scale).

    Every view is centred on ITS OWN projected bounds and all six share ONE scale, taken from the largest projected
    extent: the object fills its panel, and because the scale is shared a size difference between front and side is
    real rather than a crop artefact.
    """
    from PIL import Image, ImageDraw
    ss_ = ss if len(M.F) < 1_500_000 else 1
    Rv, pb = {}, {}
    for v, _ in VIEW_ORDER:
        R = camera(up, front, v)
        P = (M.V - M.centre) @ R.T
        Rv[v] = R
        pb[v] = (P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max())
    ext = max(max(p[1] - p[0], p[3] - p[2]) for p in pb.values())
    scale = 0.94 * cell / max(ext, 1e-12)
    masks, imgs, ctr, graz, tone, fitm = {}, {}, {}, {}, {}, {}
    # corner normals are built ONCE per mesh and passed in when a caller draws the same mesh twice (analyse draws the
    # sheet before and after the verdict); rebuilding them per draw cost 13 s on a 287k-face mesh each time
    Nc = Nc if Nc is not None else sheet_normals(M, shading, split_deg)
    for v, _ in VIEW_ORDER:
        x0, x1, y0, y1 = pb[v]
        ctr[v] = M.centre + 0.5 * (x0 + x1) * Rv[v][0] + 0.5 * (y0 + y1) * Rv[v][1]
        rr = rasterise(M.V, M.F, Rv[v], ctr[v], scale, cell, ss_, shading=shading, Nc=Nc)
        masks[v] = rr
        imgs[v] = shade(rr)
        # GRAZING FRACTION: the share of VISIBLE area whose surface is within 15 deg of edge-on to this view. A picture
        # with a large grazing share cannot be evidence about that surface, and the reader cannot tell that from the image.
        _c = np.abs(rr['nrm'][..., 2])      # nrm is CAMERA-space and already turned toward the viewer, so the view axis is z
        graz[v] = float((_c[rr['mask']] < np.sin(np.radians(15.0))).mean()) if rr['mask'].any() else 0.0
        # TONAL RANGE: peak-to-peak grey levels across the VISIBLE subject. A view whose subject spans 26 of 255 levels
        # cannot be evidence for fine form, and 8-bit steps in a shallow gradient read as stripes the model does not have.
        _m = rr['mask']
        if _m.shape[0] != imgs[v].shape[0]:      # the mask is at size*ss, the shaded image is downsampled back to size
            _m = _m.reshape(imgs[v].shape[0], ss_, imgs[v].shape[1], ss_).all(axis=(1, 3))
        _sh = imgs[v][_m]
        tone[v] = float(255.0 * (np.ptp(_sh) if _sh.size else 0.0))
        # FIT MARGIN: the smallest gap between the subject and the panel edge, in final-size pixels. At a 0.94 fit it is
        # about 19 px, and the next object may be taller, so a near-crop has to be visible on the sheet before anyone
        # notices a straight edge where a curve should be.
        _ys, _xs = np.nonzero(rr['mask'])
        fitm[v] = int(min(_ys.min(), rr['mask'].shape[0] - 1 - _ys.max(), _xs.min(), rr['mask'].shape[1] - 1 - _xs.max()) / ss_) if len(_ys) else 0
    # the footer is wrapped to the sheet's width: a single unwrapped line ran off the right edge and lost the cell range
    import textwrap
    _fw = max(40, int((3 * cell - 20) / 7.2))
    _flines = textwrap.wrap(footer, _fw) if footer else []
    # A CAPTION BAND UNDER EACH PANEL ROW. Text drawn inside the cell sat on the subject (a tall object reaches within 3%
    # of the panel edge at the 0.94 fit), and a light strip over a dark object reads as a cropped edge - the fault is the
    # occlusion, not the object. Reserving a band means no caption can ever cover what it captions.
    RB = 34
    sheet = Image.new('L', (3 * cell, 2 * (cell + RB) + 44 + 17 * max(len(_flines), 1) + 6), int(BG * 255))
    d = ImageDraw.Draw(sheet)
    ft = _font(15)
    fn = _font(13)
    for i, (v, lab) in enumerate(VIEW_ORDER):
        x, y = (i % 3) * cell, (i // 3) * (cell + RB) + 40
        # DITHER before quantising: a shallow gradient (a back panel at 26 levels) bands into visible stripes at 8 bits,
        # and the stripes are the picture's, not the model's. Half a grey level of deterministic noise removes them.
        if os.environ.get('DITHER', '1') == '0':
            im = (imgs[v] * 255).astype(np.uint8)
        else:
            _rng = np.random.default_rng(12345)
            im = np.clip(imgs[v] * 255.0 + (_rng.random(imgs[v].shape) - 0.5), 0, 255).astype(np.uint8)
        cellim = Image.fromarray(im)
        cd = ImageDraw.Draw(cellim)
        if v in ('front', 'left', 'back', 'right'):
            for q in (0, 0.25, 0.5, 0.75, 1.0):
                z = M.bmin @ up + q * np.ptp(M.V @ up)
                yy = cell / 2 - scale * (z - ctr[v] @ up)
                cd.line([(0, yy), (cell, yy)], fill=int(0.84 * 255), width=1)
        if notes and v in notes:
            cd.text((8, cell - 20), notes[v], fill=40, font=fn)
        sheet.paste(cellim, (x, y))
        d.rectangle([x, y, x + cell - 1, y + cell - 1], outline=int(0.72 * 255))
        d.text((x + 8, y + cell + 2), lab, fill=40, font=ft)
        d.text((x + 8, y + cell + 18), 'grazing %.0f%% (within 15 deg of edge-on)   tonal range %.0f of 255 levels   fit margin %d px'
               % (100 * graz[v], tone[v], fitm[v]), fill=60, font=_font(11))
    bar = 0.1 * ext
    d.text((8, 4), title or 'clay, orthographic, one scale, one light', fill=30, font=ft)
    d.text((8, 24), shading_header(M, shading, split_deg), fill=60, font=_font(12))
    cap = 'scale bar 10%% of largest extent = %.4g %s' % (bar, unit_label)
    d.text((3 * cell - 12 - d.textlength(cap, font=_font(12)), 6), cap, fill=60, font=_font(12))
    x1 = 3 * cell - 12
    sheet_sb_y = 2 * (cell + RB) + 26
    d.line([(x1 - scale * bar, sheet_sb_y), (x1, sheet_sb_y)], fill=30, width=3)
    for i, line in enumerate(_flines):
        d.text((8, 2 * (cell + RB) + 44 + 17 * i), line, fill=30, font=_font(14))
    masks['grazing'] = graz
    masks['tonal_range'] = tone
    masks['fit_margin'] = fitm
    masks['scale_bar_units'] = float(bar)
    masks['row_band'] = int(RB)                 # so a caller can find the scale bar in the saved file
    masks['bar_y'] = int(2 * (cell + RB) + 26)      # the bar as DRAWN, so a caller can measure it back out of the saved file
    masks['shading'] = dict(mode=shading, split_deg=(None if shading == 'flat' else (180.0 if shading == 'smooth' else shading_split_deg(split_deg))))
    return sheet, masks, scale


def proportions(M, up, front):
    """Exact projected extents per named view, for printing on the sheet next to the view they describe."""
    out = {}
    for v in ('front', 'left', 'top'):
        R = camera(up, front, v)
        P = M.V @ R.T
        out[v] = (float(np.ptp(P[:, 0])), float(np.ptp(P[:, 1])))
    return out


def sections_sheet(M, rows, a, lo, hi, prog, path, title='', ncol=6):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    e1, e2 = plane_basis(a)
    allpts = np.concatenate([r['seg'].reshape(-1, 3) for r in rows if len(r['seg'])])
    cx = 0.5 * (allpts @ e1).min() + 0.5 * (allpts @ e1).max()
    cy = 0.5 * (allpts @ e2).min() + 0.5 * (allpts @ e2).max()
    half = 0.52 * max(np.ptp(allpts @ e1), np.ptp(allpts @ e2))
    n = len(rows)
    nrow = int(np.ceil(n / ncol))
    fig = plt.figure(figsize=(2.6 * ncol, 2.9 * nrow + 3.2), dpi=100)
    gs = fig.add_gridspec(nrow + 1, ncol, height_ratios=[2.9] * nrow + [3.0], hspace=0.28, wspace=0.05)
    for i, r in enumerate(rows):
        ax = fig.add_subplot(gs[i // ncol, i % ncol])
        if len(r['seg']):
            s2 = np.stack([r['seg'][:, :, :] @ e1 - cx, r['seg'][:, :, :] @ e2 - cy], -1)
            ax.add_collection(LineCollection(s2, colors='k', linewidths=0.6))
        ax.set_xlim(-half, half)
        ax.set_ylim(-half, half)
        ax.set_aspect('equal')
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_color('0.7')
        extra = '' if not r['open_length'] else ' (open)'
        # EVERY LOOP LABELLED WITH ITS OWN AREA, largest first: a section with three loops and one total area cannot say
        # which loop is the outline, which is the cavity, and which is a feature the reader is trying to identify.
        if len(r['seg']):
            # THE DRAWING CARRIES MARKERS ONLY. An area printed inside a panel is a few pixels tall - text in the drawing
            # area either covers the subject or is too small to serve - so the numbers go in the caption line under the
            # panel at caption size, and only L1..Ln stay on the drawing to say which loop is which.
            Ls = loops_with_area(np.stack([r['seg'][:, :, :] @ e1 - cx, r['seg'][:, :, :] @ e2 - cy], -1).reshape(-1, 2, 2))
            for j, (A, c, _n) in enumerate(Ls):
                ax.text(c[0], c[1], 'L%d' % (j + 1), fontsize=6, ha='center', va='center', color='0.35')
            _txt = '  '.join('L%d %.0f' % (j + 1, 1e6 * A) for j, (A, c, _n) in enumerate(Ls))
            import textwrap as _tw
            ax.set_xlabel('\n'.join(_tw.wrap(_txt, 42)) + '  mm2', fontsize=6)
        ax.set_title('%.0f%%  A=%.4g  loops %d%s' % (100 * r['frac'], r['area'], r['loops'], extra), fontsize=8)
    ax = fig.add_subplot(gs[nrow, :])
    fr = np.array(prog['fractions']) * 100
    ax.plot(fr, prog['areas'], 'ko-', ms=3)
    for p in prog['pinches']:
        ax.axvline(100 * p['at_fraction'], color='0.5', ls='--')
        ax.text(100 * p['at_fraction'], ax.get_ylim()[1] * 0.9, 'pinch %.2f' % p['ratio_to_lower_peak'], fontsize=7, rotation=90, va='top')
    # THE SPIKE IS THE EVENT: a reader should not have to guess that the step in the curve is where a feature starts
    _ar = np.array(prog['areas'], float)
    if len(_ar) > 2:
        _k = int(np.argmax(_ar))
        ax.annotate('largest section at %.0f%%: %.4g' % (fr[_k], _ar[_k]), xy=(fr[_k], _ar[_k]),
                    xytext=(fr[_k] + 6, _ar[_k] * 0.92), fontsize=7,
                    arrowprops=dict(arrowstyle='->', lw=0.7, color='0.4'))
    ax.set_xlabel('position along axis (0 to 100% of extent)')
    ax.set_ylabel('section ' + prog.get('metric', 'area'))
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3)
    ax.set_title('area progression  (axis %s)  all panels at one scale, panel width %.4g units' % (np.round(a, 3).tolist(), 2 * half), fontsize=9)
    fig.suptitle(title or 'cross sections', fontsize=11, y=0.995)
    fig.savefig(path, dpi=100, facecolor='white')
    plt.close(fig)


def crease_closeups(M, up, front, chains, path, k=6, cell=360, ss=2):
    from PIL import Image, ImageDraw
    if not chains:
        return False
    use = chains[:k]
    D = M.diag
    R = camera(up, front, 'three_quarter')
    sheet = Image.new('L', (3 * cell, 2 * cell if len(use) > 3 else cell), int(BG * 255))
    d = ImageDraw.Draw(sheet)
    for i, c in enumerate(use):
        ctr = np.array(c['at'])
        win = max(0.05 * D, 14 * M.edge_median)
        near = (np.linalg.norm(M.V - ctr, axis=1) < win * 1.8)
        fm = near[M.F].any(1)
        scale = 0.92 * cell / (2 * win)
        rr = rasterise(M.V, M.F[fm], R, ctr, scale, cell, ss)
        im = Image.fromarray((shade(rr) * 255).astype(np.uint8))
        x, y = (i % 3) * cell, (i // 3) * cell
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + cell - 1, y + cell - 1], outline=int(0.72 * 255))
        d.ellipse([x + cell / 2 - 4, y + cell / 2 - 4, x + cell / 2 + 4, y + cell / 2 + 4], outline=0)
        d.text((x + 6, y + 4), '#%d  %.0f deg at (%.3g, %.3g, %.3g)  window %.3g' % (i + 1, c['max_deg'], *ctr, 2 * win), fill=30, font=_font(12))
    sheet.save(path)
    return True


def compare(Ma, Mb, up, front, path, cell=480, ss=2):
    """Local-edit check for the eye: BEFORE and AFTER in four views, same frame and scale, plus a grey difference row
    (|clay_after - clay_before|, brighter = more changed). The eye decides whether neighbours were disturbed."""
    from PIL import Image, ImageDraw
    allV = np.concatenate([Ma.V, Mb.V])
    centre = 0.5 * (allV.min(0) + allV.max(0))
    D = float(np.linalg.norm(allV.max(0) - allV.min(0)))
    scale = 0.96 * cell / D
    views = ['front', 'right', 'top', 'three_quarter']
    sheet = Image.new('L', (4 * cell, 3 * cell + 30), int(BG * 255))
    d = ImageDraw.Draw(sheet)
    for j, v in enumerate(views):
        R = camera(up, front, v)
        ia = shade(rasterise(Ma.V, Ma.F, R, centre, scale, cell, ss))
        ib = shade(rasterise(Mb.V, Mb.F, R, centre, scale, cell, ss))
        diff = np.clip(np.abs(ia - ib) * 4.0, 0, 1)
        for i, im in enumerate((ia, ib, 1 - diff * 0.9)):
            sheet.paste(Image.fromarray((im * 255).astype(np.uint8)), (j * cell, 30 + i * cell))
        d.text((j * cell + 8, 8), v.upper(), fill=30, font=_font(14))
    for i, lab in enumerate(('BEFORE', 'AFTER', 'DIFFERENCE')):
        d.text((8, 30 + i * cell + 6), lab, fill=30, font=_font(14))
    sheet.save(path)
    # an aid, not the criterion: displacement of each side's surface from the other
    Pa, _ = sample_surface(Ma, 30000, 2)
    Pb, _ = sample_surface(Mb, 30000, 3)
    da = cKDTree(Pb).query(Pa)[0]
    db = cKDTree(Pa).query(Pb)[0]
    return dict(before_to_after_max=float(da.max()), after_to_before_max=float(db.max()),
                frac_surface_moved_over_0p5pct_diag=float((np.r_[da, db] > 0.005 * D).mean()))


# ----------------------------------------------------------------------------------------------------------- run
def units_line(h, median_edge):
    """THE HOUSE FORM for any number that counts in cells: three lengths on one line, then the distance in all of them. h is the
    mesher's target spacing and IS the kernel's cell (core41.py prints h in the cell slot); the median edge is the built mesh's
    own edge length, which is what a mesher's ability to resolve a gap actually depends on. They are different numbers and the
    difference has been a whole night's worth of confusion, so they travel together."""
    if h is None:
        return 'cell = h not given, median edge = %.2f mm' % (1000 * median_edge)
    return 'h = %.2f mm, cell = %.2f mm, median edge = %.2f mm' % (1000 * h, 1000 * h, 1000 * median_edge)


def counts_in_units(sep, h, median_edge):
    """A distance in both conventions, in the order the verdict uses them: cells first (the unit the experiment varies),
    median edges second as the diagnostic that explains why the two counts differ. 'x mm = a cells (b median edges)'."""
    me = sep / max(median_edge, 1e-30)
    if h is None:
        return '%.3f mm = %.2f median edges (h not given, so no cell count)' % (1000 * sep, me)
    return '%.3f mm = %.2f cells (%.2f median edges)' % (1000 * sep, sep / max(h, 1e-30), me)


def cells_count(sep, h, median_edge):
    """THE VERDICT IS DECIDED IN CELLS. The cell is what an experiment varies when it refines; the median edge moves with it, so
    a threshold stated in median edges drifts as the triangulation changes (0.8 of a cell on another mesh turns a passing 1.68
    median edges into 1.34 cells, which is a fail). Falls back to median edges only when h is unknown, and says so."""
    if h is None:
        return sep / max(median_edge, 1e-30), 'median edges (h not given)'
    return sep / max(h, 1e-30), 'cells'


def analyse(V, F, up=(0, 0, 1), front=(0, -1, 0), axis='auto', n_sections=24, crease_deg=CREASE_DEG, cell=640,
            junction_mask=None, out_prefix=None, title='', footer=None, h=None, shading='flat', split_deg=None, unit_label='units'):
    """Full validation of one mesh. Writes <out_prefix>_sheet.png, _sections.png, _creases.png and returns the numbers."""
    M = Mesh(V, F)
    NC = sheet_normals(M, shading, split_deg)      # once, for both draws of the sheet
    rep = dict(mesh=dict(vertices=len(M.V), faces=len(M.F), components=int(M.n_comp), closed=M.all_closed,
                         boundary_edges=M.n_boundary_edges, nonmanifold_edges=M.n_nonmanifold_edges,
                         volume=M.volume, area=M.area, bbox_min=M.bmin.tolist(), bbox_max=M.bmax.tolist(),
                         diag=M.diag, median_edge=M.edge_median))
    pr = proportions(M, up, front)
    notes = {'front': 'W %.4g x H %.4g   W/H %.3f' % (pr['front'][0], pr['front'][1], pr['front'][0] / max(pr['front'][1], 1e-12)),
             'left': 'D %.4g x H %.4g   D/H %.3f' % (pr['left'][0], pr['left'][1], pr['left'][0] / max(pr['left'][1], 1e-12)),
             'top': 'W %.4g x D %.4g   W/D %.3f' % (pr['top'][0], pr['top'][1], pr['top'][0] / max(pr['top'][1], 1e-12))}
    sheet, masks, scale = contact_sheet(M, up, front, cell=cell, title=title, notes=notes, footer=footer,
                                         shading=shading, split_deg=split_deg, unit_label=unit_label, Nc=NC)
    if out_prefix:
        sheet.save(out_prefix + '_sheet.png')
    rep['silhouette'] = silhouette_numbers(M, up, front, masks, scale)
    rep['sheet'] = dict(scale_px_per_unit=float(scale), cell=int(cell), fit_margin=masks.get('fit_margin', {}),
                        bar_declared_units=masks.get('scale_bar_units'))
    rep['shading'] = masks.get('shading', dict(mode=shading))
    if axis == 'auto':
        a, sd = principal_axis(M)
        rep['axis'] = dict(mode='principal (PCA of surface samples)', vector=a.tolist(), spread=sd.tolist())
    elif axis == 'up':
        a = unit(up)
        rep['axis'] = dict(mode='up', vector=a.tolist())
    else:
        a = unit(axis)
        rep['axis'] = dict(mode='given', vector=a.tolist())
    # the dense band is where the object changes: 38-54% at 1.5% steps, which is the seat on a chair and costs 10 sections
    rows, lo, hi = section_series(M, a, n_sections, extra=[f for f in np.arange(0.38, 0.545, 0.015)])
    metric = 'area'
    if (REFUSE_OPEN and not M.all_closed) or M.face_closed.mean() < CLOSED_FRACTION_MIN:
        # fewer than 90% of faces sit in closed components: an area is not trustworthy, so the progression runs on outline length and says so
        metric = 'outline length'
        rows = [dict(r, area=r['length']) for r in rows]
    prog = area_progression(rows)
    prog['metric'] = metric
    if metric != 'area':
        prog['pinches_bulges_refused'] = refusal_reason(M)
        prog['pinches'], prog['bulges'] = [], []
    prog['closed_components'] = int(M.comp_closed.sum())
    prog['overlap_note'] = ('%d closed components: area is the sum over components, so overlapping components count twice and a '
                            'component with inconsistent winding can subtract' % int(M.comp_closed.sum())) if M.comp_closed.sum() > 1 else ''
    prog['axis_extent'] = float(hi - lo)
    prog['open_components_present'] = (not M.all_closed)
    rep['sections'] = prog
    if out_prefix:
        sections_sheet(M, rows, a, lo, hi, prog, out_prefix + '_sections.png', title=title)
    rep['left_right'] = left_right_deviation(M, up, front)
    cr = creases(M, crease_deg, junction_mask=junction_mask)
    rep['creases'] = cr
    if out_prefix and not cr.get('refused'):
        rep['creases']['closeup_sheet'] = bool(crease_closeups(M, up, front, cr['folds'][:2] + cr['chains'], out_prefix + '_creases.png'))
    fl = []
    if cr.get('refused'):
        fl.append('REFUSED crease, fold-back and pinch/bulge numbers: ' + cr['reason'])
    else:
        if cr['folds']:
            fl.append('%d FOLD-BACK chains (adjacent faces folded over each other, |dihedral| > %.0f deg), worst %.0f deg at %s: mesh fault, not a crease' % (
                len(cr['folds']), cr['fold_deg'], cr['folds'][0]['max_deg'], np.round(cr['folds'][0]['at'], 3).tolist()))
        if cr['thin_chains']:
            fl.append('%d chains sit on geometry thinner than the mesh edge (thin geometry, not ranked as creases)' % len(cr['thin_chains']))
        if cr['chains']:
            fl.append('%d concave edges of %d (%.2f%%) above %.0f deg, %s, in %d chains (the peak, %.1f deg, is a faceting number kept for reference only)' % (
                cr['n_concave_edges'], cr['n_edges'], 100 * cr['frac_above'], crease_deg, units_line(h, M.edge_median), len(cr['chains']), cr['chains'][0]['max_deg']))
        for p in prog['pinches']:
            fl.append('section pinch at %.0f%% of axis, area %.2f of the lower neighbouring peak' % (100 * p['at_fraction'], p['ratio_to_lower_peak']))
        for b in prog['bulges']:
            fl.append('section bulge at %.0f%% of axis, area %.2f of the higher neighbouring trough' % (100 * b['at_fraction'], b['ratio_to_higher_trough']))
    if rep['left_right']['max_frac_diag'] > LR_FLAG:
        fl.append('left-right deviation max %.1f%% of diagonal at %s' % (100 * rep['left_right']['max_frac_diag'],
                                                                     np.round(rep['left_right']['max_at'], 3).tolist()))
    rep['sheets'] = sheet_separation(M)
    _sh = rep['sheets']
    _u = units_line(h, _sh['median_edge'])
    _cc, _cunit = (cells_count(_sh['min_separation'], h, _sh['median_edge']) if _sh.get('min_separation') is not None else (None, ''))
    if _cc is not None and _sh['verdict'] == 'PASS' and _cc < 1.5:
        fl.append('RESOLUTION FLOOR: PASS but UNSUPPORTED - %s; closest opposite-facing approach %s at %s. Under 1.5 CELLS the '
                  'count cannot tell clean from not-yet-resolved: this verdict does not survive a cell change.' % (
                      _u, counts_in_units(_sh['min_separation'], h, _sh['median_edge']), np.round(_sh['at'], 3).tolist()))
    elif _sh.get('min_separation') is not None and _sh['verdict'] == 'PASS':
        fl.append('resolution floor PASS with margin - %s; closest opposite-facing approach %s at %s' % (
            _u, counts_in_units(_sh['min_separation'], h, _sh['median_edge']), np.round(_sh['at'], 3).tolist()))
    elif _sh['verdict'] == 'PASS' and not _sh.get('not_meaningful'):
        fl.append('resolution floor PASS with no opposite-facing pair inside %.0f cells - %s; the closest approach is at least '
                  'that, so the zero count is supported here' % (WIDE, _u))
    if rep['sheets']['verdict'] == 'FAIL':
        fl.append('RESOLUTION FLOOR: FAIL - two opposite-facing sheets are %s apart at %s (%s), under the %.3g mm median edge: '
                  'the feature is thinner than the mesh can separate, so the mesher bridges it. No fillet fixes this; the cell, '
                  'the representation or a declared minimum feature size has to change.'
                  % (counts_in_units(rep['sheets']['min_separation'], h, rep['sheets']['median_edge']),
                     np.round(rep['sheets']['at'], 3).tolist(), units_line(h, rep['sheets']['median_edge']),
                     1000 * rep['sheets']['threshold']))
    rep['units'] = dict(h=h, cell=h, median_edge=float(M.edge_median), line=units_line(h, M.edge_median))
    rep['walls'] = wall_between_components(M, h=h)
    if rep['walls'] is not None:
        for w in rep['walls']['pairs']:
            if w['min'] is None:
                fl.append('wall between components %d (%s) and %d (%s): no vertex pair faces each other along the material '
                          'direction, so there is no wall to measure there' % (w['a'], w['role_a'], w['b'], w['role_b']))
                continue
            fl.append('WALL between components %d (%s) and %d (%s): closest %s at %s over %d of %d facing vertex pairs '
                      '(%.0f%% of the component faces the other), median %.2f mm; %d pairs under %.0f cells' % (
                          w['a'], w['role_a'], w['b'], w['role_b'],
                          counts_in_units(w['min'], h, M.edge_median), np.round(w['at'], 3).tolist(),
                          w['n'], w['vertices'], 100.0 * w['facing'], 1000 * w['median'], w['under_threshold'], WIDE))
            if w['min_cells'] is not None and w['min_cells'] < 1.5:
                fl.append('WALL UNDER 1.5 CELLS: %.2f cells - thinner than the mesh can separate, so the two sheets may be '
                          'bridged and no wall verdict survives this cell' % w['min_cells'])
    rep['topology'] = dict(components=int(M.n_comp), nesting_depth=[int(x) for x in M.comp_depth],
                           roles=[str(x) for x in M.comp_role], volume=float(M.volume),
                           note=('volume is a signed sum over roles: %d components, nesting depth %s, a cavity subtracts'
                                 % (M.n_comp, [int(x) for x in M.comp_depth])) if M.n_comp > 1 else 'one component, solid')
    rep['curvature'] = curvature_steps(M)   # EXPERIMENTAL, deliberately NOT on the verdict line: see docs/LOG.md 15:4x
    rep['self_intersections'] = self_intersections(M)
    if rep['self_intersections']['verdict'] == 'FAIL':
        si = rep['self_intersections']
        fl.append('SELF-INTERSECTION: FAIL [%s] - %d crossing triangle pairs and %d faces in the same place as another (tolerance %.3g mm). '
                  'The object is not a surface: a boolean on it is undefined, a volume is wrong. First at %s.'
                  % (arm_label(si), si['n_crossing_pairs'], si['n_duplicate_faces'], 1000 * si['tol'],
                     np.round(si['crossing_at'] or si['duplicate_at'] or [0, 0, 0], 3).tolist()))
        fl.append('  of which: %d EXACT DUPLICATE VERTEX TRIPLES (%d faces sharing the same three indices - structural, found by the '
                  'index hash) and %d COINCIDENT FACES WITH DISTINCT VERTICES (geometric, found by the tolerance test). Two '
                  'different measurements: a cold check and an in-process check that answer different questions look like a '
                  'disagreement when they share a name.' % (
                      si['n_exact_duplicate_triples'], si['n_exact_duplicate_faces'], si['n_coincident_distinct_vertex_faces']))
    rep['verdict'] = dict(fold_backs=cr.get('verdict', 'REFUSED') if not cr.get('refused') else 'REFUSED',
                          creases='scored' if not cr.get('refused') else 'REFUSED',
                          resolution_floor=rep['sheets']['verdict'],
                          self_intersection=rep['self_intersections']['verdict'],
                          self_intersection_arm=arm_label(rep['self_intersections']),
                          note=(cr.get('verdict_note', '') if not cr.get('refused')
                                else 'crease numbers are refused: ' + str(cr.get('reason', 'no reason given'))))
    if rep['verdict']['fold_backs'] == 'FAIL':
        fl.insert(0, 'FOLD-BACK: FAIL - the surface is inside out across %d edges in %d chains. Volume, normals and any downstream '
                     'boolean are wrong until they are gone; the crease numbers below are separate and not comparable to this.'
                  % (cr['n_fold_edges'], len(cr['folds'])))
        fl = [f for i, f in enumerate(fl) if not (i and f.startswith('%d FOLD-BACK chains' % len(cr['folds'])))]
    rep['flags'] = fl
    if out_prefix:
        # the sheet was drawn before the verdict existed; redraw it with the verdict line, the units and the scene's footer
        v = rep['verdict']
        vline = verdict_line(v)
        full = vline + '   [' + units_line(h, M.edge_median) + ']' + (('   ' + footer) if footer else '')
        sh2, _, _ = contact_sheet(M, up, front, cell=cell, title=title, notes=notes, footer=full,
                                  shading=shading, split_deg=split_deg, unit_label=unit_label, Nc=NC)
        sh2.save(out_prefix + '_sheet.png')
    return rep, M


def verdict_line(v):
    """THE verdict line, in one place, with the self-intersection ARM and its commit printed on it.

    A verdict whose arm is not printed is a verdict that cannot be quoted: tonight the exact self-intersection arm existed
    for eight minutes WITHOUT its pierce filter, and the only defence against quoting a number measured inside that window
    is that the line says which arm produced it. A dict with no arm prints ARM UNSTATED rather than nothing - a malformed
    line has to be visible, not silent."""
    return ('VERDICT  fold-backs %s | resolution floor %s | self-intersection %s [%s] | creases %s'
            % (v.get('fold_backs', '?'), v.get('resolution_floor', '?'), v.get('self_intersection', '?'),
               v.get('self_intersection_arm', 'ARM UNSTATED'), v.get('creases', '?')))


ARM_RE = re.compile(r'\[[a-z][a-z0-9+_-]*@[0-9A-Za-z._-]+\]')


def write_verdict_file(path, line):
    """Write a verdict file, or REFUSE to.

    A verdict file OUTLIVES the run that produced it: it is the artefact people quote, paste into a message and compare
    against next week, with nothing behind it. So a line without an arm is not a cosmetic fault - it is a number that can be
    quoted forever with no statement of what measured it. chair_report printed "exact triangle test" in FIXED TEXT beside a
    number it did not measure: THE PROSE ASSERTED THE ARM THE MECHANISM WAS SUPPOSED TO PROVE. A print cannot stop that and
    a reader can skip the bracket; a refusal can, because the file never appears.

    Raises ValueError instead of writing. Callers do not catch it: a render that cannot say what measured it has nothing to
    hand over.
    """
    if not isinstance(line, str) or not line.strip():
        raise ValueError('REFUSED to write a verdict file: empty verdict line')
    if 'ARM UNSTATED' in line:
        raise ValueError('REFUSED to write a verdict file without an arm: %s' % line.strip()[:200])
    if not ARM_RE.search(line):
        raise ValueError('REFUSED to write a verdict file with no [arm@commit] on its line: %s' % line.strip()[:200])
    with open(path, 'w') as f:
        f.write(line.rstrip('\n') + '\n')
    return path


def corner_normals(M, angle_deg=30.0):
    """Per-CORNER normals with smoothing groups split at a declared angle, ORDER-INDEPENDENT by construction.
    For each corner (triangle t, vertex v) the normal is the average of the normals of the faces incident to v whose
    normal is within `angle_deg` of face t's own normal. No clustering and no visiting order, so shuffling the faces
    cannot change the result; hard edges fall out exactly where the angle exceeds the threshold. A greedy per-vertex
    cluster would be order-dependent (the fault that bit the skinning and blend agents), which is why this is
    per-corner. Returns Nc, shape (3*n_faces, 3), aligned to F.ravel()."""
    F = M.F
    fn = face_normals(M.V, F)
    inc = {}
    for t, f in enumerate(F):
        for v in f:
            inc.setdefault(int(v), []).append(t)
    cosang = float(np.cos(np.radians(angle_deg)))
    Nc = np.zeros((3 * len(F), 3))
    for t, f in enumerate(F):
        for i, v in enumerate(f):
            acc = np.zeros(3)
            for u in inc[int(v)]:
                if float(fn[u] @ fn[t]) >= cosang:
                    acc += fn[u]
            n = np.linalg.norm(acc)
            Nc[3 * t + i] = acc / n if n > 1e-30 else fn[t]
    return Nc


# ------------------------------------------------------------------- closure by ray parity
def closure_rays(M, n=200, seed=0, chunk=20000, eps=1e-9):
    """Ray parity: cast n rays from OUTSIDE the bounding box and count crossings per ray. Zero odd counts means closed.

    This is the closure measure that does not use edge keys at all, and that is why it is here. blend1.mesh_report and this
    module's edge_table keyed edges as a*len(V)+b in the FACE array's dtype - int32 - so above 46340 vertices the keys overflow
    and unrelated edges collide; a collision between two boundary edges produces a key with two faces, which READS AS CLOSED.
    An edge-count closure claim on any mesh over that size could therefore be false. Ray parity is independent of that fault:
    it asks the geometry, not the bookkeeping.

    Returns dict(n, odd, odd_rays, verdict, single_instrument=False).
    """
    rng = np.random.default_rng(seed)
    lo, hi = M.bmin, M.bmax
    diag = float(np.linalg.norm(hi - lo)) or 1.0
    centre = 0.5 * (lo + hi)
    tri = M.V[M.F]
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    e1, e2 = b - a, c - a
    # ray origins on a sphere well outside the box, directions aimed back through the interior with a random offset
    d = rng.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    aim = centre + 0.35 * diag * rng.normal(size=(n, 3)) / 3.0
    origin = aim - 2.0 * diag * d
    hits = np.zeros(n, np.int64)
    for i in range(0, len(a), chunk):
        A, E1, E2 = a[i:i + chunk], e1[i:i + chunk], e2[i:i + chunk]
        for r in range(n):
            h = np.cross(d[r], E2)
            det = np.einsum('ij,ij->i', E1, h)
            ok = np.abs(det) > 1e-14
            inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
            s = origin[r] - A
            u = inv * np.einsum('ij,ij->i', s, h)
            q = np.cross(s, E1)
            v = inv * (q @ d[r])
            t = inv * np.einsum('ij,ij->i', E2, q)
            hits[r] += int(np.count_nonzero(ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > eps)))
    odd = np.nonzero(hits % 2 == 1)[0]
    return dict(n=int(n), odd=int(len(odd)), odd_rays=[int(x) for x in odd],
                hits=[int(h) for h in hits],
                verdict='CLOSED' if len(odd) == 0 else 'OPEN',
                single_instrument=False)


def closure(M, n=200, seed=0):
    """TWO INDEPENDENT CLOSURE MEASURES, and they fail differently, so a claim needs both.

    edge parity: every edge shared by exactly two faces. Cheap, and blind to a key collision (which reads as closed) and to a
    crack that happens to keep the counts right.
    ray parity: count crossings per ray from outside. Blind to bookkeeping faults, and noisy on a mesh with degenerate faces.

    A mesh is CLOSED only when both agree. Where only one measure exists the answer is SINGLE INSTRUMENT and says so.
    """
    e = dict(boundary=int(M.n_boundary_edges), nonmanifold=int(M.n_nonmanifold_edges), closed=bool(M.all_closed),
             measure='edge parity (2 faces per edge)')
    r = closure_rays(M, n=n, seed=seed)
    agree = (e['closed'] == (r['verdict'] == 'CLOSED'))
    return dict(edge=e, ray=r, agree=bool(agree), single_instrument=False,
                verdict=('CLOSED' if e['closed'] and r['verdict'] == 'CLOSED' else
                         'OPEN' if not e['closed'] and r['verdict'] == 'OPEN' else
                         'DISAGREE: %s by edge parity, %s by ray parity - do not claim either' % (
                             'closed' if e['closed'] else 'open', r['verdict'].lower())))
