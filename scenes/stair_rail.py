"""Handrail for the spiral stair: a constant-radius helical rail, 0.90 m above the nosing line, on vertical posts.

Numbers are the brief's: outer dia 2.40, newel 0.22, 16 risers x 0.19 = 3.04, going 0.28 at the walk line r = 0.30,
tread 40 mm, handrail 0.90 m above the nosing at the outer edge, treads cantilever.

Three things the brief does not give, so they are choices and are stated as choices in the report:
  RAIL_R = 0.025 m   (a 50 mm rail, the usual handrail gauge)
  POST_R = 0.012 m   (a 24 mm baluster)
  the 0.90 m is to the TOP of the rail, which is how handrail height is measured; the centreline is then 0.875 m up.

The rail is one helix at constant radius from the axis, with the SAME pitch and the SAME turn as the nosing line,
offset vertically: z(theta) = RISE * (1 + theta / DTH) + 0.90 - RAIL_R. Not a second helix with its own parameters.
The posts are VERTICAL, not normal to the helix: a post normal to a helical tangent is not vertical and reads wrong.
Each post is set back SETBACK from its nosing so its base sits on the tread rather than half over the edge.
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import bool1
import surf1
import stair_spiral as S

RAIL_R = 0.025
POST_R = 0.012
HEIGHT = 0.90                  # nosing line to the top of the rail
R_RAIL = S.R_OUT               # constant radius from the axis: over the nosing, 1.20
SETBACK = 0.020                # post axis set back from its nosing, along the run
LEAD = 0.15                    # rail overrun past the first and last nosing, as an angle in radians

RES = dict(coarse=dict(nsec=16, npath=180, npost=24),
           fine=dict(nsec=24, npath=300, npost=32))

DZ_DTH = S.RISE / S.DTH        # 0.2036 m of rise per radian: the nosing line's own slope
TH_FIRST = 0.0
TH_LAST = (S.N_TREAD - 1) * S.DTH


def z_nosing(th):
    """The nosing line: through the leading edge of each tread at the outer radius."""
    return S.RISE * (1.0 + th / S.DTH)


def z_rail_centre(th):
    return z_nosing(th) + HEIGHT - RAIL_R


def rail_mesh(res):
    r = RES[res]
    th = np.linspace(TH_FIRST - LEAD, TH_LAST + LEAD, r['npath'])
    path = np.stack([R_RAIL * np.cos(th), R_RAIL * np.sin(th), z_rail_centre(th)], 1)
    sec = surf1.circle(r['nsec'], RAIL_R)
    V, F = surf1.sweep(path, sec, stations=r['npath'], samples=1, caps='both')
    return V, F, dict(npath=r['npath'], nsec=r['nsec'],
                      length=float(np.sum(np.linalg.norm(np.diff(path, axis=0), axis=1))))


def post_specs():
    """One vertical post per tread, set back from the nosing, base inside the tread, top inside the rail."""
    out = []
    for i in range(S.N_TREAD):
        th = i * S.DTH + SETBACK / R_RAIL
        z_base = S.RISE * (i + 1) - 0.020                      # 20 mm below the tread top, inside the plate
        z_rail = z_rail_centre(th) - np.sqrt(max(RAIL_R ** 2 - POST_R ** 2, 0.0))
        out.append(dict(i=i, th=float(th), r=R_RAIL - POST_R, z0=float(z_base), z1=float(z_rail + 0.010),
                        z_rail_centre=float(z_rail_centre(th))))
    return out


def post_mesh(res, spec):
    r = RES[res]
    p0 = (spec['r'] * np.cos(spec['th']), spec['r'] * np.sin(spec['th']), spec['z0'])
    p1 = (spec['r'] * np.cos(spec['th']), spec['r'] * np.sin(spec['th']), spec['z1'])
    return bool1.cylinder(p0, p1, POST_R, n=r['npost'])


def union_guard(features, h):
    """REFUSE to union when either operand is under two cells across at the thinnest place.

    A mesher cannot represent the intersection of two solids when one is under about two cells across, whatever the
    penetration is: the intersection curve lands inside a single triangle and the union comes back with 4-face edges.
    Prints both numbers at the point of refusal, which is the point of the rule.

    The feature sizes are the DESIGNED ones (a 50 mm rail, a 24 mm post). The library has no mesh-derived smallest-wall
    measure: the two attempts made here (bbox extent, then vertex-to-opposing-face) returned 2.45 m for a 50 mm tube
    and then nothing at all, so a measured version is a toolbox gap, not something to fake.
    """
    out = [dict(name=nm, smallest_dim=d, cells=d / h) for nm, d in features.items()]
    bad = [o for o in out if o['cells'] < 2.0]
    if bad:
        msg = ('REFUSED: ' + '; '.join('%s smallest dimension %.4f m = %.2f cells at h = %.4f m'
                                       % (o['name'], o['smallest_dim'], o['cells'], h) for o in out)
               + ' - under two cells across, so the union cannot resolve the intersection')
        print(msg, flush=True)
        return None, out, msg
    return True, out, ''


def build(res, parts=True, union=True):
    """Returns (solid, info, parts). parts: rail, posts, and the stair it sits on."""
    railV, railF, rinfo = rail_mesh(res)
    specs = post_specs()
    posts = [post_mesh(res, s) for s in specs]
    rail = (railV, railF)
    stair, sinfo, sparts = S.build(res)
    if union:
        rail_posts = bool1.union_many([rail] + posts)
        solid = bool1.union(stair, rail_posts)
    else:
        solid = (np.vstack([rail[0], stair[0]]), np.vstack([rail[1], stair[1] + len(rail[0])]))
    info = dict(res=res, rail=rinfo, n_posts=len(posts), posts=specs,
                z_rail_first=float(z_rail_centre(TH_FIRST)), z_rail_last=float(z_rail_centre(TH_LAST)),
                dz_dth=float(DZ_DTH), rise_per_turn=float(2 * np.pi * DZ_DTH),
                height_to_top=HEIGHT, rail_r=RAIL_R, post_r=POST_R, setback=SETBACK,
                th_first=TH_FIRST, th_last=TH_LAST)
    if not parts:
        return solid, info, None
    return solid, info, dict(rail=rail, posts=posts, specs=specs, stair=stair, stair_parts=sparts)
