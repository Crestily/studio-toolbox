"""deskchair_back_rim_scan START DROP NU...: fold onset of the back cushion net with the rim roll-off opened (shipped: START 0.8, DROP 14). Form: mesh vertex-normal offset
(angle weighted), 25x25 NURBS net, BA=212 BB=235 BN=3.2, wrap x^2/1200, lumbar 22; bisection lo=4 hi=60 8 iterations; fold = offset face normal reversed. Harness."""
import sys, numpy as np; sys.path[:0]=['scripts','core']
import shell_wall as sw, freeform1, deskchair_parts as P
from deskchair_seat_onset import count
BA,BB,BN=212.0,235.0,3.2
def build(START,DROP,nu):
    def w(x,h,s,t):
        rho=(np.abs(x/BA)**BN+np.abs(h/BB)**BN)**(1/BN)
        return x**2/1200.0+22*np.exp(-((h+70)/110.0)**2)-DROP*P._smooth((rho-START)/(1-START))
    g=np.linspace(-1,1,25); s,t=np.meshgrid(g,g,indexing='ij'); x,y=P.rounded_rect_map(s,t,BA,BB,BN)
    S=freeform1.interpolate_grid(np.stack([x,y,w(x,y,s,t)],-1),3,3,name='back'); V,F=P.face_up(*S.mesh(nu,nu),(0,0,1)); return P.collapse_corners(V,F,nu)[:2]
def onset(START,DROP,nu):
    V,F=build(START,DROP,nu); N=sw.vertex_normals(V,F); lo,hi=4.0,60.0
    for _ in range(8):
        mid=.5*(lo+hi)
        if count(V,F,N,mid)==0: lo=mid
        else: hi=mid
    return lo,count(V,F,N,24.0)
if __name__=='__main__':
    st,dr=float(sys.argv[1]),float(sys.argv[2])
    for nu in map(int,sys.argv[3:]):
        o,c=onset(st,dr,nu); print('back START=%g DROP=%g nu=%d onset %.2f  folded at t=24: %d'%(st,dr,nu,o,c),flush=True)
