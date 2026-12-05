"""deskchair_corner_probe: where does the near-collapsed cell come from - the analytic rounded_rect_map, the 25x25 net, or the NURBS mesh?
For each grid: min over cells of sin(angle between the row step and the column step), its location, and the min cell area ratio."""
import sys, numpy as np; sys.path[:0]=['scripts','core']
import deskchair_parts as P
BA,BB,BN=212.0,235.0,3.2
def probe(X,Y,lab):
    # X,Y: (n,n) grids
    ex=X[1:,:-1]-X[:-1,:-1]; ey=Y[1:,:-1]-Y[:-1,:-1]
    fx=X[:-1,1:]-X[:-1,:-1]; fy=Y[:-1,1:]-Y[:-1,:-1]
    a=np.hypot(ex,ey); b=np.hypot(fx,fy)
    cr=np.abs(ex*fy-ey*fx); A=0.5*cr
    sin=cr/np.maximum(a*b,1e-300)
    i=np.unravel_index(sin.argmin(),sin.shape)
    med=np.median(A)
    print('%-28s n=%3d  min sin %.5f at (row %d, col %d)  cell area %.3e (%.2e of median %.3e)  cells with sin<0.05: %d'%(
        lab,X.shape[0],sin[i],i[0],i[1],A[i],A[i]/med,med,int((sin<0.05).sum())))
for n in (25,73,289):
    g=np.linspace(-1,1,n); s,t=np.meshgrid(g,g,indexing='ij'); x,y=P.rounded_rect_map(s,t,BA,BB,BN)
    probe(x,y,'analytic map')
# the NURBS mesh the build uses
import freeform1
def wback(x,h,s,t):
    rho=(np.abs(x/BA)**BN+np.abs(h/BB)**BN)**(1/BN)
    return x**2/1200.0+22*np.exp(-((h+70)/110.0)**2)-14*P._smooth((rho-0.75)/0.25)
g=np.linspace(-1,1,25); s,t=np.meshgrid(g,g,indexing='ij'); x,y=P.rounded_rect_map(s,t,BA,BB,BN)
S=freeform1.interpolate_grid(np.stack([x,y,wback(x,y,s,t)],-1),3,3,name='back')
for nu in (72,288):
    V,F=S.mesh(nu,nu)
    n=nu+1; X=V[:,0].reshape(n,n); Y=V[:,1].reshape(n,n)
    probe(X,Y,'NURBS mesh')
    Z=V[:,2].reshape(n,n); probe(X,Z,'NURBS mesh xz')
