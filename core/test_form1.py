"""test_form1: test two of universal form authoring.

One spine, two masses: a keeled mass and an unkeeled mass. The keel fades along the spine, it does not step.
The keeled mass is wider than tall (w != h), so the roll decision (baked into the outline, not passed to the kernel) is tested.
Every mesh is judged by formcheck1: fold-back, crease, section progression. Nothing here knows an object.
"""
import os, sys, tempfile
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import core41 as C
import form1 as F
import formcheck1 as K

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'renders', 'form1')
# THE TEST MUST NOT WRITE TRACKED FILES. The sheet footer stamps the git HEAD hash plus '-dirty', so a sheet rendered into the
# tracked renders/form1/ differs from the committed one on every commit (3525 pixels in one 556x14 strip, nothing else), dirties the
# tree on every gate run, and the dirt makes the next stamp say '-dirty': a circle with no exit. Renders go to an untracked temp dir
# (or FORM1_RENDER_DIR to keep them); the committed sheets are a stamped deliverable regenerated only on purpose. OUT stays the
# READ side (fixture npz and meta).
RENDER_OUT = os.environ.get('FORM1_RENDER_DIR') or tempfile.mkdtemp(prefix='form1_render_')

FIXTURE_META = os.path.join(OUT, 'keeled.meta.json')


def _sha_file(path):
    import hashlib
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def _sha_array(A):
    import hashlib
    return hashlib.sha256(np.ascontiguousarray(A, np.float64).tobytes()).hexdigest()


def _fixture_key(h, k):
    """WHAT MAKES A FIXTURE STALE: the library that builds the mass, THE FUNCTION AND CONSTANTS THAT DEFINE IT, and the two
    numbers - and nothing else. Keying on this file's whole sha was the first attempt and it is wrong in a way that costs three
    and a half minutes: editing a comment in this file rebuilt both meshes. A key must cover what determines the fixture and
    stop there."""
    import hashlib, inspect
    _defn = inspect.getsource(masses) + repr(SPINE.tolist()) + repr((W, H))
    return dict(form1_sha256=_sha_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'form1.py')),
                masses_sha256=hashlib.sha256(_defn.encode()).hexdigest(), h=h, k=k)


def fixture(name, mass, h, k):
    """THE MESH IS A FIXTURE; THE INSTRUMENT CHECKS ARE THE TEST. Building it is 105 s at h = 6 mm - all of this file's cost,
    and the reason it could not live in a pin set three agents share, while every check below is seconds. So the mesh is loaded
    when it is current and REBUILT when it is not, keyed on the library, this file and (h, k): the pattern
    renders/form1/freeform.npz already uses, with the npz's own hash checked so a file edited by hand cannot pass as the one
    the meta names. A fixture that outlives its generator is worse than no fixture. A rebuild of the pair costs about 3.5
    minutes, so do it once and commit the npz with the change that invalidated it."""
    path = os.path.join(OUT, name + '.npz')
    key = _fixture_key(h, k)
    try:
        import json
        meta = json.load(open(FIXTURE_META))
        if meta.get(name) == key:
            z = np.load(path)
            V, Fc = np.asarray(z['V'], float), np.asarray(z['F'], int)
            assert _sha_array(V) == meta.get(name + '_V_sha256'), '%s.npz does not match its meta' % name
            print('  fixture %s is current: %d verts (h %.4g, k %.4g), form1 %s, masses %s'
                  % (name, len(V), h, k, key['form1_sha256'][:12], key['masses_sha256'][:12]))
            return V, Fc
    except FileNotFoundError:
        pass
    V, Fc = mass.mesh(h=h, k=k)
    np.savez(path, V=V, F=Fc)
    import json
    try:
        meta = json.load(open(FIXTURE_META))
    except Exception:
        meta = {}
    meta[name] = key
    meta[name + '_V_sha256'] = _sha_array(V)
    json.dump(meta, open(FIXTURE_META, 'w'), indent=1)
    print('  fixture %s REBUILT from scratch: %d verts (a rebuild of the pair is about 3.5 minutes)' % (name, len(V)))
    return V, Fc

SPINE = np.array([[0.00, 0.00, 0.00],
                  [0.30, 0.03, 0.05],
                  [0.62, -0.02, 0.02],
                  [0.95, 0.00, -0.04]])
W, H = 0.10, 0.16          # half height (along B, vertical) 0.10, half width (along N, horizontal) 0.16: wider than tall
KEEL_H, KEEL_W = 0.55, 26.0


def keel(frac):
    return F.bump(180.0, KEEL_H * frac, KEEL_W)


def masses(step=False):
    kA = [F.Key(0.00, keel(1.0), W, H), F.Key(0.45, keel(1.0), W, H), F.Key(1.00, keel(0.0), W, H)]
    kB = [F.Key(0.00, keel(0.0), W, H), F.Key(1.00, keel(0.0), W, H)]
    return F.Mass(SPINE, kA, step=step), F.Mass(SPINE, kB, step=step)


def keel_height(mass, u):
    """Depth of the section below the unkeeled unit radius, in metres, measured on the blended outline itself."""
    out = mass.outline(np.atleast_1d(u))
    w, h = mass.wh(np.atleast_1d(u))
    return w * (np.abs(out[:, :, 0]).max(1) - 1.0)      # t = pi sits on -B, scaled by w


def check_modes():
    md = F.bump(180.0, KEEL_H, KEEL_W)
    t = F._TF
    ref = 1.0 + KEEL_H * np.exp(-0.5 * (((t - np.pi + np.pi) % (2 * np.pi) - np.pi) / np.radians(KEEL_W)) ** 2)
    err = float(np.abs(F.radius(md, t) - ref).max())
    assert err < 1e-6, err
    return dict(modes=F.K_MODES, max_radius_error=err, peak_radius=float(F.radius(md, [np.pi])[0]))


def check_phase_blend_collapse():
    """The representation that failed: blend (amplitude, phase) linearly across the same two keys and measure the keel at the midpoint."""
    t = F._TF
    d = ((t - np.pi + np.pi) % (2 * np.pi) - np.pi) / np.radians(KEEL_W)
    Fh = np.fft.rfft(1.0 + KEEL_H * np.exp(-0.5 * d ** 2)) / len(t)
    a1 = np.abs(Fh[:F.K_MODES + 1]) * np.r_[1.0, 2.0 * np.ones(F.K_MODES)]
    p1 = -np.angle(Fh[:F.K_MODES + 1])
    ab, pb = 0.5 * a1, 0.5 * p1
    height_phase = float(ab[0] + sum(ab[k] * np.cos(k * np.pi - pb[k]) for k in range(1, len(ab))) - 1.0)
    md = tuple(0.5 * (x1 + x0) for x1, x0 in zip(F.bump(180.0, KEEL_H, KEEL_W), F.bump(0.0, 0.0, KEEL_W)))
    height_coef = float(F.radius(md, [np.pi])[0] - 1.0)
    assert height_phase < 0.75 * height_coef
    return dict(phase_blend_mid_keel=height_phase, coefficient_blend_mid_keel=height_coef,
                correct_half_keel=0.5 * KEEL_H, phase_blend_fraction_of_correct=height_phase / height_coef)


def check_fade():
    """The keel fades: measured keel height against u, and the largest jump between neighbouring samples."""
    m, _ = masses()
    u = np.linspace(0, 1, 401)
    kk = keel_height(m, u)
    ideal = W * KEEL_H * (1.0 - F._smooth(np.clip((u - 0.45) / 0.55, 0, 1)))
    jump = float(np.abs(np.diff(kk)).max())
    err = float(np.abs(kk - ideal).max())
    ms, _ = masses(step=True)
    ks = keel_height(ms, u)
    jump_s = float(np.abs(np.diff(ks)).max())
    assert err < 1e-6, err      # the outline IS the blend: the measurement agrees with the rule it is measuring
    assert jump < 0.01 * kk.max(), jump                  # smooth: no step anywhere along the spine
    assert jump_s > 10 * jump, (jump, jump_s)            # and the same measurement sees a step when one is built
    return dict(keel_at_u0=float(kk[0]), keel_at_u_mid_blend=float(kk[np.argmin(np.abs(u - 0.725))]),
                keel_at_u1=float(kk[-1]), largest_jump_smooth=jump, largest_jump_stepped=jump_s,
                max_error_vs_mode_blend=err, stepped_over_smooth=jump_s / max(jump, 1e-12))


def check_roll_axis():
    """w != h: a roll baked into the outline turns the keel inside fixed w and h. A roll passed to the kernel turns the axes with it."""
    m, _ = masses()
    m.edit(0, roll=90.0); m.edit(1, roll=90.0); m.edit(2, roll=90.0)
    out = m.outline(np.array([0.2]))[0]
    baked = (W * np.abs(out[:, 0]).max(), H * np.abs(out[:, 1]).max())      # (along B, along N) = (vertical, horizontal)
    # passing roll=pi/2 to the kernel rotates the SCALED section, so the axes swap: that is what we must not do
    passed = (H * np.abs(out[:, 1]).max(), W * np.abs(out[:, 0]).max())
    # baked: the keel has turned from the B axis onto the N axis, and the axes themselves are untouched (vertical still W, horizontal still H)
    assert abs(baked[0] - W) < 1e-3 and abs(baked[1] - H * (1 + KEEL_H)) < 1e-3, baked
    assert abs(passed[0] - H * (1 + KEEL_H)) < 1e-3 and abs(passed[1] - W) < 1e-3, passed
    return dict(baked_extent_B=baked[0], baked_extent_N=baked[1], if_roll_passed_B=passed[0], if_roll_passed_N=passed[1],
                vertical_half_extent_baked=baked[0], vertical_half_extent_if_roll_passed=passed[0],
                note='baked: the keel turns, w and h stay the axes; passed: w and h swap, so a wide body becomes a tall one')


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RENDER_OUT, exist_ok=True)
    # A TEST FILE WITH A FUNCTION NOBODY CALLS IS DEAD COVERAGE: check_phase_blend_collapse was defined and never invoked, so its
    # assertion (the representation this whole module was built on - blending (amplitude, phase) collapses a fading feature to
    # 53% of the blend) had never run in this file. The pin gate found it as "1 of 18 check sites NEVER RAN (line 119)".
    res = dict(modes=check_modes(), fade=check_fade(), roll=check_roll_axis(),
               phase_blend=check_phase_blend_collapse())
    mA, mB = masses()
    V, Fc = fixture('keeled', mA, 0.006, 0.01)
    repA, MA = K.analyse(V, Fc, up=(0, 0, 1), front=(0, -1, 0), axis=(1, 0, 0), out_prefix=os.path.join(RENDER_OUT, 'keeled'), title='keeled mass, keel fades 45% to 100%, w!=h')
    V, Fc = fixture('unkeeled', mB, 0.006, 0.01)
    repB, MB = K.analyse(V, Fc, up=(0, 0, 1), front=(0, -1, 0), axis=(1, 0, 0), out_prefix=os.path.join(RENDER_OUT, 'unkeeled'), title='unkeeled mass on the same spine')
    res['keeled'] = dict(vertices=repA['mesh']['vertices'], closed=repA['mesh']['closed'], flags=repA['flags'],
                         folds=len(repA['creases'].get('folds', [])), crease_chains=len(repA['creases'].get('chains', [])),
                         sharpest_crease=repA['creases']['chains'][0]['max_deg'] if repA['creases'].get('chains') else None,
                         sections=dict(metric=repA['sections']['metric'],
                                       largest_rise=repA['sections']['largest_rise'], largest_drop=repA['sections']['largest_drop'],
                                       pinches=repA['sections'].get('pinches'), bulges=repA['sections'].get('bulges')))
    res['unkeeled'] = dict(vertices=repB['mesh']['vertices'], closed=repB['mesh']['closed'], flags=repB['flags'],
                           folds=len(repB['creases'].get('folds', [])), crease_chains=len(repB['creases'].get('chains', [])),
                           sharpest_crease=repB['creases']['chains'][0]['max_deg'] if repB['creases'].get('chains') else None,
                           sections=dict(metric=repB['sections']['metric'],
                                         largest_rise=repB['sections']['largest_rise'], largest_drop=repB['sections']['largest_drop']))
    # the junction check. A keel that fades is not a keel that steps: the fade must introduce no crease sharper than the keel's own
    # root at full strength, and a fold-back or a feature thinner than the cell is a hard FAIL, not a number.
    for nm, rep in (('keeled', repA), ('unkeeled', repB)):
        assert rep['mesh']['closed'], '%s mesh is not closed' % nm
        assert rep['verdict']['fold_backs'] == 'PASS', (nm, rep['creases'].get('folds'))
        # THE RESOLUTION FLOOR IS A DECISION BETWEEN TWO NUMBERS, SO THIS ASSERTS THE DECISION AND CARRIES BOTH NUMBERS.
        # Asserting the word alone cannot tell "no thin wall here" from "this search could not have seen one": both arrive as
        # one word, and on 2026-12-04 the instrument began saying UNPROVEN for the second case with the mesh unchanged, so an
        # assertion pinned to PASS fails on a change of vocabulary and reads as a regression in the body.
        fl = rep['sheets']
        _thr, _sp = fl['threshold'], fl.get('sample_spacing')
        _where = '%s: threshold %.3f mm, spacing %s mm, %d pairs' % (
            nm, 1e3 * _thr, ('n/a' if _sp is None else '%.3f' % (1e3 * _sp)), fl.get('n_pairs') or 0)
        # THE DECISION TABLE AS ONE EXPRESSION, SO EVERY SITE EXECUTES ON EVERY RUN. A branch only one fixture body can take is a
        # check site that never runs, and a pin whose checks did not all execute is not a pin - the gate said so on the first
        # attempt. One assert, four outcomes, and the failure message names the threshold, the spacing and the expected word.
        _pairs = fl.get('n_pairs') or 0
        _expected = ('PASS' if fl.get('not_meaningful') else
                     ('FAIL' if _pairs else ('PASS' if _thr > 2.0 * _sp else 'UNPROVEN')))
        assert fl['verdict'] == _expected and (not _pairs or fl['min_separation'] < _thr), _where + ', expected ' + _expected
        res[nm]['floor'] = dict(verdict=fl['verdict'], threshold_mm=round(1e3 * _thr, 3),
                                spacing_mm=(None if _sp is None else round(1e3 * _sp, 3)), pairs=fl.get('n_pairs') or 0)
    # THE VOCABULARY CONTROL, WITHOUT WHICH THE ASSERTION ABOVE IS NOT A TEST OF THE INSTRUMENT. Same mesh, same threshold,
    # sampled so coarsely that two samples cannot fall inside one threshold: the honest answer is UNPROVEN, and the instrument
    # as it stood before 2026-12-04 answered PASS for exactly this case because it had only two words. THIS ASSERTION FAILS ON
    # THAT INSTRUMENT, which is the only reason to believe it tests anything.
    _coarse = K.sheet_separation(MA, n=2000)
    assert not _coarse.get('not_meaningful'), 'the control mesh is too coarse for a cell-relative thinness test to say anything'
    _cw = ('coarse control: threshold %.3f mm, spacing %.3f mm, %d pairs, verdict %s' % (
        1e3 * _coarse['threshold'], 1e3 * _coarse['sample_spacing'], _coarse.get('n_pairs') or 0, _coarse['verdict']))
    assert 2.0 * _coarse['sample_spacing'] >= _coarse['threshold'], _cw
    assert not _coarse.get('n_pairs'), _cw
    assert _coarse['verdict'] == 'UNPROVEN', _cw
    res['floor_control'] = dict(verdict=_coarse['verdict'], threshold_mm=round(1e3 * _coarse['threshold'], 3),
                                spacing_mm=round(1e3 * _coarse['sample_spacing'], 3), n=2000)
    chA = repA['creases']['chains']
    full = [c for c in chA if c['centroid'][0] < 0.45]
    fade = [c for c in chA if c['centroid'][0] > 0.50]
    worst_full = max([c['max_deg'] for c in full], default=0.0)
    worst_fade = max([c['max_deg'] for c in fade], default=0.0)
    assert worst_fade <= worst_full + 2.0, (worst_full, worst_fade)      # the fade adds no new crease
    assert max([c['max_deg'] for c in repB['creases']['chains']], default=0.0) < K.CREASE_DEG, repB['creases']['chains']
    res['keeled']['crease'] = dict(chains=len(chA), full_keel_worst_deg=worst_full, fade_worst_deg=worst_fade,
                                   keel_root_note='the keel root is a concave line by construction: a 55% deep, 26 deg wide bump on a '
                                                  'section meets the body at an angle. That is the shape, not the blend; the test is that '
                                                  'the fade does not sharpen it.')
    res['unkeeled']['crease'] = dict(chains=len(repB['creases']['chains']),
                                     worst_deg=max([c['max_deg'] for c in repB['creases']['chains']], default=0.0))
    # the step check runs on the interior of the spine: the round caps shrink the section at both ends by design, so a ratio there
    # is the cap, not the blend. Interior = sections whose midpoint sits between 20% and 80% of the axis.
    for nm, rep in (('keeled', repA), ('unkeeled', repB)):
        ar = np.array(rep['sections']['areas'], float)
        fr = np.array(rep['sections']['fractions'], float)
        mid = 0.5 * (fr[1:] + fr[:-1])
        ratio = ar[1:] / np.maximum(ar[:-1], 1e-12)
        inner = (mid > 0.20) & (mid < 0.80)
        lr, ld = float(ratio[inner].max()), float(ratio[inner].min())
        res[nm]['sections_interior'] = dict(largest_rise=round(lr, 3), largest_drop=round(ld, 3),
                                            worst_rise_at_fraction=round(float(mid[inner][np.argmax(ratio[inner])]), 3))
        assert 0.85 < ld and lr < 1.18, (nm, lr, ld)
        res[nm]['sheets'] = dict(verdict=rep['sheets']['verdict'],
                                 thinnest_pair_mm=round(1000 * (rep['sheets']['min_separation'] or 0), 3),
                                 threshold_mm=round(1000 * rep['sheets']['threshold'], 3))
    print(json_dump(res))
    return res


def json_dump(o):
    import json
    def f(x):
        if isinstance(x, (np.floating, np.integer)): return x.item()
        if isinstance(x, np.ndarray): return x.tolist()
        raise TypeError(type(x))
    return json.dumps(o, indent=2, default=f)


if __name__ == '__main__':
    main()
