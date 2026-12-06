import sys,os; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0]=[ROOT+'/scenes',ROOT+'/core',ROOT+'/scripts']; os.chdir(ROOT)
import numpy as np, capital as S, mass1, core12, declared_wall_check as D
rec={}; orig=core12.mesh_extract
def spy(f,b,*a,**k): rec['o']=np.array(b,float); return orig(f,b,*a,**k)
core12.mesh_extract=spy
h=0.0045; base=S.leaf('lower',fold=False); res=[]
for fx in (0,0.2,0.4,0.6,0.8):
    d=np.array([fx*h,fx*h*0.5,0]); g=lambda P: base(np.asarray(P,float)); g.bmin=base.bmin-d; g.bmax=base.bmax.copy()
    V,F=mass1.fillet_fuse([g],[0.012],h=h)
    e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]).astype(np.int64),1); u,c=np.unique(e,axis=0,return_counts=True)
    res.append('%d/%d'%((c==1).sum(),(c>2).sum()))
    if fx==0: V0,F0=V,F
print('RES scene leaf (normal offset, flat cap) 5 phases boundary/nm:',' '.join(res),'verts',len(V0),'bbox',V0.min(0).round(3),V0.max(0).round(3))
# THE FIELD THE WALL WAS DECLARED IN: `base`, the leaf's own field, NOT redistanced (so this is the F33 shape itself: a normal offset
# on a field nobody checked is a distance). Points are the built surface's vertices, 64 sampled evenly; step 1 mm.
_pts = V0[np.linspace(0, len(V0) - 1, 64).round().astype(int)]
D.check('leaf wall (normal offset)',V0,F0,0.010,0.0005,h, field=base, field_points=_pts, field_step_m=0.001)
