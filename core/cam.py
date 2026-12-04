"""Camera basis, numpy only. One home for _cam so a renderer does not need the whole core chain to get a camera.
_cam(W, H, pos, target, fov_deg) -> (pos, forward, right, up, sensor_scale). World is z-up."""
import numpy as np


def _cam(W, H, pos, target, fov):
    pos = np.array(pos, float)
    fw = np.array(target, float) - pos
    fw /= np.linalg.norm(fw)
    rt = np.cross(fw, [0, 0, 1])
    rt /= np.linalg.norm(rt)
    up = np.cross(rt, fw)
    return pos, fw, rt, up, np.tan(np.radians(fov) / 2) * 2
