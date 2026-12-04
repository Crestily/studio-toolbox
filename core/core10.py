"""core10: the three general capabilities the character render was missing.

1. decal()      - mark a surface by colour without adding geometry (whisker marks, mouth line,
                  brows, fabric print, badge faces). Before this every mark had to be a bump, so
                  marks read as gills.
2. ball_with_lid() - a ball with a gaze, an iris/pupil region and a lid shell: ball, iris, pupil, and a lid shell that can cut over the ball.
                  Before this eyes were single beads with no gaze and no lid.
3. slot_with_lip() - a slot with a lip line: interior cavity, lip crease and corner. Before this there was no mouth
                  at all, only a shallow dimple.

All general: nothing here knows about any character.
"""
from core9 import *
import numpy as np


@tool('material')
def mark_material(color, rough=0.45, metal_f0=0.04):
    """A flat marking material: colour and roughness only, no relief. General: any painted mark."""
    return plastic(color, rough=rough)


def _proj_pts(pts, project):
    pts = np.asarray(pts, float)
    if project is None:
        return pts, None
    ax = {'xy': (0, 1), 'xz': (0, 2), 'yz': (1, 2)}[project]
    return pts[:, list(ax)], ax


@tool('region')
def mark_region(pts, width=0.010, project='xz', taper=0.0, facing=None, soft=0.0):
    """A mask for a mark drawn as a polyline in a view plane. `project` picks the view ('xz' = seen
    from the side, 'xy' = from above), `facing` optionally limits the mark to surfaces whose normal
    points that way, `soft` widens the edge band. General: whisker marks, seams, stripes, lettering."""
    flat, ax = _proj_pts(pts, project)

    def mask(P, N):
        if ax is None:
            Q = P
        else:
            Q = P[:, list(ax)]
        d = polyline_dist(Q, flat)
        m = (d <= width * 0.5 + soft).astype(float)
        if facing is not None:
            f = np.asarray(facing, float)
            f = f / max(np.linalg.norm(f), 1e-9)
            m = m * (vdot(N, f[None]) > 0.0)
        return m > 0.5
    return mask


@tool('material')
def decal(pts=None, width=0.010, color=(0.35, 0.20, 0.12), rough=0.45, project='xz',
          facing=None, region=None):
    """A layer you drop into Obj(..., layers=[...]): paints a mark along a polyline (or inside any
    region function) in a flat colour, with no geometry. Returns (mask, material, None)."""
    mask = region if region is not None else mark_region(pts, width=width, project=project, facing=facing)
    return (mask, mark_material(color, rough=rough), None)


@tool('shape')
def ball_with_lid(P, c, r=0.030, look=(1.0, 0.0, 0.0), iris_r=0.55, pupil_r=0.28, lid=0.62, lid_drop=0.0):
    """A ball at c looking along `look`: returns (ball, iris_region, pupil_region, lid_cut).
    ball is a sphere of radius r; iris/pupil are regions on its front for flat colour layers;
    lid_cut is a half-space shell that can be subtracted to open or half-close the eye.
    General: any eyeball with a gaze and a lid."""
    c = np.asarray(c, float)
    L = np.asarray(look, float); L = L / max(np.linalg.norm(L), 1e-9)
    ball = sphere(P, V3(*c), r)

    def disc(rad_frac):
        def m(Q, N):
            v = Q - c
            n = np.linalg.norm(v, axis=1) + 1e-9
            cosang = (v / n[:, None]) @ L
            return (n < r * 1.02) & (cosang > np.sqrt(max(1.0 - rad_frac ** 2, 0.0)))
        return m
    lid_cut = np.maximum(sphere(P, V3(*c), r * 1.25), -(vdot(P - c, L[None]) - r * (1.0 - lid) - lid_drop))
    return ball, disc(iris_r), disc(pupil_r), lid_cut


@tool('shape')
def slot_with_lip(P, c, w=0.060, h=0.018, depth=0.014, corner=0.004, curve=0.35):
    """A slot at c: returns (cavity, lip_line). cavity is a shallow curved slot you subtract to open
    a gap; lip_line is a polyline (x,y,z) to feed decal() for the lip colour.
    General: any mouth, vent or slot with a lip line."""
    c = np.asarray(c, float)
    q = np.abs(P[:, 0] - c[0]) / max(w * 0.5, 1e-6)
    zc = c[2] + curve * h * (q ** 2)                       # corners lift a little
    inner = np.maximum(np.abs(P[:, 0] - c[0]) - w * 0.5, np.abs(P[:, 2] - zc) - h * 0.5)
    inner = np.maximum(inner, np.abs(P[:, 1] - c[1]) - depth)
    lip = [(c[0] - w * 0.5, c[1] - depth * 0.9, c[2] + curve * h),
           (c[0], c[1] - depth * 0.9, c[2]),
           (c[0] + w * 0.5, c[1] - depth * 0.9, c[2] + curve * h)]
    return inner, lip
