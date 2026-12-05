"""A bird of prey, built from the general skeletal curve network in core/skin1.py. No object tool: every bone is a
path with a per-u section, every form is a section curve or a joint rule. Numbers are the scene's; the structure
is the engine's.

Why this subject: it is the first subject in the repo that is not a quadruped. Two legs and no front ones, a limb
whose skeleton is one bone chain with a fan of stiff elements off it, a hard beak meeting soft skin, a body shaped
by flight. It is a test of whether the body plan generalises, not a bird tool.

Proportions are a male golden eagle (Aquila chrysaetos), mid-range, from published standard measurements:
  body length 0.78 m (bill tip to tail tip)   tail 0.326   exposed culmen 0.041   bill from gape 0.06
  tarsus 0.111 (width 0.016)   middle toe 0.0605 (no claw)   hallux claw 0.048   wing chord 0.593
  half span 1.01 (wingspan 2.02)   wing skeleton: humerus 0.17, forearm 0.22, hand 0.11
  (Birds of the World appendix, North American golden eagle, male means; Wikipedia: size section.)

Renderer world is z-up, x forward, y lateral, metres. Stance is a standing bird: torso axis 30 deg head-up, legs
under the centre of mass, tail sloping back and down.

  STAGE=1 python3 scenes/eagle.py       body: trunk, neck, tail, leg to the ankle
  STAGE=2 ... head: skull, upper and lower mandible, cere
  STAGE=3 ... wings: arm chain, WING=spread|folded
  STAGE=4 ... feet and talons
  STAGE=5 ... all of it
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]

import core41 as C          # noqa: E402
import skin1 as S           # noqa: E402

H = float(os.environ.get('EH', '0.0035'))
FILLET = float(os.environ.get('EFILLET', '0.75'))
STAGE = int(os.environ.get('STAGE', '5'))
# MEASUREMENT SWITCH, not a shape knob: 'implicit' declares the feet as thin bones (the old path), 'explicit' builds
# them as swept solids. It exists to make the A/B comparison the log's prediction asks for, and it goes once the
# comparison is recorded.
FOOT_MODE = os.environ.get('FOOT_MODE', 'explicit')
WING = os.environ.get('WING', 'spread')
MUSCLE = float(os.environ.get('EMUSCLE', '0.0'))
GROOVE = float(os.environ.get('EGROOVE', '0.0'))
# beak length multiplier: the local-edit test (criterion 6) changes this one number and nothing else
BEAK_SCALE = float(os.environ.get('EBEAK', '1.0'))
CERE = int(os.environ.get('ECERE', '1'))
TARSUS_FEATHER = os.environ.get('ETARSFEATHER', '1') != '0'
BROW = int(os.environ.get('EBROW', '1'))
RING = int(os.environ.get('ERING', '1'))
SOCKET = float(os.environ.get('ESOCKET', '0.0'))
EYE_Y = 0.026
TAIL_SCALE = float(os.environ.get('ETAL', '1.0'))
# wing chord at shoulder / elbow / wrist / hand, metres (chord 0.593 includes the primaries; the arm carries the front)
SHAPE_ON = int(os.environ.get('ESHAPE', '1'))
TAIL_FAN = int(os.environ.get('ETAILFAN', '1'))
TAIL_DROOP = float(os.environ.get('EDROOP', '12.0'))
# MEASUREMENT SWITCH, not a shape knob: scales the tail plate's thin dimension, to test whether the 11 pinch vertices
# along its midplane are the plate being one cell thick. Left at 1.0 in every build that is not that test.
TAIL_THICK = float(os.environ.get('ETW', '1.0'))
# MEASUREMENT SWITCH: 'implicit' declares the tail as a thin bone (the old path), 'explicit' meshes it as a closed
# plate. Kept only for the A/B that judges the fix; the plate is the answer.
TAIL_MODE = os.environ.get('TAIL_MODE', 'explicit')
TAIL_ROOT_SINK = 0.026      # two cells at h 13 mm: the plate's root is buried in the rump, not laid against it
TAIL_STUB = float(os.environ.get('ESTUB', '0.055'))   # how far into the fan the root stub reaches
PRIMARIES = int(os.environ.get('EPRIM', '1'))
# THE PRIMARY ROW'S PLANFORM, as two numbers that decide the wing's aspect ratio. PRIM_ANG is the vane's axis
# measured off the SPAN axis, hanging BACK: at 39 deg a 0.72 m primary puts the trailing edge 450 mm behind the
# hand, which is where a golden eagle's 593 mm chord comes from. The row used to run along the arm at 46 deg of
# spread, i.e. outboard, which extended the span by 300 mm and added 163 mm of chord in total: measured AR 13.8
# against the real 3.4, and a fan that is all span and no depth reads as a LINE from the front.
# THE DIHEDRAL. Measured on the built bird before this knob existed: -3.04 deg, i.e. the wings DROOP, and a droop
# is why the front view reads as a straight line however wide the chord is. HawkWatch International's golden eagle
# flight account: soars "with a dihedral (sometimes as steep as a Turkey Vulture)", glides "with bowed wings or
# modified dihedral". Cornell's All About Birds: "soars with wings slightly raised in a V, or dihedral". NEITHER
# GIVES A NUMBER, so the angle is a CHOICE, stated as one: WING_DIHED is the rotation applied at the shoulder, and
# the build prints the dihedral it MEASURED afterwards, which is the number that counts (rest droop is -3.04).
# AND THE KNOB IS NAMED FOR WHAT IT SETS, NOT FOR WHAT COMES OUT: EWING_ROT_DEG is a rotation applied at the shoulder,
# 8.0 of which measures 6.87 of actual dihedral, because a rotation and a leading-edge slope are different quantities.
# A knob whose name is the output is a knob the next person sets to the output and gets something else.
WING_DIHED = float(os.environ.get('EWING_ROT_DEG', '8.0'))
# THE TIP FLOOR IS A MESHER CONSTRAINT WEARING A SHAPE'S NAME. A feather tip that narrows to a mathematical point
# collapses the grid's last row onto a line and every quad there is degenerate (22 per primary, 30 on one rectrix,
# measured). The floor is therefore NOT a shape decision: it is the bluntest a point the grid can carry. It is named
# as the constraint it is and its resolved value is printed with the build, and a sheet that shows a rounded tip says
# so. The general primitive - a sheet terminated by a ring - is expected to remove this parameter entirely, because a
# ring lets the tip be as sharp as the form wants.
PRIM_TIP_FLOOR = float(os.environ.get('EPRIM_TIP_FLOOR', '0.15'))
PRIM_ANG = float(os.environ.get('EPRIM_ANG', '39'))
PRIM_L = float(os.environ.get('EPRIM_L', '0.72'))
# EPRIM2=1 builds the primaries as an INHERITED row on a cambered carrier instead of as flat vanes in the wing plane.
# Off by default: the two must be comparable, not silently swapped.
PRIM2 = int(os.environ.get('EPRIM2', '0'))
WING_CHORD = tuple(float(x) for x in os.environ.get('ECHORD', '0.230,0.185,0.120,0.080').split(','))


def _g(u, c, w):
    return np.exp(-((np.asarray(u, float) - c) / w) ** 2)



# ------------------------------------------------------------------ real sections: a lifting surface and a body cross-section
# The general machinery already carries an asymmetric section: `shape` with keys (u, outline, w, h), where the outline is
# a closed polygon in section coordinates (x along B, y along N) scaled by (w, h). Nothing here is bird-specific: an
# airfoil is a lifting surface's section and an egg is a body's.
def _ccw(o):
    """A closed outline with positive signed area, so the field's inside test and the normals agree."""
    x, y = o[:, 0], o[:, 1]
    a = 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
    return o if a > 0 else o[::-1]


def airfoil_unit(thick=0.15, camber=0.05, m=64, bone_at=0.30, te=0.0025):
    """A cambered lifting section in UNIT section space: x along B (thickness, +-1 at the thickest point), y along N
    (chord, -0.6 at the leading edge to +1.4 at the trailing edge, so a chord is 2h). The kernel scales it by the
    section's (w, h) at each path sample, so thickness, camber and chord are COEFFICIENTS the caller varies along the
    bone - not outlines blended vertex to vertex."""
    be = np.linspace(0.0, np.pi, m // 2 + 1)
    xc = 0.5 * (1.0 - np.cos(be))
    yt = 5.0 * thick * (0.2969 * np.sqrt(xc) - 0.126 * xc - 0.3516 * xc ** 2
                        + 0.2843 * xc ** 3 - 0.1036 * xc ** 4)
    yc = camber * 4.0 * xc * (1.0 - xc)
    # A TRAILING EDGE OF FINITE THICKNESS BELOW A CELL. Closed to zero, the two surfaces meet on a line and a cell grid
    # renders that line as a staircase - the comb along the wing's trailing edge. A wall thinner than a cell is not
    # resolvable, so the edge reads smooth: the same rim-thinning law the vanes got, applied to a section instead.
    # the offset GROWS toward the trailing edge (xc -> 1): written as (1 - xc) it vanished exactly where it was
    # needed and left the edge closed to zero
    yt = yt + 0.5 * te * xc
    # NORMALISED, AND THAT IS THE CONTRACT: the kernel scales the outline by the section's (w, h), so a unit outline
    # must span +-1 in BOTH axes for those numbers to mean what the section says. The thickness form's peak is
    # 0.075 chords at 15%, so an un-normalised 2*(yc +- yt) spans only 0.15 and the built wing comes out 6.7x too
    # thin: 2.5 mm instead of 34 mm, which is below a 6 mm cell and reads as holes in the plan. The chord axis already
    # spans 2.0 (-0.6 to +1.4), so only the thickness axis needs dividing by its own peak.
    tk = float(np.max(yt)) if np.max(yt) > 0 else 1.0
    # +y is FORWARD on a wing bone (N = T x B with the path along +y and up +z gives N = +x), so the chord coordinate
    # runs NEGATIVE from the leading edge to the trailing edge: the leading edge sits bone_at chords ahead of the bone
    # and the trailing edge (1 - bone_at) chords behind it. The sign here was +, which built the wing back to front.
    up = np.stack([(yc + yt) / tk, -2.0 * (xc - bone_at)], 1)
    lo = np.stack([(yc - yt) / tk, -2.0 * (xc - bone_at)], 1)[::-1]
    return _ccw(np.vstack([up, lo[1:-1]]))


def airfoil(chord, thick=0.15, camber=0.05, m=64, bone_at=0.30):
    """A cambered lifting section in metres: chord along +y (the section's N), thickness along x (its B), the bone on
    the chord `bone_at` of the chord behind the leading edge. NACA thickness form, parabolic camber, sharp trailing edge.
    Cosine spacing puts the points where the leading edge curves hardest."""
    be = np.linspace(0.0, np.pi, m // 2 + 1)
    xc = 0.5 * (1.0 - np.cos(be))                      # 0 at the leading edge, 1 at the trailing edge
    yt = 5.0 * thick * (0.2969 * np.sqrt(xc) - 0.126 * xc - 0.3516 * xc ** 2
                        + 0.2843 * xc ** 3 - 0.1036 * xc ** 4)
    yc = camber * 4.0 * xc * (1.0 - xc)
    n = (xc - bone_at) * chord                         # +y is forward, so the leading edge is at -bone_at*chord
    up = np.stack([(yc + yt) * chord, n], 1)
    lo = np.stack([(yc - yt) * chord, n], 1)[::-1]
    return _ccw(np.vstack([up, lo[1:-1]]))


def egg(m=56, n_top=2.5, n_bot=2.0, n_lat=2.2):
    """A body cross-section in unit space: x vertical (B), y lateral (N), flatter over the back than under the belly.

    Written in POLAR form of a superellipse, r = (|sin|^n + |cos|^n)^(-1/n), not as x = sign(sin)|sin|^(2/n). The
    exponent form has unbounded curvature at the apex: it put a crease along the whole top and bottom of the trunk,
    MEASURED AFTER THE CHANGE: the tilt did not move (22.1 / 43.8 deg, was 22.1 / 43.9), so the exponent form was NOT
    the cause of the band seen in plan. The probe was wrong, not the section: that 22 deg is the body's own FORE-AFT
    slope (|nx| median 0.372), and the tilt ACROSS the symmetry plane is |ny| median 0.000, max 0.051, i.e. 0.0 deg
    median and 2.9 deg worst - there is no crease along the midline. The polar form is kept because it has finite
    curvature everywhere, but it fixed nothing."""
    th = np.linspace(0.0, 2.0 * np.pi, m, endpoint=False)
    c, s = np.cos(th), np.sin(th)
    n = np.where(s >= 0, n_top, n_bot)
    r = (np.abs(s) ** n + np.abs(c) ** n_lat) ** (-1.0 / n)
    return _ccw(np.stack([r * s, r * c], 1))


# ------------------------------------------------------------------ sections: (w along B, h along N, n, dx, dy)
# The frame is set by the bone's `up`: for a body bone with up=(0,0,1), B is up perpendicular to the path (so for a
# forward-going bone B points up-and-back) and N = T x B (lateral). w is therefore the sagittal half-size and h the
# lateral one on the torso, and w/h swap meaning on a vertical member - see each section's own comment.
def trunk_section(u):
    """Vertical half-size w (B) and lateral half-size h (N) along the trunk: the breast is deep and full at 0.46, the
    waist narrows at 0.88, the shoulder shelf is the second high point at 0.70. The cross-section shape is _EGG."""
    u = np.asarray(u, float)
    us = np.array([0.00, 0.22, 0.46, 0.70, 0.88, 1.00])
    ws = np.array([0.052, 0.074, 0.088, 0.086, 0.066, 0.050])
    hs = np.array([0.040, 0.060, 0.074, 0.070, 0.054, 0.042])
    return (np.interp(u, us, ws), np.interp(u, us, hs), 2.2)


def neck_section(u):
    u = np.asarray(u, float)
    w = 0.048 - 0.012 * u
    h = 0.043 - 0.011 * u
    return (w, h, 2.05)


def skull_section(u):
    u = np.asarray(u, float)
    w = 0.030 - 0.009 * u + 0.004 * _g(u, 0.25, 0.3)
    h = 0.027 - 0.009 * u + 0.003 * _g(u, 0.30, 0.3)
    return (w, h, 2.15)


def beak_section(u):
    """Upper mandible: deep at the cere, thin at the tomium, hooked at the tip. n < 2 puts a hard edge top and bottom."""
    u = np.asarray(u, float)
    # deep and narrow rather than long and shallow: w (vertical, B) carries the depth of the mandible, h its width
    w = 0.0175 - 0.0085 * u ** 0.8
    h = 0.0135 - 0.0075 * u ** 0.7
    return (w, h, 1.35)


def lower_beak_section(u):
    u = np.asarray(u, float)
    w = 0.0075 - 0.004 * u
    h = 0.0105 - 0.0065 * u
    return (w, h, 1.5)


def tail_section(u):
    """A fan: thin sagittally (w), wide laterally (h), widening towards the tip."""
    u = np.asarray(u, float)
    w = (0.0090 - 0.0035 * u) * TAIL_THICK
    h = (0.030 + 0.055 * u ** 0.75)
    return (w, h, 2.6)


def tarsus_section(u):
    """A GOLDEN EAGLE'S TARSUS IS FEATHERED TO THE TOES (the "booted" eagle), so the leg is not a bare 10 mm tube
    between the trousers and the foot: it is a feathered column that tapers from the ankle into the toes. The radius
    here is the feather envelope, not the bone."""
    u = np.asarray(u, float)
    r = 0.0175 - 0.0055 * u
    return (r, r * 0.95, 2.2)


def shag(k=9, amp=0.16, fade=0.55, m=64):
    """A FEATHERED SILHOUETTE IS NOT A SMOOTH TUBE: the section's radius carries a small angular ripple whose amplitude
    fades along the member, so the rim breaks into feather tips instead of running as a clean circle. A general outline
    modifier - it is the section's own polar form times (1 + amp(u) cos(k phi)) - so any swept member can be given a
    shaggy rim without a new sweep path."""
    def f(u):
        u = np.atleast_1d(np.asarray(u, float))
        ph = np.linspace(0.0, 2 * np.pi, m, endpoint=False)
        out = []
        for uu in u:
            a = amp * max(0.0, 1.0 - float(uu) / fade)
            rr = 1.0 + a * np.cos(k * ph)
            out.append(np.stack([rr * np.cos(ph), rr * np.sin(ph)], 1))
        return np.stack(out, 0)
    return f


def tibia_section(u):
    u = np.asarray(u, float)
    r = 0.046 - 0.016 * u
    return (r, r, 2.1)


def toe_section(u):
    """A toe with knuckles: two gaussian swells where the phalanges meet, ending BLUNT - the claw sheath covers
    the end, so the bone must not taper to a point of its own."""
    u = np.asarray(u, float)
    r = 0.0095 - 0.0040 * u
    r = r * (1.0 + 0.20 * _g(u, 0.36, 0.09) + 0.16 * _g(u, 0.70, 0.08))
    r = np.minimum(r, 0.0062)
    return (r, r * 0.96, 2.1)


def claw_section(u):
    """The sheath, not the bone: its root is WIDER than the toe's end so its rim sits proud over the toe, and it
    tapers to the smallest tip the cell will hold."""
    u = np.asarray(u, float)
    r = 0.0105 * (1.0 - 0.95 * u ** 1.25)
    return (np.maximum(r, 0.0008), np.maximum(r, 0.0008) * 0.75, 2.3)


def brow_section(u):
    """A ridge, not a tube: shallow sagittally, thin laterally, so it stands off the skull as a shelf."""
    u = np.asarray(u, float)
    return (0.0055 - 0.0025 * u, 0.0032 - 0.0014 * u, 1.6)


def cere_section(u):
    u = np.asarray(u, float)
    r = 0.0115 - 0.002 * u
    return (r, r * 0.92, 2.1)


def ring_section(u):
    """A ring: w is the radial half-size (the tube's thickness off the skull), h the axial one."""
    u = np.asarray(u, float)
    return (0.0048, 0.0062, 2.0)


def wing_section(r0, r1, n=2.2):
    def f(u):
        u = np.asarray(u, float)
        r = r0 + (r1 - r0) * u
        return (r, r, n)
    return f


# ------------------------------------------------------------------ the skeleton
# torso axis 30 deg head-up; feet under the centre of mass (x ~ 0), tail sloping back and down
TAIL_BASE = (-0.095, 0.0, 0.235)
SHOULDER = (0.105, 0.0, 0.335)
FOOT_X = -0.005
ANKLE_Z = 0.140
WING_ROOT = dict(shoulder=(0.060, 0.050, 0.330), elbow=(0.048, 0.215, 0.326), wrist=(0.022, 0.430, 0.318),
                 hand=(-0.018, 0.530, 0.310))


# A MODULE THAT BUILDS ITS OBJECT AT IMPORT CHARGES EVERY IMPORTER. egg() runs a sweep, and at module level it made
# `import scenes.eagle` cost over 110 s - enough that a probe, a renderer or a test that only wants one function from
# this file was killed before its own first line ran. The shape is built on first use instead.
_EGG = None


def egg_shape():
    global _EGG
    if _EGG is None:
        _EGG = egg()
    return _EGG


def wing_plan(c0, c1, k0, k1, cam=0.05, m=32, flip=False):
    """One arm bone's wing: chord c0 -> c1 and thickness ratio k0 -> k1 along u. The section scales the unit airfoil
    (w = thickness half, h = chord half); the callable re-solves the outline at each u from those coefficients, so the
    section morphs in its own terms from root to tip."""
    def laws(u):
        u = np.clip(np.atleast_1d(np.asarray(u, float)), 0.0, 1.0)
        return c0 + (c1 - c0) * u, k0 + (k1 - k0) * u

    def section(u):
        c, k = laws(u)
        return (0.5 * k * c, 0.5 * c, 2.2)

    def shape(u):
        c, k = laws(u)
        o = [airfoil_unit(thick=float(kk), camber=cam, m=m) for kk in k]
        if flip:
            # the section frame's N is T x B: for a bone running along -y it points along -x, so the chord coordinate
            # runs backwards and the section's ASYMMETRY (bone at 30% of the chord) would mirror with it. The
            # asymmetry is not a property of the side, so flip the chord coordinate on the mirrored wing and keep
            # the leading edge forward on both.
            o = [_ccw(np.c_[q[:, 0], -q[:, 1]]) for q in o]
        return np.stack(o, 0)

    return section, shape



def tail_centreline():
    """The tail's centreline, shared by the implicit bone and the explicit plate."""
    tp = np.array([(-0.093, 0, 0.237), (-0.250, 0, 0.178), (-0.410, 0, 0.108)])
    tp = tp[0] + (tp - tp[0]) * TAIL_SCALE
    # the bone stops INSIDE the fan: a carrier that shows beyond its plumage reads as construction, not as a bird
    tp = tp[0] + (tp - tp[0]) * 0.62
    # AND IT LIES IN THE VANE PLANE. The fan was rotated to a vertical plane and drooped; the bone kept its old
    # direction, so it ended up OUTSIDE the blade. The carrier takes the same droop and the same roll.
    _ax0 = tp[-1] - tp[0]; _ax0 /= np.linalg.norm(_ax0)
    _lat0 = np.cross(np.array([0.0, 0.0, 1.0]), _ax0); _lat0 /= np.linalg.norm(_lat0)
    _rot = np.radians(TAIL_DROOP)
    _ax1 = _ax0 * np.cos(_rot) - np.cross(_lat0, _ax0) * np.sin(_rot)
    return tp[0] + np.outer((tp - tp[0]) @ _ax0, _ax1)


def tail_parts():
    """THE TAIL'S FLESH PROXY, POSITIONED RELATIVE TO THE FAN AND NOT TO THE BONE IT REPLACED.

    The first version followed `tail_centreline()` - where the skeleton was - and came out 3 to 73 mm ABOVE the fan's
    envelope at five of six stations, because the rectrices never lay on that line (at x -0.257 the plate's mid-surface
    was at z 207 mm and the fan spanned 122-151 mm). No thickness and no shortening would have fixed that: a reference
    taken from something that stopped describing the thing it is meant to support cannot be corrected by shape.

    So the mid-surface is now the fan's own mid-envelope line, station by station; the section is thinned toward the tip
    (a feather's root, not a blade's edge); the root is buried 26 mm (two cells) in the rump; and the plate ends well
    inside the fan. Its half-thickness is set to keep it more than one cell clear of the envelope's bounds wherever the
    envelope allows it, so it cannot poke through between rectrices at a finer cell than the one it was tested at.

    Not booleaned into the body: a component boundary inside another solid is not a seam anyone can see, and the union
    is the studio's unproven operation.
    """
    import sweep1 as SP
    rects = tail_fan_carrier()
    fV = np.vstack([V for V, F in rects])
    x_root, x_tip = float(fV[:, 0].max()), float(fV[:, 0].min())
    # A ROOT STUB, not a second tail. Measured: a 239 mm plate under nine separated bands is visible from every
    # direction (7,766 / 100,919 / 107,497 / 86,950 pixels), and moving it to the envelope's lower bound made it worse
    # (7,915 / 101,339 / 113,330 / 90,733). Nine bands cannot hide a full-length plate, so the proxy stands in for the
    # tail's ROOT, which is the only thing a flesh proxy is for.
    x_end = x_root - TAIL_STUB
    xs = np.linspace(x_root, x_end, 7)
    P, W, H = [], [], []
    for x in xs:
        sel = np.abs(fV[:, 0] - x) < 0.015
        if sel.sum() < 4:
            continue
        zs, ys = fV[sel, 2], fV[sel, 1]
        mid_z = 0.5 * (float(zs.min()) + float(zs.max()))
        half_z = 0.5 * (float(zs.max()) - float(zs.min()))
        P.append([x, 0.0, mid_z])
        W.append(max(0.0015, min(0.0090, half_z - 0.013)))     # ONE CELL CLEAR OF THE ENVELOPE WHERE IT FITS
        H.append(max(0.020, min(0.085, float(np.abs(ys).max()))))
    P = np.asarray(P, float)
    W = np.asarray(W, float)
    H = np.asarray(H, float)
    # the root goes forward INTO the rump by two cells, so its cap is buried rather than laid against the skin
    _d = P[0] - P[1]; _d /= max(float(np.linalg.norm(_d)), 1e-12)
    P = np.vstack([P[0] + _d * TAIL_ROOT_SINK, P])
    W = np.concatenate([[W[0]], W]); H = np.concatenate([[H[0]], H])
    return [SP.sweep_tube(P, H, W, n=28, e=2.6)]


def bones():
    b = []
    # the trunk: one cross-section, its size read off u, so the breast, the waist and the shoulder shelf are the
    # section law rather than a second surface. w is the vertical half-size (B), h the lateral one (N).
    b.append(S.Bone('trunk', [(-0.095, 0, 0.235), (-0.010, 0, 0.283), (0.060, 0, 0.315), (0.105, 0, 0.335)],
                    trunk_section, shape=lambda u: np.repeat(egg_shape()[None], len(np.atleast_1d(u)), 0)))
    b.append(S.Bone('neck', [(0.092, 0, 0.328), (0.122, 0, 0.372), (0.146, 0, 0.410)],
                    neck_section, parent='trunk'))
    # A tail is a FAN of rectrices: wide and thin, widening to the tip, and SQUARE-CUT at the end rather than
    # round-capped - a round cap is what made it read as a blunt slab. In explicit mode it is MESHED (tail_parts)
    # rather than declared: at 13 mm thick it is one cell, and the extractor pinched eleven vertices along its
    # midplane. The same centreline feeds both, so the two paths differ in mesher and nothing else.
    if TAIL_MODE == 'implicit':
        b.append(S.Bone('tail', tail_centreline(),
                        tail_section, parent='trunk', cap='flat'))

    if STAGE >= 2:
        b.append(S.Bone('skull', [(0.138, 0, 0.412), (0.180, 0, 0.428), (0.218, 0, 0.430)],
                        skull_section, parent='neck'))
        L = BEAK_SCALE
        # upper mandible: straight culmen, then the hook turns down. Scaled along its own axis by BEAK_SCALE.
        # AN EAGLE'S BEAK IS SHORT, DEEP AND HOOKED. The culmen of a male golden eagle is 41 mm exposed (Birds of the
        # World appendix), so the upper mandible runs 41 mm from the cere, not the 96 mm that read as a crow, and it
        # turns down hard over the last 30%: the hook is what the face is recognised by.
        pts = np.array([[0.212, 0, 0.428], [0.228, 0, 0.429], [0.243, 0, 0.427],
                        [0.253, 0, 0.420], [0.2555, 0, 0.4105]])
        base = pts[0].copy()
        pts = base + (pts - base) * L
        b.append(S.Bone('beak', pts, beak_section, parent='skull'))
        lp = np.array([[0.216, 0, 0.408], [0.234, 0, 0.407], [0.2475, 0, 0.4045]])
        b.append(S.Bone('beakLower', lp[0] + (lp - lp[0]) * L, lower_beak_section, parent='skull'))
        if BROW:
            # THE BROW RIDGE: an eagle's face reads from the ridge over the eye as much as from the hook. A short bone
            # along the skull's upper edge, standing proud of it, so the eye sits under a shelf.
            for s2, sfx in ((1.0, 'R'), (-1.0, 'L')):
                b.append(S.Bone('brow' + sfx,
                                [(0.203, s2 * 0.0195, 0.4355), (0.187, s2 * 0.0250, 0.4405),
                                 (0.168, s2 * 0.0270, 0.4415)], brow_section, parent='skull'))
        if CERE:
            b.append(S.Bone('cere', [(0.202, 0, 0.420), (0.216, 0, 0.423)], cere_section, parent='skull'))
        if RING:
            for s2, sfx in ((1.0, 'R'), (-1.0, 'L')):
                cy, cz, rr = s2 * 0.026, 0.431, 0.0135
                th = np.linspace(0, 2 * np.pi, 9)
                ctrl = np.stack([0.196 + rr * np.sin(th), np.full(9, cy), cz + rr * np.cos(th)], 1)
                b.append(S.Bone('ring' + sfx, ctrl, ring_section, up=(0, 1, 0), parent='skull'))

    if STAGE >= 3:
        for s, sfx in ((1.0, 'R'), (-1.0, 'L')):
            sh = np.array([WING_ROOT['shoulder'][0], s * WING_ROOT['shoulder'][1], WING_ROOT['shoulder'][2]])
            el = np.array([WING_ROOT['elbow'][0], s * WING_ROOT['elbow'][1], WING_ROOT['elbow'][2]])
            wr = np.array([WING_ROOT['wrist'][0], s * WING_ROOT['wrist'][1], WING_ROOT['wrist'][2]])
            hd = np.array([WING_ROOT['hand'][0], s * WING_ROOT['hand'][1], WING_ROOT['hand'][2]])
            # A wing is a lifting surface, not a tube: each arm bone carries a cambered section whose chord is the
            # wing's chord there, the bone lying 30% of the chord behind the leading edge. The chord tapers
            # 0.20 -> 0.175 over the humerus, 0.175 -> 0.135 over the forearm, 0.135 -> 0.105 over the hand, and
            # the hand's trailing edge is where the primaries hang off it (eagle_nest.py). `section` stays a
            # superellipse of the same half-sizes because joints, fillets and nominal_area read it.
            CH = WING_CHORD
            for nm, par, c0, c1, k0, k1, ctrl in (
                    # THE HUMERUS ROOT IS BURIED, not laid against the trunk. Laid against it, the joint pinched at
                    # two vertices and the shoulder measured a p99 dihedral of 78 deg with a 168 deg fold - a crease
                    # sharper than the cell, which no blend radius removes. The tail plate taught the same lesson:
                    # bury the root by two cells and the cap disappears inside the body.
                    ('humerus', 'trunk', CH[0], CH[1], 0.17, 0.15,
                     [sh - 0.026 * (el - sh) / max(float(np.linalg.norm(el - sh)), 1e-12),
                      0.5 * (sh + el) + np.array([0, 0, 0.006]), el]),
                    ('forearm', 'humerus' + sfx, CH[1], CH[2], 0.15, 0.12,
                     [el, 0.5 * (el + wr) + np.array([0.004, 0, 0.004]), wr]),
                    ('hand', 'forearm' + sfx, CH[2], CH[3], 0.12, 0.09, [wr, hd])):
                sec, shp = wing_plan(c0, c1, k0, k1, flip=(sfx == 'L'))
                # ESHAPE=0 drops the airfoil and leaves the superellipse of the same half-sizes: the control that
                # separates "the wing plan is wrong" from "the callable section path loses surface".
                b.append(S.Bone(nm + sfx, ctrl, sec, up=(0, 0, 1), parent=par,
                                shape=shp if SHAPE_ON else None))

    if STAGE >= 1:
        for s, sfx in ((1.0, 'R'), (-1.0, 'L')):
            y = s * 0.048
            b.append(S.Bone('tibia' + sfx, [(0.000, y, 0.255), (0.000, y, 0.195), (FOOT_X, y, ANKLE_Z)],
                            tibia_section, up=(0, 1, 0), parent='trunk'))
            b.append(S.Bone('tarsus' + sfx, [(FOOT_X, y, ANKLE_Z), (FOOT_X, y, 0.088), (FOOT_X, y, 0.034)],
                            tarsus_section, up=(0, 1, 0), parent='tibia' + sfx,
                            # a callable section cannot take the network's round cap (the cap is an ellipse of the
                            # bounding (w,h) and a shag is not), and both ends of the tarsus are inside a neighbour,
                            # so flat ends are the right answer here rather than an interim
                            cap='flat', shape=(shag() if TARSUS_FEATHER else None)))

    if STAGE >= 4 and FOOT_MODE == 'implicit':
        for g in foot_geometry():
            b.append(S.Bone(g['name'], g['pts'], g['section'], up=(0, 0, 1), parent=g['parent']))
    return b


def foot_geometry():
    """THE FEET AS DATA, so the implicit bones and the explicit sweeps cannot drift apart.

    Eight features a side: three toes and their claws, the hallux and its claw. The claws are the ones the thin-feature
    guard names - claw_section tapers to 0.05 of its root, which at a 13 mm cell is a tip the extractor cannot hold,
    and the hallux claw's tip came out as a closed 36-face island sitting a fraction of a millimetre clear of its own
    claw. The same numbers build the explicit version, so switching the mode changes the mesher and nothing else.
    """
    out = []
    for s, sfx in ((1.0, 'R'), (-1.0, 'L')):
        y = s * 0.048
        foot = np.array([FOOT_X, y, 0.032])
        for ang, ln, nm in ((0.0, 0.062, 'toeMid'), (26.0, 0.050, 'toeIn'), (-26.0, 0.048, 'toeOut')):
            a = np.radians(ang)
            tip = foot + np.array([np.cos(a) * ln, np.sin(a) * ln * s, -0.018])
            mid = foot + np.array([np.cos(a) * ln * 0.5, np.sin(a) * ln * 0.5 * s, -0.005])
            out.append(dict(name=nm + sfx, pts=[foot, mid, tip], section=toe_section,
                            parent='tarsus' + sfx, tip='ring'))
            c1 = tip + np.array([np.cos(a) * 0.017, np.sin(a) * 0.017 * s, -0.009])
            c2 = tip + np.array([np.cos(a) * 0.030, np.sin(a) * 0.030 * s, -0.026])
            back = foot + np.array([np.cos(a) * ln * 0.86, np.sin(a) * ln * 0.86 * s, -0.014])
            out.append(dict(name='claw' + nm + sfx, pts=[back, c1, c2], section=claw_section,
                            parent=nm + sfx, tip='point'))
        tip = foot + np.array([-0.048, 0, -0.012])
        out.append(dict(name='hallux' + sfx, pts=[foot, foot + np.array([-0.026, 0, -0.004]), tip],
                        section=toe_section, parent='tarsus' + sfx, tip='ring'))
        back = foot + np.array([-0.041, 0, -0.009])
        out.append(dict(name='clawHallux' + sfx, pts=[back, tip + np.array([-0.024, 0, -0.020]),
                                                      tip + np.array([-0.030, 0, -0.046])],
                        section=claw_section, parent='hallux' + sfx, tip='point'))
    return out


def foot_parts():
    """THE FEET AS EXPLICIT SWEPT SOLIDS, from core/sweep1 - a claw ends at ONE VERTEX, not a collapsed ring.

    A feature thinner than the extraction cell is not a resolution setting to tune, it is a feature that has to be
    meshed rather than sampled. The claws are built from the same `foot_geometry()` the implicit path uses, so this
    is a change of mesher and not a change of anatomy.
    """
    import sweep1 as SP
    out = []
    for g in foot_geometry():
        pts = np.asarray(g['pts'], float)
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        cum = np.concatenate([[0.0], np.cumsum(seg)]) / max(seg.sum(), 1e-12)
        t = np.linspace(0.0, 1.0, 9)
        P = np.stack([np.interp(t, cum, pts[:, i]) for i in range(3)], 1)
        sec = g['section']
        rx = np.array([float(np.atleast_1d(sec(u))[0]) for u in t])
        ry = np.array([float(np.atleast_1d(sec(u))[1]) for u in t])
        if g['tip'] == 'point':
            # claw_section carries a 0.8 mm floor, which exists because the IMPLICIT field cannot hold a smaller
            # feature. An explicit sweep ends at a point, so the floor is dropped here and nowhere else.
            rx[-1] = 0.0
            ry[-1] = 0.0
        out.append(SP.sweep_tube(P, rx, ry, n=20))
    return out


def wing_pose(fold):
    if fold is None:
        return {}
    e, w = fold
    p = {}
    for sfx in ('R', 'L'):
        sgn = 1.0 if sfx == 'R' else -1.0
        p['forearm' + sfx] = ((0, 0, 1), sgn * e)
        p['hand' + sfx] = ((0, 0, 1), sgn * w)
    return p


def build(stage=None, wing=None, h=None, fold=None):
    stage = STAGE if stage is None else stage
    net = S.Network(bones(), h=h or H, fillet=FILLET, muscle=MUSCLE, groove=GROOVE, cap='round')
    if stage >= 3:
        wing = WING if wing is None else wing
        pose = wing_pose((148.0, 120.0) if fold is None else fold) if wing == 'folded' else {}
        if WING_DIHED:
            # the whole wing rotates about the FORE-AFT axis through the shoulder: the humerus is the chain's root,
            # so posing it carries the forearm, the hand and (below, in _build_once) the vanes that hang off them
            for sfx in ('R', 'L'):
                pose['humerus' + sfx] = ((1, 0, 0), (1.0 if sfx == 'R' else -1.0) * WING_DIHED)
        net.pose(pose)
    V, F = net.mesh()
    return net, V, F


def eye_parts():
    """THE EYE, FROM core/eye1 - a closed ball, two lid shells and an orbit rim, per side.

    What was here was a UV grid: chi +0 with two 24-edge boundary loops, i.e. an open TUBE with both poles missing,
    and 68 degenerate triangles in the collapsed pole rows. The audit found it (96 boundary edges, all of them the
    eyes) and the horse has the same fault in a different head, so the operation lives in core and this is a caller.
    """
    import eye1 as EY
    out = []
    for s2 in (1.0, -1.0):
        c = np.array([0.196, s2 * EYE_Y, 0.431])
        for (Pv, Fv, lab) in EY.eye_in_orbit(c, 0.0095, axis=(0.95, s2 * 0.32, 0.0), lid_open=34.0):
            out.append((Pv, Fv))
    return out


# ------------------------------------------------------------------ the rectrix fan (a tail, not a slab)
# (A DUPLICATE `_vane` USED TO SIT HERE: a ten-line version delegating to core/inherit1.sheet_from_grid.
#  Python kept the hand-written definition below and silently discarded this one, so it never ran. Deleted
#  rather than left in place, because a dead copy of the function that builds every feather is a fix waiting
#  to be applied to the wrong copy. `core/dup1.py` now refuses to build a scene with a duplicate name.)


# ------------------------------------------------------------------ the rectrix fan (a tail, not a slab)
def _vane(P, th):
    """Closed shell from a mid-surface grid P (nu, nv, 3) and a thickness th: two offset surfaces and four rim strips."""
    nu, nv = P.shape[:2]
    du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
    N = np.cross(du, dv)
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)
    T = np.broadcast_to(np.asarray(th, float), (nu, nv)) if np.ndim(th) else np.full((nu, nv), float(th))
    top, bot = P + 0.5 * T[..., None] * N, P - 0.5 * T[..., None] * N
    V = np.vstack([top.reshape(-1, 3), bot.reshape(-1, 3)])
    o = nu * nv
    F = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a = i * nv + j
            F += [[a, a + nv, a + nv + 1], [a, a + nv + 1, a + 1],
                  [o + a, o + a + nv + 1, o + a + nv], [o + a, o + a + 1, o + a + nv + 1]]
    # THE RIM'S LOOPS FOLLOW THE SURFACE'S OUTWARD NORMAL AND THE RIM QUADS ARE WOUND OPPOSITE TO THE SURFACE THEY
    # SIT ON. With N = du x dv the CCW boundary of the (u,v) square seen from +N is: j=0 with i increasing, i=nu-1
    # with j increasing, j=nv-1 with i decreasing, i=0 with j decreasing. The first list had loops 1 and 4 backwards
    # and wound every rim quad the SAME way as the top, which left 46 of 642 edges with both faces traversing them
    # the same way: the vane was not a closed solid, so bool1 refused every cut, boolean and membership test on it.
    rim = [np.arange(0, nu * nv, nv),
           np.arange(nv) + (nu - 1) * nv,
           np.arange((nu - 1) * nv + (nv - 1), -1, -nv),
           np.arange(nv - 1, -1, -1)]
    for r in rim:
        for i in range(len(r) - 1):
            a, b = r[i], r[i + 1]
            F += [[b, a, o + a], [b, o + a, o + b]]
    return V, np.array(F, int)


def tail_fan_carrier(n=9, L=0.330, W=0.058, th=0.0012, gap=0.0002, spread=40.0, stagger=0.22, droop=None,
                     nu=26, nv=8):
    """THE FAN ONTO ITS CARRIER, through core/inherit1.from_carrier with BANDS.

    The hand-built fan below places each rectrix independently and stacks them by rank along ONE normal. That happens to
    be crossing-free (all the planes are parallel), but it cannot express what a fan on a rump needs: the fan follows the
    rump's surface, and each rectrix is a function of the one beneath it. Here the fan's own plane is the carrier (as wide
    as the FAN, not one vane), and every rectrix is a band that WALKS across it as u grows.

    What the band form has to express, and does:
      - the fan angle: the band's centre walks with u as u * sin(a) in the carrier's v units;
      - STAGGER (the middle pair longest): each rectrix gets its own u1 = L_i / L;
      - the rounded tip: the band NARROWS above u = 0.85 on the same ellipse the hand-built fan uses;
      - thickness: the same lens profile as a function of u and v.
    """
    import inherit1 as I
    droop = TAIL_DROOP if droop is None else droop
    p0 = np.array(TAIL_BASE)
    p1 = np.array([-0.410, 0.0, 0.108]); p1 = p0 + (p1 - p0) * TAIL_SCALE
    ax = (p1 - p0) / np.linalg.norm(p1 - p0)
    up = np.array([0.0, 0.0, 1.0])
    lat = np.cross(up, ax); lat /= np.linalg.norm(lat)
    wid = up - (up @ ax) * ax; wid /= np.linalg.norm(wid)
    ax = ax * np.cos(np.radians(droop)) + wid * (-np.sin(np.radians(droop)))
    ax /= np.linalg.norm(ax)
    FW = 2.0 * L * np.sin(np.radians(0.5 * spread)) + W          # the carrier spans the FAN
    camber = 0.006
    uu = np.linspace(0.0, 1.0, 40); vv = np.linspace(-1.0, 1.0, 24)
    U, V = np.meshgrid(uu, vv, indexing='ij')
    # THE FAN SPREADS ALONG `lat`, NOT `wid`. `wid` is the vertical component perpendicular to the tail's axis, so a
    # carrier built on it makes the tail fan UP AND DOWN: measured on the built bird, the whole fan was 283 mm long,
    # 16 mm wide in y and 277 mm tall in z - a fish's caudal fin or a peacock's display, not an eagle's tail, which
    # fans horizontally (y ~ 280 mm, z ~ 20-40 mm). Nine rectrices were there the whole time; they were in the wrong
    # plane, which is why the tail read as a serrated trapezoid from the side. Camber now rides on `wid`.
    C = dict(P=(p0[None, None, :] + (U * L)[..., None] * ax[None, None, :]
                + (V * 0.5 * FW)[..., None] * lat[None, None, :]
                + (camber * (1.0 - V ** 2))[..., None] * wid[None, None, :]), T=th)
    half = (0.5 * W) / (0.5 * FW)
    rects = []
    for i in range(n):
        a = np.radians(-0.5 * spread + spread * i / (n - 1))
        Li = L * (1.0 - stagger * abs(i - 0.5 * (n - 1)) / (0.5 * (n - 1)))

        # v IS [0,1] IN THE OPERATOR'S PARAMETER DOMAIN. A band given in the carrier's geometric v units is clipped by
        # _bilinear and the outer rectrices collapse to a line at the carrier's edge.
        def band(t, a=a, half=half):
            t = np.asarray(t, float)
            c = t * L * np.sin(a) / (0.5 * FW)
            # THE TIP IS FLOORED AT 15 % OF THE WIDTH, NOT TAKEN TO ZERO. A tip that narrows to a mathematical point
            # collapses the grid's last row onto a line, and every quad in that row is a degenerate triangle - the
            # audit found 22 per primary and 30 on one rectrix for exactly this. A real feather tip is rounded, not a
            # point, so the floor is the honest shape as well as the non-degenerate one.
            tip = np.where(t > 0.85, np.sqrt(np.clip(1.0 - ((t - 0.85) / 0.15) ** 2, PRIM_TIP_FLOOR ** 2, 1.0)), 1.0)
            c01, h01 = 0.5 * (1.0 + c), 0.5 * half
            return c01 - h01 * tip, c01 + h01 * tip
        rects.append((0.02, Li / L, band))
    grids, rep = I.from_carrier(C, rects, gap=gap, nu=nu, nv=nv)
    out = []
    for g in grids:
        sv = g['U']; q = 0.5 * (g['V'] + 1.0)
        Tv = th * np.sqrt(np.clip(1.0 - (2 * q - 1) ** 2, 0.0, 1.0)) * (1.0 - 0.75 * sv)
        out.append(_vane(g['P'], np.maximum(Tv, 0.12 * th)))
    tipr = [np.linalg.norm(np.asarray(g['P'], float)[-1, :, :] - p0, axis=1).max() for g in grids]
    print('tail fan on its carrier: %d rectrices as BANDS on one carrier %.0f mm wide (the fan, not one vane); '
          'lift to %.1f mm; end radii %.0f..%.0f mm'
          % (len(grids), 1000 * FW, 1000 * rep['lift_last'], 1000 * min(tipr), 1000 * max(tipr)))
    return out


def tail_fan(n=9, L=0.330, W=0.058, th=0.0012, gap=0.0002, spread=40.0, stagger=0.22, droop=None, nu=22, nv=7):
    """A fan of n rectrices on the tail's own plane: each vane a rectangle in that plane, rotated about the tail root,
    and separated in RANK along the plane's normal by rank*(th + gap) - an offset family, so crossing is impossible
    by construction (inherit1's from_carrier form with a flat carrier). Root overlap and tip separation are printed:
    a row that closes at the root and opens at the tip is what a fan is."""
    if int(os.environ.get('ETAILCARRY', '1')):
        return tail_fan_carrier(n=n, L=L, W=W, th=th, gap=gap, spread=spread, stagger=stagger, droop=droop,
                                nu=26, nv=8)
    droop = TAIL_DROOP if droop is None else droop
    p0 = np.array(TAIL_BASE)
    p1 = np.array([-0.410, 0.0, 0.108]); p1 = p0 + (p1 - p0) * TAIL_SCALE
    ax = (p1 - p0) / np.linalg.norm(p1 - p0)
    up = np.array([0.0, 0.0, 1.0])
    lat = np.cross(up, ax); lat /= np.linalg.norm(lat)
    # A PERCHED TAIL IS NOT A HORIZONTAL FAN. In flight the fan is broad from above; perched, the rectrices stack and
    # the tail hangs back and down, presenting its WIDTH from the side and its thin axis from above - the opposite of a
    # horizontal fan. So the fan plane contains the tail axis and the VERTICAL, the vanes are separated in rank along
    # the LATERAL, and the whole thing droops: one law, not a tilt experiment on top of a horizontal fan.
    wid = up - (up @ ax) * ax; wid /= np.linalg.norm(wid)
    nrm = lat
    ax = ax * np.cos(np.radians(droop)) + wid * (-np.sin(np.radians(droop)))
    ax /= np.linalg.norm(ax)
    out = []
    s = np.linspace(0.0, 1.0, nu)
    q = np.linspace(0.0, 1.0, nv)
    for i in range(n):
        a = np.radians(-0.5 * spread + spread * i / (n - 1))
        d = np.cos(a) * ax + np.sin(a) * wid
        rank = abs(i - 0.5 * (n - 1))
        off = nrm * (rank * (th + gap))
        wq = W * (1.0 - 0.45 * s[:, None]) * (1.0 - 0.12 * (2 * q[None, :] - 1) ** 2)
        # A FEATHER TIP IS ROUNDED, NOT TRUNCATED. The stagger lives in the end radius; the end itself is an ellipse,
        # so nine steps read as plumage rather than as a saw.
        tipf = np.where(s > 0.85, np.sqrt(np.clip(1.0 - ((s - 0.85) / 0.15) ** 2, PRIM_TIP_FLOOR ** 2, 1.0)), 1.0)
        wq = wq * tipf[:, None]
        # STAGGERED LENGTHS: the middle pair of rectrices is longest and each neighbour shorter, which is what makes a
        # fan read as feathers rather than a paddle. Ten blades ending on one radius is a paddle; the same ten with a
        # declared stagger is a hand.
        Li = L * (1.0 - stagger * abs(i - 0.5 * (n - 1)) / (0.5 * (n - 1)))
        P = (p0[None, None, :] + off[None, None, :] + s[:, None, None] * Li * d[None, None, :]
             + (q - 0.5)[None, :, None] * wq[:, :, None] * np.cross(d, nrm)[None, None, :])
        # RIM THINNING: the vane is thickest on its own centreline and thins to nothing at both side edges and
        # towards the tip, so the rim wall that the camera sees at a grazing angle is below a cell and stops being
        # resolvable. A constant-thickness slab shows its edge as a dark outline on every view; a lens does not.
        Tv = th * np.sqrt(np.clip(1.0 - (2 * q[None, :] - 1) ** 2, 0.0, 1.0)) * (1.0 - 0.75 * s[:, None])
        Tv = np.maximum(Tv, 0.12 * th)
        out.append(_vane(P, Tv))
    root_pitch = float(np.mean([np.linalg.norm(L * 0.05 * (np.sin(np.radians(-0.5 * spread + spread * (i + 1) / (n - 1)))
                                                           - np.sin(np.radians(-0.5 * spread + spread * i / (n - 1))))) for i in range(n - 1)]))
    tip = np.array([p0 + L * (1.0 - stagger * abs(i - 0.5 * (n - 1)) / (0.5 * (n - 1)))
                    * (np.cos(np.radians(-0.5 * spread + spread * i / (n - 1))) * ax
                       + np.sin(np.radians(-0.5 * spread + spread * i / (n - 1))) * wid) for i in range(n)])
    R = np.linalg.norm(tip - p0, axis=1)
    tip_pitch = float(np.mean(np.linalg.norm(np.diff(tip, axis=0), axis=1)))
    print('tail fan: %d rectrices, vane %.1f mm thick, %.0f mm wide; root pitch %.1f mm (width/pitch %.1f), '
          'tip pitch %.1f mm (width/pitch %.2f); end radii %.0f..%.0f mm, stagger %.0f mm'
          % (n, 1000 * th, 1000 * W, 1000 * root_pitch, W / root_pitch, 1000 * tip_pitch, W / tip_pitch,
             1000 * R.min(), 1000 * R.max(), 1000 * (R.max() - R.min())))
    return out


def wing_primaries(n=6, L=None, W=0.075, th=0.0012, gap=0.0002, spread=18.0, stagger=0.16, nu=18, nv=6):
    """THE TIP BREAKS INTO PRIMARIES. A wing tip that ends on one smooth edge has no tip at all; five or six slots with
    the outermost longest is the silhouette a bird of prey is recognised by. Same law as the tail fan: vanes in one
    plane, separated in rank along that plane's normal by rank*(th + gap) so crossing is impossible by construction,
    staggered lengths, rounded tips. Only the frame differs - the wing's plane is horizontal.

    THE FRAME IS THE WHOLE ARGUMENT (see PRIM_ANG): the vanes run BACK into the chord off the span axis, because a
    primary's job is DEPTH. Built along the arm instead, the row adds span and no chord, and the wing comes out 4x
    too narrow - a plank, which is exactly how it read."""
    L = PRIM_L if L is None else L
    out = []
    for sgn in (1.0, -1.0):
        p0 = np.array([WING_ROOT['hand'][0], sgn * WING_ROOT['hand'][1], WING_ROOT['hand'][2]])
        p1 = np.array([WING_ROOT['wrist'][0], sgn * WING_ROOT['wrist'][1], WING_ROOT['wrist'][2]])
        pe = np.array([WING_ROOT['elbow'][0], sgn * WING_ROOT['elbow'][1], WING_ROOT['elbow'][2]])
        span = np.array([0.0, sgn, 0.0])
        back = np.array([-1.0, 0.0, 0.0])
        nrm = np.array([0.0, 0.0, 1.0])
        s = np.linspace(0.0, 1.0, nu)
        q = np.linspace(0.0, 1.0, nv)
        for i in range(n):
            t = i / max(n - 1, 1)                       # 0 = at the wrist, 1 = at the hand's tip
            a = np.radians(PRIM_ANG + (t - 0.5) * spread)
            d = np.cos(a) * span + np.sin(a) * back
            d /= np.linalg.norm(d)
            # THE ROOTS RUN FROM THE FOREARM TO THE HAND'S TIP, not from the wrist: rooted only on the hand, the fan's
            # leading edge begins where the arm's trailing edge stops, and the silhouette breaks at that step - a
            # notch, which is a shape fault and not a resolution one. Rooted from the elbow the fan's leading edge
            # overlaps the arm's trailing edge along its whole length, as a real wing's does.
            root = pe + (p0 - pe) * (0.30 + 0.70 * t)
            rank = (n - 1 - i)
            off = nrm * (rank * (th + gap))
            Li = L * (0.84 + 0.16 * t)                  # the outermost primary is the longest
            wq = W * (1.0 - 0.35 * s[:, None]) * (1.0 - 0.15 * (2 * q[None, :] - 1) ** 2)
            tipf = np.where(s > 0.86, np.sqrt(np.clip(1.0 - ((s - 0.86) / 0.14) ** 2, PRIM_TIP_FLOOR ** 2, 1.0)), 1.0)
            wq = wq * tipf[:, None]
            P = (root[None, None, :] + off[None, None, :] + s[:, None, None] * Li * d[None, None, :]
                 + (q - 0.5)[None, :, None] * wq[:, :, None] * np.cross(d, nrm)[None, None, :])
            Tv = th * np.sqrt(np.clip(1.0 - (2 * q[None, :] - 1) ** 2, 0, 1)) * (1.0 - 0.7 * s[:, None]) + 0.12 * th
            out.append(_vane(P, Tv))
    print('wing primaries: %d per wing, %.0f mm long (outermost) to %.0f mm (innermost), %.0f mm wide, %.0f deg off the '
          'SPAN axis, hanging BACK into the chord' % (n, 1000 * L, 1000 * L * (0.84 + 0.16 * 0), 1000 * W, PRIM_ANG))
    print('  tip width floor %.0f %% of the vane width (%.2f mm) - A MESHER CONSTRAINT, not a shape choice: a point tip '
          'collapses the grid row and every quad there is degenerate' % (100 * PRIM_TIP_FLOOR, 1000 * W * PRIM_TIP_FLOOR))
    return out


def wing_primaries_carrier(n=6, L=0.300, W=0.055, th=0.0012, gap=0.0002, spread=46.0, camber=0.012, nu=16, nv=9):
    """THE SAME ROW, INHERITED. A carrier as wide as the FAN (240 mm at the tips, not one vane), cambered like the hand
    and flattening outboard, and every vane a WEDGE of that carrier's offset family: its band walks across the carrier as
    u grows, so neighbours overlap at the tips and not at the root, which is what a primary row does. The rank lift is
    k*(thickness + gap) on the carrier's own normal, so two vanes cannot cross by construction rather than by tuning.
    Same numbers as wing_primaries() so the two rows can be compared vane for vane."""
    import inherit1 as I1
    out = []
    for sgn in (1.0, -1.0):
        p0 = np.array([WING_ROOT['hand'][0], sgn * WING_ROOT['hand'][1], WING_ROOT['hand'][2]])
        p1 = np.array([WING_ROOT['wrist'][0], sgn * WING_ROOT['wrist'][1], WING_ROOT['wrist'][2]])
        ax = (p0 - p1); ax /= np.linalg.norm(ax)
        nrm = np.array([0.0, 0.0, 1.0])
        lat = np.cross(nrm, ax) * sgn; lat /= np.linalg.norm(lat)
        FW = 2.0 * L * np.sin(np.radians(0.5 * spread)) + W
        u = np.linspace(0.0, 1.0, nu)
        v = np.linspace(-1.0, 1.0, nv)
        U, V = np.meshgrid(u, v, indexing='ij')
        zoff = camber * (1.0 - V ** 2) * (1.0 - 0.5 * U)
        P = (p0[None, None, :] + (U * L)[:, :, None] * ax[None, None, :]
             + (V * 0.5 * FW)[:, :, None] * lat[None, None, :] + zoff[:, :, None] * nrm[None, None, :])
        rects = []
        for i in range(n):
            a = np.radians(-0.5 * spread + spread * i / (n - 1))
            half = (0.5 * W) / (0.5 * FW)

            def band(uu, a=a, half=half):
                c = np.asarray(uu, float) * L * np.sin(a) / (0.5 * FW)
                c01, h01 = 0.5 * (1.0 + c), 0.5 * half
                return c01 - h01, c01 + h01
            rects.append((0.02, 1.0, band))
        grids, rep = I1.from_carrier(dict(P=P, T=th), rects, gap=gap, nu=nu, nv=8)
        for g in grids:
            out.append(_vane(g['P'], np.full(g['P'].shape[:2], th)))
    print('wing primaries (inherited): %d per wing, %d mm long, %d mm wide, %.2f mm thick, gap %.2f mm, fan %.0f deg, '
          'carrier %.0f mm wide, camber %.0f mm at the root'
          % (n, 1000 * L, 1000 * W, 1000 * th, 1000 * gap, spread, 1000 * FW, 1000 * camber))
    return out


def _build_once():
    """A MODULE THAT BUILDS ITS OBJECT AT IMPORT CHARGES EVERY IMPORTER.

    This file used to run build() at module level, so `import scenes.eagle` cost over 110 s - every probe, renderer and
    test that wanted one function from here was killed before its own first line ran. The build now happens on the first
    access to NET, V, F or EXTRA_PARTS, through the module __getattr__ below, and costs exactly what it costs to build.
    """
    if 'NET' in globals():
        return
    net, v, f = build()
    parts = (eye_parts() if STAGE >= 2 else [])
    if STAGE >= 4 and FOOT_MODE != 'implicit':
        parts = parts + foot_parts()
    if TAIL_MODE != 'implicit':
        parts = parts + tail_parts()
    if STAGE >= 1 and TAIL_FAN:
        parts = parts + tail_fan()
    if STAGE >= 3 and PRIMARIES:
        parts = parts + (wing_primaries_carrier() if PRIM2 else wing_primaries())
        if WING_DIHED:
            # THE VANES ARE SEPARATE MESHES AND A POSE DOES NOT REACH THEM. They are built at rest, so they take the
            # same shoulder rotation the bone chain got, as a matrix on their own vertices - otherwise the arm lifts
            # and the feathers stay flat, which is the worst of both.
            sh = WING_ROOT['shoulder']
            out = []
            for (Pv, Fv) in parts:
                c = Pv.mean(0)
                sgn = 1.0 if c[1] > 0 else -1.0
                a = np.radians(sgn * WING_DIHED)
                ax = np.array([1.0, 0.0, 0.0])
                K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
                R = np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * (K @ K)
                o = np.array([sh[0], 0.0, sh[2]])
                out.append((((Pv - o) @ R.T) + o, Fv))
            parts = out
    if SOCKET > 0 and STAGE >= 2:
        for s2 in (1.0, -1.0):
            net.cuts.append((np.array([0.196, s2 * EYE_Y, 0.431]),
                             np.array([SOCKET, SOCKET, SOCKET]), 0.003))
        v, f = net.mesh()
    globals().update(NET=net, V=v, F=f, EXTRA_PARTS=parts)


def __getattr__(name):
    if name in ('NET', 'V', 'F', 'EXTRA_PARTS'):
        _build_once()
        return globals()[name]
    raise AttributeError(name)

if __name__ == '__main__':
    _build_once()
    net = NET
    print('stage %d wing %s: %d bones, %d verts, %d faces, volume %.5f m3, build h %.4f'
          % (STAGE, WING, len(net.bones0), len(V), len(F), S.volume(V, F), H))
    lo, hi = V.min(0), V.max(0)
    print('  bbox x %+.3f..%+.3f  y %+.3f..%+.3f  z %+.3f..%+.3f' % (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    print('  length %.3f  height %.3f  width %.3f  length/height %.2f'
          % (hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1], (hi[0] - lo[0]) / (hi[2] - lo[2])))
    # MEASURED FROM THE BUILT VERTICES, including the separate parts - not from the intent. A span printed by the
    # builder that the build did not produce is the failure this line exists to stop.
    A = np.vstack([V] + [P for (P, Q) in EXTRA_PARTS]) if EXTRA_PARTS else V
    span = 2.0 * float(np.abs(A[:, 1]).max())
    wing = A[np.abs(A[:, 1]) > 0.35]
    chord = float(wing[:, 0].max() - wing[:, 0].min()) if len(wing) else 0.0
    print('  MEASURED span %.3f m (golden eagle 2.020) | chord %.0f mm at |y|>350 mm (real 593) | AR %.1f (real 3.4)'
          % (span, 1000 * chord, span / max(chord, 1e-9)))
