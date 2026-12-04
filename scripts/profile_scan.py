# The profile as numbers: at each height, how far forward and how far back the surface reaches.
# Rays are parallel and the scan is in metres, so a row of the scan is a height and its first and last
# solid column are the front and the back of the shape there. No camera, no render, no eye.
# python3 scripts/profile_scan.py SCENE.py [z0 z1 step]   (default: the scene's own lo/hi, 10 mm steps)
import sys, os, importlib.util
import numpy as np
sys.path[:0] = ['/downloads/core', '/downloads/subjects', '/downloads/scenes', '/downloads']
os.chdir('/downloads')
sp = sys.argv[1] if len(sys.argv) > 1 else '/downloads/scenes/skull.py'
spec = importlib.util.spec_from_file_location('scan_scene', sp); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
F = M.SDF
LO = np.asarray(M.LO, float); HI = np.asarray(M.HI, float)
if len(sys.argv) > 4:
    z0, z1, st = float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
else:
    z0, z1, st = 0.0, float(HI[2]), 0.010
xs = np.arange(-0.160, 0.161, 0.0010)
ys = np.arange(-0.150, 0.1501, 0.0020)
print('%-7s %8s %8s %8s %8s' % ('z mm', 'front', 'back', 'depth', 'centre'))
for z in np.arange(z0, z1 + 1e-9, st):
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    P = np.stack([X.ravel(), Y.ravel(), np.full(X.size, z)], 1)
    solid = (F(P) < 0).reshape(X.shape).any(axis=1)
    if not solid.any():
        print('%-7.1f %8s %8s %8s %8s' % (z * 1000, '-', '-', '-', '-'))
        continue
    x = xs[solid]
    print('%-7.1f %8.1f %8.1f %8.1f %8.1f' % (z * 1000, x.min() * 1000, x.max() * 1000,
                                              (x.max() - x.min()) * 1000, (x.max() + x.min()) * 500))
