"""The nesting-parity orient(), LANDED 7:44 PM. All four controls pass:

    CONTROL 0 hollow shell A            609.204150 -> 609.204150   depth [0, 1]
    CONTROL 1 solid box                 1000.000000 -> 1000.000000
    CONTROL 2 hollow box 10/6           784.000000 -> 784.000000    depth [0, 1]
    CONTROL 3 cavity in a cavity        5768.000000 -> 5768.000000  depth [0, 1, 2]

and the audit's known-bad scene moved 96 faces -> 144 (closed form 144) with every other scene's raw column unchanged. Two faults had to be
fixed after the first draft, both found by probe-first measurement:
  the containment oracle refused an inward-wound shell (InsideUncontrolled names its own control, not the query), and its control assumes
  a solid's interior; the walk now asks an orientation-free count with the control off plus a far-point check;
  fd[::-1] reverses the face LIST, not the winding; the query shell is flipped with F[fd][:, [0, 2, 1]].
Kept as a record: this file is the version that runs. The earlier draft and its failing control are in git history at 139e39f.
"""
def orient(M):
    """Orient every shell OUTWARD or INWARD by NESTING PARITY (main, 6:41 PM).

    The old rule flipped every shell whose own signed volume was negative. That is a LOCAL decision about a GLOBAL fact: on a body
    with a cavity the inner shell is SUPPOSED to be negative, so the old rule turned the cavity inside out and the wall stopped
    existing. Measured on the hollow shell in tests/data/bool1_hollow_then_cut.npz: volume 609.204150 -> 8326.488004, per-shell
    [+4467.8461, -3858.6419] -> [+4467.8461, +3858.6419]; the arithmetic closes exactly (4467.8461 - 3858.6419 = 609.2042 and
    4467.8461 + 3858.6419 = 8326.488), so this is not a tolerance question.

    A shell contained by an ODD number of other shells is a cavity and must point inward; an even number means outward. The parity is
    counted against SHELLS, not faces or regions. Containment is the module's own ray test; a shell whose test raises is counted in
    LAST['orient_ambiguous'] rather than being guessed.
    """
    V, F = _asmesh(M)
    n = len(V)
    if n == 0 or len(F) == 0: return V, F
    g = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), shape=(n, n))
    nc, lab = connected_components(g, directed=False)
    comp = lab[F[:, 0]]
    p = V[F]
    vol = np.bincount(comp, np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])) / 6, nc)
    shells = [np.nonzero(comp == c)[0] for c in range(nc)]
    depth = np.zeros(nc, np.int64); amb = 0
    span = float(np.linalg.norm(V.max(0) - V.min(0))) or 1.0
    for c in range(nc):
        fs = shells[c]
        ar = np.linalg.norm(np.cross(p[fs, 1] - p[fs, 0], p[fs, 2] - p[fs, 0]), axis=1)
        f0 = int(fs[int(np.argmax(ar))]); tri = p[f0]
        nrm = np.cross(tri[1] - tri[0], tri[2] - tri[0]); ln = float(np.linalg.norm(nrm))
        q = tri.mean(0) + (1e-7 * span) * (nrm / ln if ln > 0 else np.array([0.0, 0.0, 1.0]))
        for d in range(nc):
            if d == c: continue
            fd = shells[d]
            # CONTAINMENT IS A COUNT, NOT A SIGN (main, 7:10 PM). inside()'s own control asks that a point stepped inward from the
            # largest face read INSIDE - true of a solid and false of a cavity shell, whose geometric interior is the void. Measured
            # 7:36 PM: the cavity shell raises InsideUncontrolled at every query point whether its winding is stored or flipped, and
            # the message names the control, not the query. So the walk asks the orientation-free question only: a ray parity count
            # with the control off, plus the one check that is orientation-free and true of any closed surface - a point three
            # diameters away reads outside. Winding is not consulted; it is what this function is deciding.
            far = q + 3.0 * span * np.array([1.0, 0.0, 0.0])
            try:
                # PARITY IS NOT WINDING-FREE IN THIS MODULE, measured 7:38 PM: the cavity shell answers False at (2,0,0) as stored and
                # True at the same point flipped, so the shell is wound outward for the query only. REVERSING THE FACE LIST IS NOT
                # REVERSING THE WINDING - fd[::-1] reorders the same triangles and leaves every
                # normal where it was. Measured 7:40 PM: with fd[::-1] the cavity shell still answered False for a point inside it.
                _sub = (V, F[fd][:, [0, 2, 1]] if vol[d] < 0 else F[fd])
                if bool(inside(_sub, far[None, :], method='parity', control=False)[0]):
                    amb += 1; continue
                if bool(inside(_sub, q[None, :], method='parity', control=False)[0]): depth[c] += 1
            except Exception:
                amb += 1
    LAST['orient_ambiguous'] = amb
    LAST['orient_depth'] = depth.tolist()
    flip = np.zeros(nc, bool)
    for c in range(nc):
        want_negative = (depth[c] % 2 == 1)
        if (vol[c] > 0) == want_negative: flip[c] = True
    F = F.copy(); F[flip[comp]] = F[flip[comp]][:, [0, 2, 1]]
    return V, F
