# An advanced building pair. Numbers only: no reference tracing, no image data, no scene dressing.
# Two slim towers of stacked cantilevered volumes, an X-diagrid exoskeleton on the lower mass, deep fin
# arrays over dark glass with a light spandrel at every floor, glazed braced skybridges, stepped lattice
# crown cages, and a colonnade podium over a glass lobby.
# Every surface comes from core/adv1.py, which builds panels and members at true dimensions; the field
# extractor is not used at all, so nothing thinner than a cell can vanish.
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core')]
from core import *
from core3 import Lights3
from adv1 import merge, sheet, ribbons, grid_bars, lattice_bars, square_bars, rods, box_mesh, blade, steps, stats

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

MASSING = os.environ.get('MASSING') == '1'
STEP = 0.38          # vertex step; the render spacing sits just over it so the discs meet
MOD = 3.20           # fin spacing: wide enough that the dark glass reads between the fins
FLOOR = 4.20         # floor to floor
G = {k: [] for k in ('glass', 'lobby', 'stone', 'frame', 'band', 'fin', 'diag', 'slab', 'truss', 'col', 'crown', 'mast', 'accent')}


def add(key, mesh):
    G[key].append(mesh)


def faces(cx, cy, hx, hy, z0):
    """The four vertical faces of a rectangular volume, each as (corner, across, outward)."""
    return [((cx - hx, cy - hy, z0), (2 * hx, 0.0, 0.0), (0.0, -1.0, 0.0)),
            ((cx + hx, cy + hy, z0), (-2 * hx, 0.0, 0.0), (0.0, 1.0, 0.0)),
            ((cx - hx, cy + hy, z0), (0.0, -2 * hy, 0.0), (-1.0, 0.0, 0.0)),
            ((cx + hx, cy - hy, z0), (0.0, 2 * hy, 0.0), (1.0, 0.0, 0.0))]


def facade(v, mod=MOD, floor=FLOOR, inset=0.30, fin=0.55, fin_w=0.22, spandrel=0.70, sp_out=0.06,
           glass=True, fins=True, bands=True, gkey='glass', mode='glass', slot=0.9, slot_pitch=4.4, fin_break=0.18):
    """A curtain wall as the reference reads it: dark glass set back, a deep vertical fin at every bay,
    a light spandrel band at every floor, a thin transom on its head, and a slab edge at the top."""
    cx, cy, hx, hy, z0, z1 = v
    h = z1 - z0
    up = np.array([0.0, 0.0, h])
    if MASSING:      # leaf-free: the mass alone, no fins, bands, transoms or glazing
        add('stone', box_mesh((cx, cy, 0.5 * (z0 + z1)), (hx, hy, 0.5 * h), STEP, faces='z+,x-,x+,y-,y+'))
        return
    for o, u, n in faces(cx, cy, hx, hy, z0):
        o = np.asarray(o, float); u = np.asarray(u, float); n = np.asarray(n, float)
        nu = steps(np.linalg.norm(u), mod)
        nv = steps(h, floor)
        if mode == 'stone':
            add('stone', sheet(o - n * 0.02, u, up, STEP))
            ns = steps(np.linalg.norm(u), slot_pitch)
            rs = np.random.RandomState(int(17 + round(np.linalg.norm(u))))
            for i in range(ns):
                off = (i + 0.5 + 0.18 * rs.randn()) / ns
                w = slot * (0.55 + 0.9 * rs.rand())
                a = o + u * off - n * 0.12 + up * (0.15 + 0.3 * rs.rand())
                add(gkey, sheet(a, u * (w / np.linalg.norm(u)), up * (0.55 + 0.35 * rs.rand()), STEP))
        elif glass:
            add(gkey, sheet(o - n * inset, u, up, STEP))
        if bands:
            for j in range(1, nv):
                a = o + n * sp_out + up * (j / nv) - np.array([0.0, 0.0, spandrel * 0.5])
                add('band', ribbons([np.stack([a, a + u])], spandrel, n, STEP))
                b = o + n * (sp_out + 0.05) + up * (j / nv) + np.array([0.0, 0.0, 0.08])
                add('frame', ribbons([np.stack([b, b + u])], 0.14, n, STEP))
        if fins and mode != 'stone':
            un = u / np.linalg.norm(u)          # a fin's half-width is a distance, not a share of the face
            half = np.abs(n) * (fin * 0.5) + np.abs(un) * (fin_w * 0.5) + np.array([0.0, 0.0, h * 0.5])
            rs = np.random.RandomState(int(31 + round(np.linalg.norm(u) * 7 + h)))
            drop = rs.rand(nu + 1) < fin_break
            for i in range(nu + 1):
                if drop[i]:
                    continue
                c = o + u * (i / nu) + n * (fin * 0.5) + np.array([0.0, 0.0, h * 0.5])
                add('fin', box_mesh(c, half, STEP, faces='x-,x+,y-,y+'))
        a = o + n * 0.55 + up
        add('band', ribbons([np.stack([a, a + u])], 1.7, n, STEP))


def diagrid(v, cell=14.5, bar=(2.6, 1.0), frame_bar=0.26):
    """An exposed X-braced exoskeleton over the four faces: deep square diagonals, no vertical grid,
    a heavy frame round every face, and the curtain wall behind it."""
    cx, cy, hx, hy, z0, z1 = v
    h = z1 - z0
    up = np.array([0.0, 0.0, h])
    for o, u, n in faces(cx, cy, hx, hy, z0):
        o = np.asarray(o, float); u = np.asarray(u, float); n = np.asarray(n, float)
        nu = max(1, int(round(np.linalg.norm(u) / cell)))
        nv = max(1, int(round(h / cell)))
        segs = []
        for i in range(nu):
            for j in range(nv):
                a = o + u * (i / nu) + up * (j / nv)
                b = o + u * ((i + 1) / nu) + up * ((j + 1) / nv)
                c = o + u * (i / nu) + up * ((j + 1) / nv)
                d = o + u * ((i + 1) / nu) + up * (j / nv)
                segs += [(a, b), (c, d)]
        add('diag', square_bars(segs, bar[0], bar[1], n, STEP))
        for a in (o, o + up):
            add('diag', square_bars([(a, a + u)], 1.9, 1.0, n, STEP))
        for b in (o, o + u):
            add('diag', square_bars([(b, b + up)], 1.9, 1.0, n, STEP))
        add('frame', sheet(o - n * 1.7, u, up, STEP))
        add('frame', grid_bars(o + n * 0.07, u, up, nu * 5, nv * 2, frame_bar, n, STEP))
        for j in range(1, nv * 2):
            a = o + n * 0.55 + up * (j / (nv * 2)) - np.array([0.0, 0.0, 0.55])
            add('band', ribbons([np.stack([a, a + u])], 1.1, n, STEP))


def crown(cx, cy, hx, hy, z0, z1, bays=2, tiers=3, bar=0.15, mast_h=0.0, masts=2):
    """An open lattice cage on the roof: braced faces, perimeter beams, corner posts, masts."""
    up = np.array([0.0, 0.0, z1 - z0])
    for o, u, n in faces(cx, cy, hx, hy, z0):
        o = np.asarray(o, float); u = np.asarray(u, float); n = np.asarray(n, float)
        add('crown', lattice_bars(o, u, up, bays, tiers, bar, n, STEP))
        add('crown', ribbons([np.stack([o, o + u])], 0.30, (0.0, 0.0, 1.0), STEP))
    add('mast', box_mesh((cx, cy, 0.5 * (z0 + z1)), (hx * 0.42, hy * 0.42, 0.5 * (z1 - z0) - 0.6), STEP, faces='x-,x+,y-,y+'))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = np.array([cx + sx * hx, cy + sy * hy, z0])
            add('crown', rods([(p, p + np.array([0.0, 0.0, z1 - z0]), 0.22)], STEP, 6))
    if mast_h:
        for k in range(masts):
            px = cx + (-0.35 + 0.7 * k) * hx
            py = cy + (-0.3 + 0.6 * k) * hy
            add('mast', rods([((px, py, z1), (px, py, z1 + mast_h), 0.24, 0.05)], STEP, 6))


def bridge(x0, x1, cy, z, width, depth, panels=7, bar=0.36, chords=0.32):
    """A braced skybridge: four chords, posts and X webs on the side faces, a floor, glazed sides."""
    hw = width * 0.5; hd = depth * 0.5
    for sy in (-1, 1):
        for sz in (-1, 1):
            add('truss', rods([((x0, cy + sy * hw, z + sz * hd), (x1, cy + sy * hw, z + sz * hd), chords)], STEP, 6))
    for sy in (-1, 1):
        n = np.array([0.0, sy, 0.0])
        for i in range(panels + 1):
            x = x0 + (x1 - x0) * i / panels
            add('truss', ribbons([np.stack([(x, cy + sy * hw, z - hd), (x, cy + sy * hw, z + hd)])], bar, n, STEP))
        for i in range(panels):
            xa = x0 + (x1 - x0) * i / panels
            xb = x0 + (x1 - x0) * (i + 1) / panels
            add('truss', ribbons([np.stack([(xa, cy + sy * hw, z - hd), (xb, cy + sy * hw, z + hd)])], bar, n, STEP))
            add('truss', ribbons([np.stack([(xa, cy + sy * hw, z + hd), (xb, cy + sy * hw, z - hd)])], bar, n, STEP))
        add('glass', sheet((x0, cy + sy * hw, z - hd), (x1 - x0, 0.0, 0.0), (0.0, 0.0, 2 * hd), STEP))
    for sz in (-1, 1):
        n = np.array([0.0, 0.0, float(sz)])
        for i in range(panels + 1):
            x = x0 + (x1 - x0) * i / panels
            add('truss', ribbons([np.stack([(x, cy - hw, z + sz * hd), (x, cy + hw, z + sz * hd)])], bar, n, STEP))
    add('slab', sheet((x0, cy - hw, z - hd), (x1 - x0, 0.0, 0.0), (0.0, 2 * hw, 0.0), STEP))


def colonnade(pts, z0, z1, r=1.0):
    """A row of round columns from a list of ground points."""
    for p in pts:
        add('col', rods([((p[0], p[1], z0), (p[0], p[1], z1), r)], STEP, 10))


def tray(cx, cy, hx, hy, z, t=0.7, rail=1.1):
    """A cantilevered floor plate with a rail: the thin projecting tray that reads as a shadow gap."""
    add('slab', box_mesh((cx, cy, z), (hx, hy, t * 0.5), STEP, faces='z+,x-,x+,y-,y+'))
    for o, u, n in faces(cx, cy, hx, hy, z + t * 0.5):
        o = np.asarray(o, float); u = np.asarray(u, float); n = np.asarray(n, float)
        add('frame', ribbons([np.stack([o + np.array([0, 0, rail]), o + u + np.array([0, 0, rail])])], 0.09, n, STEP))
        add('frame', ribbons([np.stack([o, o + np.array([0, 0, rail])])], 0.09, n, STEP))


# ------------------------------------------------------------------ the numbers
# podium: a colonnade over a glazed lobby, a slim roof plate, and a heavy entrance portal
facade((7.0, 0.0, 23.0, 22.0, 0.0, 22.0), mod=4.2, floor=11.0, fin=0.22, fin_w=0.18, spandrel=1.1, sp_out=0.1, gkey='lobby')
for zl in (7.0, 14.0):
    add('slab', box_mesh((7.0, 0.0, zl), (21.0, 16.5, 0.35), STEP, faces='z+'))
add('slab', box_mesh((7.0, 0.0, 22.6), (26.0, 28.0, 1.1), STEP, faces='z+,x-,x+,y-,y+'))
# the base is one continuous mass: a low stone bar carrying the secondary tower, joined to the lobby
facade((-36.0, -4.0, 36.0, 16.0, 0.0, 20.0), mod=4.6, floor=10.0, fin=0.45, fin_w=0.26, spandrel=0.9,
       sp_out=0.1, gkey='lobby')
add('slab', box_mesh((-36.0, -4.0, 20.4), (37.0, 17.0, 0.7), STEP, faces='z+,x-,x+,y-,y+'))
colonnade([(x, -27.0) for x in np.arange(-25.0, 30.0, 7.5)], 0.0, 22.2, r=0.95)
colonnade([(x, -17.6) for x in np.arange(-68.0, -4.0, 7.5)], 0.0, 20.0, r=0.85)
colonnade([(-29.5, y) for y in np.arange(-18.0, 19.0, 7.5)], 0.0, 22.2, r=0.95)
colonnade([(33.5, y) for y in np.arange(-18.0, 19.0, 7.5)], 0.0, 22.2, r=0.95)
colonnade([(-71.0, y) for y in np.arange(-18.0, 10.0, 7.5)], 0.0, 20.0, r=0.85)
for px in (-5.0, 9.0):
    add('col', rods([((px, -21.0, 0.0), (px, -21.0, 22.2), 1.25)], STEP, 12))
add('slab', box_mesh((2.0, -21.0, 21.2), (8.0, 1.9, 1.6), STEP, faces='z+,x-,x+,y-,y+'))
add('slab', box_mesh((2.0, -26.0, 22.2), (24.0, 6.5, 0.6), STEP, faces='z+,x-,x+,y-,y+'))
add('slab', box_mesh((2.0, -23.0, 21.4), (26.0, 3.4, 0.35), STEP, faces='z-'))   # portico soffit

# main tower: four slim volumes, each cantilevered off the one below, the lowest wearing the exoskeleton
A = [(12.0, 1.0, 11.5, 13.5, 24.0, 62.0),
     (17.0, 2.0, 10.5, 13.0, 56.0, 88.0),
     (9.0, -4.0, 9.5, 11.5, 82.0, 108.0),
     (15.0, 1.0, 8.5, 10.5, 102.0, 130.0),
     (11.0, -2.0, 7.0, 9.0, 124.0, 144.0)]
diagrid(A[0])
facade(A[1], mod=1.9, fin=0.85, spandrel=0.50, fin_w=0.18)
facade(A[2], mod=2.8, fin=0.75, spandrel=0.85, floor=3.9, mode='stone', slot=0.82, slot_pitch=3.4)
facade(A[3], mod=2.0, fin=0.95, spandrel=0.48, floor=4.6, fin_w=0.18)
facade(A[4], mod=1.7, fin=0.60, spandrel=0.62, fin_w=0.18)
for (cx0, cy0, hx0, hy0, z0, z1) in A[1:]:      # the plate belongs to the volume above it
    tray(cx0, cy0, hx0 + 0.7, hy0 + 0.7, z0 - 0.8, t=0.8)
# glazed boxes that cantilever out of a tower face: each overlaps the face it grows from
PROJ = [(26.0, 3.0, 8.0, 8.5, 74.0, 88.0),
        (9.0, -17.0, 8.0, 8.0, 96.0, 108.0),
        (15.0, 15.0, 7.0, 7.0, 118.0, 130.0),
        (4.0, 18.0, 9.0, 7.5, 52.0, 66.0),
        (12.0, -19.0, 8.5, 8.0, 62.0, 76.0)]
for pv in PROJ:
    facade(pv, mod=1.8, fin=0.55, spandrel=0.55, fin_w=0.18)
    tray(pv[0], pv[1], pv[2] + 1.6, pv[3] + 1.6, pv[4] - 0.9, t=0.7)
    add('slab', box_mesh((pv[0], pv[1], 0.5 * (pv[4] + pv[5])), (pv[2] - 0.4, pv[3] - 0.4, 0.30), STEP, faces='z+'))
    add('slab', box_mesh((pv[0], pv[1], pv[5] + 0.3), (pv[2] + 1.2, pv[3] + 1.2, 0.5), STEP, faces='z+'))
crown(11.0, -2.0, 6.4, 6.0, 144.0, 161.0, bays=2, tiers=3, bar=0.15, mast_h=11.0, masts=2)

# secondary tower
B = [(-48.0, -8.0, 13.0, 14.0, 20.0, 82.0),
     (-55.0, -8.0, 11.0, 13.0, 76.0, 106.0),
     (-47.0, -8.0, 9.0, 11.0, 100.0, 126.0),
     (-53.0, -9.0, 7.5, 9.5, 120.0, 144.0)]
diagrid(B[0])
facade(B[1], mod=2.2, fin=0.65, spandrel=0.75, fin_w=0.18)
facade(B[2], mod=1.8, fin=0.80, spandrel=0.50, floor=4.5, fin_w=0.18)
facade(B[3], mod=2.4, fin=0.60, spandrel=0.60, fin_w=0.18)
for (cx0, cy0, hx0, hy0, z0, z1) in B[1:]:
    tray(cx0, cy0, hx0 + 0.7, hy0 + 0.7, z0 - 0.8, t=0.8)
for pv in [(-63.0, -8.0, 6.0, 7.5, 84.0, 96.0), (-40.0, -22.0, 7.0, 7.5, 64.0, 78.0)]:
    facade(pv, fin=0.50)
    tray(pv[0], pv[1], pv[2] + 1.5, pv[3] + 1.5, pv[4] - 0.9, t=0.7)
    add('slab', box_mesh((pv[0], pv[1], pv[5] + 0.3), (pv[2] + 1.1, pv[3] + 1.1, 0.5), STEP, faces='z+'))
crown(-53.0, -9.0, 5.6, 5.2, 144.0, 158.0, bays=2, tiers=3, bar=0.15, mast_h=10.0, masts=1)

# the central mass that makes the complex one body instead of two stacks with a hole between them
C = (-20.0, -2.0, 14.0, 12.0, 20.0, 56.0)
diagrid(C, cell=15.0)
add('slab', box_mesh((-20.0, -2.0, 56.4), (15.0, 13.0, 0.8), STEP, faces='z+,x-,x+,y-,y+'))
facade((-20.0, -2.0, 12.0, 10.5, 56.0, 70.0), mod=2.0, fin=0.70, spandrel=0.55, fin_w=0.18)

# skybridges: from the secondary tower to the main tower
bridge(-48.0, 6.5, -4.0, 84.0, 5.4, 7.0, panels=8)
bridge(-41.0, -0.5, -6.0, 110.0, 4.8, 6.4, panels=8)

# ------------------------------------------------------------------ assemble
MESHES = {}
for k, parts in G.items():
    if parts:
        MESHES[k] = merge(parts)
        print(k, stats(*MESHES[k]))

BBOX = ((-96.0, -70.0, -1.0), (72.0, 55.0, 176.0))
scene = Scene([], lights, bbox=BBOX, floor_pool=0.0, floor_gloss=0.0)
scene_form = Scene([], lights, bbox=BBOX, floor_pool=0.0, floor_gloss=0.0)

COLORS = {'glass': (0.09, 0.14, 0.21), 'lobby': (0.46, 0.51, 0.58), 'stone': (0.94, 0.92, 0.87),
          'frame': (0.15, 0.17, 0.20), 'band': (0.95, 0.94, 0.91), 'fin': (0.56, 0.56, 0.55),
          'diag': (0.62, 0.65, 0.70), 'slab': (0.88, 0.87, 0.83), 'truss': (0.64, 0.67, 0.72),
          'col': (0.90, 0.88, 0.84), 'crown': (0.66, 0.69, 0.74), 'mast': (0.24, 0.25, 0.27),
          'accent': (0.42, 0.34, 0.26)}
MATERIALS = {'glass': dict(alpha=1.0, spec=0.85, rough=0.06, refl=0.70, fres=3.0),
             'matte': dict(alpha=1.0, spec=0.10, rough=0.62),
             'metal': dict(alpha=1.0, spec=0.45, rough=0.30, refl=0.12)}
MATERIALS_OF = {'lobby': 'glass', 'glass': 'glass', 'stone': 'matte', 'accent': 'metal', 'frame': 'metal', 'band': 'matte', 'fin': 'matte', 'diag': 'metal',
                'slab': 'matte', 'truss': 'metal', 'col': 'matte', 'crown': 'metal', 'mast': 'metal'}
DEFAULT_COLOR = (0.72, 0.72, 0.74)
SPACING = {k: 0.45 for k in G}
VIEWS = {'three4': dict(pos=(-306.0, 274.0, 26.0), target=(-4.0, 0.0, 82.0), fov=26),
         'front': dict(pos=(0.0, -440.0, 55.0), target=(0.0, 0.0, 76.0), fov=26),
         'side': dict(pos=(-440.0, 0.0, 55.0), target=(0.0, 0.0, 76.0), fov=26)}
LIGHT = (-0.45, 0.55, 0.72)
CLAY_KW = {'wrap': 0.58, 'ambient': 0.46, 'key': 0.92, 'fill': 0.16, 'fill_dir': (0.70, -0.40, 0.20),
           'sky': (0.80, 0.82, 0.88), 'ground': (0.52, 0.52, 0.55), 'ao': 0.50, 'ao_scale': 2.6,
           'ao_radius': 6.0, 'rim': 0.14, 'smooth': 1.6, 'ink': 0.0,
           'bg': (0.93, 0.94, 0.96), 'bg_bottom': (0.88, 0.89, 0.91)}
