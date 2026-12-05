"""multires2: detail FINER than the base - what it costs, and what a carrier that cannot hold it does to the measurement.

Run: python3 scripts/multires2_chain.py
Unit-free: every length is a model unit, every number below is a ratio or a count.

THE PROBLEM. multires1 carried detail as a per-vertex field on the Level 2 base (1728 triangles). A field sampled at the
level-2 vertices cannot represent anything whose wavelength is short against the level-2 edge: the samples are not the
detail, they are an alias of it. multires1's Test 3 could not see that, and the reason is structural, not accidental. In
the hierarchy path the recovered field is the stored field BY CONSTRUCTION:

    Vd = B + d * n(B);   rec = (Vd - B) . n(B) = d      (to rounding)

so Test 3's amplitude 1.000 / rel 1e-14 on that path measures the hierarchy's arithmetic, not the model's content. A detail
the base never carried passes Test 3 at 1.000. That is the finding this run is built around, and it is why a second,
different number is measured here.

WHAT IS MEASURED, and why each number is a number:
  carrier             a level-L limit mesh that a field can be sampled on
  mean edge           the sampling spacing the carrier actually offers
  samples/wavelength  the fine band's wavelength divided by that spacing; below 2 the samples cannot follow the band
  representation      the field the SURFACE has BETWEEN its vertices: the vertex amplitudes interpolated across a triangle,
                      against the intended band at the same point. rel = ||interp - true|| / ||true||. This is the number
                      Test 3 does not contain.
  cost                triangles, vertices, field bytes, mesh bytes, and wall time for base + apply + recover, per carrier
  survival            multires1's Test 3 number, kept and printed beside the others so the tautology is visible

The bands: Level 1 secondary 0.030 amplitude (broad), Level 2 fine 0.006 at wavelength 0.25, Level 3 surface detail 0.0015
at wavelength 0.09. The third one is the subject; the first two are controls that every carrier can hold.

Cost and prediction for this run were committed to LOG_multires1.md BEFORE this script existed. THE PREDICTION MISSED, and
the claim is restated here rather than the threshold moved: the fine band does NOT survive at Level 3 either. A level-3
base offers 1.57 samples per wavelength, still under Nyquist, and the recovered band there is noise (correlation 0.250).
The carrier that first holds it is Level 4, at 3.15 samples per wavelength, and even there the piecewise-linear surface
keeps only 0.695 of the amplitude - which is not a defect but the interpolation kernel itself:

    amplitude kept = (sin(x)/x)^2,  x = pi / (samples per wavelength)

That formula is printed beside every measurement above Nyquist so the explanation is checkable each run, and it is what
turns into the design rule: a level carries detail to within ten per cent only at about 6 samples per wavelength, so the
carrier's edge must be at most a sixth of the finest detail's wavelength. Cost follows from the level, not the other way
round - the Level 2 base (0.79 samples per wavelength) cannot hold this band at any cost, and holding it takes 16x the
triangles, not the 4x one level would have cost.
"""
import contextlib
import importlib.util
import io
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'core'), HERE]

import numpy as np
import multires1 as MR
import subdiv1 as SD
import bool1
import thick1 as TK

_spec = importlib.util.spec_from_file_location('subdiv1_chain', os.path.join(HERE, 'subdiv1_chain.py'))
CH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CH)

_spec2 = importlib.util.spec_from_file_location('subdiv1_bool_wall', os.path.join(HERE, 'subdiv1_bool_wall.py'))
BW = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(BW)

LEVELS = (2, 3, 4)
A1, A2, A3 = 0.030, 0.006, 0.0015
WL2, WL3 = 0.25, 0.09
NS = 200000


def band1(P):
    """Level 1 secondary form: one broad bump."""
    return A1 * np.exp(-((P[:, 0] - 0.25) ** 2 + (P[:, 1] + 0.10) ** 2) / (2 * 0.45 ** 2))


def band2(P):
    """Level 2 fine geometry: a standing wave, wavelength 0.25."""
    k = 2 * np.pi / WL2
    return A2 * np.sin(k * P[:, 0]) * np.sin(k * P[:, 1])


def band3(P):
    """Level 3 surface detail: a standing wave, wavelength 0.09 - the band that is finer than the level-2 base."""
    k = 2 * np.pi / WL3
    return A3 * np.sin(k * P[:, 0]) * np.cos(k * P[:, 1])


def edit_cage(V, Q):
    """The primary-form edit from multires1: a taper and a stretch on the CAGE only, topology unchanged."""
    V = np.asarray(V, float).copy()
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    t = (V[:, 2] - z0) / max(z1 - z0, 1e-300)
    V[:, 0] *= 1.0 + 0.25 * t
    V[:, 1] *= 1.0 + 0.25 * t
    V[:, 2] *= 1.20
    return V, Q


def kernel(samples_per_wl):
    """The fraction of a sinusoid's amplitude that a piecewise-linear carrier keeps at that sampling density:
    (sin x / x)^2 with x = pi / (samples per wavelength). Undefined below Nyquist, where the samples are an alias and the
    amplitude ratio measures noise, not attenuation."""
    if samples_per_wl < 2.0:
        return None
    x = np.pi / samples_per_wl
    return float((np.sin(x) / x) ** 2)


def mean_edge(V, F):
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    E = np.unique(np.sort(E, axis=1), axis=0)
    L = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
    return dict(mean=float(L.mean()), min=float(L.min()), max=float(L.max()))


def sample_surface(V, F, n, rng):
    """Area-weighted points on the mesh, with the barycentric weights kept so a per-vertex field can be interpolated at them."""
    A = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    fi = rng.choice(len(F), size=n, p=A / A.sum())
    r1 = np.sqrt(rng.random(n))
    r2 = rng.random(n)
    W = (1.0 - r1, r1 * (1.0 - r2), r1 * r2)
    P = W[0][:, None] * V[F[fi, 0]] + W[1][:, None] * V[F[fi, 1]] + W[2][:, None] * V[F[fi, 2]]
    return P, W, fi


def representation(V, F, band, n=NS, seed=11):
    """What field the SURFACE has, not what its vertices hold: interpolate the vertex amplitudes across each triangle and
    compare with the intended band at the same point."""
    rng = np.random.default_rng(seed)
    P, W, fi = sample_surface(V, F, n, rng)
    true = band(P)
    d = band(V)
    interp = W[0] * d[F[fi, 0]] + W[1] * d[F[fi, 1]] + W[2] * d[F[fi, 2]]
    s = MR.survival(true, interp)
    return dict(amplitude=s['amplitude'], rel=s['rel'], corr=s['corr'],
                rms_true=float(np.sqrt((true ** 2).mean())), rms_err=float(np.sqrt(((interp - true) ** 2).mean())))


def timed(fn, reps=3):
    best = 1e9
    for _ in range(reps):
        t0 = time.perf_counter()
        out = fn()
        best = min(best, time.perf_counter() - t0)
    return out, best


def loss_lines(fn, *a, **k):
    """The boolean's own report, stdout AND stderr captured - the loss lines go to stderr."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        out = fn(*a, **k)
    txt = buf.getvalue()
    return out, dict(lost=int(txt.count('LOST A FACE AT PASS END')),
                     unrecorded=int(txt.count('UNRECORDED SURFACE CHANGE')),
                     lines=[ln.strip() for ln in txt.splitlines()
                            if 'LOST A FACE AT PASS END' in ln or 'UNRECORDED SURFACE CHANGE' in ln][:3])


def main():
    t_all = time.time()
    V, Q, _ = SD.cage_from_patches(CH.build_patches(), m=CH.M_CAGE)
    cage = SD.cage_check(V, Q)
    print('cage: %d quads, %d verts, %s' % (Q.shape[0], V.shape[0], 'CLOSED' if cage['closed'] else 'NOT CLOSED'), flush=True)
    print('')

    # ---- 1. the carriers: what spacing each level offers against the fine band's wavelength
    bases = {}
    cost_rows = []
    for L in LEVELS:
        (Vt, Ft), t_base = timed(lambda L=L: MR.base(V, Q, L))
        bases[L] = (Vt, Ft)
        d, t_det = timed(lambda Vt=Vt, Ft=Ft: band1(Vt) + band2(Vt) + band3(Vt))
        (Vd, Fd), t_app = timed(lambda Vt=Vt, Ft=Ft, d=d: MR.apply(Vt, Ft, d))
        rec, t_rec = timed(lambda Vd=Vd, Vt=Vt, Ft=Ft: MR.displace(Vd, Vt, Ft))
        e = mean_edge(Vt, Ft)
        cost_rows.append(dict(level=L, tris=int(Ft.shape[0]), verts=int(Vt.shape[0]),
                              field_kb=8.0 * Vt.shape[0] / 1024.0,
                              mesh_kb=(24.0 * Vt.shape[0] + 24.0 * Ft.shape[0]) / 1024.0,
                              base_s=t_base, apply_s=t_app, rec_s=t_rec,
                              total_s=t_base + t_det + t_app + t_rec,
                              edge=e['mean']))

    print('1. THE CARRIERS - sampling spacing against the fine band (wavelength %.2f)' % WL3)
    print('   level  tris   verts   mean edge  max edge  samples/wavelength   below Nyquist?')
    for r in cost_rows:
        spw = WL3 / r['edge']
        print('   L%-5d %-6d %-7d %9.5f  %8.5f  %18.2f   %s'
              % (r['level'], r['tris'], r['verts'], r['edge'], mean_edge(bases[r['level']][0], bases[r['level']][1])['max'],
                 spw, 'YES' if spw < 2.0 else 'no'), flush=True)
    print('')

    # ---- 2. representation: the field the surface actually has between its vertices
    print('2. REPRESENTATION - the field the surface has between its vertices, against the intended band')
    print('   band   wavelength  level   rms(true)   rms(error)   amplitude    rel        corr    samples/wl  kernel keeps')
    for name, fn, wl in (('band1', band1, None), ('band2', band2, WL2), ('band3', band3, WL3)):
        for L in LEVELS:
            Vt, Ft = bases[L]
            rp = representation(Vt, Ft, fn)
            spw = (wl / mean_edge(Vt, Ft)['mean']) if wl else None
            k = kernel(spw) if spw else None
            print('   %-6s %-11s L%-5d  %9.3e  %11.3e  %10.3f  %+9.3e  %8.3f  %10s  %12s'
                  % (name, ('%.2f' % wl) if wl else 'broad', L, rp['rms_true'], rp['rms_err'], rp['amplitude'], rp['rel'],
                     rp['corr'], ('%.2f' % spw) if spw else '-', ('%.3f' % k) if k else 'below Nyquist'), flush=True)
    print('')

    # ---- 3. cost, measured, against the cost that was written down before this script existed
    print('3. COST, MEASURED (base + field + apply + recover; ratios are against the level-2 base)')
    print('   level  tris   verts   field KB  mesh KB   base s    apply s   recover s  total s   tris ratio  time ratio')
    base_row = cost_rows[0]
    for r in cost_rows:
        print('   L%-5d %-6d %-7d %8.2f  %7.2f   %8.5f  %8.5f  %8.5f  %8.5f  %10.2f  %10.2f'
              % (r['level'], r['tris'], r['verts'], r['field_kb'], r['mesh_kb'], r['base_s'], r['apply_s'], r['rec_s'],
                 r['total_s'], r['tris'] / base_row['tris'], r['total_s'] / base_row['total_s']), flush=True)
    print('')

    # ---- 4. Test 3 on each carrier: the same edit, the same field, two carriers
    print('4. TEST 3 ON EACH CARRIER - edit the primary form, re-apply the same per-vertex field, recover it')
    print('   carrier  tris   verdict       survival amplitude   rel        corr    representation rel (band3)')
    V2, Q2 = edit_cage(V, Q)
    for L in LEVELS:
        Vt, Ft = bases[L]
        d = band1(Vt) + band2(Vt) + band3(Vt)
        Vd, Fd = MR.apply(Vt, Ft, d)
        r0 = bool1.check((Vd, Fd))
        Vt2, Ft2 = MR.base(V2, Q2, L)
        Vd2, Fd2 = MR.apply(Vt2, Ft2, d)
        rec = MR.displace(Vd2, Vt2, Ft2)
        s = MR.survival(d, rec)
        r1 = bool1.check((Vd2, Fd2))
        rp = representation(Vt, Ft, band3)
        print('   L%-6d %-6d %-13s %9.3f            %+9.3e  %8.3f  %10.3f'
              % (L, Ft.shape[0], r1['verdict'], s['amplitude'], s['rel'], s['corr'], rp['rel']), flush=True)
        assert r0['verdict'] == 'SOLID' and r1['verdict'] == 'SOLID', (r0, r1)
    print('')

    # ---- 5. what the fine detail costs downstream: the same subtraction at each carrier, with the loss record read and a
    #         refusal reported as a refusal (never a workaround, never a silence)
    if '--bool' not in sys.argv:
        print('5. DOWNSTREAM COST - skipped; run with --bool (the level-4 rows spend their time inside the engine retries)')
        print('')
        print('total %.2f s' % (time.time() - t_all))
        return
    print('5. DOWNSTREAM COST - the same transverse cutter at each carrier, with the engine\'s loss record read')
    cutter = bool1.box(center=BW.CUTTER['center'], size=BW.CUTTER['size'])

    def cut_row(label, L, Vt, Ft, bands):
        d = bands(Vt)
        Vd, Fd = MR.apply(Vt, Ft, d)
        t0 = time.perf_counter()
        try:
            res, loss = loss_lines(bool1.subtract, (Vd, Fd), cutter)
            dt = time.perf_counter() - t0
            rb = bool1.check(res)
            note = ('| ' + loss['lines'][0][:80]) if loss['lines'] else ''
            return dict(label=label, L=L, tris=Fd.shape[0], t=dt, verdict=rb['verdict'], lost=loss['lost'],
                        unrec=loss['unrecorded'], note=note)
        except Exception as exc:                                  # the refusal IS the result: report it, do not route round it
            dt = time.perf_counter() - t0
            msg = str(exc)
            nb = re.search(r'(\d+) boundary edges', msg)
            where = re.search(r'First bad edge near (\[[^\]]*\])', msg)
            return dict(label=label, L=L, tris=Fd.shape[0], t=dt, verdict='REFUSED', lost=None, unrec=None,
                        note='| %s boundary edges, first bad edge %s' % (nb.group(1) if nb else '?',
                                                                        where.group(1) if where else '?'))

    # the level-4 rows spend tens of seconds each inside the engine's own retries, so a run can select rows with
    # MULTIRES2_ROWS=all2,all3,all4,nofine,none - every row is printed by whichever run took it, none is inferred
    want = os.environ.get('MULTIRES2_ROWS', 'all2,all3,all4,nofine,none').split(',')
    rows = []
    for L in LEVELS:
        if ('all%d' % L) in want:
            Vt, Ft = bases[L]
            rows.append(cut_row('all three bands', L, Vt, Ft, lambda Vt: band1(Vt) + band2(Vt) + band3(Vt)))
    Vt4, Ft4 = bases[4]
    if 'nofine' in want:
        rows.append(cut_row('control: no fine band', 4, Vt4, Ft4, lambda Vt: band1(Vt) + band2(Vt)))
    if 'none' in want:
        rows.append(cut_row('control: no detail at all', 4, Vt4, Ft4, lambda Vt: np.zeros(len(Vt))))
    # THE CONTROLLED SWEEP the log queues: four surface states at ONE triangle count, so "more triangles", "more curvature"
    # and "two bands interacting" are separated instead of moving together. Split across two runs because each level-4 row
    # spends tens of seconds inside the engine's retries.
    if 'sweep1' in want:
        rows.append(cut_row('sweep: no detail', 4, Vt4, Ft4, lambda Vt: np.zeros(len(Vt))))
        rows.append(cut_row('sweep: 0.25 alone', 4, Vt4, Ft4, lambda Vt: band2(Vt)))
    if 'sweepB' in want:
        rows.append(cut_row('sweep: broad alone', 4, Vt4, Ft4, lambda Vt: band1(Vt)))
    if 'sweepC' in want:
        rows.append(cut_row('sweep: broad + 0.25', 4, Vt4, Ft4, lambda Vt: band1(Vt) + band2(Vt)))
    print('   carrier  level  tris    boolean s   verdict    faces lost   unrecorded surface change')
    for r in rows:
        print('   %-22s L%-4d %-7d %9.2f   %-9s %12s   %s   %s'
              % (r['label'], r['L'], r['tris'], r['t'], r['verdict'],
                 '-' if r['lost'] is None else r['lost'], '-' if r['unrec'] is None else r['unrec'], r['note']), flush=True)
    print('')
    print('NOT COVERED: an adaptive base (subdividing only where the fine band lives) is NOT built - it would give up the '
          'fixed vertex ordering the correspondence rests on, and that trade is named, not taken. The kernel formula is '
          'checked against this one band family, not against arbitrary detail. The boolean rows are one cutter at one '
          'place, and a lost face there is one observation, not a law. No unit.')
    print('total %.2f s' % (time.time() - t_all))


if __name__ == '__main__':
    main()
