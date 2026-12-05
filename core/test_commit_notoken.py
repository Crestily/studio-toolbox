"""Pin: a missing push token must never look like an empty commit.

scripts/commit.sh used to resolve the push credential at the TOP, so a clone with no token at /tmp/github_pat exited 2 BEFORE it
committed anything: the run's work stayed in a working tree the next run might not inherit, and the exit looked like "nothing to
do". A missing credential is a PUSH failure, not a commit failure. So this pin builds a throwaway repo, runs the real script with
a token path that does not exist, and asserts both halves: the push refused (exit 2) AND the commit is there.
"""
import os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def chk(name, cond, extra=''):
    global ok
    cond = bool(cond)
    print(('PASS ' if cond else 'FAIL ') + name + ('' if extra == '' else ' ' + str(extra)))
    ok = ok and cond

d = tempfile.mkdtemp()
def git(*a):
    return subprocess.run(['git', '-C', d] + list(a), capture_output=True, text=True)
git('init', '-q'); git('config', 'user.email', 'p@example.com'); git('config', 'user.name', 'pin')
os.makedirs(os.path.join(d, 'scripts'))
shutil.copy(os.path.join(ROOT, 'scripts', 'commit.sh'), os.path.join(d, 'scripts', 'commit.sh'))
open(os.path.join(d, 'work.txt'), 'w').write('the run wrote this\n')

env = dict(os.environ, STUDIO_GH_TOKEN='/nonexistent/token', STUDIO_PINS='off')
p = subprocess.run(['bash', os.path.join(d, 'scripts', 'commit.sh'), 'the work of this run'], cwd=d, capture_output=True, text=True, env=env)
out = p.stdout + p.stderr
chk('no token: the push is refused', p.returncode == 2, p.returncode)
chk('and the commit IS made locally first', git('log', '--oneline').stdout.strip() != '', git('log', '--oneline').stdout.strip()[:70])
chk("with this run's message on it", 'the work of this run' in git('log', '--oneline').stdout, '')
chk('so the working tree is clean, not left holding the work', git('status', '--porcelain').stdout.strip() == '',
    repr(git('status', '--porcelain').stdout[:80]))
chk('and the message names the local commit and the token path, so the next run knows what to do',
    'committed locally at' in out and 'NO PUSH TOKEN' in out, out.strip().splitlines()[-1][:110])

print('ALL OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
