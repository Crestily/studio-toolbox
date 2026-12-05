"""deskchair_edge_control: control for the depth-edge change in deskchair_sheet.render. A body with a sharp convex edge (box on the floor) and a sharp
concave edge (inside corner of an L wall) plus a steep smooth ramp (the false-line case). Old detector = git HEAD~ copy at /tmp/sheet_old.py. Counts dark outline pixels
in three windows (convex edge, concave corner, ramp) for old and new. usage: deskchair_edge_control.py out.png"""
import sys, numpy as np, importlib.util; sys.path[:0]=['scripts','core']
from PIL import Image
def load(path,name):
    sp=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
new=load('scripts/deskchair_sheet.py','snew'); old=load('/tmp/sheet_old.py','sold')
def box(lo,hi):
    lo=np.array(lo,float); hi=np.array(hi,float); V=np.array([[x,y,z] for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])],float)
    Q=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]; F=[]
    for a,b,c,d in Q: F+= [(a,b,c),(a,c,d)]
    F=np.array(F)
    if (np.cross(V[F[0,1]]-V[F[0,0]],V[F[0,2]]-V[F[0,0]])@(V[F[0]].mean(0)-V.mean(0)))<0: F=F[:,::-1]
    return V,np.ascontiguousarray(F)
def ramp(x0,x1,y0,y1,z0,z1,n=40):   # steep smooth ramp, thick slab
    xs=np.linspace(x0,x1,n); ys=np.linspace(y0,y1,n); X,Y=np.meshgrid(xs,ys,indexing='ij')
    Z=z0+(z1-z0)*(X-x0)/(x1-x0); Vt=np.c_[X.ravel(),Y.ravel(),Z.ravel()]; Vb=Vt-np.array([0,0,20.0]); V=np.vstack([Vt,Vb]); idx=np.arange(n*n).reshape(n,n)
    F=[]; 
    for i in range(n-1):
        for j in range(n-1):
            a,b,c,d=idx[i,j],idx[i+1,j],idx[i+1,j+1],idx[i,j+1]; F+=[(a,b,c),(a,c,d),(a+n*n,c+n*n,b+n*n),(a+n*n,d+n*n,c+n*n)]
    for i in range(n-1):
        for (j,flip) in ((0,0),(n-1,1)):
            a,b=idx[i,j],idx[i+1,j]; t=[(a,b,b+n*n),(a,b+n*n,a+n*n)]; F+= [tt[::-1] for tt in t] if flip==0 else t
    for j in range(n-1):
        for (i,flip) in ((0,0),(n-1,1)):
            a,b=idx[i,j],idx[i,j+1]; t=[(a,b,b+n*n),(a,b+n*n,a+n*n)]; F+= t if flip==0 else [tt[::-1] for tt in t]
    return V,np.array(F)
floor=box((-300,-200,-10),(300,200,0))
convex=box((-250,-100,0),(-150,0,100))
Lw1=box((0,-100,0),(120,-80,100)); Lw2=box((0,-100,0),(20,40,100))       # inside corner of an L at (20,-80)
rp=ramp(120,280,-100,60,0,160)                                              # slope about 45 deg ... steep
occl_front=box((-120,-150,0),(-40,-130,120))      # thin slab in front ...
occl_back=box((-150,-60,0),(-10,-40,160))          # ... partly hiding a taller slab behind it (a genuine depth jump, both faces flat/smooth)
meshes=[floor,convex,Lw1,Lw2,rp,occl_front,occl_back]
ex=np.array([1.0,0,0]); ey=np.array([0,0.35,0.94]); ey/=np.linalg.norm(ey); ez=np.cross(ex,ey)
# camera: look from +y side, elevated
q=np.radians(25); e=np.radians(25); ez=np.array([np.sin(q)*np.cos(e),-np.cos(q)*np.cos(e),np.sin(e)]); ex=np.cross([0,0,1.0],ez); ex/=np.linalg.norm(ex); ey=np.cross(ez,ex)
c=np.array([0,-30,60.0]); W,H=900,520; sc=W/700
A=old.render(meshes,ex,ey,W,H,sc,c); B=new.render(meshes,ex,ey,W,H,sc,c)
a=np.asarray(A).astype(int); b=np.asarray(B).astype(int)
dark=lambda im:(im<70)
def win(wx):  # window in image coords of a world point
    p=np.array(wx,float)-c; return int(W/2+(p@ex)*sc), int(H/2-(p@ey)*sc)
for nm,pt in (('convex box edge (top front edge, x=-200)',(-200,0,100)),('convex box vertical edge',(-150,0,50)),('concave inside corner of L',(20,-80,50)),('steep ramp (false-line case)',(200,-100,80))):
    x,y=win(pt); r=40; sl=(slice(max(y-r,0),y+r),slice(max(x-r,0),x+r))
    print('%-45s old dark px %5d  new dark px %5d'%(nm,dark(a)[sl].sum(),dark(b)[sl].sum()))
x,y=win((200,-20,80)); m=np.ones(a.shape,bool); m[max(y-130,0):y+130,max(x-130,0):x+130]=False
diff=(np.abs(a-b)>8)&m; print('pixels that differ (>8 grey levels) outside the ramp window: %d of %d (box edges, L corner, floor, silhouettes all outside it)'%(diff.sum(),m.sum()))
x,y=win((-60,-140,60)); r=60; sl=(slice(max(y-r,0),y+r),slice(max(x-r,0),x+r))
Ea=(np.abs(np.diff(a[sl],axis=1))>25).sum()+(np.abs(np.diff(a[sl],axis=0))>25).sum(); Eb=(np.abs(np.diff(b[sl],axis=1))>25).sum()+(np.abs(np.diff(b[sl],axis=0))>25).sum()
print('occlusion window (front slab over back slab): strong grey steps old %d new %d; dark px old %d new %d'%(Ea,Eb,dark(a)[sl].sum(),dark(b)[sl].sum()))
print('total dark px old %d new %d'%(dark(a).sum(),dark(b).sum()))
S=Image.new('L',(W*2,H)); S.paste(A,(0,0)); S.paste(B,(W,0)); S.save(sys.argv[1])
