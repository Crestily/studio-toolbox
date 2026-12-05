# THE PHASE, COMPUTED FROM THE RING. Where each opening of the module rule actually falls around a drum's plan, measured as arc length from the
# plan's seam (the front centre, azimuth 0), and which of them land on the two faces the builder cuts. No booleans: this is the placement, so it
# runs in seconds and the answer is a set of positions rather than a mesh property.
# python3 -u scripts/probe_ring_phase.py
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scripts')]
import numpy as np, layout1 as LAY
src = open('scenes/tower_openings.py').read(); exec(compile(src[:src.index('def build(')], 'head', 'exec'), globals())
PLAN_STEP = 0.50

def ring(k, module, w, p):
    """Arc-length centres of n openings around drum k's plan, the first one after the seam pier, plus the plan's own polygon."""
    P = drum_plan(k); Q = np.r_[P, P[:1]]
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1); s = np.r_[0.0, np.cumsum(seg)]; Lp_ = s[-1]
    n = int(round(Lp_ / module)) if abs(Lp_ / module - round(Lp_ / module)) < 0.02 else int(np.floor((Lp_ + p) / module))
    centres = np.array([p + w / 2.0 + i * module for i in range(n)])
    # the point and outward normal at an arc length, on the polygon (piecewise straight, so the normal is the segment's)
    def at(u):
        u = u % Lp_; j = int(np.searchsorted(s, u, side='right') - 1); j = min(j, len(seg) - 1)
        f = (u - s[j]) / max(seg[j], 1e-12); pt = Q[j] + f * (Q[j + 1] - Q[j])
        d = (Q[j + 1] - Q[j]) / max(seg[j], 1e-12); nrm = np.array([d[1], -d[0]])   # counter-clockwise plan: outward is to the right of travel
        return pt, nrm
    return Lp_, n, centres, at

print('seam = the plan\'s first vertex (front centre, azimuth 0); openings run counter-clockwise from the seam pier')
for k in range(ND):
    P = drum_plan(k); Q = np.r_[P, P[:1]]; per = float(np.linalg.norm(np.diff(Q, axis=0), axis=1).sum())
    rm = LAY.ring_module(per, OPEN[0], SPACING[1] - OPEN[0], SPACING[1])
    Lp, n, centres, at = ring(k, rm['module'], OPEN[0], SPACING[1] - OPEN[0])
    # which openings land on the near face (azimuth 0, outward -y) and the far face (azimuth 180, outward +y)
    near = far = 0
    for c in centres:
        pt, nrm = at(c)
        if nrm[1] < -0.99: near += 1
        elif nrm[1] > 0.99: far += 1
    print('drum %d: perimeter %.3f, n %d, module %.4f, seam pier %.3f | on the two cut faces: %d near + %d far = %d of %d (%.1f per cent of the ring)'
          % (k, per, n, rm['module'], rm['seam_pier'], near, far, near + far, n, 100.0 * (near + far) / n))
    if k == 0:
        print('   first six centres (arc m): %s' % ', '.join('%.3f' % c for c in centres[:6]))
        print('   gaps between consecutive centres: %s' % ', '.join('%.4f' % g for g in np.diff(np.r_[centres, centres[0] + Lp])[:6]))
        pt, nrm = at(centres[0]); print('   first opening centre on the plan: (%.3f, %.3f), outward normal (%.3f, %.3f)' % (pt[0], pt[1], nrm[0], nrm[1]))
