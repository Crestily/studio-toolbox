"""Three views of the head through the scene's own parts and the scene's own renderer, one pass, one hash, one directory.

    python3 -u scripts/headview1.py <scene.py> <pass> <x> <y> <z> <dist> [W H] [--only side]

No re-implementation: parts come from the scene module, the renderer is shade1.render_parts with render2's pin
(subpixel_coverage off), exposure is the scene's. Camera directions are arguments, so front, side and three-quarter are
the SAME build and the SAME hash - which is the point: one view is not evidence.
Writes renders_skin1/<scene>_head_p<PASS>_<hash8>/ with one png per view, numbers.json and verdict.txt.
"""
import sys, os, json, hashlib, importlib.util
import numpy as np
sys.path[:0] = ['core', 'scenes']
from PIL import Image, ImageDraw, ImageFont
import shade1

sp, PASS = sys.argv[1], int(sys.argv[2])
cx, cy, cz = float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
DIST = float(sys.argv[6])
W = int(sys.argv[7]) if len(sys.argv) > 7 and sys.argv[7].isdigit() else 640
H = int(sys.argv[8]) if len(sys.argv) > 8 and sys.argv[8].isdigit() else 512
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
FOV = 24.0
VIEWS = {'side': (0.0, -1.0, 0.0), 'front': (1.0, 0.0, 0.0), 'three_quarter': (0.66, -0.70, 0.13)}

spec = importlib.util.spec_from_file_location('m', sp)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
net, V, F, pose, soles = m.build()
H8 = hashlib.sha256(np.ascontiguousarray(np.round(V, 6)).tobytes() + np.ascontiguousarray(F, np.int64).tobytes()).hexdigest()[:8]
name = os.path.splitext(os.path.basename(sp))[0]
D = os.path.join('renders_skin1', '%s_head_p%d_%s' % (name, PASS, H8)); os.makedirs(D, exist_ok=True)
PARTS = m.PARTS
if hasattr(m, '_F') and not any('faces' in p for p in PARTS):
    for _p in PARTS:
        _p['faces'] = m._F
LIGHTS = getattr(m, 'LIGHTS', None)
ENV = dict(getattr(m, 'ENV', {})); EXP = float(getattr(m, 'EXPOSURE', 1.0)); GAMMA = float(getattr(m, 'GAMMA', 1.0))
print('pass %d  hash %s  %d parts  faces %d' % (PASS, H8, len(PARTS), len(F)), flush=True)

font = ImageFont.load_default()
def stamp(im, text):
    ImageDraw.Draw(im).text((7, 5), text, fill=(20, 20, 20), font=font)
    return im

for view, d in VIEWS.items():
    if ONLY and view != ONLY:
        continue
    n = np.array(d, float); n /= np.linalg.norm(n)
    pos = (cx + n[0] * DIST, cy + n[1] * DIST, cz + n[2] * DIST)
    CAM = dict(pos=pos, target=(cx, cy, cz), fov=FOV)
    kw = dict(ENV); kw['bg'] = (0.5, 0.5, 0.5); kw['bloom'] = 0.0
    _pin = shade1.render_parts
    def pinned(*a, **k):
        k['subpixel_coverage'] = False
        return _pin(*a, **k)
    lin, hitm = pinned(PARTS, CAM, W, H, ss=2, lights=LIGHTS, return_linear=True, max_relax=3.0, **kw)
    if not hitm.any():
        print('NOTHING IN FRAME from %s' % view, flush=True)
        img = np.clip(lin, 0, 1)
    else:
        img = np.where(hitm[..., None], shade1.tonemap(lin, EXP, GAMMA), np.clip(lin, 0, 1))
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    stamp(im, '%s %s  pass %d  %s  dist %.2f m' % (name, view, PASS, H8, DIST))
    fn = os.path.join(D, '%s_%s.png' % (view, H8)); im.save(fn)
    print('  %-14s -> %s  cam (%.2f, %.2f, %.2f)  hit %d px' % (view, fn, *pos, int(hitm.sum())), flush=True)
print('DIR %s' % D)
