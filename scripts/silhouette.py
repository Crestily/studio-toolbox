# Silhouette gate: the shape with no shading on it, measured straight on. Rays are parallel and the
# grid is in millimetres, so a row of the mask is a height and its span is a real width: the number
# can be compared with a measured target without any camera guesswork. A wrong big form cannot hide
# behind a highlight or an ink line here.
# python3 scripts/silhouette.py OUT.png SCENE.py [front,three4,side,back]
# A scene opts in by defining SIL = {'tol_mm': 6, 'front': [[z_mm, width_mm], ...], 'side': [...]}
import sys, os, importlib.util
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path[:0] = ['/downloads/core', '/downloads/subjects', '/downloads/scenes', '/downloads']
os.chdir('/downloads')

out, sp = sys.argv[1], sys.argv[2]
views = (sys.argv[3] if len(sys.argv) > 3 else 'front,side').split(',')
spec = importlib.util.spec_from_file_location('m', sp); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
SIL = getattr(m, 'SIL', {}) or {}
TOL = float(SIL.get('tol_mm', 6.0))
PITCH = 1.0                                  # millimetres per pixel: a row is a height, a column is a width
UMM, VMM = (-170.0, 170.0), (-60.0, 320.0)


def basis(view):
    """Forward, right and up of a view, taken from the render's own camera so the mask faces the same
    way the picture does."""
    cam = m.VIEWS[view]
    p = np.asarray(cam['pos'], float); t = np.asarray(cam['target'], float)
    fw = t - p; fw /= np.linalg.norm(fw)
    rt = np.cross(fw, [0.0, 0.0, 1.0]); rt /= np.linalg.norm(rt)
    up = np.cross(rt, fw)
    return fw, rt, up, t


def ortho_mask(view, scene=None):
    fw, rt, up, centre = basis(view)
    us = np.arange(UMM[0], UMM[1], PITCH); vs = np.arange(VMM[0], VMM[1], PITCH)
    U, V = np.meshgrid(us, vs)
    # the grid is in world millimetres along the view's own right and up axes, so a row of the mask is
    # an absolute height and a column is an absolute offset, not an offset from the camera target
    # a grid in world millimetres along the view's right and up axes: a row is a height above the
    # world origin and a column an offset from it, so no camera target and no unit mix enters
    origin = (U.reshape(-1, 1) / 1000.0) * rt + (V.reshape(-1, 1) / 1000.0) * up - fw * 2.0
    D = np.broadcast_to(fw, origin.shape)
    t = (scene or m.scene).march(origin, D)
    return np.isfinite(t).reshape(V.shape), us, vs


def span(hit, us, vs, z_mm):
    """Width in millimetres the mask covers at one height."""
    r = int(np.argmin(np.abs(vs - z_mm)))
    xs = us[hit[r]]
    return float(xs.max() - xs.min()) if xs.size > 1 else None


try:
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 16)
except Exception:
    F = ImageFont.load_default()

tiles, fails = [], []
for view in views:
    hit, us, vs = ortho_mask(view)
    Image.fromarray(np.where(hit, 0, 255).astype('uint8')[::-1]).save('%s_%s.png' % (out[:-4], view))
    rows = np.nonzero(hit.any(axis=1))[0]
    top, bot = vs[rows.max()], vs[rows.min()]
    wid = [span(hit, us, vs, v) for v in vs[rows]]
    wid = [w for w in wid if w]
    print('%-7s height %.1f mm  widest %.1f mm at z %.1f' % (view, top - bot, max(wid), vs[rows][int(np.argmax(wid))]))
    exp = SIL.get(view)
    if exp:
        for z_mm, w_mm in exp:
            got = span(hit, us, vs, z_mm)
            if got is None:
                print('  z %5.1f  no mask row' % z_mm); continue
            d = got - w_mm
            print('  z %5.1f  ours %6.1f  target %6.1f  %+6.1f%s'
                  % (z_mm, got, w_mm, d, '' if abs(d) <= TOL else '  <-- out'))
            if abs(d) > TOL: fails.append('%s at z %.0f: %+.0f mm' % (view, z_mm, d))
    tiles.append((view, hit))

gap = 12
strip = Image.new('RGB', (int(UMM[1] - UMM[0]) * len(tiles) + gap * (len(tiles) + 1),
                          int(VMM[1] - VMM[0]) + 40), (255, 255, 255))
dr = ImageDraw.Draw(strip); x = gap
for view, hit in tiles:
    strip.paste(Image.fromarray(np.where(hit, 0, 255).astype('uint8')[::-1]), (x, gap))
    dr.text((x, gap + int(VMM[1] - VMM[0]) + 4), view, fill=(0, 0, 0), font=F)
    x += int(UMM[1] - UMM[0]) + gap
strip.save(out)
print('VERDICT:', 'PASS' if not fails else 'FAIL')
for f in fails: print('  -', f)
print(out, strip.size)
