"""THE SELF-MADE CONTROL: three bodies this tool built itself, not bodies another lane handed it.

Why it exists: every defect found tonight was found on an IMPORTED body (the desk chair), so a sheet that looks wrong there
can always be blamed on the input. These three are built from numpy primitives and hand-written provenance by samples.py, so
their geometry is known exactly and a sheet that misreports them is the tool's fault and nothing else's.

  cube       12 triangles, 8 vertices, genus 0, volume 1.000 m3, closed and manifold
  cylinder   96 facets, two caps, genus 0, volume pi r^2 h = 0.603 m3 at r 0.40 h 1.20, closed
  cube_hole  1.00 m block with a 0.50 m through-hole along z: GENUS 1, volume 1.000 - pi (0.25)^2 * 1.000 = 0.804 m3

Each body gets a GLB, a five-view clay sheet and an inspection sheet, tied to the build commit and the mesh sha256 that
provenance.json records. Run: python3 tools/studio_inspect/selfmade.py [outdir]
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import samples
import run as R

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
RENAME = {}                                # samples.py now names the holed block cube_hole itself; no renaming here


def main(out):
    made = samples.make(out)
    ok = True
    for name, d in made.items():
        target = RENAME.get(name, name)
        if target != name:
            new = os.path.join(out, target)
            if os.path.isdir(new):
                import shutil; shutil.rmtree(new)
            os.replace(d, new); d = new
        rc = R.main(os.path.join(d, 'provenance.json'), os.path.join(d, 'art'), target)
        print('%s %-10s rc=%s  %s' % ('OK  ' if rc == 0 else 'FAIL', target, rc, d))
        ok = ok and rc == 0
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'renders', 'selfmade')))
