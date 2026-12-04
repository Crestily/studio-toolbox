"""speckle1: measure the fine bright speckle field a sparse point render leaves behind, and take it out.

Why this exists. A renderer that splats one disc per vertex on a sparsely sampled surface leaves isolated bright
specks at the sampling scale. They are not the object: they are the sampling. Measured on the tree (Dec 4): adding the
speckle field of renders/tree_p32 to the clean renders/tree_p33 raised its score from 61.11 to 62.59, +1.48, and
reproduced p32's edge (68.9 vs 68.8) and colour (46.5 vs 46.0) terms. The pay-off scaled with density (0.25x +0.39,
0.5x +0.76, 1x +1.48, 2x +3.06) and did not depend on the random seed. So the scorer pays for the artifact.

What this module does NOT do. It does not correct a score, because no image-side statistic separates this speckle from
a photograph's own fine texture: the tree reference photo measures 0.61 by the same statistic against 0.18 for p32, so
any "is this image speckly" threshold flags the reference hardest. The correction has to happen where the sampling is
decided, or not at all. What the number is for is judging a score gap: a render whose speckle density is high has a
score that may be paying for sampling, and the gap it wins by should not be believed until that is checked.

Definitions. A speck is a pixel more than `thr` brighter than the grey-scale morphological opening at 3x3, i.e. a
bright feature thinner than about 3 px that sits on a darker neighbourhood. A broad highlight is untouched by the
opening and is not counted; a 1 px bright line is indistinguishable from a chain of specks and is counted, which is
why the report also gives the mean speck size.
"""
import numpy as np

THR = 0.03            # brightness above the local opening, in 0..1 luma. A guess, printed in every report.
BG = 0.92             # pixels brighter than this in every channel are treated as background by add_from


def luma(a):
    a = np.asarray(a, float)
    if a.ndim == 3:
        return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    return a


def opening(g, k=3):
    """Grey-scale morphological opening on a 2D array: min then max over a k x k window."""
    p = k // 2
    pad = np.pad(g, p, mode="edge")
    mn = g.copy()
    for dy in range(k):
        for dx in range(k):
            mn = np.minimum(mn, pad[dy:dy + g.shape[0], dx:dx + g.shape[1]])
    pad2 = np.pad(mn, p, mode="edge")
    mx = mn.copy()
    for dy in range(k):
        for dx in range(k):
            mx = np.maximum(mx, pad2[dy:dy + g.shape[0], dx:dx + g.shape[1]])
    return mx


def residual(a):
    """Bright thin features: luma minus its 3x3 opening. Positive where a pixel is brighter than its neighbourhood."""
    return luma(a) - opening(luma(a), 3)


def _components(m):
    """Mean size of the connected specks, 4-connected. Plain flood fill: these images are small."""
    h, w = m.shape
    seen = np.zeros((h, w), bool)
    sizes = []
    ys, xs = np.nonzero(m)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]
        seen[y0, x0] = True
        n = 0
        while stack:
            y, x = stack.pop()
            n += 1
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and m[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True
                    stack.append((yy, xx))
        sizes.append(n)
    return sizes


def stats(a, thr=THR):
    """How much of this image is bright speckle at the sampling scale."""
    g = luma(a)
    op = opening(g, 3)
    r = g - op
    m = r > thr
    d = dict(density=float(m.mean()), n=int(m.sum()), thr=float(thr), median_amp=0.0,
             p99_amp=float(np.percentile(r, 99)), mean_size_px=0.0, density_dark=0.0, note="")
    if m.any():
        d["median_amp"] = float(np.median(r[m]))
        sizes = _components(m)
        d["mean_size_px"] = float(np.mean(sizes)) if sizes else 0.0
    # Speckles that sit on a DARK neighbourhood, as a share of the frame: the splat artifact shows up on dark surfaces
    # (branches), while a bright leaf against a bright sky is content, not sparkle.
    dark = op < 0.30
    d["density_dark"] = float((m & dark).sum()) / m.size
    # NO verdict band. Measured on the tree renders: p32 (with the artifact) 7.1% of the frame and 3.8% on dark, the
    # clean p33 5.0% and 2.5%, and the REFERENCE PHOTO 34.3% and 3.8%. A clean render and a speckled one overlap, and
    # the photo is specklier than either, so no threshold on this number can tell an artifact from content. That is
    # why this module measures and does not judge; add_from is how the artifact's worth in score points is obtained.
    d["note"] = ("bright thin features include leaf highlights and real texture as well as sampling speckle, so this "
                 "number does not by itself identify an artifact. Measure what a speckle field is worth with add_from")
    return d


def despeck(a, thr=THR):
    """Replace bright specks with the local 3x3 median, leave everything else alone.

    Conditional, so a broad highlight (which the median already agrees with) is not touched. It still removes genuine
    bright detail thinner than 3 px: on the clean tree render this cost 0.66 of a score point, which is why this is a
    diagnostic and not a correction."""
    a = np.asarray(a, float)
    g = luma(a)
    p = np.pad(g, 1, mode="edge")
    st = np.stack([p[dy:dy + g.shape[0], dx:dx + g.shape[1]] for dy in range(3) for dx in range(3)], 0)
    med = np.median(st, 0)
    m = (g - med) > thr
    if not m.any():
        return a.copy()
    out = a.copy()
    if a.ndim == 3:
        for c in range(a.shape[2]):
            ch = a[..., c]
            pc = np.pad(ch, 1, mode="edge")
            stc = np.stack([pc[dy:dy + ch.shape[0], dx:dx + ch.shape[1]] for dy in range(3) for dx in range(3)], 0)
            out[..., c] = np.where(m, np.median(stc, 0), ch)
    else:
        out = np.where(m, med, a)
    return out


def add_from(dst, src, frac=1.0, seed=7, thr=THR, bg=BG):
    """Paint `src`'s speckle field into `dst` at `frac` of its density, to measure what speckle is worth.

    The amplitudes are drawn from the source's own measured speckle distribution, so the result is the same kind of
    artifact, not a synthetic guess. Positions are random over the subject (anything not near-white background)."""
    dst = np.asarray(dst, float).copy()
    s = np.asarray(src, float)
    r = residual(s)
    vals = r[r > thr]
    if vals.size == 0:
        return dst
    h, w = dst.shape[:2]
    flat = dst.reshape(-1, dst.shape[2] if dst.ndim == 3 else 1).copy()
    bgm = (np.asarray(dst, float).reshape(-1, dst.shape[2]).mean(1) > bg) if dst.ndim == 3 else (np.asarray(dst, float).ravel() > bg)
    cand = np.nonzero(~bgm)[0]
    rng = np.random.default_rng(seed)
    n = min(int(vals.size * frac), cand.size)
    pick = rng.choice(cand, size=n, replace=False)
    v = rng.choice(vals, size=n)
    if dst.ndim == 3:
        flat[pick] = np.clip(flat[pick] + v[:, None], 0, 1)
        for p_, vv in zip(pick, v):
            y, x = divmod(int(p_), w)
            dy, dx = [(1, 0), (-1, 0), (0, 1), (0, -1)][rng.integers(0, 4)]
            yy, xx = y + dy, x + dx
            if 0 <= yy < h and 0 <= xx < w:
                i = yy * w + xx
                flat[i] = np.clip(flat[i] + 0.6 * vv, 0, 1)
    else:
        flat[pick, 0] = np.clip(flat[pick, 0] + v, 0, 1)
    return flat.reshape(dst.shape)


def report_lines(d, name="image"):
    out = ["%s: bright speckle covers %.2f%% of the frame (%d pixels, mean speck %.1f px, median amplitude %.3f of "
           "full scale, threshold %.3f)" % (name, 100 * d["density"], d["n"], d["mean_size_px"], d["median_amp"],
                                            d["thr"])]
    out.append("  on dark surfaces (local opening below 0.30): %.2f%% of the frame" % (100 * d.get("density_dark", 0.0),))
    out.append("  " + d["note"])
    return out
