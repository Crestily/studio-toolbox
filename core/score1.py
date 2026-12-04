"""score1: compare a render to a reference image with numbers (numpy + PIL only).

General and parameterless about subject: it never knows what is drawn. Reference images are yardsticks
only; nothing here learns from them or copies them into a scene.

Main entry points
  score(ref, ours, ...)      -> dict with overall 0-100, per-metric scores, per-part scores, gap map array
  split_pair(img, mode)      -> (left, right) halves of a side-by-side image (reference left, ours right)
  heat_panel(res, ref, ours) -> PIL image: reference | ours | gap overlay | legend text
  compare(ref, old, new)     -> did the edit help (overall and per metric deltas)

Metrics (each 0..1, higher is closer; overall = weighted mean * 100)
  sil     silhouette: IoU of foreground masks, boundary chamfer distance (outline match)
  edge    edge detail: total edge density ratio + 8x8 distribution correlation + orientation mix
  color   colour: luminance histogram EMD, chroma/lum spread, quantised palette overlap, mean colour
  fine    fine-structure energy: band-pass energy at 5 scales, ratio and spatial correlation
  layout  where mass sits: foreground density map correlation, centroid and aspect error
Both images are brought to one frame first (align='bbox' crops each to its foreground box, so scale and
offset differences do not hide shape differences; align='none' keeps raw pixels).
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import hashlib as _hl
import inspect as _inspect
import ast as _ast
SCORER_VERSION = "1.6"   # bump on ANY change that can move a score; the hash below catches it even if I forget
# The id hash covers the SCORING code only (see _scorer_hash at the bottom of this file), so editing a panel's
# text layout does not invalidate a score comparison. Adding a function I have not classified switches the hash
# back to the whole file, which is the safe direction: the id changes rather than silently staying put.
SCORER_HASH = "pending"
SCORER_ID = "score1 v%s #%s" % (SCORER_VERSION, SCORER_HASH)
WEIGHTS_NOTE = "weights are my GUESSES, not calibrated to human judgement"
WEIGHTS = dict(sil=0.28, edge=0.20, color=0.17, fine=0.20, layout=0.15)


# ---------------------------------------------------------------- identity
def file_sha1(path, n=10):
    """Content hash of a file, so a score can never be attached to the wrong picture. Render files get overwritten
    under the same name; the hash is the only thing that survives that. Returns None for non-paths."""
    try:
        with open(path, "rb") as fh:
            return _hl.sha1(fh.read()).hexdigest()[:n]
    except Exception:
        return None


# ---------------------------------------------------------------- io
def load(x):
    if isinstance(x, (str, bytes)) or hasattr(x, "__fspath__"):
        x = Image.open(x)
    if isinstance(x, Image.Image):
        if x.mode in ("RGBA", "LA", "P"):
            x = x.convert("RGBA")
            bg = Image.new("RGBA", x.size, (255, 255, 255, 255))
            x = Image.alpha_composite(bg, x)
        return np.asarray(x.convert("RGB"), dtype=np.float32) / 255.0
    a = np.asarray(x, dtype=np.float32)
    return a / 255.0 if a.max() > 1.5 else a


def _trim_uniform(a, tol=0.02):
    """Crop uniform margins (label strips, padding) from an image."""
    h, w = a.shape[:2]
    bg = np.median(np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]]), axis=0)
    d = np.abs(a - bg).max(axis=2) > tol
    ys, xs = np.where(d)
    if len(ys) == 0:
        return a
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]




# ---------------------------------------------------------------- fixed reference masks (registry)
import os as _os, json as _json
_REG_DIR = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "docs", "refmasks")


def ref_signature(a, n=16, trim=False):
    """16x16 grey thumbnail, mean-removed and unit-length: matches the same photo under crop / margin / resize.
    trim=True thumbs the image cropped to its foreground box first, so a margin crop of the same photo gives the
    same signature. find_ref_mask accepts a match on EITHER signature."""
    if trim:
        m = foreground(a)
        if m.any():
            x0, y0, x1, y1 = _bbox(m, pad=0.0)
            a = a[y0:y1, x0:x1]
    g = _resize_f(luma(a), (n, n)).ravel()
    g = g - g.mean()
    return (g / max(float(np.linalg.norm(g)), 1e-9)).tolist()


_SIG_MARGINS = (0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10, 0.12)


def _crop_frac(a, k):
    """Uniform crop of fraction k off every edge (k=0 returns the array unchanged)."""
    if k <= 0:
        return a
    h, w = a.shape[:2]
    dy, dx = int(round(h * k)), int(round(w * k))
    return a[dy:h - dy, dx:w - dx]


def register_ref(name, ref_img, mask, voids=False):
    """Store a fixed subject mask for a reference photo. mask: bool array same shape as ref_img.
    Also stores the photo's thumbnail at a few uniform margin crops, so the same reference is still recognised
    when a caller hands it a margin-cropped version of the pair (which is what --margin does)."""
    _os.makedirs(_REG_DIR, exist_ok=True)
    Image.fromarray((np.asarray(mask) * 255).astype(np.uint8)).save(_os.path.join(_REG_DIR, name + ".png"))
    ip = _os.path.join(_REG_DIR, "index.json")
    idx = _json.load(open(ip)) if _os.path.exists(ip) else {}
    idx[name] = dict(sig=ref_signature(ref_img),
                     sig_margins={("%.2f" % k): ref_signature(_crop_frac(ref_img, k)) for k in _SIG_MARGINS},
                     aspect=ref_img.shape[1] / ref_img.shape[0], mask=name + ".png", voids=bool(voids))
    _json.dump(idx, open(ip, "w"))


def find_ref_mask(ref, min_corr=0.95):
    """-> (mask bool array at ref size, name, mask_hash) or None. Matched by image content (not filename), so a
    reference found inside any side-by-side pair is recognised after the split."""
    ip = _os.path.join(_REG_DIR, "index.json")
    if not _os.path.exists(ip):
        return None
    idx = _json.load(open(ip))
    sig = np.asarray(ref_signature(ref))
    asp = ref.shape[1] / ref.shape[0]
    best = None
    for name, e in idx.items():
        if abs(e["aspect"] / asp - 1) > 0.08:
            continue
        cands = [("%.2f" % k, e["sig"]) for k in (0.0,) if e.get("sig")]
        cands += list((e.get("sig_margins") or {}).items())
        for km, sv in cands:
            c = float(np.dot(sig, np.asarray(sv)))
            if c >= min_corr and (best is None or c > best[0]):
                best = (c, name, e, float(km))
    if best is None:
        return None
    c, name, e = best[0], best[1], best[2]
    k = best[3]
    mp = _os.path.join(_REG_DIR, e["mask"])
    m = np.asarray(Image.open(mp).convert("L"), np.float32) / 255.0
    m = _crop_frac(m, k)   # the caller handed us a margin crop of this photo, so crop the mask the same way
    if m.shape != ref.shape[:2]:
        m = _resize_f(m, (ref.shape[1], ref.shape[0]))
    mh = _hl.sha1(open(mp, "rb").read()).hexdigest()[:8]
    return m > 0.5, name, mh, c, bool(e.get("voids", False))


def find_gutter(a, lo=0.25, hi=0.75, min_w=3, tol=0.03):
    """Find a uniform vertical band (the glue between two glued panels) in the middle of a side-by-side image.
    Returns (x0, x1) of the run nearest the centre, or None. A column counts when it is nearly one colour over
    ~all its rows (std < tol on at least 97% of rows) AND all such columns share the same colour."""
    h, w = a.shape[:2]
    xs = np.arange(int(w * lo), int(w * hi))
    col = a[:, xs]                                    # h x n x 3
    med = np.median(col, axis=0)                      # n x 3
    dev = np.abs(col - med[None]).max(axis=2)         # h x n
    uni = (dev < tol).mean(axis=0) >= 0.97
    runs, st = [], None
    for i, u in enumerate(list(uni) + [False]):
        if u and st is None:
            st = i
        if not u and st is not None:
            if i - st >= min_w:
                runs.append((st, i))
            st = None
    if not runs:
        return None
    mid = len(xs) / 2
    r = min(runs, key=lambda t: abs((t[0] + t[1]) / 2 - mid))
    return int(xs[r[0]]), int(xs[r[1] - 1]) + 1


def composite_reason(a, name="image"):
    """Why an image looks like a glued composite rather than ONE raw render, or None."""
    h, w = a.shape[:2]
    if w / h > 2.3:
        return "%s is very wide (%dx%d, aspect %.2f): looks like several panels glued together" % (name, w, h, w / h)
    g = find_gutter(a)
    if g is not None:
        return "%s has a uniform vertical band at x=%d..%d (a gutter): looks like two panels glued together" % (name, g[0], g[1])
    return None


def edge_touch(m, frac=0.01):
    """Fraction of each crop edge row/column that is foreground (subject cut by the crop?)."""
    h, w = m.shape
    return dict(left=float(m[:, 0].mean()), right=float(m[:, -1].mean()), top=float(m[0].mean()), bottom=float(m[-1].mean()))


def split_pair(img, mode="auto", gutter=0.0, trim=False, margin=0.0, cuts=None, info=None):
    """Split a side-by-side image: first panel = reference (left/top), second = ours. If a uniform vertical band
    (the glue between glued panels) exists it is used as the exact seam, so a gutter never shifts the split.
    cuts: fractions to pick panels of a 3+ panel sheet by hand. `info` (dict) is filled with how the split was made
    and the pixel boxes (x0,y0,x1,y1) of both halves in the ORIGINAL file, so a score can be reproduced exactly."""
    a = load(img)
    h, w = a.shape[:2]
    if mode == "auto":
        mode = "lr" if w >= h * 1.15 else "tb"
    how = ""
    if cuts:
        n = w if mode == "lr" else h
        e = [0.0] + list(cuts) + [1.0]
        pan = [(int(e[i] * n), int(e[i + 1] * n)) for i in range(len(e) - 1)]
        pa, pb = pan[0], pan[1]
        how = "cuts " + ",".join(str(c) for c in cuts)
    elif mode == "lr" and find_gutter(a) is not None:
        g = find_gutter(a)
        pa, pb = (0, g[0]), (g[1], w)
        how = "gutter found at x=%d..%d, split exactly there" % g
    else:
        n = w if mode == "lr" else h
        g = int(n * gutter / 2)
        pa, pb = (0, n // 2 - g), (n // 2 + g, n)
        how = "no gutter detected, split at the middle (gutter option %.3f)" % gutter
    def box(p, m):
        x0, y0, x1, y1 = (p[0], 0, p[1], h) if mode == "lr" else (0, p[0], w, p[1])
        my, mx = int((y1 - y0) * m), int((x1 - x0) * m)
        return (x0 + mx, y0 + my, x1 - mx, y1 - my)
    ba, bb = box(pa, margin), box(pb, margin)
    A, B = a[ba[1]:ba[3], ba[0]:ba[2]], a[bb[1]:bb[3], bb[0]:bb[2]]
    if trim:
        A, B = _trim_uniform(A), _trim_uniform(B)
    if info is not None:
        info.update(mode=mode, how=how, margin=margin, ref_box=list(ba), ours_box=list(bb), file_size=[w, h],
                    trim=bool(trim))
    return A, B


# ---------------------------------------------------------------- small image ops (numpy only)
def _resize(a, size, resample=Image.BILINEAR):
    """size=(w,h). Works on float images in 0..1 (HxW or HxWx3)."""
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    im = im.resize(size, resample)
    return np.asarray(im, dtype=np.float32) / 255.0


def _resize_f(a, size):
    """float map resize, bilinear via PIL mode F."""
    im = Image.fromarray(a.astype(np.float32), mode="F").resize(size, Image.BILINEAR)
    return np.asarray(im, dtype=np.float32)


def _gauss_k(s):
    r = max(1, int(3 * s + 0.5))
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-(x ** 2) / (2 * s * s))
    return k / k.sum()


def blur(a, s):
    if s <= 0:
        return a
    k = _gauss_k(s)
    r = len(k) // 2
    p = np.pad(a, ((r, r), (0, 0)) + ((0, 0),) * (a.ndim - 2), mode="edge")
    out = sum(k[i] * p[i:i + a.shape[0]] for i in range(len(k)))
    p = np.pad(out, ((0, 0), (r, r)) + ((0, 0),) * (a.ndim - 2), mode="edge")
    return sum(k[i] * p[:, i:i + a.shape[1]] for i in range(len(k)))


def luma(a):
    return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114


def sobel(g):
    p = np.pad(g, 1, mode="edge")
    gx = (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])
    gy = (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])
    return gx / 4, gy / 4


def _dilate(m, r):
    out = m.copy()
    for _ in range(r):
        p = np.pad(out, 1)
        out = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return out


def _erode(m, r):
    return ~_dilate(~m, r)


def _otsu(v, bins=64):
    h, e = np.histogram(v, bins=bins, range=(0, max(float(v.max()), 1e-6)))
    h = h.astype(np.float64)
    c = (e[:-1] + e[1:]) / 2
    w0 = np.cumsum(h)
    w1 = w0[-1] - w0
    m0 = np.cumsum(h * c) / np.maximum(w0, 1)
    m1 = (np.sum(h * c) - np.cumsum(h * c)) / np.maximum(w1, 1)
    s = w0 * w1 * (m0 - m1) ** 2
    return float(c[int(np.argmax(s))])


# ---------------------------------------------------------------- foreground / frame
def foreground(a, thr=None, method="palette"):
    """Mask of what differs from the border background. method 'palette' (default, handles photos: sky, grass,
    gradients) or 'simple' (single border colour / per-row colour; thr = colour distance, default Otsu)."""
    if method == "palette":
        m = foreground_palette(a)
        if 0.01 < m.mean() < 0.97:
            return m

    h, w = a.shape[:2]
    b = max(2, min(h, w) // 40)
    border = np.concatenate([a[:b].reshape(-1, 3), a[-b:].reshape(-1, 3),
                             a[:, :b].reshape(-1, 3), a[:, -b:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    # soft background: also allow a vertical gradient (sky/ground) by per-row border median
    rowbg = 0.5 * (np.median(a[:, :b], axis=1) + np.median(a[:, -b:], axis=1))
    d1 = np.linalg.norm(a - bg, axis=2)
    d2 = np.linalg.norm(a - rowbg[:, None, :], axis=2)
    d = np.minimum(d1, d2)
    d = blur(d, 1.0)
    t = thr if thr is not None else max(0.06, min(0.35, 0.6 * _otsu(d)))
    m = d > t
    m = _erode(_dilate(m, 2), 2)           # close pinholes
    m = _dilate(_erode(m, 1), 1)           # drop specks
    return m



def _flood_from_border(cand):
    """Pixels of cand connected (4-neighbour) to the image border."""
    seed = np.zeros_like(cand)
    seed[0], seed[-1], seed[:, 0], seed[:, -1] = cand[0], cand[-1], cand[:, 0], cand[:, -1]
    cur = seed
    for _ in range(max(cand.shape)):
        p = np.pad(cur, 1)
        nxt = (p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]) & cand
        if (nxt == cur).all():
            break
        cur = nxt
    return cur


POCKETS = False   # opt-in: enclosed see-through holes also count as background (fragile on pale facades)


def flood_from_seeds(cand, seed):
    cur = seed & cand
    for _ in range(max(cand.shape)):
        p = np.pad(cur, 1)
        nxt = (p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]) & cand
        if (nxt == cur).all():
            break
        cur = nxt
    return cur


def seeded_mask(a, seeds, tol=14.0, below=None, above=None, patch=4):
    """Subject mask for a photo whose background the border cannot describe. seeds = [(x,y)] fractions on pure
    background (sky, ground). Background = pixels within `tol` Lab distance of any seed colour AND connected to a seed.
    below = fraction of height: everything under that line is background (e.g. ground plane)."""
    h, w = a.shape[:2]
    L = _rgb2lab(blur(a, 1.0))
    bg = np.zeros((h, w), bool)
    for (fx, fy) in seeds:
        x, y = int(fx * (w - 1)), int(fy * (h - 1))
        c = np.median(L[max(0, y - patch):y + patch + 1, max(0, x - patch):x + patch + 1].reshape(-1, 3), axis=0)
        near = np.linalg.norm(L - c, axis=-1) < tol
        sd = np.zeros((h, w), bool)
        sd[max(0, y - patch):y + patch + 1, max(0, x - patch):x + patch + 1] = True
        bg |= flood_from_seeds(near, sd)
    if below is not None:
        bg[int(below * h):] = True
    if above is not None:
        bg[:int(above * h)] = True
    m = ~bg
    return _erode(_dilate(m, 2), 2)


def foreground_palette(a, k=6, tau=None):
    """Photo-safe foreground: learn the border colours (sky, grass, studio grey) with k-means in Lab, call a
    pixel background if it is near one of them AND connected to the border through such pixels."""
    h, w = a.shape[:2]
    b = max(2, min(h, w) // 25)
    L = _rgb2lab(blur(a, 1.0))
    border = np.concatenate([L[:b].reshape(-1, 3), L[-b:].reshape(-1, 3), L[:, :b].reshape(-1, 3), L[:, -b:].reshape(-1, 3)])
    cen = _kmeans(border, min(k, max(1, len(border) // 50)))
    lab = np.argmin(np.linalg.norm(border[:, None, :] - cen[None], axis=-1), axis=-1)
    share = np.bincount(lab, minlength=len(cen)) / len(lab)
    keep = share >= 0.06          # a subject touching the frame edge must not become "background"
    if keep.any():
        cen = cen[keep]
        border = border[keep[lab]]
    d = np.min(np.linalg.norm(L[..., None, :] - cen[None, None], axis=-1), axis=-1)
    # local tolerance: spread of the border around its nearest centre, clamped
    if tau is None:
        bd = np.min(np.linalg.norm(border[:, None, :] - cen[None], axis=-1), axis=-1)
        tau = float(np.clip(np.percentile(bd, 90) * 1.15 + 3, 7, 22))
    near = d < tau
    bg = _flood_from_border(near)
    # enclosed see-through pockets (sky between two bridges): smooth, palette-coloured and wide enough to survive an opening
    gx, gy = sobel(L[..., 0] / 100.0)
    smooth = blur(np.hypot(gx, gy), 1.5) < 0.012
    pocket = (d < 0.5 * tau) & smooth & ~bg
    r = max(4, min(h, w) // 30)
    if POCKETS:
        pocket = _dilate(_erode(pocket, r), r)
        bg = bg | pocket
    m = ~bg
    m = _dilate(_erode(m, 1), 1)
    m = _erode(_dilate(m, 2), 2)
    # drop tiny islands: keep components bigger than 0.2% of the frame via bg flood of the inverse
    return m


def _bbox(m, pad=0.02):
    ys, xs = np.where(m)
    if len(ys) == 0:
        return 0, 0, m.shape[1], m.shape[0]
    h, w = m.shape
    px, py = int(w * pad), int(h * pad)
    return max(0, xs.min() - px), max(0, ys.min() - py), min(w, xs.max() + 1 + px), min(h, ys.max() + 1 + py)


def to_frame(ref, ours, size=384, align="bbox", mask_thr=None, ref_mask=None, ours_mask=None):
    """Return refF, oursF (same shape), maskR, maskO, info. Masks are computed on the ORIGINAL images and carried
    through the crop (never recomputed on the padded canvas, where a subject touching the frame would vanish).
    'bbox': each image cropped to its foreground box (own aspect kept, one canvas); 'none': plain resize."""
    def given(mk, img):
        if mk is None:
            return None
        mk = np.asarray(mk, np.float32)
        if mk.ndim == 3:
            mk = mk.mean(-1)
        if mk.shape != img.shape[:2]:
            mk = _resize_f(mk, (img.shape[1], img.shape[0]))
        return mk > 0.5
    mr = given(ref_mask, ref)
    mo = given(ours_mask, ours)
    mr = foreground(ref, mask_thr) if mr is None else mr
    mo = foreground(ours, mask_thr) if mo is None else mo
    info = {"orig_masks": (mr, mo)}
    S = size
    if align == "bbox":
        br, bo = _bbox(mr), _bbox(mo)
        cr, co = ref[br[1]:br[3], br[0]:br[2]], ours[bo[1]:bo[3], bo[0]:bo[2]]
        kr, ko = mr[br[1]:br[3], br[0]:br[2]], mo[bo[1]:bo[3], bo[0]:bo[2]]
        ar, ao = cr.shape[1] / cr.shape[0], co.shape[1] / co.shape[0]
        info["aspect_ref"], info["aspect_ours"] = float(ar), float(ao)
        def place(c, k, asp):
            hh = S
            ww = max(1, int(hh * asp))
            if ww > S:
                ww = S
                hh = max(1, int(ww / asp))
            im = _resize(c, (ww, hh), Image.LANCZOS)
            km = _resize_f(k.astype(np.float32), (ww, hh)) > 0.5
            # background of the canvas: the mask's own outside colour (median of non-foreground pixels)
            outside = c[~k] if (~k).sum() > 20 else c.reshape(-1, 3)
            canvas = np.empty((S, S, 3), np.float32)
            canvas[:] = 0.5
            mask = np.zeros((S, S), bool)
            y0, x0 = (S - hh) // 2, (S - ww) // 2
            canvas[y0:y0 + hh, x0:x0 + ww] = im
            mask[y0:y0 + hh, x0:x0 + ww] = km
            return canvas, mask
        (R, MR), (O, MO) = place(cr, kr, ar), place(co, ko, ao)
        try:
            kv = (~bg_near(ours))[bo[1]:bo[3], bo[0]:bo[2]]
            info["void_ours"] = place(co, kv, ao)[1]
        except Exception:
            info["void_ours"] = None
    else:
        asp = ref.shape[1] / ref.shape[0]
        sz = (S, max(1, int(S / asp)))
        R, O = _resize(ref, sz, Image.LANCZOS), _resize(ours, sz, Image.LANCZOS)
        MR = _resize_f(mr.astype(np.float32), sz) > 0.5
        MO = _resize_f(mo.astype(np.float32), sz) > 0.5
    return R, O, MR, MO, info



# ---------------------------------------------------------------- voids (interior emptiness), reported separately
def bg_near(a, k=4):
    """Background by palette with NO border connectivity: every pixel close to a border colour is background, so a hole
    inside the subject shows up as background. Valid for renders on a plain/gradient background."""
    h, w = a.shape[:2]
    b = max(2, min(h, w) // 25)
    L = _rgb2lab(blur(a, 1.0))
    border = np.concatenate([L[:b].reshape(-1, 3), L[-b:].reshape(-1, 3), L[:, :b].reshape(-1, 3), L[:, -b:].reshape(-1, 3)])
    cen = _kmeans(border, k)
    lab = np.argmin(np.linalg.norm(border[:, None] - cen[None], axis=-1), axis=-1)
    cen = cen[np.bincount(lab, minlength=len(cen)) / len(lab) >= 0.06]
    d = np.min(np.linalg.norm(L[..., None, :] - cen[None, None], axis=-1), axis=-1)
    bd = np.min(np.linalg.norm(border[:, None] - cen[None], axis=-1), axis=-1)
    tau = float(np.clip(np.percentile(bd, 90) * 1.15 + 3, 7, 22))
    return d < tau


def _label_sizes(m, minpix):
    h, w = m.shape
    seen = np.zeros_like(m)
    out = []
    for y, x in zip(*np.nonzero(m)):
        if seen[y, x]:
            continue
        st, n = [(y, x)], 0
        seen[y, x] = True
        while st:
            cy, cx = st.pop()
            n += 1
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    st.append((ny, nx))
        if n >= minpix:
            out.append(n)
    return sorted(out, reverse=True)


def void_stats(subject, close_small=3):
    """subject: bool mask in the working frame where holes are background. envelope = big closing with holes filled;
    voids = envelope minus subject (tiny gaps closed first). Returns fraction, largest, concentration (largest/total)."""
    h, w = subject.shape
    s = subject
    for _ in range(close_small):
        s = _dilate(s, 1)
    for _ in range(close_small):
        s = _erode(s, 1)
    r = max(6, int(0.03 * np.hypot(h, w)))
    e = s
    for _ in range(r):
        e = _dilate(e, 1)
    for _ in range(r):
        e = _erode(e, 1)
    e = ~_flood_from_border(~e)
    v = e & ~s
    area = max(float(e.sum()), 1.0)
    comps = _label_sizes(v, int(0.0004 * h * w))
    tot = float(sum(comps))
    return dict(void_frac=float(v.sum()) / area, largest=(comps[0] / area if comps else 0.0), n=len(comps),
                concentration=(comps[0] / tot if tot > 0 else 0.0), envelope=area / (h * w))



def enclosed_holes(subject, S=384, min_frac=0.0002):
    """Reference-free porosity of ONE render. subject = bool mask (True = subject) in any size. A hole is background that is
    completely enclosed by the subject (no path to the outside), so notches in the outline never count. Returns
    hole_frac (holes / subject+holes area), largest (biggest hole / area), n, share (largest / all hole area)."""
    ys, xs = np.where(subject)
    if len(ys) == 0:
        return dict(hole_frac=0.0, largest=0.0, n=0, share=0.0)
    sub = subject[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    sc = S / max(sub.shape)
    sz = (max(1, int(sub.shape[1] * sc)), max(1, int(sub.shape[0] * sc)))
    sub = _resize_f(sub.astype(np.float32), sz) > 0.5
    out = _flood_from_border(np.pad(~sub, 3, constant_values=True))[3:-3, 3:-3]
    holes = (~sub) & (~out)
    area = float((sub | holes).sum())
    comps = _label_sizes(holes, int(min_frac * sub.size))
    tot = float(sum(comps))
    return dict(hole_frac=float(holes.sum()) / max(area, 1.0), largest=(comps[0] / area if comps else 0.0), n=len(comps),
                share=(comps[0] / tot if tot else 0.0))

def band_profile(MR, MO, n=20):
    """Where the silhouette mass sits VERTICALLY, as its own diagnostic (NOT part of the overall score).

    The reference and the render are cut into n equal horizontal bands over each silhouette's own bounding box
    (top to bottom). In every band we measure how wide the silhouette is there (rightmost minus leftmost subject
    pixel) and divide by that silhouette's height, so the two are comparable whatever the camera scale. Returns the
    per-band widths for both, the per-band error, the mean error, and the worst band with its direction.
    An IoU-style silhouette score cannot see this: a form can overlap 90% and still put its mass at the wrong
    heights. The 0.25 in the score scale is a guess, and the score is here only to sort panels, not to judge."""
    def widths(m):
        ys, xs = np.where(m)
        if len(ys) == 0:
            return np.zeros(n)
        y0, y1 = ys.min(), ys.max() + 1
        H = max(1, y1 - y0)
        out = np.zeros(n)
        for i in range(n):
            a = y0 + int(round(i * H / n))
            b = max(a + 1, y0 + int(round((i + 1) * H / n)))
            x2 = np.where(m[a:b].any(0))[0]
            out[i] = 0.0 if len(x2) == 0 else (x2.max() - x2.min() + 1) / H
        return out

    wr, wo = widths(MR), widths(MO)
    err = np.abs(wr - wo)
    # A reference silhouette whose bottom row is a solid straight run is CUT by the frame (or by the mask's ground
    # line), not shaped that way, so its lowest band measures the crop and not the object. Drop that one band from
    # the headline and say so, instead of reporting a shape error that is really a crop artefact.
    ys, xs = np.where(MR)
    bottom_cut = False
    if len(ys):
        run = float(MR[ys.max()].sum()) / max(1, int(xs.max() - xs.min() + 1))
        bottom_cut = run >= 0.5
    used = slice(0, n - 1) if (bottom_cut and n > 4) else slice(0, n)
    eu = err[used]
    k = int(np.argmax(eu))
    mean = float(eu.mean())
    scale = max(1e-6, float(wr[used].mean()))     # the reference's mean band width, so the error is scale-free
    rel = mean / scale
    return dict(n=int(n), ref=wr.tolist(), ours=wo.tolist(), err=err.tolist(), mean_err=mean, rel_err=float(rel),
                worst_band=k + 1, worst_err=float(eu[k]), worst_ref=float(wr[k]), worst_ours=float(wo[k]),
                worst_rel=float(eu[k] / scale),
                bottom_cut=bool(bottom_cut), bands_used=int(n - 1 if (bottom_cut and n > 4) else n),
                direction=("ours too narrow there" if wo[k] < wr[k] else "ours too wide there"),
                # the headline mixes the mean and the WORST band, because an error confined to two bands is exactly
                # what a mean over 20 bands hides - the same mistake the overall score makes
                badness=float(0.5 * rel + 0.5 * eu[k] / scale),
                score=float(100.0 * max(0.0, 1.0 - min(1.0, (0.5 * rel + 0.5 * eu[k] / scale) / 0.6))),
                note="diagnostic only, NOT in the overall; band width / silhouette height over %d equal bands, top to "
                     "bottom; mean error is also given relative to the reference's mean band width; the 0.30 scale is a guess" % n)


def trunk_profile(MR, MO, lo=0.75):
    """How wide the trunk and base are, as its own line, because a band index is not something anyone can aim at.

    In the lowest quarter of each silhouette (below lo of its bounding-box height) take the widest single run of
    subject pixels on each row, and keep the widest of those. Divide by silhouette height so the two are comparable
    whatever the camera scale. Returns both widths, the height fraction where each occurs, the ratio, and the error.
    Read it as "the widest mass at the base is X of the silhouette height", not as a trunk measurement on a subject
    that has no trunk."""
    def runs_of(row):
        out, c, st = [], 0, 0
        for i, v in enumerate(row):
            if v:
                if c == 0:
                    st = i
                c += 1
            elif c:
                out.append((st, st + c - 1)); c = 0
        if c:
            out.append((st, st + c - 1))
        return out

    def widest(m):
        """-> (widest run width / height, height fraction where it happens, x centre of that run / width,
        x centre of the base / width, width of the base run / height, whether the widest run spans the base x)."""
        ys, xs = np.where(m)
        if len(ys) == 0:
            return 0.0, 0.0, 0.0, 0.0, 0.0, False
        y0, y1 = ys.min(), ys.max() + 1
        H = max(1, y1 - y0)
        W = max(1, int(xs.max() - xs.min() + 1))
        x0 = int(xs.min())
        base = runs_of(m[y1 - 1])
        if not base:
            return 0.0, 0.0, 0.0, 0.0, 0.0, False
        b = max(base, key=lambda ab: ab[1] - ab[0])
        bc = 0.5 * (b[0] + b[1]) / float(W)
        # the trunk's own width: the run that contains the base centreline, median over the lowest rows. Measuring it
        # on the single bottom row alone is unreliable - that row can be a sliver where the trunk meets the ground.
        tw = []
        for y in range(y0 + int(H * lo), y1):
            rr = runs_of(m[y])
            if not rr:
                continue
            near = [a for a in rr if a[0] <= bc * W <= a[1]] or [min(rr, key=lambda a: abs(0.5 * (a[0] + a[1]) / W - bc))]
            tw.append((near[0][1] - near[0][0] + 1) / float(H))
        bw = float(np.median(tw)) if tw else 0.0
        best, by, bx = 0.0, 0.0, 0.0
        for y in range(y0 + int(H * lo), y1):
            rr = runs_of(m[y])
            if not rr:
                continue
            a = max(rr, key=lambda ab: ab[1] - ab[0])
            w = a[1] - a[0] + 1
            if w > best:
                best, by, bx = w, (y - y0) / float(H), 0.5 * (a[0] + a[1]) / float(W)
        on_trunk = abs(bx - bc) <= 0.5 * max(bw * H / W, 1.0 / W)
        return best / float(H), by, bx, bc, bw, bool(on_trunk)

    wr, yr, xr, bcr, bwr, onr = widest(MR)
    wo, yo, xo, bco, bwo, ono = widest(MO)
    return dict(ref_width=float(wr), ours_width=float(wo), ref_at=float(yr), ours_at=float(yo),
                ref_trunk_width=float(bwr), ours_trunk_width=float(bwo),
                ref_x=float(xr), ours_x=float(xo), ref_base_x=float(bcr), ours_base_x=float(bco),
                ref_on_trunk=onr, ours_on_trunk=ono,
                ratio=float(wo / max(wr, 1e-6)), err=float(abs(wo - wr)),
                direction=("ours wider" if wo > wr else "ours narrower"),
                where=("the trunk itself" if ono else "a limb off the trunk, %.2f of the width %s of the base centre"
                       % (abs(xo - bco), "right" if xo > bco else "left")),
                note="widest single run of subject in the lowest %d%% of the silhouette, divided by silhouette "
                     "height, with the trunk's own width at the bottom row and whether the widest run sits on the "
                     "trunk's centreline or is a limb beside it" % int(100 * (1 - lo)))


def m_voids(MR_void, MO_void):
    """Compare interior emptiness. NOT part of the overall score. Penalises ours having a more concentrated void
    (one dominant hole) than the reference; also reports solidity (void fraction) as a plain gap."""
    vr, vo = void_stats(MR_void), void_stats(MO_void)
    excess = max(0.0, vo["concentration"] - vr["concentration"])
    sc = float(np.exp(-excess / 0.1))
    note = []
    if vo["void_frac"] < 0.6 * vr["void_frac"]:
        note.append("ours is too SOLID: void fraction %.1f%% vs %.1f%% in the reference" % (100 * vo["void_frac"], 100 * vr["void_frac"]))
    if excess > 0.03:
        note.append("ours has ONE dominant void: %.0f%% of its void area is a single hole (reference %.0f%%)" % (100 * vo["concentration"], 100 * vr["concentration"]))
    return sc, dict(ref=vr, ours=vo, concentration_excess=excess), note

# ---------------------------------------------------------------- metrics
def _chamfer(ma, mb):
    """Mean/p95 distance (in px) from boundary pixels of ma to nearest boundary pixel of mb, symmetric.
    Two-pass 3-4 chamfer distance transform on a grid, numpy-vectorised per row."""
    def edge(m):
        return m & ~_erode(m, 1)
    ea, eb = edge(ma), edge(mb)
    def dt(e):
        INF = 1e9
        d = np.where(e, 0.0, INF).astype(np.float32)
        h, w = d.shape
        for _ in range(2):  # a few relaxation sweeps (cheap at 384px)
            for y in range(1, h):
                d[y] = np.minimum(d[y], d[y - 1] + 1)
                d[y, 1:] = np.minimum(d[y, 1:], d[y - 1, :-1] + 1.4142)
                d[y, :-1] = np.minimum(d[y, :-1], d[y - 1, 1:] + 1.4142)
            for y in range(h - 2, -1, -1):
                d[y] = np.minimum(d[y], d[y + 1] + 1)
                d[y, 1:] = np.minimum(d[y, 1:], d[y + 1, :-1] + 1.4142)
                d[y, :-1] = np.minimum(d[y, :-1], d[y + 1, 1:] + 1.4142)
            for x in range(1, w):
                d[:, x] = np.minimum(d[:, x], d[:, x - 1] + 1)
            for x in range(w - 2, -1, -1):
                d[:, x] = np.minimum(d[:, x], d[:, x + 1] + 1)
        return d
    if ea.sum() == 0 or eb.sum() == 0:
        return 1e3, 1e3
    da, db = dt(ea), dt(eb)
    v = np.concatenate([db[ea], da[eb]])
    return float(v.mean()), float(np.percentile(v, 95))


def m_sil(MR, MO):
    inter, union = (MR & MO).sum(), (MR | MO).sum()
    iou = float(inter / max(union, 1))
    dice = float(2 * inter / max(MR.sum() + MO.sum(), 1))
    cm, c95 = _chamfer(MR, MO)
    diag = float(np.hypot(*MR.shape))
    cs = float(np.exp(-cm / (0.02 * diag)))        # 2% of diagonal -> 0.37
    s = 0.55 * iou + 0.45 * cs
    return s, dict(iou=iou, dice=dice, chamfer_px=cm, chamfer_p95_px=c95, chamfer_pct_diag=100 * cm / diag)


def _edge_maps(g, s=0.8):
    gx, gy = sobel(blur(g, s))
    mag = np.hypot(gx, gy)
    ang = np.mod(np.arctan2(gy, gx), np.pi)
    return mag, ang


def _grid_mean(x, n):
    h, w = x.shape
    ys = np.linspace(0, h, n + 1).astype(int)
    xs = np.linspace(0, w, n + 1).astype(int)
    out = np.zeros((n, n), np.float32)
    for i in range(n):
        for j in range(n):
            c = x[ys[i]:ys[i + 1], xs[j]:xs[j + 1]]
            out[i, j] = c.mean() if c.size else 0
    return out


def _corr(a, b):
    a, b = a.ravel() - a.mean(), b.ravel() - b.mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    if d < 1e-9:
        return 1.0 if (a * a).sum() < 1e-9 and (b * b).sum() < 1e-9 else 0.0
    return float((a * b).sum() / d)


def _ratio(a, b):
    a, b = abs(a), abs(b)
    return float(min(a, b) / max(a, b, 1e-9))


def m_edge(R, O, MR, MO, grid=8):
    gR, gO = luma(R), luma(O)
    # s=1.6: sparse-sampling dots render as sub-frame-pixel specks and inflated this term on surfaces that
    # should read smooth (SCORING.md false-positive class; measured gap dots-vs-solid 2.6 at s=0.8, 0.4 at
    # s=1.6, no gain beyond). Edge means massed edges at this scale in BOTH images.
    mR, aR = _edge_maps(gR, 1.6)
    mO, aO = _edge_maps(gO, 1.6)
    # thresholds from the reference so "edge" means the same thing in both
    t = max(0.02, 0.5 * float(np.percentile(mR, 90)))
    eR, eO = mR > t, mO > t
    dR, dO = float(eR.mean()), float(eO.mean())
    dens = _ratio(dR, dO)
    # strength: mean gradient on edge pixels
    sR = float(mR[eR].mean()) if eR.any() else 0.0
    sO = float(mO[eO].mean()) if eO.any() else 0.0
    gR_, gO_ = _grid_mean(eR.astype(np.float32), grid), _grid_mean(eO.astype(np.float32), grid)
    dist = max(0.0, _corr(gR_, gO_))
    # orientation mix over 4 bins weighted by magnitude
    def hist(m, a, e):
        b = np.minimum((a[e] / np.pi * 4).astype(int), 3)
        h = np.bincount(b, weights=m[e], minlength=4).astype(np.float64)
        return h / max(h.sum(), 1e-9)
    hR, hO = hist(mR, aR, eR), hist(mO, aO, eO)
    ori = float(1 - 0.5 * np.abs(hR - hO).sum())
    s = 0.35 * dens + 0.15 * _ratio(sR, sO) + 0.35 * dist + 0.15 * ori
    return s, dict(density_ref=dR, density_ours=dO, density_ratio=dens, strength_ratio=_ratio(sR, sO),
                   distribution_corr=dist, orientation_match=ori), (eR, eO, mR, mO)


def _rgb2lab(a):
    a = np.where(a > 0.04045, ((a + 0.055) / 1.055) ** 2.4, a / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]], np.float32)
    xyz = a @ M.T / np.array([0.95047, 1.0, 1.08883], np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def m_color(R, O, MR, MO):
    mr = MR if MR.sum() > 50 else np.ones_like(MR)
    mo = MO if MO.sum() > 50 else np.ones_like(MO)
    LR, LO = _rgb2lab(R)[mr], _rgb2lab(O)[mo]
    # luminance histogram EMD (1-D, in 0..1 of the L range)
    def lh(L):
        h = np.histogram(L[:, 0], bins=32, range=(0, 100))[0].astype(np.float64)
        return h / max(h.sum(), 1)
    emd = float(np.abs(np.cumsum(lh(LR)) - np.cumsum(lh(LO))).sum() / 32)
    lum_s = float(np.exp(-emd / 0.06))
    chR, chO = np.hypot(LR[:, 1], LR[:, 2]), np.hypot(LO[:, 1], LO[:, 2])
    spread = 0.5 * _ratio(LR[:, 0].std(), LO[:, 0].std()) + 0.5 * _ratio(chR.std() + 1, chO.std() + 1)
    # palette overlap on 6x6x6 Lab grid
    def pal(L):
        q = np.clip(((L - np.array([0, -64, -64])) / np.array([100, 128, 128]) * 6).astype(int), 0, 5)
        idx = q[:, 0] * 36 + q[:, 1] * 6 + q[:, 2]
        h = np.bincount(idx, minlength=216).astype(np.float64)
        return h / h.sum()
    pr, po = pal(LR), pal(LO)
    overlap = float(np.minimum(pr, po).sum())
    dE = float(np.linalg.norm(LR.mean(0) - LO.mean(0)))
    mean_s = float(np.exp(-dE / 25))
    s = 0.35 * lum_s + 0.2 * spread + 0.3 * overlap + 0.15 * mean_s
    return s, dict(lum_emd=emd, lum_std_ref=float(LR[:, 0].std()), lum_std_ours=float(LO[:, 0].std()),
                   chroma_std_ref=float(chR.std()), chroma_std_ours=float(chO.std()),
                   palette_overlap=overlap, mean_dE=dE)


def _bands(g, n=5):
    """Band-pass energy maps: |G(s_k) - G(s_{k+1})|, s = 1,2,4,8,16 px at working size."""
    sig = [0.0] + [2.0 ** k for k in range(n)]       # 0,1,2,4,8,16
    bl = [blur(g, s) if s > 0 else g for s in sig]
    return [np.abs(bl[i] - bl[i + 1]) for i in range(n)]


def m_fine(R, O, MR, MO):
    bR, bO = _bands(luma(R)), _bands(luma(O))
    mask = (MR | MO)
    mask = mask if mask.sum() > 50 else np.ones_like(mask)
    rows, ratios, cors, maps = [], [], [], []
    for i, (a, b) in enumerate(zip(bR, bO)):
        ea, eb = float(a[mask].mean()), float(b[mask].mean())
        r = _ratio(ea, eb)
        ca = _grid_mean(blur(a, 1.0), 12)
        cb = _grid_mean(blur(b, 1.0), 12)
        c = max(0.0, _corr(ca, cb))
        ratios.append(r); cors.append(c)
        rows.append(dict(scale_px=2 ** i, energy_ref=ea, energy_ours=eb, ratio=r, spatial_corr=c))
        maps.append(np.abs(blur(a, 2.0) - blur(b, 2.0)))
    # fine scales matter most for "detail"; weight 1,1,1,.8,.6
    w = np.array([1.0, 1.0, 1.0, 0.8, 0.6])
    s = float((w * (0.6 * np.array(ratios) + 0.4 * np.array(cors))).sum() / w.sum())
    return s, dict(scales=rows), maps


def m_layout(R, O, MR, MO):
    gR = _grid_mean(MR.astype(np.float32), 10)
    gO = _grid_mean(MO.astype(np.float32), 10)
    c = max(0.0, _corr(gR, gO))
    def cen(m):
        ys, xs = np.where(m)
        if len(ys) == 0:
            return np.array([.5, .5])
        return np.array([xs.mean() / m.shape[1], ys.mean() / m.shape[0]])
    dc = float(np.linalg.norm(cen(MR) - cen(MO)))
    fill = _ratio(MR.mean(), MO.mean())
    s = 0.5 * c + 0.2 * float(np.exp(-dc / 0.05)) + 0.3 * fill
    # row/column profile match (where the mass sits vertically and horizontally)
    pr = np.abs(MR.mean(1) - MO.mean(1)).mean()
    pc = np.abs(MR.mean(0) - MO.mean(0)).mean()
    s = 0.8 * s + 0.2 * float(1 - min(1, 2 * (pr + pc)))
    return s, dict(mass_corr=c, centroid_offset=dc, fill_ratio=fill, row_profile_err=float(pr), col_profile_err=float(pc))


# ---------------------------------------------------------------- parts
def part_boxes_grid(n=3):
    names_y = ["top", "mid", "bottom"] if n == 3 else [f"r{i}" for i in range(n)]
    names_x = ["left", "centre", "right"] if n == 3 else [f"c{i}" for i in range(n)]
    out = {}
    for i in range(n):
        for j in range(n):
            out[f"{names_y[i]}-{names_x[j]}"] = (j / n, i / n, (j + 1) / n, (i + 1) / n)
    return out


def _kmeans(x, k, iters=12, seed=0):
    rng = np.random.default_rng(seed)
    if len(x) > 20000:
        x = x[rng.choice(len(x), 20000, replace=False)]
    c = x[rng.choice(len(x), k, replace=False)]
    for _ in range(iters):
        d = ((x[:, None] - c[None]) ** 2).sum(-1)
        l = d.argmin(1)
        for i in range(k):
            if (l == i).any():
                c[i] = x[l == i].mean(0)
    return c


def part_scores(R, O, MR, MO, boxes=None, colour_parts=4):
    """Per-part score: box regions (normalised x0,y0,x1,y1 in the shared frame) and colour-cluster parts
    (clusters found on the reference foreground; same colour classes are read off ours)."""
    H, W = MR.shape
    res = {}
    if boxes is None:
        boxes = part_boxes_grid(3)
    gR, gO = luma(R), luma(O)
    mR, _ = _edge_maps(gR)
    mO, _ = _edge_maps(gO)
    t = max(0.02, 0.5 * float(np.percentile(mR, 90)))
    bR, bO = _bands(gR), _bands(gO)
    def region_score(sel):
        if sel.sum() < 30:
            return None
        a, b = MR & sel, MO & sel
        iou = float((a & b).sum() / max((a | b).sum(), 1)) if (a | b).sum() > 0 else 1.0
        dens = _ratio(float((mR[sel] > t).mean()) + 1e-6, float((mO[sel] > t).mean()) + 1e-6)
        fine = np.mean([_ratio(float(x[sel].mean()), float(y[sel].mean())) for x, y in zip(bR[:3], bO[:3])])
        LR, LO = _rgb2lab(R[sel]), _rgb2lab(O[sel])
        dE = float(np.linalg.norm(LR.mean(0) - LO.mean(0)))
        col = float(np.exp(-dE / 25)) * 0.6 + 0.4 * _ratio(LR[:, 0].std() + 1, LO[:, 0].std() + 1)
        sc = 0.3 * iou + 0.25 * dens + 0.25 * fine + 0.2 * col
        return dict(score=100 * float(sc), iou=iou, edge_ratio=dens, fine_ratio=float(fine), colour=col,
                    area_frac=float(sel.mean()))
    for name, (x0, y0, x1, y1) in boxes.items():
        sel = np.zeros((H, W), bool)
        sel[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)] = True
        r = region_score(sel)
        if r:
            r["box"] = [x0, y0, x1, y1]
            res[name] = r
    cres = {}
    if MR.sum() > 200 and colour_parts > 1:
        pix = _rgb2lab(R)[MR]
        cen = _kmeans(pix, colour_parts)
        order = np.argsort(cen[:, 0])
        cen = cen[order]
        def lab_class(img, m):
            L = _rgb2lab(img)
            d = ((L[..., None, :] - cen[None, None]) ** 2).sum(-1)
            cl = d.argmin(-1)
            cl[~m] = -1
            return cl
        cR, cO = lab_class(R, MR), lab_class(O, MO)
        for i in range(colour_parts):
            a, b = cR == i, cO == i
            if a.sum() < 30:
                continue
            iou = float((a & b).sum() / max((a | b).sum(), 1))
            area = _ratio(float(a.mean()) + 1e-6, float(b.mean()) + 1e-6)
            sel = a | b
            fine = np.mean([_ratio(float(x[sel].mean()), float(y[sel].mean())) for x, y in zip(bR[:3], bO[:3])])
            cres[f"tone{i}(L={cen[i][0]:.0f})"] = dict(score=100 * float(0.5 * iou + 0.25 * area + 0.25 * fine),
                                                       iou=iou, area_ratio=area, fine_ratio=float(fine),
                                                       area_frac_ref=float(a.mean()))
    return res, cres


# ---------------------------------------------------------------- gap map
def gap_map(R, O, MR, MO, edges, fine_maps):
    eR, eO, mR, mO = edges
    H, W = MR.shape
    sil = (MR ^ MO).astype(np.float32)
    sil = blur(sil, 3.0)
    ed = blur(np.abs(eR.astype(np.float32) - eO.astype(np.float32)), 3.0)
    fine = sum(fine_maps[:4])
    fine = fine / max(float(np.percentile(fine, 99)), 1e-6)
    LR, LO = _rgb2lab(blur(R, 2.0)), _rgb2lab(blur(O, 2.0))
    col = np.linalg.norm(LR - LO, axis=-1) / 60.0
    g = 0.35 * sil / max(sil.max(), 1e-6) * 1.0 + 0.25 * ed / max(float(np.percentile(ed, 99)), 1e-6) \
        + 0.2 * np.clip(fine, 0, 1) + 0.2 * np.clip(col, 0, 1)
    g = np.clip(g, 0, 1)
    return g, dict(sil=sil, edge=ed, fine=fine, color=col)


def _heat(g):
    """Simple turbo-ish ramp: dark blue -> cyan -> yellow -> red."""
    stops = np.array([[0.0, 0.1, 0.1, 0.45], [0.35, 0.0, 0.75, 0.85], [0.6, 0.95, 0.9, 0.2], [1.0, 0.9, 0.1, 0.05]])
    out = np.zeros(g.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(g, stops[:, 0], stops[:, c + 1])
    return out


# ---------------------------------------------------------------- top level
def score(ref, ours, size=384, align="bbox", boxes=None, colour_parts=4, mask_thr=None, weights=None, inputs=None, ref_mask=None, ours_mask=None, use_registry=True):
    """ref, ours: path / PIL / array. Returns dict (json-able except the arrays under result['_arrays'])."""
    ref, ours = load(ref), load(ours)
    mask_src = "given" if ref_mask is not None else None
    mask_sha = (inputs or {}).get("mask_sha1")
    ref_voids = False
    reg_note = None
    if ref_mask is None and use_registry:
        hit = find_ref_mask(ref)
        if hit:
            ref_mask, rname, rhash, rc, ref_voids = hit
            mask_src = "registered:%s#%s" % (rname, rhash)
            mask_sha = rhash
        else:
            reg_note = ("reference has NO fixed mask: using the border-palette mask, which is UNSTABLE on photos "
                        "(coverage swung 16-43% from tiny crop changes). Make one with scripts/make_mask.py --register NAME")
    R, O, MR, MO, info = to_frame(ref, ours, size, align, mask_thr, ref_mask, ours_mask)
    warns = [reg_note] if reg_note else []
    for nm, img in (("reference", ref), ("ours", ours)):
        why = composite_reason(img, nm)
        if why:
            warns.append("COMPOSITE? " + why + ". Pass the raw render, one image per side.")
    if ref.shape == ours.shape and float(np.abs(ref - ours).max()) < 1e-6:
        warns.append("reference and ours are IDENTICAL images: the score (100) means nothing")
    for nm, m in (("reference", info["orig_masks"][0]), ("ours", info["orig_masks"][1])):
        t = edge_touch(m)
        hit = [k for k, v in t.items() if v > 0.04]
        if hit:
            warns.append("%s: subject touches the %s edge of the image (%s): it may be cut by the crop or frame" %
                         (nm, "/".join(hit), ", ".join("%s %.0f%%" % (k, 100 * t[k]) for k in hit)))
    s_sil, d_sil = m_sil(MR, MO)
    s_edge, d_edge, edges = m_edge(R, O, MR, MO)
    s_col, d_col = m_color(R, O, MR, MO)
    s_fine, d_fine, fmaps = m_fine(R, O, MR, MO)
    s_lay, d_lay = m_layout(R, O, MR, MO)
    bands = band_profile(MR, MO)
    base = trunk_profile(MR, MO)
    sc = dict(sil=s_sil, edge=s_edge, color=s_col, fine=s_fine, layout=s_lay)
    w = dict(WEIGHTS)
    if weights:
        w.update(weights)
    tot = sum(w.values())
    overall = 100 * sum(w[k] * sc[k] for k in sc) / tot
    parts, cparts = part_scores(R, O, MR, MO, boxes, colour_parts)
    g, comps = gap_map(R, O, MR, MO, edges, fmaps)
    # worst parts + plain-language hints
    hints = []
    if d_edge["density_ratio"] < 0.75:
        hints.append("edge detail: ours has %s edges than the reference (ratio %.2f)" %
                     ("fewer" if d_edge["density_ours"] < d_edge["density_ref"] else "more", d_edge["density_ratio"]))
    for r in d_fine["scales"]:
        if r["ratio"] < 0.6:
            hints.append("fine energy at %dpx is %s (ratio %.2f)" %
                         (r["scale_px"], "too low" if r["energy_ours"] < r["energy_ref"] else "too high", r["ratio"]))
    if d_sil["iou"] < 0.8:
        hints.append("silhouette overlap only %.2f IoU; boundary off by %.1f%% of the diagonal" %
                     (d_sil["iou"], d_sil["chamfer_pct_diag"]))
    if abs(info.get("aspect_ref", 1) / max(info.get("aspect_ours", 1), 1e-6) - 1) > 0.1:
        hints.append("overall proportions differ: width/height %.2f in ref vs %.2f in ours" %
                     (info["aspect_ref"], info["aspect_ours"]))
    if d_col["lum_std_ours"] < 0.8 * d_col["lum_std_ref"]:
        hints.append("tonal range too flat: luminance spread %.0f vs %.0f" % (d_col["lum_std_ours"], d_col["lum_std_ref"]))
    if bands["worst_err"] > 0.15:
        hints.append("band profile (diagnostic, not scored): band %d of %d is the worst - ours %.2f of silhouette height "
                     "vs ref %.2f, %s" % (bands["worst_band"], bands["n"], bands["worst_ours"], bands["worst_ref"], bands["direction"]))
    if d_col["palette_overlap"] < 0.5:
        hints.append("colour palette overlap only %.2f" % d_col["palette_overlap"])
    worst = sorted(parts.items(), key=lambda kv: kv[1]["score"])[:3]
    for k, v in worst:
        hints.append("weakest region: %s (%.0f)" % (k, v["score"]))
    voids = None
    porosity = None
    if info.get("void_ours") is not None:
        ps = enclosed_holes(info["void_ours"])
        porosity = dict(hole_frac=ps["hole_frac"], largest=ps["largest"], n_holes=ps["n"], dominant_share=ps["share"],
                        note="reference-free, one render: background fully ENCLOSED by the subject. No reference value is "
                             "claimed: the one photo's own figure could not be measured reliably")
    res = dict(porosity=porosity, bands=bands, base=base, scorer=SCORER_ID, scorer_hash=SCORER_HASH, weights={k: w[k] / tot for k in w},
               weights_note=WEIGHTS_NOTE, ref_mask_used=mask_src or "palette (unstable)", ref_mask_sha1=mask_sha, inputs=inputs or {}, warnings=warns, overall=float(overall), metrics={k: float(100 * v) for k, v in sc.items()},
               detail=dict(silhouette=d_sil, edge=d_edge, color=d_col, fine=d_fine, layout=d_lay, frame={k: v for k, v in info.items() if k not in ("orig_masks", "void_ours")}),
               parts=parts, colour_parts=cparts, hints=hints,
               _arrays=dict(R=R, O=O, MR=MR, MO=MO, gap=g, comps=comps, edges=edges))
    return res


def _font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(p, sz)
        except Exception:
            pass
    return ImageFont.load_default()


def heat_panel(res, scale=1.0, title=""):
    """Panel: reference | ours | silhouette diff | gap heatmap on ours; text strip with scores below."""
    A = res["_arrays"]
    R, O, MR, MO, g = A["R"], A["O"], A["MR"], A["MO"], A["gap"]
    S = R.shape[0]
    u8 = lambda x: (np.clip(x, 0, 1) * 255).astype(np.uint8)
    sil = np.zeros(R.shape, np.float32) + 0.1
    sil[MR & MO] = (0.75, 0.75, 0.75)
    sil[MR & ~MO] = (0.9, 0.2, 0.2)        # reference has it, ours lacks (red)
    sil[~MR & MO] = (0.2, 0.4, 0.95)       # ours has it, reference lacks (blue)
    heat = 0.45 * luma(O)[..., None] + 0.55 * _heat(g)
    tiles = [R, O, sil, heat]
    W = S * 4
    txt_h = 458   # room for the bands, trunk, where the mass sits, the form/texture split, up to four hints, and the inputs/crop/hash lines without overlap
    canvas = Image.new("RGB", (W, S + 24 + txt_h), (18, 18, 22))
    d = ImageDraw.Draw(canvas)
    f, fb = _font(13), _font(16)
    labels = ["reference", "ours", "silhouette (red: missing, blue: extra)", "gap heatmap (hot = biggest gap)"]
    for i, (t, lb) in enumerate(zip(tiles, labels)):
        canvas.paste(Image.fromarray(u8(t)), (i * S, 24))
        d.text((i * S + 6, 4), lb, fill=(230, 230, 230), font=f)
    y = S + 30
    d.text((8, y), "%sOVERALL %.1f" % (title[:40] + "  " if title else "", res["overall"]), fill=(255, 220, 90), font=fb)
    m = res["metrics"]
    y += 22
    d.text((8, y), "   ".join("%s %.0f" % (k, v) for k, v in m.items()), fill=(200, 230, 255), font=fb)
    y += 26
    pr = sorted(res["parts"].items(), key=lambda kv: kv[1]["score"])
    d.text((8, y), "parts (worst first): " + "   ".join("%s %.0f" % (k, v["score"]) for k, v in pr[:6]), fill=(255, 170, 150), font=f)
    y += 20
    if res["colour_parts"]:
        d.text((8, y), "tone classes: " + "   ".join("%s %.0f" % (k, v["score"]) for k, v in res["colour_parts"].items()),
               fill=(190, 255, 190), font=f)
        y += 20
    po = res.get("porosity")
    if po:
        d.text((8, y), "POROSITY (our render only, no reference value): %.1f%% of the subject is enclosed see-through, %d holes" % (
            100 * po["hole_frac"], po["n_holes"]), fill=(255, 210, 150), font=f)
        y += 18
        d.text((8, y), "largest hole %.1f%% of the subject, and it is %.0f%% of all hole area" % (
            100 * po["largest"], 100 * po["dominant_share"]), fill=(255, 210, 150), font=f)
        y += 18
    bp = res.get("bands")
    if bp:
        d.text((8, y), "BAND PROFILE (diagnostic, NOT in the overall; band 1 = TOP): mean width error %.2f of silhouette height = %.0f%% of the reference's mean band width; worst band %d of %d: ours %.2f vs ref %.2f, %s" % (
            bp["mean_err"], 100 * bp["rel_err"], bp["worst_band"], bp["n"], bp["worst_ours"], bp["worst_ref"], bp["direction"]), fill=(170, 230, 255), font=f)
        y += 18
    tb = res.get("base")
    if tb:
        d.text((8, y), "TRUNK / BASE (diagnostic, NOT in the overall): widest mass in the lowest quarter is %.2f of silhouette height in ours vs %.2f in the reference, %s (at %.0f%% vs %.0f%% of the height)" % (
            tb["ours_width"], tb["ref_width"], tb["direction"], 100 * tb["ours_at"], 100 * tb["ref_at"]), fill=(200, 255, 210), font=f)
        y += 18
        d.text((8, y), "    that widest run is %s; trunk width at the very bottom: ours %.2f vs ref %.2f of silhouette height" % (
            tb["where"], tb["ours_trunk_width"], tb["ref_trunk_width"]), fill=(200, 255, 210), font=f)
        y += 18
    sh = res.get("shift")
    if sh and sh.get("ok"):
        _ck = {"distribution": "mass distribution, not a displacement", "wider": "extra width", "narrower": "missing width",
               "lopsided": "one edge moved", "aligned": "same place"}.get(sh["worst_kind"], sh["worst_kind"])
        if sh["n_shifted"]:
            _tail = "%d of %d bands moved as a whole; widest band %d %+.2f (%s)" % (
                sh["n_shifted"], sh["n"], sh["worst_band"], sh["worst_offset"], _ck)
        else:
            _tail = "no band moved as a whole (widest band %d %+.2f: %s)" % (sh["worst_band"], sh["worst_offset"], _ck)
        _cr = sh["crown_offset"]
        _head = ("crown %+.3f of its own width (%s)" % (_cr, "right" if _cr > 0 else "left")) if _cr is not None else sh["verdict"]
        d.text((8, y), "WHERE THE MASS SITS (diagnostic, NOT in the overall): %s; %s" % (_head, _tail),
               fill=(215, 200, 255), font=f)
        y += 18
    ft = res.get("form_texture")
    if ft is None:
        try:
            from core import formtex1 as _FT
        except Exception:
            import formtex1 as _FT
        ft = _FT.split(res["metrics"], res["detail"], res["weights"])
    d.text((8, y), "FORM %.1f   TEXTURE %.1f   (overall = %.2f x form + %.2f x texture; every component kept its weight, nothing was re-weighted)" % (ft["form"], ft["texture"], ft["w_form"], ft["w_texture"]), fill=(200, 225, 255), font=f)
    y += 18
    d.text((8, y), "form = silhouette, layout, where the edges are, where the detail is   |   texture = how much edge energy, tone and palette, how much fine energy", fill=(170, 200, 235), font=f)
    y += 18
    for h in res["hints"][:4]:
        d.text((8, y), "- " + h, fill=(225, 225, 225), font=f)
        y += 18
    ins = dict(res.get("inputs") or {})
    ins["mask"] = res.get("ref_mask_used")
    srcs = "  ".join("%s: %s" % (k, str(v)[-70:]) for k, v in ins.items() if k in ("file", "ref", "ours", "mask"))
    hs = "  ".join("%s %s" % (k.replace("_sha1", ""), v) for k, v in ins.items() if k.endswith("_sha1") and v)
    if res.get("ref_mask_sha1"):
        hs += "  mask %s" % res["ref_mask_sha1"]
    box = "  ".join("%s %s" % (k, ins[k]) for k in ("ref_box", "ours_box") if k in ins)
    yw = canvas.height - 40 - 18 * (len(res.get("warnings", [])[:3]) + 3)
    d.text((8, yw), "inputs  " + srcs, fill=(170, 200, 255), font=f)
    d.text((8, yw + 18), ("crop  " + box + "   " + ins.get("how", "")) if box else "crop  whole images", fill=(170, 200, 255), font=f)
    d.text((8, yw + 36), "hash  " + (hs or "none"), fill=(150, 220, 255), font=f)
    for i, wmsg in enumerate(res.get("warnings", [])[:3]):
        d.text((8, yw + 54 + 18 * i), "WARNING " + wmsg[:190], fill=(255, 90, 90), font=f)
    wt = "  ".join("%s %.2f" % (k, v) for k, v in res["weights"].items())
    yb = canvas.height - 40
    d.text((8, yb), "%s   |   weights: %s   (%s)" % (res["scorer"], wt, res["weights_note"]), fill=(255, 200, 120), font=f)
    d.text((8, yb + 18), "compare scores ONLY between panels with the same scorer id (version + hash)", fill=(255, 120, 120), font=f)
    if scale != 1.0:
        canvas = canvas.resize((int(canvas.width * scale), int(canvas.height * scale)), Image.LANCZOS)
    return canvas


def compare(ref, old, new, **kw):
    a, b = score(ref, old, **kw), score(ref, new, **kw)
    d = dict(scorer=a["scorer"], overall_old=a["overall"], overall_new=b["overall"], overall_delta=b["overall"] - a["overall"],
             metric_delta={k: b["metrics"][k] - a["metrics"][k] for k in a["metrics"]},
             part_delta={k: b["parts"][k]["score"] - a["parts"][k]["score"] for k in a["parts"] if k in b["parts"]})
    d["verdict"] = ("better" if d["overall_delta"] > 0.5 else "worse" if d["overall_delta"] < -0.5 else "about the same")
    return d, a, b


def jsonable(res):
    return {k: v for k, v in res.items() if k != "_arrays"}


# ---------------------------------------------------------------- multi-view
def _view_stats(img):
    m = foreground(img)
    ys, xs = np.where(m)
    if len(ys) == 0:
        return None
    bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    box = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    g = luma(img)
    mag, _ = _edge_maps(g)
    t = max(0.02, 0.5 * float(np.percentile(mag, 90)))
    L = _rgb2lab(img)[m]
    return dict(w=float(bw), h=float(bh), fill=float(box.mean()), edge=float((mag[m] > t).mean()),
                tone=float(L[:, 0].std()), frame_w=float(img.shape[1]), frame_h=float(img.shape[0]))


def score_views(views, front=None, expect=None, ref_free_cap=70.0, **kw):
    """views: list of dict(name, ours, ref=None). front: name of the view the others are measured against (default
    first). expect: {name: width_ratio_vs_front} numbers the caller knows (e.g. depth 15 m vs width 25 m -> 0.6).
    A view WITH a reference is scored by score(). A view without one gets reference-free checks that only catch
    'obviously wrong' (capped at ref_free_cap): sliver (width vs front, in the same pixel scale, so views must be
    rendered at the same scale), fill of its bounding box, and edge-density / tone consistency with the front view.
    Views are NOT averaged: each is reported, the worst is the headline (an average hides the disagreement)."""
    expect = expect or {}
    names = [v["name"] for v in views]
    front = front or names[0]
    imgs = {v["name"]: load(v["ours"]) for v in views}
    fs = _view_stats(imgs[front])
    rows = []
    for v in views:
        n = v["name"]
        if v.get("ref") is not None:
            r = score(v["ref"], v["ours"], **kw)
            rows.append(dict(name=n, kind="reference", score=r["overall"], detail=r["metrics"], hints=r["hints"][:3], scorer_inputs=r["inputs"]))
            continue
        st = _view_stats(imgs[n])
        if st is None or fs is None:
            rows.append(dict(name=n, kind="reference-free", score=0.0, hints=["no foreground found"]))
            continue
        wr = st["w"] / fs["w"]
        hr = st["h"] / fs["h"]
        if n in expect:
            sliver = _ratio(wr, expect[n])
            note = "width %.2f of front, expected %.2f" % (wr, expect[n])
        else:
            sliver = float(np.clip(wr / 0.35, 0, 1))
            note = "width %.2f of front (floor 0.35 when no expectation is given)" % wr
        fill = float(np.clip(st["fill"] / 0.35, 0, 1))
        ec = _ratio(st["edge"], fs["edge"])
        tc = _ratio(st["tone"] + 1, fs["tone"] + 1)
        sc = ref_free_cap * (0.45 * sliver + 0.15 * fill + 0.2 * ec + 0.2 * tc) / 1.0 * (1 / 1.0)
        hints = [note]
        if sliver < 0.6:
            hints.append("SLIVER: this view is much narrower than the front view allows")
        if hr < 0.8 or hr > 1.25:
            hints.append("height differs from the front view by %.0f%%: scale or proportion mismatch" % (100 * abs(hr - 1)))
        if ec < 0.6:
            hints.append("edge density differs from the front view (ratio %.2f): detail missing or extra from this angle" % ec)
        rows.append(dict(name=n, kind="reference-free", score=float(sc), detail=dict(sliver=sliver, fill=fill, edge_consistency=ec,
                         tone_consistency=tc, width_vs_front=wr, height_vs_front=hr), hints=hints))
    sc = [r["score"] for r in rows]
    worst = rows[int(np.argmin(sc))]
    return dict(scorer=SCORER_ID, worst_view=worst["name"], worst_score=worst["score"], views=rows,
                rule="views are reported separately and NOT averaged; the headline is the worst view; reference-free views capped at %.0f" % ref_free_cap,
                front=front, note="reference-free views only catch obviously wrong shapes; they cannot say it looks like the reference")


def views_sheet(res, imgs, thumb=300):
    """Contact sheet: each view thumbnail with its score; worst view framed red."""
    n = len(res["views"])
    sheet = Image.new("RGB", (thumb * n, thumb + 120), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    f, fb = _font(13), _font(16)
    for i, r in enumerate(res["views"]):
        im = Image.fromarray((np.clip(load(imgs[r["name"]]), 0, 1) * 255).astype(np.uint8))
        im.thumbnail((thumb, thumb))
        sheet.paste(im, (i * thumb + (thumb - im.width) // 2, 0))
        col = (255, 90, 90) if r["name"] == res["worst_view"] else (230, 230, 230)
        if r["name"] == res["worst_view"]:
            d.rectangle((i * thumb, 0, (i + 1) * thumb - 1, thumb - 1), outline=(255, 60, 60), width=3)
        d.text((i * thumb + 6, thumb + 4), "%s  %.1f  [%s]" % (r["name"], r["score"], r["kind"]), fill=col, font=fb)
        for j, h in enumerate(r["hints"][:3]):
            d.text((i * thumb + 6, thumb + 28 + 16 * j), h[:46], fill=(200, 200, 200), font=f)
    d.text((6, thumb + 98), "WORST VIEW: %s %.1f   (views are not averaged)   %s" % (
        res["worst_view"], res["worst_score"], res["scorer"]), fill=(255, 220, 90), font=fb)
    return sheet


# ---------------------------------------------------------------- scorer identity
# Functions that compute numbers a score depends on. Everything in this list is hashed into the scorer id.
_CORE_FUNCS = (
    "load", "_trim_uniform", "ref_signature", "register_ref", "find_ref_mask", "find_gutter",
    "composite_reason", "edge_touch", "split_pair", "_resize", "_resize_f", "_gauss_k", "blur", "luma",
    "sobel", "_dilate", "_erode", "_otsu", "foreground", "_flood_from_border", "flood_from_seeds",
    "seeded_mask", "foreground_palette", "_bbox", "to_frame", "bg_near", "_label_sizes", "void_stats",
    "enclosed_holes", "m_voids", "_chamfer", "m_sil", "_edge_maps", "_grid_mean", "_corr", "_ratio",
    "m_edge", "_rgb2lab", "m_color", "_bands", "m_fine", "m_layout", "part_boxes_grid", "_kmeans",
    "part_scores", "gap_map", "score", "compare", "_view_stats", "score_views", "band_profile", "_crop_frac",
    "trunk_profile",
)
# Functions that only draw. Editing these must NOT change the scorer id.
_DRAW_FUNCS = ("_heat", "_font", "heat_panel", "views_sheet", "jsonable")
# metadata about the id itself, neither scoring nor drawing
_META_FUNCS = ("_scorer_hash",)
# utilities that neither score nor draw
_UTIL_FUNCS = ("file_sha1",)


def _scorer_hash():
    """sha1 over the source of the scoring functions + the weights. Panel drawing is excluded so a layout tweak
    does not make old scores look incomparable; any function that is neither classified core nor classified draw
    falls back to hashing the whole file, so a new scoring function can never slip in without moving the id."""
    src = open(__file__, "r").read()
    names = [n.name for n in _ast.parse(src).body if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef))]
    if set(names) - set(_CORE_FUNCS) - set(_DRAW_FUNCS) - set(_META_FUNCS) - set(_UTIL_FUNCS):
        return _hl.sha1(src.encode()).hexdigest()[:8], "whole file (unclassified function present)"
    parts = ["v" + SCORER_VERSION, repr(sorted(WEIGHTS.items()))]
    for n in names:
        if n in _CORE_FUNCS:
            parts.append(_inspect.getsource(globals()[n]))
    return _hl.sha1("\n".join(parts).encode()).hexdigest()[:8], "scoring code only"


SCORER_HASH, SCORER_HASH_SCOPE = _scorer_hash()
SCORER_ID = "score1 v%s #%s" % (SCORER_VERSION, SCORER_HASH)
