"""Camera basis, numpy only. One home for _cam so a renderer does not need the whole core chain to get a camera.
_cam(W, H, pos, target, fov_deg, up=None) -> (pos, forward, right, up, sensor_scale). World is z-up.

`up` is a hint, not a promise: the basis is built from the component of the hint perpendicular to the view, so a
hint that is not perpendicular still works. When the view direction is PARALLEL to the hint (a plan view, a
vertical elevation) the cross product is zero and the old code normalised a zero vector, which returned NaN and
rendered an empty frame. It now falls back to another axis: +y for a top-down view, +x for a view along y.
A plan view is a normal thing to ask for, so it has to work without the caller tilting the camera to dodge it.
"""
import numpy as np


def _cam(W, H, pos, target, fov, up=None):
    pos = np.array(pos, float)
    fw = np.array(target, float) - pos
    fw /= np.linalg.norm(fw)
    h = np.array([0.0, 0.0, 1.0] if up is None else up, float)
    h /= max(np.linalg.norm(h), 1e-12)
    if abs(float(fw @ h)) > 0.999:                       # forward parallel to the hint: pick another axis
        h = np.array([0.0, 1.0, 0.0]) if abs(float(fw[1])) < 0.9 else np.array([1.0, 0.0, 0.0])
    rt = np.cross(fw, h)
    n = np.linalg.norm(rt)
    if n < 1e-9:
        rt = np.cross(fw, [1.0, 0.0, 0.0])
        n = np.linalg.norm(rt)
    rt /= n
    up = np.cross(rt, fw)
    return pos, fw, rt, up, np.tan(np.radians(fov) / 2) * 2
