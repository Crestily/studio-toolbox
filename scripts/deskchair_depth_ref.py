"""deskchair_depth_ref: depth error of the centre-form fillet vs an exact 2D signed distance (harness).
Two half-planes, outward normals at angle phi, material = (a<0 or b<0) plus the fillet material. Reference: exact signed
distance to the boundary = plane A beyond its tangent point, plane B beyond its tangent point, the arc of radius R about C;
sign by point-in-solid. Operator: scripts/deskchair_rolling.rolling_union_C (K=3). Form is stated beside every number."""
import sys, numpy as np
sys.path[:0]=['scripts','core']
import deskchair_rolling as DR
R=10.0
def seg_ray(P,T,dirv):  # distance to ray T + t*dirv, t>=0
    w=P-T; t=np.clip(w@dirv,0,None); return np.linalg.norm(w-t[:,None]*dirv,axis=1)
def run(phi_deg,N=400000,seed=0):
    phi=np.radians(phi_deg); na=np.array([0,1.]); nb=np.array([np.sin(phi),np.cos(phi)])   # angle between normals = phi
    M=np.stack([na,nb]); C=np.linalg.solve(M,[R,R]); TA=C-R*na; TB=C-R*nb
    ta=np.array([na[1],-na[0]]); ta=ta if ta@TA>0 else -ta   # direction away from crease along plane A
    tb=np.array([nb[1],-nb[0]]); tb=tb if tb@TB>0 else -tb
    rng=np.random.default_rng(seed); P=(rng.random((N,2))-.5)*80
    a=P@na; b=P@nb
    # cone through C along -na,-nb
    Mc=np.stack([-na,-nb]).T; st=np.linalg.solve(Mc,(P-C).T).T; cone=(st[:,0]>=0)&(st[:,1]>=0)
    d=np.linalg.norm(P-C,axis=1)
    inside=(a<0)|(b<0)|(cone&(d>R))
    dist=np.minimum(seg_ray(P,TA,ta),seg_ray(P,TB,tb))
    darc=np.where(cone,np.abs(d-R),np.minimum(np.linalg.norm(P-TA,axis=1),np.linalg.norm(P-TB,axis=1)))
    dist=np.minimum(dist,darc); ref=np.where(inside,-dist,dist)
    # operator (harness, centre form K=3) on 2D plane fields embedded in 3D
    fa=lambda X:X[:,1]*0+X[:,:2]@na; fb=lambda X:X[:,:2]@nb
    P3=np.c_[P,np.zeros(N)]
    f=DR.rolling_union_C(fa,fb,R,K=3)(P3)
    sign_bad=int(((f<0)!=inside).sum()); e=np.abs(f-ref)
    near=(np.abs(ref)<=R)       # within one R of the boundary
    # error by region
    reg_cone=cone&(a>0)&(b>0)
    one=(((a<0)&(b>=0))|((b<0)&(a>=0)))&(np.abs(ref)<=R); both=(a<0)&(b<0)&(np.abs(ref)<=R)
    print('   interior within R of boundary: inside ONE operand max err %.4f (n=%d, >1e-3: %d) | inside BOTH operands max err %.4f (n=%d)'%(e[one].max(),one.sum(),(e[one]>1e-3).sum(),e[both].max(),both.sum()))
    O=np.zeros(2); ds=np.minimum(seg_ray(P,O,ta),seg_ray(P,O,tb)); ins=(a<0)|(b<0); sh=np.where(ins,-ds,ds); esh=np.abs(np.minimum(a,b)-sh)
    print('   SAME error for a SHARP union (no fillet at all), min(a,b) vs exact: inside ONE max %.4f, inside BOTH max %.4f, outside max %.4f'%(esh[one].max(),esh[both].max(),esh[(~ins)&(np.abs(sh)<=R)].max()))
    tri=reg_cone&inside; ext=(ref>0); extc=ext&reg_cone; exto=ext&~reg_cone
    i=np.argmax(np.where(exto,e,0))
    return dict(phi=phi_deg,tri_max=e[tri].max(),tri_n=int(tri.sum()),ext_in_cone_max=e[extc].max(),ext_out_cone_max=e[exto].max(),ext_out_at=tuple(np.round(P[i],1)),ext_out_a_b=(round(a[i],1),round(b[i],1)),ext_out_ref=round(ref[i],2),ext_out_f=round(f[i],2),maxerr_all=e.max(),maxerr_near=e[near].max(),maxerr_cone_wedge=e[reg_cone&near].max(),
                maxerr_outside_cone=e[~reg_cone&near].max(),sign_bad=sign_bad,
                maxerr_f_pos=e[(ref>0)&near].max(),maxerr_f_neg=e[(ref<0)&near].max())
if __name__=='__main__':
    for p in (90,75,59.5,45,30):
        r=run(p); print('FORM centre K=3  '+'  '.join('%s=%s'%(k,('%.4f'%v if isinstance(v,float) else v)) for k,v in r.items()))
