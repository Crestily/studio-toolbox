import sys; sys.argv=['x','28','10']
t=open('/tmp/probe_nudge.py').read().split("for i in range(1,len(ms)):")[0]; exec(t)
acc=B.union(ms[0],ms[1]); Bm=ms[2]
A=B.orient(B.weld(B._asmesh(acc),1e-12)); Bo=B.orient(B.weld(B._asmesh(Bm),1e-12))
V,F=B._bool_once(acc,Bm,'union')
E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); fid=np.tile(np.arange(len(F)),3)
k=np.sort(E,1); kk=k[:,0]*len(V)+k[:,1]; u,inv,cnt=np.unique(kk,return_inverse=True,return_counts=True)
bad=u[cnt>2][0]; a,b=bad//len(V),bad%len(V); faces=fid[inv==np.nonzero(u==bad)[0][0]]
print('bad edge',np.round(V[a],6).tolist(),np.round(V[b],6).tolist(),'len %.2e'%np.linalg.norm(V[a]-V[b]),'faces',faces.tolist())
def src(P):
    out=[]
    for nm,M in (('A',A),('B',Bo)):
        T3=M[0][M[1]]; n=np.cross(T3[:,1]-T3[:,0],T3[:,2]-T3[:,0]); ln=np.linalg.norm(n,axis=1); n/=np.maximum(ln[:,None],1e-300)
        d=np.abs(np.einsum('ij,ij->i',n,P-T3[:,0]))
        # inside test by barycentric
        v0=T3[:,1]-T3[:,0]; v1=T3[:,2]-T3[:,0]; v2=P-T3[:,0]
        d00=(v0*v0).sum(1); d01=(v0*v1).sum(1); d11=(v1*v1).sum(1); d20=(v2*v0).sum(1); d21=(v2*v1).sum(1)
        den=d00*d11-d01**2; vv=(d11*d20-d01*d21)/den; ww=(d00*d21-d01*d20)/den; uu=1-vv-ww
        ok=(d<2e-6)&(uu>-1e-3)&(vv>-1e-3)&(ww>-1e-3)
        for i in np.nonzero(ok)[0]: out.append((nm,int(i),n[i],T3[i]))
    return out
for f in faces:
    P=V[F[f]].mean(0); nrm=np.cross(V[F[f,1]]-V[F[f,0]],V[F[f,2]]-V[F[f,0]]); nrm/=np.linalg.norm(nrm)
    s=src(P); print('face',int(f),'area %.2e'%(0.5*np.linalg.norm(np.cross(V[F[f,1]]-V[F[f,0]],V[F[f,2]]-V[F[f,0]]))),'normal',np.round(nrm,3).tolist(),'source tris:',[(x[0],x[1],np.round(x[2],3).tolist(),'min edge %.1e'%np.linalg.norm(x[3]-x[3][[1,2,0]],axis=1).min()) for x in s])
# relation between A and B source planes
ss=[x for f in faces for x in src(V[F[f]].mean(0))]
As=[x for x in ss if x[0]=='A']; Bs=[x for x in ss if x[0]=='B']
for x in As[:2]:
    for y in Bs[:2]: print('angle between A tri %d and B tri %d planes: %.2f deg'%(x[1],y[1],np.degrees(np.arccos(abs(float(x[2]@y[2]))))))
print('--- nearest B triangles to the bad edge midpoint')
mid=0.5*(V[a]+V[b]); T3=Bo[0][Bo[1]]; n=np.cross(T3[:,1]-T3[:,0],T3[:,2]-T3[:,0]); n/=np.linalg.norm(n,axis=1)[:,None]
d=np.abs(np.einsum('ij,ij->i',n,mid-T3[:,0])); C=T3.mean(1); dc=np.linalg.norm(C-mid,axis=1)
nA=np.array([-0.081,-0.041,0.996]); nA/=np.linalg.norm(nA)
for i in np.argsort(dc)[:4]:
    print('B tri %d: centroid dist %.2e, plane dist %.2e, angle to A plane %.2f deg'%(i,dc[i],d[i],np.degrees(np.arccos(min(1,abs(float(n[i]@nA)))))))
TA=A[0][A[1]]
for i in (1736,1737): print('A tri',i,'verts',np.round(TA[i],5).tolist())
# does B vertex lie within 1e-4 of A plane near here
BV=Bo[0]; nn=np.einsum('j,ij->i',nA,BV-TA[1737][0]); near=np.nonzero((np.abs(nn)<3e-5)&(np.linalg.norm(BV-mid,axis=1)<2e-3))[0]
print('B vertices within 3e-5 of A plane and 2 mm of the edge:',len(near),[ '%.1e'%nn[i] for i in near[:6]])
