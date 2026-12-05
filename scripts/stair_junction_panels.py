"""Two junction panels: the post entering the rail, and the post entering the tread.

One frame cannot show both ends at a scale where the post is legible: the post is 0.89 m long and 24 mm across, so a
frame holding the whole post makes it 22 px wide, and a frame that makes it 80 px wide holds 0.3 m. So: two panels,
each framed on one junction, each with its own scale bar, both bars measured back out of the saved file.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE, os.path.join(ROOT, 'scenes')]

import formcheck1 as FC          # noqa: E402
import stair_pass as SP          # noqa: E402
import stair_rail as R           # noqa: E402
from stair_section import camera_below, check_bar   # noqa: E402

GREY = (0.72, 0.72, 0.73)
GREEN = (0.45, 0.62, 0.50)
TAN = (0.70, 0.60, 0.45)


def post_segmented(sp, nseg=24, nring=24):
    """The post split into `nseg` rings along its length.

    bool1.cylinder gives one quad strip per side face, 0.024 x 0.886 m, which at 3115 px/m is a 75 x 2760 px triangle -
    the rasteriser allocates by triangle bbox and dies on it. Splitting the post into short rings keeps every triangle
    small enough to crop to a junction panel.
    """
    zs = np.linspace(sp['z0'], sp['z1'], nseg + 1)
    ang = np.linspace(0, 2 * np.pi, nring, endpoint=False)
    cx, cy = sp['r'] * np.cos(sp['th']), sp['r'] * np.sin(sp['th'])
    V = []
    for z in zs:
        for a in ang:
            V.append((cx + R.POST_R * np.cos(a), cy + R.POST_R * np.sin(a), z))
    V = np.array(V)
    F = []
    for k in range(nseg):
        for j in range(nring):
            a = k * nring + j
            b = k * nring + (j + 1) % nring
            c = (k + 1) * nring + (j + 1) % nring
            d = (k + 1) * nring + j
            F.append((a, b, c)); F.append((a, c, d))
    ci = len(V)
    V = np.vstack([V, [[cx, cy, sp['z0']], [cx, cy, sp['z1']]]])
    for j in range(nring):
        b = (j + 1) % nring
        F.append((ci, b, j))
        F.append((ci + 1, nseg * nring + j, nseg * nring + b))
    return V, np.array(F, int)


def crop_box(V, F, ctr, half):
    return (np.abs(V[F] - ctr) < half).all(axis=(1, 2))


def cut_away(V, F, p0, normal):
    """Cutaway: keep the triangles on the far side of the plane through p0 with the given normal.

    An opaque rail cannot show a post that ends inside it - from every outside view the rail's own wall is what you
    see. So the near half is cut away and the sheet says so: the cut faces are open, this is a cutaway, not a section.
    """
    n = np.asarray(normal, float)
    n = n / np.linalg.norm(n)
    cen = V[F].mean(axis=1)
    return ((cen - np.asarray(p0, float)) @ n) <= 0.0


def render(meshes, own, ctr, frame_m, cell, out_png, head, note, bar_m=0.05):
    V = np.vstack([M[0] for M in meshes])
    Fs, off = [], 0
    for M in meshes:
        Fs.append(M[1] + off)
        off += len(M[0])
    F = np.vstack(Fs)
    own = np.asarray(own, int)
    Rm = camera_below(az_deg=35.0, el_deg=-16.0)
    scale = 0.90 * cell / frame_m
    r = SP.rasterise_ids(V, F, Rm, ctr, scale, cell, 2)
    ALB = {0: GREY, 1: GREEN, 2: TAN}
    alb_f = np.zeros((len(F), 3))
    for k, c in ALB.items():
        alb_f[own == k] = c
    n = r['nrm']
    k_ = np.clip(n @ FC.LIGHT_KEY, 0, 1); fl = np.clip(n @ FC.LIGHT_FILL, 0, 1); sky = 0.5 + 0.5 * n[..., 1]
    lit = 0.28 + 0.62 * k_ + 0.14 * fl + 0.10 * sky
    idb = r['idbuf']
    alb = np.where((idb >= 0)[..., None], alb_f[np.clip(idb, 0, len(F) - 1)], 0.0)
    img = np.where(r['mask'][..., None], np.clip(alb * lit[..., None], 0, 1), FC.BG)
    ss = r['ss']
    if ss > 1:
        Sd = img.shape[0] // ss
        img = img.reshape(Sd, ss, Sd, ss, 3).mean((1, 3))
    im = Image.fromarray((img * 255).astype(np.uint8)).convert('RGB')
    d = ImageDraw.Draw(im)
    x0, y0 = 26, im.height - 40
    L = int(round(bar_m * scale))
    d.rectangle([x0, y0, x0 + L - 1, y0 + 5], fill=(20, 20, 22))   # PIL fills both ends: L-1 px is exactly L
    d.text((x0, y0 - 20), '%.0f mm = %.0f px   (%.0f px/m, frame %.2f m)'
           % (bar_m * 1000, bar_m * scale, scale, frame_m), fill=(20, 20, 22), font=SP._font(14, True))
    SP.stamp(im, head, '', note)
    im.save(out_png)
    check_bar(out_png, x0, y0 + 2, L)
    return scale


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--post', type=int, default=8)
    ap.add_argument('--cell', type=int, default=900)
    ap.add_argument('--panel', default='both', choices=['both', 'top', 'foot'])
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    solid, info, parts = R.build('coarse', union=False)
    sp = parts['specs'][a.post]
    RV, RF = parts['rail']
    PV, PF = post_segmented(sp)
    TV, TF = parts['stair_parts']['treads']

    if a.panel in ('both', 'top'):
        ct = np.array([sp['r'] * np.cos(sp['th']), sp['r'] * np.sin(sp['th']), sp['z1']])
        Rm = camera_below(az_deg=35.0, el_deg=-16.0)
        keep_r = crop_box(RV, RF, ct, 0.30) & cut_away(RV, RF, ct, Rm[2])   # cutaway: the viewer's half of the rail goes
        keep_p = crop_box(PV, PF, ct, 0.30)   # crop the post too: its 0.89 m side faces span 2700 px at this scale and
        s1 = render([(RV, RF[keep_r]), (PV, PF[keep_p])],   # the rasteriser allocates by triangle bbox, which kills it
                    [0] * int(keep_r.sum()) + [1] * int(keep_p.sum()), ct, 0.26, a.cell,
                    os.path.join(a.out, 'panel_top.png'),
                    'stair_rail   pass 01   JUNCTION  post %d into the rail' % a.post,
                    'CUTAWAY: near half of the rail removed through the post axis, cut faces open   |   '
                    'post top 10 mm above the rail underside, 20 mm below its top')
        print('panel_top scale %.0f px/m, post %.0f px' % (s1, 0.024 * s1))
    if a.panel in ('both', 'foot'):
        cb = np.array([sp['r'] * np.cos(sp['th']), sp['r'] * np.sin(sp['th']), sp['z0'] + 0.02])
        keep_rb = crop_box(RV, RF, cb, 0.30)
        Rmb = camera_below(az_deg=35.0, el_deg=-16.0)
        keep_t = crop_box(TV, TF, cb, 0.30) & cut_away(TV, TF, cb, Rmb[2])
        keep_pb = crop_box(PV, PF, cb, 0.30)
        s2 = render([(PV, PF[keep_pb]), (TV, TF[keep_t])],
                    [1] * int(keep_pb.sum()) + [2] * int(keep_t.sum()), cb, 0.26, a.cell,
                    os.path.join(a.out, 'panel_foot.png'),
                    'stair_rail   pass 01   JUNCTION  post %d into tread %d' % (a.post, a.post),
                    'CUTAWAY: near half of the tread removed through the post axis, cut faces open   |   '
                    'post base 20 mm below the tread top, inside the 40 mm plate',
                    bar_m=0.05)
        print('panel_foot scale %.0f px/m, post %.0f px' % (s2, 0.024 * s2))


if __name__ == '__main__':
    main()
