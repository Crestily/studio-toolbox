"""Spiral staircase: a newel and sixteen cantilevered treads. Numbers only, no stair-specific tool.

Subject numbers (metres), as given:
  outer diameter 2.40 (R_OUT 1.20) | newel 0.22 dia (R_NEW 0.11) | sixteen risers of 0.19 (rise 3.04)
  tread going 0.28 measured at the walk line, walk line 0.30 from the newel axis | tread thickness 0.040

What the toolbox does here, and nothing else:
  bool1.cylinder        the newel
  bool1.prism           one tread, as a plan polygon extruded 40 mm (a plate is a prism, not a sweep)
  layout1.along_curve   sixteen identical treads placed along the walk-line circle BY ARC LENGTH (spacing = the going)
  bool1.union           one boolean where every tread meets the newel

The pitch is NOT 360/16. It follows from the going at the walk line: dtheta = going / r_walk. That is the whole
point of placing by arc length, and it makes the stair wrap more than one turn. build() returns that number so the
report can print the measured consequence instead of asserting it.

Treads root inside the newel (R_IN 0.05 < R_NEW 0.11) so the boolean has a real overlap to cut, not a tangency.
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]   # core first: scenes/ has same-named files

import layout1 as L          # noqa: E402
import bool1 as B            # noqa: E402

# ------------------------------------------------------------------ the subject
R_OUT = 1.20
R_NEW = 0.11
R_IN = 0.05
R_WALK = 0.30
GOING = 0.28
RISE = 0.19
N_TREAD = 16
T_THICK = 0.040
H_TOTAL = N_TREAD * RISE                 # 3.04
DTH = GOING / R_WALK                     # pitch, radians: 0.9333 = 53.47 deg
PATH_TURNS_EXTRA = 0.5                   # path runs half a pitch past the last tread so the count is not on a knife edge

# tessellation: the two "cell sizes" the crease population is quoted at
RES = dict(coarse=dict(narc=64, ncyl=48, nroot=0), fine=dict(narc=128, ncyl=96, nroot=0))


def tread_polygon(narc=64, nroot=0):
    """One tread in the local frame layout1.along_curve hands it: x = tangent (the going), y = inward radial, origin
    on the walk line at the leading edge. The plan is the annular sector between R_IN and R_OUT over one pitch:
    two straight radial edges, an outer arc, an inner chord."""
    ph = np.linspace(0.0, DTH, narc + 1)
    outer = np.stack([R_OUT * np.sin(ph), R_WALK - R_OUT * np.cos(ph)], 1)      # leading -> trailing along the outer edge
    pi_ = np.linspace(DTH, 0.0, nroot + 2)                                      # trailing -> leading along the inner edge
    inner = np.stack([R_IN * np.sin(pi_), R_WALK - R_IN * np.cos(pi_)], 1)
    poly = np.vstack([outer, inner])                                            # closing edge = the leading radial line
    return poly


def build(res='coarse', cache_dir=None):
    r = RES[res] if isinstance(res, str) else res
    poly = tread_polygon(r['narc'], r['nroot'])
    tread = B.prism(poly, (0.0, 0.0, RISE - T_THICK), (0.0, 0.0, RISE), up=(1.0, 0.0, 0.0))

    n_span = (N_TREAD - 1 + PATH_TURNS_EXTRA) * GOING          # 15.5 pitches of walk-line arc
    turns = n_span / (2 * np.pi * R_WALK)
    path = lambda u: np.stack([R_WALK * np.cos(2 * np.pi * turns * u),
                               R_WALK * np.sin(2 * np.pi * turns * u),
                               0.0 * np.asarray(u)], 1) if np.ndim(u) else np.array(
        [R_WALK * np.cos(2 * np.pi * turns * u), R_WALK * np.sin(2 * np.pi * turns * u), 0.0])
    inst = L.along_curve(tread, path, spacing=GOING, align=True,
                         offset=lambda i, t, n: (0.0, 0.0, RISE * i))
    TV, TF = inst.bake()

    newel = B.cylinder((0.0, 0.0, 0.0), (0.0, 0.0, H_TOTAL), R_NEW, n=r['ncyl'])
    solid = B.union(newel, (TV, TF))

    parts = dict(newel=newel, treads=(TV, TF), tread_owner=np.repeat(np.arange(len(inst)), len(tread[0])),
                 base_tread=tread)
    info = dict(n_treads=int(len(inst)), pitch_deg=float(np.degrees(DTH)),
                total_turn_deg=float(np.degrees(DTH) * N_TREAD),
                total_turn_rad=float(DTH * N_TREAD),
                turns=float(DTH * N_TREAD / (2 * np.pi)),
                walk_arc_total=float(GOING * N_TREAD),
                newel_check=B.check(newel), tread_check=B.check((TV, TF)), solid_check=B.check(solid),
                tread_tris=int(len(TF)), newel_tris=int(len(newel[1])), res=r)
    return solid, info, parts


if __name__ == '__main__':
    import time
    t0 = time.time()
    M, info, parts = build(os.environ.get('RES', 'coarse'))
    print('build %.1f s' % (time.time() - t0))
    for k, v in info.items():
        print('%-16s %s' % (k, v))
    print('quality', B.quality(M))
    if os.environ.get('OUT'):
        np.savez(os.environ['OUT'], V=M[0], F=M[1])
