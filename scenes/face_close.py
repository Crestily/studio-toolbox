"""Face close-up: the same skin_face assembly, camera moved in so the relief (meso folds, micro pores) has pixels.
Nothing else changes: same parts, same lights, same exposure."""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scenes')]
import skin_face as S
PARTS, LIGHTS, ENV, EXPOSURE = S.PARTS, S.LIGHTS, S.ENV, S.EXPOSURE
CAM = dict(pos=(0.02, -0.60, 0.055), target=(0.0, -0.03, -0.005), fov=16)
