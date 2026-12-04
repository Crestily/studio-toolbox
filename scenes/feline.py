"""A feline body plan, built from the general skeletal curve network in core/skin1.py.

Nothing here is an object tool: every bone is a path with a per-u section, every form is either the section curve
(ribcage depth, waist, haunch swell, muzzle taper) or the joint rule (branch fillet where a limb leaves the trunk,
gated crook fillet where a leg folds). Renderer world is z-up, x forward, y lateral, metres.

THE SCALE TEST: every number in this file is written at lion scale. FSCALE multiplies every length (control points,
section radii, camera, and the mesher voxel h). FSCALE=1 is the lion; FSCALE=0.25 is the same animal at cat size.
If the same numbers at a different scale give a cat, the toolbox scales. If they do not, that is the finding.

  python3 scripts/ortho_sheet.py scenes/feline.py /tmp/feline 900 700 --ss 2
  python3 scripts/render2.py scenes/feline.py /tmp/feline 1600 1000 --ss 2 --clay --flat-bg --no-bloom
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core')]
from scipy.interpolate import PchipInterpolator
import core41 as C, skin1 as S

SCALE = float(os.environ.get('FSCALE', '1.0'))
H = float(os.environ.get('FH', repr(0.006 * SCALE)))
FILLET = float(os.environ.get('FFILLET', '0.75'))
MUSCLE = float(os.environ.get('FMUSCLE', '0.0'))
GROOVE = float(os.environ.get('FGROOVE', '0.0'))
VIEW = os.environ.get('FVIEW', 'side')
HEAD_ON = os.environ.get('FHEAD', '1') == '1'
ROOT = float(os.environ.get('FROOT', '0.0'))     # limb root swell: 0 = off. It costs 30 deg of shoulder crease.


def _p(knots):
    """A curve of u from (u, value) knots - the general way to put detail below the profile's scale.
    C1 and shape-preserving: a piecewise-LINEAR profile makes the swept surface piecewise-ruled, which reads as
    flat panels with a hard crease at every knot. (core41.curve1d smooths whatever sample array it is handed,
    so its value at a given u depends on the batch - not usable as a section.)"""
    ks = np.array([k[0] for k in knots], float); vs = np.array([k[1] for k in knots], float)
    f = PchipInterpolator(ks, vs, extrapolate=True)
    return lambda u: f(np.clip(np.asarray(u, float), 0.0, 1.0))


def sect(wh, hw, n=2.15, dx=0.0, dy=0.0):
    """section(u) -> (w, h, n, dx, dy) from a half-height profile, a half-width profile and an exponent."""
    wf = _p(wh) if isinstance(wh, (list, tuple)) else (lambda u: np.asarray(wh, float) * np.ones_like(np.asarray(u, float)))
    hf = _p(hw) if isinstance(hw, (list, tuple)) else (lambda u: np.asarray(hw, float) * np.ones_like(np.asarray(u, float)))
    def f(u):
        u = np.asarray(u, float)
        return (wf(u), hf(u), n, np.asarray(dx, float) * np.ones_like(u), np.asarray(dy, float) * np.ones_like(u))
    return f


def limb(r0, r1, swell=(), flat=1.0, n=2.25, pw=1.0, root=0.0, root_w=0.25):
    """A limb segment: a taper plus gaussian masses at named u, plus an optional fast taper at the root (a limb
    that leaves a body thick and narrows inside the mass, so the joint has a big parent and a small child)."""
    def f(u):
        u = np.asarray(u, float)
        w = r0 + (r1 - r0) * u ** pw
        for (c, a, s) in swell:
            w = w * (1.0 + a * np.exp(-((u - c) / s) ** 2))
        if root:
            w = w * (1.0 + root * ROOT * (1.0 - np.clip(u / root_w, 0, 1)) ** 1.5)
        return (w, w * flat, n)
    return f


# ----------------------------------------------------------------- the numbers, all at lion scale (metres)
def _bones():
    b = []
    # spine: rump -> lumbar (the dip) -> mid back -> withers/ribcage -> chest front.
    # half-height and half-width are separate curves: deep chest, small waist, sloping back, rounded rump.
    b.append(S.Bone('spine', [(-0.700, 0, 0.940), (-0.330, 0, 0.905), (0.000, 0, 0.878),
                              (0.240, 0, 0.845), (0.450, 0, 0.875)],
                    sect([(0.00, 0.100), (0.13, 0.132), (0.32, 0.150), (0.55, 0.180), (0.80, 0.285), (1.00, 0.200)],
                         [(0.00, 0.082), (0.13, 0.108), (0.32, 0.085), (0.55, 0.122), (0.80, 0.185), (1.00, 0.150)],
                         n=2.2)))
    # neck: short, thick, angled up and forward.  A lion's neck is a column, not a stalk.
    # its end section is the skull's start section: a chain joint with a step there shows as a ring.
    b.append(S.Bone('neck', [(0.375, 0, 1.015), (0.500, 0, 1.105), (0.615, 0, 1.175)],
                    sect([(0.00, 0.170), (0.50, 0.140), (1.00, 0.114)],
                         [(0.00, 0.125), (0.50, 0.108), (1.00, 0.094)], n=2.3), parent='spine', k=0.060))
    if HEAD_ON:
        # skull: flat cranium, a steep drop at the brow, a short deep muzzle, widest at the zygomatic arches.
        # cranium: flat top, widest at the zygomatic arches, then a step down at the brow.
        b.append(S.Bone('skull', [(0.615, 0, 1.160), (0.702, 0, 1.167), (0.792, 0, 1.153)],
                        sect([(0.00, 0.116), (0.50, 0.118), (1.00, 0.104)],
                             [(0.00, 0.094), (0.50, 0.102), (1.00, 0.088)],
                             n=2.35), parent='neck'))
        # muzzle: its own mass, so the brow is a real step and the nose is blunt, not a taper.
        b.append(S.Bone('muzzle', [(0.780, 0, 1.133), (0.858, 0, 1.110), (0.932, 0, 1.097)],
                        sect([(0.00, 0.084), (0.50, 0.078), (1.00, 0.070)],
                             [(0.00, 0.068), (0.50, 0.056), (1.00, 0.050)],
                             n=2.5), parent='skull', k=0.030))
        b.append(S.Bone('jaw', [(0.730, 0, 1.093), (0.830, 0, 1.060), (0.900, 0, 1.043), (0.940, 0, 1.037)],
                        sect([(0.00, 0.058), (0.40, 0.048), (1.00, 0.040)],
                             [(0.00, 0.066), (0.40, 0.050), (1.00, 0.042)], n=2.3), parent='skull'))
        for s, sfx in ((1.0, 'R'), (-1.0, 'L')):
            # zygomatic arch: leaves the skull, stands off it, and its tip is buried in the muzzle.
            b.append(S.Bone('arch' + sfx, [(0.730, s * 0.088, 1.127), (0.805, s * 0.104, 1.105),
                                           (0.870, s * 0.072, 1.083)],
                            sect([(0.00, 0.028), (0.55, 0.024), (1.00, 0.018)],
                                 [(0.00, 0.024), (0.55, 0.020), (1.00, 0.015)], n=2.2),
                            up=(0, 0, 1), parent='skull'))
            # ear: a thin blade, wide and high on the skull, its cup facing forward and out.
            b.append(S.Bone('ear' + sfx, [(0.672, s * 0.078, 1.241), (0.658, s * 0.100, 1.289),
                                          (0.650, s * 0.114, 1.327)],
                            sect([(0.00, 0.068), (0.45, 0.062), (1.00, 0.048)],
                                 [(0.00, 0.015), (0.45, 0.013), (1.00, 0.010)], n=2.4),
                            up=(0, 1, 0), parent='skull'))
    b.append(S.Bone('tail', [(-0.690, 0, 0.985), (-0.762, 0, 0.870), (-0.792, 0, 0.700), (-0.800, 0, 0.560)],
                    sect([(0.00, 0.042), (0.50, 0.032), (1.00, 0.023)],
                         [(0.00, 0.040), (0.50, 0.030), (1.00, 0.021)], n=2.1), parent='spine'))

    for s, sfx in ((1.0, 'R'), (-1.0, 'L')):
        # ---------------- forelimb: thick, nearly straight, elbow high in the chest
        sh = (0.300, s * 0.100, 0.790)
        el = (0.315, s * 0.100, 0.545)
        wr = (0.330, s * 0.098, 0.305)
        mc = (0.345, s * 0.096, 0.085)
        b.append(S.Bone('foreArm' + sfx, [sh, (0.310, s * 0.100, 0.670), el],
                        limb(0.098, 0.072, swell=((0.25, 0.06, 0.35),)),
                        up=(0, 1, 0), parent='spine'))
        b.append(S.Bone('foreCannon' + sfx, [el, (0.322, s * 0.099, 0.430), wr],
                        limb(0.072, 0.048),
                        up=(0, 1, 0), parent='foreArm' + sfx))
        b.append(S.Bone('foreMeta' + sfx, [wr, (0.338, s * 0.097, 0.195), mc],
                        limb(0.048, 0.044),
                        up=(0, 1, 0), parent='foreCannon' + sfx))
        b.append(S.Bone('forePaw' + sfx, [(0.285, s * 0.096, 0.058), (0.415, s * 0.096, 0.050)],
                        sect([(0.00, 0.052), (0.35, 0.052), (1.00, 0.044)],
                             [(0.00, 0.052), (0.40, 0.058), (1.00, 0.052)], n=2.5),
                        up=(0, 0, 1), parent='foreMeta' + sfx))

        # ---------------- hindlimb: haunch, stifle forward, hock back
        hp = (-0.455, s * 0.098, 0.885)
        st = (-0.335, s * 0.105, 0.600)
        hk = (-0.505, s * 0.100, 0.330)
        mh = (-0.470, s * 0.097, 0.085)
        b.append(S.Bone('hindFemur' + sfx, [hp, (-0.400, s * 0.102, 0.740), st],
                        limb(0.132, 0.082, swell=((0.25, 0.06, 0.35),)),
                        up=(0, 1, 0), parent='spine'))
        b.append(S.Bone('hindTibia' + sfx, [st, (-0.420, s * 0.103, 0.465), hk],
                        limb(0.082, 0.047),
                        up=(0, 1, 0), parent='hindFemur' + sfx))
        b.append(S.Bone('hindMeta' + sfx, [hk, (-0.487, s * 0.099, 0.200), mh],
                        limb(0.047, 0.041),
                        up=(0, 1, 0), parent='hindTibia' + sfx))
        b.append(S.Bone('hindPaw' + sfx, [(-0.525, s * 0.097, 0.058), (-0.395, s * 0.097, 0.050)],
                        sect([(0.00, 0.050), (0.35, 0.050), (1.00, 0.042)],
                             [(0.00, 0.050), (0.40, 0.056), (1.00, 0.050)], n=2.5),
                        up=(0, 0, 1), parent='hindMeta' + sfx))
    # every length above is at lion scale: apply the one scale factor here and nowhere else
    for x in b:
        x.ctrl = x.ctrl * SCALE
        x.k = None if x.k is None else x.k * SCALE
        x.ds = 0.004 * (SCALE if os.environ.get('FDS', '1') == '1' else 1.0)
        x.section = _scaled(x.section)
    return b


def _scaled(section):
    def f(u):
        s = section(u)
        if len(s) == 3:
            w, h, n = s
            return (w * SCALE, h * SCALE, n)
        w, h, n, dx, dy = s
        return (w * SCALE, h * SCALE, n, dx * SCALE, dy * SCALE)
    return f


def build(h=None):
    net = S.Network(_bones(), h=h or H, fillet=FILLET, muscle=MUSCLE, groove=GROOVE, cap='round')
    V, F = net.mesh()
    return net, V, F


_NET, _V, _F = build()
from core12 import mesh_normals
PARTS = [dict(verts=_V, normals=mesh_normals(_V, _F), colors=(0.72, 0.72, 0.72), rough=0.6, metal=0.0,
              spacing=H * 1.05)]


def ortho(center, direction, height_m, up=None):
    """A long lens from far away: near-orthographic, framed to `height_m` vertically."""
    d = np.asarray(direction, float); d = d / np.linalg.norm(d)
    c = np.asarray(center, float) * SCALE
    dist = 60.0 * SCALE
    cam = dict(pos=tuple(c - d * dist), target=tuple(c), fov=float(np.degrees(2 * np.arctan(height_m * SCALE / (2 * dist)))))
    if up is not None:
        cam['up'] = tuple(up)
    return cam


CENTER = (0.15, 0.0, 0.655)
VH = 1.55
VIEWS = dict(
    side=ortho(CENTER, (0, 1, 0), VH),
    front=ortho(CENTER, (-1, 0, 0), VH),
    # a true plan view: the camera takes an up hint (core/cam.py), so this is 90 degrees, not a tilted dodge.
    top=ortho(CENTER, (0, 0, -1), VH, up=(0, 1, 0)),
    tq=ortho((0.10, 0.0, 0.58), (-0.72, 0.66, -0.20), VH * 1.15),
)
CAM = VIEWS.get(VIEW, VIEWS['side'])
LIGHTS = None
ENV = {}
EXPOSURE = 1.0

if __name__ == '__main__':
    print('feline scale %.3f  h %.4f  root %.2f  %d bones  %d verts  %d faces  volume %.5f m3'
          % (SCALE, H, ROOT, len(_NET.bones0), len(_V), len(_F), S.volume(_V, _F)))
    print('  bbox x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f'
          % (_V[:, 0].min(), _V[:, 0].max(), _V[:, 1].min(), _V[:, 1].max(), _V[:, 2].min(), _V[:, 2].max()))
    # cross sections as built: slice the mesh and read the extents, against the section the numbers asked for
    for nm, us in (('spine', (0.80,)), ('neck', (0.50,))):
        b = _NET.bones[_NET.index[nm]]
        path = _NET.paths[_NET.index[nm]]
        for u in us:
            p = path[int(round(u * (len(path) - 1)))]
            m = np.abs(_V[:, 0] - p[0]) < 0.6 * H
            if not m.any():
                continue
            w, h, n = b.section(u)[:3]
            print('  section %-11s u=%.2f  width %.3f (asked %.3f)  depth %.3f (asked %.3f)'
                  % (nm, u, _V[m][:, 1].max() - _V[m][:, 1].min(), 2 * h,
                     _V[m][:, 2].max() - _V[m][:, 2].min(), 2 * w))
    ang, ca, mid = S.edge_dihedral(_V, _F)
    for (i, j, rho, q, reach, gate, bis, rm) in _NET.joints:
        # mask to the ball around THIS joint AND to the two bones that meet there: a max over the ball alone
        # reports whichever joint happens to be nearby, which is how the same ear joint read 60, 170 and 175 deg
        # on three builds that differ elsewhere.
        d = np.linalg.norm(mid - q, axis=1) < 1.2 * max(rm, rho * 2)
        dp = np.min(np.linalg.norm(mid[:, None, :] - _NET.paths[i][None, ::4, :], axis=2), axis=1)
        dc = np.min(np.linalg.norm(mid[:, None, :] - _NET.paths[j][None, ::4, :], axis=2), axis=1)
        d = d & (np.minimum(dp, dc) < 3.0 * max(rm, rho))
        print('  joint %-13s <- %-12s rho %.4f gate %.2f  concave %5.1f deg'
              % (_NET.bones[j].name, _NET.bones[i].name, rho, gate, float(ca[d].max()) if d.any() else 0.0))
