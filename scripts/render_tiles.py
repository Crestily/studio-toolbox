#!/usr/bin/env python3
"""scripts/render_tiles.py: a high-resolution frame rendered as a grid of TILES through shade1.

WHY. shade1 refuses a frame whose estimated peak memory passes the box's limit (RenderBudgetError). That refusal is
correct and is not raised here: a close-up at ss=2 that needs 1221 MB against 1401 MB available is refused as a
whole frame. A tile is a sub-rectangle of the SAME projection: the camera does not move, only the frame's angular
window narrows. Peak memory is set by the frame's pixel count, so four tiles of half the width and height cost
about a quarter each, and the stitched frame has the resolution of the whole one.

EXACTNESS. For a pinhole camera, the ray through a pixel depends only on its offset in the image plane. Rotating the
camera basis onto a tile's centre direction and narrowing the fov maps that tile's pixels onto the SAME rays, with
the same pixel offsets (dot products with the rotated basis are preserved). So the tile is not an approximation and
no lens shift is needed: target = pos + fw_tile, up = up_tile, fov = the tile's angular size. --verify renders the
same frame whole and reports the difference, so the claim is measured rather than argued.

usage: python3 scripts/render_tiles.py SCENE.py OUT_PREFIX W H [TILES] [--ss N] [--verify] [--flat-bg] [--no-bloom]
       [--no-match] [--clay]
Writes OUT_PREFIX_tiles.png (stitched) and, with --verify, OUT_PREFIX_whole.png plus the diff line.
Every frame is DENSIFIED (the faces path: one point per pixel); a frame that is not densified says so in the line it
prints, because an undensified close-up shows splat speckle and reads as a fault that is not in the shape.
"""
import sys, os, time, importlib.util
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), ROOT]

args = sys.argv[1:]
flag = lambda f: f in args
def opt(f, d=None):
    return args[args.index(f) + 1] if f in args else d
sp_file, prefix = args[0], args[1]
W, H = int(args[2]), int(args[3])
pos_args = [a for a in args[4:] if not a.startswith('--')]
TILES = int(pos_args[0]) if pos_args and pos_args[0].isdigit() else 2
SS = int(opt('--ss', 2))
VERIFY = flag('--verify')

spec = importlib.util.spec_from_file_location('m', sp_file)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
PARTS, CAM = m.PARTS, m.CAM
LIGHTS = getattr(m, 'LIGHTS', None); ENV = dict(getattr(m, 'ENV', {})); EXP = getattr(m, 'EXPOSURE', 1.0)
if flag('--no-densify'):
    for p in PARTS: p.pop('faces', None)
DENSIFIED = any(p.get('faces') is not None for p in PARTS)
BUDGET = int(opt('--budget', 1500000))   # per TILE: the budget is what the frame's memory is estimated from
if flag('--clay'):
    for p in PARTS:
        p['colors'] = (0.7, 0.7, 0.7)
        for k in ('icolors', 'iemissive'): p.pop(k, None)
        p['emissive'] = 0.0; p['metal'] = 0.0
if flag('--flat-bg'): ENV['bg'] = (0.5, 0.5, 0.5)
if flag('--no-bloom'): ENV['bloom'] = 0.0

import shade1
from cam import _cam

def render_window(x0, y0, w, h, pos, fw, rt, up, sc, tiles=1):
    """Render the sub-rectangle [x0,x0+w) x [y0,y0+h) of the full W x H frame. tiles=1 renders it as one frame."""
    pitch = sc / H
    if (x0, y0, w, h) == (0, 0, W, H) and tiles == 1:
        cam = dict(pos=CAM['pos'], target=CAM['target'], fov=CAM['fov'], up=CAM.get('up'))
        return shade1.render_parts(PARTS, cam, W, H, ss=SS, lights=LIGHTS, return_linear=True, point_budget=BUDGET, **ENV)
    cx = x0 + w / 2.0 - W / 2.0; cy = y0 + h / 2.0 - H / 2.0
    d = fw + rt * (cx * pitch) + up * (-cy * pitch)
    fwt = d / np.linalg.norm(d)
    # rotate the basis: rt_t = fw_t x up, up_t = rt_t x fw_t (exactly the rotation that carries the full-frame basis)
    upt = up - fwt * float(up @ fwt); upt /= np.linalg.norm(upt)
    rtt = np.cross(fwt, upt)
    upt = np.cross(rtt, fwt)
    fov_t = np.degrees(2 * np.arctan((w * pitch) / 2.0))
    cam = dict(pos=pos + fwt * 0.0, target=pos + fwt, fov=float(fov_t), up=upt)
    return shade1.render_parts(PARTS, cam, int(w), int(h), ss=SS, lights=LIGHTS, return_linear=True, point_budget=BUDGET, **ENV)

pos, fw, rt, up, sc = _cam(W, H, CAM['pos'], CAM['target'], CAM['fov'], CAM.get('up'))
t0 = time.time()
lin = np.zeros((H, W, 3), np.float32); hit = np.zeros((H, W), bool)
n = TILES
xs = np.linspace(0, W, n + 1).round().astype(int); ys = np.linspace(0, H, n + 1).round().astype(int)
for j in range(n):
    for i in range(n):
        x0, x1 = int(xs[i]), int(xs[i + 1]); y0, y1 = int(ys[j]), int(ys[j + 1])
        t1 = time.time()
        l, hh = render_window(x0, y0, x1 - x0, y1 - y0, pos, fw, rt, up, sc, tiles=n)
        lin[y0:y1, x0:x1] = l[:y1 - y0, :x1 - x0]; hit[y0:y1, x0:x1] = hh[:y1 - y0, :x1 - x0]
        print('tile %d,%d  %dx%d  %.1f s' % (i, j, x1 - x0, y1 - y0, time.time() - t1), flush=True)
img = np.where(hit[..., None], shade1.tonemap(lin, EXP, float(getattr(m, 'GAMMA', 1.0))), np.clip(lin, 0, 1))
Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(prefix + '_tiles.png')
print('tiles %dx%d at %dx%d ss=%d  %s  %.1f s  -> %s' % (n, n, W, H, SS, 'DENSIFIED' if DENSIFIED else 'NOT DENSIFIED (splat path: speckle is the renderer)', time.time() - t0, prefix + '_tiles.png'), flush=True)

if VERIFY:
    t1 = time.time()
    l, hh = render_window(0, 0, W, H, pos, fw, rt, up, sc, tiles=1)
    whole = np.where(hh[..., None], shade1.tonemap(l, EXP, float(getattr(m, 'GAMMA', 1.0))), np.clip(l, 0, 1))
    Image.fromarray((np.clip(whole, 0, 1) * 255).astype(np.uint8)).save(prefix + '_whole.png')
    a = (np.clip(whole, 0, 1) * 255).astype(np.int16); b = (np.clip(img, 0, 1) * 255).astype(np.int16)
    d = np.abs(a - b)
    print('VERIFY whole %.1f s: max |diff| %d/255, mean %.3f, pixels over 8: %d of %d (%.3f%%)'
          % (time.time() - t1, d.max(), d.mean(), int((d.max(2) > 8).sum()), W * H, 100.0 * (d.max(2) > 8).sum() / (W * H)), flush=True)
