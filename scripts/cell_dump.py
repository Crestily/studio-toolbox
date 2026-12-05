"""Dump the extraction cell under each boundary edge: field at the 8 corners, sign changes on the 12 cell edges, for the RAW field.
Uses the REAL grid origin (spy on core12.mesh_extract). Cell index from the edge midpoint on the fine grid of spacing h."""
import sys; sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core','/tmp/studio-toolbox/scripts']
import numpy as np, capital as S, mass1, core12
from boundary_locate import boundary_edges
h=float(sys.argv[1]); th=float(sys.argv[2]); fx=float(sys.argv[3]); sc=float(sys.argv[4])
rec={}; orig=core12.mesh_extract
def spy(f,b,*a,**k): rec['o']=np.array(b,float); return orig(f,b,*a,**k)
core12.mesh_extract=spy
S.LEAF_THICK=th; S.LEAF_SCALLOP=sc; base=S.leaf('lower',fold=False)
g=lambda P: base(np.asarray(P,float)); d=np.array([fx*h,fx*h*0.5,0.0]); g.bmin=base.bmin-d; g.bmax=base.bmax.copy()
V,F=mass1.fillet_fuse([g],[0.012],h=h)
b,nm=boundary_edges(V,F); o=rec['o']
corner=np.array([[i,j,k] for i in (0,1) for j in (0,1) for k in (0,1)])
edges=[(a,c) for a in range(8) for c in range(a+1,8) if (corner[a]!=corner[c]).sum()==1]
print('h %.1f thick %.0f scallop %.2f verts %d boundary %d nonmanifold %d'%(h*1e3,th*1e3,sc,len(V),len(b),len(nm)))
def nchg(c0):
    P=o+(np.asarray(c0)[None]+corner)*h; val=np.asarray(base(P)); sg=val<0
    return sum(sg[a]!=sg[c] for a,c in edges), val
def hist(vs):
    cells={tuple(np.floor((v-o)/h).astype(int)) for v in vs}
    n=[nchg(c)[0] for c in cells]; return np.bincount(n,minlength=13), len(cells)
bad_v=np.unique(np.concatenate([b.ravel(),nm.ravel()]))
allv=V[::max(1,len(V)//4000)]
hb,nb_=hist(V[bad_v]); ha,na_=hist(allv)
print('sign-changing edges per extraction cell under each vertex (index = count 0..12). A single sheet through a cell gives 3,4,5,6; 8+ means more than one sheet in the cell.')
print(' defect vertices (%d cells):'%nb_,hb.tolist()); print(' sample of ALL vertices (%d cells):'%na_,ha.tolist())
