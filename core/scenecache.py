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
import ast, glob, hashlib, importlib, importlib.util, json, os, re, subprocess, sys, time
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


def _module_path(mod_name):
    return sys.modules[mod_name].__file__ if mod_name in sys.modules else importlib.util.find_spec(mod_name).origin


def _build_uses(path):
    """WHICH OF THE DRAW'S OWN INPUTS ACTUALLY REACH THE BUILD, read from the module's source with ast, never by import.

    The point set is the cut's artefact; the camera and clay are the draw's. So the cut key may carry a camera axis only
    where the camera can change the mesh. That is not a judgement call, it is a property of the source:
      - a module with NO assemble() builds at import, before any camera exists, so its mesh cannot depend on one;
      - an assemble() whose body never names cam_pos cannot read it;
      - an assemble() that culls against cam_pos (scenes/calla.py does) genuinely changes its point set with the camera,
        and keeps the axis.
    Returns (uses_cam, uses_clay, why). Unreadable source answers conservatively: both axes stay in the cut key.

    MESH_USES_CAM = True in a module forces the camera axis back in, for a build that reaches the camera some way ast
    cannot see (a global, an attribute). The declaration can only ADD caution, never remove it, so a stale declaration
    cannot serve a mesh cut for a camera that is no longer in use."""
    try:
        src = open(path).read()
        tree = ast.parse(src)
    except Exception:
        return True, True, 'source unreadable: conservative, both axes stay in the cut key'
    forced = bool(re.search(r'^MESH_USES_CAM\s*=\s*True', src, re.M))
    fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'assemble']
    if not fns:
        clay = ('clay' in src or 'CLAY' in src)
        return forced, clay, 'no assemble(): the module builds at import, before any camera exists'
    names = {n.id for n in ast.walk(fns[0]) if isinstance(n, ast.Name)}
    names |= {n.attr for n in ast.walk(fns[0]) if isinstance(n, ast.Attribute)}
    uses_cam = forced or 'cam_pos' in names
    uses_clay = 'clay' in names or 'CLAY' in src
    why = 'assemble() names cam_pos' if uses_cam else 'assemble() never names cam_pos'
    return uses_cam, uses_clay, why


def _env_axis():
    return ' '.join('%s=%s' % kv for kv in sorted((k, os.environ[k]) for k in os.environ if k.startswith('STUDIO_'))) or '-'


def _cam_axis(cam_pos):
    """The camera, as text a person can read in a log line: a moved key must be legible, not a numpy repr."""
    return '(%s)' % ', '.join('%.4g' % v for v in np.asarray(cam_pos, float).ravel())


def _axes(mod_name, cam_pos, clay, code=None):
    """THE AXES OF THE TWO KEYS, BY NAME, so a miss can say WHICH key moved and on which axis instead of only that it
    missed. A miss that names nothing is a miss you have to re-derive by hand."""
    path = _module_path(mod_name)
    code = code if code is not None else code_stamp()
    with open(path, 'rb') as f:
        mod = hashlib.sha256(f.read()).hexdigest()[:12]
    uses_cam, uses_clay, why = _build_uses(path)
    cut = {'module bytes': mod,
           'code': '%s/%s' % (code.get('commit'), code.get('core')),
           'repair': str(code.get('repair')),
           'env': _env_axis()}
    if uses_cam:
        cut['cam'] = _cam_axis(cam_pos)
    if uses_clay:
        cut['clay'] = str(bool(clay))
    draw = {'cam': _cam_axis(cam_pos), 'clay': str(bool(clay)), 'env': _env_axis()}
    return cut, draw, path


def _module_bytes(mod_name):
    """The module's byte hash NOW, or '?' when it cannot be read - a refusal message must not fail because the module it
    is refusing is not importable in this process (that is often exactly why someone is reading the cache by hand)."""
    try:
        with open(_module_path(mod_name), 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()[:12]
    except Exception:
        return '?'


def _digest(axes):
    return hashlib.sha256(repr(sorted(axes.items())).encode()).hexdigest()[:16]


def _key(mod_name, cam_pos, clay, code=None):
    """THE CUT KEY: what the POINT SET is made of - the code that computes it, and the camera/clay only where the module
    declares that its geometry depends on them. This is the entry point it always was, so every caller and the pin keep
    working; the draw key is its own (see _draw_key), because the camera is not part of what the mesh is.

    Measured fault: one key for both meant a camera move, or a look knob, rebuilt an unchanged point set - 48 s of build
    for a change that only affects how the points are drawn. A CACHE KEYED MORE BROADLY THAN ITS SUBJECT IS A CACHE THAT
    NEVER HITS, AND ITS COST IS PAID BY WHOEVER EDITS LAST."""
    cut, draw, path = _axes(mod_name, cam_pos, clay, code=code)
    return _digest(cut), path


def _draw_key(mod_name, cam_pos, clay, code=None):
    """THE DRAW KEY: how the point set is drawn - the camera, clay, and the render knobs. A change here must not touch
    the cut, and a change to the cut must not be able to hide behind it."""
    cut, draw, path = _axes(mod_name, cam_pos, clay, code=code)
    return _digest(draw)


def _moved(name, new, old):
    """Which axes of a key moved, by name, with the old value beside the new one."""
    if not old:
        print('scenecache: %s has no earlier entry for this module to compare against (first build under this key)' % name,
              flush=True)
        return []
    moves = ['%s %s -> %s' % (k, old.get(k, 'ABSENT'), new[k]) for k in sorted(new) if old.get(k) != new.get(k)]
    if moves:
        print('scenecache: %s MOVED: %s' % (name, '; '.join(moves)), flush=True)
    if [k for k in old if k not in new]:
        print('scenecache: %s axes dropped: %s' % (name, ', '.join(k for k in old if k not in new)), flush=True)
    return moves


def _header(verb, stem, key, path, secs, parts, meta, draw=None, draw_axes=None):
    """WHAT THE ARTEFACT WAS COMPUTED UNDER. Printed on both paths: a reload that does not name its commit is a measurement
    whose subject is unknown, which is the whole fault this key exists to close. It names BOTH keys: the cut it was built
    under, and the draw it is being drawn under now - so a render whose point set predates its camera says so out loud."""
    code = meta.get('code') or {}
    stamp = ('commit %s core %s%s repair=%s' % (
        code.get('commit', 'UNSTAMPED'), code.get('core', 'UNSTAMPED'),
        ' DIRTY' if code.get('dirty') else '', code.get('repair', 'UNSTAMPED'))) if code else \
        'UNSTAMPED ENTRY (written before the code axis existed: its commit is unknown, treat its body as unverified)'
    built_draw = meta.get('draw_axes')
    if draw is None:
        draw_line = ''
    elif not built_draw:
        draw_line = ' | draw key %s (entry does not record the draw it was built under)' % draw
    elif sorted(built_draw.items()) == sorted((draw_axes or {}).items()):
        draw_line = ' | draw key %s (unchanged since the build)' % draw
    else:
        moved = ['%s %s -> %s' % (k, built_draw.get(k, 'ABSENT'), (draw_axes or {})[k])
                 for k in sorted(draw_axes or {}) if built_draw.get(k) != draw_axes[k]]
        draw_line = ' | draw key %s (DRAW KEY MOVED since the build: %s)' % (draw, '; '.join(moved) or 'axes differ')
    print('scenecache: %s %s (cut key %s from %s) in %.2f s, %d parts, %d points | %s%s' % (
        verb, os.path.basename(stem), key, os.path.basename(path), secs, len(parts),
        sum(len(p['verts']) for p in parts), stamp, draw_line), flush=True)


def save(parts, names, info, key, out_dir=None, cam=None, module=None, draw_key=None, cut_axes=None, draw_axes=None):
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
                   draw_key=draw_key, cut_axes=cut_axes, draw_axes=draw_axes,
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


def _newest_entry(mod_name, out_dir=None):
    """The newest cache entry for a module, WHATEVER it was built under, so a miss can be explained against something.
    Never imported: a module that builds at import time cannot be imported to describe a cache key."""
    out_dir = out_dir or CACHE_DIR
    if not os.path.isdir(out_dir):
        return None
    best, best_t = None, -1
    for f in os.listdir(out_dir):
        if not f.endswith('.json'):
            continue
        try:
            m = json.load(open(os.path.join(out_dir, f)))
        except Exception:
            continue
        if m.get('module') != mod_name:
            continue
        t = os.path.getmtime(os.path.join(out_dir, f))
        if t > best_t:
            best, best_t = m, t
    return best


def find_cached(mod_name, out_dir=None):
    """Newest cache entry for a module, WITHOUT importing it - so a measurement can reload a build it never runs.

    It returns the POINT SET, which is the cut's artefact; the draw it will be drawn under is the caller's camera, and
    the header says whether that matches the draw it was built under."""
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
            ax = m.get('cut_axes') or {}
            stale.append((f, code.get('commit', 'UNSTAMPED'), code.get('core', 'UNSTAMPED'),
                          'cut axes code %s -> %s/%s, module bytes %s -> %s' % (
                              ax.get('code', '?'), now['commit'], now['core'],
                              ax.get('module bytes', '?'), _module_bytes(mod_name))))
            continue
        if os.path.getmtime(os.path.join(out_dir, f)) > best_t:
            best, best_t = os.path.join(out_dir, f[:-5]), os.path.getmtime(os.path.join(out_dir, f))
    for f, c, ch, why in stale:
        print('scenecache: REFUSED %s - built under commit %s core %s, this tree is commit %s core %s (%s)' % (
            f, c, ch, now['commit'], now['core'], why), flush=True)
    return best


def build_or_load(mod_name, cam_pos, clay=False, force=False, quiet=False):
    cut_axes, draw_axes, path = _axes(mod_name, cam_pos, clay)   # before any import: importing can BE the build
    cut, draw = _digest(cut_axes), _digest(draw_axes)
    stem = os.path.join(CACHE_DIR, cut)
    if not force and os.path.exists(stem + '.npz'):
        t = time.time()
        parts, names, info, meta = load(stem)
        if not quiet:
            _header('RELOADED', stem, cut, path, time.time() - t, parts, meta, draw=draw, draw_axes=draw_axes)
        return parts, names, info
    # A MISS NAMES WHICH KEY MOVED. The cut key is the only key that can force a rebuild, so it is the one to explain;
    # the draw key is compared in the header on every reload, so a draw-only change is visible without costing a build.
    _moved('CUT KEY', cut_axes, (_newest_entry(mod_name) or {}).get('cut_axes'))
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
    save(parts, names, info, cut, cam=cam_pos, module=mod_name, draw_key=draw, cut_axes=cut_axes, draw_axes=draw_axes)
    if not quiet:
        _header('BUILT %s' % mod_name, stem, cut, path, time.time() - t, parts, json.load(open(stem + '.json')),
                draw=draw, draw_axes=draw_axes)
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
