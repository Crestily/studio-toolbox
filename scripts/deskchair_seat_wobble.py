"""deskchair_seat_wobble: amplitude of the wall's bottom-edge wobble. Bottom edge = boundary of the offset patch (V - t N, angle-weighted vertex normals).
Reference = the same edge from a finer grid sharing nodes (nu=1+k*(nu0-1)), compared at shared nodes. Reports 3D deviation max/rms and where it peaks. Harness.
Cases: A shipped rim .75 t=16, B candidate .60 t=24, at nu=144 (ref 430) and nu=72 (ref 427)."""
import sys, numpy as np; sys.path[:0]=['scripts','core']
import shell_wall as sw, deskchair_seat_rim_scan as R
def edge(st,t,nu):
    V,F=R.build(3.0,38.0,st,nu); N=sw.vertex_normals(V,F); Vo=V-t*N
    g=np.arange(nu*nu).reshape(nu,nu); ring=np.concatenate([g[0,:-1],g[:-1,-1],g[-1,::-1][:-1],g[::-1,0][:-1]])
    return Vo[ring],V[ring]
for nm,st,t in (('A shipped 0.75 t=16',0.75,16.0),('B candidate 0.60 t=24',0.60,24.0),('shipped 0.75 t=24 (folding)',0.75,24.0)):
    for nu0,k in ((144,3),(72,6)):
        a,top=edge(st,t,nu0); b,_=edge(st,t,1+k*(nu0-1)); m=nu0-1
        # ring order: 4 sides of (nu-1) nodes; the fine ring has k*(nu-1) per side, shared nodes every k
        idx=np.concatenate([s*k*m+np.arange(m)*k for s in range(4)]); d=np.linalg.norm(a-b[idx],axis=1)
        dz=a[:,2]-b[idx][:,2]; i=d.argmax()
        print('%-28s nu=%3d: edge deviation vs nu=%d  max %.2f mm rms %.2f mm (z part max %.2f), peak at xy (%.0f,%.0f), top-edge there z %.0f'%(nm,nu0,1+k*(nu0-1),d.max(),np.sqrt((d**2).mean()),np.abs(dz).max(),a[i,0],a[i,1],top[i,2]),flush=True)
