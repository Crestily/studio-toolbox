"""Threshold comparisons, recorded, so the one that is in charge can be found by measurement.

A parameter is in charge of an output only if the comparison it feeds actually moves. A cap that never binds and a
test that is never approached cannot change anything, however connected they look - measured: TIP_VMIN looked
inert only because the run was building a different tree, and once the right tree was built its comparison sat at
0.2x of the threshold, i.e. it was crossed constantly.

Usage:
    from engine.thresholds import REC
    REC.check('grow_tips/vigour_min', value, threshold)      # margin = value - threshold
    print(REC.report())

report() prints one row per comparison: evaluations, the smallest absolute margin seen, that margin as a fraction
of the threshold, how many evaluations came within an order of magnitude of the line, and how many landed on the
far side of it. Rows are sorted by that fraction, so the comparison nearest its threshold is first and the inert
ones are at the bottom with their distances beside them.
"""


class ThresholdRecorder(object):
    def __init__(self):
        self._d = {}

    def check(self, name, value, threshold):
        v = float(value)
        t = float(threshold)
        margin = v - t
        a = abs(margin)
        r = a / max(abs(t), 1e-12)
        rec = self._d.get(name)
        if rec is None:
            rec = self._d[name] = dict(n=0, min_abs=float('inf'), min_ratio=float('inf'),
                                       near=0, far=0, threshold=t)
        rec['n'] += 1
        rec['threshold'] = t
        rec['min_abs'] = min(rec['min_abs'], a)
        rec['min_ratio'] = min(rec['min_ratio'], r)
        if r <= 10.0:
            rec['near'] += 1
        if margin < 0:
            rec['far'] += 1
        return margin

    def report(self, title='THRESHOLD COMPARISONS, ranked by how close they came'):
        rows = sorted(self._d.items(), key=lambda kv: kv[1]['min_ratio'])
        out = [title,
               '  %-30s %9s %11s %10s %7s %6s' % ('comparison', 'evals', 'min |margin|', 'min ratio', 'within 10x', 'past')]
        for name, r in rows:
            out.append('  %-30s %9d %11.4g %10.2f %7d %6d'
                       % (name, r['n'], r['min_abs'], r['min_ratio'], r['near'], r['far']))
        return '\n'.join(out)

    def reset(self):
        self._d.clear()


REC = ThresholdRecorder()
