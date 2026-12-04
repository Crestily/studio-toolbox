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
    pad = float(margin)      # padding on every half width, corrected below until the MEASURED clearance reaches the margin
    for attempt in range(tries):
        keys = [F.Key(float(keys_u[j]), CIRCLE, float(w[j] * scale + pad), float(h[j] * scale + pad),
                      dx=float(dx[j]), dy=float(dy[j])) for j in range(n_keys)]
        m = F.Mass(np.asarray(ctrl, float), keys, up=up, cap='round')
        f = m.field()
        sd = np.asarray(f(pts), float)         # negative inside
        outside = int((sd > 0).sum())
        rep.update(attempts=attempt + 1, scale=scale, pad=pad, outside=outside,
                   max_outside_m=float(max(sd.max(), 0.0)), min_clearance_m=float(-sd.min()))
        if outside == 0:
            # the field's clearance is not the clearance anyone relies on: the number that matters is the distance from the
            # point to the built surface, and it measured 0.88x the requested margin (0.90x straight), i.e. a margin nobody
            # declared. Correct on the measured number, not on the field's.
            ok, _nout, _worst, clear = contains(m, pts)
            rep['true_clearance_m'] = float(clear)
            if ok and clear >= margin - 1e-12:
                return m, rep
            pad *= max(margin / max(clear, 1e-9), 1.02)
            rep['corrections'] = rep.get('corrections', 0) + 1
            continue
        scale *= grow
    raise ValueError('envelope could not contain the point set after %d attempts: %d points still outside, worst %.4f m'
                     % (tries, rep['outside'], rep['max_outside_m']))


def contains(m, pts, tol=0.0):
    """Containment read from the built field: (all inside, count outside, worst outside distance, TIGHTEST clearance).

    Tightest clearance is the smallest |distance| among points that are INSIDE - how close the envelope comes to what it
    contains - not the deepest interior point. The first version returned -sd.min(), the depth of the most interior point,
    and that made a well-fitted envelope look like it had a metre of slack when its median clearance was 37 mm.
    """
    sd = np.asarray(m.field()(np.asarray(pts, float)), float)
    out = int((sd > tol).sum())
    inside = sd <= tol
    tight = float(np.abs(sd[inside]).min()) if inside.any() else 0.0
    return out == 0, out, float(max(sd.max(), 0.0)), tight


# ------------------------------------------------------------------------------------------------ curvature along u
def surface_points(m, u, phi_idx):
    """Analytic surface points at (u, phi index): the same construction the kernel sweeps, without meshing.

    A band between two key windows is a step in u. sweep_field.coords(Q) gives u for any point, so the question is
    one-dimensional and does not need an edge graph: sample the surface along u at a fixed phi and look at how its
    curvature behaves in u. That is why this lives here and not in the mesh-side checks - it needs a u axis, which a
    swept mass has by construction.
    """
    P, B, N, us = _stations(m.ctrl, up=m.up)
    w, h = m.wh(u)
    o = m.outline(u)[:, phi_idx, :]                    # (len(u), 2)
    X = o[:, 0] * w
    Y = o[:, 1] * h
    # put the samples on the same parameter grid as the spine frames
    Pi = np.stack([np.interp(u, us, P[:, i]) for i in range(3)], 1)
    Bi = np.stack([np.interp(u, us, B[:, i]) for i in range(3)], 1)
    Ni = np.stack([np.interp(u, us, N[:, i]) for i in range(3)], 1)
    return Pi + X[:, None] * Bi + Y[:, None] * Ni


def curvature_profile(m, phi_idx=0, u_n=400):
    """Curvature of the u-curve at a fixed phi, its step between neighbouring u samples, and where the steps are.

    A step is |k(u+) - k(u-)| reported as a multiple of the median |k| along the profile, so 1 means "no more than the
    surface's own curvature". Spikes at particular u are the bands; a smooth mass has none.
    """
    u = np.linspace(0.02, 0.98, u_n)
    P = surface_points(m, u, phi_idx)
    d1 = np.gradient(P, u, axis=0)
    d2 = np.gradient(d1, u, axis=0)
    sp = np.linalg.norm(d1, axis=1)
    cr = np.linalg.norm(np.cross(d1, d2), axis=1)
    k = np.where(sp > 1e-9, cr / np.maximum(sp ** 3, 1e-12), 0.0)
    med = max(float(np.median(np.abs(k))), 0.1 * float(np.max(np.abs(k))), 1e-9)
    step = np.abs(np.diff(k)) / med
    out = dict(phi_idx=int(phi_idx), u_n=int(u_n), median_curvature=med,
               max_step=float(step.max()), at_u=float(u[int(np.argmax(step))]),
               n_steps_over_2x=int((step > 2.0).sum()), frac_steps_over_2x=float((step > 2.0).mean()))
    return out


STEP_FLAG = 2.5          # a curvature step this many times the surface's own median curvature is a visible band


def band_report(m, phis=24, u_n=400, step_flag=STEP_FLAG):
    """Bands along u, aggregated over phi: where the curvature steps and how hard."""
    rows = []
    for j in range(phis):
        rows.append(curvature_profile(m, phi_idx=int(round(j * 96.0 / phis)) % 96, u_n=u_n))
    steps = np.array([r['max_step'] for r in rows])
    keys_u = np.array(sorted(k.u for k in m.keys))
    spikes = [dict(u=r['at_u'], step=r['max_step'], phi_idx=r['phi_idx']) for r in rows if r['max_step'] > step_flag]
    spikes.sort(key=lambda s: s['u'])
    bands = []
    for s in spikes:
        if bands and abs(s['u'] - bands[-1]['u']) < 0.03:
            bands[-1]['n_phi'] += 1
            if s['step'] > bands[-1]['step']:
                bands[-1]['step'] = s['step']; bands[-1]['u'] = s['u']
        else:
            bands.append(dict(u=s['u'], step=s['step'], n_phi=1))
    for b in bands:
        d = np.abs(keys_u - b['u'])
        b['nearest_key_u'] = float(keys_u[int(d.argmin())])
        b['dist_to_key'] = float(d.min())
    return dict(verdict='FAIL' if bands else 'PASS', step_flag=step_flag, phis=int(phis),
                median_step=float(np.median(steps)), max_step=float(steps.max()),
                n_bands=len(bands), bands=bands, keys_u=keys_u.tolist())


def _interp_matrix(u_keys, u_sta):
    """Linear interpolation weights from keys at u_keys to stations at u_sta: (len(u_sta), len(u_keys))."""
    A = np.zeros((len(u_sta), len(u_keys)))
    for i, u in enumerate(u_sta):
        j = int(np.clip(np.searchsorted(u_keys, u, side='right') - 1, 0, len(u_keys) - 2))
        t = float(np.clip((u - u_keys[j]) / max(u_keys[j + 1] - u_keys[j], 1e-12), 0.0, 1.0))
        A[i, j] = 1.0 - t
        A[i, j + 1] += t
    return A


def _smooth_fit(A, req, lam, iters=12):
    """Penalised least squares with a curvature penalty, pushed up until it is above req everywhere.

    The first envelope took a MAX per key window and interpolated linearly: the keys are right and the curve between them
    has a corner at every key, which is a curvature step and a visible band. The curvature penalty removes the corners; the
    iterative floor keeps the result containing, because a least-squares fit that is smooth and does not contain the set is
    the one failure this design must not have.
    """
    n = A.shape[1]
    D = np.zeros((max(n - 2, 1), n))
    for i in range(n - 2):
        D[i, i], D[i, i + 1], D[i, i + 2] = 1.0, -2.0, 1.0
    M = A.T @ A + lam * (D.T @ D)
    x = np.linalg.solve(M + 1e-9 * np.eye(n), A.T @ req)
    for _ in range(iters):
        pred = A @ x
        if np.all(pred >= req - 1e-9):
            break
        x = np.linalg.solve(M + 1e-9 * np.eye(n), A.T @ np.maximum(req, pred))
    return np.maximum(x, 0.0)


def fit_smooth(ctrl, pts, n_keys=7, margin=0.012, up=(0, 0, 1), lam=1.0, n_sta=120, tries=5, grow=1.10):
    """Envelope with smooth keys: least squares along the spine with a curvature penalty, containment as a hard floor."""
    pts = np.asarray(pts, float)
    P, B, N, us = _stations(ctrl, up=up)
    _, near = cKDTree(P).query(pts)
    d = pts - P[near]
    x = np.einsum('ij,ij->i', d, B[near])
    y = np.einsum('ij,ij->i', d, N[near])
    uu = us[near]
    u_sta = np.linspace(0.0, 1.0, n_sta)
    keys_u = np.linspace(0.0, 1.0, n_keys)
    A = _interp_matrix(keys_u, u_sta)
    req_w = np.zeros(n_sta); req_h = np.zeros(n_sta); req_dx = np.zeros(n_sta); req_dy = np.zeros(n_sta)
    half = 0.5 * (u_sta[1] - u_sta[0]) * 1.2
    for i, u0 in enumerate(u_sta):
        sel = np.abs(uu - u0) <= half
        if not sel.any():
            continue
        xs, ys = x[sel], y[sel]
        cx, cy = 0.5 * (xs.min() + xs.max()), 0.5 * (ys.min() + ys.max())
        a, b = max(0.5 * (xs.max() - xs.min()), 1e-4), max(0.5 * (ys.max() - ys.min()), 1e-4)
        s = np.max(np.sqrt(((xs - cx) / a) ** 2 + ((ys - cy) / b) ** 2))
        req_w[i], req_h[i], req_dx[i], req_dy[i] = a * s, b * s, cx, cy
    kw = _smooth_fit(A, req_w + margin, lam)
    kh = _smooth_fit(A, req_h + margin, lam)
    kdx = _smooth_fit(A, req_dx, lam)
    kdy = _smooth_fit(A, req_dy, lam)
    rep = dict(points=int(len(pts)), n_keys=int(n_keys), margin=margin, lam=lam, n_sta=int(n_sta))
    scale = 1.0
    for attempt in range(tries):
        keys = [F.Key(float(keys_u[j]), CIRCLE, float(kw[j] * scale), float(kh[j] * scale),
                      dx=float(kdx[j]), dy=float(kdy[j])) for j in range(n_keys)]
        m = F.Mass(np.asarray(ctrl, float), keys, up=up, cap='round')
        sd = np.asarray(m.field()(pts), float)
        outside = int((sd > 0).sum())
        rep.update(attempts=attempt + 1, scale=scale, outside=outside,
                   max_outside_m=float(max(sd.max(), 0.0)), min_clearance_m=float(-sd.min()))
        if outside == 0:
            return m, rep
        scale *= grow
    raise ValueError('smooth envelope could not contain the point set: %d outside, worst %.4f m'
                     % (rep['outside'], rep['max_outside_m']))


def _fourier_fit(r, th, K):
    """Least-squares Fourier coefficients (a0, C, S) of a radius profile r(theta)."""
    A = np.concatenate([np.ones((len(th), 1))] + [np.cos(k * th)[:, None] for k in range(1, K + 1)]
                       + [np.sin(k * th)[:, None] for k in range(1, K + 1)], 1)
    x, *_ = np.linalg.lstsq(A, r, rcond=None)
    return x[0], x[1:K + 1], x[K + 1:]


def _smooth_plain(A, req, lam):
    """Penalised least squares with a curvature penalty and no floor (for signed coefficients)."""
    n = A.shape[1]
    D = np.zeros((max(n - 2, 1), n))
    for i in range(n - 2):
        D[i, i], D[i, i + 1], D[i, i + 2] = 1.0, -2.0, 1.0
    M = A.T @ A + lam * (D.T @ D)
    return np.linalg.solve(M + 1e-9 * np.eye(n), A.T @ req)


def fit_modes(ctrl, pts, n_keys=7, margin=0.012, up=(0, 0, 1), lam=1.0, n_sta=120, n_ang=48, K=None,
              tries=6, grow=1.08):
    """Envelope whose SECTION IS FITTED, not just sized. See LOG_form.md."""
    K = int(K if K is not None else F.K_MODES)
    pts = np.asarray(pts, float)
    P, B, N, us = _stations(ctrl, up=up)
    _, near = cKDTree(P).query(pts)
    d = pts - P[near]
    x = np.einsum('ij,ij->i', d, B[near])
    y = np.einsum('ij,ij->i', d, N[near])
    uu = us[near]
    r = np.hypot(x, y)
    th = np.arctan2(y, x)
    u_sta = np.linspace(0.0, 1.0, n_sta)
    ang = np.linspace(-np.pi, np.pi, n_ang, endpoint=False)
    R = np.zeros((n_sta, n_ang))
    half_u = 0.5 * (u_sta[1] - u_sta[0]) * 1.2
    half_a = np.pi / n_ang
    for i, u0 in enumerate(u_sta):
        su = np.abs(uu - u0) <= half_u
        for k, a0 in enumerate(ang):
            da = np.abs((th - a0 + np.pi) % (2 * np.pi) - np.pi)
            sel = su & (da <= half_a)
            if sel.any():
                R[i, k] = r[sel].max()
    for i in range(n_sta):
        row = R[i]
        if (row == 0).any() and (row > 0).any():
            good = row > 0
            R[i] = np.interp(ang, ang[good], row[good], period=2 * np.pi)
    coef = np.zeros((n_sta, 1 + 2 * K))
    for i in range(n_sta):
        a0, Cc, Ss = _fourier_fit(R[i] + margin, ang, K)
        coef[i] = np.r_[a0, Cc, Ss]
    keys_u = np.linspace(0.0, 1.0, n_keys)
    A = _interp_matrix(keys_u, u_sta)
    kc = np.zeros((n_keys, 1 + 2 * K))
    kc[:, 0] = _smooth_fit(A, coef[:, 0], lam)
    for j in range(1, 1 + 2 * K):
        kc[:, j] = _smooth_plain(A, coef[:, j], lam)
    rep = dict(points=int(len(pts)), n_keys=int(n_keys), margin=margin, lam=lam, modes=int(K), n_sta=int(n_sta), n_ang=int(n_ang))
    scale = 1.0
    for attempt in range(tries):
        keys = []
        for j in range(n_keys):
            # keep the coefficients NORMALIZED (a0 = 1) and carry the size in w and h: the kernel sizes the end cap from
            # max(w, h), so a section whose metres live in a0 with w = h = 1 builds a one-metre cap and does not close
            a0 = float(kc[j, 0] * scale)
            keys.append(F.Key(float(keys_u[j]), (1.0, kc[j, 1:1 + K] / max(kc[j, 0], 1e-9), kc[j, 1 + K:] / max(kc[j, 0], 1e-9)),
                              a0, a0))
        m = F.Mass(np.asarray(ctrl, float), keys, up=up, cap='round')
        sd = np.asarray(m.field()(pts), float)
        outside = int((sd > 0).sum())
        rep.update(attempts=attempt + 1, scale=scale, outside=outside,
                   max_outside_m=float(max(sd.max(), 0.0)), min_clearance_m=float(-sd.min()))
        if outside == 0:
            return m, rep
        scale *= grow
    raise ValueError('mode-fitted envelope could not contain the point set: %d outside, worst %.4f m'
                     % (rep['outside'], rep['max_outside_m']))
