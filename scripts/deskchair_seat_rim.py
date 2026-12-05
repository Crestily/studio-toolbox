import sys; sys.path[:0]=['scripts','core']
import numpy as np, shell_wall as sw
from scipy.spatial import cKDTree
import deskchair_seat_grid as G, deskchair_parts as P
Vd,Fd=G.S.mesh(400,400); tree=cKDTree(Vd)
for t in (20,24):
    for nu in (72,144):
        V,Vo,F=G.off(nu,t); d,_=tree.query(Vo); e=d-t
        rho=np.abs(Vo[:,:2]/np.array([G.SA,G.SB])).max(1); out=[]
        for lo,hi in ((0,.8),(.8,.9),(.9,.95),(.95,1.2)):
            m=(rho>=lo)&(rho<hi); out.append('%.2f-%.2f: max %.2f'%(lo,hi,np.abs(e[m]).max()) if m.any() else '')
        fo=sw.folds(V,F,t)
        print('t=%d nu=%3d rim error by plan radius | '%(t,nu)+' | '.join(out)+' | folds %d min_cos %.3f'%(fo['count'],fo['min_cos']),flush=True)
for nu in (72,144):
    V,F=P.face_up(*G.S.mesh(nu,nu),(0,0,1)); print('fold onset nu=%d: %.2f'%(nu,sw.fold_onset(V,F,lo=4,hi=60,iters=8)),flush=True)
