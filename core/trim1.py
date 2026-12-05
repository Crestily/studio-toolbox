"""trim1: a patch trimmed by a loop, status-first. The MISSED loop is the primary case, not an afterthought.

A TrimmedPatch is a NURBS patch plus ONE closed loop in its parameter space. Everything that can go wrong with a trim is a
property of that loop, so every check here is about the loop:

  no-loop            the intersector refused (status REFUSED) or found no single closed loop. NOTHING IS TRIMMED and the
                     refusal carries the intersector's own reasons, because a missed loop is a missing trim, and a missing
                     trim is a hole in a shell that will pass every closure check we have.
  open-loop          the loop does not close in parameter space: trimming it leaves the boundary open.
  outside-domain     part of the loop is outside [0,1]^2, where the patch does not exist.
  self-intersecting  the loop crosses itself: the inside is not defined.
  zero-area          the loop encloses nothing.

A refusal is an EXCEPTION, not a status string in a dict, because a caller that ignores a returned status is the exact bug this
file exists to prevent: it cannot build a trimmed patch without handling the refusal.
"""
import numpy as np

DOMAIN_TOL = 1e-9
CLOSE_TOL = 1e-6          # parameter units; a loop that closes in 3D but not in uv is not a trim boundary


class TrimRefusal(Exception):
    def __init__(self, kind, msg, detail=None):
        super().__init__('%s: %s' % (kind, msg))
        self.kind = kind
        self.msg = msg
        self.detail = detail or {}


def _close(P):
    if len(P) < 4:
        raise TrimRefusal('zero-area', 'a loop of %d points encloses nothing' % len(P))
    gap = float(np.linalg.norm(P[0] - P[-1]))
    if gap > CLOSE_TOL:
        raise TrimRefusal('open-loop', 'the loop does not close in parameter space: ends %.3g apart' % gap, dict(gap=gap))
    return P[:-1] if gap < 1e-15 or np.allclose(P[0], P[-1]) else P


def _self_intersects(P):
    n = len(P)
    A = P; B = np.roll(P, -1, axis=0)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if np.allclose(A[i], A[j], atol=1e-12) and np.allclose(B[i], B[j], atol=1e-12):
                return (i, j)          # a doubled segment: the same edge walked twice, which no sign test catches
            d1, d2 = cross(A[i], B[i], A[j]), cross(A[i], B[i], B[j])
            d3, d4 = cross(A[j], B[j], A[i]), cross(A[j], B[j], B[i])
            if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
                return (i, j)
    return None


def loop_uv(R, which=1):
    """The single closed loop's (u,v) on patch `which` (1 or 2) from an ssi1 result. Refuses rather than guessing."""
    if R.get('status') != 'OK':
        raise TrimRefusal('no-loop', 'the intersector refused, so there is no loop to trim by: %s' %
                          sorted({r_['kind'] for r_ in R.get('refusals', [])}), dict(refusals=R.get('refusals', [])[:3]))
    closed = [b for b in R['branches'] if b['kind'] == 'closed']
    if len(closed) != 1:
        raise TrimRefusal('no-loop', 'expected exactly one closed loop, got %d closed and %d other' %
                          (len(closed), len(R['branches']) - len(closed)))
    P = np.asarray(closed[0]['params'])[:, 2 * (which - 1):2 * which].astype(float)
    return _close(P)


def validate(uv):
    lo, hi = uv.min(0), uv.max(0)
    if lo.min() < -DOMAIN_TOL or hi.max() > 1 + DOMAIN_TOL:
        raise TrimRefusal('outside-domain', 'the loop leaves the patch parameter domain: uv range %s..%s' %
                          (np.round(lo, 4).tolist(), np.round(hi, 4).tolist()))
    hit = _self_intersects(uv)
    if hit is not None:
        raise TrimRefusal('self-intersecting', 'the loop crosses itself between points %d and %d' % hit, dict(pair=hit))
    x, y = uv[:, 0], uv[:, 1]
    area = 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
    if area < 1e-14:
        raise TrimRefusal('zero-area', 'the loop encloses %.3g of parameter space' % area, dict(area=area))
    per = float(np.sum(np.linalg.norm(np.roll(uv, -1, axis=0) - uv, axis=1)))
    return dict(area_uv=area, perimeter_uv=per, n=len(uv), uv_range=[lo.tolist(), hi.tolist()])


class TrimmedPatch:
    """A patch plus one validated closed loop in its parameter space. The patch exists only inside that loop."""

    def __init__(self, S, uv, which, stats, build_s=0.0):
        self.S = S; self.uv = uv; self.which = which; self.stats = stats; self.build_s = build_s

    def boundary_xyz(self):
        return np.array([self.S.point(u, v) for u, v in self.uv])

    def boundary_length(self):
        B = self.boundary_xyz()
        return float(np.sum(np.linalg.norm(np.roll(B, -1, axis=0) - B, axis=1)))

    def inside(self, uv_pt):
        x, y = uv_pt; n = len(self.uv); ins = False
        for i in range(n):
            x0, y0 = self.uv[i]; x1, y1 = self.uv[(i + 1) % n]
            if (y0 > y) != (y1 > y):
                if x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                    ins = not ins
        return ins

    def area_xyz(self, m=60):
        """Sampled area of the trimmed region: parameter cells whose centre is inside the loop, Jacobian-weighted."""
        g = (np.arange(m) + 0.5) / m
        h = 1.0 / m
        tot = 0.0
        for a in g:
            for b in g:
                if not self.inside((a, b)):
                    continue
                du = (self.S.point(a + h / 2, b) - self.S.point(a - h / 2, b)) / h
                dv = (self.S.point(a, b + h / 2) - self.S.point(a, b - h / 2)) / h
                tot += float(np.linalg.norm(np.cross(du, dv))) * h * h
        return tot


def trim(S, R, which=1):
    """Trim S by the loop ssi1 found between S and another surface. Refuses on anything it cannot guarantee."""
    t0 = __import__('time').time()
    uv = loop_uv(R, which)
    stats = validate(uv)
    return TrimmedPatch(S, uv, which, stats, __import__('time').time() - t0)


def trim_by_uv(S, uv, which=1):
    """Trim by a loop the caller supplies. Same checks; used to show what a GAPPED loop does to a trim."""
    t0 = __import__('time').time()
    uv = _close(np.asarray(uv, float))
    stats = validate(uv)
    return TrimmedPatch(S, uv, which, stats, __import__('time').time() - t0)
