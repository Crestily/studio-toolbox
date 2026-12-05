import sys, numpy as np
from collections import defaultdict
sys.path[:0]=['/downloads','/downloads/core']
import bool1 as B
z=np.load('/downloads/exports/twr1_mesh_cut.npz')
V=np.asarray(z['stone_V'],float); F=np.asarray(z['stone_F'],np.int64)
Z=33.0; tri=V[F]; segs=[]
for f in range(len(F)):
    zz=tri[f,:,2]-Z
    if (zz>0).all() or (zz<0).all(): continue
    pts=[]
    for a,b in ((0,1),(1,2),(2,0)):
        if (zz[a]>0)!=(zz[b]>0):
            t=zz[a]/(zz[a]-zz[b]); pts.append(tri[f,a]+t*(tri[f,b]-tri[f,a]))
    if len(pts)==2: segs.append((pts[0][:2],pts[1][:2]))
adj=defaultdict(list)
for a,b in segs:
    ka=(round(a[0],3),round(a[1],3)); kb=(round(b[0],3),round(b[1],3)); adj[ka].append(kb); adj[kb].append(ka)
seen=set(); best=[]
for s0 in adj:
    if s0 in seen: continue
    comp=[s0]; seen.add(s0); i=0
    while i<len(comp):
        for nb in adj[comp[i]]:
            if nb not in seen: seen.add(nb); comp.append(nb)
        i+=1
    if len(comp)>len(best): best=comp
st=best[0]; poly=[st]; prev=None; cur=st
while True:
    nx=[p for p in adj[cur] if p!=prev and p not in poly[-3:]]
    if not nx: break
    poly.append(nx[0]); prev,cur=cur,nx[0]
    if cur==st: break
P=np.array(poly); c=P.mean(0); r=np.linalg.norm(P-c,axis=1)
sg=np.linalg.norm(np.diff(np.vstack([P,P[:1]]),axis=0),axis=1); arc=np.r_[0,np.cumsum(sg)[:-1]]
res=np.array([r[i]-np.median(r[np.abs(((arc-arc[i]+arc[-1]/2)%arc[-1])-arc[-1]/2)<0.5]) for i in range(len(P))])
idx=np.where(res<-0.15)[0]; cl=[]
for i in idx:
    if cl and i-cl[-1][-1]<=3: cl[-1].append(i)
    else: cl.append([i])
cl=[q for q in cl if len(q)>=3]; b=max(cl,key=len); a0,b0=b[0],b[-1]
ja,jb=P[a0],P[b0]; mid=(ja+jb)/2
nrm=np.array([-(jb-ja)[1],(jb-ja)[0]]); nrm/=np.linalg.norm(nrm)
if nrm@(mid-c)<0: nrm=-nrm
ex=(jb-ja)/np.linalg.norm(jb-ja)
dw=np.linalg.norm(P-mid,axis=1); Qw=P[(dw>1.30)&(dw<3.20)]
wc=Qw.mean(0); _,_,Vt=np.linalg.svd(Qw-wc); wdir=Vt[0]
wnrm=np.array([-wdir[1],wdir[0]]); wnrm/=np.linalg.norm(wnrm)
if wnrm@(mid-c)<0: wnrm=-wnrm
woff=float((mid-wc)@wnrm); foot=mid-wnrm*woff
print('[rim] wall plane: %d points, flat to %.4f m, mouth centre foot on the wall at (%+.4f, %+.4f)'%(len(Qw),float(np.abs((Qw-wc)@wnrm).max()),foot[0],foot[1]),flush=True)
print('[rim] instrument: 0.500 m outside the wall plane at each probe, 0.002 m march along the wall normal, first inside sample, 0.500 subtracted',flush=True)
W=2.4005; Hh=1.20; ins=0.15
W3=np.array([wnrm[0],wnrm[1],0.0])
def d(x,zoff):
    p=np.array([foot[0]+ex[0]*x,foot[1]+ex[1]*x,Z+zoff])
    q=p+W3*0.5; ts=np.arange(0,-1.3,-0.002)
    ii=B.inside((V,F),q[None,:]+ts[:,None]*W3[None,:])
    k=int(np.argmax(ii)) if ii.any() else -1
    return (abs(ts[k])-0.5) if k>=0 else float('nan')
for nm,x,zo in (('top centre',0.0,Hh/2-ins),('bottom centre',0.0,-Hh/2+ins),('left jamb',-W/2+ins,0.0),('right jamb',W/2-ins,0.0),('mouth centre',0.0,0.0)):
    print('[rim] %-14s from the wall plane: %.3f m'%(nm,d(x,zo)),flush=True)
