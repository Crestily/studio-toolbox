"""The nesting-parity orient() attempt, main 6:41 PM. NOT WIRED IN: control 3 (cavity inside a cavity) fails, 5768 -> 4744, depth [0,1,1], so the inner solid reads depth 1 and parity calls the third case a cavity. Controls 0-2 pass (hollow shell 609.204150 -> 609.204150, solid box 1000 -> 1000, hollow box 10/6 784 -> 784). Kept here so the code is not lost; the diagnosis is whether the depth vector or the containment walk is wrong, and the control is the only case with three levels."""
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
            try:
                if bool(inside((V, F[fd]), q[None, :], method='parity')[0]): depth[c] += 1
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


