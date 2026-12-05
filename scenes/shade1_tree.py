"""Thin shade1 adapter for the tree agent's scenes/tree5.py: reuses the scene's own extraction
spec, pre-built twig meshes and leaf instancing, rendered through core/shade1.py (render2.py
contract). Owns no tree geometry - the tree scene is being restructured by its agent; when it
changes, this file re-points at the new module in a few lines. No look tuning here.

Mapping: trunk/twigs -> bark (rough, no metal), leaves -> leaf (mid rough) with the scene's own
INSTANCE_TINT applied as per-instance colours (icolors/iid in render_parts).
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'core'), os.path.join(ROOT, 'subjects')]
import tree5
from core12 import mesh_extract, mesh_normals
from core24 import instances, instance_tint
from scenecache import region_cached

O = {o.name: o for o in tree5.scene.objs}
meshes = {}
for name, ex in tree5.EXTRACT.items():
    regions = ex if isinstance(ex, list) else [ex]
    vs, fs = [], []
    for _ri, rg in enumerate(regions):
        # PER-REGION CHECKPOINT (core/scenecache.py). The extraction below is what makes this scene's build exceed a
        # call. With STUDIO_REGION_CACHE=1 each region is saved under (name, region index) and reloaded on the next run;
        # with it unset this is the original call, unchanged. A cached build must be proved BIT-IDENTICAL to an uncached
        # one before any measurement uses it.
        vv, ff, nn = region_cached('%s_r%d' % (name, _ri),
                                   lambda rg=rg: mesh_extract(O[name].sdf, rg['lo'], rg['hi'], h=rg['h'], slack=1.25))
        fs.append(ff + sum(len(x) for x in vs)); vs.append(vv)
    meshes[name] = (np.concatenate(vs) if vs else np.zeros((0, 3)),
                    np.concatenate(fs) if fs else np.zeros((0, 3), int))
for k, (v, f) in tree5.MESHES.items():
    meshes[k] = (v, f)
IID = {}
for nm, spec in tree5.INSTANCES.items():
    bv, bf = meshes[spec['base']]
    V, F = instances(bv, bf, spec.get('at'), spec.get('aim'), spec.get('scale', 1.0),
                     spec.get('seed', 0.0), spec.get('spin', True), spec.get('jitter', 0.0),
                     spec.get('tilt', 0.0))
    meshes[nm] = (V, F)
    IID[nm] = np.repeat(np.arange(len(spec['at'])), len(bv))
for nm, spec in tree5.INSTANCES.items():
    meshes.pop(spec['base'], None)

_MAT = {'bark': dict(rough=0.90, metal=0.0), 'leaf': dict(rough=0.50, metal=0.0)}
PARTS = []
for name, (v, f) in meshes.items():
    if len(v) == 0:
        continue
    m = _MAT[tree5.MATERIALS_OF.get(name, 'bark')]
    p = dict(verts=np.asarray(v, float), normals=mesh_normals(v, f), faces=np.asarray(f),
             colors=tree5.COLORS.get(name, tree5.DEFAULT_COLOR),
             rough=m['rough'], metal=m['metal'],
             spacing=tree5.SPACING.get(name, 0.005))
    tint = tree5.INSTANCE_TINT.get(name)
    if tint is not None and name in IID:
        p['iid'] = IID[name]
        p['icolors'] = np.asarray(p['colors'], float) * instance_tint(len(IID[name]) and IID[name].max() + 1, **tint)
    PARTS.append(p)

CAM = tree5.VIEWS['three4']
LIGHTS = [dict(dir=tree5.LIGHT, color=(1.0, 0.97, 0.92), intensity=1.1, shadow=True),
          dict(dir=(0.75, 0.35, 0.15), color=(0.55, 0.65, 0.85), intensity=0.30, shadow=False)]
_ck = tree5.CLAY_KW
ENV = dict(sky=_ck['sky'], ground=_ck['ground'], bg=_ck['bg'])
EXPOSURE = 0.9
