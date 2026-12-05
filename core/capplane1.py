"""A cap that lies on a plane you name, instead of on a plane derived from the bone.

WHY THIS EXISTS. A flat cap in core41.sweep_field is always perpendicular to the path. A
load-bearing face - a hoof's sole, a boot's sole, a shoe, a pad, a ski - has to lie on the
GROUND, whatever direction the bone that carries it happens to point. Measured case: the
horse's hoof bone is posed 54.2 deg from vertical, so its flat cap sat 35.8 deg from
horizontal, met the ground along an edge, and the material above the ground was a wedge 18 mm
fore-aft at 10 mm up against 115 mm across. The section was right the whole time (67 x 75 mm
half-widths, honoured); the CAP PLANE was the fault. See LOG_skinning.md, "The hoof stands on
its rim".

WHAT IT DOES, and nothing else. It builds the ordinary sweep on a path EXTENDED past the named
plane along the path's own end tangent, then intersects the result with the half-space behind
that plane. The sweep's own flat cap ends up buried past the plane and is cut away, so the
visible end face is the plane itself: a true flat sole at whatever angle the plane is at, with
the tube's cross-section as its outline (a cylinder cut obliquely gives an ellipse, which is
the physically right sole).

It is a WRAPPER and it does not modify core41, so every existing body is bit-identical by
construction - there is no default path to move. The parameter it adds is the pair
(point, normal) of the plane, and its other value is what a claw needs: name no plane, and you
have the ordinary sweep whose cap follows the curve. One operator, two values of one parameter,
which is the general-primitive condition met by construction rather than proved twice.

LOUD REFUSALS, because a silent wrong answer here would look exactly like a right one:
  - a path running parallel to the plane (|t . n| < 1e-6): the extension has no solution;
  - a plane the path never reaches in the FORWARD direction (s <= 0): the caller has the
    normal the wrong way round, or the path already ends past the plane;
  - a section that is not a plain (w, h[, n]) triple: this wrapper does not resample outlines.

CAP_SOLE (the convenience a scene will actually call):
  sole_capped_sweep(ctrl, section, plane_point, plane_normal) -> field with .bmin/.bmax,
  .plane, .extension_mm, so a caller can print what it did instead of trusting it.
"""
import numpy as np
import core41 as C


def _sect_clamped(section, u_end):
    """The scene's own section, held at its end value over the extension.

    The extension is part of the same path, so core41 hands the section u values past the
    original end. Stretching the original section over the longer path would change the taper
    everywhere; holding the end value keeps the body identical up to the original end and adds
    a straight prism after it, which is what the cut is for."""
    def f(u):
        u = np.asarray(u, float)
        return section(np.clip(u / max(u_end, 1e-9), 0.0, 1.0))
    return f


def sole_capped_sweep(ctrl, section, plane_point, plane_normal, margin_mm=None, **kw):
    ctrl = np.asarray(ctrl, float)
    pp = np.asarray(plane_point, float)
    n = np.asarray(plane_normal, float)
    n = n / max(np.linalg.norm(n), 1e-12)   # OUTWARD: points away from the material, into the space the cap faces
    t = ctrl[-1] - ctrl[-2]
    t = t / max(np.linalg.norm(t), 1e-12)
    tn = float(t @ n)
    if abs(tn) < 1e-6:
        raise ValueError('capplane1: the path runs parallel to the named plane (|t.n| = %.3e); there is no extension that reaches it' % abs(tn))
    s = float(((pp - ctrl[-1]) @ n) / tn)
    if s <= 0.0:
        raise ValueError('capplane1: the named plane is %.1f mm BEHIND the path end along its own tangent - the normal points the '
                         'wrong way, or the path already ends past the plane. Nothing is built rather than something guessed.' % (-1000 * s))
    L0 = float(np.linalg.norm(np.diff(ctrl, axis=0), axis=1).sum())
    _sv = [np.atleast_1d(np.asarray(v, float)) for v in section(np.array([1.0]))]
    w, h = _sv[0], _sv[1]
    margin = (2.0 * float(max(w[0], h[0])) if margin_mm is None else float(margin_mm) / 1000.0)
    ext = np.vstack([ctrl, ctrl[-1] + (s + margin) * t])
    L1 = float(np.linalg.norm(np.diff(ext, axis=0), axis=1).sum())
    u_end = L0 / L1
    f = C.sweep_field(ext, _sect_clamped(section, u_end), **kw)

    def g(P):
        P = np.asarray(P, float)
        d = f(P)
        return np.maximum(np.asarray(d, float).ravel(), (P - pp) @ n)

    g.bmin = np.minimum(np.asarray(f.bmin, float), pp - 1e-3)
    g.bmax = np.maximum(np.asarray(f.bmax, float), pp + 1e-3)
    g.plane = (pp, n)
    g.extension_mm = 1000.0 * (s + margin)
    g.sweep = f
    return g
