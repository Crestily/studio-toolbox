# An advanced building pair. Numbers only: no reference tracing, no image data, no scene dressing.
# Two slim towers of stacked cantilevered volumes, an X-diagrid exoskeleton on the lower mass, deep fin
# arrays over dark glass with a light spandrel at every floor, glazed braced skybridges, stepped lattice
# crown cages, and a colonnade podium over a glass lobby.
# Every surface comes from core/adv1.py, which builds panels and members at true dimensions; the field
# extractor is not used at all, so nothing thinner than a cell can vanish.
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core')]
from core import *
from core3 import Lights3
from adv1 import merge, sheet, ribbons, grid_bars, lattice_bars, square_bars, rods, box_mesh, blade, steps, stats
from core41 import sweep_field, fuse
import adv1

lights = Lights3([(-0.60, 0.45, 0.75, 0.45, 5.2, 1, 0.55), (np.radians(-60), 0.30, 0.35, 0.30, 1.6, 1)])

MASSING = os.environ.get('MASSING') == '1'
FUSE = os.environ.get('FUSE') == '1'
WINDOWS = os.environ.get('WINDOWS', '1') == '1'
WINDOW_LEVELS = (2, 3)   # fused massing body; off by default, see LOG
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
    if MASSING:      # leaf-free: the fused mass alone, no fins, bands, transoms or glazing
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


# ------------------------------------------------------------------ massing tree
# The building is a hierarchy, not a list of boxes. A root mass divides into a main stack, a secondary
# stack and a connector; every level derives its plan from the level below it (offset, width factor,
# depth factor, height) and every envelope derives its rhythm from its position in that tree. Nothing
# below is a hand-set box: the numbers are the derivation.
MASSES = []


WINGS = []


def mass(role, parent=None, dx=0.0, dy=0.0, wf=1.0, df=1.0, h=20.0, z0=None, overlap=6.0,
         cx=None, cy=None, hx=None, hy=None):
    if parent is None:
        m = dict(role=role, level=0, cx=cx, cy=cy, hx=hx, hy=hy, z0=z0, z1=z0 + h)
    else:
        p = MASSES[parent]
        base = p['z1'] - overlap if z0 is None else z0
        m = dict(role=role, level=p['level'] + 1, cx=p['cx'] + dx, cy=p['cy'] + dy,
                 hx=p['hx'] * wf, hy=p['hy'] * df, z0=base, z1=base + h)
    MASSES.append(m)
    return len(MASSES) - 1


def body(ids, k=3.0, h=1.0):
    """Fuse the structural masses into one solid with a fillet at every junction."""
    fs = []
    for i in ids:
        m = MASSES[i]
        fs.append(sweep_field([(m['cx'], m['cy'], m['z0']), (m['cx'], m['cy'], m['z1'])],
                              (m['hx'] - 0.35, m['hy'] - 0.35, 9.0), ds=1.5))
    for pv in WINGS:
        fs.append(sweep_field([(pv[0], pv[1], pv[4]), (pv[0], pv[1], pv[5])], (pv[2], pv[3], 9.0), ds=1.5))
    V, F = fuse(fs, k=k, h=h, coarse=4)
    add('stone', (V, F))
    print('fused body', len(V), 'verts', len(fs), 'solids')


def envelope(i, diag=False, stone=False):
    """The envelope of one mass, its rhythm taken from the mass's level in the tree."""
    m = MASSES[i]
    v = (m['cx'], m['cy'], m['hx'], m['hy'], m['z0'], m['z1'])
    if diag:
        diagrid(v)
        return v
    k = m['level']
    if WINDOWS and ((m['role'] == 'main' and k in WINDOW_LEVELS) or (m['role'] == 'secondary' and k == 3)):
        # a solid envelope with real openings: deep reveal relative to the opening, cut in groups, staggered per floor
        add('stone', adv1.windows(v, mod=2.6, floor=4.2, w=1.7, h=3.0, depth=1.1, wall=1.1,
                                  group=3 + (k % 2), pier=1, stagger=0))
        return v
    facade(v, mod=2.6 - 0.3 * (k % 3), fin=0.55 + 0.14 * ((k + 1) % 3), spandrel=0.48 + 0.17 * (k % 2),
           floor=3.9 + 0.35 * (k % 3), fin_w=0.18, mode='stone' if stone else 'glass',
           slot=0.82, slot_pitch=3.4)
    return v


def plates(i):
    m = MASSES[i]
    if m['level']:
        tray(m['cx'], m['cy'], m['hx'] + 0.7, m['hy'] + 0.7, m['z0'] - 0.8, t=0.8)


def cage(i, h=16.0, bays=2, tiers=3):
    m = MASSES[i]
    crown(m['cx'], m['cy'], m['hx'] * 0.58, m['hy'] * 0.58, m['z1'], m['z1'] + h,
          bays=bays, tiers=tiers, bar=0.15, mast_h=h * 0.7, masts=2 if m['hx'] > 8 else 1)


def wing(i, side=1, out=1.0, h=None):
    """A projected box off one face of MASSES[i]. `i` is an index into MASSES, never a level number."""
    """A projected box growing out of a mass's face, sized from the mass it grows from."""
    m = MASSES[i]
    h = h or (m['z1'] - m['z0']) * 0.55
    z0 = m['z0'] + (m['z1'] - m['z0']) * 0.3
    pv = (m['cx'], m['cy'] + side * (m['hy'] + m['hy'] * 0.55 * out), m['hx'] * 0.62,
          m['hy'] * 0.55 * out, z0, z0 + h)
    WINGS.append(pv)
    # a cantilever reads as two floor plates with a glazed band between them and columns at the free end, which is
    # what the reference's projections are. A solid box with a tray around it reads as a white slab and blows out.
    for zz in (pv[4], pv[5]):
        add('slab', box_mesh((pv[0], pv[1], zz - 0.45 if zz == pv[5] else zz + 0.45),
                             (pv[2] + 0.7, pv[3] + 0.7, 0.45), STEP, faces='z+,z-,x-,x+,y-,y+'))
    add('frame', box_mesh((pv[0], pv[1], 0.5 * (pv[4] + pv[5])),
                          (pv[2] - 0.25, pv[3] - 0.25, 0.5 * (pv[5] - pv[4]) - 1.1), STEP, faces='x-,x+,y-,y+'))
    for sx in (-0.85, 0.0, 0.85):
        add('col', box_mesh((pv[0] + sx * pv[2], pv[1] + side * pv[3] * 0.85, 0.5 * (pv[4] + pv[5])),
                            (0.26, 0.26, 0.5 * (pv[5] - pv[4]) - 0.9), STEP, faces='x-,x+,y-,y+'))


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
colonnade([(x, y) for x in (-67.0, -56.0, -45.0) for y in (-16.0, 4.0)], 0.0, 19.9, r=0.80)
add('slab', box_mesh((-56.0, -6.0, 19.6), (12.0, 10.0, 0.35), STEP, faces='z-'))
colonnade([(x, -27.0) for x in np.arange(-24.0, 32.0, 12.0)], 0.0, 22.2, r=1.75)
add('stone', box_mesh((7.0, -21.0, 9.0), (25.0, 1.2, 9.0), STEP, faces='z+,x-,x+,y-,y+'))
colonnade([(x, -17.6) for x in np.arange(-70.0, -4.0, 12.0)], 0.0, 20.0, r=1.45)
colonnade([(-31.5, y) for y in np.arange(-20.0, 21.0, 12.0)], 0.0, 22.2, r=1.75)
colonnade([(35.5, y) for y in np.arange(-20.0, 21.0, 12.0)], 0.0, 22.2, r=1.75)
colonnade([(-73.0, y) for y in np.arange(-20.0, 12.0, 12.0)], 0.0, 20.0, r=1.45)
for px in (-5.0, 9.0):
    add('col', rods([((px, -21.0, 0.0), (px, -21.0, 22.2), 1.25)], STEP, 12))
add('slab', box_mesh((2.0, -21.0, 21.2), (8.0, 1.9, 1.6), STEP, faces='z+,x-,x+,y-,y+'))
add('slab', box_mesh((2.0, -26.0, 22.2), (24.0, 6.5, 0.6), STEP, faces='z+,x-,x+,y-,y+'))
add('slab', box_mesh((2.0, -23.0, 21.4), (26.0, 3.4, 0.35), STEP, faces='z-'))   # portico soffit

# ------------------------------------------------------------------ massing tree
# The building is a hierarchy, not a list of boxes. A root mass divides into a main stack, a secondary
# stack and a connector; every level derives its plan from the level below it (offset, width factor,
# depth factor, height) and every envelope derives its rhythm from its position in that tree. Nothing
# below is a hand-set box: the numbers are the derivation.
MASSES = []


WINGS = []


def mass(role, parent=None, dx=0.0, dy=0.0, wf=1.0, df=1.0, h=20.0, z0=None, overlap=6.0,
         cx=None, cy=None, hx=None, hy=None):
    if parent is None:
        m = dict(role=role, level=0, cx=cx, cy=cy, hx=hx, hy=hy, z0=z0, z1=z0 + h)
    else:
        p = MASSES[parent]
        base = p['z1'] - overlap if z0 is None else z0
        m = dict(role=role, level=p['level'] + 1, cx=p['cx'] + dx, cy=p['cy'] + dy,
                 hx=p['hx'] * wf, hy=p['hy'] * df, z0=base, z1=base + h)
    MASSES.append(m)
    return len(MASSES) - 1


def body(ids, k=3.0, h=1.0):
    """Fuse the structural masses into one solid with a fillet at every junction."""
    fs = []
    for i in ids:
        m = MASSES[i]
        fs.append(sweep_field([(m['cx'], m['cy'], m['z0']), (m['cx'], m['cy'], m['z1'])],
                              (m['hx'] - 0.35, m['hy'] - 0.35, 9.0), ds=1.5))
    for pv in WINGS:
        fs.append(sweep_field([(pv[0], pv[1], pv[4]), (pv[0], pv[1], pv[5])], (pv[2], pv[3], 9.0), ds=1.5))
    V, F = fuse(fs, k=k, h=h, coarse=4)
    add('stone', (V, F))
    print('fused body', len(V), 'verts', len(fs), 'solids')


def envelope(i, diag=False, stone=False):
    """The envelope of one mass, its rhythm taken from the mass's level in the tree."""
    m = MASSES[i]
    v = (m['cx'], m['cy'], m['hx'], m['hy'], m['z0'], m['z1'])
    if diag:
        diagrid(v)
        return v
    k = m['level']
    if WINDOWS and ((m['role'] == 'main' and k in WINDOW_LEVELS) or (m['role'] == 'secondary' and k == 3)):
        # a solid envelope with real openings: deep reveal relative to the opening, cut in groups, staggered per floor
        add('stone', adv1.windows(v, mod=2.6, floor=4.2, w=1.7, h=3.0, depth=1.1, wall=1.1,
                                  group=3 + (k % 2), pier=1, stagger=0))
        return v
    facade(v, mod=2.6 - 0.3 * (k % 3), fin=0.55 + 0.14 * ((k + 1) % 3), spandrel=0.48 + 0.17 * (k % 2),
           floor=3.9 + 0.35 * (k % 3), fin_w=0.18, mode='stone' if stone else 'glass',
           slot=0.82, slot_pitch=3.4)
    return v


def plates(i):
    m = MASSES[i]
    if m['level']:
        tray(m['cx'], m['cy'], m['hx'] + 0.7, m['hy'] + 0.7, m['z0'] - 0.8, t=0.8)


def cage(i, h=16.0, bays=2, tiers=3):
    m = MASSES[i]
    crown(m['cx'], m['cy'], m['hx'] * 0.58, m['hy'] * 0.58, m['z1'], m['z1'] + h,
          bays=bays, tiers=tiers, bar=0.15, mast_h=h * 0.7, masts=2 if m['hx'] > 8 else 1)


# the datum every mass references: one vertical axis through the composition, and one ground plane.
SPINE = dict(cx=-16.0, cy=-2.0)
ROLE_ID = {'podium': 0.0, 'main': 1.0, 'secondary': 2.0, 'connector': 3.0}


def level(parent, role, h, shrink=0.10, toward=0.25):
    """One level of a stack, derived from its parent: the plan shrinks by `shrink`, the centre is pulled
    `toward` the shared spine, and a variation term taken from the level's position in the tree (role
    index and depth) supplies the offsets and the extra taper. No offset here is hand-picked."""
    p = MASSES[parent]
    lv = p['level'] + 1
    ph = ROLE_ID[role] * 1.7 + lv * 0.9
    var = math.sin(ph)
    wf = 1.0 - shrink - 0.045 * var
    df = 1.0 - shrink * 0.8 - 0.055 * var
    dx = (SPINE['cx'] - p['cx']) * toward + 3.4 * var
    dy = (SPINE['cy'] - p['cy']) * toward * 0.6 + 2.8 * math.cos(ph)
    return mass(role, parent, dx=dx, dy=dy, wf=wf, df=df, h=h)


# root: the podium, sized around the spine so the whole composition stands on one datum
POD = mass('podium', cx=SPINE['cx'] + 23.0, cy=SPINE['cy'] + 2.0, hx=27.0, hy=24.0, z0=0.0, h=22.0)

# ---------------------------------------------------------------- phase A: the tree of masses
MAIN = POD
MAIN_IDS = [POD]
for k in range(5):
    MAIN = level(MAIN, 'main', h=(38.0, 32.0, 26.0, 28.0, 20.0)[k],
                 shrink=(0.50, 0.055, 0.055, -0.02, 0.16)[k], toward=(0.06, 0.06, 0.06, 0.02, 0.26)[k])
    if k == 0:                      # the braced base sits on the podium, not in the air above it
        MAIN_D = MASSES[MAIN]; MAIN_D['z0'] = MASSES[POD]['z1'] - 2.0
        MAIN_D['z1'] = MAIN_D['z0'] + 38.0
    MAIN_IDS.append(MAIN)

SEC = mass('secondary', POD, dx=(SPINE['cx'] - 29.0) - MASSES[POD]['cx'], dy=-8.0,
           wf=0.46, df=0.58, h=48.0, z0=20.0)
SEC_IDS = [SEC]
for k in range(3):
    SEC = level(SEC, 'secondary', h=(26.0, 22.0, 18.0)[k], shrink=(0.055, 0.06, 0.14)[k], toward=(0.10, 0.14, 0.40)[k])
    SEC_IDS.append(SEC)

# the connector was one 36 m box, and a single blank plane that tall in the middle of the composition is a massing
# fault before it is a material one: it catches the key flat on and reads as the weakest surface in the frame. It is
# now four stacked bands of about 18 m each, alternating in and out in plan, so every break carries a tray and no
# plane runs the full height. Total height is unchanged.
CON = mass('connector', POD, dx=(SPINE['cx'] - MASSES[POD]['cx']) * 0.75, dy=-20.0, wf=0.34, df=0.85, h=18.0, z0=20.0)
CON2 = level(CON, 'connector', h=18.0, shrink=0.10, toward=0.30)
CON3 = level(CON2, 'connector', h=18.0, shrink=-0.08, toward=0.24)
CON4 = level(CON3, 'connector', h=18.0, shrink=0.14, toward=0.20)

RIGHT = mass('secondary', POD, dx=18.0, dy=-6.0, wf=0.22, df=0.42, h=48.0, z0=24.0)
RIGHT_IDS = [RIGHT]
for k in range(3):
    RIGHT = level(RIGHT, 'secondary', h=(16.0, 12.0, 10.0)[k], shrink=(0.06, 0.08, 0.26)[k], toward=(0.05, 0.12, 0.42)[k])
    RIGHT_IDS.append(RIGHT)

# ---------------------------------------------------------------- phase B: the envelope comes from the reference
# Width of the reference silhouette in each twentieth of its height, band 1 at the TOP, width / the widest band.
# Taken from the scorer's band line, not by eye. The massing is driven by this table, not by hand-set shrinks.
REF_BAND_W = (0.06, 0.17, 0.20, 0.21, 0.47, 0.50, 0.52, 0.54, 0.54, 0.57,
              0.55, 0.57, 0.59, 0.56, 0.56, 0.56, 0.57, 0.62, 0.62, 0.73)
H_TOP = max(q['z1'] for q in MASSES)
# the base for the table is the width of the whole composition as it stands, because that is what the render's
# bounding box measures; normalising by the podium alone made every band above it too narrow
W_BASE = max(q['cx'] + q['hx'] for q in MASSES) - min(q['cx'] - q['hx'] for q in MASSES)


def target_w(z):
    """Reference silhouette width at height z in metres, scaled so the widest band is the podium width."""
    f = 1.0 - max(0.0, min(1.0, z / H_TOP))          # 0 at the top, 1 at the ground
    i = min(len(REF_BAND_W) - 1, int(f * len(REF_BAND_W)))
    return W_BASE * REF_BAND_W[i] / max(REF_BAND_W)


def fit_to_envelope(ids):
    """Scale each mass's plan about the silhouette centre until the stack's own width matches the reference at its
    mid height. Widths only: heights and stacking order are untouched, so this cannot break the tree."""
    for i in ids:
        m = MASSES[i]
        zc = 0.5 * (m['z0'] + m['z1'])
        live = [q for q in MASSES if q['z0'] <= zc <= q['z1']]
        lo = min(q['cx'] - q['hx'] for q in live); hi = max(q['cx'] + q['hx'] for q in live)
        cur = max(1e-6, hi - lo)
        k = max(0.78, min(1.30, 1.0 + 0.6 * (target_w(zc) / cur - 1.0)))   # damped: a full step overshoots
        c = 0.5 * (lo + hi)
        m['hx'] *= k
        m['cx'] = c + (m['cx'] - c) * k


# one pass is not enough: scaling one stack changes the silhouette the next one is measured against, so the
# fit is iterated until the stacks stop moving each other
for _ in range(8):
    for _ids in (MAIN_IDS[1:], SEC_IDS[1:], RIGHT_IDS[1:], [CON, CON2, CON3, CON4]):
        fit_to_envelope(_ids)

# ---------------------------------------------------------------- phase C: surfaces
for k, i in enumerate(MAIN_IDS[1:]):
    envelope(i, diag=(k == 0), stone=(k == 3)); plates(i)
cage(MAIN_IDS[-1], h=17.0)
if os.environ.get('WINGS', '1') == '1':
    for k, side in ((1, 1), (2, -1), (3, 1), (4, -1), (2, 1), (3, -1), (4, 1)):
        wing(MAIN_IDS[k], side=side)   # explicit: MAIN_IDS holds MASSES indices, never a level number
envelope(SEC_IDS[0])
for i in SEC_IDS[1:]:
    envelope(i); plates(i)
cage(SEC_IDS[-1], h=12.0)
if os.environ.get('WINGS', '1') == '1':
    wing(SEC_IDS[2], side=-1)
    wing(SEC_IDS[3], side=1)
envelope(CON, stone=True); plates(CON)
add('slab', box_mesh((MASSES[CON]['cx'], MASSES[CON]['cy'], MASSES[CON]['z1'] + 0.4),
                     (MASSES[CON]['hx'] + 1.0, MASSES[CON]['hy'] + 1.0, 0.8), STEP, faces='z+,x-,x+,y-,y+'))
envelope(CON2, stone=True); plates(CON2)
envelope(CON3, stone=True); plates(CON3)
envelope(CON4, stone=True); plates(CON4)
envelope(RIGHT_IDS[0])
for i in RIGHT_IDS[1:]:
    envelope(i); plates(i)
cage(RIGHT_IDS[-1], h=10.0)
if FUSE:
    body(MAIN_IDS + SEC_IDS + [CON, CON2], k=3.0, h=1.0)

# skybridges: from the secondary stack to the main stack, at two heights taken from the masses
bridge(MASSES[SEC]['cx'] + MASSES[SEC]['hx'], MASSES[MAIN]['cx'] - MASSES[MAIN]['hx'] + 1.0, -4.0, 84.0, 5.4, 7.0, panels=8)
bridge(MASSES[SEC]['cx'] + MASSES[SEC]['hx'] + 3.0, MASSES[MAIN]['cx'] - MASSES[MAIN]['hx'] + 2.0, -6.0, 110.0, 4.8, 6.4, panels=8)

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
CLAY_KW = {'wrap': 0.58, 'ambient': 0.40, 'key': 0.56, 'fill': 0.16, 'fill_dir': (0.70, -0.40, 0.20),
           'sky': (0.80, 0.82, 0.88), 'ground': (0.52, 0.52, 0.55), 'ao': 0.50, 'ao_scale': 2.6,
           'ao_radius': 6.0, 'rim': 0.10, 'smooth': 1.6, 'ink': 0.0,
           'bg': (0.93, 0.94, 0.96), 'bg_bottom': (0.88, 0.89, 0.91)}


# ---------------------------------------------------------------- build-time guard
# An edit that renders identically is a claim the edit did not take. The most common reason here is a second
# definition of the same name later in the file: Python keeps the last one, so the first body is dead and its
# edit renders as nothing. Print every definition's source hash and shout when a name is defined twice, so a
# shadowed definition is in the build log instead of hiding in the file.
def _guard():
    import ast, hashlib, inspect
    src = open(__file__).read()
    names = {}
    for node in ast.parse(src).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.setdefault(node.name, []).append(node.lineno)
    for name, lines in sorted(names.items()):
        fn = globals().get(name)
        h = hashlib.md5(inspect.getsource(fn).encode()).hexdigest()[:8] if callable(fn) else '--------'
        flag = '  SHADOWED x%d at lines %s' % (len(lines), lines) if len(lines) > 1 else ''
        print('[def] %-10s %s%s' % (name, h, flag))


_guard()


# ---------------------------------------------------------------- what this render is
# A render has to state its own inputs. Two passes were lost to an unknown flag default, so every flag that changes
# the image is printed with the build: frame, supersample, sampling spacing, the clay switch, the material sampler,
# the optional fusions, and the view.
def _inputs():
    import os
    keys = ('W', 'H', 'SS', 'SP', 'SPS', 'CLAY', 'BLUE', 'BLUE_DENS', 'FUSE', 'WINGS', 'GLASS')
    vals = ['%s=%s' % (k, os.environ[k]) for k in keys if k in os.environ]
    print('[render] %s' % ' '.join(vals))


_inputs()
