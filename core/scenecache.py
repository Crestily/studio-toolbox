"""Save a built scene's POINT SET and reload it, so measurement is not gated on the build.

The tree's scene build alone exceeds a single shell call, which makes every measurement on it a build plus a render.
The point set is the expensive artefact and it is pure data, so build once, save it, and reload in about a second.

  from scenecache import build_or_load
  parts, names, info = build_or_load('shade1_building', cam['pos'], clay=False)

Cache key: THE SCENE'S FULL RESOLVED CONFIGURATION *AND THE CODE THAT COMPUTES THE MESH* - the module's own bytes, the
camera position, clay, every STUDIO_* variable, and a stamp of core/ (every module that can compute a mesh, plus the
commit it sits on and whether the tree is dirty). A CACHE KEYED ON THE INPUT ALONE IS A CACHE THAT SERVES STALE OUTPUT
AFTER ANY CODE CHANGE AND CANNOT TELL YOU: measured, a scene file unchanged all night kept serving the mesh it computed
under the previous boolean, so six renders agreed with each other because they were one mesh loaded six times, not
because six measurements agreed. The header prints the commit, the core hash and the boolean's default repair flag on
BOTH paths, build and reload, because an artefact that does not name its build is an artefact about something else.
"""
import glob, hashlib, importlib, importlib.util, json, os, re, subprocess, sys, time
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _git_state(root):
    """The commit the code sits on, and whether core/ has uncommitted edits. Never raises: a tree without git still caches,
    it just says so, because a cache that refuses to work outside a checkout is worse than one that admits it cannot stamp."""
    try:
        commit = subprocess.run(['git', '-C', root, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True,
                                timeout=10).stdout.strip() or 'unknown'
        dirty = bool(subprocess.run(['git', '-C', root, 'status', '--porcelain', '--', 'core'], capture_output=True, text=True,
                                    timeout=10).stdout.strip())
        return commit, dirty
    except Exception:
        return 'unknown', True


def _repair_flag(root):
    """The boolean's default repair flag, read from the SOURCE rather than by importing: importing a module to describe a
    cache key is a side effect in a function whose whole job is to run before any import."""
    try:
        src = open(os.path.join(root, 'core', 'bool1.py')).read()
        m = re.search(r'^REPAIR_ON_DEFECT\s*=\s*(True|False)', src, re.M)
        return m.group(1) if m else 'unset'
    except Exception:
        return 'unset'


def code_stamp(root=None, files=None):
    """THE CODE THAT COMPUTES THE MESH, AS A STAMP. Every module under core/ is hashed, not a hand-kept list: a list is a
    thing someone forgets to extend, and the module that gets forgotten is the one that changes the answer. The commit and
    the dirty bit travel beside it because a hash says the code changed and a commit says what it changed FROM."""
    root = root or REPO
    paths = files if files is not None else sorted(glob.glob(os.path.join(root, 'core', '*.py')))
    h = hashlib.sha256()
    for f in paths:
        h.update(os.path.basename(f).encode())
        with open(f, 'rb') as fh:
            h.update(fh.read())
    commit, dirty = _git_state(root)
    return dict(commit=commit, core=h.hexdigest()[:16], dirty=dirty, repair=_repair_flag(root), nfiles=len(paths))

CACHE_DIR = os.environ.get('STUDIO_SCENE_CACHE', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.scenecache'))


def _key(mod_name, cam_pos, clay, code=None):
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
    code = code if code is not None else code_stamp()
    h.update(repr(sorted((k, v) for k, v in code.items() if k != 'nfiles')).encode())
    return h.hexdigest()[:16], path


def _header(verb, stem, key, path, secs, parts, meta):
    """WHAT THE ARTEFACT WAS COMPUTED UNDER. Printed on both paths: a reload that does not name its commit is a measurement
    whose subject is unknown, which is the whole fault this key exists to close."""
    code = meta.get('code') or {}
    stamp = ('commit %s core %s%s repair=%s' % (
        code.get('commit', 'UNSTAMPED'), code.get('core', 'UNSTAMPED'),
        ' DIRTY' if code.get('dirty') else '', code.get('repair', 'UNSTAMPED'))) if code else \
        'UNSTAMPED ENTRY (written before the code axis existed: its commit is unknown, treat its body as unverified)'
    print('scenecache: %s %s (key %s from %s) in %.2f s, %d parts, %d points | %s' % (
        verb, os.path.basename(stem), key, os.path.basename(path), secs, len(parts),
        sum(len(p['verts']) for p in parts), stamp), flush=True)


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
                   cam=(None if cam is None else list(map(float, cam))), module=module,
                   code=code_stamp(), built_at=time.strftime('%Y-%m-%dT%H:%M:%S')), open(stem + '.json', 'w'))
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
    now = code_stamp()
    stale = []
    for f in os.listdir(out_dir):
        if not f.endswith('.json'):
            continue
        try:
            m = json.load(open(os.path.join(out_dir, f)))
        except Exception:
            continue
        if m.get('module') != mod_name:
            continue
        code = m.get('code') or {}
        # A HAND-PICKED RELOAD IS THE ONE PATH THAT CAN DODGE THE KEY, so it is the one path that checks by hand. This is a
        # refusal, not a warning: a stale body that prints a warning still gets measured, and the number looks like a number.
        if (code.get('commit'), code.get('core')) != (now['commit'], now['core']):
            stale.append((f, code.get('commit', 'UNSTAMPED'), code.get('core', 'UNSTAMPED')))
            continue
        if os.path.getmtime(os.path.join(out_dir, f)) > best_t:
            best, best_t = os.path.join(out_dir, f[:-5]), os.path.getmtime(os.path.join(out_dir, f))
    for f, c, ch in stale:
        print('scenecache: REFUSED %s - built under commit %s core %s, this tree is commit %s core %s' % (
            f, c, ch, now['commit'], now['core']), flush=True)
    return best


def build_or_load(mod_name, cam_pos, clay=False, force=False, quiet=False):
    key, path = _key(mod_name, cam_pos, clay)          # before any import: importing can BE the build
    stem = os.path.join(CACHE_DIR, key)
    if not force and os.path.exists(stem + '.npz'):
        t = time.time()
        parts, names, info, meta = load(stem)
        if not quiet:
            _header('RELOADED', stem, key, path, time.time() - t, parts, meta)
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
    save(parts, names, info, key, cam=cam_pos, module=mod_name)
    if not quiet:
        _header('BUILT %s' % mod_name, stem, key, path, time.time() - t, parts, json.load(open(stem + '.json')))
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
    # THE CALLER'S KEY IS A REGION NAME AND AN INDEX - it names WHERE in the build, not what the build is made of, so on its
    # own it survives every code change. Measured: 'shade1_r3' was the same string under six commits. The stem therefore
    # carries the CALLING MODULE's bytes and the code stamp, and the caller keeps passing the cheap name it always did.
    caller = sys._getframe(1).f_code.co_filename
    h = hashlib.sha256()
    try:
        h.update(open(caller, 'rb').read())
    except Exception:
        h.update(caller.encode())
    code = code_stamp()
    h.update(repr(sorted((k, v) for k, v in code.items() if k != 'nfiles')).encode())
    for k in sorted(os.environ):
        if k.startswith('STUDIO_'):
            h.update(('%s=%s' % (k, os.environ[k])).encode())
    h.update(str(key).encode())
    stamp = h.hexdigest()[:12]
    stem = os.path.join(CACHE_DIR, 'region_%s_%s' % (stamp, key))
    header = ('commit %s core %s%s repair=%s' % (code['commit'], code['core'], ' DIRTY' if code['dirty'] else '', code['repair']))
    if os.path.exists(stem + '.npz'):
        z = np.load(stem + '.npz')
        print('scenecache: region HIT %s from %s | %s' % (key, os.path.basename(caller), header), flush=True)
        return z['v'], z['f'], z['n']
    v, f, n = fn()
    np.savez_compressed(stem + '.npz', v=np.asarray(v), f=np.asarray(f), n=np.asarray(n))
    print('scenecache: region BUILT %s from %s | %s' % (key, os.path.basename(caller), header), flush=True)
    return v, f, n
