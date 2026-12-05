"""One close-up of one place, through the scene's own parts and the scene's own renderer.

    python3 -u scripts/closeup1.py <scene.py> <out.png> <x> <y> <z> <W> <H> <fov> <dist> [<side>]
<side> is which way the camera stands off: -y (default), +y, -x, +x, +z.

No re-implementation: the parts come from the scene, the renderer is shade1.render_parts with the same pin render2 uses
(subpixel_coverage off), and the exposure is the scene's own.
"""
import sys, os, importlib.util, numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'core'),
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scenes')]
from PIL import Image
import shade1

sp, out = sys.argv[1], sys.argv[2]
cx, cy, cz = float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
W, H = int(sys.argv[6]), int(sys.argv[7])
FOV, DIST = float(sys.argv[8]), float(sys.argv[9])
side = sys.argv[10] if len(sys.argv) > 10 else '-y'
spec = importlib.util.spec_from_file_location('m', sp)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
PARTS = m.PARTS
# A close-up needs faces: the scene's parts carry a point cloud at the mesh's own spacing, and at 0.16 m that is tens of
# pixels apart, so the image is a field of dots. The scene has the faces (_F); passing them is what lets the renderer
# densify. Without this the close-up measures the sampling, not the shape.
if hasattr(m, '_F') and not any('faces' in p for p in PARTS):
    for _p in PARTS:
        _p['faces'] = m._F
    print('faces attached from the scene (%d faces)' % len(m._F), flush=True)
LIGHTS = getattr(m, 'LIGHTS', None)
ENV = dict(getattr(m, 'ENV', {}))
EXP = float(getattr(m, 'EXPOSURE', 1.0)); GAMMA = float(getattr(m, 'GAMMA', 1.0))
off = {'-y': (0, -DIST, 0), '+y': (0, DIST, 0), '-x': (-DIST, 0, 0), '+x': (DIST, 0, 0), '+z': (0, 0, DIST)}[side]
CAM = dict(pos=(cx + off[0], cy + off[1], cz + off[2]), target=(cx, cy, cz), fov=FOV)
kw = dict(ENV); kw['bg'] = (0.5, 0.5, 0.5); kw['bloom'] = 0.0
_pin = shade1.render_parts
def pinned(*a, **k):
    k['subpixel_coverage'] = False
    return _pin(*a, **k)
lin, hitm = pinned(PARTS, CAM, W, H, ss=2, lights=LIGHTS, return_linear=True, max_relax=3.0, **kw)
# an empty hit mask is an ANSWER (nothing in frame), not a crash: say it and still write what came back, so the next
# camera can be chosen from evidence instead of from a traceback
if not hitm.any():
    print('NOTHING IN FRAME: no point hit the frame from this camera. Writing the linear pass anyway so the failure is '
          'visible rather than raised.', flush=True)
    img = np.clip(lin, 0, 1)
else:
    img = np.where(hitm[..., None], shade1.tonemap(lin, EXP, GAMMA), np.clip(lin, 0, 1))
Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(out)
print('wrote %s  camera pos %s target (%.3f, %.3f, %.3f) fov %s  %dx%d  hit pixels %d'
      % (out, CAM['pos'], cx, cy, cz, FOV, W, H, int(hitm.sum())), flush=True)
