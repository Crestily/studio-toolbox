#!/usr/bin/env python3
"""Two bodies, one code path: the golden eagle's tail and a stone arch, built from kernel1 only.

  python3 scenes/kernel_proof.py            # both bodies: tables, sheets, meshes, viewer page

WHY THESE TWO. They share nothing but the code: one is a fan of twelve thin vanes on a surface that widens from 90 mm
to 284 mm, the other is a course of thirteen stone blocks on a 1.2 m radius with a section that changes with height.
Different scales, different materials, different sections, different distributions. If the same five kernel calls build
both, the calls are general; if either needed a function of its own, it would be in core/kernel1.py with an object's
name on it, which is the thing this engine exists not to have.

WHAT IS BUILT AND WHAT IS NOT. Frames, one distribution, one surface from a curve, one ribbon. No constraint solver, no
trimming, no blending: those are later modules and this file does not pretend to them.

THE ORDER IS THE ONE THAT WAS SET: the frame gate (scripts/kernel_frames.py) runs first and its numbers are on the
sheet; these consumers run after it. Nothing here is evidence for the frame engine that the frame gate has not already
produced - it is evidence that the frame engine is USEFUL, which is a different claim.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE, os.path.join(ROOT, 'core')]

import kernel1 as K                                             # noqa: E402
import sheet1                                                   # noqa: E402

OUT = os.path.join(ROOT, 'renders', 'kernel')
NPZ = '/tmp/kernel_proof'


# ---------------------------------------------------------------- the two parameter tables
TAIL = dict(
    name='eagle-tail',
    # A male golden eagle's tail is 326 mm from the vent to the tip and has TWELVE rectrices. The fan's tip width and
    # the tail's length are the repo's own figures for the eagle scene, so this body can be compared with it.
    length=0.326, fan_root=0.090, fan_tip=0.284, n_rectrix=12,
    vane_root=0.020, vane_tip=0.030, vane_thick=0.0012, vane_gap=0.0017,
    stagger=0.22,                      # the middle pair is longest, each neighbour 22 % shorter at the outer edge
    carrier=[[0.0, 0.0, 0.0], [-0.10, 0.005, -0.015], [-0.20, 0.0, -0.045], [-0.326, 0.0, -0.090]],
    n_frame=240, nu=26, nv=6,
)

ARCH = dict(
    name='arch',
    # A segmental arch: 2.40 m span, 1.20 m rise, a 0.45 m deep ring whose thickness grows from 0.22 m at the crown to
    # 0.30 m at the springing, thirteen voussoirs with a 3 mm joint.
    radius=1.20, depth=0.45, t_spring=0.30, t_crown=0.22, n_voussoir=13, joint=0.003,
    n_frame=240, nu=5, nv=16,
)


# ---------------------------------------------------------------- the tail
def build_tail(spec, verbose=True):
    """Local Frames + Distribution, and one surface from a curve. Nothing here knows it is a tail: a curve, a band that
    widens along it, a density field across it, and a ribbon at each placement."""
    K.ledger(reset=True)
    rows = []
    # 1. the path
    carrier = K.Curve(np.asarray(spec['carrier'], float), dense=900, name='tail-carrier')
    rows += [('carrier.length', carrier.length, 'm', 'measured'),
             ('carrier.controls', len(spec['carrier']), 'points', 'declared')]
    # 2. the surface the vanes are distributed on: a band along the path, widening root to tip (operation 7)
    width = lambda u: spec['fan_root'] + (spec['fan_tip'] - spec['fan_root']) * u
    # UP IS LATERAL (0,1,0) and it is declared, not incidental: it is what makes the frame's N the fan's width axis, so a
    # field written in y is a field across the fan. With the default up the fan would widen in some other direction and
    # a field in y would be constant across it - which is exactly the fault the first run of this file had.
    fan = K.curve_to_surface(carrier, K.section_band(width), n=spec['n_frame'], name='tail-fan',
                             closed_section=False, up=(0.0, 1.0, 0.0))
    rows += [('fan.area', fan.area(160, 40), 'm2', 'measured'),
             ('fan.frame_interp_err', fan.frame_error(), 'deg', 'measured')]
    # 3. the frames the distribution and the vanes both stand on
    fr = carrier.frames(spec['n_frame'], kind='rmf', up=(0.0, 1.0, 0.0))
    m = K.frame_metrics(fr['P'], fr['T'], fr['N'], fr['B'], K.reference_tangents(carrier, spec['n_frame']))
    rows += [('frames.kind', 'rmf (double reflection)', '', 'declared'),
             ('frames.samples', spec['n_frame'], '', 'declared'),
             ('frames.max_rotation', m['max_frame_rotation'], 'deg', 'measured'),
             ('frames.accumulated_roll', m['accumulated_roll'], 'deg', 'measured'),
             ('frames.orthogonality', m['orthogonality_error'], '', 'measured'),
             ('frames.tangent_err_int', m['tangent_alignment_interior'], 'deg', 'measured'),
             ('frames.tangent_err_ends', m['tangent_alignment_ends'], 'deg', 'measured')]
    # 4. the fields: a density that keeps the GAPS equal while the vanes narrow outward, and a length that shortens
    fs = K.FieldSet({
        'density': {'type': 'expr', 'expr': '1/(%r*(1-0.25*(y*y)/%r)+%r)' % (spec['vane_tip'], (spec['fan_tip'] / 2) ** 2, spec['vane_gap'])},
        'scale': {'type': 'expr', 'expr': '1-%r*(y*y)/%r' % (spec['stagger'], (spec['fan_tip'] / 2) ** 2)},
        'radius': {'type': 'const', 'value': spec['vane_thick']},
    })
    axis = fan.v_axis(u=1.0, n=4096)
    d = K.distribute(axis, density=lambda P: fs('density', P), count=spec['n_rectrix'])
    rows += fs.resolved('density', axis.P) + fs.resolved('scale', axis.P) + fs.resolved('radius', axis.P)
    rows += [('distribute.count', len(d['ts']), 'vanes', 'measured'),
             ('distribute.pitch', (float(d['spacing_m'].min()), float(d['spacing_m'].max())), 'm', 'measured')]
    # 5. one ribbon per placement, in the surface's own frame
    parts, folds, lengths, widths = [], 0, [], []
    for i, (v, pitch) in enumerate(zip(d['ts'], np.r_[d['spacing_m'], d['spacing_m'][-1]])):
        # BOTH FIELDS ARE SAMPLED ON THE FAN'S TIP LINE, where a vane's lateral position is unambiguous: at the root the
        # fan is 90 mm wide and a field normalised by the 284 mm tip would move by 2 % across it.
        tip = fan.at(np.array([1.0]), np.array([v]))[0]
        L = spec['length'] * float(fs('scale', tip[None, :])[0])
        lengths.append(L)
        u_end = min(L / carrier.length, 1.0)
        us = np.linspace(0.0, u_end, spec['nu'])
        O, T, N, B = fan.frames(us, np.full(len(us), v))
        stack = i * spec['vane_thick'] * 1.15                     # vanes shingle: each sits on the one beneath
        w = spec['vane_root'] + (spec['vane_tip'] - spec['vane_root']) * (us / max(u_end, 1e-9))
        widths.append(float(w[-1]))
        V, F = K.ribbon(O + stack * B, N, B, w, spec['vane_thick'])
        # a fold-back here is the surface turning back on itself along the path: the path direction must agree with T
        if float(np.min(np.einsum('ij,ij->i', np.gradient(O, axis=0), T))) <= 0:
            folds += 1
        parts.append((V, F))
    rows += [('vane.length', (float(min(lengths)), float(max(lengths))), 'm', 'measured'),
             ('vane.tip_width', (float(min(widths)), float(max(widths))), 'm', 'measured'),
             ('vane.overlap_at_tip', float(np.mean(widths)) - float(d['spacing_m'][-1]), 'm', 'measured'),
             ('build.parts', len(parts), '', 'measured'),
             ('build.foldbacks', folds, '', 'measured')]
    if verbose:
        print()
        print('=' * 118)
        print('BODY 1  %s   -  Local Frames + Distribution (+ one surface from a curve)' % spec['name'])
        print('=' * 118)
        K.param_table(rows, title='resolved parameters, tail')
    led = K.ledger(reset=True)
    return dict(spec=spec, parts=parts, rows=rows, ledger=led, folds=folds)


# ---------------------------------------------------------------- the arch
def build_arch(spec, verbose=True):
    """Ribbon + Frames, the same distribution, the same curve-to-surface. A section that changes with height, a course of
    blocks with real joints, and not one line that knows it is an arch."""
    K.ledger(reset=True)
    rows = []
    R = spec['radius']
    # 1. the path: the intrados, springing to springing
    curve = K.Curve(lambda t: np.array([R * np.sin(np.pi * (t - 0.5)), 0.0, R * np.cos(np.pi * (t - 0.5))]),
                    dense=3000, name='arch-intrados')
    rows += [('intrados.radius', R, 'm', 'declared'),
             ('intrados.length', curve.length, 'm', 'measured'),
             ('intrados.span', 2 * R, 'm', 'declared'),
             ('intrados.rise', R, 'm', 'declared')]
    # 2. the fields: the ring's thickness is a scale field in z, and the course's pitch follows it
    fs = K.FieldSet({
        'scale': {'type': 'expr', 'expr': '%r-(%r-%r)*(z/%r)' % (spec['t_spring'], spec['t_spring'], spec['t_crown'], R)},
        'density': {'type': 'expr', 'expr': '1/(%r-(%r-%r)*(z/%r))' % (spec['t_spring'], spec['t_spring'], spec['t_crown'], R)},
    })
    thick_at = lambda u: float(fs('scale', curve.at(np.array([u])))[0])
    # 3. the surface: operation 7 again, a section that changes along the path
    ring = K.curve_to_surface(curve, K.section_rect(spec['depth'], thick_at), n=spec['n_frame'], name='arch-ring')
    rows += [('ring.depth', spec['depth'], 'm', 'declared'),
             ('ring.thickness', (spec['t_crown'], spec['t_spring']), 'm', 'declared'),
             ('ring.area', ring.area(200, 24), 'm2', 'measured'),
             ('ring.frame_interp_err', ring.frame_error(), 'deg', 'measured')]
    fr = curve.frames(spec['n_frame'], kind='rmf', up=(0, 1, 0))
    m = K.frame_metrics(fr['P'], fr['T'], fr['N'], fr['B'], K.reference_tangents(curve, spec['n_frame']))
    rows += [('frames.kind', 'rmf (double reflection)', '', 'declared'),
             ('frames.samples', spec['n_frame'], '', 'declared'),
             ('frames.max_rotation', m['max_frame_rotation'], 'deg', 'measured'),
             ('frames.accumulated_roll', m['accumulated_roll'], 'deg', 'measured'),
             ('frames.orthogonality', m['orthogonality_error'], '', 'measured'),
             ('frames.tangent_err_int', m['tangent_alignment_interior'], 'deg', 'measured'),
             ('frames.tangent_err_ends', m['tangent_alignment_ends'], 'deg', 'measured')]
    # 4. the distribution: thirteen blocks, pitch from the ring's own thickness
    # THIRTEEN VOUSSOIRS HAVE FOURTEEN JOINTS: the count places boundaries, and a course of n blocks is bounded by n+1 of
    # them. The first run of this file asked for 13 and built 12 blocks, which the parameter table showed and nothing else.
    d = K.distribute(curve.axis(4096), density=lambda P: fs('density', P), count=spec['n_voussoir'] + 1)
    rows += fs.resolved('scale', curve.at(np.linspace(0, 1, 64))) + fs.resolved('density', curve.at(np.linspace(0, 1, 64)))
    rows += [('distribute.joints', len(d['ts']), 'joints', 'measured'),
             ('distribute.pitch', (float(d['spacing_m'].min()), float(d['spacing_m'].max())), 'm', 'measured')]
    # 5. one solid per placement: a u-range of the ring surface, inset by half a joint at each end
    half = 0.5 * spec['joint'] / curve.length
    parts, folds, widths = [], 0, []
    for i in range(len(d['ts']) - 1):
        u0, u1 = float(d['ts'][i]) + half, float(d['ts'][i + 1]) - half
        V, F = ring.mesh(u0, u1, nu=spec['nu'], nv=spec['nv'], caps='both')
        widths.append((u1 - u0) * curve.length)
        O, T, N, B = ring.frames(np.linspace(u0, u1, spec['nu']), np.full(spec['nu'], 0.5))
        if float(np.min(np.einsum('ij,ij->i', np.gradient(O, axis=0), T))) <= 0:
            folds += 1
        parts.append((V, F))
    rows += [('voussoir.arc', (float(min(widths)), float(max(widths))), 'm', 'measured'),
             ('voussoir.joint', spec['joint'], 'm', 'declared'),
             ('build.parts', len(parts), '', 'measured'),
             ('build.foldbacks', folds, '', 'measured')]
    if verbose:
        print()
        print('=' * 118)
        print('BODY 2  %s   -  Ribbon + Frames (+ the same distribution and the same curve-to-surface)' % spec['name'])
        print('=' * 118)
        K.param_table(rows, title='resolved parameters, arch')
    led = K.ledger(reset=True)
    return dict(spec=spec, parts=parts, rows=rows, ledger=led, folds=folds)


# ---------------------------------------------------------------- pictures
def save_npz(name, V, F):
    os.makedirs(NPZ, exist_ok=True)
    p = os.path.join(NPZ, name + '.npz')
    np.savez(p, v=np.asarray(V, float), f=np.asarray(F, np.int32))
    return p


def sheet(body, path, title, declared_n=16):
    rows = body['rows']
    def _num(v):
        if isinstance(v, tuple):
            return '%.4g .. %.4g' % (v[0], v[1])
        if isinstance(v, int):
            return str(v)
        a = abs(float(v))
        return ('%.4g' % v) if (a == 0 or 1e-3 <= a < 1e5) else ('%.3e' % v)
    flat = [(n, _num(v), u) for n, v, u, s in rows if isinstance(v, (int, float, tuple))][:declared_n]
    tab = {n: v for n, v, u, s_ in rows}
    if 'vane.overlap_at_tip' in tab:
        cav = ('self-intersection is not claimed for the body: adjacent vanes overlap by %.1f mm by design, as feathers '
               'do. Each vane alone is a closed solid.' % (1000 * float(tab['vane.overlap_at_tip'])))
    else:
        cav = ('self-intersection is not claimed for the body: the blocks are separate solids %d mm apart. Each voussoir '
               'alone is a closed solid.' % round(1000 * float(tab['voussoir.joint'])))
    verdict = dict(folds=body['folds'], caveat_line=cav)
    im, scale, h8 = sheet1.make_sheet([(V, F) for V, F in body['parts']], verdict, path, title=title,
                                      declared=flat, ss=2)
    return path


def main():
    os.makedirs(OUT, exist_ok=True)
    tail = build_tail(TAIL)
    arch = build_arch(ARCH)

    print()
    print('=' * 118)
    print('THE SAME CODE BUILT BOTH - the calls each body made, counted, in kernel1')
    print('=' * 118)
    OPS = ['Curve.frames', 'curve_to_surface', 'SweptSurface.mesh', 'distribute', 'ribbon', 'sweep_profile',
           'frame_metrics', 'reference_tangents', 'FieldSet.density', 'FieldSet.scale', 'FieldSet.radius',
           'Surface.frame_at']
    print('  %-26s %8s %8s   %s' % ('kernel1 operation', 'tail', 'arch', 'what it is'))
    print('  ' + '-' * 100)
    WHAT = {'Curve.frames': 'frames along a curve (Wang double reflection)',
            'curve_to_surface': 'operation 7: a curve plus a section becomes a surface domain',
            'SweptSurface.mesh': 'skin a u-range of that surface (a voussoir, a block)',
            'distribute': 'place n elements along an axis by inverting a density field',
            'ribbon': 'a band in a supplied frame (a feather vane)',
            'sweep_profile': 'a section carried along a path in supplied frames',
            'frame_metrics': 'the five frame measurements',
            'reference_tangents': 'the independent tangent a frame is measured against',
            'FieldSet.density': 'the density role of the field system',
            'FieldSet.scale': 'the scale role of the field system',
            'FieldSet.radius': 'the radius role of the field system',
            'Surface.frame_at': 'the local frame of a surface at (u,v)'}
    for k in OPS:
        print('  %-26s %8d %8d   %s' % (k, tail['ledger'].get(k, 0), arch['ledger'].get(k, 0), WHAT.get(k, '')))
    t_only = [k for k in OPS if tail['ledger'].get(k) and not arch['ledger'].get(k)]
    a_only = [k for k in OPS if arch['ledger'].get(k) and not tail['ledger'].get(k)]
    print('  operations only the tail used: %s' % (t_only or 'none'))
    print('  operations only the arch used: %s' % (a_only or 'none'))
    print('  operations both used: %s' % [k for k in OPS if tail['ledger'].get(k) and arch['ledger'].get(k)])

    for body, nm, title in ((tail, 'tail', 'eagle tail: 12 rectrices on a widening band, Local Frames + Distribution'),
                            (arch, 'arch', 'arch: 13 voussoirs on a 1.2 m intrados, Ribbon + Frames')):
        p = sheet(body, os.path.join(OUT, 'sheet_%s.png' % nm), title)
        print('sheet: %s' % p)

    for body, nm in ((tail, 'tail'), (arch, 'arch')):
        paths = []
        for i, (V, F) in enumerate(body['parts']):
            paths.append('%s_%02d=%s:%s' % (nm, i, save_npz('%s_%02d' % (nm, i), V, F),
                                             '0.82,0.78,0.70' if i % 2 else '0.88,0.85,0.78'))
        print('viewer parts for %s: %d' % (nm, len(paths)))
        with open(os.path.join(NPZ, nm + '_meshes.txt'), 'w') as fh:
            fh.write('\n'.join(paths))
    print()
    print('JSON ' + json.dumps(dict(tail=dict(rows=[(n, v if not isinstance(v, tuple) else list(v), u, s) for n, v, u, s in tail['rows']],
                                          ledger=tail['ledger']),
                                   arch=dict(rows=[(n, v if not isinstance(v, tuple) else list(v), u, s) for n, v, u, s in arch['rows']],
                                             ledger=arch['ledger'])), default=float))


if __name__ == '__main__':
    main()
