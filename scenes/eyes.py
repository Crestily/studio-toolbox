"""Eyeballs as their own solids: sphere, a cornea bump, iris/pupil as vertex colours. General: a sphere mesh with a gaze direction."""
import os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core']
import multiscale1 as M

def eyeball(center, radius, gaze=(0, -1, 0), level=4, iris=0.40, pupil=0.14):
    V, F = M.icosphere(level, 1.0); g = np.asarray(gaze, float); g /= np.linalg.norm(g)
    c = V @ g; ang = np.arccos(np.clip(c, -1, 1)); cornea = np.clip(1 - ang / 0.62, 0, 1)
    V = V * (1 + 0.07 * cornea ** 0.7)[:, None]
    col = np.tile([0.74, 0.66, 0.63], (len(V), 1))
    col[ang < iris] = [0.30, 0.20, 0.12]; col[ang < pupil] = [0.02, 0.02, 0.02]
    return V * radius + np.asarray(center, float), F, col
