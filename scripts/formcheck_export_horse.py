import sys,os,numpy as np
sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core']
import skin_horse as H
np.savez('/tmp/forms/horse.npz',V=H._V,F=H._F)
print('horse',len(H._V),len(H._F))
