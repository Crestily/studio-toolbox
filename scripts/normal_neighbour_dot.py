import sys,pickle,numpy as np
from scipy.spatial import cKDTree
d=pickle.load(open(sys.argv[1],'rb')) if sys.argv[1].endswith('pkl') else None
P,N=d['P'],d['N']
_,ii=cKDTree(P).query(P,k=9)
a=np.einsum('ij,ikj->ik',N,N[ii[:,1:]]).mean(1)
print('n',len(P),'<0.8:',int((a<0.8).sum()),'<0.5:',int((a<0.5).sum()))
