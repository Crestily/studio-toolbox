"""mark1: measure where a marking actually landed in a part's own (u, theta) space.

The caller asks for a region in parametric coordinates (a stripe, a bib, a ring). The renderer paints points. This
module reports the distance between the two in the SAME coordinates, so no reference image is involved: the ground
truth is the region that was asked for.

Three numbers, kept separate on purpose:
  placement  - where the middle of the marking ended up against where the middle was asked to be (du, dtheta).
  boundary   - how far the edge of the marking sits from the asked edge, and how ragged that edge is.
  coverage   - how much of the asked region got marked (recall) and how much of the marking is outside it (precision).

Empty cases are answers, not errors: a region that owns no vertices, or a marking that owns no vertices, is reported
with the reason and the nearest numbers, never a division by zero.
"""
import math

import numpy as np

__all__ = ["Region", "measure", "colour_mask", "swept_tube", "report_lines"]


class Region:
    """A marking region in (u, theta). u is the along-sweep coordinate, theta in radians, wrapping on 2*pi.

    u_range / theta_range are half-open [lo, hi). theta_range may wrap (lo > hi means it crosses the seam).
    A region with theta_range=None spans all angles (a ring); u_range=None spans all u."""

    def __init__(self, u_range=None, theta_range=None, name=""):
        self.u_range = tuple(u_range) if u_range else None
        self.theta_range = tuple(theta_range) if theta_range else None
        self.name = name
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
        ok = np.ones(u.shape, bool)
        if self.u_range:
            ok &= (u >= self.u_range[0]) & (u < self.u_range[1])
        if self.theta_range:
            lo, hi = self.theta_range
            lo = math.fmod(lo, 2 * math.pi) % (2 * math.pi)
            hi = math.fmod(hi, 2 * math.pi) % (2 * math.pi)
            if self.wraps:
                ok &= (t >= lo) | (t < hi)
            else:
                ok &= (t >= lo) & (t < hi)
        return ok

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
        if self.u_range:
            bits.append("u %.3f to %.3f" % self.u_range)
        if self.theta_range:
            lo, hi = self.theta_range
            bits.append("theta %.2f to %.2f rad%s" % (lo, hi, " (wraps)" if self.wraps else ""))
        return (self.name + ": " if self.name else "") + ", ".join(bits)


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


def _boundary(marked, u, theta, region, nbins=64, which="u"):
    """Per-bin edge of the marked set against the asked edge.

    which='u': bins along theta, edge = min or max u of the marked points (a band's two long edges).
    which='theta': bins along u, edge = min or max theta (a patch's two short edges).
    Returns dict with rms (same units as the binned coordinate), jaggedness (mean |second difference| of the edge
    curve), covered (fraction of bins with a marked point), n_bins.
    """
    if which == "u":
        key, edges = theta, (region.u_range or (None, None))
    else:
        key, edges = u, (region.theta_range or (None, None))
    if not edges or edges[0] is None or edges[1] is None:
        return None
    lo, hi = edges
    if which == "theta" and region.wraps:
        hi = hi + 2 * math.pi
    k = np.mod(np.asarray(key, float), 2 * math.pi) if which == "u" else np.asarray(key, float)
    span = (2 * math.pi) if which == "u" else (hi - lo)
    if which == "u":
        base = 0.0
    else:
        base = lo
    idx = np.floor(((k - base) % (2 * math.pi if which == "u" else 1e9)) / span * nbins).astype(int)
    if which == "theta":
        idx = np.floor((k - base) / span * nbins).astype(int)
    idx = np.clip(idx, 0, nbins - 1)
    val = np.asarray(u if which == "u" else theta, float)
    out = {}
    for tag, fn in (("lo", np.min), ("hi", np.max)):
        curve = np.full(nbins, np.nan)
        for b in range(nbins):
            sel = marked & (idx == b)
            if sel.any():
                curve[b] = fn(val[sel])
        got = ~np.isnan(curve)
        if got.sum() == 0:
            out[tag] = None
            continue
        target = lo if tag == "lo" else hi
        err = curve[got] - target
        second = np.abs(np.diff(curve[got], 2)) if got.sum() >= 3 else np.array([0.0])
        # rms mixes a uniform shift with roughness; bias is the shift, spread is the roughness, so a marking that is
        # in the right place with a ragged edge (bias 0, spread large) reads differently from one that is displaced.
        out[tag] = dict(rms=float(np.sqrt((err ** 2).mean())), bias=float(err.mean()), spread=float(err.std()),
                        jaggedness=float(second.mean()), covered=float(got.mean()), n_bins=int(got.sum()),
                        curve=curve)
    return out


def measure(u, theta, colour, region, mark_colour, tol=0.06, space="lab", nbins=64, radius=None, marked=None):
    """Where did the marking land?

    u, theta: per-point parametric coordinates (theta in radians). colour: per-point RGB. region: Region.
    marked: optional precomputed bool array (else computed from mark_colour).
    radius: optional; if given, angular offsets are also converted to length (r * dtheta) and combined with du.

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
               precision=None, recall=None, placement=None, boundary=None, status="ok", notes=[], radius=radius)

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

    res["precision"] = both / n_marked
    res["recall"] = both / n_asked

    cu, ct = region.centre()
    mu = float(u[marked].mean())
    mt = _circ_mean(theta[marked])
    du = (mu - cu) if cu is not None else None
    dt = _circ_delta(mt, ct) if ct is not None else None
    dist = None
    if du is not None and dt is not None:
        dist = math.hypot(du, (radius * dt) if radius else dt)
    elif du is not None:
        dist = abs(du)
    elif dt is not None:
        dist = abs(radius * dt) if radius else abs(dt)
    res["placement"] = dict(du=du, dtheta=dt, dist=dist, mean_u=mu, mean_theta=mt, asked_u=cu, asked_theta=ct,
                            u_min=float(u[marked].min()), u_max=float(u[marked].max()),
                            theta_min=float(np.mod(theta[marked], 2 * math.pi).min()),
                            theta_max=float(np.mod(theta[marked], 2 * math.pi).max()))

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
    if region.u_range:
        b["u"] = _boundary(marked, u, theta, region, nbins=nbins, which="u")
    if region.theta_range:
        b["theta"] = _boundary(marked, u, theta, region, nbins=nbins, which="theta")
    res["boundary"] = {k: v for k, v in b.items() if v}

    if both == 0:
        res["status"] = "marking lands entirely outside the asked region"
        res["notes"].append("asked for %s; the marking occupies u %.3f to %.3f, theta %.2f to %.2f, and owns zero "
                            "points in range" % (region.describe(),
                                                 res["placement"]["u_min"], res["placement"]["u_max"],
                                                 res["placement"]["theta_min"], res["placement"]["theta_max"]))
    return res


def report_lines(r, unit="u"):
    """Plain sentences, so the answer can be pasted into a report without interpretation."""
    out = ["%s   [%d points, %d asked, %d marked, %d in both]" % (r["region"], r["n_points"], r["n_asked"],
                                                                 r["n_marked"], r["n_in_both"])]
    if r["status"] != "ok":
        out.append("STATUS: " + r["status"])
    if r["precision"] is not None:
        out.append("coverage: precision %.0f%% of the marking is inside the asked region, recall %.0f%% of the asked "
                   "region is marked" % (100 * r["precision"], 100 * r["recall"]))
    p = r.get("placement")
    if p:
        bits = []
        if p["du"] is not None:
            bits.append("du %+.3f" % p["du"])
        if p["dtheta"] is not None:
            bits.append("dtheta %+.1f deg" % math.degrees(p["dtheta"]))
        if p["dist"] is not None:
            bits.append("distance %.3f" % p["dist"])
        out.append("placement: " + ", ".join(bits) + ("   (units: u and radians; distance uses radius %.3f)" % r["radius"]
                                                      if r["radius"] else ""))
    for which, v in (r.get("boundary") or {}).items():
        for tag in ("lo", "hi"):
            e = v.get(tag)
            if not e:
                continue
            out.append("boundary (%s edge %s): rms %.4f = bias %+.4f plus spread %.4f, jaggedness %.4f, "
                       "%d of %d bins reached"
                       % (which, tag, e["rms"], e["bias"], e["spread"], e["jaggedness"], e["n_bins"], 64))
    for note in r.get("notes", []):
        out.append("note: " + note)
    return out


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
