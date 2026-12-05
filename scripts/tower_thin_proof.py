"""Tower proof pair: the floor bands at the record-sheet overview scale (5.4 px/m), current path beside the new path.
Same camera, same frame, same export. Reads the committed export, so no scene build."""
import sys, os, time; sys.path[:0]=['/tmp/studio-toolbox/core','/tmp/studio-toolbox/scripts']
import numpy as np, shade1
from mesh_npz import load_mesh_npz
V,F,_parts = load_mesh_npz('exports/twr1_mesh_cut.npz', source='merged')
print('mesh %d v %d f' % (len(V), len(F)), flush=True)
# face normals from the triangles (the export carries no normals)
a,b,c = V[F[:,0]], V[F[:,1]], V[F[:,2]]
Nf = np.cross(b-a, c-a); Nf /= np.maximum(np.linalg.norm(Nf,axis=1,keepdims=True),1e-12)
# The export's winding is not consistent (the gate reports flipped faces), so orient each face OUTWARD from the tower's
# vertical axis before building vertex normals: without this the facing test drops half the body and the picture comes
# out as transparent patches, which is a property of my normals, not of the coverage path.
_c = (V.min(0)+V.max(0))/2
_mid = (a+b+c)/3.0
_rad = _mid - np.array([_c[0], _c[1], 0.0]); _rad[:,2] = 0.0
_flip = (Nf*_rad).sum(1) < 0
Nf[_flip] *= -1.0
N = np.zeros_like(V)
for k in range(3): np.add.at(N, F[:,k], Nf)
N /= np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
lo,hi = V.min(0), V.max(0); ctr=(lo+hi)/2
H=640; FOV=30; PXM=5.4
dist = H/(2*np.tan(np.radians(FOV/2))*PXM)
cam=dict(pos=(ctr[0]-dist*0.31, ctr[1]-dist*0.93, ctr[2]+dist*0.10), target=tuple(ctr), fov=FOV)
part=dict(verts=V, normals=N, colors=(0.55,0.52,0.48), faces=F)
kw=dict(ss=1, bloom=0.0, point_budget=1_500_000, exposure=0.9,
        lights=[dict(dir=(0.5,-0.5,0.7),color=(1,1,1),intensity=1.6,shadow=False)])
for name, cov, dens in (('current',False,None), ('new',True,0.05)):
    t=time.time()
    img=shade1.render_parts([part], cam, 420, H, subpixel_coverage=cov, min_density_m=dens, **kw)
    if isinstance(img,tuple): img=img[0]
    pts=sum(r.get('points',0) for r in getattr(shade1,'LAST_ALLOCATION',[]) or [])
    print('TOWER %-8s %5.1f s %8d points' % (name, time.time()-t, pts), flush=True)
    from PIL import Image
    Image.fromarray((np.clip(np.asarray(img,float),0,1)**(1/2.2)*255).astype(np.uint8)).save('/tmp/w/tower_%s.png'%name)
