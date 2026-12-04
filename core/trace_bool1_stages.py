import sys
nu,nv,step=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]); sys.argv=['x',str(nu),str(nv)]
t=open('/tmp/probe_nudge.py').read().split("for i in range(1,len(ms)):")[0]; exec(t)
acc=ms[0]
for i in range(1,step): acc=B.union(acc,ms[i])
Bm=ms[step]
orig_rep=B._repair; orig_tj=B._fix_tjunctions
def show(tag,V,F):
    c=B.check((V,F)); print('%-22s nm %d flip %d open %d tris %d'%(tag,c['nonmanifold_edges'],c['flipped_edges'],c['boundary_edges'],len(F)))
def rep(V,F,tol):
    show('before _repair',V,F); r=orig_rep(V,F,tol); show('after _repair',V,r); return r
def tj(V,F,tol):
    show('before tjunc',V,F); V2,F2=orig_tj(V,F,tol); show('after tjunc',V2,F2); return V2,F2
B._repair=rep; B._fix_tjunctions=tj
r=B._bool_once(acc,Bm,'union'); print('final',B._defects(r))
print('--- nm edge anatomy after fixer (branch)')
import numpy as np
B._repair=orig_rep
cap={}
def tj2(V,F,tol):
    V2,F2=orig_tj(V,F,tol); cap['V']=V2; cap['F']=F2; cap['F0']=F; cap['V0']=V; return V2,F2
B._fix_tjunctions=tj2
B._bool_once(acc,Bm,'union')
V,F,F0=cap['V'],cap['F'],cap['F0']
E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); fid=np.tile(np.arange(len(F)),3); k=np.sort(E,1); kk=k[:,0]*len(V)+k[:,1]
u,inv,cnt=np.unique(kk,return_inverse=True,return_counts=True)
orig_faces=set(map(tuple,np.sort(F0,1).tolist()))
isnew=np.array([tuple(sorted(f)) not in orig_faces for f in F.tolist()])
s=np.sort(F,1); tk=(s[:,0]*len(V)+s[:,1])*len(V)+s[:,2]; _,ti,tc=np.unique(tk,return_inverse=True,return_counts=True)
rows=[]
for x in np.nonzero(cnt>2)[0]:
    fs=fid[inv==x]; a,b=u[x]//len(V),u[x]%len(V)
    ar=0.5*np.linalg.norm(np.cross(V[F[fs,1]]-V[F[fs,0]],V[F[fs,2]]-V[F[fs,0]]),axis=1)
    rows.append((int(cnt[x]),'len %.1e'%np.linalg.norm(V[a]-V[b]),'new faces %d/%d'%(isnew[fs].sum(),len(fs)),'dup-triple faces %d'%(tc[ti[fs]]>1).sum(),'min area %.1e'%ar.min()))
import collections
print(len(rows),'nm edges'); 
for r_ in rows[:12]: print(r_)
print('summary: nm edges with >=1 new (split) face:',sum(1 for r_ in rows if not r_[2].startswith('new faces 0')),'of',len(rows),'; with dup-triple faces:',sum(1 for r_ in rows if not r_[3].endswith(' 0')))
print('--- dup triples before/after fixer')
def duptri(F):
    s=np.sort(F,1); k=(s[:,0]*(len(V)+10)+s[:,1])*(len(V)+10)+s[:,2]; _,i,c=np.unique(k,return_inverse=True,return_counts=True); return int((c>1).sum())
print('before',duptri(F0),'after',duptri(F))
# one example: an nm edge whose faces contain a dup triple
for x in np.nonzero(cnt>2)[0]:
    fs=fid[inv==x]
    if (tc[ti[fs]]>1).sum()>=2:
        a,b=u[x]//len(V),u[x]%len(V)
        print('edge',a,b,'faces:')
        for f in fs: print('  face',int(f),F[f].tolist(),'orig' if not isnew[f] else 'NEW','area %.1e'%(0.5*np.linalg.norm(np.cross(V[F[f,1]]-V[F[f,0]],V[F[f,2]]-V[F[f,0]]))))
        vs=set(F[fs].ravel().tolist())
        for p in vs:
            for q in vs:
                if p<q: print('   dist',p,q,'%.2e'%np.linalg.norm(V[p]-V[q]))
        break
