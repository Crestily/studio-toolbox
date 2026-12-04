"""The mane test: can the fiber engine (core/fiber1.py) make a mane, or only a coat?

A mane is a volume of hair with its own silhouette and it is the largest shape on a male lion's head. A coat is a
layer of strands that follows a surface. This scene builds the strongest mane the engine can express - roots on the
skin, per-root length, comb tilted out and back, gravity droop, clumping, two layers - and the report reads what the
result actually is.

  python3 scripts/ortho_sheet.py scenes/feline_mane.py /tmp/mane 1000 780 --ss 2
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]
import feline as F          # the body: builds on import at FSCALE / FH
import fiber1 as FB

V, Fn = F._V, F._F
SCALE = F.SCALE

DENS = float(os.environ.get('MDENS', '26000'))      # strands per m^2
LEN = float(os.environ.get('MLEN', '0.150'))        # mane length at the neck, metres (lion scale)
GRAV = float(os.environ.get('MGRAV', '0.55'))
LAYERS = int(os.environ.get('MLAYERS', '2'))


def _in(P):
    x, y, z = P[:, 0] / SCALE, P[:, 1] / SCALE, P[:, 2] / SCALE
    ax = np.abs(y)
    head = (x > 0.60) & (z > 1.05) & ~((x > 0.86) & (z < 1.17))          # skull and cheeks, not the muzzle
    neck = (x > 0.33) & (x <= 0.62) & (z > 0.95)
    chest = (x > 0.26) & (x < 0.46) & (z > 0.58) & (z < 0.98)
    shoulder = (x > 0.14) & (x <= 0.34) & (z > 0.95)
    return head | neck | chest | shoulder


def mane_mask(P, N):
    return _in(P)


def _len(P, N):
    x, z = P[:, 0] / SCALE, P[:, 2] / SCALE
    # longer low on the chest and at the jaw line, shorter over the skull: a mane has a fringe, not a uniform pile
    f = 1.0 + 0.45 * np.exp(-((x - 0.40) / 0.12) ** 2) * (z < 1.05)
    f = f * (1.0 - 0.45 * np.exp(-((x - 0.75) / 0.10) ** 2))
    return LEN * f * SCALE


def _dens(P, N):
    x = P[:, 0] / SCALE
    return DENS * (0.6 + 0.4 * np.exp(-((x - 0.55) / 0.20) ** 2))


COMB = FB.comb_tilt(np.radians(38.0), np.array([-0.55, 0.0, -0.30]))

layers = [dict(density=_dens, mask=mane_mask, length=_len, width=0.0045 * SCALE, taper=0.65,
               comb=COMB, gravity=GRAV, steps=16, jitter=0.30, clump=dict(spacing=0.028 * SCALE, strength=0.55),
               ruffle_amp=0.006 * SCALE, color=((0.30, 0.22, 0.15), (0.62, 0.50, 0.34)), color_jitter=0.18)]
if LAYERS > 1:
    layers.insert(0, dict(density=lambda P, N: 2.2 * _dens(P, N), mask=mane_mask,
                          length=lambda P, N: 0.55 * _len(P, N),
                          width=0.0032 * SCALE, taper=0.5, comb=COMB, gravity=GRAV * 0.5, steps=12,
                          jitter=0.35, ruffle_amp=0.004 * SCALE,
                          color=((0.22, 0.16, 0.11), (0.40, 0.31, 0.21)), color_jitter=0.12))

if os.environ.get('MANE', '1') == '1':
    coat = FB.build_coat(V, Fn, layers, seed=7, progress=True)
else:
    coat = dict(verts=np.zeros((0, 3)), normals=np.zeros((0, 3)), colors=np.zeros((0, 3)),
                spacing=np.zeros(0), counts=[])

from core12 import mesh_normals
PARTS = [dict(verts=V, normals=mesh_normals(V, Fn), colors=(0.72, 0.72, 0.72), rough=0.6, metal=0.0,
              spacing=F.H * 1.05)]
if len(coat['verts']):
    PARTS.append(dict(verts=coat['verts'], normals=coat['normals'], colors=coat['colors'], rough=0.75, metal=0.0,
                      spacing=coat['spacing']))

VIEWS = F.VIEWS
CAM = VIEWS[F.VIEW]
LIGHTS = None
ENV = {}
EXPOSURE = 1.0

if __name__ == '__main__':
    print('mane: %d points, layers %s' % (len(coat['verts']), coat['counts']))
    if len(coat['verts']):
        rep = FB.resolve_report(coat, VIEWS['side'], 1000, 780, ss=2)
        for k, v in rep.items():
            print(' ', k, v)
        # how much of the mane is NOT an offset of the skin? distance from each point to the body surface,
        # against the distance along the root normal.
        P = coat['verts'][::37]
        d = F._NET.field(P)
        print('  hair points %.0f   distance to skin: median %.3f  p95 %.3f  max %.3f (m)'
              % (len(P), np.median(d), np.percentile(d, 95), d.max()))
        print('  bbox with mane  x %.3f..%.3f  z %.3f..%.3f' % (coat['verts'][:, 0].min(), coat['verts'][:, 0].max(),
                                                               coat['verts'][:, 2].min(), coat['verts'][:, 2].max()))
