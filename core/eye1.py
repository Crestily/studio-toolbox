"""AN EYE: a ball seated in an orbit, with lids. General - it knows about spheres and rings, not about birds.

The eagle's eyeball was an open UV grid: chi +0 with two 24-edge boundary loops, i.e. an open TUBE with both poles
missing, carrying 68 degenerate triangles in the collapsed pole rows. An open surface cannot be shaded, cut or
booleans-tested as a solid, so no amount of work on its shape could have been right. The horse had the same fault in
a different head, which is why this is a core operation and not an eagle one.

  ball()        a CLOSED sphere: pole fans with a real ring under each pole, no zero-area faces
  cap_shell()   a closed lid: a spherical shell over a cap, rimmed, so a lid is a solid
  orbit_ring()  a closed torus seated round the eye: the rim the lids close against
  eye_in_orbit()  the three together, with the lid margins set by lid_open in degrees

Every part is closed (boundary 0, non-manifold 0, degenerate 0) and its volume is checked against the analytic value
in core/test_eye1.py.
"""
import numpy as np


def _frame(axis, up=(0.0, 0.0, 1.0)):
    a = np.asarray(axis, float); a /= max(np.linalg.norm(a), 1e-12)
    u = np.asarray(up, float)
    if abs(float(a @ u)) > 0.99:
        u = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(u, a); e1 /= np.linalg.norm(e1)
    e2 = np.cross(a, e1)
    return a, e1, e2


def ball(center, r, nu=32, nv=16):
    """A CLOSED sphere. Latitudes strictly between the poles, plus one vertex at each pole, and the pole rows are
    triangle fans onto a ring of radius r*sin(pi/nv) - which is why there is no degenerate face here."""
    c = np.asarray(center, float)
    th = np.linspace(0.0, np.pi, nv + 1)[1:-1]
    ph = np.linspace(0.0, 2.0 * np.pi, nu, endpoint=False)
    T, P = np.meshgrid(th, ph, indexing='ij')
    rings = np.stack([np.sin(T) * np.cos(P), np.sin(T) * np.sin(P), np.cos(T)], -1).reshape(-1, 3) * r + c
    # NOT `[top] + rings`: a list plus an (n,3) array broadcasts and silently adds the pole to every ring vertex,
    # which is how this first came out with 480 vertices instead of 482 and every face index one off the end.
    V = np.vstack([(c + np.array([0.0, 0.0, r]))[None, :], rings, (c - np.array([0.0, 0.0, r]))[None, :]])
    F = []
    nr = len(th)
    for j in range(nu):
        F.append([0, 1 + j, 1 + (j + 1) % nu])
    for i in range(nr - 1):
        a0 = 1 + i * nu
        b0 = 1 + (i + 1) * nu
        for j in range(nu):
            j2 = (j + 1) % nu
            F.append([a0 + j, b0 + j, b0 + j2])
            F.append([a0 + j, b0 + j2, a0 + j2])
    last = 1 + (nr - 1) * nu
    top = len(V) - 1
    for j in range(nu):
        F.append([top, last + (j + 1) % nu, last + j])
    return V, np.array(F, int)


def cap_shell(center, r, t, axis=(1.0, 0.0, 0.0), theta_max=60.0, nu=32, nv=8):
    """A CLOSED lid: the spherical shell between r and r+t over a cap of half-angle theta_max, closed by a rim.

    The cap has a POLE at theta = 0, so it is built as a pole vertex plus a fan - starting the rings at theta = 0
    instead collapses a whole ring onto one point and leaves 32 degenerate triangles and 32 open edges per surface.
    """
    c = np.asarray(center, float)
    a, e1, e2 = _frame(axis)
    tm = np.radians(theta_max)
    th = np.linspace(0.0, tm, nv + 1)[1:]          # strictly inside: the pole is its own vertex
    ph = np.linspace(0.0, 2.0 * np.pi, nu, endpoint=False)
    T, P = np.meshgrid(th, ph, indexing='ij')
    D = (np.cos(T)[..., None] * a[None, None, :]
         + np.sin(T)[..., None] * (np.cos(P)[..., None] * e1[None, None, :] + np.sin(P)[..., None] * e2[None, None, :]))
    def surf(R):
        rings = (R * D).reshape(-1, 3) + c
        return np.vstack([(c + R * a)[None, :], rings])
    Vo, Vi = surf(r + t), surf(r)
    n = len(Vo)
    V = np.vstack([Vo, Vi])
    F = []
    for sgn, base in ((1, 0), (-1, n)):
        F.append([base + 0, base + 1 + 0, base + 1 + 1] if sgn > 0 else [base + 0, base + 1 + 1, base + 1 + 0])
        for j in range(1, nu):
            j2 = (j + 1) % nu
            if sgn > 0:
                F.append([base, base + 1 + j, base + 1 + j2])
            else:
                F.append([base, base + 1 + j2, base + 1 + j])
        for i in range(len(th) - 1):
            a0, b0 = base + 1 + i * nu, base + 1 + (i + 1) * nu
            for j in range(nu):
                j2 = (j + 1) % nu
                if sgn > 0:
                    F.append([a0 + j, b0 + j, b0 + j2]); F.append([a0 + j, b0 + j2, a0 + j2])
                else:
                    F.append([a0 + j, b0 + j2, b0 + j]); F.append([a0 + j, a0 + j2, b0 + j2])
    # rim: the last latitude ring, outer to inner
    ro = 1 + (len(th) - 1) * nu
    ri = n + 1 + (len(th) - 1) * nu
    for j in range(nu):
        j2 = (j + 1) % nu
        F.append([ro + j, ri + j, ri + j2])
        F.append([ro + j, ri + j2, ro + j2])
    return V, np.array(F, int)


def orbit_ring(center, R, r, axis=(1.0, 0.0, 0.0), nu=32, nv=12):
    """A CLOSED torus: the rim the lids seat against. chi 0 by construction - a torus is not a sphere."""
    c = np.asarray(center, float)
    a, e1, e2 = _frame(axis)
    u = np.linspace(0.0, 2.0 * np.pi, nu, endpoint=False)
    v = np.linspace(0.0, 2.0 * np.pi, nv, endpoint=False)
    V = []
    for uu in u:
        rad = np.cos(uu) * e1 + np.sin(uu) * e2
        for vv in v:
            V.append(c + (R + r * np.cos(vv)) * rad + r * np.sin(vv) * a)
    V = np.array(V)
    F = []
    for i in range(nu):
        i2 = (i + 1) % nu
        for j in range(nv):
            j2 = (j + 1) % nv
            a0, b0 = i * nv, i2 * nv
            F.append([a0 + j, b0 + j, b0 + j2])
            F.append([a0 + j, b0 + j2, a0 + j2])
    return V, np.array(F, int)


def eye_in_orbit(center, r, axis=(1.0, 0.0, 0.0), lid_open=35.0, t=None, nu=32, nv=16):
    """The whole seat: the ball, a lid above and below the aperture, and the orbit rim. `lid_open` is the half-angle
    of the aperture in degrees; each lid is a shell covering from the rim to the aperture edge. Returns
    [(V, F, label)] - one closed solid each."""
    c = np.asarray(center, float)
    t = (0.18 * r) if t is None else float(t)
    B = ball(c, r, nu=nu, nv=nv)
    out = [(B[0], B[1], 'ball')]
    L1 = cap_shell(c, r, t, axis=axis, theta_max=lid_open, nu=nu, nv=8)
    out.append((L1[0], L1[1], 'lid_upper'))
    # the lower lid: the same shell about the opposite axis, opened by the same aperture
    ax = -np.asarray(axis, float)
    L2 = cap_shell(c, r, t, axis=ax, theta_max=lid_open, nu=nu, nv=8)
    out.append((L2[0], L2[1], 'lid_lower'))
    O = orbit_ring(c, r + 0.5 * t, 0.5 * t, axis=axis, nu=nu, nv=24)
    out.append((O[0], O[1], 'orbit'))
    return out


def volume(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    return float(np.abs(np.einsum('ij,ij->i', a, np.cross(b, c)).sum()) / 6.0)
