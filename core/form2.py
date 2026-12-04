"""Envelope construction: the smallest Mass on a given spine that contains a point set, with a stated margin.

A tower envelope, a ribbon and a limb are the same object (FORM_AUTHORING.md): a spine plus keys. So an envelope is not a
new primitive. It is the same Mass, with its keys solved for instead of authored.

What is solved: at each key station the section is an ellipse with half-extents (w, h) and centre offsets (dx, dy) in the
kernel's own section frame (X along the frame's side axis B, Y along N), chosen so every point of the set is inside. The
solution is then CHECKED on the built field, not trusted from the fit: the fit works in the frames of a sampled spine and
the field is what actually gets built, so the fit can be right and the mass still wrong. If any point is outside, the
envelope widens and rebuilds, and if it cannot contain the set the call RAISES rather than returning a mass that does not
do what it says.

The instrument ships with its own negative control: a point placed outside must read outside (see test_form2.py).
"""
import numpy as np
from scipy.spatial import cKDTree

import core41 as C
import form1 as F

CIRCLE = F.bump(0.0, 0.0, 24.0)      # the outline with no feature: a plain section


def _stations(ctrl, ds=0.004, up=(0, 0, 1)):
    P = np.asarray(C.spline(np.asarray(ctrl, float), ds=ds), float)
    T, B, N = C._frames(P, up)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    return P, B, N, s / s[-1]


def fit(ctrl, pts, n_keys=7, margin=0.01, up=(0, 0, 1), tries=6, grow=1.15):
    """Return (Mass, report). The Mass contains every point of `pts` with at least `margin` of clearance, or this raises."""
    pts = np.asarray(pts, float)
    P, B, N, u = _stations(ctrl, up=up)
    tree = cKDTree(P)
    _, near = tree.query(pts)
    d = pts - P[near]
    x = np.einsum('ij,ij->i', d, B[near])
    y = np.einsum('ij,ij->i', d, N[near])
    # per-station box, then the smallest ellipse round it
    keys_u = np.linspace(0.0, 1.0, n_keys)
    rep = dict(points=int(len(pts)), n_keys=int(n_keys), margin=margin)
    w = np.zeros(n_keys)
    h = np.zeros(n_keys)
    dx = np.zeros(n_keys)
    dy = np.zeros(n_keys)
    for j, uk in enumerate(keys_u):
        sel = np.abs(u[near] - uk) <= (0.5 / max(n_keys - 1, 1)) * 1.05
        if not sel.any():                      # a key between stations: take the whole set, conservative
            sel = np.ones(len(pts), bool)
        xs, ys = x[sel], y[sel]
        cx, cy = 0.5 * (xs.min() + xs.max()), 0.5 * (ys.min() + ys.max())
        a, b = 0.5 * (xs.max() - xs.min()), 0.5 * (ys.max() - ys.min())
        a = max(a, 1e-4); b = max(b, 1e-4)
        s = np.max(np.sqrt(((xs - cx) / a) ** 2 + ((ys - cy) / b) ** 2))
        w[j], h[j], dx[j], dy[j] = a * s, b * s, cx, cy
    scale = 1.0
    for attempt in range(tries):
        keys = [F.Key(float(keys_u[j]), CIRCLE, float(w[j] * scale + margin), float(h[j] * scale + margin),
                      dx=float(dx[j]), dy=float(dy[j])) for j in range(n_keys)]
        m = F.Mass(np.asarray(ctrl, float), keys, up=up, cap='round')
        f = m.field()
        sd = np.asarray(f(pts), float)         # negative inside
        outside = int((sd > 0).sum())
        rep.update(attempts=attempt + 1, scale=scale, outside=outside,
                   max_outside_m=float(max(sd.max(), 0.0)), min_clearance_m=float(-sd.min()))
        if outside == 0:
            return m, rep
        scale *= grow
    raise ValueError('envelope could not contain the point set after %d attempts: %d points still outside, worst %.4f m'
                     % (tries, rep['outside'], rep['max_outside_m']))


def contains(m, pts, tol=0.0):
    """Containment read from the built field: (all inside, count outside, worst outside distance, best clearance)."""
    sd = np.asarray(m.field()(np.asarray(pts, float)), float)
    out = int((sd > tol).sum())
    return out == 0, out, float(max(sd.max(), 0.0)), float(-sd.min())
