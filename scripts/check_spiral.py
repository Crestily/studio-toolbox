"""Print phyllo1.measure for a scene's spiral placement (read back from the matrices), plus clearance report."""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes')]
import numpy as np, phyllo1, seedhead as S
fp, info = S.build_florets()
print('floret measure', info['measured'], 'verts', info['n_verts'])
print('fibonacci parastichies:', [phyllo1.is_fibonacci(v) for v in info['measured']['parastichies']])
print('surface points', len(info['surf'].r), 'missing', info['surf'].missing, 'dome height z(0)=%.3f z(R)=%.3f' % (info['surf'].z(0), info['surf'].z(S.R_D)))
print('spacing min/med/max %.4f %.4f %.4f' % (info['spacing'].min(), np.median(info['spacing']), info['spacing'].max()))
rays, rinfo = S.build_rays(info['surf']); print('rays measure', phyllo1.measure(rinfo['M'], S.HEAD_FRAME) if False else '', 'clearance unresolved', rinfo['clearance_report'], 'max push deg %.1f' % rinfo['pushed_deg'])

if len(rinfo['tip_angles']): ta=np.degrees(rinfo['tip_angles']); print('ray tip droop deg min/median/max %.0f %.0f %.0f' % (ta.min(), np.median(ta), ta.max()))
