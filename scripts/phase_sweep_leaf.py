import sys; sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core']
import capital as S, numpy as np, mass1, prov1, core12
rec={}
orig=core12.mesh_extract
def spy(field,bmin,bmax,*a,**k):
    rec['o']=np.array(bmin,float); return orig(field,bmin,bmax,*a,**k)
core12.mesh_extract=spy
h=0.0045; base=S.leaf('lower',fold=False)
for fx,fy in ((0,0),(0.2,0.1),(0.4,0.2),(0.6,0.3),(0.8,0.4),(0.5,0.9),(0.25,0.75)):
    d=np.array([fx*h,fy*h,0.0])
    g=lambda P: base(np.asarray(P,float))
    g.bmin=base.bmin-d; g.bmax=base.bmax.copy()
    V,F=mass1.fillet_fuse([g],[0.012],h=h)
    e=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1); u,c=np.unique(e,axis=0,return_counts=True)
    ph=prov1.phase(rec['o'],h)
    print('BOX-SHIFTED (geometry fixed) real origin phase frac %s  boundary %d nonmanifold %d'%(np.round(ph['frac'],3),(c==1).sum(),(c>2).sum()),flush=True)
