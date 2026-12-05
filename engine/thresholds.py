"""Threshold comparisons, recorded, so the one that is in charge can be found by measurement.

A parameter is in charge of an output only if the comparison it feeds actually moves. A cap that never binds and a test that is
never approached cannot change anything, however connected they look - measured: TIP_VMIN looked inert only because the run was
building a different tree, and once the right tree was built its comparison sat at 0.2x of the threshold, i.e. it was crossed
constantly.

Usage:
    from engine.thresholds import REC
    REC.declare('grow_tips/vigour_min')                       # optional: register a comparison that SHOULD be evaluated
    REC.check('grow_tips/vigour_min', value, threshold)       # margin = value - threshold
    print(REC.report())

WHAT A ROW MEANS. report() prints one row per comparison: evaluations, the smallest absolute margin seen, that margin as a
fraction of the threshold, how many evaluations came within an order of magnitude of the line, and how many landed on the far
side of it. Rows are sorted by that fraction, so the comparison nearest its threshold is first.

Two different ways a parameter can be doing nothing, and they need different fixes, so the report never merges them:

  DEAD BY PATHWAY  - the comparison was never evaluated (n = 0). Nothing reached it: the branch is not taken, the flag is not
                     read, the code path does not exist. Fixing the threshold cannot help; this is liveness1's dead_by_pathway
                     and it is the fault that made a whole scene's parameter look inert when the scene was building something
                     else. A comparison is only reported this way if it was DECLARED or has been evaluated before: the recorder
                     cannot miss what it was never told about, and a silent absence is not evidence.

  DEAD BY MARGIN   - it was evaluated, and never came within an order of magnitude of its threshold (min ratio > 10). The
                     comparison is connected and read, and its value cannot matter at the scale the build uses: a 100x margin
                     is a parameter nobody will ever tune. That is a fact about the value, not about the wiring.

  IN CHARGE        - the line was reached or crossed (min ratio <= 1). MARGINAL is within one order of magnitude: one nudge
                     from mattering. ALWAYS PAST is flagged separately: a comparison on the far side at every evaluation is
                     either the mechanism that is driving the output or a threshold set on the wrong side, and the report says
                     which count it saw rather than choosing.

A value that is not finite is REFUSED, not recorded: nan > t is False and min(inf, nan) is inf, so a nan would have been filed
as a 100x inert margin - a wrong verdict produced by a missing measurement, which is the fault this module exists to catch.
"""
import math


class ThresholdRecorder(object):
    def __init__(self):
        self._d = {}
        self._declared = {}

    def declare(self, name, note=''):
        """Register a comparison that should be evaluated. A declared comparison that is never checked is reported as DEAD BY
        PATHWAY, which is how a silent absence becomes visible; the recorder cannot invent the ones nobody told it about."""
        self._declared[name] = note

    def check(self, name, value, threshold):
        v = float(value)
        t = float(threshold)
        if not (math.isfinite(v) and math.isfinite(t)):
            raise ValueError('%s: comparison is not finite (value %r, threshold %r) - a nan or inf margin is not a measurement, '
                             'and it would be filed as an inert parameter' % (name, value, threshold))
        margin = v - t
        a = abs(margin)
        r = a / max(abs(t), 1e-12)
        rec = self._d.get(name)
        if rec is None:
            rec = self._d[name] = dict(n=0, min_abs=float('inf'), min_ratio=float('inf'),
                                       near=0, far=0, crossed=0, threshold=t, last=margin, _sign=0)
        rec['n'] += 1
        rec['threshold'] = t
        rec['min_abs'] = min(rec['min_abs'], a)
        rec['min_ratio'] = min(rec['min_ratio'], r)
        if r <= 10.0:
            rec['near'] += 1
        if margin < 0:
            rec['far'] += 1
        s = 1 if margin >= 0 else -1
        if rec['_sign'] and s != rec['_sign']:
            rec['crossed'] += 1
        rec['_sign'] = s
        rec['last'] = margin
        return margin

    def taxonomy(self, name):
        """One comparison's verdict: never_evaluated, dead_by_margin, marginal, in_charge; plus always_past as a flag."""
        if name in self._declared and name not in self._d:
            return dict(state='never_evaluated', always_past=False)
        r = self._d.get(name)
        if r is None:
            return None
        always_past = r['far'] == r['n']
        if r['min_ratio'] > 10.0:
            state = 'dead_by_margin'
        elif r['min_ratio'] > 1.0:
            state = 'marginal'
        else:
            state = 'in_charge'
        return dict(state=state, always_past=always_past)

    def counts(self):
        """How many comparisons are in each state, declared-but-never-evaluated included. Coverage, not a clean bill."""
        c = dict(declared=len(self._declared), evaluated=len(self._d), never_evaluated=0, dead_by_margin=0,
                 marginal=0, in_charge=0, always_past=0)
        for name in list(self._declared) + [n for n in self._d if n not in self._declared]:
            t = self.taxonomy(name) or dict(state='never_evaluated', always_past=False)
            c[t['state']] += 1
            if t['always_past']:
                c['always_past'] += 1
        return c

    def report(self, title='THRESHOLD COMPARISONS, ranked by how close they came'):
        rows = sorted(self._d.items(), key=lambda kv: kv[1]['min_ratio'])
        out = [title,
               '  %-30s %9s %11s %10s %7s %6s %8s  %s' % ('comparison', 'evals', 'min |margin|', 'min ratio', 'within 10x',
                                                         'past', 'crossed', 'state')]
        for name, r in rows:
            t = self.taxonomy(name)
            state = t['state'] + ('/ALWAYS PAST' if t['always_past'] else '')
            out.append('  %-30s %9d %11.4g %10.2f %7d %6d %8d  %s'
                       % (name, r['n'], r['min_abs'], r['min_ratio'], r['near'], r['far'], r['crossed'], state))
        for name in sorted(self._declared):
            if name not in self._d:
                out.append('  %-30s %9d %11s %10s %7s %6s %8s  %s'
                           % (name, 0, '-', '-', '-', '-', '-', 'never_evaluated (DEAD BY PATHWAY)'))
        c = self.counts()
        if c['evaluated'] == 0 and c['declared'] == 0:
            out.append('  NO COMPARISONS RECORDED - nothing was checked, which is not a clean bill')
        else:
            out.append('  coverage: %d declared, %d evaluated, %d never evaluated | in charge %d, marginal %d, '
                       'dead by margin %d, always past %d'
                       % (c['declared'], c['evaluated'], c['never_evaluated'], c['in_charge'], c['marginal'],
                          c['dead_by_margin'], c['always_past']))
        return '\n'.join(out)

    def reset(self):
        self._d.clear()
        self._declared.clear()


REC = ThresholdRecorder()
