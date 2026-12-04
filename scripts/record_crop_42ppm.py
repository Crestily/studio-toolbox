import sys; sys.path[:0]=['/tmp/studio-toolbox/core','/tmp/studio-toolbox/scripts']
import numpy as np, time
from PIL import Image
from surf_view import render
z=np.load('/tmp/studio-toolbox/exports/twr1_mesh.npz'); Vs=[];Fs=[];o=0
for nm in ('frame','slab','stone'):
    V=z[nm+'_V'].astype(float);F=z[nm+'_F'].astype(int);Vs.append(V);Fs.append(F+o);o+=len(V)
V=np.concatenate(Vs);F=np.concatenate(Fs)
P=z['frame22_V'].astype(float); ctr=P.mean(0)
a,e=np.radians(18),np.radians(10)
dirv=np.array([np.cos(e)*np.sin(a),-np.cos(e)*np.cos(a),np.sin(e)])
horiz=np.array([np.sin(a),-np.cos(a)])
d_h=(P[:,:2]-ctr[:2])@horiz
i_near=int(np.argmax(d_h))
N=np.array([P[i_near,0],P[i_near,1],ctr[2]])
rad=np.hypot(P[:,0]-ctr[0],P[:,1]-ctr[1])
print('band frame22: axis (%.2f,%.2f), radius in camera dir %.2f, vert radius min/max %.2f/%.2f'%(ctr[0],ctr[1],d_h[i_near],rad.min(),rad.max()))
fov=30; fpx=0.5*1560/np.tan(np.radians(fov/2)); dist=fpx/84.0
print('target (near face of band):',N.round(2),'dist %.1f m -> nominal 42.0 delivered px/m'%dist,flush=True)
t=time.time()
drawn=render(V,F,size=(1560,1560),az=18,el=10,fov=30,flat=False,ss=1,target=N,dist=dist)
print('drawn %.0fs'%(time.time()-t),flush=True)
deliv=drawn.reshape(780,2,780,2,3).mean((1,3))
Image.fromarray(np.clip(deliv+0.5,0,255).astype(np.uint8)).save('/tmp/w/record_42ppm.png')
g=np.asarray(Image.open('/tmp/w/record_42ppm.png').convert('L'),float)
col=g[:,g.shape[1]//2-60:g.shape[1]//2+60].mean(1)
d2=np.abs(col[:-2]-2*col[1:-1]+col[2:])
rows=[i+1 for i in range(2,len(d2)-2) if d2[i]==d2[i-2:i+3].max() and d2[i]>2]
pitch=np.diff(rows)
print('band line rows:',rows)
print('measured pitch px:',list(pitch),'-> achieved px/m:',['%.1f'%(p/3.75) for p in pitch])
if len(rows)>2:
    r1=rows[1]
    print('profile around line %d:'%r1,' '.join('%d:%.0f'%(r,col[r]) for r in range(r1-14,r1+16,2)))
