#!/usr/bin/env python3
"""The ear sheet: the left ear region, clay, from three directions, with the instrument's three findings marked.

Marks are the measurements, not decorations: the thinnest wall (1.2223 mm, 0.764 cells), the cusp contact (0.0375 mm, where
the surface comes within 0.023 cells of itself) and the fold-back edges at phase 0.00. Flat neutral background, one light,
shape only. usage: python3 scripts/ear_sheet.py [--cell 0.0016] [--out DIR]
"""
import argparse, os, sys
import numpy as np
sys.path[:0] = ['core', 'scenes']
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import head_masses as H

WALL = np.array([-78.38, 15.40, -17.40]) * 1e-3
CUSP = np.array([-73.20, 18.70, -2.70]) * 1e-3
LO = np.array([-0.094, -0.004, -0.042]); HI = np.array([-0.060, 0.034, 0.010])


def clay(V, F, light=(-0.55, -0.45, 0.62)):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    n = fn / np.maximum(np.linalg.norm(fn, axis=1), 1e-30)[:, None]
    L = np.array(light, float); L /= np.linalg.norm(L)
    shade = 0.42 + 0.55 * np.clip(n @ L, 0, 1)
    return np.clip(np.stack([shade, shade * 0.99, shade * 0.97], 1), 0, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cell', type=float, default=0.0016)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    V, F = H._head(a.cell, True)
    keep = np.all((V >= LO) & (V <= HI), axis=1)
    sel = keep[F].all(1)
    Vs, Fs = V, F[sel]
    col = clay(Vs, Fs)
    # the fold-back edges at this phase, computed the same way the sweep counts them
    fn = np.cross(Vs[Fs[:, 1]] - Vs[Fs[:, 0]], Vs[Fs[:, 2]] - Vs[Fs[:, 0]])
    nf = fn / np.maximum(np.linalg.norm(fn, axis=1), 1e-30)[:, None]
    E = np.concatenate([Fs[:, [0, 1]], Fs[:, [1, 2]], Fs[:, [2, 0]]]); FID = np.tile(np.arange(len(Fs)), 3)
    _, inv = np.unique(np.sort(E, 1), axis=0, return_inverse=True); o = np.argsort(inv, kind='stable'); s = inv[o]
    st = np.nonzero(np.r_[True, s[1:] != s[:-1]])[0]; c = np.diff(np.r_[st, len(s)]); t = st[c == 2]
    e0, e1 = o[t], o[t + 1]
    ang = np.degrees(np.arccos(np.clip((nf[FID[e0]] * nf[FID[e1]]).sum(1), -1, 1)))
    fb = E[e0[ang > 150]]
    views = [('FROM THE LEFT', (-1.0, 0.0, 0.06)), ('FROM BEHIND-LEFT', (-0.65, 0.75, 0.10)), ('FROM ABOVE-LEFT', (-0.55, -0.25, 0.80))]
    fig = plt.figure(figsize=(13.5, 5.0), facecolor='white')
    for i, (name, (ex, ey, ez)) in enumerate(views):
        ax = fig.add_subplot(1, 3, i + 1, projection='3d')
        ax.computed_zorder = False          # draw order decides, so the markers are not swallowed by the surface
        pc = Poly3DCollection(Vs[Fs] * 1e3, facecolors=col, edgecolors=col, linewidths=0.25, zorder=1)
        ax.add_collection3d(pc)
        # THE SIX EDGES ARE ONE PLACE: their midpoints span 1.62 mm and sit within 1.35 mm of the orange cusp mark, so six separate
        # marks would pile onto the orange dot and a reader could not tell which finding they were looking at. One blue ring around
        # the cusp mark says what the measurement says - the fold-back set and the cusp contact are the same junction.
        _c = Vs[fb].mean(1).mean(0) * 1e3
        ax.scatter(_c[0], _c[1], _c[2], facecolors='none', edgecolors='#1f4fd8', s=340, linewidths=1.8, zorder=6)
        ax.scatter(*WALL * 1e3, color='#d02020', s=130, depthshade=False, edgecolors='white', linewidths=0.9, zorder=6)
        ax.scatter(*CUSP * 1e3, color='#e07b00', s=130, depthshade=False, edgecolors='white', linewidths=0.9, zorder=6)
        ax.set_proj_type('ortho')
        ax.view_init(elev=np.degrees(np.arcsin(ez / np.linalg.norm([ex, ey, ez]))),
                     azim=np.degrees(np.arctan2(ey, ex)))
        ax.set_box_aspect((HI[0] - LO[0], HI[1] - LO[1], HI[2] - LO[2]))
        ax.set_xlim(LO[0] * 1e3, HI[0] * 1e3); ax.set_ylim(LO[1] * 1e3, HI[1] * 1e3); ax.set_zlim(LO[2] * 1e3, HI[2] * 1e3)
        ax.set_axis_off(); ax.set_title(name, fontsize=9, color='#333333')
    fig.text(0.01, 0.965, 'left ear, clay, one light, shape only   body hash c6b4ada3   h 1.60 mm', fontsize=9, color='#222222')
    fig.text(0.01, 0.055, 'RED  thinnest wall 1.2223 mm = 0.764 cells at (-78.4, 15.4, -17.4) mm      '
                          'ORANGE  cusp contact 0.0375 mm = 0.023 cells at (-73.2, 18.7, -2.7) mm', fontsize=8, color='#222222')
    fig.text(0.01, 0.018, 'BLUE RING  the six fold-back edges at phase 0.00: their midpoints span 1.62 mm and sit within 1.35 mm of the ORANGE mark, '
                          'so the fold-back set and the cusp contact are one junction, not two', fontsize=8, color='#222222')
    out = a.out or 'renders/ear/p01_c6b4ada3'
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, 'ear_sheet.png')
    fig.savefig(path, dpi=150, facecolor='white')
    print('wrote %s  (%d faces in the region, %d fold-back edges marked)' % (path, len(Fs), len(fb)))


if __name__ == '__main__':
    main()
