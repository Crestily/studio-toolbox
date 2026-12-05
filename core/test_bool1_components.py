"""bool1.check answers a SOLIDITY question, not only a closure one.

A planted control found that two separately closed 20 mm boxes offset 8 mm, combined as one body with no trim and no weld, were
SOLID: components 2, closed, manifold, volume 16000 against an analytic union of 12800 (overlap 3200). check() counted edges and
never components, so every check it ran was satisfied by two solids pretending to be one.

THE CONTRACT (the discriminator), written here because the missing contract was the defect:
  components == 1                                              -> SOLID
  components > 1, every extra component NESTED in another with OPPOSITE signed volume (a cavity) -> SOLID_HOLLOW
  anything else (two positive shells side by side or overlapping) -> MULTI, with the count; MULTI is a refusal.
Nested means: one vertex of the extra component lies inside the component that contains it AND the signs of their volumes differ.

Run: python3 core/pinrun.py core/test_bool1_components.py
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import numpy as np
import bool1


def chk(name, ok, detail=''):
    print(('  ok   ' if ok else '  FAIL ') + name + ('  ' + detail if detail else ''))
    assert ok, name


def join(*Ms):
    Vs, Fs, o = [], [], 0
    for V, F in Ms:
        Vs.append(np.asarray(V, float)); Fs.append(np.asarray(F, int) + o); o += len(V)
    return np.vstack(Vs), np.vstack(Fs)


def main():
    A = bool1.box((0, 0, 0), (20, 20, 20))
    B = bool1.box((8, 0, 0), (20, 20, 20))
    pair = join(A, B)
    c = bool1.check(pair)
    print('  planted pair: verdict %s components %s volume %.1f (analytic union 12800, overlap 3200)'
          % (c['verdict'], c.get('components'), c['volume']))
    chk('the overlapping pair is NOT a SOLID', c['verdict'] != 'SOLID', c['verdict'])
    chk('the pair is MULTI with components 2', c['verdict'] == 'MULTI' and c.get('components') == 2, str(c.get('components')))
    chk('the message carries the count and the summed volume', c.get('why', '').startswith('2 separate shells') and '16000' in c.get('why', ''), c.get('why', ''))
    chk('the summed volume exceeds the analytic union by the overlap', abs((c['volume'] - 12800.0) - 3200.0) < 1e-6, '%.1f - 12800 = %.1f' % (c['volume'], c['volume'] - 12800.0))
    # negative controls
    s = bool1.check(A)
    chk('control: a single box is SOLID with components 1', s['verdict'] == 'SOLID' and s.get('components') == 1, s['verdict'])
    outer = bool1.box((0, 0, 0), (20, 20, 20))
    inner = bool1.box((0, 0, 0), (6, 6, 6))
    cav = (inner[0], inner[1][:, ::-1])
    h = bool1.check(join(outer, cav))
    chk('control: a hollow shell (inward cavity) is SOLID_HOLLOW, components 2', h['verdict'] == 'SOLID_HOLLOW' and h.get('components') == 2, h['verdict'])
    chk('control: the hollow volume is outer minus cavity (8000 - 216)', abs(h['volume'] - 7784.0) < 1e-6, '%.3f' % h['volume'])
    # an inward-facing second shell that is NOT inside the first is not a cavity
    far = bool1.box((100, 0, 0), (6, 6, 6))
    f = bool1.check(join(outer, (far[0], far[1][:, ::-1])))
    chk('an inverted shell OUTSIDE the first is MULTI, not hollow', f['verdict'] == 'MULTI', f['verdict'])
    # side by side, both positive
    g = bool1.check(join(outer, bool1.box((100, 0, 0), (6, 6, 6))))
    chk('two disjoint positive shells are MULTI', g['verdict'] == 'MULTI', g['verdict'])
    print('BOOL1 COMPONENTS PIN: OK')


if __name__ == '__main__':
    main()
