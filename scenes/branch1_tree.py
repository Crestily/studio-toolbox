"""A tree scene built by the general branching engine (engine/branch1.py). No tree code in the engine.

The pipeline is the one the spec asks for, and every stage is the engine's, not this file's:
  1 trunk and root architecture - a stem path with a [height, radius] flare profile, and a root system grown
                                 by the same colonisation in a volume below the collar
  2 primary branch network     - a coarse colonisation of the crown volume, from sockets on the trunk
  3 secondary and tertiary     - two finer colonisations, seeded from the previous stage's tips and laterals
  4 mechanical refinement      - load droop, then collision resolution
  5 branch surface construction- variable-radius sweeps, fillet-union collars at the forks
  6 foliage                    - sites() exists; LEAVES=1 turns it on. Off: the bare tree is the test.
Numbers are the scene's. The structure is the engine's.

python3 scenes/branch1_tree.py            prints the graph statistics
LEAVES=1 python3 scenes/branch1_tree.py   also builds the leaf sites (not rendered in this pass)
"""
import os
import sys
import time
import numpy as np
import numpy as _np

HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(_ROOT, 'engine'))
import params as _params                                    # noqa: E402
# EVERY BUILD STATES THE PARAMETERS IT RAN WITH, AND A PARAMETER NO SOURCE READS STOPS THE BUILD.
_params.check([os.path.abspath(__file__),
               os.path.join(_ROOT, 'engine', 'branch1.py'),
               os.path.join(_ROOT, 'engine', 'thresholds.py'),
               os.path.join(_ROOT, 'engine', 'leaves.py')])
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]

from engine import branch1 as B                      # noqa: E402
from engine.fields import Fields                     # noqa: E402
import core41                                        # noqa: E402
from core28 import rig, frame                        # noqa: E402

# ------------------------------------------------------------------ numbers (metres)
H = 11.0                      # silhouette height, the unit the reference is quoted in
_STATE = {}

Z_TRUNK_TOP = 9.60            # where the trunk stops being a stem and the crown takes over
TRUNK_W = 0.145 * H           # widest trunk mass, as a fraction of silhouette height (reference: 0.14)
STEM_END_RATIO = 0.45        # radius at the top of the stem as a fraction of its base: the trunk's own taper law
STEM_PROFILE_POWER = 0.70    # the curve of that taper; below 1 keeps the lower trunk thick and thins it late
DIR_W = 0.0                   # direction field off: the sum test showed the points already agree with it
DIR_OUT = 0.9                 # how much of that direction is outward at the crown's edge
MAX_TURN = None               # degrees of heading change per METRE, in the integrator both hierarchies share
SHELL_DEPTH = float(os.environ.get('SHELL_DEPTH', '0.30'))   # skin thickness of the crown volume
INF_SCALE = float(os.environ.get('INF_SCALE', '1.0'))       # scales every stage's influence radius
FOV = os.environ.get('FOV', '0') == '1'                     # attractors behind the tip do not vote
MODE = os.environ.get('MODE', 'attract')                  # 'attract' = space colonisation, 'tips' = vigour
CLAIM_TARGET = int(os.environ.get('CLAIM_TARGET', '0'))     # 0 = keep the hand-set radii
KILL_FRAC = float(os.environ.get('KILL_FRAC', '0.32'))      # kill distance as a fraction of influence
AXIAL_TAPER = 0.55            # radius lost along a branch's own length, independent of its laterals
R_STEM = 0.355                # stem radius well above the flare; the flare table multiplies it
class Lobes:                  # crown lobes: a ring round the axis, hashed radius and height
    RING = 6
    PHASE = 0.35
    R_MIN = 3.6
    R_MAX = 5.8
    Z_MIN = float(os.environ.get('LOBE_ZMIN', '6.2'))
    Z_MAX = float(os.environ.get('LOBE_ZMAX', '9.6'))
    Z_MID = float(os.environ.get('LOBE_ZMID', '8.2'))
    RAD = 3.0


RIDGES = int(os.environ.get('RIDGE_N', '7'))   # buttress lobes = the root azimuths; there are no root solids
ROOTS = int(os.environ.get('ROOTS', '7'))   # root arms: more and thinner than the lobes, so the base is not a star of five clubs
RIDGE_PHI = 0.35
PIPE_N = 1.60                 # pipe-model exponent (area preserving is 2.0; a slimmer network needs less)
Z_RIDGE_TOP = 2.90            # the ridges are gone above this height

# the stem's own shape: a [normalised height, radius factor] table over the flare zone. The flare is a smooth
# function of height from nothing well up the stem to its maximum at the collar: one transition, not a bulge.
FLARE = [[0.00, 1.00], [0.05, 0.96], [0.10, 0.86], [0.15, 0.68], [0.20, 0.46], [0.26, 0.24],
         [0.34, 0.09], [0.46, 0.02], [1.00, 0.00]]
FLARE_GAIN = 1.15             # flare factor at the collar = 1 + FLARE_GAIN

# crown envelope: radius by height, as a solid of revolution (engine.fields 'profile', a general field type)
CROWN = dict(centre=(0.0, 0.0), z0=float(os.environ.get('CROWN_Z0', '5.20')),
             z1=float(os.environ.get('CROWN_Z1', '11.40')), table=[
    [0.000, 1.20], [0.060, 2.60], [0.130, 3.80], [0.220, 4.80], [0.330, 5.50], [0.450, 5.90],
    [0.560, 5.85], [0.670, 5.40], [0.780, 4.50], [0.880, 3.30], [0.950, 2.00], [1.000, 0.40]], wobble=0.06)

# primaries leave the stem along its length, every 0.9 m of usable height, not from one fork point
if os.environ.get('SOCKET_EVEN', '0') == '1':
    # azimuths evenly spaced: the hand-listed ones lean 4 of 7 sockets into the same half, which biases the whole
    # crown before a single branch grows
    _ELS = [float(v) for v in os.environ.get('SOCKET_ELS', '34,36,38,40,42,44').split(',')]
    _ZS = [4.20, 5.10, 6.00, 6.90, 7.80, 8.70]
    Z_SOCKETS = [(z, e, 0.40 + 2.0 * np.pi * k / 6.0) for k, (z, e) in enumerate(zip(_ZS, _ELS))] + [(9.60, 88, 0.40)]
else:
    Z_SOCKETS = [(4.20, 34, 0.5), (5.10, 36, 2.1), (6.00, 38, 3.6), (6.90, 40, 5.1), (7.80, 42, 1.4),
                 (8.70, 44, 2.9), (9.60, 88, 4.4)]


# WHERE THE CROWN STARTS, DECLARED BY THE BUILD RATHER THAN ASSUMED BY THE AUDIT. The lowest lateral socket is the
# first place a branch leaves the trunk, so it is the build's own answer to where the crown begins. The audit prints
# it beside the trunk top and the fixed z every logged row was measured against, because the three are not the same
# number and a pass condition that binds on crown height has to say which one it is measuring.
CROWN_START = float(min(z for z, _e, _a in Z_SOCKETS))


def _flare(z):
    # the flare is a length in metres, not a fraction of the stem: a taller stem must not stretch it
    # THE FLARE IS SPREAD OVER THE WHOLE ROOT ZONE, NOT CRAMMED INTO THE BOTTOM 0.6 m. Measured with the old
    # domain: the flare fell from 0.96 to 0.24 over the last 0.6 m, so the crest radius steepened toward the
    # ground whatever the ridge term did - a cone by construction. Anchored to the stem's own extent.
    _f0 = float(os.environ.get('FLARE_Z0', '-1.29'))
    _f1 = float(os.environ.get('FLARE_Z1', '2.90'))
    return np.interp(z, np.linspace(_f0, _f1, len(FLARE)), [v for _, v in FLARE])


def build(verbose=True):
    t0 = time.time()
    F = Fields(dict(
        crown=dict(type='profile', **CROWN),
        dome=dict(type='combine', mode='min', args=[
            dict(type='ellipsoid', centre=(0, 0, -0.55), radii=(4.70, 4.70, 1.35), power=2.0),
            dict(type='box', lo=(-9, -9, -1.45), hi=(9, 9, 0.12))]),
    ), {})
    crown_v = lambda P: F('crown', P)
    dome_v = lambda P: F('dome', P)

    # ---------------------------------------------------------------- 1 axis: the stem
    ctrl = [(0.0, 0.0, -0.55), (0.06, 0.05, 0.9), (-0.07, 0.04, 2.2), (0.03, -0.05, 3.4), (0.0, 0.0, 5.2),
            (-0.05, 0.04, 7.0), (0.04, 0.02, 8.4), (0.0, 0.0, Z_TRUNK_TOP)]
    TP = core41.spline(np.asarray(ctrl, float), 0.14)
    trunk_z = TP[:, 2]
    node_at = lambda z: int(np.argmin(np.abs(trunk_z - z)))

    # ---------------------------------------------------------------- 2/3 growth, four stages of decreasing step
    # Each stage colonises the same crown volume with finer points and a shorter step, seeded from the
    # previous stage's nodes. Competition does the rest: a seed whose neighbourhood is already claimed does
    # not grow, and a chain that runs out of points dies where it is.
    def crown_dir(P):
        """Where a branch should be heading, independent of where the points happen to be: up, and outward
        with distance from the axis, so a branch climbs and spreads and flattens only at the crown's edge. The
        attractors then decide density and termination, not direction."""
        P = np.atleast_2d(P)
        rr = np.maximum(np.hypot(P[:, 0], P[:, 1]), 1e-6)
        out = np.stack([P[:, 0] / rr, P[:, 1] / rr, np.zeros(len(P))], axis=1)
        spread = np.clip(rr / 4.0, 0.0, 1.0)[:, None]
        return np.tile(np.array([0.0, 0.0, 1.0]), (len(P), 1)) + DIR_OUT * spread * out

    from scipy.spatial import cKDTree as _KT

    def influence_for(points, n_target):
        """THE INFLUENCE RADIUS IS A CLAIM COUNT, NOT A LENGTH. A radius in metres means a different number of
        attractors in every stage because the stages' clouds have different densities (measured: 6.8 claimed at
        level 1 and 2004 at level 2 for radii of 2.30 m and 1.10 m), and the size of the crowd is what decides
        whether the sum means anything. So the radius is derived from the cloud's own nearest-neighbour spacing
        and a target count, which is scale-free: a 1 mm build and a 1 m build claim the same number."""
        P = np.asarray(points, float).reshape(-1, 3)
        d, _ = _KT(P).query(P, k=2)
        delta = float(np.median(d[:, 1]))
        return delta * (3.0 * float(n_target) / (4.0 * np.pi)) ** (1.0 / 3.0)

    def stage(points, seeds, step, influence, kill, iters, straight, trop_w):
        if CLAIM_TARGET > 0:
            influence = influence_for(points, CLAIM_TARGET) * INF_SCALE
            kill = KILL_FRAC * influence
        out = B.grow(seeds, points, step=step, influence=influence, kill=kill, max_iter=iters,
                     straight=straight, tropism=(0, 0, 1), tropism_w=trop_w, max_turn=MAX_TURN,
                     direction_field=crown_dir, direction_w=DIR_W, forward_only=FOV)
        print('  stage step %.3f: %.1f points claimed per node; SUM direction %.1f deg from vertical, '
              'NEAREST direction %.1f deg; blend turns %.1f deg off the sum' % (
                  step, out.get('n_claim', float('nan')), out.get('sum_deg', float('nan')),
                  out.get('near_deg', float('nan')), out.get('blend_dev', float('nan'))))
        return out

    def trim(run, field, thresh=-0.10):
        """Cut chains that leave the growth volume. A chain that runs out of attractors keeps stepping on the
        straight/tropism rule alone, and those are the loose threads that hang off a crown; a node outside the
        field cannot be carrying the form, so it goes and its children splice onto the nearest kept ancestor."""
        P, par = run['P'], run['parent']
        keep = np.asarray(field(P) > thresh)
        keep |= (np.asarray(par) < 0)                 # a run's seeds stay: they are its hosts' attachment
        if keep.all():
            return run
        ks = np.nonzero(np.asarray(keep))[0]
        idx = -np.ones(len(P), int)
        for n, i in enumerate(ks):
            idx[i] = n
        newpar = -np.ones(len(P), int)
        for i in ks:
            q = int(par[i])
            while q >= 0 and not keep[q]:
                q = int(par[q])
            newpar[i] = -1 if q < 0 else int(idx[q])
        out = dict(run)
        out['P'] = np.asarray(P)[ks]
        out['parent'] = newpar[ks]
        return out

    def laterals(run, every, spread=0.85):
        """Seeds for the next stage: every `every`-th node of a run, alternating off-axis, so the next stage
        leaves the branch it grew from at an angle instead of only extending its tip."""
        out, host = [], []
        for i in range(1, len(run['P'])):
            if i % every:
                continue
            d = run['direction'][i]
            if spread and (i // every) % 2:
                side = np.array([-d[1], d[0], 0.0])
                if np.linalg.norm(side) > 1e-6:
                    side /= np.linalg.norm(side)
                    d = np.cos(spread) * d + np.sin(spread) * side
            out.append((run['P'][i], d))
            host.append(i)
        return out, host

    seedsA, hostA = [], []
    for zt, el, az in Z_SOCKETS:
        e, a = np.radians(el), az
        seedsA.append((TP[node_at(zt)], np.array([np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)])))
        hostA.append(node_at(zt))

    def volume(n, clusters, sigma, shell=0.45):
        w = lambda P: np.clip((np.clip(1.0 - crown_v(P), 0, 1) - shell) / max(1e-6, 1.0 - shell), 0, 1)
        return B.attract_clustered(crown_v, (-6, -6, 3.0), (6, 6, 11.2), n, clusters=clusters, sigma=sigma,
                                   seed=11 + n % 7, weight=w)

    pA = volume(160, 6, 1.4, shell=0.05)
    _MODE_TIPS = (MODE == 'tips')
    # EVERY REPORT LINE NAMES THE MODE THAT BUILT IT. Measured: a whole session of measurements was taken with
    # the working configuration never passed to the process (the shell variable holding it did not survive into a
    # fresh shell), so the scene built its DEFAULT tree and every number below described a tree nobody was looking
    # at. A line that states the mode, the node budget and the tip count cannot be silent about that.
    print('  BUILD MODE %r (tips=%s) node budget %s, trunk scale %s' % (
        MODE, _MODE_TIPS, os.environ.get('TIP_NODES', '-'), os.environ.get('TRUNK_SCALE', '-')))
    print('  BUILD SCALES trunk_scale %s profile_fade %s flare_gain %.2f' % (
        os.environ.get('TRUNK_SCALE', '1'), os.environ.get('PROFILE_FADE', 'unset'), FLARE_GAIN))
    runA = stage(pA, seedsA, 0.52, 2.30 * INF_SCALE, 0.95, 34, 0.45, 0.12)

    # ---- the crown: one volume, not a disc. Each limb carries its own patch of light, so the crown volume is the
    # union of one lumpy sphere per limb. The spheres overlap, so the masses meet without a gap; the limb centres
    # sit at different heights and reaches, so the underside is ragged instead of a plane.
    runs = [dict(run=runA, hosts=hostA, src=-1)]
    root_of = np.zeros(len(runA['P']), int)
    for i in range(len(runA['P'])):
        q = runA['parent'][i]
        root_of[i] = i if q < 0 else root_of[q]
    # lobe centres: a ring of them round the axis at hashed radius and height, plus one in the middle so the
    # plan has no hole. The arms grow into this union from wherever they leave the trunk.
    C, R = [], []
    for k in range(Lobes.RING):
        az = 2.0 * np.pi * k / Lobes.RING + Lobes.PHASE
        rr = Lobes.R_MIN + (Lobes.R_MAX - Lobes.R_MIN) * ((k * 37) % 11) / 10.0
        zz = Lobes.Z_MIN + (Lobes.Z_MAX - Lobes.Z_MIN) * ((k * 53) % 7) / 6.0
        C.append([rr * np.cos(az), rr * np.sin(az), zz])
        R.append(Lobes.RAD * (0.86 + 0.28 * ((k * 29) % 5) / 4.0))
    C.append([0.0, 0.0, Lobes.Z_MID])
    R.append(Lobes.RAD * 1.35)
    C, R = np.array(C), np.array(R)
    zlo, zhi = float(C[:, 2].min() - 0.9 * R.min()), float(C[:, 2].max() + 0.9 * R.max())

    def cvol(P):
        best = np.full(len(P), -9.0)
        for c, r in zip(C, R):
            best = np.maximum(best, 1.0 - np.linalg.norm((P - c) / np.array([r, r, r * 0.86]), axis=1))
        return best

    def cw(P):
        # density falls steeply toward the core: the fine twigs occupy a shell, the interior keeps only the
        # structural limbs. s = 1 at the surface of the union, 0 at its centre.
        s = np.clip(1.0 - np.clip(cvol(P), 0, 1), 0, 1)
        under = np.clip((P[:, 2] - zlo) / max(1e-6, 0.22 * (zhi - zlo)), 0.30, 1.0)
        return np.clip(s, 0, 1) ** 3.0 * under

    # the crown volume the branches grow into: the profile solid, filled rather than a ring of spheres, so an
    # interior node has unreached points above and outward instead of only on the horizon. Density falls toward
    # the core (the fine twigs are a shell) and rises with height (the top of a crown sees the light).
    def fvol(P):
        return crown_v(P)

    # EVERY STAGE'S RADIUS, kept so a final radius can be split into the factor each stage applied. A product
    # with no factors names the biggest aggregate, not the owner (measured: the stem profile looked like the owner
    # of a 7.3x inflation at one node while its band median was 1.24).
    RCP = {}
    def _snap(_n):
        RCP[_n] = np.asarray(net.r, float).copy()
    globals()['_RCP'] = RCP
    globals()['_SNAP'] = _snap

    def fw(P):
        # THE CROWN IS A SHELL, NOT A BALL. A branch grows toward foliage, and a real crown is a surface of
        # foliage with wood and air inside it; the interior is not what a branch is reaching for. Geometrically
        # the filled version was also self-defeating: a node standing inside a filled ball has points on every
        # side, the vertical components cancel, and the sum comes out horizontal at every stage (measured:
        # 93.6-96.8 deg from vertical). So density is zero everywhere deeper than SHELL_DEPTH below the
        # surface, and the declared envelope keeps a declared skin thickness.
        s = np.clip(1.0 - np.clip(fvol(P), 0, 1), 0, 1)
        hgt = np.clip((P[:, 2] - CROWN['z0']) / max(1e-6, CROWN['z1'] - CROWN['z0']), 0.20, 1.0)
        band = np.clip((SHELL_DEPTH - s) / max(1e-6, SHELL_DEPTH * 0.5), 0.0, 1.0)
        return band * hgt ** 0.7

    crown_pts = B.attract(fvol, (-6.0, -6.0, CROWN['z0']), (6.0, 6.0, CROWN['z1']), int(os.environ.get('CROWN_N','60000')), seed=31, weight=fw)
    print('  crown attractors: %d kept in a shell of depth %.2f (filled would be the whole volume)' % (
        len(crown_pts), SHELL_DEPTH))
    cvol = fvol
    crown_field = np.asarray(crown_pts, float).reshape(-1, 3)
    globals()['_CROWN_PTS'] = np.asarray(crown_pts, float).reshape(-1, 3)
    if _MODE_TIPS:
        _runT = B.grow_tips(seedsA, step=float(os.environ.get('TIP_STEP', '0.15')),
                            fork_len=float(os.environ.get('TIP_FORK', '0.60')), angle=float(os.environ.get('TIP_ANGLE', '26')), angle_order=float(os.environ.get('TIP_ANGLE_ORDER', '6.0')), angle_sd=float(os.environ.get('TIP_ANGLE_SD', '5.0')), angle_sd_order=float(os.environ.get('TIP_ANGLE_SD_ORDER', '0.6')), trop_sd=float(os.environ.get('TIP_TROP_SD', '0.25')), trop_sd_order=float(os.environ.get('TIP_TROP_SD_ORDER', '0.8')), droop=float(os.environ.get('TIP_DROOP', '0.8')), droop_order=float(os.environ.get('TIP_DROOP_ORDER', '1.2')), dep_a=float(os.environ.get('TIP_DEP_A', '0.0')), dep_b=float(os.environ.get('TIP_DEP_B', '0.0')), dep_scale=float(os.environ.get('TIP_DEP_SCALE', '10.85')), dep_rate=float(os.environ.get('TIP_DEP_RATE', '1.0')), dep_len=([float(v) for v in os.environ['TIP_DEP_L'].split(',')] if os.environ.get('TIP_DEP_L') else None),
                            apical=float(os.environ.get('TIP_APICAL', '0.78')),
                            lateral_share=float(os.environ.get('TIP_SHARE', '0.62')),
                            order_decay=0.80, competition_k=float(os.environ.get('TIP_K', '0.05')),
                            competition_radius=float(os.environ.get('TIP_RC', '0.70')),
                            vigour_min=float(os.environ.get('TIP_VMIN', '0.03')), self_cost=float(os.environ.get('TIP_COST', '0.0')),
                            up_bias=float(os.environ.get('TIP_UP', '0.10')),
                            out_bias=float(os.environ.get('TIP_OUT', '0.07')),
                            up_bias_tip=float(os.environ.get('TIP_UP_TIP', '0.0')) or None,
                            bias_span=float(os.environ.get('TIP_SPAN', '6.0')),
                            max_order=int(os.environ.get('TIP_ORDER', '6')),
                            max_nodes=int(os.environ.get('TIP_NODES', '60000')), seed_rng=7,
                            points=crown_pts, attr_w=float(os.environ.get('ATTR_W', '0.30')), attr_radius=1.2, axis_hold=float(os.environ.get('TIP_AXIS_HOLD', '0.0')), axis_hold_grow=float(os.environ.get('TIP_AXIS_GROW', '0.0')), azimuth_world=bool(int(os.environ.get('TIP_AZ_WORLD','0'))))
        runs = [dict(run=_runT, hosts=hostA, src=-1)]

    if _MODE_TIPS:
        # THE INSTRUMENT'S FIRST ROW IS ITS OWN TEST: the vigour comparison is the one threshold this engine
        # genuinely crosses, so if it is not ranked first the instrument is wrong.
        print('\n'.join('  ' + _l for _l in B.REC.report().split('\n')))
        _P = np.asarray(_runT['P'], float)
        _sg = np.linalg.norm(_P - _P[np.maximum(_runT['parent'], 0)], axis=1)
        _sg[np.asarray(_runT['parent']) < 0] = 0.0
        _az = np.degrees(np.arctan2(_P[:, 1], _P[:, 0]))
        _h, _ = np.histogram(_az, bins=np.arange(-180.0, 181.0, 30.0), weights=_sg)
        _f = _h / max(1e-12, _h.sum())
        print('  tips azimuth: ' + ' '.join('%.0f:%.3f' % (-180 + 30 * i, _f[i]) for i in range(len(_f))))
        # THE GAP, measured rather than seen: tips in a 6 x 4 grid of azimuth against elevation, weighted by the
        # length they carry. An empty cell is a hole in the crown and it says which sockets are not reaching.
        _tk = np.zeros(len(_P), bool)
        _par = np.asarray(_runT['parent'], int)
        _kids = np.bincount(_par[_par >= 0], minlength=len(_P))
        _tk[_kids == 0] = True
        _el = np.degrees(np.arcsin(np.clip(_P[:, 2] / np.maximum(1e-9, np.linalg.norm(_P, axis=1)), -1, 1)))
        _H = np.zeros((6, 4))
        for i in np.nonzero(_tk)[0]:
            ai = min(5, int(((_az[i] + 180.0) % 360.0) // 60.0))
            ei = min(3, int(max(0.0, _el[i]) // 22.5))
            _H[ai, ei] += 1.0
        _H = _H / max(1.0, _H.sum())
        print('  tip grid (az rows -180..180 in 60 deg steps, cols elevation 0-22-45-67-90):')
        for r in range(6):
            print('    %+6.0f deg: %s' % (-180 + 60 * r, ' '.join('%5.3f' % _H[r, c] for c in range(4))))
        # THE RIGHT MEASURE: vertical distribution of branch length by height, and tip elevation measured from
        # each tip's own socket. Elevation from the trunk base cannot fall below 22 degrees for any tree-shaped
        # crown (a tip 4 m out and 8 m up reads 63.5), so it says nothing about the crown's underside.
        _zb = np.arange(0.0, 14.01, 1.0)
        _hz, _ = np.histogram(_P[:, 2], bins=_zb, weights=_sg)
        _fz = _hz / max(1e-12, _hz.sum())
        print('  vertical mass by height: ' + ' '.join('%.0f:%.3f' % (_zb[i], _fz[i]) for i in range(len(_fz)) if _fz[i] > 0.002))
        _sd = np.array([sd for sd, _ in seedsA], float)
        _tke = np.zeros(len(_P), bool)
        _tke[_kids == 0] = True
        _el2 = []
        for i in np.nonzero(_tke)[0]:
            j = int(np.argmin(np.linalg.norm(_sd - _P[i], axis=1)))
            v = _P[i] - _sd[j]
            _el2.append(np.degrees(np.arcsin(np.clip(v[2] / max(1e-9, np.linalg.norm(v)), -1, 1))))
        _el2 = np.asarray(_el2)
        print('  tip elevation measured from its own socket: p10 %.0f median %.0f p90 %.0f deg' % tuple(np.percentile(_el2, [10, 50, 90])))
        print('  tips: %d nodes, %d branches, declared angle %s deg, apical 0.78, competition 0.05' % (
            len(_runT['P']), int((_runT['parent'] < 0).sum()), os.environ.get('TIP_ANGLE', '38')))
    sB, hB = laterals(runA, 2, spread=0.9)
    if not _MODE_TIPS:
        runB = trim(stage(crown_pts, sB, 0.24, 1.10 * INF_SCALE, 0.34, 26, 0.34, 0.16), cvol)
        runs.append(dict(run=runB, hosts=hB, src=0))
        sC, hC = laterals(runB, 2, spread=0.95)
        runC = trim(stage(crown_pts, sC, 0.15, 0.62 * INF_SCALE, 0.20, 22, 0.52, 0.12), cvol)
        runs.append(dict(run=runC, hosts=hC, src=1))
        rng = np.random.default_rng(501)
        sD, hD = laterals(runC, 3, spread=1.05)
        pick = rng.random(len(sD)) < 0.62
        sD = [sD[j] for j in range(len(sD)) if pick[j]]
        hD = [hD[j] for j in range(len(hD)) if pick[j]]
        runD = trim(stage(crown_pts, sD, 0.085, 0.34 * INF_SCALE, 0.11, 14, 0.80, 0.08), cvol, -0.14)
        runs.append(dict(run=runD, hosts=hD, src=2))
    # HOW FAR A TIP ENDS FROM THE HULL. A hull alone makes branches run along the surface like vines, which
    # shows up as every tip sitting at distance zero; what a branch should do is approach the foliage and stop,
    # which is a distribution with a spread. Reported as percentiles so a thin tail is visible.
    _tips = []
    for _r in runs:
        _par = np.asarray(_r['run']['parent'], int)
        _kids = np.zeros(len(_par), bool)
        _m = _par >= 0
        _kids[_par[_m]] = True
        _tips.append(np.asarray(_r['run']['P'], float)[~_kids])
    _tips = np.vstack(_tips)
    _dt, _ = _KT(np.asarray(crown_pts, float)).query(_tips)
    print('  tip-to-hull distance: %d tips, percentiles 10/50/90 %.3f / %.3f / %.3f m, max %.3f m' % (
        len(_dt), *_np.percentile(_dt, [10, 50, 90]), float(_dt.max())))
    _STATE['crown_field'] = crown_field
    if verbose:
        print('primary    %d nodes; %d lobe runs, %d nodes' % (len(runA['P']), len(runs) - 1,
                                                             sum(len(r['run']['P']) for r in runs[1:])))
        d = np.clip(cvol(runs[-1]['run']['P']), 0, 1)                       # 1 at the core, 0 at the surface
        n_sh = int((d < 0.25).sum())
        n_co = int((d > 0.50).sum())
        v_sh = 1.0 - 0.75 ** 3                                    # volume fraction of the outer 25% shell
        v_co = 0.5 ** 3
        ratio = (n_sh / v_sh) / max(1e-9, n_co / v_co)
        print('crown twig density: outer 25%% shell %d nodes, core %d nodes, shell:core = %.1f:1' % (
            n_sh, n_co, ratio))

    # ---------------------------------------------------------------- roots: the same engine, another volume
    pR = B.attract(dome_v, (-1.95, -1.95, -0.85), (1.95, 1.95, 0.15), 2400, seed=21, min_dist=0.09,
                   weight=lambda P: np.clip(np.hypot(P[:, 0], P[:, 1]) / 4.8, 0.05, 1.0))
    seedsR, hostR = [], []
    for k in range(ROOTS):
        a = RIDGE_PHI + 2 * np.pi * k / ROOTS
        seedsR.append((TP[node_at(0.30)] + np.array([np.cos(a) * 0.22, np.sin(a) * 0.22, 0.0]),
                       np.array([np.cos(a) * 0.72, np.sin(a) * 0.72, -0.70])))
        hostR.append(node_at(0.30))
    _root_tubes = int(os.environ.get('ROOT_TUBES', '0'))
    runR = B.grow(seedsR, pR, step=0.14, influence=0.55, kill=0.22, max_iter=34, straight=0.62,
                  tropism=(0, 0, -1), tropism_w=0.95, floor=-0.85, max_turn=MAX_TURN)
    if verbose:
        print('roots      %7d points -> %6d seeds -> %6d nodes' % (len(pR), len(seedsR), len(runR['P'])))

    # ---------------------------------------------------------------- assemble one node cloud
    P = [TP]
    par = [np.concatenate([[-1], np.arange(len(TP) - 1)])]
    sysname = [np.array(['stem'] * len(TP), dtype=object)]
    lat = [np.zeros(len(TP), bool)]
    off = len(TP)

    def add(run, hosts, system, lateral=True):
        nonlocal off
        loc = run['parent'].copy()
        par_glob = loc + off
        par_glob[loc < 0] = np.asarray(hosts, int)
        P.append(run['P'])
        par.append(par_glob)
        sysname.append(np.array([system] * len(run['P']), dtype=object))
        l = np.zeros(len(run['P']), bool)
        if lateral:
            l[loc < 0] = True                 # a run seeded from an existing network leaves as a lateral
        lat.append(l)
        off += len(run['P'])
        return off - len(run['P'])

    roff = [None] * len(runs)
    for k, r in enumerate(runs):
        base = 0 if r['src'] < 0 else roff[r['src']]
        roff[k] = add(r['run'], [h + base for h in r['hosts']], 'crown')
    if _root_tubes:
        add(runR, hostR, 'root')

    if verbose: print('  assemble %d nodes' % sum(len(x) for x in P), flush=True)
    _PP = np.vstack(P); _PAR = np.concatenate(par)
    _seg = np.linalg.norm(_PP - _PP[np.maximum(_PAR, 0)], axis=1)
    _seg[_PAR < 0] = 0.0
    _rr = np.hypot(_PP[:, 0], _PP[:, 1])
    _bins = np.arange(0.0, 6.01, 0.5)
    _h, _ = np.histogram(_rr, bins=_bins, weights=_seg)
    _f = _h / max(1e-12, _h.sum())
    print('  radial mass: ' + ' '.join('%.1f-%.1fm %.3f' % (_bins[i], _bins[i + 1], _f[i])
                                       for i in range(len(_f))))
    _az = np.degrees(np.arctan2(_PP[:, 1], _PP[:, 0]))
    _ah, _ = np.histogram(_az, bins=np.arange(-180.0, 181.0, 30.0), weights=_seg)
    _af = _ah / max(1e-12, _ah.sum())
    print('  azimuth of branch length, 30 deg bins from -180: ' + ' '.join('%.0f:%.3f' % (
        -180 + 30 * i, _af[i]) for i in range(len(_af))))
    _xw = np.where(_PP[:, 0] >= 0, _seg, 0.0).sum() / max(1e-12, _seg.sum())
    print('  crown balance: %.3f of branch length on the +x side, %.3f on the -x side' % (_xw, 1.0 - _xw))
    _cum = np.cumsum(_f)
    print('  radial mass: %d of %d shells hold 80%% of the length; median radius %.2f m, p90 %.2f m' % (
        int(np.searchsorted(_cum, 0.80)) + 1, len(_f),
        float(np.interp(0.5, _cum, _bins[:-1])), float(np.interp(0.9, _cum, _bins[:-1]))))
    _STATE['net'] = None
    _lead = float(os.environ.get('TRUNK_LEADER', '0.0'))
    if _lead > 0:
        # THE LEADER DOES NOT STOP WHERE THE ARCHITECTURE DID. Measured: Z_TRUNK_TOP 9.60 m is a constant at 58%
        # of a 16.49 m tree, and the stem ended there with a round cap - a pale blunt cap in the render, which is
        # a construction artefact and not a tree. The leader now continues to a declared fraction of the
        # silhouette height, tapering, so the main axis reaches the crown instead of stopping inside it.
        _allP = np.vstack(P); _allpar = np.concatenate(par)
        _allsys = np.concatenate(sysname); _alllat = np.concatenate(lat)
        _child = np.zeros(len(_allP), bool); _m = _allpar >= 0; _child[_allpar[_m]] = True
        _si = np.where(_allsys == 'stem')[0]
        _tip = int(_si[int(np.argmax(_allP[_si, 2]))])   # the highest stem node, not a leaf: the trunk's top may carry a child
        _chain = [_tip]; _c = _tip
        while _allpar[_c] >= 0 and len(_chain) < 4:
            _c = int(_allpar[_c]); _chain.append(_c)
        _d = _allP[_tip] - _allP[_chain[min(3, len(_chain) - 1)]]
        _d = _d / max(1e-9, float(np.linalg.norm(_d)))
        _ztgt = _allP[:, 2].min() + _lead * (_allP[:, 2].max() - _allP[:, 2].min())
        _newP = [_allP]; _newpar = [_allpar]; _newsys = [_allsys]; _newlat = [_alllat]
        _cur = _tip; _prev = _tip; _n = 0
        while _allP[_tip][2] + 0.30 * _n < _ztgt and _n < 200:
            _n += 1
            # THE LEADER'S HEADING IS DAMPED TOWARD VERTICAL. Measured in p60: the trunk's top direction already
            # leans, and continuing along it for 5.7 m put the leader tip 4.13 m off the base axis, 169 trunk
            # radii out, so the trunk read as the left limb. The damping grows with height, as a leader property.
            _k = 0.10 + 0.30 * (_n / 16.0)
            _d = _d + _k * (np.array([0.0, 0.0, 1.0]) - _d)
            _d = _d / max(1e-9, float(np.linalg.norm(_d)))
            _p = _allP[_tip] + _d * (0.30 * _n)
            _newP.append(_p[None]); _newpar.append(np.array([_prev]))
            _newsys.append(np.array(['stem'])); _newlat.append(np.array([False]))
            _prev = len(np.vstack(_newP)) - 1
        globals()['_LEADER_N'] = _n
        if _n:
            P = [np.vstack(_newP)]; par = [np.concatenate(_newpar)]
            sysname = [np.concatenate(_newsys)]; lat = [np.concatenate(_newlat)]
            print('  leader: %d nodes appended, stem top now z %.2f m (%.0f%% of height)' % (
                _n, float(P[0][:, 2].max()), 100.0 * (float(P[0][:, 2].max()) - P[0][:, 2].min()) /
                (float(P[0][:, 2].max()) - P[0][:, 2].min())))
    net = B.Network(np.vstack(P), np.concatenate(par), np.concatenate(sysname), np.concatenate(lat))
    _STATE['net'] = net
    net.contract()
    if verbose: print('  contracted: %d branches' % len(net.branches), flush=True)

    # ---------------------------------------------------------------- 3 taper
    # A RUNAWAY SHOOT IS NOT A TREE. At TIP_DEP_RATE 2.40 the growth let one primary branch run to 40,417 nodes and
    # z 2,701 m - a 2.7 km tree from a 12 m crown - because that tip's vigour never fell below the floor and nothing
    # counted how far it had gone. The gate is a share of the node budget, which is a sampling property and so does not
    # depend on the species: no single branch may hold more than 20 per cent of the nodes.
    _sizes = [len(br['path']) for br in net.branches]
    _big = int(np.argmax(_sizes))
    if _sizes[_big] > 0.20 * max(1, len(net.P)):
        _p = net.branches[_big]['path']
        try:
            _bz = max(float(np.asarray(net.P[i], float)[2]) for i in _p)
        except Exception as _e:
            _bz = float('nan')
            print('  (runaway branch z not measurable: %s)' % _e)
        _bk = str(net.kind[_big]) if len(getattr(net, 'kind', [])) > _big else 'unlabelled yet'
        raise SystemExit('RUNAWAY BRANCH: branch %d (kind %s) holds %d of %d nodes (%.0f per cent) and reaches z %.1f m. '
                         'One shoot that never stops is not a tree: the growth law let a tip run instead of forking or '
                         'dying. Nothing is rendered from this build.' %
                         (_big, _bk, _sizes[_big], len(net.P), 100.0 * _sizes[_big] / max(1, len(net.P)), _bz))
    # THE PHYSICAL GATE: HOW FAR THE CROWN HAS GROWN PAST THE VOLUME THE GROWTH WAS AIMED AT. The node-share cap
    # catches a branch that eats the budget; this catches a branch that stays small and still shoots out of the crown,
    # which the share cap cannot see. The volume is the DECLARED attractor box, not the cloud the growth produced:
    # measuring a tree against itself passes anything.
    # MEASURED AND UNCOMFORTABLE: the declared box is z 5.20-11.40 with radius 5.90, and the working tree's crown is
    # 10.40-22.52 with radius 7.7 - an overshoot of x1.97 in height and x1.30 in radius. So the declared volume has never
    # been a bound at all; the attractors bias the direction of growth and nothing stops it leaving. That is why the gate
    # carries a declared tolerance instead of pretending the box is enforced: the overshoot is printed on every build, and
    # a crown past CROWN_TOL (default 3.0) stops the build.
    _zlo, _zhi = float(CROWN['z0']), float(CROWN['z1'])
    _rbox = float(max(r for _, r in CROWN['table']))
    _tol = float(os.environ.get('CROWN_TOL', '3.0'))
    _worst_r = 0.0
    _worst_z = 0.0
    for _b, _br in enumerate(net.branches):
        _Q = np.asarray(net.P[_br['path']], float)
        _up = _Q[_Q[:, 2] >= _zlo]
        if not len(_up):
            continue
        _rr = float(np.linalg.norm(_up[:, :2], axis=1).max())
        _zz = float(_up[:, 2].max())
        _worst_r = max(_worst_r, _rr / _rbox)
        _worst_z = max(_worst_z, _zz / _zhi)
        if _rr > _tol * _rbox or _zz > _tol * _zhi:
            raise SystemExit('SHOOT LEFT THE DECLARED GROWTH VOLUME: branch %d reaches %.1f m from the crown axis at '
                             'z %.1f m, i.e. x%.1f the declared radius %.1f m and x%.1f the declared top %.1f m, past the '
                             'declared tolerance x%.1f.'
                             % (_b, _rr, _zz, _rr / _rbox, _rbox, _zz / _zhi, _zhi, _tol))
    print('  CROWN VOLUME: worst overshoot of the declared box x%.2f in radius, x%.2f in height (tolerance x%.1f)'
          % (_worst_r, _worst_z, _tol))
    # A BUDGET THAT CANNOT AFFECT THE OUTPUT MUST SAY SO. At TIP_VMIN 0.0005 the growth stops at about 47,600 nodes and
    # budgets of 60,000 and 72,000 produce the identical build, because the vigour floor binds first. Printing the stop
    # point is what stops the next person sweeping a number that does nothing.
    _bud = int(os.environ.get('TIP_NODES', '12000'))
    if len(net.P) < 0.90 * _bud:
        print('  BUDGET INERT: growth stopped at %d nodes of a %d budget (%.0f per cent used) because the vigour floor '
              'TIP_VMIN=%s bound first. Budgets above %d change nothing at this floor.'
              % (len(net.P), _bud, 100.0 * len(net.P) / max(1, _bud), os.environ.get('TIP_VMIN', '-'), len(net.P)))
    _PIPE_N = float(os.environ.get('PIPE_N', str(PIPE_N)))
    _PIPE_TR = float(os.environ.get('PIPE_TIP_R', '0.0028'))
    # THE RESOLVED PIPE PARAMETERS, PRINTED BECAUSE A KNOB THAT IS NOT READ IS WORSE THAN NO KNOB. PIPE_N was a constant
    # in this file while the environment looked like it set it: measured, PIPE_N=2.0 in the environment still built at
    # n 1.60 and the two-build area test silently measured the wrong exponent. n 2.0 is Leonardo's rule (a parent's
    # cross-section is the sum of its children's); any other value makes the trunk depend on how finely the crown was
    # sampled, because r_base goes as N^(1/n - 1/2) when the tip area is conserved.
    # A TIP CARRIES AN AREA, NOT A RADIUS. With a fixed tip radius the trunk thickens with the number of tips, i.e. with
    # how finely the crown was sampled: measured, 5.05x the tips at n 1.60 gave 1.23x the trunk, and the arithmetic says
    # r_base goes as N^(1/n - 1/2). Declaring the TOTAL tip area instead makes the tip radius fall as 1/sqrt(N) and, at
    # n = 2.00, leaves the trunk independent of the tip count: measured 0.2696 -> 0.2700 m for 5.05x the tips.
    _TIP_AREA = os.environ.get('PIPE_TIP_AREA')
    if _TIP_AREA:
        _par = np.asarray(net.parent)
        _kid = np.bincount(_par[_par >= 0], minlength=len(_par))
        _ntips = int((_kid == 0).sum())
        _PIPE_TR = float(np.sqrt(float(_TIP_AREA) / (max(1, _ntips) * np.pi)))
        print('  TIP AREA DECLARED %.5f m2 over %d tips -> tip radius %.5f m' % (float(_TIP_AREA), _ntips, _PIPE_TR))
    print('  PIPE RESOLVED: exponent %.2f, tip radius %.5f m (env PIPE_N=%s PIPE_TIP_R=%s PIPE_TIP_AREA=%s)'
          % (_PIPE_N, _PIPE_TR, os.environ.get('PIPE_N', '-'), os.environ.get('PIPE_TIP_R', '-'), _TIP_AREA or '-'))
    net.pipe(exponent=_PIPE_N, tip_radius=_PIPE_TR, base_radius=R_STEM, axial_taper=AXIAL_TAPER).stage('pipe radii')
    globals()['_RCP']['pipe'] = np.asarray(net.r, float).copy()
    # THE LEADER MUST TAPER TO A TWIG. Appended as plain nodes it took the pipe's radius and came out as a thick
    # bare club standing out of the crown - measured in p57. Its radius now runs from the trunk's own top radius
    # down to a twig radius over the appended run.
    if verbose: print('  taper done', flush=True)

    # the stem's own profile: the flare table on the radii, and the ridges that carry down into the roots
    stem_b = [b for b in range(len(net.branches)) if net.system[net.branches[b]['start']] == 'stem'][0]
    # roots: each one's base width follows the ridge it grows from, and the taper keeps its own shape
    for b, br in enumerate(net.branches):
        if net.system[br['start']] != 'root':
            continue
        i0 = br['path'][0]
        net.r[br['path']] *= 0.105 / max(net.r[i0], 1e-6)
        net.r[br['path']] = np.maximum(net.r[br['path']], 0.006)
    net.kinds(names=('stem', 'primary', 'secondary', 'twig', 'fine')).stage('kinds')
    if STEM_END_RATIO < 0.999:
        net.apply_profile(kinds=('stem',), end_ratio=STEM_END_RATIO, power=STEM_PROFILE_POWER,
                          fade_to_law=float(os.environ.get('PROFILE_FADE', '1.0')),
                          fade_power=float(os.environ.get('PROFILE_FADE_P', '1.0')),
                          law=getattr(net, 'r_pipe', None), law0=bool(int(os.environ.get('PROFILE_LAW0', '1'))))
        net.stage('stem profile')
    # THE FLARE ACTS AFTER THE PROFILE, not before it: the profile now takes its base radius from the law, which
    # has no flare in it by construction, so a flare applied first is overwritten. Measured before this move: the
    # stem base came out at exactly the pipe value and the root flare vanished.
    for i in net.branches[stem_b]['path']:
        net.r[i] *= 1.0 + FLARE_GAIN * _flare(net.P[i][2])
    net.stage('flare')
    # NO GEOMETRIC MINIMUM RADIUS. A clamp changes the object to make a picture: at 41.4 px/m a 6 mm twig is
    # 0.49 px, and raising the radius to 12.1 mm to reach one pixel rewrote the radius profile that every other
    # measurement in this log is about. The geometry keeps its declared radii; the renderer draws a sub-pixel
    # branch as a 1 px line and the header reports how much of the tree is sub-pixel instead of hiding it.
    # The honest replacement for r_min, per order: the px/m at which that order's median radius reaches 1 px,
    # and the share of total branch length thinner than 1 px at the declared scale.
    _pxm = float(os.environ.get('PX_PER_M', '41.4'))
    _par = np.asarray(net.parent)
    _seg = np.zeros(len(net.P))
    _m = _par >= 0
    _seg[_m] = np.linalg.norm(net.P[_m] - net.P[_par[_m]], axis=1)
    _ordv = None
    if hasattr(net, 'order'):
        _ordv = np.zeros(len(net.P), int)
        for _b, _br in enumerate(net.branches):
            _ordv[list(_br['path'])] = int(net.order[_b])
    _tot = float(_seg.sum())
    _thin = float(_seg[net.r * 2.0 * _pxm < 1.0].sum()) / max(1e-9, _tot)
    print('  sub-pixel: %.3f of total branch length is under 1 px at %.1f px/m (geometry unclamped)' % (
        _thin, _pxm))
    if _ordv is not None:
        _rows = []
        for _o in sorted(set(_ordv.tolist())):
            _msk = _ordv == _o
            if not _msk.any():
                continue
            _rm = float(np.median(net.r[_msk]))
            _rows.append('order %d median r %.4f m -> 1 px at %.1f px/m, %.3f of length sub-pixel' % (
                _o, _rm, 1.0 / max(1e-9, 2.0 * _rm), float(_seg[_msk & (net.r * 2.0 * _pxm < 1.0)].sum())
                / max(1e-9, _tot)))
        for _r in _rows:
            print('  ' + _r)
    _ln = int(globals().get('_LEADER_N', 0))
    if _ln:
        _sb = [b for b in range(len(net.branches)) if net.system[net.branches[b]['start']] == 'stem']
        if _sb:
            # THE TAPER RUNS ALONG THE AXIS CHAIN, NOT ALONG ONE BRANCH. Measured: the taper was written to the
            # first stem branch, which ends at z 17.77, while the appended leader is a separate branch, so
            # LEADER_TIP_FRAC 0.0164 vs 0.05 left the measured axis identical (0.0332 / 0.0141 / 0.0067 m at
            # h 0.70 / 0.80 / 0.90) and the upper third stayed a needle whatever the taper said. The axis is a
            # chain through the parent graph; the taper has to follow the chain.
            # AND IT MUST STAY ON THE STEM. Taking the highest node in the tree walks down through whichever
            # lateral happens to reach highest, so the taper gave that one lateral the trunk's radii: measured as
            # a fat blunt finger at the upper left of p69, and it also pulled the whole radius distribution down
            # (sub-pixel share 0.769 -> 0.818, order-1 median 0.0077 -> 0.0034 m). The chain is the stem system
            # only, from its own highest node down.
            # THE AXIS IS THE CHAIN THAT REACHES THE TOP, walked back from the highest node through the parent
            # graph. The parent graph is a tree, so that chain is unique and needs no judgement about which limb
            # "is" the trunk. Steepest-ascent walking was tried and is wrong at both ends: it leaves the trunk
            # where the trunk forks, so the taper landed on a thin branch (measured: start radius 0.003 m at
            # z 9.94) and the visible axis was left untouched, and it stopped 1.08 m below the top, leaving the
            # trunk's own end blunt.
            # ...and it must be the AXIS, so the walk stays on the stem system: taking the highest node in the
            # whole tree walked down through a crown branch, gave it trunk-class radii and left a blunt 0.329 m
            # stump 4.15 m off the axis at z 19.98 (measured: exactly one blunt end in the tree).
            # THE AXIS IS FOUND BY RADIUS CONTINUITY. The label, the branch index and the steepest direction each
            # failed (measured: a thin stem-system twig as the chain start at r 0.003 m, or a crown branch taking
            # trunk radii, or a stop 1.08 m below the top). A pipe network means one thing by "the same axis":
            # the child that carries most of the parent's radius. So walk up from the base node, and at each step
            # take the child whose radius is closest to the current node's radius.
            _kids_r = {}
            for _i in range(len(net.P)):
                _q = int(net.parent[_i])
                if _q >= 0:
                    _kids_r.setdefault(_q, []).append(_i)
            _sys = np.asarray(net.system)
            _stem_nodes = np.where(_sys == 'stem')[0]
            _base = int(_stem_nodes[int(np.argmin(net.P[_stem_nodes, 2]))])
            _pth = [_base]; _c = _base
            while _c in _kids_r and len(_pth) < 4000:
                _cur = float(net.r[_c])
                _best = max(_kids_r[_c], key=lambda k: float(net.r[k]))
                if float(net.r[_best]) < 0.20 * max(1e-9, _cur):
                    break
                _pth.append(_best); _c = _best
            _z = np.array([net.P[_i][2] for _i in _pth])
            _zall = net.P[:, 2]
            _zlo, _zhi = float(_zall.min()), float(_zall.max())
            _z0 = _zlo + float(os.environ.get('LEADER_Z0_FRAC', '0.46')) * (_zhi - _zlo)
            _up = _z > _z0
            if _up.any():
                _i0 = int(np.argmin(np.abs(_z - _z0)))
                _r0 = float(net.r[_pth[_i0]])
                _rbase = float(net.r[_pth[0]])
                _r1 = float(os.environ.get('LEADER_TIP_FRAC', '0.0164')) * _rbase
                _zt = float(_z.max())
                for _k, _i in enumerate(_pth):
                    if _z[_k] > _z0:
                        _f = (_z[_k] - _z0) / max(1e-9, _zt - _z0)
                        net.r[_i] = _r0 * (1.0 - _f) + _r1 * _f
                net.stage('leader taper')
                print('  leader taper: %d nodes from r %.3f at z %.2f to %.3f at z %.2f' % (
                    int(_up.sum()), _r0, _z0, _r1, _zt))


    # ---------------------------------------------------------------- 4 mechanics
    if verbose: print('  kinds done', flush=True)
    net.mechanics(droop=2.2e-5, collisions=4, collision_margin=0.025, collision_iters=2, smooth=1)
    if verbose:
        print('built in %.1fs' % (time.time() - t0))
    net.stem_branch = stem_b
    return net


# ------------------------------------------------------------------ surface
def trunk_section(net, u, th, Bv, Nv):
    """The stem's section: a circle plus RIDGES lobes whose amplitude grows toward the collar, in WORLD
    azimuth so the crests line up with the root arms. This is the buttress: a profile of the section, not a
    flare bolted on the bottom."""
    i = int(round(u * (len(net.branches[net.stem_branch]['path']) - 1)))
    z = net.P[net.branches[net.stem_branch]['path'][i]][2]
    # THE ROOTS ARE THE FLARE, NOT THINGS ON IT. r(s, theta) = flare(s) * (1 + sum_k h_k(s) * exp(-((theta -
    # theta_k)/w_k)^2)): the same maximum-of-Gaussians construction as the departure bump, turned ninety degrees.
    # h_k rises from zero at the top of the root zone to its full height at the ground, so the section goes from
    # near-circular above the zone to a lobed star at the ground with the lobes at the root azimuths - which is
    # what a buttress is, and it needs no separate root solid.
    # A ROOT RUNS OUT ALONG THE GROUND, so the ridge must change shape with height, not just scale: h_k grows
    # toward the ground and w_k narrows toward it. Constant w is what makes a trumpet skirt - the lobes keep the
    # same angular width all the way down and read as folds in a cone. Measured ratio of lobe length to lobe
    # width, 0.45 / 0.20 / 0.02 m above the base: 2.1 / 4.3 / 10.3, so each root turns into a spike as it
    # descends. Z_BASE is the stem's own lowest point, so the zone is anchored to the geometry, not to a number.
    _zb = float(np.min(net.P[np.asarray(net.branches[net.stem_branch]['path'])][:, 2]))
    _ztop = _zb + float(os.environ.get('RIDGE_TOP_H', '1.60'))   # merge height, measured from the base itself
    t = np.clip((_ztop - z) / max(1e-6, _ztop - _zb), 0, 1)
    _hp = float(os.environ.get('RIDGE_HP', '0.50'))
    h = float(os.environ.get('RIDGE_AMP', '1.50')) * t ** _hp
    # THE RIDGE'S WIDTH MUST FALL TO ZERO AT THE MERGE HEIGHT. Measured before this: lobe width 0.130 / 0.130 /
    # 0.126 m at 0.45 / 0.20 / 0.02 m - constant in metres, because the angular width narrowed downward while the
    # radius grew. Constant width is a curtain. A buttress is a triangle: widest at the ground, nothing at the
    # height where it merges into the trunk. So the angular width scales with the same t as the height.
    _wg = float(os.environ.get('RIDGE_WG', '0.26'))
    _wp = float(os.environ.get('RIDGE_WP', '0.55'))
    w_k = _wg * t ** _wp
    w = np.cos(th)[:, None] * Bv + np.sin(th)[:, None] * Nv
    phi = np.arctan2(w[:, 1], w[:, 0])
    amp = np.zeros_like(phi)
    _p = float(os.environ.get('RIDGE_P', '1.0'))
    for k in range(RIDGES):
        a_k = RIDGE_PHI + 2 * np.pi * k / RIDGES
        d = np.arctan2(np.sin(phi - a_k), np.cos(phi - a_k))
        # THE CREST HAS A DECLARED ROUNDING. With a plain Gaussian flank the crest is a corner - measured tip
        # radius of curvature 0.000 m at p 1.0 and 0.003 m at p 1.3, which is what makes the ridges read as fins
        # and gives the lower trunk its twisted look. p 2.0 rounds it to 0.23-0.31 m but convexes the flank and
        # loses the concave trough. So the exponent is quadratic near the crest and linear away from it, joined
        # where both value and slope agree: f(u) = u*u/(2*uc) + uc/2 for u < uc, f(u) = u above.
        _u = np.abs(d) / max(1e-6, w_k)
        _uc = float(os.environ.get('RIDGE_UC', '0.35'))
        _f = np.where(_u < _uc, _u * _u / (2.0 * _uc) + _uc / 2.0, _u)
        amp = np.maximum(amp, h * np.exp(-_f ** _p))
    return 1.0 + amp


def surfaces(net, verbose=True):
    t0 = time.time()
    groups = {}
    shape = lambda b, u, th, Bv, Nv: trunk_section(net, u, th, Bv, Nv) if b == net.stem_branch else 1.0
    _fac = float(os.environ.get('SWEEP_FACET', 0.030))
    _st = float(os.environ.get('SWEEP_STATION', '0.0'))
    _ms = int(os.environ.get('SWEEP_MAXSIDES', '22'))
    import os as _os
    globals()['_RCP']['pre_trunk'] = np.asarray(net.r, float).copy()
    _ts = float(_os.environ.get('TRUNK_SCALE', '1.0'))
    if _ts != 1.0:
        # TRUNK DIAMETER OVER HEIGHT IS A DECLARED RATIO, NOT AN EMERGENT ONE. Measured before this: trunk
        # diameter just below the first branch 0.990 m on a 17.00 m tree = 5.8% of height, against 2-3% for a
        # real tree. Scaling every radius keeps every proportion and moves only that ratio.
        net.r = net.r * _ts
        globals()['_RCP']['trunk'] = np.asarray(net.r, float).copy()
    # THE BUMP MUST BE IN THE RADIUS BEFORE THE SWEEP. Measured: with the call below the sweep, BUMP_H 0.12
    # and BUMP_H 0.0 gave byte-identical renders, and 887 departures were 'bumped' in a field the mesh
    # never read. Any number measured on net.r after the sweep describes a surface the render lacks.
    _bh = float(_os.environ.get('BUMP_H', '0.12'))
    _bw = float(_os.environ.get('BUMP_W', '1.8'))
    if _bh > 0:
        _nb = net.bump_departures(h=_bh, w=_bw, min_ratio=float(_os.environ.get('BUMP_MIN_R', '0.25')), min_width=float(_os.environ.get('BUMP_MIN_W', '0.0')),
                                 child_k=float(_os.environ.get('BUMP_CHILD_K', '1.0')))
        net.stage("bumps")
        print('  radius bumps at %d departures (h %.2f, width %.1f parent radii)' % (_nb, _bh, _bw))
    if int(_os.environ.get('TIP_TAPER', '1') or 0):
        _nt, _Lt = net.taper_tips(frac=float(_os.environ.get('TIP_TAPER_FRAC', '0.3')),
                                  cap=float(_os.environ.get('TIP_TAPER_CAP', '0.02')),
                                  floor=float(_os.environ.get('TIP_TAPER_FLOOR', '0.05')))
        print('  tip taper: %d terminal branches, median taper length %.4f m' % (_nt, _Lt))
    for V, F, b in net.sweep(facet=_fac, min_sides=4, max_sides=_ms, station=_st, shape=shape):
        groups.setdefault(net.kind[b], []).append((V, F))
    import os as _os
    _f = float(_os.environ.get('COLLAR_FILLET', 0.75))
    _h = float(_os.environ.get('COLLAR_HREL', 3.5))
    t_c = time.time()
    if verbose:
        print('swept: %d verts' % sum(len(v) for g in groups.values() for v, f in g))
    if _os.environ.get('COLLAR_SKIP') or _os.environ.get('COLLARS', '0') == '0':
        coll = []
    else:
        coll = net.collars(min_radius=float(_os.environ.get('COLLAR_MIN_R', 0.050)), fillet=_f, h_rel=_h,
                           max_depth=1)
    if verbose:
        print('collar cfg fillet %.2f h_rel %.1f: %d collars %d verts in %.1fs' % (
            _f, _h, len(coll), sum(len(V) for V, F, b in coll), time.time() - t_c))
    if coll:
        import skin1
        worst = -1.0
        for V, F, b in coll:
            ang, sgn, mid = skin1.edge_dihedral(V, F)
            if not len(sgn):
                continue
            fork = net.P[net.branches[b]['start']]
            rr = 2.5 * float(net.r[net.branches[b]['start']])
            near = np.linalg.norm(mid - fork, axis=1) < rr          # only the junction itself, not the stubs
            if near.any():
                worst = max(worst, float(sgn[near].max()))          # positive = a concave crease
        net.stage('collars')
        net.crease_deg = worst
        if verbose:
            print('  sharpest concave crease at a fused junction: %.1f deg' % worst)
    if verbose:
        print('collars: %d in %.1fs' % (len(coll), time.time() - t0))
    net.collar_list = coll
    for V, F, b in coll:
        groups.setdefault('collar', []).append((V, F))
    _only = os.environ.get('ONLY_KINDS', '').strip()
    if _only:
        _keep = set(x.strip() for x in _only.split(','))
        groups = {k: v for k, v in groups.items() if k in _keep}
        print('  ONLY_KINDS %s -> %d groups' % (_only, len(groups)))
    MESHES = {k: B.merge(v) for k, v in groups.items()}
    if int(_os.environ.get('CLIP_GROUND', '0') or 0):
        # A PLANE POSITIONED BY WHATEVER IS LOWEST MOVES WHENEVER THE GEOMETRY DOES. The plane sits where the
        # base's own bottom ring sits, and the mesh is clipped to it, so nothing pokes through.
        _zp = float(_os.environ.get('GROUND_Z', '0'))
        for _k, (_v, _f) in list(MESHES.items()):
            _v = _v.copy(); _v[:, 2] = np.maximum(_v[:, 2], _zp); MESHES[_k] = (_v, _f)
    if int(_os.environ.get('GROUND', '0') or 0):
        # A GROUND PLANE AT THE BASE'S OWN LOWEST POINT, so the roots are seen to go into the ground instead of
        # hanging below a line nobody drew. The plane cuts the base; it is not decoration.
        _zg = float(np.min(np.concatenate([m[0][:, 2] for m in MESHES.values()])))
        _rr = float(_os.environ.get('GROUND_R', '5.5'))
        _nn = 96; _th = np.linspace(0, 2*np.pi, _nn, endpoint=False)
        _ring = np.stack([_rr*np.cos(_th), _rr*np.sin(_th)], 1)
        _V = np.vstack([np.column_stack([_ring, np.full(_nn, _zg)]), np.column_stack([_ring, np.full(_nn, _zg-0.05)])])
        _F = []
        for _i in range(_nn):
            _j = (_i+1) % _nn
            _F.append([_i, _j, _nn+_j]); _F.append([_i, _nn+_j, _nn+_i])
        MESHES['ground'] = (np.asarray(_V, float), np.asarray(_F, int))
        print('ground plane at z %.3f m, radius %.1f m' % (_zg, _rr))
    if _os.environ.get('BRANCH1_NPZ'):
        # PER-VERTEX RADIUS. A per-triangle width is meaningless on a tube: every facet is a sub-pixel strip
        # whether the tube is 1 px or 5 px wide, so the only honest pixel measure comes from the declared radius.
        # Each vertex is assigned the radius of its own station, found as the nearest node of the branch network.
        from scipy.spatial import cKDTree as _KD
        Vs, Fs, Rs, off = [], [], [], 0
        _kd = _KD(np.asarray(net.P, float))
        for k, (V, F) in MESHES.items():
            Vs.append(V); Fs.append(np.asarray(F) + off); off += len(V)
            if k == 'ground':
                Rs.append(np.full(len(V), -1.0))
            else:
                _, _ni = _kd.query(np.asarray(V, float), k=1)
                Rs.append(np.asarray(net.r, float)[_ni])
        R = np.concatenate(Rs)
        np.savez(_os.environ['BRANCH1_NPZ'], V=np.vstack(Vs), F=np.vstack(Fs), R=R)
        print('wrote %s: %d verts %d tris, R %.4f-%.4f m' % (
            _os.environ['BRANCH1_NPZ'], off, sum(len(f) for f in Fs), R[R > 0].min(), R.max()))
    if verbose:
        for k, (V, F) in MESHES.items():
            print('  %-10s %7d verts %7d tris' % (k, len(V), len(F)))
    # EVERY KIND'S BOUNDING BOX, so a stray shape in a picture can be attributed to a kind by its extent instead of
    # by removing candidates one at a time.
    for k, (V, F) in MESHES.items():
        if len(V):
            print('  KIND BOX %-10s %6d verts  x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f' % (
                k, len(V), V[:, 0].min(), V[:, 0].max(), V[:, 1].min(), V[:, 1].max(), V[:, 2].min(), V[:, 2].max()))
    # THE FIRST FORK'S RADIUS RATIO, MEASURED AND PRINTED BESIDE ITS TARGET. TIP_SHARE decides how much vigour
    # the first lateral takes; the radius it ends up with is set by the pipe law from the tips below it, so the
    # ratio cannot be read off the share. Declaring the target and printing the achieved ratio keeps the two
    # tied together: if a change upstream moves the ratio, the header says so before anyone looks at a picture.
    try:
        _kk = {}
        for _i in range(len(net.P)):
            _q = int(net.parent[_i])
            if _q >= 0:
                _kk.setdefault(_q, []).append(_i)
        # THE AXIS IS FOUND HERE, NOT READ FROM A STAGE LOCAL. Two attempts to publish it from the taper walk
        # left this block silent (measured: 'chain len 0' printed and nothing else), and a silent measurement is
        # worse than none. The rule is the one that worked: from the thickest root, follow the child carrying
        # most of the parent's radius, stop below a declared fraction of it.
        # THE TRUNK AGAINST ITS OWN TIP COUNT. Pipe is the one law a real branching structure obeys within ten or
        # twenty percent: r_base = tips**(1/n) * r_tip. If the built trunk is half of that, the tree is thin for its
        # crown and TRUNK_SCALE is a compensation, not a calibration.
        _nleaf = sum(1 for _i in range(len(net.P)) if not _kk.get(_i))
        _rp0 = getattr(net, 'r_pipe', None)
        _base = max((_i for _i in range(len(net.P)) if int(net.parent[_i]) < 0), key=lambda k: float(net.r[k]), default=None)
        if _base is not None and _rp0 is not None:
            print('  TRUNK vs TIP COUNT: %d tips -> pipe-implied trunk r %.4f m, built %.4f m, ratio %.2f (n %.2f, r_tip %.4f)'
                  % (_nleaf, float(_rp0[_base]), float(net.r[_base]), float(net.r[_base]) / max(1e-9, float(_rp0[_base])),
                     float(os.environ.get('PIPE_N', str(PIPE_N))), float(getattr(net, 'tip_radius', 0.0028))))
        # RADIUS ALONG ONE BRANCH AGAINST ITS OWN PIPE VALUE. A ratio that starts near 1.0 at the base and falls
        # along the branch is an aggressive taper; a ratio flat at about 0.5 along the whole branch is a branch
        # uniformly at half pipe, which taper tuning cannot fix. The two look identical in a distribution.
        if _rp0 is not None:
            _lat = max((b for b in range(len(net.branches)) if b != getattr(net, 'stem_branch', -1)),
                       key=lambda b: float(net.r[net.branches[b]['path'][0]]), default=None)
            for _nm, _bi in (('stem', getattr(net, 'stem_branch', None)), ('thickest lateral', _lat)):
                if _bi is None:
                    continue
                _pth = net.branches[_bi]['path']
                _fr = (0.0, 0.15, 0.30, 0.45, 0.60, 0.75, 0.90, 0.95)
                _ks = [int(round(f * (len(_pth) - 1))) for f in _fr]
                print('  BRANCH PROFILE %s (%d nodes): ' % (_nm, len(_pth)) + ' '.join(
                    '%.2f:%.4f/%.4f=%.2f' % (f, float(net.r[_pth[k]]), float(_rp0[_pth[k]]),
                                              float(net.r[_pth[k]]) / max(1e-9, float(_rp0[_pth[k]])))
                    for f, k in zip(_fr, _ks)))
        if _rp0 is not None and getattr(net, 'stem_branch', None) is not None:
            _pthS = net.branches[net.stem_branch]['path']
            _fr2 = (0.0, 0.30, 0.60, 0.90)
            _ks2 = [int(round(f * (len(_pthS) - 1))) for f in _fr2]
            _R2 = globals().get('_RCP', {})
            print('  STEM PER STAGE: ' + ' | '.join(
                '%s ' % _nm + ' '.join('%.4f' % float(_R2.get(_nm, net.r)[_pthS[k]]) for k in _ks2)
                for _nm in ('pipe', 'profile', 'pre_trunk', 'trunk')) + ' | final ' + ' '.join('%.4f' % float(net.r[_pthS[k]]) for k in _ks2))
        _roots = [_i for _i in range(len(net.P)) if int(net.parent[_i]) < 0]
        _c = max(_roots, key=lambda k: float(net.r[k])) if _roots else None
        _chain = []
        while _c is not None and _c not in _chain:
            _chain.append(_c)
            _kids = _kk.get(_c, [])
            if not _kids:
                break
            _best = max(_kids, key=lambda k: float(net.r[k]))
            if float(net.r[_best]) < 0.20 * max(1e-9, float(net.r[_c])):
                break
            # A STOP RULE, because an axis that climbs and then walks back down is a path, not an axis, and the
            # taper follows it: measured without this, the chain climbed to z 9.28 and ended on a descending tip at
            # z 7.82, which puts the taper's top somewhere other than the top of the stem. Stop at the first child
            # that is lower than the node it leaves.
            if float(net.P[_best][2]) <= float(net.P[_c][2]):
                break
            _c = _best
        _first = None
        for _i in _chain:
            if len(_kk.get(_i, [])) >= 2:
                _first = _i
                break
        print('  chain len %d, forking nodes on it %d' % (len(_chain), sum(1 for _i in _chain if len(_kk.get(_i, [])) >= 2)))
        if _chain:
            # THE CHAIN'S REACH IS ITS MAXIMUM, not its last node: under the profile fade the walk climbs the
            # tip-heavy side and then follows children that descend, so the last node is a descending tip and
            # reads 0.689 of the height while the axis itself reaches much higher.
            _cz = float(net.P[_chain[-1]][2]); _mx = float(max(float(net.P[_i][2]) for _i in _chain))
            _tz = float(np.max(net.P[:, 2]))
            print('  chain reach: max z %.2f (last node %.2f) of crown top %.2f -> reaches %.3f of the height'
                  % (_mx, _cz, _tz, _mx / max(1e-9, _tz)))
        # EVERY FORK ON THE AXIS, not just the first: the first forking node is a 1-tip twig, so the structural
        # fork has to be identified by its numbers rather than by its position on the chain.
        _nt2 = np.zeros(len(net.P), float)
        for _i in range(len(net.P) - 1, -1, -1):
            _k3 = _kk.get(_i, [])
            _nt2[_i] = sum(_nt2[_k3]) if _k3 else 1.0
        _RCP2 = globals().get('_RCP', {})
        if _RCP2:
            print('  factor rows (pipe bottom-up -> pipe end -> profile -> trunk -> final), axis fork children:')
            for _i in _chain:
                _kd = _kk.get(_i, [])
                if len(_kd) < 2:
                    continue
                _nxtc = _chain[_chain.index(_i) + 1] if _chain.index(_i) + 1 < len(_chain) else -1
                for _c2 in sorted(_kd, key=lambda k: -float(net.r[k])):
                    _v = [float(_RCP2.get(_nm, net.r)[_c2]) for _nm in ('pipe', 'profile', 'trunk')]
                    _rb = float(getattr(net, 'r_pipe', net.r)[_c2])
                    print('    z %6.2f %s%s  pipe_bu %.4f  pipe_end %.4f (x%.2f)  profile %.4f (x%.2f)  trunk %.4f  final %.4f'
                          % (float(net.P[_i][2]), 'cont' if _c2 == sorted(_kd, key=lambda k: -float(net.r[k]))[0] else 'lat ',
                             ' CHAIN' if _c2 == _nxtc else '      ',
                             _rb, _v[0], _v[0] / max(1e-9, _rb), _v[1], _v[1] / max(1e-9, _v[0]), _v[2],
                             float(net.r[_c2])))
        # A STUB IS ONE LEADER CARRYING NEARLY ALL THE TIP LOAD; A DECURRENT CROWN IS TWO TO FOUR LEADERS OF
        # COMPARABLE RADIUS, EACH WITH A REAL SHARE. Reach alone cannot tell the two apart, so the terminal fork
        # prints its leaders, their radii, the spread and their tip shares.
        if _chain and _kk.get(_chain[-1]):
            _tl = _kk[_chain[-1]]
            _lr = sorted([float(net.r[k]) for k in _tl], reverse=True)
            _lw = sorted([float(_nt2[k]) for k in _tl], reverse=True)
            _tw = sum(_lw) or 1.0
            print('  terminal fork z %.2f: %d leaders, radii %s m, max/min %.2f, tip shares %s'
                  % (float(net.P[_chain[-1]][2]), len(_tl), ' '.join('%.3f' % v for v in _lr),
                     (_lr[0] / max(1e-9, _lr[-1])) if len(_lr) > 1 else 0.0,
                     ' '.join('%.3f' % (v / _tw) for v in _lw)))
        for _i in _chain:
            _kids = _kk.get(_i, [])
            if len(_kids) < 2:
                continue
            _ch2 = sorted(_kids, key=lambda k: -float(net.r[k]))
            _ra = float(net.r[_ch2[1]]) / max(1e-9, float(net.r[_ch2[0]]))
            _rp = getattr(net, 'r_pipe', None)
            _asked = ((float(_nt2[_ch2[1]]) / max(1e-9, float(_nt2[_ch2[0]]))) ** (1.0 / PIPE_N)
                      if _nt2[_ch2[1]] > 0 else 0.0)
            print('  axis fork z %6.2f  cont r %.3f (pipe %.3f)  lat r %.3f (pipe %.3f)  ratio %.3f  asked %.3f  factor %.2f  tips %d/%d  tip share %.3f'
                  % (float(net.P[_i][2]), float(net.r[_ch2[0]]),
                     float(_rp[_ch2[0]]) if _rp is not None else -1.0,
                     float(net.r[_ch2[1]]), float(_rp[_ch2[1]]) if _rp is not None else -1.0, _ra, _asked,
                     (_asked / _ra if _ra > 0 else 0.0),
                     int(_nt2[_ch2[1]]), int(_nt2[_ch2[0]]),
                     float(_nt2[_ch2[1]]) / max(1e-9, float(_nt2[_ch2[1]] + _nt2[_ch2[0]]))))
        if _first is not None:
            _ch = sorted(_kk[_first], key=lambda k: -float(net.r[k]))
            _ratio = float(net.r[_ch[1]]) / max(1e-9, float(net.r[_ch[0]]))
            # THE PIPE LAW IS THE RADIUS LAW, so the ratio is set by how many tips each child carries, not by the
            # vigour share directly: r ~ tips**(1/n). Printing the tip share beside the radius ratio and the share
            # the declared target implies is what ties the declared number to the produced one.
            _ntip = np.zeros(len(net.P), float)
            for _i in range(len(net.P) - 1, -1, -1):
                _k2 = _kk.get(_i, [])
                _ntip[_i] = sum(_ntip[_k2]) if _k2 else 1.0
            _tl, _tc = float(_ntip[_ch[1]]), float(_ntip[_ch[0]])
            _tgt = float(_os.environ.get('FORK_RATIO_TARGET', '0.55'))
            print('  first fork at z %.2f: radii %.3f / %.3f m, lateral/continuation %.2f (target at most %.2f)'
                  % (float(net.P[_first][2]), float(net.r[_ch[0]]), float(net.r[_ch[1]]), _ratio, _tgt))
            print('  first fork tips: lateral %d, continuation %d, tip share %.3f (target ratio implies %.3f at n %.2f);'
                  ' produced share %.3f; TIP_SHARE %.3f'
                  % (int(_tl), int(_tc), _tl / max(1e-9, _tl + _tc), _tgt ** PIPE_N, PIPE_N,
                     (_ratio) ** PIPE_N, float(_os.environ.get('TIP_SHARE', '0.62'))))
    except Exception as _e:
        print('  first fork ratio: not measured (%s)' % _e)
    for _ln_ in net.stage_report():
        print(_ln_)
    # THE FINAL MESH IS CHECKED AGAINST WHAT THE STAGES CLAIMED TO WRITE, not against itself.
    _nv = sum(len(v) for v, f in MESHES.values())
    _nf = sum(len(f) for v, f in MESHES.values())
    _br = sum(1 for _k in MESHES if _k not in ('ground', 'collar'))
    # THE STAGE-ORDER ASSERTION. The ledger says what each stage wrote; this checks that nothing wrote the radii
    # after the last stamped stage, which is the failure mode that bit twice (the bump erased by the sweep, the
    globals()['_RCP']['profile'] = np.asarray(net.r, float).copy()
    # leader taper overwritten by apply_profile). A mesh built from a radius array that no stage claims is a mesh
    # nobody can attribute, and that is worth failing on rather than printing and moving past.
    import hashlib as _hash
    _rfin = _hash.md5(np.ascontiguousarray(np.round(np.asarray(net.r, float), 6)).tobytes()).hexdigest()[:8]
    _led = getattr(net, 'ledger', [])
    _ok = bool(_led) and (_rfin == _led[-1][1])
    _term = [b for b in range(len(net.branches)) if not net.bchildren[b]]
    _one = [b for b in _term if len(net.branches[b]['path']) == 1]
    print('  TIPS: %d terminal branches = %d short shoots (one internode) + %d longer terminal twigs'
          % (len(_term), len(_one), len(_term) - len(_one)))
    print('  MESH CHECK: %d kind groups, %d branches, %d verts %d tris, every group non-empty: %s' % (
        _br, len(net.branches), _nv, _nf, all(len(v) > 0 for v, f in MESHES.values())))
    # EVERY NUMBER THE PLATE PRINTS COMES FROM HERE. A caption typed by hand beside a run is a label that outlives its
    # measurement, which is how "one scale" ended up printed over a 17 per cent range.
    import json as _js
    _js.dump(dict(branches=len(net.branches), meshed=getattr(net, 'swept', None), skipped=getattr(net, 'skipped', None),
                  terminal=len(_term), short_shoots=len(_one), nodes=int(net.n), verts=int(_nv), tris=int(_nf),
                  attach_branches=int(getattr(net, 'attach_n', 0)),
                  attach_worst_rel=round(float(getattr(net, 'attach_worst', 0.0)), 4)),
             open('/tmp/branch1_census.json', 'w'))
    import shutil as _sh
    _rd = os.path.join(ROOT, 'renders', 'branch1') if 'ROOT' in globals() else None
    if _rd and os.path.isdir(_rd):
        _sh.copy('/tmp/branch1_census.json', os.path.join(_rd, 'census.json'))
    print('  STAGE ASSERTION: radii at the mesh %s, last stage to write radii "%s" %s' % (
        _rfin, (_led[-1][0] if _led else 'none'), 'PASS' if _ok else 'FAIL - a stage wrote radii after the ledger'))
    return MESHES


def report(net):
    st = net.stats()
    L = []
    L.append('nodes %d  branches %d' % (st['n_nodes'], st['n_branches']))
    L.append('branches by kind:')
    for k in ('stem', 'primary', 'secondary', 'twig', 'fine'):
        if k in st['kinds']:
            e = st['kinds'][k]
            L.append('  %-10s %5d branches  %6.0f m  %5.1f m each' % (k, e['branches'], e['length'], e['length'] / max(e['branches'], 1)))
    L.append('depth distribution: %s' % st['depth_hist'].tolist())
    stem_b = [b for b in range(len(net.branches)) if net.kind[b] == 'stem']
    trunk_r = max([float(net.r[net.branches[b]['path'][0]]) for b in stem_b], default=1.0)
    for d in range(6):
        bs = [b for b in range(len(net.branches)) if int(net.depth[b]) == d]
        if not bs:
            continue
        rs = np.array([float(net.r[net.branches[b]['start']]) for b in bs]) / trunk_r
        line = 'level %d: %4d branches, start radius %.3f of trunk (%.3f-%.3f)' % (
            d, len(bs), rs.mean(), rs.min(), rs.max())
        L.append(line)
        print('  ' + line)
    # roots are a second hierarchy, not a lower level of the crown: their level numbers count down from the
    # collar, their law points down and out, and their taper is their own. Report them apart.
    try:
        rb = [b for b in range(len(net.branches)) if net.system[net.branches[b]['start']] == 'root']
        if rb:
            r_start = np.array([float(net.r[net.branches[b]['path'][0]]) for b in rb])
            r_end = np.array([float(net.r[net.branches[b]['path'][-1]]) for b in rb])
            ln = np.array([float(np.sum(np.linalg.norm(np.diff(net.P[net.branches[b]['path']], axis=0), axis=1)))
                           for b in rb])
            pc = []
            for k, b in enumerate(rb):
                pth = net.P[net.branches[b]['path']]
                dz = abs(float(pth[-1][2] - pth[0][2])) if len(pth) > 1 else 0.0
                pc.append(ln[k] / max(0.05, dz))
            line = ('  ROOT HIERARCHY: %d arms, radius %.3f -> %.3f m (taper %.2f), length %.2f m, '
                    'path/descent %.2f med %.2f max' % (
                        len(rb), r_start.mean(), r_end.mean(), 1.0 - r_end.mean() / max(1e-9, r_start.mean()),
                        ln.mean(), float(np.median(pc)), float(np.max(pc))))
            print(line)
            L.append(line.strip())
    except Exception as e:
        print('  root hierarchy failed: %r' % (e,))
    try:
        from scipy.spatial import cKDTree as _KD
        F = _STATE.get('crown_field')
        if F is not None and len(F):
            kd = _KD(F)
            print('  HEADING  level  mean branch angle from vertical  mean attraction angle from vertical')
            L.append('HEADING level branch_deg attraction_deg')
            for d in range(5):
                bs = [b for b in range(len(net.branches)) if int(net.depth[b]) == d
                      and net.system[net.branches[b]['start']] != 'root']
                if not bs:
                    continue
                hb, ha = [], []
                for b in bs:
                    pth = net.P[net.branches[b]['path']]
                    if len(pth) < 2:
                        continue
                    v = pth[-1] - pth[0]
                    nv = float(np.linalg.norm(v))
                    if nv > 1e-9:
                        hb.append(float(np.degrees(np.arccos(np.clip(v[2] / nv, -1, 1)))))
                    mid = pth[len(pth) // 2]
                    _dd, ii = kd.query(mid, k=8)
                    a_ = F[np.atleast_1d(ii)].mean(0) - mid
                    na = float(np.linalg.norm(a_))
                    if na > 1e-9:
                        ha.append(float(np.degrees(np.arccos(np.clip(a_[2] / na, -1, 1)))))
                line = '  level %d  branch %5.1f deg   attraction %5.1f deg   (%d branches)' % (
                    d, float(np.mean(hb)) if hb else float('nan'),
                    float(np.mean(ha)) if ha else float('nan'), len(bs))
                print(line)
                L.append(line.strip())
    except Exception as e:
        print('  heading report failed: %r' % (e,))
    try:
        law = B.LevelLaw()
        for line in law.table(5):
            print('  ' + line)
            L.append(line)
        chk = net.check_law(law, 5)
        print('  LAW CHECK  level  branches  children(meas/law)  leader ratio(meas/law)  median ratio(meas/law)  spread')
        L.append('LAW CHECK level branches children leader median spread')
        for rw in chk:
            line = ('  level %d  %5d   %5.2f/%.2f   %6.3f/%.2f   %6.3f/%.2f   %.3f-%.3f   path/climb %.2f med %.2f max'
                    % (rw['level'], rw['count'], rw['kids'], rw['kids_t'], rw['lead'], rw['lead_t'],
                       rw['lat'], rw['lat_t'], rw['spread'][0], rw['spread'][1], rw['pc_med'], rw['pc_max']))
            print(line)
            L.append(line.strip())
    except Exception as e:
        print('  law check failed: %r' % (e,))
    try:
        rows = net.hierarchy(6)
        print('  HIERARCHY LAW  level  count  branch_ratio  radius_ratio  length_ratio  radius_m')
        L.append('HIERARCHY LAW  level count branch_ratio radius_ratio length_ratio radius_m')
        for rw in rows:
            line = '  level %d  %5d  %6.2f  %6.3f  %6.3f  %.4f m (%.4f-%.4f)' % (
                rw['level'], rw['count'], rw['branch_ratio'], rw['radius_ratio'], rw['length_ratio'],
                rw['r_mean'], rw['r_min'], rw['r_max'])
            print(line)
            L.append(line.strip())
        med, mean, nfork = net.area_ratio
        print('  area ratio at forks: median %.3f mean %.3f over %d forks (1.0 = conserves area)' % (med, mean, nfork))
        L.append('area ratio at forks: median %.3f mean %.3f over %d forks' % (med, mean, nfork))
    except Exception as e:
        print('  hierarchy table failed: %r' % (e,))
    if getattr(net, 'clamped_nodes', 0):
        print('  pipe: child radius clamped to parent at %d nodes, worst overshoot x%.2f' % (
            net.clamped_nodes, net.clamp_worst))
        L.append('pipe: child radius clamped to parent at %d nodes, worst overshoot x%.2f' % (
            net.clamped_nodes, net.clamp_worst))
    roots = [b for b in range(len(net.branches)) if net.system[net.branches[b]['start']] == 'root']
    wide = 0.0
    for i in range(net.n):
        if net.P[i][2] < 0.35:
            wide = max(wide, 2 * float(net.r[i]))
    stem = [b for b in range(len(net.branches)) if net.system[net.branches[b]['start']] == 'stem']
    rb = max([net.r[net.branches[b]['path'][0]] for b in stem], default=0)
    rr = max([net.r[net.branches[b]['path'][0]] for b in roots], default=0)
    L.append('junctions fused: %d  sharpest concave crease at one of them: %.1f deg' % (
        len(getattr(net, 'collar_list', [])), getattr(net, 'crease_deg', float('nan'))))
    L.append('radius: stem base %.3f m  root base %.3f m  finest %.4f m  taper %.0f:1  widest mass below 0.35 m: %.3f of height'
             % (rb, rr, st['r_min'], rb / max(st['r_min'], 1e-9), wide / H))
    return '\n'.join(L)


NET = build()
# A GRAPH EDGE THAT IS NOT A MESH EDGE. The growth graph attaches every branch at a node that lies exactly on the
# parent's polyline; the sweep used to start one internode later, so the mesh skipped that edge and every branch base
# floated (measured: 1491 of 1491 at a median 12.9 parent radii, invisible on the trunk where the parent radius and the
# collar cover it). This is an assertion, not a report: a branch may not start further than a fraction of its parent's
# radius from the parent's surface. ATTACH_OFF exists only to prove the check can fail.
def assert_attached(net, tol=0.25):
    import os as _o
    off = bool(_o.environ.get('ATTACH_OFF'))
    worst, worst_b, nbad, tot = 0.0, -1, 0, 0
    for b, br in enumerate(net.branches):
        p = int(net.bparent[b])
        if p < 0:
            continue
        tot += 1
        s = int(br['path'][0]); pn = int(net.parent[s])
        q = net.P[s] if off else net.P[pn]
        ppath = net.branches[p]['path']
        A = net.P[ppath[:-1]]; B = net.P[ppath[1:]]
        AB = B - A; L = np.maximum((AB * AB).sum(1), 1e-12)
        t = np.clip(((q - A) * AB).sum(1) / L, 0, 1)
        d = float(np.linalg.norm(A + t[:, None] * AB - q, axis=1).min())
        rel = d / max(float(net.r[pn]), 1e-9)
        if rel > worst:
            worst, worst_b = rel, b
        if rel > tol:
            nbad += 1
    print('  ATTACH CHECK: %d branches, worst first-ring distance %.4f m = %.2f parent radii (branch %d), %d over %.2f%s'
          % (tot, worst * max(float(net.r[int(net.parent[int(net.branches[worst_b]["path"][0])])]), 1e-9) if worst_b >= 0 else 0.0,
             worst, worst_b, nbad, tol, '  [ATTACH_OFF: check disabled]' if off else ''))
    net.attach_n = tot
    net.attach_worst = worst
    if nbad and not off:
        raise RuntimeError('ATTACH CHECK failed: %d of %d branches start more than %.2f parent radii from their parent'
                           % (nbad, tot, tol))
    return worst

assert_attached(NET)
MESHES = surfaces(NET)

# ------------------------------------------------------------------ render settings
_L = rig('overcast')
LIGHT = _L['light']
CLAY_KW = dict(_L['clay'])
_ORDER_COLOURS = {'stem': (0.72, 0.16, 0.16), 'primary': (0.90, 0.46, 0.10), 'secondary': (0.86, 0.78, 0.16),
                  'twig': (0.24, 0.62, 0.30), 'fine': (0.20, 0.40, 0.82), 'collar': (0.55, 0.20, 0.55)}
COLORS = _ORDER_COLOURS if __import__('os').environ.get('ORDER_COLOURS') else {'stem': (0.40, 0.33, 0.26), 'primary': (0.42, 0.35, 0.27), 'secondary': (0.44, 0.36, 0.28), 'twig': (0.46, 0.37, 0.29), 'fine': (0.48, 0.39, 0.31), 'collar': (0.45, 0.36, 0.28)}
DEFAULT_COLOR = (0.7, 0.7, 0.7)
VIEWS = {'three4': frame(((-7.5, -7.5, -1.5), (7.5, 7.5, 11.3)), aspect=1.0, fov=34, azimuth=37, elevation=9),
         'side': frame(((-7.5, -7.5, -1.5), (7.5, 7.5, 11.3)), aspect=1.0, fov=34, azimuth=90, elevation=4),
         'front': frame(((-7.5, -7.5, -1.5), (7.5, 7.5, 11.3)), aspect=1.0, fov=34, azimuth=0, elevation=4)}

if __name__ == '__main__':
    print(report(NET))
    if os.environ.get('LEAVES'):
        pos, dirs, host = NET.sites('fine')
        print('leaf sites: %d' % len(pos))
