import sys
sys.argv=['x','64','18']
t=open('/tmp/probe_nudge.py').read().split("for i in range(1,len(ms)):")[0]; exec(t)
acc=B.union(ms[0],ms[1]); Bm=ms[2] if False else ms[1]
acc=ms[0]; Bm=ms[1]
cap={}
orig_cleanup=B._cleanup
def cl(V,F,tol):
    cap['V'],cap['F'],cap['tol']=V,F,tol; return orig_cleanup(V,F,tol)
B._cleanup=cl
B._bool_once(acc,Bm,'union')
V,F,tol=cap['V'],cap['F'],cap['tol']
Vw,Fw=B.weld((V,F),tol)
def show(tag,V,F):
    c=B.check((V,F)); print('%-26s nm %d flip %d open %d tris %d'%(tag,c['nonmanifold_edges'],c['flipped_edges'],c['boundary_edges'],len(F)))
show('after weld only',Vw,Fw)
p=Vw[Fw]; ar=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
print('degenerate-by-weld faces dropped in weld:',len(F)-len(Fw),'; area<=tol^2:',int((ar<=tol*tol).sum()),'tol %.2e'%tol)
F2=Fw[ar>tol*tol]; show('after area filter',Vw,F2)
# which edges are nm
E=np.concatenate([F2[:,[0,1]],F2[:,[1,2]],F2[:,[2,0]]]); fid=np.tile(np.arange(len(F2)),3); k=np.sort(E,1); kk=k[:,0]*len(Vw)+k[:,1]
u,inv,cnt=np.unique(kk,return_inverse=True,return_counts=True)
for x in np.nonzero(cnt>2)[0]:
    fs=fid[inv==x]; a,b=u[x]//len(Vw),u[x]%len(Vw)
    print('nm edge len %.1e faces'%np.linalg.norm(Vw[a]-Vw[b]),[(F2[f].tolist(),'%.1e'%(0.5*np.linalg.norm(np.cross(Vw[F2[f,1]]-Vw[F2[f,0]],Vw[F2[f,2]]-Vw[F2[f,0]])))) for f in fs])
# how many welded clusters merged >2 vertices and their diameters
from scipy.spatial import cKDTree
pairs=cKDTree(V).query_pairs(tol,output_type='ndarray')
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
g=coo_matrix((np.ones(len(pairs)),(pairs[:,0],pairs[:,1])),shape=(len(V),len(V))); nc,lab=connected_components(g,directed=False)
cnt2=np.bincount(lab); big=np.nonzero(cnt2>2)[0]
diam=[np.linalg.norm(V[lab==c][:,None]-V[lab==c][None],axis=2).max() for c in big]
print('clusters >2 members:',len(big),'max members',cnt2.max(),'max cluster diameter %.2e = %.2f tol'%(max(diam) if diam else 0,(max(diam) if diam else 0)/tol))
