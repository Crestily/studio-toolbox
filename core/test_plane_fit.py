import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import numpy as np, layout1 as L
rng = np.random.default_rng(1); xy = rng.uniform(-5, 5, (200, 2)); ok = True
for deg in (0.0, 3.36, 7.70):
    t = np.tan(np.radians(deg)); P = np.c_[xy, 10 + t * xy[:, 0]]; f = L.plane_fit(P)
    good = abs(f['tilt_deg'] - deg) < 1e-6 and f['res_max'] < 1e-9 and abs(f['z_spread'] - t * (xy[:, 0].max() - xy[:, 0].min())) < 1e-9
    print('%s tilted %.2f deg: fitted tilt %.4f, residual max %.2e, z spread %.4f' % ('PASS' if good else 'FAIL', deg, f['tilt_deg'], f['res_max'], f['z_spread'])); ok &= good
P = np.c_[xy, 10 + 0.3 * np.sin(xy[:, 0])]; f = L.plane_fit(P)
good = f['res_max'] > 0.05; print('%s warped ring: residual max %.3f reads as warped' % ('PASS' if good else 'FAIL', f['res_max'])); ok &= good
sys.exit(0 if ok else 1)
