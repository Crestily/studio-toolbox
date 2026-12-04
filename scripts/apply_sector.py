import sys,os,time; sys.path[:0]=['/tmp/tb/scenes','/tmp/tb/core']
import flower_legend as F, sector1, nest1, numpy as np
def exact(sk):
    n=len(sk); g=[(sh.P@M[:3,:3].T+M[:3,3], sh.U) for sh,M,_,_ in sk]; ex={}
    for i in range(n):
        for j in range(i+1,n):
            c=nest1._crossings(g[i][0],None,g[j][0],None,g[i][1],0.3)+nest1._crossings(g[j][0],None,g[i][0],None,g[j][1],0.3)
            if c: ex[(i,j)]=c
    return ex,g
n=F.NP; wsx=np.ones(n); F.WSX=wsx.copy()
for it in range(6):
    V,sk,t=F.build(); ex,g=exact(sk)
    res=sector1.sector_check([G.reshape(-1,3) for G,_ in g],(0,0,0),(0,0,1),dr=0.016,dz=0.016,u=[U.reshape(-1) for _,U in g],u_min=0.3)
    print('iter',it,'exact pairs',len(ex),'edges',sum(ex.values()),'| sector pair-cells',len(res.pairs),'bad sheets',len(res.bad_sheets),'| width mult min %.2f mean %.2f'%(wsx.min(),wsx.mean()),flush=True)
    if len(ex)==0: break
    # apply need only to sheets in a really crossing pair, capped per step; the sector 'need' says how much narrower in the worst cell
    inv=set(i for p in ex for i in p)
    for i in inv: wsx[i]*= 1 - min(max(res.need[i],0.08),0.2)
    F.WSX=wsx.copy()
np.save('/tmp/tb/out/wsx.npy',wsx); print('final exact pairs',len(ex)); print('crossing pairs',sorted(ex))
