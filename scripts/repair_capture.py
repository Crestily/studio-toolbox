"""Run a build and capture bool1's own stderr/stdout lines, including the repair line, verbatim.

bool1 writes its diagnostics to STDERR, so contextlib.redirect_stdout misses them (that is why an earlier version of
this capture reported "no repair applied" on a build that had just printed one). This redirects file descriptors 1 and 2
together, so whatever bool1 prints is captured no matter which stream it chose or when it bound it.

    from repair_capture import build_capturing
    (solid, info, parts), text = build_capturing(lambda: R.build('coarse', union=False))
    repair_line(text)  ->  the 'REPAIR applied ...' line verbatim, or 'no repair applied (build closed without one)'
"""
import os
import sys
import tempfile


def build_capturing(fn):
    tmp = tempfile.TemporaryFile(mode='w+b')
    sys.stdout.flush()
    sys.stderr.flush()
    s1, s2 = os.dup(1), os.dup(2)
    os.dup2(tmp.fileno(), 1)
    os.dup2(tmp.fileno(), 2)
    try:
        out = fn()
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os.dup2(s1, 1)
        os.dup2(s2, 2)
        os.close(s1)
        os.close(s2)
    tmp.seek(0)
    return out, tmp.read().decode('utf8', 'replace')


def repair_line(text):
    hits = [l.strip() for l in text.splitlines() if 'REPAIR applied' in l]
    return hits[0] if hits else 'no repair applied (build closed without one)'


def boundary_counts(text):
    """Every boundary count the build printed, with the line it came from, verbatim."""
    return [l.strip() for l in text.splitlines() if 'boundary' in l.lower()]
