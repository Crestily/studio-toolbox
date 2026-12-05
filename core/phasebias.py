"""THE FLOOR UNDER EVERY LOCAL MEASURE: the extractor's own phase bias at the cell it used.

The blend agent withdrew every volume line in its log because this floor had never been measured. Same field, no blend, meshed at
grid phases 0.0 and 0.5 of a cell: 0.025159007 against 0.025175170 m3 - a bias of 1.616e-5 m3, which is 3.1 times the entire 90
degree fillet it was trying to measure. "Added volume against analytic" was noise divided by noise for a whole evening, and the
number looked like a number: this is the failure mode with no visible signature.

EVERY MEASUREMENT HAS A FLOOR, AND THE FLOOR IS MEASURED ON THE SAME INSTRUMENT BEFORE THE MEASUREMENT IS QUOTED.

    import phasebias
    pb = phasebias.phase_bias(field, lo, hi, h)      # two meshes, the same field, phases 0.0 and 0.5
    print(phasebias.line(pb))                        # "phase bias at this cell: 1.62e-05 m3 (cell 3.5 mm, phases 0.0/0.5)"

The bias is a property of the FIELD and the CELL, so it is measured on the field being quoted, not taken from a table. It costs
two extra meshes; a caller that already has both phases can pass v0 and v05 and pay nothing.
"""
import os
import numpy as np

_CACHE = {}          # (key, cell) -> the measured dict. A floor is a property of the FIELD and the CELL, not of the build.
_CALLS = [0]         # meshes built here, so a pin can prove the cache is doing the work


def phase_bias(field, lo, hi, h, cell_m=None, v0=None, v05=None, axis=0, key=None):
    """Volume at grid phase 0.0 against phase 0.5, in m3. Returns dict(v0, v05, bias, abs_bias, cell, phases).

    Pass v0 and/or v05 to reuse meshes already built. `axis` is which axis the half-cell shift is applied on (the phase of a
    regular grid is one number; shifting one axis is the convention the blend agent measured).

    `key` is the caller's STABLE identity for the field and its parameters - a tuple such as ('leaf', 0.03, 0.01) - and with a key
    the result is cached per (key, cell): the second build of the same field at the same cell pays nothing, so the line is free on
    every build after the first. It is deliberately NOT the object's identity: a rebuilt closure is a different object with the same
    field, and hashing id() would cache nothing while looking like it caches. Without a key nothing is cached, and the caller pays
    two meshes.
    """
    from core12 import mesh_extract
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    h = float(h)
    ck = (key, round(h, 12)) if key is not None else None
    if ck is not None and ck in _CACHE:
        return _CACHE[ck]
    if v0 is None or v05 is None:
        V0, F0, _ = mesh_extract(field, lo, hi, h=h); _CALLS[0] += 1
        sh = np.zeros(3); sh[axis] = 0.5 * h
        V5, F5, _ = mesh_extract(field, lo + sh, hi + sh, h=h); _CALLS[0] += 1
        if v0 is None:
            v0 = _volume(V0, F0)
        if v05 is None:
            v05 = _volume(V5, F5)
    v0 = float(v0); v05 = float(v05)
    bias = v05 - v0
    out = dict(v0=v0, v05=v05, bias=bias, abs_bias=abs(bias), cell=h, phases=(0.0, 0.5))
    if ck is not None:
        _CACHE[ck] = out
    return out


def _volume(V, F):
    tri = np.asarray(V, float)[np.asarray(F, np.int64)]
    return float(np.einsum('ij,ij->i', tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0)


def line(pb):
    """The line a verdict carries beside the cell: the floor, so nobody can quote a smaller number without seeing it."""
    return ('phase bias at this cell: %.3g m3 (cell %.4g m, phases %.1f/%.1f; %.3g against %.3g m3)'
            % (abs(pb['abs_bias']), pb['cell'], pb['phases'][0], pb['phases'][1], pb['v0'], pb['v05']))


VERDICT_ENABLED = int(os.environ.get('PHASEBIAS', 1))     # 1: exams print the floor. 0: render loops stay quiet.


def verdict_line(field, lo, hi, h, key=None, enabled=None):
    """The line a verdict carries, or '' when disabled. Cached per (key, cell), so it is free after the first build of a field.

    Default is ON (exams), and a render loop turns it off with PHASEBIAS=0 or enabled=False: a floor is worth two meshes once per
    exam and worth nothing in a loop that renders the same field forty times.
    """
    on = VERDICT_ENABLED if enabled is None else int(bool(enabled))
    if not on:
        return ''
    return line(phase_bias(field, lo, hi, h, key=key))
