"""fox_build: the fox as data. Every part is core41.sweep_field(ctrl, section) from a centre curve and section
profiles; blended with isosample1.blend_field; sampled with isosample1.sample_isosurface; painted with zones.
Axes: x forward, y left, z up. Metres."""
import os, sys, time
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), ROOT]
from core41 import sweep_field
import isosample1 as iso
import vary1

PARTS_DEF = []   # (name, ctrl, w_knots, h_knots, up, k)


DROP = 0.04   # hand-tuned: lower the whole upper body so legs read shorter (a real tool would derive leg length from belly height)
def add(name, ctrl, w, h, up=(0, 0, 1), k=0.02, n=2.0):
    ctrl = np.array(ctrl, float)
    if name in ('torso','chest','neck','skull','muzzle','nose','ear','cheek','eye','tail'):
        ctrl[:, 2] -= DROP
    elif name in ('fleg','haunch'):
        ctrl[0, 2] -= DROP
    PARTS_DEF.append(dict(name=name, ctrl=np.array(ctrl, float), w=w, h=h, up=up, k=k, n=n))


def mir(c):
    c = np.array(c, float); c[:, 1] *= -1; return c


# w = radius along "up-projected" axis (B), h = radius along the other (N)
# torso: w vertical, h lateral
add('torso', [(0.225, 0, 0.335), (0.02, 0, 0.335), (-0.23, 0, 0.35)],
    [(0, .05), (.07, .098), (.2, .105), (.5, .097), (.85, .092), (.95, .075), (1, .035)], [(0, .04), (.07, .07), (.2, .075), (.5, .066), (.85, .068), (.95, .055), (1, .025)], k=0.03)
add('neck', [(0.21, 0, 0.39), (0.29, 0, 0.45), (0.335, 0, 0.495)],
    [(0, .09), (.5, .07), (1, .058)], [(0, .068), (.5, .054), (1, .05)], k=0.04)
add('skull', [(0.34, 0, 0.505), (0.43, 0, 0.515)], [(0, .058), (1, .048)], [(0, .056), (1, .044)], k=0.03)
add('muzzle', [(0.41, 0, 0.502), (0.50, 0, 0.488), (0.575, 0, 0.477)],
    [(0, .04), (.5, .027), (1, .013)], [(0, .038), (.5, .023), (1, .012)], k=0.02)
add('nose', [(0.572, 0, 0.476), (0.583, 0, 0.474)], [(0, .0105), (1, .0095)], [(0, .0105), (1, .0095)], k=0.003)
for s in (1, -1):
    add('ear', [(0.375, 0.04 * s, 0.55), (0.35, 0.078 * s, 0.655)], [(0, .042), (.5, .032), (1, .005)],
        [(0, .009), (1, .0035)], up=(1, 0, 0), k=0.01)
    add('cheek', [(0.40, 0.03 * s, 0.492), (0.355, 0.052 * s, 0.462)], [(0, .026), (1, .014)], [(0, .022), (1, .014)],
        up=(0, 0, 1), k=0.02)
    add('eye', [(0.425, 0.036 * s, 0.535), (0.433, 0.038 * s, 0.537)], [(0, .0075), (1, .0065)], [(0, .0065), (1, .006)],
        k=0.0)
    # front leg: w fore-aft, h lateral
    add('fleg', [(0.18, 0.045 * s, 0.31), (0.165, 0.05 * s, 0.17), (0.17, 0.052 * s, 0.035)],
        [(0, .048), (.45, .024), (1, .016)], [(0, .038), (.45, .02), (1, .014)], up=(1, 0, 0), k=0.03)
    add('fpaw', [(0.168, 0.052 * s, 0.017), (0.205, 0.052 * s, 0.014)], [(0, .017), (1, .012)], [(0, .015), (1, .011)],
        k=0.012)
    # haunch and hind leg
    add('haunch', [(-0.17, 0.052 * s, 0.335), (-0.14, 0.058 * s, 0.215)], [(0, .08), (1, .034)], [(0, .05), (1, .028)],
        up=(1, 0, 0), k=0.04)
    add('hleg', [(-0.14, 0.058 * s, 0.215), (-0.205, 0.058 * s, 0.12), (-0.19, 0.058 * s, 0.04)],
        [(0, .032), (.5, .018), (1, .015)], [(0, .028), (.5, .016), (1, .014)], up=(1, 0, 0), k=0.03)
    add('hpaw', [(-0.19, 0.058 * s, 0.017), (-0.15, 0.058 * s, 0.014)], [(0, .017), (1, .012)], [(0, .015), (1, .011)],
        k=0.012)
add('tail', [(-0.22, 0, 0.365), (-0.34, 0, 0.395), (-0.49, 0, 0.385), (-0.63, 0, 0.32), (-0.75, 0, 0.23), (-0.835, 0, 0.15)],
    [(0, .04), (.2, .068), (.45, .095), (.75, .088), (.93, .05), (1, .012)],
    [(0, .04), (.2, .062), (.45, .088), (.75, .08), (.93, .045), (1, .011)], k=0.04)

NAMES = [p['name'] for p in PARTS_DEF]
IDX = lambda *nm: [i for i, n in enumerate(NAMES) if n in nm]


def build(spacing=0.0035, seed=0):
    fields, ks = [], []
    for p in PARTS_DEF:
        sec = iso.section_from(p['w'], p['h'], p['n'])
        fields.append(sweep_field(p['ctrl'], sec, ds=0.002, up=p['up']))
        ks.append(p['k'])
    U = iso.blend_field(fields, ks)
    t0 = time.time()
    S = iso.sample_isosurface(U, spacing=spacing, seed=seed)
    print('sampled %d in %.0fs' % (len(S.P), time.time() - t0))
    S.along = iso.along_member(S, [p['ctrl'] for p in PARTS_DEF])
    return S


ORANGE = (0.78, 0.30, 0.055)
DEEP = (0.60, 0.20, 0.03)
DARK = (0.05, 0.04, 0.04)
WHITE = (0.93, 0.89, 0.82)
GOOSE = (0.12, 0.10, 0.10)


def colour(S):
    ctx = iso.surface_ctx(S, along=S.along)
    mem = iso.member_rule
    R = vary1
    down = iso.normal_rule((0, 0, 1), 0.1, -0.5)          # 1 where the surface faces down
    front = iso.normal_rule((1, 0, 0), 0.2, 0.9)
    body = mem(IDX('torso', 'chest', 'neck', 'haunch'))
    zones = [
        (DEEP, body * iso.position_rule((0, 0, 1), 0.47, 0.30)),            # darker, richer back-to-flank
        (WHITE, mem(IDX('torso', 'chest')) * down),                          # belly
        (WHITE, mem(IDX('neck', 'chest')) * iso.normal_rule((1, 0, -0.3), 0.15, 0.7)),   # throat and chest bib
        (WHITE, mem(IDX('muzzle')) * (iso.normal_rule((0, 0, 1), 0.55, -0.1) + iso.normal_rule((0, 1, 0), 0.5, 0.9)
                                       + iso.normal_rule((0, -1, 0), 0.5, 0.9))),          # lips, jaw, sides of muzzle
        (WHITE, mem(IDX('cheek'))),
        (WHITE, mem(IDX('skull')) * iso.normal_rule((0, 0, 1), 0.1, -0.5)),
        (DARK, mem(IDX('muzzle')) * iso.position_rule((1, 0, 0), 0.568, 0.575)),
        (DARK, mem(IDX('nose')) * 2),
        (DARK, mem(IDX('eye')) * 3),
        # ears: dark back, pale inside
        (DARK, mem(IDX('ear'))),
        (GOOSE, mem(IDX('ear')) * iso.normal_rule((1, 0, 0), 0.1, 0.7) * 0.8),
        (ORANGE, mem(IDX('ear')) * iso.along_rule(0.2, 0.0) * 0.8),
        # legs: dark stockings from below the elbow / knee, upper leg orange to white inside
        (DARK, mem(IDX('fleg', 'hleg')) * iso.along_rule(0.12, 0.45)),
        (DARK, mem(IDX('fpaw', 'hpaw'))),
        # tail: pale underside, white tip, dark band before the tip
        (DEEP, mem(IDX('tail')) * iso.along_rule(0.1, 0.5)),
        (DARK, mem(IDX('tail')) * iso.along_rule(0.55, 0.68) * iso.along_rule(0.95, 0.80) * 0.55),
        (WHITE, mem(IDX('tail')) * iso.along_rule(0.78, 0.88)),
        (WHITE, mem(IDX('tail')) * down * iso.along_rule(0.0, 0.5) * 0.5),
    ]
    from vary1 import noise_field
    jit = (noise_field(freq=45, seed=3, octaves=3), 0.30)
    return iso.paint(ctx, ORANGE, zones, jitter=jit), ctx
