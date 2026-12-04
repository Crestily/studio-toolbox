import numpy as np
z=np.load('/tmp/w/tower_openings.npz'); V=z['V'].astype(float); F=z['F'].astype(int)
fov=30; lo,hi=V.min(0),V.max(0); c=(lo+hi)/2; r=np.linalg.norm(hi-lo)/2; d=r/np.tan(np.radians(fov/2))*1.08
a,e=np.radians(18),np.radians(10); cam=c+d*np.array([np.cos(e)*np.sin(a),-np.cos(e)*np.cos(a),np.sin(e)])
n_=lambda x: x/np.linalg.norm(x,axis=-1,keepdims=True)
fw=n_(c-cam); rt=n_(np.cross(fw,[0,0,1])); up=np.cross(rt,fw); fpx=0.5*780/np.tan(np.radians(fov/2))
X=V-cam; P=np.c_[780/2+fpx*(X@rt)/(X@fw), 780/2-fpx*(X@up)/(X@fw)]
fn=n_(np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])); key=n_(rt*-0.6+up*0.7-fw*0.5)
def shade(nn):
    nn=nn*np.where((nn@-fw)[:,None]<0,-1,1); return 0.28*(0.5+0.5*(nn@up))+0.72*np.clip(nn@key,0,1)
sh=shade(fn)
facing=(fn@(-fw))>0; cen=P[F].mean(1)
for (x0,x1,y0,y1,nm) in [(350,470,175,285,'top drum face'),(250,420,330,430,'second drum face')]:
    sel=np.nonzero(facing&(cen[:,0]>x0)&(cen[:,0]<x1)&(cen[:,1]>y0)&(cen[:,1]<y1))[0]
    # edges -> adjacent selected triangles
    em={}
    for t in sel:
        for k in range(3):
            i,j=F[t,k],F[t,(k+1)%3]; em.setdefault((min(i,j),max(i,j)),[]).append(t)
    jd=[];jn=[];Ld=[];Ln=[]
    for (i,j),ts in em.items():
        if len(ts)!=2: continue
        t1,t2=ts
        def longest(t):
            es=[(np.linalg.norm(V[F[t,k]]-V[F[t,(k+1)%3]]),tuple(sorted((F[t,k],F[t,(k+1)%3])))) for k in range(3)]; return max(es)[1]
        diag=(longest(t1)==(i,j)) and (longest(t2)==(i,j))
        jump=abs(sh[t1]-sh[t2]); L=np.linalg.norm(P[i]-P[j])
        (jd if diag else jn).append(jump); (Ld if diag else Ln).append(L)
    print(nm,'tris',len(sel),'| shared edges: diagonal %d, other %d'%(len(jd),len(jn)))
    print('  mean |shade jump| across diagonal edges %.4f, across other edges %.4f (shade range 0..1)'%(np.mean(jd),np.mean(jn)))
    print('  diagonal edge length px: mean %.1f median %.1f; other edges mean %.1f'%(np.mean(Ld),np.median(Ld),np.mean(Ln)))
    allsh=sh[sel]; print('  flat-shade std over the window %.4f, mean pair jump all %.4f'%(allsh.std(),np.mean(jd+jn)))
