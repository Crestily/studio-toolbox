# Measure a built head against a face-layout sheet, in numbers.
# python3 scripts/measure_head.py scenes/fig_new.py targets/head_a.json
# Reads the part meshes from the render cache (/tmp/mc_<part>.npz, written by mesh_scene.py).
# Every number is in head units: 1.0 = the head's height, measured from the chin.
import sys, json
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
import importlib.util
sp, tp = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location('m', sp); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
T = json.load(open(tp)); L = m.L; H, W = L['head_h'], L['head_w']; chin = L['chin'][2]
def mesh(name):
    try: d = np.load('/tmp/mc_%s.npz' % name); return d['v']
    except Exception: return None
head = mesh('head'); eyes = mesh('eyes'); brows = mesh('brows'); mouth = mesh('mouth')
def hu(z): return (z - chin) / H
def wu(x): return x / W
rows = []
def add(name, got, want):
    rows.append((name, None if got is None else round(got, 3), want, None if got is None else round(got - want, 3)))
# head: width at the heights of the sheet, as half width / W * 2
def head_w_at(f):
    z = chin + f * H
    s = head[np.abs(head[:, 2] - z) < 0.004]
    return None if len(s) < 5 else wu(s[:, 1].max() - s[:, 1].min())
for nm, f in (('chin_w', 0.02), ('jaw_w', 0.16), ('cheek_w', 0.45)):
    add(nm, head_w_at(f), T[nm])
d = None if head is None else (head[:, 0].max() - head[:, 0].min())
add('head_d', None if d is None else d / H, T['head_d'])
if eyes is not None:
    for sgn in (1, -1):
        e = eyes[eyes[:, 1] * sgn > 0]
        if len(e) < 5: add('eye_w', None, T['eye_w']); continue
        add('eye_w', wu(e[:, 1].max() - e[:, 1].min()), T['eye_w'])
        add('eye_h', (e[:, 2].max() - e[:, 2].min()) / H, T['eye_h'])
        add('eye_line', hu((e[:, 2].max() + e[:, 2].min()) / 2), T['eye_line'])
        break
    g = np.abs(eyes[np.abs(eyes[:, 1]) < W * 0.5][:, 1]).min() * 2 if len(eyes) else None
    add('eye_gap', None if g is None else wu(g), T['eye_gap'])
if brows is not None:
    add('brow_line', hu(brows[:, 2].mean()), T['brow_line'])
if mouth is not None:
    add('mouth_line', hu(mouth[:, 2].mean()), T['mouth_line'])
    add('mouth_w', wu(mouth[:, 1].max() - mouth[:, 1].min()), 0.16)
print('%-10s %8s %8s %8s' % ('', 'got', 'want', 'error'))
for n, g, w, e in rows:
    print('%-10s %8s %8s %8s' % (n, g, w, e))
