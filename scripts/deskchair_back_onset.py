"""deskchair_back_onset NU...: fold onset of the BACK cushion net (25x25 NURBS, BA=212 BB=235 BN=3.2, as deskchair_build.py) at mesh nu, same method as deskchair_seat_onset.py. Harness."""
import sys, time, numpy as np; sys.path[:0]=['scripts','core']
import shell_wall as sw, freeform1, deskchair_parts as P
from deskchair_seat_onset import count
BA,BB,BN=212.0,235.0,3.2
def wback(x,h,s,t):
    wrap=x**2/(2*600.0); lumbar=22*np.exp(-((h+70)/110.0)**2)
    rho=(np.abs(x/BA)**BN+np.abs(h/BB)**BN)**(1/BN); return wrap+lumbar-14*P._smooth((rho-0.8)/0.2)
g=np.linspace(-1,1,25); s,t=np.meshgrid(g,g,indexing='ij'); x,y=P.rounded_rect_map(s,t,BA,BB,BN)
S=freeform1.interpolate_grid(np.stack([x,y,wback(x,y,s,t)],-1),3,3,name='back')
for nu in map(int,sys.argv[1:]):
    V,F=P.face_up(*S.mesh(nu,nu),(0,0,1)); V,F=P.collapse_corners(V,F,nu)[:2]; N=sw.vertex_normals(V,F); lo,hi=4.0,60.0
    for _ in range(8):
        mid=.5*(lo+hi)
        if count(V,F,N,mid)==0: lo=mid
        else: hi=mid
    print('back fold onset nu=%d: %.2f  folded faces at t=24: %d'%(nu,lo,count(V,F,N,24.0)),flush=True)
