#!/usr/bin/env python3
"""usage: python3 scripts/msc_render.py PASS [W H]. Renders scenes/skin_face.py: colour + clay, front/three/side, and layer ablations
(macro only, macro+meso, all) into renders_msc/p<PASS>_<hash8>/ where hash8 = md5 of the final mesh. Flat grey background, no post."""
import os, sys, subprocess, hashlib, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/core', ROOT + '/scenes']
P = sys.argv[1]; W = sys.argv[2] if len(sys.argv) > 2 else '900'; H = sys.argv[3] if len(sys.argv) > 3 else '900'
import numpy as np
os.environ['MSC_LAYERS'] = 'macro,meso,micro'
import skin_face as S
h = hashlib.md5(np.round(S.R.V, 6).tobytes() + S.R.F.tobytes()).hexdigest()[:8]
out = f'{ROOT}/renders_msc/p{P}_{h}'; os.makedirs(out, exist_ok=True)
json.dump(S.R.stats, open(out + '/stats.json', 'w'), indent=1)
def run(tag, layers, view, clay):
    env = dict(os.environ, MSC_LAYERS=layers, MSC_VIEW=view)
    pre = f'{out}/{tag}_{view}' + ('_clay' if clay else '_colour')
    a = ['python3', ROOT + '/scripts/render2.py', ROOT + '/scenes/skin_face.py', pre, W, H, '--old', '--no-match', '--flat-bg', '--no-bloom', '--ss', '2', '--no-densify']
    if clay: a.append('--clay')
    subprocess.run(a, env=env, check=True, stdout=subprocess.DEVNULL)
    os.replace(pre + '_new.png', pre + '.png')
for view in ('front', 'three', 'side'):
    for clay in (True, False): run('all', 'macro,meso,micro', view, clay)
for view in ('o_front', 'o_side', 'o_back', 'o_top'): run('all', 'macro,meso,micro', view, True)
for tag, L in (('macro_only', 'macro'), ('macro_meso', 'macro,meso')):
    run(tag, L, 'front', True); run(tag, L, 'three', True)
print(out)
