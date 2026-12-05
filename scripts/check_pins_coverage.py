"""Every test file is either in scripts/pins.txt or named there with a reason. Nothing is invisible.

Why this exists: core/test_split_loop.py was written and pushed OUTSIDE pins.txt at 07:41, so the gate would never have run it -
the defect docs/AUTHORING.md names ("a counter that reports zero of zero is not reporting a clean file"), committed by the same
agent that had quoted the entry an hour earlier. A lesson does not catch that; a check does. This is the check, and it is itself
a pin so the gate runs it.

The rule: a file is COVERED when its path appears on a non-comment line of pins.txt (it runs in the gate), or when its path
appears on a COMMENTED line (it is out of the gate on purpose, with the reason next to it). A file whose path appears nowhere is
INVISIBLE, and an invisible test file fails this check by name.

Usage: python3 scripts/check_pins_coverage.py [--quiet]
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINS = os.path.join(HERE, 'scripts', 'pins.txt')


def discover():
    out = []
    # SCOPE: core/test_*.py, because that is the pin unit convention (scripts/pins.py runs the paths pins.txt names, and the
    # pin files live under core/). scripts/ holds one-off checks that are not pins and are not claimed to be - this check says
    # so rather than silently passing over them, and it does not pretend to cover them.
    for f in sorted(os.listdir(os.path.join(HERE, 'core'))):
        if glob.fnmatch.fnmatch(f, 'test_*.py'):
            out.append(os.path.join('core', f))
    return out


def classify(path):
    """'active' if the path is on a live line, 'excluded' if only on a commented one, else 'invisible'."""
    live = False
    commented = False
    with open(PINS) as fh:
        for line in fh:
            if path not in line:
                continue
            if re.match(r'\s*#', line):
                commented = True
            else:
                live = True
    if live:
        return 'active'
    if commented:
        return 'excluded'
    return 'invisible'


def duplicates(lines=None):
    """Paths registered on more than one LIVE line. A second row is a second claim about the same cost, and it makes the
    coverage check pass for the wrong reason. A registration is a live line whose first token is a test path."""
    if lines is None:
        with open(PINS) as fh:
            lines = fh.read().split('\n')
    seen = {}
    for ln in lines:
        m = re.match(r'(core/test_\w+\.py)(?:::\w+)?(\s|$)', ln)
        if m:
            seen[m.group(1)] = seen.get(m.group(1), 0) + 1
    return sorted(k for k, v in seen.items() if v > 1)


BASELINE = os.path.join(HERE, 'scripts', 'pins_invisible_baseline.txt')


def main(argv):
    quiet = '--quiet' in argv
    files = discover()
    rows = [(f, classify(f)) for f in files]
    invisible = [f for f, k in rows if k == 'invisible']
    if not quiet:
        for f, k in rows:
            if k != 'active':
                print('  %-44s %s' % (f, k))
    n_active = sum(1 for _, k in rows if k == 'active')
    n_excl = sum(1 for _, k in rows if k == 'excluded')
    print('check_pins_coverage: %d test files, %d in the gate, %d excluded with a reason, %d INVISIBLE'
          % (len(rows), n_active, n_excl, len(invisible)))
    # A BASELINE, NOT A CLEAN BILL. This repository already carries test files no gate runs; that debt is real, it is not mine
    # to discharge in one commit, and pretending the check is green would be the zero-of-zero defect again. So the existing set
    # is recorded by name in scripts/pins_invisible_baseline.txt and the check refuses only a NEW one: a test file added from
    # now on is either in pins.txt or in the baseline with a reason, and a file that appears in neither fails the gate by name.
    try:
        base = set(l.strip() for l in open(BASELINE) if l.strip() and not l.startswith('#'))
    except FileNotFoundError:
        base = set()
    if '--write-baseline' in argv:
        hdr = ('# Test files that no gate runs, recorded by name as of 2026-12-05. This is DEBT, not a clean bill: the count is the finding.\n'
               '# check_pins_coverage.py refuses a NEW invisible file (one neither in scripts/pins.txt nor here). Removing a line from this\n'
               '# list is how the debt gets paid: put the file in pins.txt and delete it here in the same commit.\n')
        with open(BASELINE, 'w') as fh:
            fh.write(hdr + '\n'.join(sorted(invisible)) + '\n')
        print('check_pins_coverage: baseline written with %d known-invisible files' % len(invisible))
        return
    new = [f for f in invisible if f not in base]
    fixed = [f for f in sorted(base) if f not in invisible]
    print('  baseline: %d known-invisible files recorded; %d of them are now covered (stale baseline entries)'
          % (len(base), len(fixed)))
    if fixed:
        print('  STALE: %s' % ', '.join(fixed))
    for f in new:
        print('  INVISIBLE: %s appears nowhere in scripts/pins.txt and is not in the baseline - no gate can run it' % f)
    # the check sites: the counter reads assert statements, and a check whose failure is a printed line is the defect this
    # script exists to catch.
    assert len(rows) > 0, 'no test files discovered, so this check looked at nothing'
    assert n_active > 0, 'no test file is in the gate at all, so pins.txt is not being read'
    _dups = duplicates()
    assert not _dups, '%d test file(s) registered more than once in pins.txt: %s' % (len(_dups), ', '.join(_dups))
    assert not new, '%d test file(s) no gate can run: %s' % (len(new), ', '.join(new))


if __name__ == '__main__':
    main(sys.argv)
