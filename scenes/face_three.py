"""Face at three-quarters: the same assembly and lights as scenes/face_vs_scan.py, camera swung 35 deg so the jaw line
and the chin read. Nothing else changes: same parts, same lights, same exposure, same clay.
usage: FVS_WHICH=ours|scan python3 scripts/render_tiles.py scenes/face_three.py OUT W H TILES --clay"""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scenes')]
import face_vs_scan as S
PARTS, LIGHTS, ENV, EXPOSURE = S.PARTS, S.LIGHTS, S.ENV, S.EXPOSURE
AZ = 0.6109   # 35 deg
D = 0.62
CAM = dict(pos=(D * __import__('math').sin(AZ), -D * __import__('math').cos(AZ), 0.030), target=(0.0, -0.015, -0.020), fov=21.0)
