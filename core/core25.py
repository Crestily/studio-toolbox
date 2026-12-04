"""core25: light that knows what stands in its way. General, parameters only, no object names.

  light_camera(lo, hi, light_dir, margin)      a camera looking down the light, sized to a box
  light_depth(verts, normals, ...)             how far the light gets: a depth buffer along the light
  shadow_visibility(verts, normals, ...)       per-vertex 0..1: 1 lit, 0 in shadow, soft edges
  ground_shade(verts, z0, height, ...)         a soft darkening where a surface meets a floor

Shadows here are a depth test from the light, not a global light solve: every point asks whether something
was nearer to the light than it is. One pass, no iterations, and it works for any mesh cloud the renderer
already draws. Softness comes from blurring the light's depth buffer, so the blur radius is the light's size.
"""
import numpy as np
from scipy import ndimage
from core16 import splat_buffers, _cam


def light_camera(lo, hi, light_dir, margin=1.06):
    """A camera down the light. It sits far enough back that the whole box is in front of it and its field
    of view is just wide enough to hold the box, so the depth buffer covers everything once."""
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = (lo + hi) * 0.5
    R = float(np.linalg.norm(hi - lo)) * 0.5
    L = np.asarray(light_dir, float); L = L / max(np.linalg.norm(L), 1e-9)
    dist = R * 6.0
    fov = float(np.degrees(2.0 * np.arctan(R * margin / dist)) * 1.2)
    return dict(pos=tuple(c + L * dist), target=tuple(c), fov=fov), c, R


def light_depth(verts, normals, lo, hi, light_dir, res=420, spacing=0.01):
    """The light's own depth buffer: for every pixel of the light's view, how far the nearest surface is.
    Anything further away along that line is in shadow."""
    cam, c, R = light_camera(lo, hi, light_dir)
    zb, vid, _ = splat_buffers(np.asarray(verts, float), np.asarray(normals, float), cam, res, res,
                               spacing=max(spacing, 2.0 * R / res * 0.8), ss=1)
    return zb, cam, res


def shadow_visibility(verts, normals, lo, hi, light_dir, res=420, spacing=0.01, bias=None,
                      soft=2.0, strength=1.0):
    """Per-vertex visibility from the light: 1 fully lit, 0 fully shadowed.

    How it works: the light's depth buffer says how near a surface is along every line of sight from the
    light. Each point is projected back into that buffer and compared with the nearest surface along its own
    line; if something was nearer, it is in shadow. The comparison is made as an image in the light's own
    view and then blurred, so `soft` is the size of the light's disc: a bigger blur is a bigger, softer
    light. `bias` defaults to a fraction of the structure's size and keeps a surface from shadowing itself.
    `strength` mixes the whole thing back towards flat; 0 draws no shadow at all."""
    verts = np.asarray(verts, float)
    zb, cam, N_ = light_depth(verts, normals, lo, hi, light_dir, res=res, spacing=spacing)
    lo_ = np.asarray(lo, float); hi_ = np.asarray(hi, float)
    Rsize = float(np.linalg.norm(hi_ - lo_))
    if bias is None:
        bias = 0.006 * Rsize
    finite = np.isfinite(zb)
    if not finite.any():
        return np.ones(len(verts))
    pos, fw, rt, up, sc = _cam(N_, N_, cam['pos'], cam['target'], cam['fov'])
    v = verts - pos
    zc = v @ fw; xc, yc = v @ rt, v @ up
    ok = zc > 1e-6
    px = np.clip(np.round((xc / np.maximum(zc, 1e-6) / sc) * N_ + N_ / 2 - 0.5).astype(np.int64), 0, N_ - 1)
    py = np.clip(np.round(N_ / 2 - 0.5 - (yc / np.maximum(zc, 1e-6) / sc) * N_).astype(np.int64), 0, N_ - 1)
    # per point: is something nearer to the light along my line than I am? Then the answer is written into
    # the light's own image and blurred there, which is what makes the edge of a shadow soft.
    occ = (zc > zb[py, px] + bias) & ok
    img = np.zeros(N_ * N_)
    np.maximum.at(img, py[ok] * N_ + px[ok], occ[ok].astype(float))
    img = img.reshape(N_, N_)
    if soft:
        img = ndimage.gaussian_filter(img, float(soft))
    vis = 1.0 - np.clip(img[py, px], 0.0, 1.0) * float(strength)
    return np.where(ok, vis, 1.0)


def ground_shade(verts, z0, height, strength=0.5, power=1.6):
    """A soft darkening on whatever sits near a floor at z0, fading over `height`. Not a shadow: it is the
    contact darkening that makes an object sit on a surface instead of float."""
    verts = np.asarray(verts, float)
    t = np.clip((verts[:, 2] - float(z0)) / max(float(height), 1e-9), 0.0, 1.0)
    return 1.0 - float(strength) * (1.0 - t) ** float(power)
