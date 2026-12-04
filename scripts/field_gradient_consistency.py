import sys,numpy as np,pickle
sys.path[:0]=['/tmp/tb/core','/tmp/tb']
import fox_build as fb, isosample1 as iso
d=pickle.load(open(sys.argv[1],'rb')); S=fb.build_from_cache(d)
U=iso.blend_field(S.fields,S.ks); P=S.P; gh=S.spacing*0.25
def cg(f,P,h):
    g=np.empty_like(P)
    for a in range(3):
        e=np.zeros(3);e[a]=h; g[:,a]=(f(P+e)-f(P-e))/(2*h)
    return g
g1=cg(U,P,gh); g2=cg(U,P,gh*0.1)
n1=g1/np.linalg.norm(g1,axis=1,keepdims=True); n2=g2/np.linalg.norm(g2,axis=1,keepdims=True)
dot=(n1*n2).sum(1); m1=np.linalg.norm(g1,axis=1); m2=np.linalg.norm(g2,axis=1)
print('self-consistency dot<0.99: %d  <0.9: %d | |g|(fine) outside [0.8,1.25]: %d'%((dot<.99).sum(),(dot<.9).sum(),((m2<.8)|(m2>1.25)).sum()))
nm=fb.NAMES
import collections
b=np.where(dot<0.99)[0]
print(collections.Counter(nm[i] for i in S.owner[b]).most_common())
Pb=P[b]; Db=S.D[:,b]
print('--- per member consistency at inconsistent pts')
for k,f in enumerate(S.fields):
    near=np.abs(Db[k])<0.03
    if near.sum()<3: continue
    a=cg(f,Pb[near],gh); c=cg(f,Pb[near],gh*0.1)
    a/=np.linalg.norm(a,axis=1,keepdims=True); c/=np.linalg.norm(c,axis=1,keepdims=True)
    print('%-7s near %3d inconsistent(dot<.99) %3d'%(nm[k],near.sum(),((a*c).sum(1)<.99).sum()))
# smin check: how many members within k of the surface at bad pts
ks=np.array(S.ks)
srt=np.sort(Db,axis=0)
print('gap between 1st and 2nd member distance at bad pts: median %.4f ; at good pts median %.4f'%(np.median(srt[1,:]-srt[0,:]) if False else np.median((np.sort(Db,axis=0)[1]-np.sort(Db,axis=0)[0])), np.median(np.sort(S.D,axis=0)[1]-np.sort(S.D,axis=0)[0])))
