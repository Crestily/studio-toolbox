# Read the landmarks off the numbers themselves: every feature target is built on its own and its
# extents are reported as ratios of head height, so a landmark survives any scale.
# python3 scripts/landmarks.py
import sys, json
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
from core11 import *
from core20 import *
HEAD = form_target('targets/anime_head.json')
lo = np.asarray(HEAD['start']['lo'], float); hi = np.asarray(HEAD['start']['hi'], float)
def block(P): return box(P, (lo + hi) / 2.0, (hi - lo) / 2.0, float(HEAD['start'].get('r', 0.004)))
head_f = lambda P: form_solid(P, HEAD, None, block)
H = measure(head_f, HEAD, lo, hi)['height']
g = np.stack(np.meshgrid(np.linspace(lo[0], hi[0], 61), np.linspace(lo[1], hi[1], 61),
                         np.linspace(lo[2], lo[2] + 0.06, 31), indexing='ij'), -1).reshape(-1, 3)
inside = g[head_f(g) < 0]
chin = float(inside[:, 2].min()); crown = chin + H
def bounds(path, step=0.0015):
    T = form_target(path)
    a = np.asarray(T['start']['lo'], float); b = np.asarray(T['start']['hi'], float)
    n = np.maximum(((b - a) / step).astype(int) + 1, 3)
    P = np.stack(np.meshgrid(*[np.linspace(a[i], b[i], n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3)
    f = lambda Q: form_solid(Q, T)
    v = P[f(P) < 0]
    return None if len(v) == 0 else (v.min(0), v.max(0))
def hu(z): return (z - chin) / H
LM = HEAD.get('proportions', {}).get('landmarks', {})
rows = []
def row(name, got, want=None, note=''):
    rows.append((name, None if got is None else round(got, 3), want, note))
row('head_h', H, 0.262)
hw = bounds('targets/anime_head.json', 0.003)
row('head_w', None if hw is None else (hw[1][1] - hw[0][1]) / H)
row('eye_line', hu(HEAD['eyes']['z']), LM.get('eye_line'), 'eyes.z')
row('eye_w', 2 * HEAD['eyes']['radii'][1] / H, 0.13)
row('eye_gap', (2 * HEAD['eyes']['y'] - 2 * HEAD['eyes']['radii'][1]) / H, 0.13)
for nm, path in (('nose', 'targets/anime_nose.json'), ('lips', 'targets/anime_lips.json'),
                 ('ear', 'targets/anime_ear.json')):
    b = bounds(path)
    if b is None: row(nm + '_base', None); continue
    mn, mx = b
    if nm == 'nose':
        row('nose_base', hu(mn[2]), LM.get('nose_base')); row('nose_tip', mn[0], None, 'x of tip')
        row('nostril_w', (mx[1] - mn[1]) / H, LM.get('nostril_w'), 'wing to wing')
        row('nose_len', (mx[2] - mn[2]) / H, 0.15)
    elif nm == 'lips':
        row('mouth_line', hu((mn[2] + mx[2]) / 2), LM.get('mouth_line'))
        row('lip_h', (mx[2] - mn[2]) / H, LM.get('lip_h')); row('lip_front', mn[0], None, 'x')
        row('mouth_w', (mx[1] - mn[1]) / H, LM.get('mouth_w'))
    else:
        row('ear_top', hu(mx[2]), LM.get('ear_top')); row('ear_bot', hu(mn[2]), LM.get('ear_bot'))
        row('ear_h', (mx[2] - mn[2]) / H, None if not LM.get('ear_top') else round(LM['ear_top']-LM['ear_bot'],3)); row('ear_out', mx[1], None, 'y')
print('chin z %.4f  crown z %.4f  H %.4f' % (chin, crown, H))
print('  %-12s %8s %8s  %s' % ('landmark', 'got', 'want', 'note'))
for n, g_, w, note in rows:
    print('  %-12s %8s %8s  %s' % (n, g_, w, note))
json.dump([{'name': n, 'got': g_, 'want': w, 'note': note} for n, g_, w, note in rows],
          open('/tmp/landmarks.json', 'w'), indent=1)
