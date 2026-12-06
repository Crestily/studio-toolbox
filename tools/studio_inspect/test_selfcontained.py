"""PIN: a folder that ships its own manifest must re-cut where it sits, and the page it produces must not carry another
body's numbers.

Two defects, both found by the chair lane on a shipped artifact:
  1. run.py died with SameFileError copying provenance.json onto itself when the output directory IS the manifest's
     directory, so a self-contained folder could never be rendered again in place.
  2. The viewer's edge-count caption read "(... the same body reads 128 built and 2 at base -15 / elbow 90 / head 30)",
     which are the LAMP's numbers hard-coded into a generic page. This body reads 0 open edges at its built pose, so 128
     was never true here, and a caption that lies about the body it is drawn on is worse than no caption.

Split out of test_jointpin.py when that pin reached 43 s: each pin gets its own budget, and this one is about the folder
and the page rather than about the joints. Run: python3 tools/studio_inspect/test_selfcontained.py
"""
import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_jointpin as T
import run as R

_ok = True


def chk(name, cond, extra=''):
    """THE HOUSE COUNTER. A comparison kept as `ok = ok and good` inside main() is a boolean nobody counts: this file reported
    ALL OK with zero check sites until the site accounting refused it, which is a green that proves nothing rather than a red
    that hid."""
    global _ok
    _ok = _ok and bool(cond)
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, ('  [%s]' % (extra,)) if extra else ''))
    return bool(cond)


def main():
    # THE SAME ARM test_jointpin.py USES, ASKED BEFORE ANY WORK. Without a renderer there is no page and no evidence, so this pin
    # says NOT RUN and exits 6 instead of reporting two failed checks about a package that is not installed - a red that no reader
    # can act on and that stopped three lanes tonight. WITH a renderer present but broken the build still fails below and this pin is
    # RED: that is the difference between a pin that cannot run here and one that quietly stopped checking.
    miss = T._renderer_missing()
    if miss:
        print('NOT RUN: %s' % miss)
        print('NOT RUN: this pin drives the real viewer page, so on a box with no renderer none of its evidence exists. Nothing here '
              'was measured, so nothing here is proven and nothing here is broken.')
        return 6
    out = tempfile.mkdtemp()
    if T.build(out, render=False) != 0:
        print('FAIL the body did not render, so neither check could run'); return 1

    # 1. outdir = the manifest's own directory. rc must be 0 and no SameFileError may escape.
    try:
        rc = R.main(out + '/provenance.json', out, 'body')
        same_ok, note = rc == 0, 'rc=%s' % rc
    except Exception as ex:
        same_ok, note = False, '%s: %s' % (type(ex).__name__, ex)
    chk('a folder that ships its own manifest re-cuts in place (outdir = the manifest directory)', same_ok, note)

    # 2. The caption on THIS body: 0 open edges at the built pose, so it must not say 128.
    nt, errs = '', []
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=os.environ.get('STUDIO_CHROME') or '/usr/bin/google-chrome',
                                  args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
            pg = b.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto('file://' + os.path.abspath(out + '/body_viewer.html')); pg.wait_for_timeout(500)
            nt = pg.evaluate("()=>((document.getElementById('nt')||{}).textContent||'')")
            b.close()
    except Exception as ex:
        errs.append('%s: %s' % (type(ex).__name__, ex))
    cap_ok = (not errs) and ('128' not in nt) and ('edge count without its pose' in nt)
    chk('the edge-count caption carries no numbers from another body',
        cap_ok, ('' if not errs else 'page error %s; ' % errs[0][:80]) + repr(nt[-150:]))

    print('ALL OK' if _ok else 'FAIL')
    return 0 if _ok else 1


if __name__ == '__main__':
    sys.exit(main())
