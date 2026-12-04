import sys,os,numpy as np
sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core']
import skin_face as S
np.savez('/tmp/forms/face_p11.npz',V=S.R.V,F=S.R.F)
print('face',len(S.R.V),len(S.R.F))
