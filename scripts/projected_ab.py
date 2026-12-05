"""A/B of projected-area vs surface-area sampling on a scene with PARTS: points, nn_mean, region_std/nn_mean per part.
usage: python3 scripts/projected_ab.py scenes/shade1_tree.py W H [budget]"""
import sys, os, copy, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core', ROOT + '/scenes', ROOT]
import importlib.util, shade1
# PATH PIN: every number this file prints is derived from a render, so the render path is NAMED here, not inherited.
_pin_render_parts = shade1.render_parts
def _pinned_render_parts(*a, **k):
    k['subpixel_coverage'] = False
    return _pin_render_parts(*a, **k)
shade1.render_parts = _pinned_render_parts

spec = importlib.util.spec_from_file_location('m', sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
W, H = int(sys.argv[2]), int(sys.argv[3]); B = int(float(sys.argv[4])) if len(sys.argv) > 4 else 1_500_000
for mode in (True, False):
    shade1.PROJECTED_SAMPLING = mode
    lights = copy.deepcopy(getattr(m, 'LIGHTS', None))
    e = dict(getattr(m, 'ENV', {})); e['bloom'] = 0.0
    print('== PROJECTED_SAMPLING', mode)
    shade1.render_parts(m.PARTS, m.CAM, W, H, ss=1, lights=lights, return_linear=True, point_budget=B, report=True, max_relax=1e9, **e)
