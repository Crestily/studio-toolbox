"""mark1: measure where a marking actually landed in a part's own (u, theta) space.

The caller asks for a region in parametric coordinates (a stripe, a bib, a ring). The renderer paints points. This
module reports the distance between the two in the SAME coordinates, so no reference image is involved: the ground
truth is the region that was asked for.

Two limits worth reading before the numbers.

A box big enough to hold a slanted stripe is also wide enough to hide a fat one. That is why an axis-aligned box was
never enough for a marking that follows a line or a curve: it under-reports in both directions at once, cutting paint at
one end while accepting a stripe of any width. Ask with a region that has the marking's own shape (Parallelogram for a
straight stripe, PredicateRegion for a curved one) and both readings mean something.

Precision is only as good as the region you ask with, so a low number now means either the marking is wrong or the
region is wrong, and the tool cannot tell you which. When a marking reads badly, first ask whether the region has the
marking's shape; only then treat the number as a statement about the marking.

Every number this module prints carries its unit. u is in u units, a fraction of the part's length (0..1). theta is
in RADIANS everywhere, because radians are the unit the regions are defined in, and the report's units line gives the
conversion constant; the two are never mixed in one report. When u_length and radius are supplied, every number also
carries its length in metres. When they are not, a number that would need a length is marked RAW rather than left for
the reader to guess, because a theta number read as degrees instead of radians is wrong by a factor of 57.

Paint that lands outside the region is not all one failure. Some of it is a soft edge, a deliberate ramp that fades
out over the last few vertices, whose tail any colour threshold puts outside. Some is solid paint in the wrong place.
Some is a second marking overlapping the same part. The report separates the three and gives the precision it would
have been counting solid paint only, so a deliberate gradient is not scored as the marking being too wide.

Three numbers, kept separate on purpose:
  placement  - where the middle of the marking ended up against where the middle was asked to be (du, dtheta).
  boundary   - how far the edge of the marking sits from the asked edge, and how ragged that edge is.
  coverage   - how much of the asked region got marked (recall) and how much of the marking is outside it (precision).

Empty cases are answers, not errors: a region that owns no vertices, or a marking that owns no vertices, is reported
with the reason and the nearest numbers, never a division by zero.
"""
import math

import numpy as np

__all__ = ["Region", "Parallelogram", "PredicateRegion", "measure", "colour_mask", "swept_tube",
           "report_lines", "circular_region"]

# Regions are CLOSED by default: a caller who asks for u 0.935 to 1.0 means to include the end cap that sits at
# exactly u 1.0. Half-open was the first version and it silently dropped that ring (precision 61% for a marking that
# covered the whole region). The bracket in every report says which convention was used.
EPS = 1e-6


class Region:
    """A marking region in (u, theta). u is the along-sweep coordinate, theta in radians, wrapping on 2*pi.

    u_range / theta_range are half-open [lo, hi). theta_range may wrap (lo > hi means it crosses the seam).
    A region with theta_range=None spans all angles (a ring); u_range=None spans all u."""

    def __init__(self, u_range=None, theta_range=None, name="", closed="both"):
        self.u_range = tuple(u_range) if u_range else None
        self.theta_range = tuple(theta_range) if theta_range else None
        self.name = name
        if closed not in ("both", "lo", "hi", "none"):
            raise ValueError("closed must be both, lo, hi or none")
        self.closed = closed
        if self.u_range and self.u_range[0] > self.u_range[1]:
            raise ValueError("u_range must be lo <= hi")
        if self.theta_range and self.theta_range[0] > self.theta_range[1] and (self.theta_range[1] + 2 * math.pi) < self.theta_range[0]:
            raise ValueError("theta_range must be lo <= hi or wrap by less than 2*pi")

    @property
    def wraps(self):
        return bool(self.theta_range) and self.theta_range[0] > self.theta_range[1]

    def contains(self, u, theta):
        u = np.asarray(u, float)
        t = np.mod(np.asarray(theta, float), 2 * math.pi)
        hi_closed = self.closed in ("both", "hi")
        lo_closed = self.closed in ("both", "lo")
        ok = np.ones(u.shape, bool)
        if self.u_range:
            lo, hi = self.u_range
            ok &= (u >= lo - EPS) if lo_closed else (u >= lo + EPS)
            ok &= (u <= hi + EPS) if hi_closed else (u < hi - EPS)
        if self.theta_range:
            lo, hi = self.theta_range
            lo = math.fmod(lo, 2 * math.pi) % (2 * math.pi)
            hi = math.fmod(hi, 2 * math.pi) % (2 * math.pi)
            # wrap is decided on the NORMALISED bounds: a caller who writes (-0.20, 0.20) means a patch straddling
            # theta zero, and its lower bound normalises to 6.08, above its upper bound.
            if lo > hi:
                ok &= (t >= lo - EPS) | (t <= hi + EPS)
            else:
                ok &= (t >= lo - EPS) & (t <= hi + EPS) if hi_closed else (t >= lo - EPS) & (t < hi - EPS)
        return ok

    def span_theta(self):
        """Width of the theta range in radians, measured the short way round when it wraps."""
        if not self.theta_range:
            return 2 * math.pi
        lo, hi = self.theta_range
        return (hi - lo + 2 * math.pi) % (2 * math.pi) or 2 * math.pi

    def centre(self):
        cu = None if not self.u_range else 0.5 * (self.u_range[0] + self.u_range[1])
        if not self.theta_range:
            ct = None
        else:
            lo, hi = self.theta_range
            if self.wraps:
                hi = hi + 2 * math.pi
            ct = 0.5 * (lo + hi)
        return cu, ct

    def describe(self):
        bits = []
        hc = "]" if self.closed in ("both", "hi") else ")"
        lc = "[" if self.closed in ("both", "lo") else "("
        if self.u_range:
            bits.append("u %s%.3f to %.3f%s" % (lc, self.u_range[0], self.u_range[1], hc))
        if self.theta_range:
            lo, hi = self.theta_range
            bits.append("theta %s%.2f to %.2f%s rad%s" % (lc, lo, hi, hc, " (wraps)" if self.wraps else ""))
        return (self.name + ": " if self.name else "") + ", ".join(bits)


class Parallelogram:
    """A slanted band in (u, theta): u = centre_u + slope * (theta - centre_theta), within +-half_width.

    An axis-aligned box is the wrong shape for a stripe that slants across the parameter space, and a box around a
    slanted stripe reads a low precision however perfect the marking is (the bike agent measured 30% at a +-0.15
    window, 91% at +-0.05 and 100% at +-0.02 for one stripe). This region has the stripe's own shape, so the same
    marking reads 100% at every window. half_theta optionally limits how far round the part it runs.
    """

    def __init__(self, centre_u, centre_theta, half_width, slope=0.0, half_theta=None, name=""):
        if half_width <= 0:
            raise ValueError("half_width must be positive")
        self.centre_u, self.centre_theta = float(centre_u), float(centre_theta)
        self.half_width, self.slope, self.half_theta = float(half_width), float(slope), half_theta
        self.name = name
        self.u_range = None
        self.theta_range = None
        self.closed = "both"

    @property
    def wraps(self):
        return True

    def _dtheta(self, theta):
        return np.mod(np.asarray(theta, float) - self.centre_theta + math.pi, 2 * math.pi) - math.pi

    def v(self, u, theta):
        """Coordinate across the stripe: 0 on the stripe's centre line, +-half_width at its edges."""
        return np.asarray(u, float) - self.centre_u - self.slope * self._dtheta(theta)

    def contains(self, u, theta):
        ok = np.abs(self.v(u, theta)) <= self.half_width + EPS
        if self.half_theta is not None:
            ok &= np.abs(self._dtheta(theta)) <= self.half_theta + EPS
        return ok

    def centre(self):
        return self.centre_u, self.centre_theta

    def span_theta(self):
        return (2 * self.half_theta) if self.half_theta else 2 * math.pi

    def boundary_spec(self, which, u, theta):
        if which != "u":
            return None
        key = np.mod(np.asarray(theta, float) - self.centre_theta, 2 * math.pi)
        span = self.span_theta()
        return dict(val=self.v(u, theta), key=key, span=span, t_lo=-self.half_width, t_hi=self.half_width,
                    frame="v = u - centre - slope*dtheta")

    def describe(self):
        s = "%su = %.3f + %.3f*(theta - %.2f), half width %.4f" % (
            (self.name + ": ") if self.name else "", self.centre_u, self.slope, self.centre_theta, self.half_width)
        if self.half_theta:
            s += ", theta within %.2f rad" % self.half_theta
        return s


class PredicateRegion:
    """A region given as a predicate on (u, theta), for markings that follow a curve.

    A slanted stripe is a parallelogram, but the bike agent's stripes move by 0.9*sin(2*phi) + 0.5*sin(5*phi + 11t),
    which no box and no parallelogram describes. Pass any callable that takes (u, theta) arrays and returns a bool
    array. Boundary error is then measured numerically: the region is rasterised, its boundary cells are found, and
    the marked points on the marking's own edge are measured against the distance to that boundary.
    """

    def __init__(self, pred, name="", centre=None, u_extent=None, theta_extent=(0.0, 2 * math.pi)):
        self.pred = pred
        self.name = name or "predicate region"
        self._centre = centre
        self.u_extent = u_extent
        self.theta_extent = theta_extent
        self.u_range = None
        self.theta_range = None
        self.closed = "both"

    @property
    def wraps(self):
        return True

    def contains(self, u, theta):
        return np.asarray(self.pred(np.asarray(u, float), np.asarray(theta, float)), bool)

    def centre(self):
        return (self._centre if self._centre else (None, None))

    def span_theta(self):
        return float(self.theta_extent[1] - self.theta_extent[0])

    def boundary_spec(self, which, u, theta):
        return None

    def describe(self):
        return self.name


def _numeric_boundary(region, marked, u, theta, nbins=None, u_length=None, radius=None, min_cells_across=3,
                     max_bins=800):
    """Distance from the marking's own edge to the region's edge, on a grid over the data.

    Chamfer distance (3-4) on the rasterised region boundary, sampled at the marked points that sit on the marking's
    edge. Reported in metres when u_length and radius are given, otherwise in a mixed unit and flagged as such."""
    u = np.asarray(u, float)
    t = np.mod(np.asarray(theta, float), 2 * math.pi)
    u_lo, u_hi = region.u_extent if region.u_extent else (float(u.min()), float(u.max()))
    t_lo, t_hi = region.theta_extent
    # The raster must put at least a few cells across the region's own narrow dimension, or the edge distance it
    # reports is cell resolution dressed up as a measurement. The narrow dimension is estimated as 2*area/perimeter
    # in cells, and the raster doubles until it is wide enough. If it still is not, the tool refuses and says so.
    n = nbins or 160
    tried = []
    while True:
        gu = np.linspace(u_lo, u_hi, n)
        gt = np.linspace(t_lo, t_hi, n)
        GU, GT = np.meshgrid(gu, gt, indexing="ij")
        R = region.contains(GU.ravel(), GT.ravel()).reshape(n, n)
        if not R.any():
            # no cell at all means the region is thinner than this raster: try a finer one before refusing
            if n * 2 <= max_bins:
                tried.append((n, 0.0))
                n *= 2
                continue
            return dict(status="refused", nbins=n, width_cells=0.0, tried=tried,
                        reason=("raster too coarse: the region contains no cell at all even at %d cells, so it is "
                                "thinner than the raster can resolve. Widen the extents, pass a larger numeric_bins, "
                                "or measure the stripe against a Parallelogram, which has an exact edge." % n))
        inner = R.copy()
        inner[1:-1, 1:-1] = R[1:-1, 1:-1] & R[:-2, 1:-1] & R[2:, 1:-1] & R[1:-1, :-2] & R[1:-1, 2:]
        edge = R & ~inner
        if not edge.any():
            return dict(status="refused", reason="the region fills the whole raster, so it has no boundary inside it",
                        nbins=n)
        # Width across the region's narrow axis, in cells: area divided by the length along its longer axis. The
        # 2*area/perimeter estimate saturates at 2 for a stripe thinner than the erosion, which is exactly the case
        # this check exists for.
        rows = int(R.any(1).sum())
        cols = int(R.any(0).sum())
        width_cells = float(R.sum()) / max(1, max(rows, cols))
        tried.append((n, round(width_cells, 2)))
        if width_cells >= min_cells_across or n * 2 > max_bins:
            break
        n *= 2
    if width_cells < min_cells_across:
        return dict(status="refused", nbins=n, width_cells=float(width_cells),
                    reason=("raster too coarse: the region is only %.1f cells across at %d cells, and the tool will "
                            "not report an edge distance at cell resolution. Widen the extents, pass a larger "
                            "numeric_bins, or measure the stripe against a Parallelogram, which has an exact edge."
                            % (width_cells, n)), tried=tried)
    nbins = n
    INF = 1e9
    d = np.where(edge, 0.0, INF)
    su = (u_hi - u_lo) / (nbins - 1) * (u_length or 1.0)
    st = (t_hi - t_lo) / (nbins - 1) * (radius or 1.0)
    for _ in range(2):
        for i in range(nbins):
            for j in range(nbins):
                v = d[i, j]
                if i > 0:
                    v = min(v, d[i - 1, j] + su)
                if j > 0:
                    v = min(v, d[i, j - 1] + st)
                if i > 0 and j > 0:
                    v = min(v, d[i - 1, j - 1] + math.hypot(su, st))
                if i > 0 and j < nbins - 1:
                    v = min(v, d[i - 1, j + 1] + math.hypot(su, st))
                d[i, j] = v
        for i in range(nbins - 1, -1, -1):
            for j in range(nbins - 1, -1, -1):
                v = d[i, j]
                if i < nbins - 1:
                    v = min(v, d[i + 1, j] + su)
                if j < nbins - 1:
                    v = min(v, d[i, j + 1] + st)
                if i < nbins - 1 and j < nbins - 1:
                    v = min(v, d[i + 1, j + 1] + math.hypot(su, st))
                if i < nbins - 1 and j > 0:
                    v = min(v, d[i + 1, j - 1] + math.hypot(su, st))
                d[i, j] = v
    # marked points on the marking's own edge: their grid cell has a neighbour that is not marked
    M = np.zeros((nbins, nbins), bool)
    iu = np.clip(((u - u_lo) / max(1e-12, u_hi - u_lo) * (nbins - 1)).astype(int), 0, nbins - 1)
    it = np.clip(((t - t_lo) / max(1e-12, t_hi - t_lo) * (nbins - 1)).astype(int), 0, nbins - 1)
    M[iu[marked], it[marked]] = True
    edge_m = M & ~(np.roll(M, 1, 0) & np.roll(M, -1, 0) & np.roll(M, 1, 1) & np.roll(M, -1, 1))
    if not edge_m.any():
        return dict(status="refused", nbins=int(nbins), width_cells=float(width_cells),
                    reason=("the marking is thinner than the raster: no marked point lands on a cell of the region at "
                            "%d cells, so its edge cannot be located. Raise numeric_bins, or pass the marking's own "
                            "region." % int(nbins)))
    dist = d[edge_m]
    dist = dist[dist < INF]
    if dist.size == 0:
        return dict(status="refused", nbins=int(nbins), width_cells=float(width_cells),
                    reason="the marking's edge sits on the region's edge everywhere, so there is no distance to measure")
    return dict(mean=float(dist.mean()), p95=float(np.percentile(dist, 95)), max=float(dist.max()),
                unit=("metres (u scaled by u_length, theta by radius)"
                      if (u_length and radius) else
                      "RAW: u units and radians added together, which is not a length. Supply u_length and radius "
                      "for metres"),
                n_points=int(dist.size), nbins=int(nbins), width_cells=float(width_cells))


def colour_mask(colour, mark_colour, tol=0.06, space="lab"):
    """Which points carry the marking colour. Returns a bool array.

    space='rgb' compares in linear RGB with a Euclidean tolerance. space='lab' converts to a rough CIELAB and compares
    in units of dE (tol then means dE, 0.06 rgb is about 6 dE). Nothing here knows what the part is."""
    c = np.asarray(colour, float)
    if c.ndim != 2 or c.shape[1] < 3:
        raise ValueError("colour must be (n, 3+)")
    c = c[:, :3]
    if c.max() > 1.5:
        c = c / 255.0
    m = np.asarray(mark_colour, float)
    if m.max() > 1.5:
        m = m / 255.0
    if space == "rgb":
        return np.sqrt(((c - m[:3]) ** 2).sum(1)) <= tol
    return _dE(c, m[:3]) <= (tol * 100.0)


def _lab(rgb):
    rgb = np.clip(rgb, 0, 1)
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = lin @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, xyz ** (1 / 3), 7.787 * xyz + 16 / 116)
    L = 116 * f[:, 1] - 16
    a = 500 * (f[:, 0] - f[:, 1])
    b = 200 * (f[:, 1] - f[:, 2])
    return np.stack([L, a, b], 1)


def _dE(c, m):
    A, B = _lab(c), _lab(np.atleast_2d(m))
    return np.sqrt(((A - B) ** 2).sum(1))


def _circ_mean(t):
    t = np.asarray(t, float)
    return math.atan2(np.sin(t).mean(), np.cos(t).mean())


def _circ_delta(a, b):
    d = (a - b + math.pi) % (2 * math.pi) - math.pi
    return d


def _arc_extent(theta, base=0.0):
    """Smallest arc containing every theta, in the frame rotated by -base. Handles wrap and negative input."""
    k = np.sort(np.mod(np.asarray(theta, float) - base, 2 * math.pi))
    if k.size < 2:
        return 0.0
    gaps = np.diff(np.concatenate([k, [k[0] + 2 * math.pi]]))
    return float(2 * math.pi - gaps.max())


def _boundary_from_spec(marked, spec, nbins=64):
    """Boundary metrics from a region that supplies its own edge coordinate (a parallelogram, for a slanted stripe)."""
    val, key, span = spec["val"], spec["key"], spec["span"]
    idx = np.clip(np.floor(key / span * nbins).astype(int), 0, nbins - 1)
    out = {}
    for tag, fn, target in (("lo", np.min, spec["t_lo"]), ("hi", np.max, spec["t_hi"])):
        curve = np.full(nbins, np.nan)
        for b in range(nbins):
            sel = marked & (idx == b)
            if sel.any():
                curve[b] = fn(val[sel])
        got = ~np.isnan(curve)
        if got.sum() == 0:
            out[tag] = None
            continue
        err = curve[got] - target
        second = np.abs(np.diff(curve[got], 2)) if got.sum() >= 3 else np.array([0.0])
        out[tag] = dict(rms=float(np.sqrt((err ** 2).mean())), bias=float(err.mean()), spread=float(err.std()),
                        jaggedness=float(second.mean()), covered=float(got.mean()), n_bins=int(got.sum()),
                        frame=spec.get("frame", "region frame"), curve=curve)
    return out


def _boundary(marked, u, theta, region, nbins=64, which="u"):
    """Per-bin edge of the marked set against the asked edge, measured in the region's OWN frame.

    which='u': bins along theta, edge = the along-sweep edge of the marking (a band's two long edges).
    which='theta': bins along u, edge = the angular edge (a patch's two short edges). The angular axis is measured
    from the asked region's own lower edge, so a marking that crosses theta zero, or theta supplied in [-pi, pi],
    gives the same numbers as one that does not: 0 means the asked edge, not the world zero.

    Returns {lo: {...}, hi: {...}} with rms (= bias plus spread), jaggedness (mean |second difference| of the edge
    curve, i.e. high-frequency raggedness), covered (fraction of bins that reached the edge), n_bins, curve.
    """
    if which == "u":
        # long edges: bin along the angular axis, measure the along-sweep edge
        if not region.u_range:
            return None
        val = np.asarray(u, float)
        key = np.mod(np.asarray(theta, float), 2 * math.pi)
        span = 2 * math.pi
        t_lo, t_hi = region.u_range
    else:
        # short edges: bin along u, measure the angular edge in the region's own rotated frame
        if not region.theta_range:
            return None
        base = region.theta_range[0]
        val = np.mod(np.asarray(theta, float) - base, 2 * math.pi)
        uu = np.asarray(u, float)
        u_lo = region.u_range[0] if region.u_range else float(uu.min())
        u_hi = region.u_range[1] if region.u_range else float(uu.max())
        span = max(1e-12, u_hi - u_lo)
        key = uu - u_lo
        t_lo, t_hi = 0.0, region.span_theta()
    idx = np.clip(np.floor(key / span * nbins).astype(int), 0, nbins - 1)
    out = {}
    for tag, fn, target in (("lo", np.min, t_lo), ("hi", np.max, t_hi)):
        curve = np.full(nbins, np.nan)
        for b in range(nbins):
            sel = marked & (idx == b)
            if sel.any():
                curve[b] = fn(val[sel])
        got = ~np.isnan(curve)
        if got.sum() == 0:
            out[tag] = None
            continue
        err = curve[got] - target
        second = np.abs(np.diff(curve[got], 2)) if got.sum() >= 3 else np.array([0.0])
        out[tag] = dict(rms=float(np.sqrt((err ** 2).mean())), bias=float(err.mean()), spread=float(err.std()),
                        jaggedness=float(second.mean()), covered=float(got.mean()), n_bins=int(got.sum()),
                        frame="theta measured from the asked lower edge" if which == "theta" else "u",
                        curve=curve)
    return out


def measure(u, theta, colour, region, mark_colour, tol=0.06, space="lab", nbins=64, radius=None, marked=None,
            u_length=None, weights=None, alpha=None, weight_thr=0.5, numeric_bins=160):
    """Where did the marking land?

    u, theta: per-point parametric coordinates (theta in radians). colour: per-point RGB. region: Region.
    marked: optional precomputed bool array (else computed from mark_colour).
    radius: optional; the part's radius, so an angular offset becomes a length (r * dtheta).
    weights: optional; the marking part's blend weight at each point (0..1). With it the report carries coverage
    measured BY WEIGHT as well as by argmax, because a stripe painted at half strength across a seam reads as a
    placement failure under argmax counting and as full coverage under weights.
    alpha: optional; the marking's painted strength per point (default 1 where the colour rule says marked, else 0).
    weight_thr: the argmax threshold (default 0.5): a point counts as belonging to the marking's part above it.
    numeric_bins: raster size for the boundary of a PredicateRegion (default 160); raise it for a stripe narrower
    than about one cell.
    u_length: optional; the part's length in the same units as radius, so u as a path FRACTION becomes a length
    (u * u_length). Without it a region that is round in (u, theta) is a different shape on every part: with
    u_length 4 and radius 0.5, equal u and theta widths are 8 times longer along the part than round it, which is the
    tall-oval eye. With both scales supplied the report carries metres and a roundness number.

    Returns a dict; see report_lines for the human version. Never divides by zero.
    """
    u = np.asarray(u, float).ravel()
    theta = np.asarray(theta, float).ravel()
    if u.shape != theta.shape:
        raise ValueError("u and theta must have the same length")
    n = u.size
    if marked is None:
        marked = colour_mask(colour, mark_colour, tol=tol, space=space)
    marked = np.asarray(marked, bool).ravel()
    asked = region.contains(u, theta)
    n_asked = int(asked.sum())
    n_marked = int(marked.sum())
    both = int((asked & marked).sum())
    res = dict(region=region.describe(), n_points=int(n), n_asked=n_asked, n_marked=n_marked, n_in_both=both,
               precision=None, recall=None, placement=None, boundary=None, shape=None, status="ok", notes=[],
               radius=radius, u_length=u_length)

    # empty cases first: they are answers
    if n_asked == 0:
        res["status"] = "asked region owns zero vertices"
        res["notes"].append("no point of this mesh is inside the asked region, so nothing can be measured; the region "
                            "is outside the part's parameter range or between two rings")
        if n_marked:
            res["notes"].append("marked points exist but all sit outside the region: u %.3f to %.3f, theta %.2f to %.2f"
                                % (u[marked].min(), u[marked].max(), np.mod(theta[marked], 2 * math.pi).min(),
                                   np.mod(theta[marked], 2 * math.pi).max()))
        return res
    if n_marked == 0:
        cu, ct = region.centre()
        du = (u[asked].mean() - cu) if cu is not None else None
        res["status"] = "no point carries the marking colour"
        res["notes"].append("nothing was painted, so the marking owns zero vertices; nearest u to the region %.3f"
                            % float(np.abs(u - (cu if cu is not None else u.mean())).min()))
        if du is not None:
            res["placement"] = dict(du=float(du), dtheta=None, dist=None)
        return res

    full_theta = _covers_full_span(theta[marked]) if n_marked else False
    res["precision"] = both / n_marked
    res["recall"] = both / n_asked
    if colour is not None:
        _sp = _spill(colour, marked, asked, mark_colour)
        if _sp is not None:
            res["spill"] = _sp
    # name the two one-sided cases, because they are routinely misread as each other: precision counts PAINT that
    # landed outside the region (the marking is too wide), recall counts REGION that got no paint (the marking is too
    # narrow or short). Neither is a property of the measurement window.
    if res["precision"] < 0.85 and res["recall"] > 0.90:
        res["notes"].append("the marking is WIDER than the asked region: %.0f%% of the paint landed outside it, while "
                            "the region itself is fully painted. This is the marking's extent, not the window it was "
                            "measured in." % (100 * (1 - res["precision"])))
    if res["recall"] < 0.85 and res["precision"] > 0.90:
        res["notes"].append("the marking sits inside the asked region but covers only %.0f%% of it: the region is "
                            "larger than the marking." % (100 * res["recall"]))

    # coverage two ways: argmax (the part wins the vertex or it does not) and by weight (sum of W * alpha over sum of W).
    # They answer different questions, so both are reported and a large gap is named.
    w = np.ones(n) if weights is None else np.clip(np.asarray(weights, float).ravel(), 0.0, 1.0)
    a = marked.astype(float) if alpha is None else np.clip(np.asarray(alpha, float).ravel(), 0.0, 1.0)
    if w.shape != u.shape or a.shape != u.shape:
        raise ValueError("weights and alpha must match u")
    win = w >= weight_thr
    cov = dict(weight_thr=weight_thr, weights_supplied=weights is not None, alpha_supplied=alpha is not None)
    # argmax reading: how much of the ASKED REGION is both painted and owned by the marking's part. A vertex the
    # neighbouring part won does not count, however much paint it carries, which is exactly the seam blind spot.
    cov["argmax"] = float(((a > 0) & win)[asked].sum() / max(1, int(asked.sum())))
    cov["by_weight"] = (float((w[asked] * a[asked]).sum() / max(1e-12, w[asked].sum())))
    sel = a > 0
    cov["precision_by_weight"] = (float((w[sel] * a[sel] * asked[sel]).sum() / max(1e-12, (w[sel] * a[sel]).sum()))
                                 if sel.any() else None)
    cov["mean_alpha_in_region"] = float(a[asked].mean())
    if cov["argmax"] is not None and cov["by_weight"] is not None:
        gap = cov["by_weight"] - cov["argmax"]
        cov["gap"] = float(gap)
        if gap > 0.15:
            cov["note"] = ("weighted coverage %.0f%% against argmax %.0f%%: the marking is painting across a part "
                           "seam at partial weight, not landing in the wrong place"
                           % (100 * cov["by_weight"], 100 * cov["argmax"]))
    res["coverage"] = cov

    cu, ct = region.centre()
    mu = float(u[marked].mean())
    mt = _circ_mean(theta[marked])
    du = (mu - cu) if cu is not None else None
    dt = _circ_delta(mt, ct) if (ct is not None and not full_theta) else None
    # One distance, in one unit. Adding a u fraction to a length is not a length, so with both scales supplied the
    # distance is computed in metres; with neither it is RAW; with only one it stays on that axis.
    du_m = du * u_length if (du is not None and u_length) else None
    dt_m = dt * radius if (dt is not None and radius) else None
    dist = None
    dist_m = None
    dist_raw = False
    if du_m is not None and dt_m is not None:
        dist_m = math.hypot(du_m, dt_m)
        dist = dist_m / u_length
    elif du_m is not None:
        dist_m = abs(du_m)
        dist = abs(du)
    elif dt_m is not None:
        dist_m = abs(dt_m)
        dist = abs(dt)
    elif du is not None and dt is not None:
        dist = math.hypot(du, dt)
        dist_raw = True
    elif du is not None:
        dist = abs(du)
    elif dt is not None:
        dist = abs(dt)
        dist_raw = True
    res["placement"] = dict(du=du, dtheta=dt, dist=dist, du_m=du_m, dtheta_m=dt_m, dist_m=dist_m,
                            dist_raw=dist_raw,
                            mean_u=mu, mean_theta=mt, asked_u=cu, asked_theta=ct,
                            u_min=float(u[marked].min()), u_max=float(u[marked].max()),
                            theta_min=float(np.mod(theta[marked], 2 * math.pi).min()),
                            theta_max=float(np.mod(theta[marked], 2 * math.pi).max()))

    # shape: is the marking the shape that was asked for, in physical units? Only meaningful with both scales.
    if u_length and radius and (region.u_range or region.theta_range):
        aw_u = (region.u_range[1] - region.u_range[0]) * u_length if region.u_range else None
        aw_t = region.span_theta() * radius if region.theta_range else None
        mu_u = (float(u[marked].max()) - float(u[marked].min())) * u_length
        mu_t = _arc_extent(theta[marked], region.theta_range[0] if region.theta_range else 0.0) * radius
        asked_aspect = (aw_u / aw_t) if (aw_u and aw_t) else None
        actual_aspect = (mu_u / mu_t) if mu_t else None
        res["shape"] = dict(asked_width_u_m=aw_u, asked_width_theta_m=aw_t, actual_width_u_m=mu_u,
                            actual_width_theta_m=mu_t, asked_aspect=asked_aspect, actual_aspect=actual_aspect,
                            aspect_ratio=(actual_aspect / asked_aspect) if (asked_aspect and actual_aspect) else None,
                            roundness=(min(asked_aspect, actual_aspect) / max(asked_aspect, actual_aspect))
                            if (asked_aspect and actual_aspect) else None)

    b = {}
    if both == 0:
        # a boundary error needs the marking to be somewhere near the region; with nothing in range the placement
        # number is the whole story and an "edge distance" here would read as roughness when it is displacement.
        res["boundary"] = {}
        res["notes"].append("boundary not measured: the marking shares no point with the asked region")
        res["status"] = "marking lands entirely outside the asked region"
        res["notes"].append("asked for %s; the marking occupies u %.3f to %.3f, theta %.2f to %.2f, and owns zero "
                            "points in range" % (region.describe(),
                                                 res["placement"]["u_min"], res["placement"]["u_max"],
                                                 res["placement"]["theta_min"], res["placement"]["theta_max"]))
        return res
    spec = region.boundary_spec("u", u, theta) if hasattr(region, "boundary_spec") else None
    if spec is not None:
        b["u"] = _boundary_from_spec(marked, spec, nbins=nbins)
    elif region.u_range:
        b["u"] = _boundary(marked, u, theta, region, nbins=nbins, which="u")
    if region.theta_range and not full_theta:
        b["theta"] = _boundary(marked, u, theta, region, nbins=nbins, which="theta")
    if full_theta and region.theta_range:
        res["notes"].append("the marking covers the whole angular span, so it has no theta edge and no meaningful mean "
                            "angle: the theta boundary and dtheta are left out rather than printed as arithmetic on a "
                            "wrap")
    if not b and isinstance(region, PredicateRegion):
        nb = _numeric_boundary(region, marked, u, theta, nbins=numeric_bins, u_length=u_length, radius=radius)
        if nb:
            b["numeric"] = nb
    res["boundary"] = {k: v for k, v in b.items() if v}

    if both == 0:
        res["status"] = "marking lands entirely outside the asked region"
        res["notes"].append("asked for %s; the marking occupies u %.3f to %.3f, theta %.2f to %.2f, and owns zero "
                            "points in range" % (region.describe(),
                                                 res["placement"]["u_min"], res["placement"]["u_max"],
                                                 res["placement"]["theta_min"], res["placement"]["theta_max"]))
    return res


def _covers_full_span(theta, thresh=1.9 * math.pi):
    """True when the angles wrap the whole circle, so there is no edge on that axis and no meaningful mean angle.

    A stripe painted all the way round a flank has no theta edge: the boundary bins and the circular mean are then
    arithmetic on a wrap, not a measurement, and printing them invites exactly the misreading this guard prevents."""
    t = np.sort(np.mod(np.asarray(theta, float), 2 * math.pi))
    if t.size < 3:
        return False
    gaps = np.diff(np.concatenate([t, [t[0] + 2 * math.pi]]))
    return float(2 * math.pi - gaps.max()) >= thresh


def _spill(colour, marked, asked, mark_colour, solid_from=0.85, base_to=0.15, off_line=0.35):
    """Split the paint that landed OUTSIDE the asked region into solid marking, a soft ramp, and a third colour.

    A soft edge is a legitimate authoring choice: the paint fades out over the last few vertices, and any colour
    threshold puts the tail of that fade outside the region. Folding that into precision punishes the author for the
    gradient and makes the number mean two different things at once. Paint strength is measured per point: how far the
    colour has travelled from the part's own colour toward the mark colour (0 = part, 1 = mark). Points well off that
    line belong to neither colour, which is what a second marking overlapping the same part looks like."""
    c = np.asarray(colour, float)
    if c.ndim != 2 or c.shape[1] < 3:
        return None
    c = c[:, :3]
    marked = np.asarray(marked, bool)
    asked = np.asarray(asked, bool)
    sel = marked & ~asked
    d = dict(n_outside=int(sel.sum()), solid=0, ramp=0, other=0, mean_ramp=None, precision_solid=None,
             solid_from=solid_from, base_to=base_to)
    if not sel.any():
        return d
    base_pts = (~marked) & asked
    if int(base_pts.sum()) < 3:
        base_pts = ~marked
    if not base_pts.any():
        return d
    base = c[base_pts].mean(0)
    m = np.asarray(mark_colour, float)[:3]
    ax = m - base
    nrm = float(ax @ ax)
    if nrm <= 1e-12:
        return d
    cc = c[sel]
    t = np.clip(((cc - base) @ ax) / nrm, 0.0, 1.0)
    off = np.linalg.norm(cc - (base + np.outer(t, ax)), axis=1) / math.sqrt(nrm)
    third = off > off_line
    rest = ~third
    d["other"] = int(third.sum())
    d["solid"] = int((rest & (t >= solid_from)).sum())
    ramp = rest & (t > base_to) & (t < solid_from)
    d["ramp"] = int(ramp.sum())
    if ramp.any():
        d["mean_ramp"] = float(t[ramp].mean())
    denom = int(marked.sum()) - d["ramp"]
    if denom > 0:
        d["precision_solid"] = int((marked & asked).sum()) / denom
    return d


def _num(v, unit, scale=None, signed=False, nd=4):
    """One number with its unit, plus the same number in metres when a scale makes that possible."""
    if v is None:
        return "n/a"
    out = (("%+.*f" if signed else "%.*f") % (nd, v)) + " " + unit
    if scale:
        out += " (" + (("%+.*f" if signed else "%.*f") % (nd, v * scale)) + " m)"
    return out


def _units_line(r):
    su, st = r.get("u_length"), r.get("radius")
    line = ("units: u in u units (a fraction of the part's length, 0..1); theta in radians (x57.30 for degrees); "
            "percentages are shares of points")
    if su and st:
        line += ("; numbers are also given in metres wherever a length can be formed (u x %.6g, theta x %.6g)"
                 % (su, st))
    else:
        line += ("; no u_length/radius was supplied, so nothing below converts to a length: numbers that would need "
                 "one are marked RAW")
    return line


def report_lines(r, unit="u"):
    """Plain sentences, so the answer can be pasted into a report without interpretation.

    Every number carries its unit. theta is ALWAYS radians, the same unit the regions are defined in, and the units
    line gives the conversion constant, so a report cannot be misread as degrees by a factor of 57."""
    su, st = r.get("u_length"), r.get("radius")
    out = ["%s   [%d points, %d asked, %d marked, %d in both]" % (r["region"], r["n_points"], r["n_asked"],
                                                                 r["n_marked"], r["n_in_both"]),
           _units_line(r)]
    if r["status"] != "ok":
        out.append("STATUS: " + r["status"])
    if r["precision"] is not None:
        out.append("coverage: precision %.0f%% of the marking is inside the asked region, recall %.0f%% of the asked "
                   "region is marked" % (100 * r["precision"], 100 * r["recall"]))
    cv = r.get("coverage")
    if cv:
        out.append("coverage two ways: argmax %.0f%%, by weight %.0f%%%s"
                   % (100 * (cv["argmax"] or 0.0), 100 * (cv["by_weight"] or 0.0),
                      "" if cv.get("weights_supplied") else "  (no weights supplied: the two are the same question)"))
        if cv.get("note"):
            out.append("note: " + cv["note"])
    sp = r.get("spill")
    if sp and sp.get("n_outside"):
        bits = []
        if sp["solid"]:
            bits.append("%d solid marking (paint strength >= %.2f, so genuinely outside the region)"
                        % (sp["solid"], sp["solid_from"]))
        if sp["ramp"]:
            bits.append("%d a soft ramp (mean strength %.2f: the tail of a deliberate soft edge)"
                        % (sp["ramp"], sp["mean_ramp"] or 0.0))
        if sp["other"]:
            bits.append("%d a third colour (another marking overlapping this part)" % sp["other"])
        out.append("outside the region: %d marked points; %s" % (sp["n_outside"], ", ".join(bits)))
        if sp["ramp"] and sp.get("precision_solid") is not None and r["precision"] is not None:
            out.append("  counting only solid paint, precision would be %.0f%% instead of %.0f%%: the gap is the soft "
                       "edge, which is how the marking was painted, not the marking being too wide"
                       % (100 * sp["precision_solid"], 100 * r["precision"]))
    p = r.get("placement")
    if p:
        bits = []
        if p["du"] is not None:
            bits.append("du " + _num(p["du"], "u", su, signed=True))
        if p["dtheta"] is not None:
            bits.append("dtheta " + _num(p["dtheta"], "rad", st, signed=True))
        if p.get("dist_m") is not None:
            bits.append("distance " + _num(p["dist_m"], "m"))
        elif p["dist"] is not None:
            if p.get("dist_raw"):
                bits.append("distance " + _num(p["dist"], "RAW (u and rad together)"))
            elif p["du"] is not None:
                bits.append("distance " + _num(p["dist"], "u", su))
            else:
                bits.append("distance " + _num(p["dist"], "rad", st))
        out.append("placement: " + ", ".join(bits))
    for which, v in (r.get("boundary") or {}).items():
        if which == "numeric":
            if v.get("status") == "refused":
                out.append("boundary NOT measured: " + v["reason"])
            else:
                uu = "m" if (su and st) else "RAW"
                out.append("boundary (numeric, region given as a predicate, %d cells across the region): the "
                           "marking's edge sits %s from the asked edge on average, %s at the 95th percentile, %s at "
                           "worst  [%s]" % (v.get("nbins", 0), _num(v["mean"], uu), _num(v["p95"], uu),
                                             _num(v["max"], uu), v["unit"]))
            continue
        uu = "u" if which == "u" else "rad"
        sc = su if which == "u" else st
        for tag in ("lo", "hi"):
            e = v.get(tag)
            if not e:
                continue
            out.append("boundary (%s edge %s): rms %s = bias %s plus spread %s, jaggedness %s, %d of %d bins reached"
                       % (which, tag, _num(e["rms"], uu, sc), _num(e["bias"], uu, sc, signed=True),
                          _num(e["spread"], uu, sc), _num(e["jaggedness"], uu, sc), e["n_bins"], 64))
    sh = r.get("shape")
    if sh and sh.get("asked_aspect"):
        out.append("shape: asked %.2f x longer along the part than round it, got %.2f, roundness %.2f (ratios, no unit)"
                   % (sh["asked_aspect"], sh["actual_aspect"] or float("nan"), sh["roundness"] or float("nan")))
    for note in r.get("notes", []):
        out.append("note: " + note)
    return out


def circular_region(centre_u, centre_theta, diameter, u_length, radius, name=""):
    """The (u, theta) rectangle that is a CIRCLE of the given diameter on a part of this length and radius.

    This is the answer to "the eye came out as a tall oval": ask in metres, not in fractions. A circle needs a wider
    theta span than u span whenever the part is long and thin."""
    if diameter <= 0 or u_length <= 0 or radius <= 0:
        raise ValueError("diameter, u_length and radius must be positive")
    du = 0.5 * diameter / u_length
    dt = 0.5 * diameter / radius
    return Region((centre_u - du, centre_u + du), (centre_theta - dt, centre_theta + dt),
                  name=name or "circle d=%.3g m" % diameter)


def swept_tube(nu=60, nt=48, radius=1.0, length=1.0):
    """A synthetic swept tube with exact (u, theta): u is the axial fraction, theta the angle. Ground truth for tests.

    Returns dict(u, theta, pos, n). pos is on the tube surface, so a physical radius is known."""
    us = (np.arange(nu) + 0.5) / nu
    ts = (np.arange(nt) + 0.5) * (2 * math.pi / nt)
    U, T = np.meshgrid(us, ts, indexing="ij")
    u = U.ravel()
    theta = T.ravel()
    pos = np.stack([radius * np.cos(theta), radius * np.sin(theta), u * length], 1)
    return dict(u=u, theta=theta, pos=pos, n=u.size, radius=radius, length=length)
