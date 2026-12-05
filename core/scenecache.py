"""Save a built scene's POINT SET and reload it, so measurement is not gated on the build.

The tree's scene build alone exceeds a single shell call, which makes every measurement on it a build plus a render.
The point set is the expensive artefact and it is pure data, so build once, save it, and reload in about a second.

  from scenecache import build_or_load
  parts, names, info = build_or_load('shade1_building', cam['pos'], clay=False)

Cache key: THE SCENE'S FULL RESOLVED CONFIGURATION, NOT ITS NAME - the module's own bytes, the camera position, clay,
and every STUDIO_* variable. A scene that does not pin its configuration cannot be cached safely, and a cache that
ignored those variables would be a machine for measuring artefacts that no longer match their scene. Every reload
prints the key it matched and the file it came from.
"""
import hashlib, importlib, json, os, sys, time
import numpy as np

CACHE_DIR = os.environ.get('STUDIO_SCENE_CACHE', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.scenecache'))


def _key(mod_name, cam_pos, clay):
    # THE MODULE IS NOT IMPORTED TO COMPUTE THE KEY. For a module that builds at import time, importing it IS the build,
    # so a cache that had to import first would save nothing at all. find_spec reads the path without executing it.
    path = sys.modules[mod_name].__file__ if mod_name in sys.modules else importlib.util.find_spec(mod_name).origin
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        h.update(f.read())
    h.update(repr((tuple(np.round(np.asarray(cam_pos, float), 6)), bool(clay))).encode())
    for k in sorted(os.environ):
        if k.startswith('STUDIO_'):
            h.update(('%s=%s' % (k, os.environ[k])).encode())
    return h.hexdigest()[:16], path


def save(parts, names, info, key, out_dir=None, cam=None, module=None):
    out_dir = out_dir or CACHE_DIR
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.join(out_dir, key)
    arrays, index = {}, []
    for i, p in enumerate(parts):
        keys = {}
        for k, v in p.items():
            if isinstance(v, np.ndarray) or isinstance(v, (list, tuple, float, int)):
                a = np.asarray(v)
                if a.dtype == object:
                    continue
                arrays['p%d_%s' % (i, k)] = a
                keys[k] = list(a.shape)
            else:
                keys[k] = repr(v)
        index.append(keys)
    np.savez_compressed(stem + '.npz', **arrays)
    json.dump(dict(key=key, names=list(names), parts=index, info=info,
                   cam=(None if cam is None else list(map(float, cam))), module=module), open(stem + '.json', 'w'))
    return stem


def load(stem):
    z = np.load(stem + '.npz')
    meta = json.load(open(stem + '.json'))
    parts = []
    for i, keys in enumerate(meta['parts']):
        p = {}
        for k, shape in keys.items():
            name = 'p%d_%s' % (i, k)
            p[k] = z[name] if isinstance(shape, list) else eval(shape, {}, {})
        parts.append(p)
    return parts, meta['names'], meta['info'], meta


def find_cached(mod_name, out_dir=None):
    """Newest cache entry for a module, WITHOUT importing it - so a measurement can reload a build it never runs."""
    out_dir = out_dir or CACHE_DIR
    best, best_t = None, -1
    if not os.path.isdir(out_dir):
        return None
    for f in os.listdir(out_dir):
        if not f.endswith('.json'):
            continue
        try:
            m = json.load(open(os.path.join(out_dir, f)))
        except Exception:
            continue
        if m.get('module') == mod_name and os.path.getmtime(os.path.join(out_dir, f)) > best_t:
            best, best_t = os.path.join(out_dir, f[:-5]), os.path.getmtime(os.path.join(out_dir, f))
    return best


def build_or_load(mod_name, cam_pos, clay=False, force=False, quiet=False):
    key, path = _key(mod_name, cam_pos, clay)          # before any import: importing can BE the build
    stem = os.path.join(CACHE_DIR, key)
    if not force and os.path.exists(stem + '.npz'):
        t = time.time()
        parts, names, info, meta = load(stem)
        if not quiet:
            print('scenecache: reloaded %s (key %s from %s) in %.2f s, %d parts, %d points' % (
                os.path.basename(stem), key, os.path.basename(path), time.time() - t, len(parts),
                sum(len(p['verts']) for p in parts)), flush=True)
        return parts, names, info
    importlib.import_module(mod_name)
    S = sys.modules[mod_name]
    t = time.time()
    # Two shapes exist in this tree and both are supported: a module with assemble(cam_pos, clay) that builds on demand,
    # and a module that builds at IMPORT time into a module-level PARTS. The second is the one whose build time is the
    # wall, and it is exactly the case the cache exists for.
    if hasattr(S, 'assemble'):
        parts, names, info = S.assemble(cam_pos, clay=clay)
    elif hasattr(S, 'PARTS'):
        parts, names, info = S.PARTS, list(getattr(S, 'NAMES', [])), dict(getattr(S, 'INFO', {}))
    else:
        raise RuntimeError('%s exposes neither assemble() nor PARTS' % mod_name)
    if not quiet:
        print('scenecache: built %s in %.1f s, %d parts, %d points -> key %s' % (
            mod_name, time.time() - t, len(parts), sum(len(p['verts']) for p in parts), key), flush=True)
    save(parts, names, info, key, cam=cam_pos, module=mod_name)
    return parts, names, info


def region_cached(key, fn):
    """Per-REGION checkpoint for a build that cannot finish inside one call.

    Off unless STUDIO_REGION_CACHE=1, and with it off this is exactly fn(): the scene's own code path, unchanged.
    The caller is responsible for proving the assembled result BIT-IDENTICAL to an uncached build (concatenated arrays
    and a mesh hash) before any measurement uses it - a cache that is not bit-identical is changing the artefact, and
    every number taken from it would be a number about the cache.
    """
    if os.environ.get('STUDIO_REGION_CACHE') != '1':
        return fn()
    os.makedirs(CACHE_DIR, exist_ok=True)
    stem = os.path.join(CACHE_DIR, 'region_%s' % key)
    if os.path.exists(stem + '.npz'):
        z = np.load(stem + '.npz')
        return z['v'], z['f'], z['n']
    v, f, n = fn()
    np.savez_compressed(stem + '.npz', v=np.asarray(v), f=np.asarray(f), n=np.asarray(n))
    return v, f, n
