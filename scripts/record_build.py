"""record_build.py: write exports/twr1_build_provenance.txt from a BUILD LOG, and name the commit that built it.

A sheet drawn from a log is only honest if the log belongs to the build the panels came from. A person noticing that the
sheet is stale is not a mechanism; this file is. The sheet reads it, refuses if its COMMIT is not the current HEAD, and
refuses if the numbers it parses from the log disagree with the numbers written here.

Every number below is parsed from the log with a pattern that FAILS LOUDLY if the line is absent - no defaults.
"""
import re
import subprocess
import sys

log_path = sys.argv[1]
out_path = sys.argv[2] if len(sys.argv) > 2 else '/downloads/exports/twr1_build_provenance.txt'
log = open(log_path).read()


def grab(pat, what):
    m = re.search(pat, log)
    if not m:
        raise SystemExit('record_build: the log has no %s line; refusing to write a provenance file it cannot support' % what)
    return m


sh = grab(r'\[shell\] T ([\d.]+) m, (\d+) rings x (\d+) points: (\d+) verts (\d+) faces \| closed (\w+) manifold (\w+) '
          r'boundary (\d+) non-manifold (\d+) volume ([\d.]+) m3', 'shell audit')
th = grab(r'theta ([\d.]+) deg', 'anchor theta')
ap = grab(r'\[aperture\] one opening authored on the ring: ([\d.]+) m wide x ([\d.]+) m high', 'aperture')
cm = subprocess.check_output(['git', '-C', '/downloads', 'rev-parse', 'HEAD']).decode().strip()
with open(out_path, 'w') as f:
    f.write('# written by scripts/record_build.py from %s\n' % log_path)
    f.write('COMMIT=%s\n' % cm)
    f.write('SHELL_VERTS=%s\nSHELL_FACES=%s\nSHELL_VOLUME=%s\n' % (sh.group(4), sh.group(5), sh.group(10)))
    f.write('SHELL_CLOSED=%s\nSHELL_MANIFOLD=%s\nBOUNDARY_EDGES=%s\nNONMANIFOLD_EDGES=%s\n'
            % (sh.group(6), sh.group(7), sh.group(8), sh.group(9)))
    f.write('ANCHOR_THETA=%s\nAPERTURE_W=%s\nAPERTURE_H=%s\n' % (th.group(1), ap.group(1), ap.group(2)))
print('[record] %s -> %s (commit %s, %s verts %s faces %s m3, theta %s, aperture %s x %s)'
      % (log_path, out_path, cm[:8], sh.group(4), sh.group(5), sh.group(10), th.group(1), ap.group(1), ap.group(2)))
