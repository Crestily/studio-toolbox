import sys,os,numpy as np
sys.path[:0]=['/tmp/studio-toolbox/scenes']
import branch1_tree as T
from engine import branch1 as B
V,F=B.merge(list(T.MESHES.values()))
lab=np.concatenate([np.full(len(T.MESHES[k][1]),i) for i,k in enumerate(T.MESHES)])
np.savez('/tmp/forms/tree_p07.npz',V=V,F=F,kinds=np.array(list(T.MESHES)))
print('tree',len(V),len(F),list(T.MESHES))
