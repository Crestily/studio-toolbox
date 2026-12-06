"""Lower face, three-quarters: the same assembly, lights and exposure as scenes/face_vs_scan.py, camera moved in on the
jaw and chin so the turn-under has pixels. Nothing else changes."""
import os, sys, math
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scenes')]
import face_vs_scan as S
PARTS, LIGHTS, ENV, EXPOSURE = S.PARTS, S.LIGHTS, S.ENV, S.EXPOSURE
AZ = 0.6109
D = 0.62
CAM = dict(pos=(D * math.sin(AZ), -D * math.cos(AZ), 0.020), target=(0.0, -0.030, -0.062), fov=9.0)
