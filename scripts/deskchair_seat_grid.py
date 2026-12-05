"""deskchair_seat_grid: is the seat underside ripple geometry or grid? Same NURBS seat net, mesh at nu=72/144/288, offset by t
with shell_wall's angle-weighted vertex normals; compare offset surfaces at SHARED parameters (every 2nd/4th vertex). Harness."""
import sys, numpy as np
sys.path[:0]=['scripts','core']
import deskchair_parts as P, shell_wall as sw, freeform1
SA,SB,SN=240.0,230.0,3.0
def zseat(x,y,s,t):
    rho=(np.abs(x/SA)**SN+np.abs(y/SB)**SN)**(1/SN); r2=(x/SA)**2+((y-15)/SB)**2
    return 500-9*(1-np.minimum(r2,1))-38*P._smooth(np.maximum(rho-0.75,0)/0.25)
g=np.linspace(-1,1,25); s,t=np.meshgrid(g,g,indexing='ij'); x,y=P.rounded_rect_map(s,t,SA,SB,SN)
S=freeform1.interpolate_grid(np.stack([x,y,zseat(x,y,s,t)],-1),3,3,name='seat')
def off(nu,t):
    V,F=S.mesh(nu,nu); V,F=P.face_up(V,F,(0,0,1)); N=sw.vertex_normals(V,F); return V,V-t*N,F
if __name__=='__main__':
    for nu in (72,144,288):
        V,F=S.mesh(nu,nu); print('nu',nu,'verts',len(V),'grid ok',len(V)==nu*nu)
    for t in (10,20,24,29):
        o={nu:off(nu,t) for nu in (72,144,288)}
        def cmp(a,b,k):
            Va=o[a][1].reshape(a,a,3); Vb=o[b][1].reshape(b,b,3)[::k,::k]
            # parameter-matched only if grids share nodes: nu-1 spacing; use nearest-node check
            return np.linalg.norm(Va-Vb,axis=2)
        # shared nodes exist only if (b-1) % (a-1) == 0; 72/144/288 do not, so compare via z-ripple of the offset surface instead
        for nu in (72,144,288):
            Z=o[nu][1].reshape(nu,nu,3)[...,2]
            # ripple: z minus smoothed z (7-node moving mean) along the grid line nearest the rim, scaled by nodes-per-lobe
            for name,line in (('rim-3',Z[nu//2,3:nu//2+1]),):
                pass
            # amplitude: second difference along both axes, converted to a curvature-like length, then max ripple in the interior half
            h=2.0/(nu-1)
            Zi=Z[nu//8:-nu//8,nu//8:-nu//8]
            k=np.ones(9)/9
            sm=np.apply_along_axis(lambda r:np.convolve(r,k,'same'),0,Zi); sm=np.apply_along_axis(lambda r:np.convolve(r,k,'same'),1,sm)
            rip=(Zi-sm)[8:-8,8:-8]
            print('t=%2d nu=%3d offset-z high-pass (9-node mean removed) max %.3f mm rms %.3f mm'%(t,nu,np.abs(rip).max(),rip.std()))
        print()
