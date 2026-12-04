import sys; sys.path[:0]=['/tmp/tb/scenes','/tmp/tb/core']
import flower_legend as F, nest1, numpy as np
V,sk,t=F.build(); n=len(sk)
g=[((sh.P@M[:3,:3].T+M[:3,3]),sh.U) for sh,M,_,_ in sk]; ex={}
for i in range(n):
    for j in range(i+1,n):
        c=nest1._crossings(g[i][0],None,g[j][0],None,g[i][1],0.3)+nest1._crossings(g[j][0],None,g[i][0],None,g[j][1],0.3)
        if c: ex[(i,j)]=c
print('exact pairs',len(ex),'edges',sum(ex.values()),sorted(ex)[:12])
