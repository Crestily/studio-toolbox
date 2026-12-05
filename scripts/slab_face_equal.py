import sys,os; sys.path[:0]=['/tmp/studio-toolbox/scenes','/tmp/studio-toolbox/core']; os.chdir('/tmp/studio-toolbox')
import numpy as np, capital as S, mass1
h=0.0045
f=S.leaf('lower',fold=False)
Va,Fa=mass1.fillet_fuse([f],[0.012],h=h,slabs=1)
for sl in (2,4,13):
    Vb,Fb=mass1.fillet_fuse([f],[0.012],h=h,slabs=sl)
    key=lambda V:{tuple(np.round(v/1e-9).astype(np.int64)) for v in V}
    ka,kb=key(Va),key(Vb)
    def fkey(V,F): return {tuple(sorted(tuple(np.round(V[i]/1e-9).astype(np.int64)) for i in f)) for f in F}
    fa,fb=fkey(Va,Fa),fkey(Vb,Fb)
    print('RES slabs',sl,'verts',len(Va),len(Vb),'vertex sets equal',ka==kb,'faces',len(Fa),len(Fb),'only-in-whole',len(fa-fb),'only-in-slab',len(fb-fa),flush=True)
    if fa!=fb:
        d=list(fa-fb)[:3]+list(fb-fa)[:3]; print('   sample differing face centroid (m):',[np.round(np.mean(np.array(x)*1e-9,0),4).tolist() for x in d])
