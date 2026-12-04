# Sheet-versus-sheet clearance on the flower's own 55 petals. python3 scenes/clear1.py   (env: CLEAR, UFREE, TILT)
import os, sys, time
os.environ['PUSH'] = '0'                                       # no hand-rolled push: we want the raw arrangement
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np, constrain1 as C, flower_legend as FL
CLEAR = float(os.environ.get('CLEAR', 0.008)); UFREE = float(os.environ.get('UFREE', 0.3)); TILT = float(os.environ.get('TILT', 12)); SIDE = None if os.environ.get('SIDE', '-1') == 'auto' else int(os.environ.get('SIDE', '-1'))
V, skins, t = FL.build(); n = len(skins); order = list(range(n - 1, -1, -1))        # inner first, as the flower orders them
sheets = [dict(P=sh.P, T=sh.T, U=sh.U, V=sh.V, M=M) for sh, M, _, _ in skins]
def run(label, **kw):
    t0 = time.time(); r = C.clear_sheets(sheets, order=order, clearance=CLEAR, u_free=UFREE, side=SIDE, **kw); print('==', label, '(%.1f s)' % (time.time() - t0)); print(r.message()); return r
# baseline: nothing allowed to move (measure only)
base = run('baseline, measure only', modes=dict(tilt=dict(max_deg=0.0)), extended=False)
r2 = None
r = run('tilt only, 6 deg cap (the flower\'s own limit)', modes=dict(tilt=dict(max_deg=6.0)))
r2 = run('all modes: tilt %g deg, width 0.7, length 0.85, slide 0.1' % TILT, modes=dict(tilt=dict(max_deg=TILT), width=dict(min=0.7), length=dict(min=0.85), slide=dict(max=0.1)))
np.save('/tmp/clear1_mats.npy', r2.mats)
print('failed sheets:', [(f['sheet'], round(f['after'], 4), f['blocking'], f['alone']) for f in r2.failed_sheets][:10])
