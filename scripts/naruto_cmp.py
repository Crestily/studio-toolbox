# Render the same view of the before and after character at the same size and camera.
# usage: python3 naruto_cmp.py view W H
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scenes'))
import numpy as np
from core import develop
import naruto2 as NEW
import naruto_before as OLD

view, W, H = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
cam = NEW.VIEWS[view]
for name, sc in (('before', OLD.scene), ('after', NEW.scene)):
    hdr = np.minimum(sc.render(W, H, cam), 60.0)
    develop(hdr, f'/downloads/n2_{view}_{name}.png')
    print(name, 'done', flush=True)
