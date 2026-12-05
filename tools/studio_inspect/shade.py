"""Fourth body: a lamp-shade stand-in, open at the bottom, closed at the top, with wall thickness.
Rehearsal for the real lamp: a real cavity you can look into, plus one unresolved proxy."""
import numpy as np, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glbio import write_glb
from prov import sha256
from samples import trim, fix_orientation, git_state

n = 96
ro, ri, H, Hi, t = 0.60, 0.55, 0.80, 0.75, 0.05
th = np.arange(n) * 2 * np.pi / n
ring = lambda r, z: np.column_stack([r * np.cos(th), r * np.sin(th), np.full(n, z)])
A, B, C, D = ring(ro, 0.0), ring(ro, H), ring(ri, 0.0), ring(ri, Hi)

def quad_pairs(lo, hi):
    F = []
    for i in range(n):
        j = (i + 1) % n
        F += [[lo + i, lo + j, hi + i], [lo + j, hi + j, hi + i]]
    return F

# --- shade.shell: outer wall + outer top disc + bottom rim (a closed shell) ---
V = np.vstack([A, B, np.array([[0, 0, H]])])
oA, oB, oC = 0, n, 2 * n
F = quad_pairs(oA, oB)                                  # outer wall, normals outward
F += [[oC, oB + i, oB + (i + 1) % n] for i in range(n)]  # outer top disc, +z
shell = trim(V, np.array(F))

# --- shade.inner: inner wall + inner ceiling (the cavity skin, open at the bottom) ---
Vi = np.vstack([C, D, np.array([[0, 0, Hi]])])
iC, iD, iE = 0, n, 2 * n
Fi = [[iC + i, iC + (i + 1) % n, iD + (i + 1) % n] for i in range(n)] + \
     [[iC + i, iD + (i + 1) % n, iD + i] for i in range(n)]          # inner wall, normals toward the axis
Fi += [[iE, iD + (i + 1) % n, iD + i] for i in range(n)]             # inner ceiling, -z
inner = trim(Vi, np.array(Fi))

# --- bottom rim: annulus at z=0 between the inner and outer bottom rings, facing down ---
Vr = np.vstack([A, C]); rA, rC = 0, n
Fr = []
for i in range(n):
    j = (i + 1) % n
    Fr += [[rA + i, rC + j, rA + j], [rA + i, rC + i, rC + j]]
rim = trim(Vr, np.array(Fr))

regs = {'shade.shell': trim(np.vstack([shell[0], rim[0]]), np.vstack([shell[1], rim[1] + len(shell[0])])),
        'shade.inner': inner}
from orient import orient
regs, vol, nflip = orient(regs)
print('flipped', nflip, 'tris; volume', round(vol, 6))
outdir = '/tmp/si/samples/shade'; os.makedirs(outdir, exist_ok=True)
glb = os.path.join(outdir, 'shade.glb'); write_glb(glb, regs)
sha, clean = git_state('/tmp/studio-toolbox')
prov = [dict(id='shade.shell', part='shade', state='user', rule=None, confidence=1.0,
             note='outer wall radius 0.60 m, height 0.80 m, closed top, open bottom: given in the spec table', location=None),
        dict(id='shade.inner', part='shade', state='rule', rule='R-wall-thickness', confidence=0.85,
             note='inner skin derived from the 5 mm wall thickness rule; the cavity is open at the bottom and closed at the top', location=None),
        dict(id='shade.finial', part='shade', state='unresolved', rule=None, confidence=None,
             note='top fitting not specified: proxy box marks where it would sit, no geometry', location=[[-0.12, -0.12, 0.80], [0.12, 0.12, 0.95]])]
P = {'schema': 'studio.provenance/0',
     'build': {'commit': sha, 'tree_clean': clean, 'mesh': 'shade.glb', 'mesh_sha256': sha256(glb),
               'spec_table': 'sample-spec/shade-v1#S1-S3', 'gate': 'closed',
               'gate_refusal': ['shade.finial unresolved: top fitting not in the spec table']},
     'parts': [{'name': 'shade', 'region_ids': ['shade.shell', 'shade.inner', 'shade.finial']}], 'regions': prov}
json.dump(P, open(os.path.join(outdir, 'provenance.json'), 'w'), indent=1)
print('wrote', outdir, os.path.getsize(glb))
