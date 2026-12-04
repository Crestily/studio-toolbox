"""shift1: where the mass sits, horizontally and vertically, against the reference. A form measurement.

Why. A render can be the right shape and in the wrong place. The silhouette score is IoU-style and the band profile
measures WIDTH per height, so a subject whose crown sits left of the reference's scores well on both: the widths are
right, the overlap is mostly right, and the error is a horizontal offset that neither number names. Seen on the tree
panel, where the crown sat low and left with reference-only mass on the right.

How. Both silhouettes are cut into the same number of equal horizontal bands over their own bounding box (the same
convention as score1.band_profile, so the two diagnostics line up), and in each band the horizontal centroid of the
subject is measured IN FRAME COORDINATES. The frame is bbox-aligned before scoring, so a pure translation of the whole
subject is normalised away and what remains is the mass distribution inside the silhouette: a lopsided crown, a limb
carrying too much weight, a crown that leans. Offsets are reported in fractions of the reference's mean silhouette
width, which makes them comparable across scenes and cameras.

A diagnostic, NOT in the overall score, and no weight changed by its existence.
"""
import numpy as np


def _band_rows(m, n):
    ys, _ = np.where(m)
    if len(ys) == 0:
        return None
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    H = max(1, y1 - y0)
    return [(y0 + int(round(i * H / n)), max(y0 + int(round(i * H / n)) + 1, y0 + int(round((i + 1) * H / n))))
            for i in range(n)]


def _edges(m, rows):
    """Left and right silhouette edge inside a band, in frame fractions, plus the band's pixel count."""
    sub = m if rows is None else m[rows[0]:rows[1]]
    ys, xs = np.where(sub)
    if len(xs) < 3:
        return None, None, 0
    return float(xs.min()) / m.shape[1], float((xs.max() + 1)) / m.shape[1], int(len(xs))


def _kind(dl, dr, off=None, wr=None, wo=None):
    """Name what a band's edge movement is, so a width difference is never read as a displacement.

    "shifted" is the only kind that is a placement difference. "distribution" is the case that fooled the first
    version of this module: the band covers the same ground and has nearly the same width, but its weight sits on the
    other side, so the centroid moves without anything moving."""
    m = max(abs(dl), abs(dr))
    if m < 0.06 and not (off is not None and abs(off) > 0.10):
        return "aligned"
    if dl * dr > 0 and abs(dl - dr) <= 0.5 * m:
        return "shifted"
    same_extent = (wr is not None and wo is not None and abs(wo - wr) <= 0.10 * max(wr, 1e-6))
    if same_extent and off is not None and abs(off) > 0.10:
        return "distribution"
    if m < 0.06:
        return "aligned"
    if dl < 0 and dr > 0:
        return "wider"
    if dl > 0 and dr < 0:
        return "narrower"
    return "lopsided"


def _cx(m, rows=None):
    """Horizontal centroid in frame coordinates (0..1) and the pixel count behind it."""
    sub = m if rows is None else m[rows[0]:rows[1]]
    ys, xs = np.where(sub)
    if len(xs) < 3:
        return None, 0
    return float(xs.mean()) / m.shape[1], int(len(xs))


def _cy(m, cols=None):
    sub = m if cols is None else m[:, cols[0]:cols[1]]
    ys, xs = np.where(sub)
    if len(ys) < 3:
        return None, 0
    return float(ys.mean()) / m.shape[0], int(len(ys))


def profile(MR, MO, n=10, crown=0.4, min_frac=0.02):
    """-> dict of mass-placement numbers for ours against the reference.

    Offsets are ours minus reference, in fractions of the reference's mean silhouette width (horizontal) and of the
    frame height (vertical). Positive horizontal means ours sits to the RIGHT of the reference."""
    MR = np.asarray(MR, bool)
    MO = np.asarray(MO, bool)
    h, w = MR.shape
    ref_width = float(MR.sum()) / max(1, int(np.count_nonzero(MR.any(1))))
    ref_width = max(ref_width / w, 1e-6)          # mean silhouette width as a fraction of frame width
    rows = _band_rows(MR, n)
    bands = []
    if rows:
        for i, (a, b) in enumerate(rows):
            cr, nr = _cx(MR, (a, b))
            co, no = _cx(MO, (a, b))
            if cr is None or co is None or min(nr, no) < min_frac * MR.sum():
                bands.append(dict(band=i + 1, offset=None, ref=cr, ours=co, n=min(nr, no), kind=None))
                continue
            lr, rr, _ = _edges(MR, (a, b))
            lo, ro, _ = _edges(MO, (a, b))
            dl = (lo - lr) / ref_width
            dr = (ro - rr) / ref_width
            bands.append(dict(band=i + 1, offset=(co - cr) / ref_width, ref=cr, ours=co, n=min(nr, no),
                              dl=float(dl), dr=float(dr), width_ref=float(rr - lr), width_ours=float(ro - lo),
                              kind=_kind(dl, dr, (co - cr) / ref_width, rr - lr, ro - lo)))
    got = [b for b in bands if b["offset"] is not None]
    if not got:
        return dict(ok=False, note="no band carried enough mass in both silhouettes to place the centroid", bands=bands)
    mean_abs = float(np.mean([abs(b["offset"]) for b in got]))
    moved = [b for b in got if b["kind"] == "shifted"]
    mean_abs_shift = float(np.mean([abs(b["offset"]) for b in moved])) if moved else None
    worst = max(got, key=lambda b: abs(b["offset"]))
    # the crown: the top `crown` share of the reference's own bounding box
    ys, _ = np.where(MR)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cr, nr = _cx(MR, (y0, y0 + max(1, int(round((y1 - y0) * crown)))))
    co, no = _cx(MO, (y0, y0 + max(1, int(round((y1 - y0) * crown)))))
    crown_off = ((co - cr) / ref_width) if (cr is not None and co is not None) else None
    mr, _ = _cx(MR)
    mo, _ = _cx(MO)
    mass_off = ((mo - mr) / ref_width) if (mr is not None and mo is not None) else None
    mlr, mrr, _ = _edges(MR, None)
    mlo, mro, _ = _edges(MO, None)
    mass_kind = _kind((mlo - mlr) / ref_width, (mro - mrr) / ref_width, mass_off,
                      mrr - mlr, mro - mlo) if mass_off is not None else None
    yr, _ = _cy(MR)
    yo, _ = _cy(MO)
    dy = (yo - yr) if (yr is not None and yo is not None) else None
    def side(v):
        if v is None:
            return "unmeasurable"
        if abs(v) < 0.01:
            return "in place"
        return "%.3f of its own width to the %s" % (abs(v), "RIGHT" if v > 0 else "LEFT")
    headline = crown_off if crown_off is not None else mass_off
    return dict(ok=True, n=int(n), ref_width=float(ref_width), bands=bands, mean_abs=mean_abs,
                mean_abs_shift=mean_abs_shift, n_shifted=len(moved),
                worst_band=int(worst["band"]), worst_offset=float(worst["offset"]), worst_kind=worst["kind"],
                crown_offset=crown_off, crown_kind=_kind((_edges(MO, (y0, y0 + max(1, int(round((y1 - y0) * crown)))))[0] - _edges(MR, (y0, y0 + max(1, int(round((y1 - y0) * crown)))))[0]) / ref_width,
                                                         (_edges(MO, (y0, y0 + max(1, int(round((y1 - y0) * crown)))))[1] - _edges(MR, (y0, y0 + max(1, int(round((y1 - y0) * crown)))))[1]) / ref_width) if crown_off is not None else None,
                mass_offset=mass_off, mass_kind=mass_kind, dy_mass=dy,
                crown=float(crown),
                verdict=("the crown sits " + side(headline)) if headline is not None else "unmeasurable",
                vertical=("the subject's mass sits %.3f of the frame height %s the reference's"
                          % (abs(dy), "BELOW" if dy and dy > 0 else "ABOVE")) if dy else "vertically in place",
                note="diagnostic only, NOT in the overall; centroids are measured in frame coordinates after "
                     "bbox alignment, so a whole-subject translation is normalised away and what is left is the mass "
                     "distribution inside the silhouette; offsets are fractions of the reference's mean silhouette "
                     "width (%.3f of the frame)" % ref_width)


def report_lines(d, name="this render"):
    if not d.get("ok"):
        return ["mass placement: " + d["note"]]
    out = ["mass placement (diagnostic, NOT in the overall): %s" % d["verdict"]]
    if d["mass_offset"] is not None:
        out.append("  whole-subject centroid %+.3f of its own width from the reference's (positive = ours to the right)"
                   ", edges %s; %s" % (d["mass_offset"], d["mass_kind"], d["vertical"]))
    if d["n_shifted"]:
        out.append("  %d of %d bands are shifted as a whole (mean %.3f of width); mean absolute centroid offset over "
                   "all bands %.3f" % (d["n_shifted"], d["n"], d["mean_abs_shift"], d["mean_abs"]))
    else:
        out.append("  no band moved as a whole: every large centroid difference below is a width difference, not a "
                   "displacement (mean absolute centroid offset %.3f of width)" % d["mean_abs"])
    wb = [b for b in d["bands"] if b["band"] == d["worst_band"]][0]
    extra = ""
    if wb["kind"] == "wider":
        extra = "; that band is %.2f of frame width against the reference's %.2f, so it is extra mass, not a " \
                "displaced part" % (wb["width_ours"], wb["width_ref"])
    elif wb["kind"] == "narrower":
        extra = "; that band is %.2f of frame width against the reference's %.2f, so it is missing mass, not a " \
                "displaced part" % (wb["width_ours"], wb["width_ref"])
    elif wb["kind"] == "distribution":
        extra = "; that band covers the same ground (%.2f of frame width against %.2f) but its weight sits %.2f of " \
                "width further %s, so the mass inside it is distributed differently, not displaced" % (
                    wb["width_ours"], wb["width_ref"], abs(wb["offset"]), "right" if wb["offset"] > 0 else "left")
    elif wb["kind"] == "lopsided":
        extra = "; one edge of that band moved (left %+.2f, right %+.2f of width)" % (wb["dl"], wb["dr"])
    out.append("  worst band %d of %d: %+.3f of width (%s)%s"
               % (d["worst_band"], d["n"], d["worst_offset"], wb["kind"], extra))
    return out
