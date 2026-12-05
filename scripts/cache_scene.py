"""Build a scene once and save its point set: python3 scripts/cache_scene.py <scene_module> [view]

Prints the cache key and the file, so a later measurement can name the artefact it used. Exists because a scene build
can exceed a shell call and a measurement should not be gated on it (core/scenecache.py).
"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'core'), os.path.join(ROOT, 'scenes'), os.path.join(ROOT, 'scripts')]
import importlib
from scenecache import build_or_load
mod = sys.argv[1]; view = sys.argv[2] if len(sys.argv) > 2 else None
S = importlib.import_module(mod)
if hasattr(S, 'cams'):
    cams = S.cams(); view = view or sorted(cams)[0]; campos = cams[view]['pos']
elif hasattr(S, 'CAM'):
    view = view or 'CAM'; campos = S.CAM['pos']
else:
    sys.exit('%s exposes neither cams() nor CAM: pass a camera explicitly (edit this script or add cams())' % mod)
parts, names, info = build_or_load(mod, campos, clay='--clay' in sys.argv, force='--force' in sys.argv)
print('CACHED %s view %s parts %d points %d' % (mod, view, len(parts), sum(len(p['verts']) for p in parts)))
