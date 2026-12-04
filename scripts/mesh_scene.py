# Per-object mesh path with displacement. python3 scripts/mesh_scene.py scenes/naruto_data.py out_prefix
# Each object is extracted at its own cell size (cloth finer), cached, displaced by its recipe, then all are drawn together.
import os, sys, time, json, hashlib, importlib.util
import numpy as np
sys.path[:0] = ['core', 'subjects', 'scenes']
from core12 import *
from core24 import instances
from core import develop
sp, prefix = sys.argv[1], sys.argv[2]
DEF = 0.005          # per-object cell sizes, drape objects and the ground object all come from the scene:
                     #   CELL = {name: metres}, DRAPE_OBJECTS = (names,), GROUND_NAME = name
spec = importlib.util.spec_from_file_location('m', sp); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sc = m.scene
# The cache key covers everything that can change the mesh: the scene file, every target file it reads,
# the extraction table and the cell-size environment. A stale cache can no longer be picked up silently.
_h = hashlib.md5(open(sp, 'rb').read())
for _t in sorted(os.listdir('/downloads/targets')):
    _p = os.path.join('/downloads/targets', _t)
    if _p.endswith('.json') and os.path.isfile(_p):
        _h.update(open(_p, 'rb').read())
for _c in sorted(os.listdir('/downloads/core')):
    if _c.endswith('.py'):
        _h.update(open(os.path.join('/downloads/core', _c), 'rb').read())
_h.update(json.dumps(getattr(m, 'EXTRACT', {}), sort_keys=True, default=str).encode())
_h.update(repr(sorted((k, v) for k, v in os.environ.items() if k in ('HFORM', 'RELAX', 'FINE', 'LIMBS', 'SLACK', 'SUBDIV'))).encode())
CKEY = _h.hexdigest()[:10]
print('cache key', CKEY)
CELL = dict(getattr(m, 'CELL', {}))              # per-object cell size in metres, by name
DRAPE_OBJECTS = tuple(getattr(m, 'DRAPE_OBJECTS', ()))
GROUND_NAME = getattr(m, 'GROUND_NAME', None)
if os.environ.get('ONLY'):                      # render a subset of objects, for checking one part alone
    keep = set(os.environ['ONLY'].split(','))
    sc.objs = [o for o in sc.objs if o.name in keep]
meshes = {}; O = {o.name: o for o in sc.objs}
for o in sc.objs:
    cp = '/tmp/mc_%s_%s%s.npz' % (o.name, CKEY, ('_fine' if os.environ.get('FINE') else '') + ('_limbs' if os.environ.get('LIMBS') else ''))
    if os.path.exists(cp) and not os.environ.get('FRESH'):
        d = np.load(cp); v, f = d['v'], d['f']
        if 'c' in d and os.environ.get('STRAINW'):
            n_ = mesh_normals(v, f); v, _g = strain_wrinkles(v, n_, d['c'], d['d'], c_min=float(os.environ.get('CMIN',0.01)), c_max=float(os.environ.get('CMAX',0.06)), wavelength=float(os.environ.get('WAVE',0.035)), amp=float(os.environ.get('SAMP',0.006))); v = mesh_smooth(v, f, iters=1, lam=0.25); print(o.name, 'strain gate share %.3f' % (_g > 0.1).mean())
    else:
        t = time.time(); ex = getattr(m, 'EXTRACT', {}).get(o.name)
        regions = ex if isinstance(ex, list) else [ex]
        vs, fs = [], []
        for rg in regions:
            hh = rg['h'] if rg else CELL.get(o.name, DEF)
            lo_ = rg['lo'] if rg else sc.bmin; hi_ = rg['hi'] if rg else sc.bmax
            vv, ff, nn = mesh_extract(o.sdf, lo_, hi_, h=hh, slack=float(os.environ.get('SLACK', 1.25)))
            fs.append(ff + (sum(len(x) for x in vs)))
            vs.append(vv)
        v = np.concatenate(vs) if vs else np.zeros((0, 3))
        f = np.concatenate(fs) if fs else np.zeros((0, 3), int)
        np.savez(cp, v=v, f=f)
        print(o.name, len(v), 'extract %.1f s' % (time.time() - t), ('%d regions' % len(regions)) if len(regions) > 1 else '', flush=True)
    if os.environ.get('RELAX'):
        rp = cp.replace('.npz', '_rx.npy')
        if os.path.exists(rp): v = np.load(rp)
        else:
            t = time.time(); v = mesh_relax(v, f, o.sdf, iters=int(os.environ.get('RELAX')), e=0.5 * (getattr(m, 'EXTRACT', {}).get(o.name, {}).get('h') or CELL.get(o.name, DEF))); np.save(rp, v)
            print(o.name, 'relax %.1f s' % (time.time() - t), flush=True)
    if os.environ.get('DRAPE') and o.name in DRAPE_OBJECTS:
        d = np.load('/tmp/dr_%s.npz' % o.name); v, f = d['v'], d['f']
        if 'c' in d.files and os.environ.get('STRAINW'):
            n_ = mesh_normals(v, f); v, _g = strain_wrinkles(v, n_, d['c'], d['d'], c_min=float(os.environ.get('CMIN',0.01)), c_max=float(os.environ.get('CMAX',0.06)), wavelength=float(os.environ.get('WAVE',0.035)), amp=float(os.environ.get('SAMP',0.006))); v = mesh_smooth(v, f, iters=1, lam=0.25); print(o.name, 'strain gate share %.3f' % (_g > 0.1).mean())
    meshes[o.name] = (v, f)
# render-time repetition: a base shape meshed once, repeated as many times as the scene asks
INST_COPIES = {}
for _nm, _sp in getattr(m, 'INSTANCES', {}).items():
    if _sp['base'] not in meshes:
        continue
    _bv, _bf = meshes[_sp['base']]
    _t = time.time()
    _V, _F = instances(_bv, _bf, _sp.get('at'), _sp.get('aim'), _sp.get('scale', 1.0), _sp.get('seed', 0.0),
                       _sp.get('spin', True), _sp.get('jitter', 0.0), _sp.get('tilt', 0.0))
    meshes[_nm] = (_V, _F); O[_nm] = O[_sp['base']]
    INST_COPIES[_nm] = (len(_sp['at']), max(1, len(_V) // max(1, len(_sp['at']))))
    print(_nm, len(_V), 'verts from', len(_sp['at']), 'copies of', _sp['base'], '%.1f s' % (time.time() - _t), flush=True)
for _nm, _sp in getattr(m, 'INSTANCES', {}).items():
    meshes.pop(_sp['base'], None)
# pre-built meshes the scene hands us directly (no field extraction): thin swept members and the like
for _nm, (_v, _f) in getattr(m, 'MESHES', {}).items():
    if os.environ.get('ONLY') and _nm not in set(os.environ['ONLY'].split(',')): continue
    meshes[_nm] = (np.asarray(_v, float), np.asarray(_f, int)); O[_nm] = Obj(_nm, None, None)
    print(_nm, len(meshes[_nm][0]), 'verts direct mesh', flush=True)
RECIPE = getattr(m, 'DISPLACE', {})
from core17 import pose_points, pose_normals
POSE_SPEC = None if os.environ.get('NOPOSE') else (m.DS.spec.get('mesh_pose') if hasattr(m, 'DS') else None)
MESHSRC = {}
RV = []; RN = []; V = []; Nn = []; SPC = []; COL = []; GRP = []; t = time.time()
_C = getattr(m, 'COLORS', {}); _DC = getattr(m, 'DEFAULT_COLOR', (0.7, 0.7, 0.7))
from core13 import build_strands
for host, sp_ in getattr(m, 'STRANDS', {}).items():
    if sp_['surface'] not in meshes: continue
    sv, sf = meshes[sp_['surface']]
    fs = [O[k].sdf for k in sp_['keep_out']]
    ko = (lambda P, fs=fs: np.min(np.stack([f(P) for f in fs], 0), 0)) if fs else None
    sv2, sn2 = build_strands(sv, sf, sp_['style'], keep_out=ko, seed=3)
    COL.append(np.tile(_C.get(host, _DC), (len(sv2), 1))); GRP.append(np.full(len(sv2), len(GRP) + 100))
    RV.append(sv2); RN.append(sn2)
    if POSE_SPEC: sn2 = pose_normals(sv2, sn2, POSE_SPEC, name=host); sv2 = pose_points(sv2, POSE_SPEC, host)
    V.append(sv2); Nn.append(sn2); SPC.append(np.full(len(sv2), float(sp_.get('spacing', 0.0016)))); print('strands', len(sv2), 'points', flush=True)
for name, (v, f) in meshes.items():
    for _ in range(getattr(m, 'SUBDIV', {}).get(name, 0)):
        v, f = mesh_subdivide(v, f); v = mesh_smooth(v, f, iters=1, lam=0.3)
    n = field_normals(v, O[name].sdf) if getattr(m, 'FIELD_NORMALS', False) else mesh_normals(v, f)
    for r in ([] if os.environ.get('DRAPE') and name in DRAPE_OBJECTS else RECIPE.get(name, [])):
        k = r.get('kind', 'wrinkle')
        if k == 'bumps': v = mesh_bumps(v, n, r['fn'](v))
        elif k == 'folds': v = mesh_folds(v, n, r['region'], r['n'], r['length'], r['width'], r['amp'], r['bias'], r['spread'], seed=r.get('seed', 0))
        else: v = mesh_wrinkle(v, f, n, r['dir'], r['freq'], r['amp'], mask=r['mask'], seed=r.get('seed', 0))
        v = mesh_smooth(v, f, iters=1, lam=0.25); n = mesh_normals(v, f)
    _sc = getattr(m, 'SCULPT', {}).get(name)          # sculpt: carve/add on the finished mesh, numbers only
    if _sc and not os.environ.get('NOSCULPT'):
        from core18 import apply_sculpt
        v, n = apply_sculpt(v, f, n, _sc)
        # A stroke moves the surface, so the normal field has to be rebuilt where the surface now is.
        # Left as mesh normals the ink pass sees a noisy field and speckles the whole part.
        if getattr(m, 'FIELD_NORMALS', False):
            n = field_normals(v, O[name].sdf)
        else:
            n = mesh_normals(v, f)
    _gap = getattr(m, 'LAYER_GAP', {}).get(name, 0.0)      # separate layers: lift each part off what is under it along its own normals
    if _gap and not os.environ.get('NOGAP'): v = v + n * _gap; n = mesh_normals(v, f)
    # blue-noise area sampling (core/sample1.py) is the DEFAULT for every mesh group: random /
    # grid vertex placement clumps, and clumping is what a splat renderer turns into speckle.
    # Opt out per group (BLUE_OFF=name1,name2) or globally (NOBLUE=1) to prove something with
    # raw sampling. Density: scene BLUE_DENSITY={name: d} or BLUE_DENS env; default matches the
    # mesh's own vertex density so point count and cost stay the same.
    MESHSRC[name] = (v, f, n)      # the finished surface, for the PIXEL_RULE resample at render time
    _BLUE_OFF = set(os.environ.get('BLUE_OFF', '').split(',')) - {''}
    _copy_of = None
    _sp_blue = None
    # blue noise costs ~1 GB per million sampled points (oversample kd-tree); groups above
    # BLUE_MAX points keep raw sampling unless they set BLUE_DENSITY explicitly. Loud, not silent.
    _BLUE_MAX = int(os.environ.get('BLUE_MAX', 1_000_000))
    if name not in _BLUE_OFF and not os.environ.get('NOBLUE') and len(f):
        from sample1 import sample_mesh_blue
        _bd_map = getattr(m, 'BLUE_DENSITY', {})
        _explicit = name in _bd_map or os.environ.get('BLUE_DENS')
        if len(v) > _BLUE_MAX and not _explicit:
            print(name, 'SKIP blue: %d pts > BLUE_MAX %d (raw kept; set BLUE_DENSITY to force)' % (len(v), _BLUE_MAX), flush=True)
        else:
            _bd = float(_bd_map.get(name, os.environ.get('BLUE_DENS', 16000))) if _explicit else None
            if _bd is None:
                _fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
                _bd = len(v) / max(0.5 * np.linalg.norm(_fn, axis=1).sum(), 1e-9)
            _t0 = time.time()
            _out = sample_mesh_blue(v, f, _bd)
            if name in INST_COPIES:
                _nc0, _ = INST_COPIES[name]
                _copy_of = _out['tri'] // max(1, len(f) // _nc0)
            _nb = len(v)
            v, n = _out['P'], _out['N']
            _sp_blue = float((_bd * float(_out['achieved'])) ** -0.5)
            print(name, 'blue %d->%d pts, achieved %.2f, %.1f s' % (_nb, len(v), float(_out['achieved']), time.time() - _t0), flush=True)
    RV.append(v); RN.append(n)
    if POSE_SPEC:
        if _sp_blue is not None: n = pose_normals(v, n, POSE_SPEC, name=name); v = pose_points(v, POSE_SPEC, name)
        else: v = pose_points(v, POSE_SPEC, name); n = mesh_normals(v, f)
    if len(v) == 0:
        print(name, 'EMPTY MESH'); continue
    if name in DRAPE_OBJECTS:
        v0, f0 = meshes[name]; n0 = mesh_normals(v0, f0)
        print(name, 'flat share before %.3f after %.3f' % (check_flat(v0, n0, cell=0.03, max_spread=0.004, min_verts=40)['flat_area_frac'], check_flat(v, n, cell=0.03, max_spread=0.004, min_verts=40)['flat_area_frac']))
    _col = np.tile(_C.get(name, _DC), (len(v), 1))
    _tt = getattr(m, 'INSTANCE_TINT', {}).get(name)
    if _tt and name in INST_COPIES:
        from core24 import instance_tint
        _nc, _per = INST_COPIES[name]
        _col = (_col * instance_tint(_nc, **_tt)[_copy_of]) if _copy_of is not None else (_col * np.repeat(instance_tint(_nc, **_tt), _per, axis=0)[:len(v)])
        print(name, 'per-copy tint %.2f..%.2f' % (_col[:, 1].min(), _col[:, 1].max()))
    COL.append(_col); GRP.append(np.full(len(v), len(GRP)))
    _ts = getattr(m, 'TOON_SMOOTH', {}).get(name, 0)
    if os.environ.get('TOON') and _ts: n = mesh_normals(mesh_smooth(v, f, iters=_ts, lam=0.5), f)
    V.append(v); Nn.append(n); SPC.append(np.full(len(v), _sp_blue if _sp_blue is not None else getattr(m, 'SPACING', {}).get(name, 0.0045)))
COL = np.concatenate(COL); GRP = np.concatenate(GRP); V = np.concatenate(V); Nn = np.concatenate(Nn)
_names = list(meshes.keys())
from core16 import apply_paint
_gi = {nm: len(getattr(m, 'STRANDS', {})) + i for i, nm in enumerate(_names)}
_gi.update({h: 100 + i for i, h in enumerate(getattr(m, 'STRANDS', {}))})
COL0 = COL.copy()   # before the paint rules, so a clay render can show the paint at partial strength
COL = apply_paint(np.concatenate(RV), np.concatenate(RN), COL, lambda o: GRP == _gi[o], getattr(m, 'COLOR_RULES', []))
if POSE_SPEC and GROUND_NAME in meshes and not os.environ.get('NOGROUND'):
    _gm = GRP == _gi[GROUND_NAME]; _dz = np.concatenate(RV)[_gm, 2].min() - V[_gm, 2].min(); V[:, 2] += _dz; print('ground shift %.3f' % _dz)
SPC = np.concatenate(SPC); print('displace %.1f s' % (time.time() - t))
_ORIG = (V, Nn, COL, COL0, GRP, SPC)


def _pixel_rule_arrays(view_cam, W, H, ss):
    """PIXEL_RULE=1: replace each mesh group's blue-noise points by shade1.resample_faces_for_screen (the SAME sampler render_parts uses:
    0.9 px of projected area per point, splat radius 1 px at any zoom). Colour, paint rules and spacing are recomputed on the new points;
    strands and other non-mesh groups are kept. Look unchanged, sampling changed. Refuses posed / instanced scenes (their points carry
    per-point pose and copy state that a resample would drop)."""
    import shade1
    if POSE_SPEC or INST_COPIES:
        print('[render path] PIXEL_RULE refused: scene is posed or instanced; point sampling kept (metre spacing, NO pixel rule)'); return _ORIG
    V0, N0, C0, CC0, G0, S0 = _ORIG
    keepm = np.ones(len(V0), bool); nV, nN, nC, nG, nS = [], [], [], [], []
    budget = int(float(os.environ.get('PIXEL_BUDGET', 1_500_000))); tot = 0
    for nm, (mv, mf, mn) in MESHSRC.items():
        if len(mf) == 0 or nm not in _gi: continue
        keepm &= G0 != _gi[nm]
        col = np.tile(_C.get(nm, _DC), (len(mv), 1)).astype(float)
        sp = np.zeros(len(mv))
        pv, pn, pc, psp = shade1.resample_faces_for_screen(np.asarray(mv, float), [np.asarray(mn, float), col, sp], mf, view_cam, W, H, ss,
                                                            0.9, budget=max(50_000, budget // max(1, len(MESHSRC))), max_relax=2.0, part=nm)
        pn = pn / np.maximum(np.linalg.norm(pn, axis=1, keepdims=True), 1e-9)
        nV.append(pv); nN.append(pn); nC.append(pc); nG.append(np.full(len(pv), _gi[nm])); nS.append(psp); tot += len(pv)
    Vn = np.concatenate([V0[keepm]] + nV); Nn_ = np.concatenate([N0[keepm]] + nN); Gn = np.concatenate([G0[keepm]] + nG)
    Sn = np.concatenate([S0[keepm]] + nS); Cn0 = np.concatenate([CC0[keepm]] + nC)
    Cn = apply_paint(Vn, Nn_, Cn0.copy(), lambda o: Gn == _gi[o], getattr(m, 'COLOR_RULES', []))
    print('[render path] PIXEL_RULE: mesh groups resampled at the pixel rule (%d points), %d non-mesh points kept' % (tot, int(keepm.sum())))
    return Vn, Nn_, Cn, Cn0, Gn, Sn
for view in sys.argv[3].split(','):
    t = time.time(); l = m.scene_form.lights if view.endswith('form') else m.scene.lights
    SS = int(os.environ.get('SS', 2)); SP = float(os.environ.get('SP', 0.0045))
    V, Nn, COL, COL0, GRP, SPC = _ORIG
    if os.environ.get('PIXEL_RULE') and os.environ.get('CLAY'):
        V, Nn, COL, COL0, GRP, SPC = _pixel_rule_arrays(m.VIEWS[view], int(os.environ.get('W', 280 * int(os.environ.get('UP', 2)))), int(os.environ.get('H', 520 * int(os.environ.get('UP', 2)))), SS)
    if os.environ.get('CLAY'):
        # soft shaded clay: smooth gradient, no bands, ink off unless asked for
        from core16 import soft_render
        from PIL import Image
        kw = dict(getattr(m, 'CLAY_KW', {}))
        MATS = getattr(m, 'MATERIALS', {}) or {}
        MOF = getattr(m, 'MATERIALS_OF', {}) or {}
        for k in ('wrap', 'ambient', 'key', 'fill', 'ao', 'ao_scale', 'ao_radius', 'rim', 'rim_power',
                  'smooth', 'ink', 'ink_width'):
            if os.environ.get(k.upper()):
                kw[k] = float(os.environ[k.upper()])
        LD = tuple(float(v) for v in (os.environ.get('LIGHT') or ','.join(str(x) for x in getattr(m, 'LIGHT', (0.55,-0.45,0.80)))).split(','))
        pm = float(kw.pop('paint_mix', 1.0))
        CL = COL if pm >= 1.0 else (COL0 * (1.0 - pm) + COL * pm)
        al = np.ones(len(V)); spv = np.zeros(len(V)); rgv = np.full(len(V), 0.5)
        rlv = np.zeros(len(V)); frv = np.full(len(V), 5.0)
        for nm, gid in _gi.items():
            mt = MATS.get(MOF.get(nm), {})
            msk = GRP == gid
            if not msk.any(): continue
            al[msk] = float(mt.get('alpha', 1.0)); spv[msk] = float(mt.get('spec', 0.0)); rgv[msk] = float(mt.get('rough', 0.5))
            rlv[msk] = float(mt.get('refl', 0.0)); frv[msk] = float(mt.get('fres', 5.0))
        opq = al >= 0.999
        if not opq.any():
            opq = np.ones(len(V), bool)
        layers = []
        if (~opq).any():
            _pos = np.array(m.VIEWS[view]['pos'], float)
            for nm, gid in _gi.items():
                msk = (~opq) & (GRP == gid)
                if not msk.any(): continue
                layers.append(dict(verts=V[msk], normals=Nn[msk], colors=CL[msk],
                                   alpha=float(al[msk][0]), spec=spv[msk], rough=rgv[msk], refl=rlv[msk], fres=frv[msk],
                                   spacing=(SPC * float(os.environ.get('SPS', 1.0)))[msk],
                                   depth=float(np.mean(np.linalg.norm(V[msk] - _pos, axis=1)))))
            layers.sort(key=lambda L: -L['depth'])
        img = soft_render(V[opq], Nn[opq], CL[opq], GRP[opq], m.VIEWS[view], int(os.environ.get('W', 280 * int(os.environ.get('UP', 2)))), int(os.environ.get('H', 520 * int(os.environ.get('UP', 2)))), LD,
                          spacing=(SPC * float(os.environ.get('SPS', 1.0)))[opq], ss=int(os.environ.get('SS', 3)),
                          spec=spv[opq] if spv.any() else None, rough=rgv[opq], refl=rlv[opq] if rlv.any() else None,
                          fres=frv[opq], layers=layers, **kw)
        Image.fromarray((img * 255).astype('uint8')).save('%s_%s.png' % (prefix, view)); print(view, 'clay', flush=True); continue
    if os.environ.get('TOON'):
        from core16 import toon_render
        from PIL import Image
        kw = {k: eval(os.environ[k.upper()]) for k in ('band_edges', 'outline', 'depth_jump', 'normal_jump', 'smooth') if os.environ.get(k.upper())}
        kw.update(getattr(m, 'TOON_KW', {}))   # any toon parameter, by numbers, from the scene
        LD = tuple(float(v) for v in os.environ.get('LIGHT', '0.5,-0.45,0.8').split(','))
        img = toon_render(V, Nn, COL, GRP, m.VIEWS[view], int(os.environ.get('W', 280 * int(os.environ.get('UP', 2)))), int(os.environ.get('H', 520 * int(os.environ.get('UP', 2)))), LD, spacing=SPC * float(os.environ.get('SPS', 1.0)), ss=int(os.environ.get('SS', 3)), **kw)
        Image.fromarray((img * 255).astype('uint8')).save('%s_%s.png' % (prefix, view)); print(view, 'toon', flush=True); continue
    develop(mesh_render(V, Nn, m.VIEWS[view], 280, 520, l, spacing=SPC, ss=SS), '%s_%s.png' % (prefix, view))
    print(view, 'draw %.1f s' % (time.time() - t), flush=True)
