"""deskchair_seat_rim_scan: converged fold onset of the seat for rim variants. Form: mesh vertex-normal offset (angle weighted), 25x25 NURBS net,
nu=288 (converged-ish, see deskchair_seat_onset.py), bisection lo=4 hi=60 8 iterations. Args: SN DROP START  (footprint exponent, rim drop mm, rho where the drop starts).
Shipped seat: SN=3 DROP=38 START=0.75. Command: python3 scripts/deskchair_seat_rim_scan.py 3 38 0.75 """
import sys, time, numpy as np; sys.path[:0]=['scripts','core']
import shell_wall as sw, freeform1, deskchair_parts as P
from deskchair_seat_onset import count
SA,SB=240.0,230.0
def build(SN,DROP,START,nu):
    def z(x,y,s,t):
        rho=(np.abs(x/SA)**SN+np.abs(y/SB)**SN)**(1/SN); r2=(x/SA)**2+((y-15)/SB)**2
        return 500-9*(1-np.minimum(r2,1))-DROP*P._smooth(np.maximum(rho-START,0)/(1-START))
    g=np.linspace(-1,1,25); s,t=np.meshgrid(g,g,indexing='ij'); x,y=P.rounded_rect_map(s,t,SA,SB,SN)
    S=freeform1.interpolate_grid(np.stack([x,y,z(x,y,s,t)],-1),3,3,name='seat'); V,F=P.face_up(*S.mesh(nu,nu),(0,0,1)); return P.collapse_corners(V,F,nu)[:2]
def onset(SN,DROP,START,nu):
    V,F=build(SN,DROP,START,nu); N=sw.vertex_normals(V,F); lo,hi=4.0,60.0
    for _ in range(8):
        mid=.5*(lo+hi)
        if count(V,F,N,mid)==0: lo=mid
        else: hi=mid
    return lo
if __name__=='__main__':
    SN,DROP,START=map(float,sys.argv[1:4])
    for nu in ((144,288) if len(sys.argv)<5 else map(int,sys.argv[4:])):
        print('SN=%g DROP=%g START=%g nu=%d onset %.2f'%(SN,DROP,START,nu,onset(SN,DROP,START,nu)),flush=True)
