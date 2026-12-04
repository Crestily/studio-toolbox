import sys,os,numpy as np
sys.path[:0]=['/tmp/tb/core']; sys.path.insert(0,os.environ['SHDIR'])
import shade1
rng=np.random.default_rng(0)
def cyl(a,b,r,sp):
    a=np.array(a,float);b=np.array(b,float);L=np.linalg.norm(b-a);t=(b-a)/L
    ax=[0,1.0,0] if abs(t[2])>.9 else [0,0,1.0]; u=np.cross(t,ax);u/=np.linalg.norm(u);v=np.cross(t,u)
    n=int(L*2*np.pi*r/sp**2)+20; s=rng.random(n)*L; th=rng.random(n)*2*np.pi
    N=np.cos(th)[:,None]*u+np.sin(th)[:,None]*v
    return a+s[:,None]*t+r*N, N
Ps=[];Ns=[]
sp=0.004
for i in range(11):   # lattice of thin rods r=2mm and 4mm, 4 cm cells
    for (a,b) in [((i*.04,0,0),(i*.04,0,.4)),((0,0,i*.04),(.4,0,i*.04))]:
        P,N=cyl(a,b,0.002 if i%2 else 0.004,sp); Ps.append(P);Ns.append(N)
P=np.concatenate(Ps);N=np.concatenate(Ns)
cam=dict(pos=(0.2,-1.0,0.2),target=(0.2,0,0.2),fov=20.)
BG=(.5,.5,.5)
img=shade1.render(P,N,np.full(P.shape,.7),cam,900,900,spacing=sp,sky=BG,ground=BG,bg=BG,bloom=0.0)
g=(img.mean(2)*255); fg=np.abs(img-.5).max(2)>0.02
print(os.environ['SHDIR'],'fg px',int(fg.sum()))
np.save(sys.argv[1],g)
